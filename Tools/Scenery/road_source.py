"""Surveyed XOBF junctions and XRTP road surfaces from the supplied archives.

Coordinates and UVs are Blender-ready. The mesh follows the source cubic path
and is cut along the terrain triangles to avoid gaps on hillsides. No texture
or width is substituted for non-rendered traffic routes.
"""

from __future__ import annotations

import itertools
import re
import sys
from math import ceil, cos, floor, hypot, isfinite, sin, tau
from pathlib import Path
from struct import Struct

if __package__:
    from .bank_parts import rotation_matrix
    from .paint_source import raw_rgba
    from .placement_source import Placement
else:
    from bank_parts import rotation_matrix
    from paint_source import raw_rgba
    from placement_source import Placement

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
try:
    from audit_legacy_v82_scene_layouts import STAGES
    from audit_v82_road_adaptive_subdivision import from_source
    from audit_v82_road_segments import link_segments
    from audit_v82_scene_mesh_references import meta_guid
    from audit_v82_xrtp_road_profiles import (
        components,
        original_xrtp_profile,
        scene_xrtp_references,
        script_id,
    )
    from audit_v82_xrtp_surface_textures import MAIN
    from export_v82_stage_banks import SOURCE_DIRS
finally:
    sys.path.pop(0)


# Script identities in the supplied .unity scenes / XRTP prefabs.
_JUNC = "c031ef78ecc9f51459ebf05d0fb88f70"
_RSEG = "99ef4414b53d4f94c9d186fd5df8f984"
_XRTP = "e45072bfca89e3e47966d4fee255579b"
_MANAGER = "e9ea414f77cf3d442a5b692535cf2f61"
_SCALE = 10000
_GRID = 65536 / _SCALE
_BIAS = 0.06
_XY = Struct("<ff")

_CONFIG = re.compile(
    r"^    v3_1: \{x: (-?\d+), y: -?\d+, z: (-?\d+)\}\n"
    r"    v3_2: .*\n    objID: .*\n    previous: (-?\d+)\n    next: (-?\d+)",
    re.MULTILINE,
)
_POSITION = re.compile(r"^  DAT_00: \{x: (-?\d+), y: -?\d+, z: (-?\d+)\}", re.MULTILINE)


def _text(archive, path):
    return archive.read(path).decode("utf-8-sig").replace("\r\n", "\n")


def _junctions(scene, levels, folder):
    guid = meta_guid(_text(levels, folder + "/XOBF00.prefab.meta"))
    result = {}
    for ident, block in components(scene):
        if script_id(block) != _JUNC:
            continue
        if not re.search(r"^  DAT_18: \{fileID: -?[1-9]\d*\}", block, re.MULTILINE):
            continue
        if not re.search(r"^  DAT_0C: .*guid: " + guid + r",", block, re.MULTILINE):
            raise ValueError(f"{folder}: junction {ident} refers to a different object bank")
        x, y = map(int, _POSITION.search(block).groups())
        config = int(re.search(r"^  DAT_14: (\d+)", block, re.MULTILINE)[1])
        turn = int(re.search(r"^  DAT_16: (-?\d+)", block, re.MULTILINE)[1])
        result[ident] = x, y, config, turn
    return result


def _elevation(terrain, x, y):
    z = terrain.native_height(x, y)
    if z is None or not isfinite(z):
        raise ValueError(f"Road outside terrain at ({x:.3f}, {y:.3f})")
    return z + _BIAS


def load_junctions(stage, sources, terrain):
    """Return the configured junctions for the existing XOBF00 instance builder."""
    scene = _text(sources["Levels"], STAGES[stage][0])
    junctions = _junctions(scene, sources["LEVELS"], SOURCE_DIRS[stage])
    result = []
    for ident, (x, y, config, turn) in junctions.items():
        angles = (0, turn, 0)
        x, y = x / _SCALE, y / _SCALE
        position = (x, y, _elevation(terrain, x, y))
        result.append(Placement(config, position, rotation_matrix(angles), "JUNC_" + ident, angles=angles))
    return result


def _profiles(scene, levels, folder):
    # Follow references through each component, material and texture GUID.
    assets = {}
    for path in levels.names:
        if path.startswith(folder + "/") and path.endswith((".mat.meta", ".bmp.meta", ".prefab.meta")):
            guid = meta_guid(_text(levels, path))
            if guid in assets:
                raise ValueError(f"Ambiguous asset GUID {guid}")
            assets[guid] = path[:-5]
    result = []
    for ref in scene_xrtp_references(scene, _MANAGER):
        prefab = assets[ref["guid"]]
        data = _text(levels, prefab)
        if "  timFarList: []" in data:
            result.append(None)
            continue
        profile = original_xrtp_profile(data, _XRTP, ref["fileId"])
        if not profile or len(profile["sourceTextureRefs"]) != 1:
            raise ValueError("Unsupported road profile " + prefab)
        material = assets[profile["sourceTextureRefs"][0]["guid"]]
        image = MAIN.search(_text(levels, material))
        if not image or image[1] != "2800000":
            raise ValueError("Missing road image " + material)
        rgba = raw_rgba(levels.read(assets[image[2]]))
        result.append(
            (
                Path(prefab).stem,
                profile["sourceWidthParameterFixed"] / _SCALE,
                profile["sourceLongitudinalStepFixed"] / _SCALE,
                rgba,
            )
        )
    return result


def _ports(junctions, bank):
    """Rotate each configured port from its JUNC frame into the map plane."""
    configs = [tuple(map(int, group)) for group in _CONFIG.findall(bank)]
    result = {}
    for ident, (x, y, config, turn) in junctions.items():
        angle = turn * tau / 4096
        c, s = cos(angle), sin(angle)
        k = configs[config][3]
        seen = set()
        points = []
        while k not in (-1, 65535):
            if k in seen or not 0 <= k < len(configs):
                raise ValueError(f"Invalid junction socket link {ident}")
            seen.add(k)
            a, b, k, _ = configs[k]
            points.append((c * a + s * b, c * b - s * a))
        if not points:
            raise ValueError(f"No sockets for junction {ident}")
        result[ident] = points
    return result


def _path(row, ports):
    points = [(x, y) for x, _, y in from_source(row)]
    for side, ident in enumerate(row["junctionComponentFileIds"]):
        if ident not in ports:
            continue
        endpoint, control = (0, 1) if side == 0 else (3, 2)
        x, y = points[endpoint]
        dx, dy = points[control][0] - x, points[control][1] - y

        # The normalized dot selects the outgoing socket nearest the tangent.
        def alignment(p, dx=dx, dy=dy):
            return (p[0] * dx + p[1] * dy) / hypot(*p)

        sx, sy = max(ports[ident], key=alignment)
        points[endpoint] = (x + sx, y + sy)
    return [(x / _SCALE, y / _SCALE) for x, y in points]


def _ribbon(points, width, step):
    """Sample cubic distance, with one texture repeat per XRTP longitudinal step."""
    a, b, c, d = points

    def sample(t):
        u = 1 - t
        center = tuple(
            u**3 * i + 3 * u * u * t * j + 3 * u * t * t * k + t**3 * l for i, j, k, l in zip(a, b, c, d)
        )
        tangent = tuple(
            3 * (u * u * (j - i) + 2 * u * t * (k - j) + t * t * (l - k)) for i, j, k, l in zip(a, b, c, d)
        )
        return center, tangent

    t = v = 0.0
    previous = None
    while True:
        (x, y), (dx, dy) = sample(t)
        speed = hypot(dx, dy)
        if speed < 1e-8:
            raise ValueError("Degenerate road tangent")
        if previous is not None:
            v += hypot(x - previous[0], y - previous[1]) / step
        radius = width / (2 * speed)
        yield (x - dy * radius, y + dx * radius, 0.0, v), (x + dy * radius, y - dx * radius, 1.0, v)
        if t == 1.0:
            return
        previous = x, y
        t = min(1.0, t + min(step, _GRID) / speed)


def _cut(poly, axis, limit):
    """Split a convex polygon, interpolating UV and position together."""
    low, high = [], []
    prev = poly[-1]

    def dist(p):
        return (p[axis] if axis < 2 else p[0] + p[1]) - limit

    before = dist(prev)
    for point in poly:
        after = dist(point)
        if before * after < 0:
            fraction = before / (before - after)
            cross = tuple(a + (b - a) * fraction for a, b in zip(prev, point))
            low.append(cross)
            high.append(cross)
        if after <= 0:
            low.append(point)
        if after >= 0:
            high.append(point)
        prev, before = point, after
    return low, high


def _tiles(triangle):
    # The native cells all have their diagonal on a line x+y = k * grid.
    # Split on those boundaries too, so no face ever bridges a terrain fold.
    polys = [triangle]
    for axis in range(3):
        new = []
        for poly in polys:
            values = [p[axis] if axis < 2 else p[0] + p[1] for p in poly]
            for k in range(floor(min(values) / _GRID) + 1, ceil(max(values) / _GRID)):
                left, poly = _cut(poly, axis, k * _GRID)
                if len(left) >= 3:
                    new.append(left)
            if len(poly) >= 3:
                new.append(poly)
        polys = new
    yield from polys


def _clipped_triangle(triangle):
    # Absolute metre coordinates in these scenes can exceed 8,000. Some
    # slivers at tile corners collapse when Blender stores them as float32.
    def xy32(p):
        return _XY.unpack(_XY.pack(*p[:2]))

    for poly in _tiles(triangle):
        p = poly[0]
        x, y = xy32(p)
        for q, r in itertools.pairwise(poly):
            a1, a2 = xy32(q)
            b1, b2 = xy32(r)
            area = (a1 - x) * (b2 - y) - (b1 - x) * (a2 - y)
            exact = (q[0] - p[0]) * (r[1] - p[1]) - (r[0] - p[0]) * (q[1] - p[1])
            if abs(area) < 1e-7 or exact * area <= 0:
                continue
            yield (p, q, r) if area > 0 else (r, q, p)


def project_junction(triangles, terrain):
    """Drape XY corners over native triangles, interpolating all extra attributes."""
    for triangle in triangles:
        for patch in _clipped_triangle(triangle):
            yield tuple((x, y, _elevation(terrain, x, y), *attrs) for x, y, *attrs in patch)


def _append(mesh, terrain, strip):
    vertices, triangles, uvs, table = mesh

    def vertex(p):
        key = tuple(round(value, 7) for value in p)
        if key not in table:
            x, y, u, v = p
            table[key] = len(vertices)
            vertices.append((x, y, _elevation(terrain, x, y)))
            uvs.append((u, v))
        return table[key]

    a, b = next(strip)
    for c, d in strip:
        for tri in ((a, b, c), (b, d, c)):
            for patch in _clipped_triangle(tri):
                ids = tuple(vertex(p) for p in patch)
                if len(set(ids)) == 3:
                    triangles.append(ids)
        a, b = c, d


def load_roads(stage, sources, terrain):
    """Return (name, XYZ vertices, triangle triples, UV per vertex, raw_rgba) per XRTP.

    V accumulates along the road and can exceed one. The texture must repeat.
    Both road and junction elevation include a six-centimetre display offset.
    """
    folder = SOURCE_DIRS[stage]
    levels = sources["LEVELS"]
    scene = _text(sources["Levels"], STAGES[stage][0])
    junctions = _junctions(scene, levels, folder)
    ports = _ports(junctions, _text(levels, folder + "/XOBF00.prefab"))
    profiles = _profiles(scene, levels, folder)
    batches = {}
    for row in link_segments(scene, _RSEG, _JUNC, _SCALE):
        if row["referenceStatus"] != "linked_original_rseg_junc_fixed_point_source":
            raise ValueError("Unresolved RSEG " + row["componentFileId"])
        i = row["sourceProfileIndex"]
        if row["sourceFlags"] & 0x10 or profiles[i] is None:
            continue
        _, width, step, _ = profiles[i]
        strip = _ribbon(_path(row, ports), width, step)
        _append(batches.setdefault(i, ([], [], [], {})), terrain, strip)
    return [(profiles[i][0], *batches[i][:3], profiles[i][3]) for i in sorted(batches)]
