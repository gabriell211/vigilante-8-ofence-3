"""Read the eight user-provided Unity terrain meshes and their VigTerrain grids.

    with source_archives.open_sources(upload_dir, require_scenes=True) as sources:
        ground = load_ground("v82_meteor_crater", sources)
        mesh.from_pydata(ground.native_vertices, [], ground.faces)

All positions are absolute Blender (Unity X, Z, Y) metres. The seven Geo.asset
meshes and Route66's embedded newGeo use tileY=2000, with a scene translation
of -7 m only in Route66. Use vertices / height(x, y) for this editor geometry.
Use native_vertices / native_height(x, y) for gameplay positions, roads and
objects. That surface uses VigTerrain's 2048 fixed-point units per height step
and 10000 units/m, without the editor transform. Both samplers return None
outside the mesh. They interpolate in floating point, without integer rounding.

Faces point up. Vertices stay split at UV seams. On every Blender loop assign
sample_uvs[loop.vertex_index] for pixel centres, or uvs[...] for the exact
serialized UV0. Bind texture (32-bit XBMP_FAR00 BMP bytes from LEVELS) as sRGB
albedo without flipping V. colors is optional VigTerrain DAT_B9370 RGB / 255
with opaque alpha, indexed by the high five bits of each grid sample. The mesh
has no RGB channel. This module does not create files, execute scripts or use bpy.
"""

import math
import re
import struct
from bisect import bisect_right

STAGES = {
    "v82_alaskan_pipeline": "Oilfield",
    "v82_ghastly_bayou": "Bayou",
    "v82_launch_site": "Launch",
    "v82_meteor_crater": "Route66",
    "v82_nuclear_plant": "Nuclear",
    "v82_pacific_harbor": "Harbor",
    "v82_steel_mill": "Steelmil",
    "v82_winter_games": "Olympic",
}
DIVISOR = 10000
PITCH = 65536 / DIVISOR
VIG_TERRAIN = "68fd1e9f11866ba4480d203f972bb9ab"


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _document(scene, kind, file_id):
    marker = f"\n--- !u!{kind} &{file_id}\n"
    _check(scene.count(marker) == 1, f"Missing or ambiguous Unity document {file_id}")
    start = scene.index(marker) + len(marker)
    end = scene.find("\n--- !u!", start)
    return scene[start:] if end < 0 else scene[start:end]


def _value(text, field):
    match = re.search(r"(?m)^ +" + field + r": ([^\n]+)$", text)
    _check(match is not None, f"Missing Unity field {field}")
    return match[1]


def _guid(archive, path):
    meta = archive.read(path + ".meta")
    return re.search(rb"(?m)^guid: ([a-f0-9]{32})", meta)[1].decode()


def _texture(assets, folder, renderer):
    # The second renderer material references the terrain atlas. The capitalized
    # .BMP files in the scene ZIP are not the renderer's assigned textures.
    base = (folder if folder == "Route66" else folder.upper()) + "/XBMP_FAR00"
    mat_path, path = base + ".mat", base + ".bmp"
    material = assets.read(mat_path).decode("utf-8-sig")
    _check(
        "fileID: 2100000, guid: " + _guid(assets, mat_path) in renderer,
        "Terrain renderer does not use the uploaded atlas material",
    )
    main = material.partition("- _MainTex:")[2].split("    - ", 1)[0]
    _check(
        "fileID: 2800000, guid: " + _guid(assets, path) in main
        and "m_Scale: {x: 1, y: 1}" in main
        and "m_Offset: {x: 0, y: 0}" in main,
        "Unexpected terrain atlas binding",
    )
    bmp = assets.read(path)
    width, height, planes, depth, compression = struct.unpack_from("<iiHHI", bmp, 18)
    offset = struct.unpack_from("<I", bmp, 10)[0]
    _check(
        bmp[:2] == b"BM"
        and (planes, depth, compression) == (1, 32, 0)
        and width > 0
        and height > 0
        and offset + width * height * 4 <= len(bmp),
        "Invalid XBMP_FAR00 bitmap",
    )
    return path, bmp, (width, height)


def _mesh(levels, scene, folder, mesh_filter):
    link = _value(mesh_filter, "m_Mesh")
    linked_id = int(re.match(r"\{fileID: (\d+)", link)[1])
    path = folder + "/" + folder + "Geo.asset"
    if "guid:" in link:
        _check(linked_id == 4300000 and _guid(levels, path) in link, "Wrong terrain GUID")
    else:
        # Several scenes reference an editor copy. Its vertex order and atlas
        # normalization can differ from the standalone export at the same sites.
        embedded = _document(scene, 43, linked_id)
        _check(_value(embedded, "m_Name") == "newGeo", "Wrong scene-local mesh")
        if folder == "Route66":
            _check(linked_id == 1835062423, "Unexpected Route66 mesh ID")
            return embedded, "Route66/ROUTE66.unity", linked_id
    mesh = _document(levels.read(path).decode("utf-8-sig"), 43, 4300000)
    _check(_value(mesh, "m_Name") == folder + "Geo", "Wrong standalone terrain mesh")
    return mesh, path, linked_id


def _grid(terrain):
    zones = int(_value(terrain, "zoneCount"))
    _check(
        1 < zones <= 1024 and _value(terrain, "tileXZ") == "65536" and _value(terrain, "tileY") == "2000",
        "Unexpected terrain grid scale",
    )
    chunks = struct.unpack("<1024H", bytes.fromhex(_value(terrain, "chunks")))
    values = struct.unpack(f"<{zones * 4096}H", bytes.fromhex(_value(terrain, "vertices")))
    tiles = bytes.fromhex(_value(terrain, "tiles"))
    _check(max(chunks) < zones and len(tiles) == len(values), "Bad terrain zone index")
    table = terrain.partition("  tileData:\n")[2].partition("  vertices:")[0]
    entries = [
        tuple(map(int, re.findall(r"uv[1-4]_[xy]: (\d+)", "uv1_x:" + item)))
        for item in table.split("  - uv1_x:")[1:]
    ]
    _check(len(entries) == 256 and all(len(e) == 8 for e in entries), "Incomplete tile UV table")
    colors = terrain.partition("  DAT_B9370:")[2].partition("  DAT_BDFF0:")[0]
    palette = [
        tuple(c / 255 for c in struct.pack("<I", int(v))[:3]) + (1.0,)
        for v in re.findall(r"rgba: (\d+)", colors)
    ]
    _check(len(palette) == 32, "Incomplete terrain palette")

    def index(i, j):
        return 4096 * chunks[(i >> 6) * 32 + (j >> 6)] + (i & 63) * 64 + (j & 63)

    cells = {
        (i, j)
        for chunk, zone in enumerate(chunks)
        if zone
        for i in range((chunk // 32) * 64, (chunk // 32 + 1) * 64)
        for j in range((chunk % 32) * 64, (chunk % 32 + 1) * 64)
    }
    return cells, index, values, tiles, entries, palette


class Ground:
    def __init__(self, stage, sources):
        if stage not in STAGES:
            raise ValueError(f"Unknown stage {stage!r}")
        folder = STAGES[stage]
        levels = sources["Levels"]
        self.stage = stage
        self.scene_path = f"{folder}/{folder.upper()}.unity"
        scene = levels.read(self.scene_path).decode("utf-8-sig")
        obj = _document(scene, 1, 1267285631)
        _check(_value(obj, "m_Name") == "Terrain", "Expected Terrain game object")

        def component(kind, ident):
            text = _document(scene, kind, ident)
            _check(
                f"component: {{fileID: {ident}}}" in obj
                and _value(text, "m_GameObject") == "{fileID: 1267285631}",
                "Broken terrain component",
            )
            return text

        renderer = component(23, 1267285632)
        terrain = component(114, 1267285634)
        transform = component(4, 1267285635)
        _check(VIG_TERRAIN in _value(terrain, "m_Script"), "Missing VigTerrain script")
        self.offset_z = -7 if folder == "Route66" else 0
        _check(
            _value(transform, "m_LocalPosition") == f"{{x: 0, y: {self.offset_z}, z: 0}}"
            and _value(transform, "m_LocalRotation") == "{x: 0, y: 0, z: 0, w: 1}"
            and _value(transform, "m_LocalScale") == "{x: 1, y: 1, z: 1}"
            and _value(transform, "m_Father") == "{fileID: 0}",
            "Unexpected terrain transform",
        )
        self.texture_path, self.texture, self.texture_size = _texture(sources["LEVELS"], folder, renderer)
        mesh, self.source_path, self.linked_mesh_id = _mesh(levels, scene, folder, component(33, 1267285633))
        self._decode(mesh, terrain, folder == "Route66")

    def _decode(self, mesh, terrain, embedded):
        cells, index, values, tiles, entries, palette = _grid(terrain)
        width, height = self.texture_size
        n = 4 * len(cells)
        fields = {
            "m_IndexFormat": 1,
            "m_MeshCompression": 0,
            "topology": 0,
            "baseVertex": 0,
            "firstByte": 0,
            "firstVertex": 0,
            "vertexCount": n,
            "m_VertexCount": n,
            "indexCount": 6 * len(cells),
            "m_DataSize": 20 * n,
        }
        _check(all(int(_value(mesh, k)) == v for k, v in fields.items()), "Invalid mesh dimensions")
        channels = re.findall(r"- stream: (\d+)\n +offset: (\d+)\n +format: (\d+)\n +dimension: (\d+)", mesh)
        _check(
            [(i, c) for i, c in enumerate(channels) if c[-1] != "0"]
            == [(0, ("0", "0", "0", "3")), (4, ("0", "12", "0", "2"))],
            "Expected float XYZ+UV0",
        )
        raw = bytes.fromhex(_value(mesh, "_typelessdata"))
        indices = bytes.fromhex(_value(mesh, "m_IndexBuffer"))
        _check(len(raw) == n * 20 and len(indices) == n * 6, "Truncated terrain buffer")
        self.vertices, self.native_vertices, self.faces = [], [], []
        self.uvs, self.sample_uvs, self.colors = [], [], []
        self._grid, self._editor = {}, {}
        axis_x, axis_y = {}, {}
        for first in range(0, n, 4):
            group = struct.unpack_from("<20f", raw, first * 20)
            x0 = round(min(group[0::5]) / PITCH)
            y0 = round(min(group[2::5]) / PITCH)
            _check((x0, y0) in cells, "Duplicate or unmapped terrain cell")
            cells.remove((x0, y0))
            uv = entries[tiles[index(x0, y0)]]
            for p in range(0, 20, 5):
                x, z, y, u, v = group[p : p + 5]
                i, j = round(x / PITCH), round(y / PITCH)
                _check(i in (x0, x0 + 1) and j in (y0, y0 + 1), "Bad terrain corner")
                sample = values[index(i, j)]
                h = sample & 2047
                _check(
                    abs(x - i * PITCH) < 0.001 and abs(y - j * PITCH) < 0.001 and abs(z + h * 0.2) < 0.0001,
                    "Mesh disagrees with VigTerrain heights",
                )
                k = 2 * (i - x0) + 4 * (j - y0)
                px, py = uv[k : k + 2]
                _check(
                    0 <= px < width
                    and 0 <= py < height
                    and abs(u * (width - embedded) - px) < 0.001
                    and abs((1 - v) * (height - embedded) - py) < 0.001,
                    "Mesh UV disagrees with tile",
                )
                self._grid[i, j] = h
                self._editor[i, j] = z + self.offset_z
                axis_x[i], axis_y[j] = x, y
                self.vertices.append((x, y, z + self.offset_z))
                self.native_vertices.append((i * PITCH, j * PITCH, -h * 2048 / DIVISOR))
                self.uvs.append((u, v))
                self.sample_uvs.append(((px + 0.5) / width, 1 - (py + 0.5) / height))
                self.colors.append(palette[sample >> 11])
        for a, b, c in struct.iter_unpack("<III", indices):
            _check(max(a, b, c) < n, "Invalid terrain index")
            # Reversing Unity winding after the axis exchange gives Blender upward normals.
            p, q, r = self.vertices[a], self.vertices[c], self.vertices[b]
            _check((q[0] - p[0]) * (r[1] - p[1]) > (q[1] - p[1]) * (r[0] - p[0]), "Invalid terrain winding")
            self.faces.append((a, c, b))
        self.bounds = tuple(
            int(_value(terrain, key)) / DIVISOR for key in ("DAT_DE4", "DAT_DE8", "DAT_DEC", "DAT_DF0")
        )
        self._origin = min(axis_x), min(axis_y)
        self._xs, self._ys = sorted(axis_x.values()), sorted(axis_y.values())
        _check(
            self.bounds
            == tuple(i * 65536 / DIVISOR for i in (min(axis_x), max(axis_x), min(axis_y), max(axis_y))),
            "Terrain envelope disagrees with mesh coordinates",
        )

    def _sample(self, x, y, native):
        xmin, xmax, ymin, ymax = self.bounds
        if not (xmin - 0.0005 <= x <= xmax + 0.0005 and ymin - 0.0005 <= y <= ymax + 0.0005):
            return None
        x0, y0 = self._origin
        if native:
            grid = self._grid
            u = min(x0 + len(self._xs) - 1, max(x0, x / PITCH))
            v = min(y0 + len(self._ys) - 1, max(y0, y / PITCH))
            i = min(math.floor(u), x0 + len(self._xs) - 2)
            j = min(math.floor(v), y0 + len(self._ys) - 2)
            u, v = u - i, v - j
        else:
            # The editor's float32 grid lines differ slightly from the native spacing.
            grid = self._editor
            i, u = _locate(self._xs, x)
            j, v = _locate(self._ys, y)
            i, j = i + x0, j + y0
        b, c = grid[i + 1, j], grid[i, j + 1]
        if u + v <= 1:
            a = grid[i, j]
            return a + u * (b - a) + v * (c - a)
        d = grid[i + 1, j + 1]
        return d + (1 - u) * (c - d) + (1 - v) * (b - d)

    def height(self, x, y):
        return self._sample(x, y, False)

    def native_height(self, x, y):
        h = self._sample(x, y, True)
        return None if h is None else -h * 2048 / DIVISOR


def _locate(axis, x):
    x = min(axis[-1], max(axis[0], x))
    k = min(bisect_right(axis, x) - 1, len(axis) - 2)
    return k, (x - axis[k]) / (axis[k + 1] - axis[k])


def load_ground(stage, sources):
    """Validate one stage against its scene and return a self-contained Ground."""
    return Ground(stage, sources)
