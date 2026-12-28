"""Shared, data-only reconstruction of the supplied stage sources. All coordinates are Z up."""

import json
import re
import struct
from dataclasses import dataclass
from pathlib import PurePosixPath

import numpy as np
from paint_source import raw_rgba, surfaces, texture_guids

ORDER = (
    "meteor_crater",
    "winter_games",
    "ghastly_bayou",
    "launch_site",
    "steel_mill",
    "nuclear_plant",
    "alaskan_pipeline",
    "pacific_harbor",
)


@dataclass
class Surface:
    vertices: np.ndarray
    faces: np.ndarray
    uv: np.ndarray  # (face, loop, 2), normalized, origin bottom left
    tint: np.ndarray  # (face, loop, 3), unsigned sRGB
    label: str


@dataclass
class Structure:
    source: object
    pieces: list
    junction: bool

    def world(self, mesh):
        return mesh.vertices @ np.asarray(self.source.rotation).T + self.source.position

    def bounds(self):
        xyz = np.vstack([self.world(mesh) for mesh in self.pieces])
        return xyz.min(axis=0), xyz.max(axis=0)


def bitmap(raw):
    w, h, rgba = raw
    return np.frombuffer(rgba, np.uint8).reshape(h, w, 4)


def atlas(sources, folder, prefab):
    """Pack without rotating any original image. Extrude the edge around each island."""
    data = sources["LEVELS"]
    items = []
    for idx, guid in enumerate(texture_guids(prefab)):
        path = f"{folder}/Textures/XOBF00_{idx:04d}.bmp"
        if f"guid: {guid}" not in data.read(path + ".meta").decode():
            raise ValueError(f"Unmatched texture reference {path}")
        items.append((idx, bitmap(raw_rgba(data.read(path)))))
    for side in (512, 1024, 2048):
        sheet = np.full((side, side, 4), 255, np.uint8)
        rects = {}
        # A white patch in row 0 supplies untextured vertex-painted polygons.
        x, y, row = 16, 0, 16
        for idx, image in sorted(items, key=lambda pair: -pair[1].shape[0]):
            tile = np.pad(image, ((4, 4), (4, 4), (0, 0)), mode="edge")
            h, w = tile.shape[:2]
            if x + w > side:
                x, y, row = 0, y + row, 0
            if y + h > side:
                break
            sheet[y : y + h, x : x + w] = tile
            rects[idx] = (x + 4, y + 4, w - 8, h - 8)
            x, row = x + w, max(row, h)
        else:
            return sheet, rects
    raise ValueError("Object atlas too large")


def map_part(piece, painted, rects, side):
    if len(piece.faces) != len(painted):
        raise ValueError(f"TMD {piece.tmd} does not match its own painted triangles")
    uv, col = [], []
    for index, tri, tint in painted:
        if index is None:
            uv.append(((8, 8),) * 3)
        else:
            x, y, w, h = rects[index]
            if any(not (0 <= u < w and 0 <= v < h) for u, v in tri):
                raise ValueError(f"Texel outside TIM {index}")
            uv.append([(x + u + 0.5, y + h - v - 0.5) for u, v in tri])
        col.append([tint] * 3)
    return Surface(
        np.asarray(piece.vertices, np.float32),
        np.asarray(piece.faces, np.int32),
        np.asarray(uv, np.float32) / side,
        np.asarray(col, np.uint8),
        f"TMD {piece.tmd:03d} · C{piece.config:03d}",
    )


def continuous(vertices, faces, uvs, label):
    xyz, tri = np.asarray(vertices, np.float32), np.asarray(faces, np.int32)
    if not len(tri) or tri.min() < 0 or tri.max() >= len(xyz):
        raise ValueError(label)
    # Keep UV corner order attached to the vertex, including reversed road strips.
    a, b, c = xyz[tri].transpose(1, 0, 2)
    tri = tri.copy()
    backwards = np.cross(b - a, c - a)[:, 2] < 0
    tri[backwards] = tri[backwards, ::-1]
    uv = np.asarray(uvs, np.float32)[tri]
    return Surface(xyz, tri, uv, np.full((*tri.shape, 3), 255, np.uint8), label)


def drape_junction(mesh, placement, terrain):
    """Fit one XOBF junction instance to its site without modifying the shared TMD."""
    from road_source import project_junction

    rotation = np.asarray(placement.rotation)
    world = mesh.vertices @ rotation.T + placement.position
    # Cut each face on the same grid and diagonal as the adjoining XRTP strip.
    # UVs and tints are per loop: a vertex can serve several texture islands.
    corners = np.concatenate((world[mesh.faces, :2], mesh.uv, mesh.tint), axis=2)
    patches = np.asarray(list(project_junction(corners.tolist(), terrain)))
    if not patches.size:
        raise ValueError("Junction has no projectable triangles: " + placement.name)
    local = (patches[:, :, :3].reshape(-1, 3) - placement.position) @ rotation
    vertices, inverse = np.unique(local.astype(np.float32), axis=0, return_inverse=True)
    return Surface(
        vertices,
        inverse.reshape(-1, 3).astype(np.int32),
        patches[:, :, 3:5].astype(np.float32),
        np.rint(patches[:, :, 5:]).astype(np.uint8),
        mesh.label + " · " + placement.name,
    )


def water_plane(archive, folder, extent):
    """The startup scripts call FUN_17F34(head, northLimit) in six stages."""
    pattern = re.compile(rb"FUN_17F34\((0x[\da-f]+),\s*(0x[\da-f]+)\)", re.IGNORECASE)
    for path in archive.names:
        if not path.endswith(".cs") or path.split("/")[0].lower() != folder.lower():
            continue
        match = pattern.search(archive.read(path))
        if match:
            head, north = [int(k, 16) for k in match.groups()]
            z = -(0x2FF800 - head) / 10000
            (x0, y0, _), (x1, y1, _) = extent
            y1 = min(y1, north / 10000)
            if y1 <= y0:
                raise ValueError("Empty water extent")
            coords = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
            water = continuous(coords, [(0, 1, 2), (0, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], "Água")
            water.tint[:] = (38, 88, 94) if folder != "BAYOU" else (51, 78, 57)
            return water
    return None


def start_points(scene):
    points = {}
    for value in re.findall(rb" (4f424a2048454144[0-9a-f]+)\r?$", scene, re.MULTILINE):
        item = bytes.fromhex(value.decode())
        _, kind, key, _, x, y, z, _, _, _, bank = struct.unpack_from(">BBhI3i4h", item, 12)
        if kind == 5 and bank == -1 and item[46:].startswith(b"Placeholder"):
            points[key] = (x / 10000, z / 10000, (0x100000 - y) / 10000)
    if len(points) != 8:
        raise ValueError("Unexpected number of start markers")
    return points


class World:
    def __init__(self, key, sources):
        from bank_parts import load_bank
        from ground_source import load_ground
        from placement_source import load_placements
        from road_source import load_junctions, load_roads

        self.key = key.removeprefix("v82_")
        stage = "v82_" + self.key
        manifest = json.loads(sources["objects"].read("manifest.json"))
        meta = next(row for row in manifest["stages"] if row["stageId"] == stage)
        self.folder = PurePosixPath(meta["sourcePath"]).parent.name
        self.scene_path = meta["sourceScenePath"].split("/Levels/")[1]
        self.markers = start_points(sources["Levels"].read(self.scene_path))
        self.ground = g = load_ground(stage, sources)
        self.soil = bitmap(raw_rgba(g.texture))
        self.surface = continuous(g.native_vertices, g.faces, g.sample_uvs, "VigTerrain")
        xyz = self.surface.vertices
        self.extent = xyz.min(axis=0), xyz.max(axis=0)
        self.water = water_plane(sources["LEVELS"], self.folder, self.extent)
        self.roads = [
            (continuous(v, f, uv, name), bitmap(tex)) for name, v, f, uv, tex in load_roads(stage, sources, g)
        ]
        bank = load_bank(stage, sources["LEVELS"], sources["objects"])
        prefab = sources["LEVELS"].read(f"{self.folder}/XOBF00.prefab").decode("utf-8-sig")
        painted = surfaces(prefab)
        self.paint, self.rects = atlas(sources, self.folder, prefab)
        cache = {}
        self.structures = []
        self.empty = []
        for is_junction, placements in (
            (False, load_placements(stage, sources)),
            (True, load_junctions(stage, sources, g)),
        ):
            for p in placements:
                if p.config not in cache:
                    cache[p.config] = [
                        map_part(part, painted[part.tmd], self.rects, len(self.paint))
                        for part in bank.compose(p.config)
                        if part.faces
                    ]
                pieces = cache[p.config]
                if not pieces:
                    self.empty.append(p.name)
                    continue
                if is_junction:
                    pieces = [drape_junction(mesh, p, g) for mesh in pieces]
                self.structures.append(Structure(p, pieces, is_junction))

    def audit(self):
        return {
            "stage": self.key,
            "scene": self.scene_path,
            "texture": self.ground.texture_path,
            "vertices": len(self.surface.vertices),
            "triangles": len(self.surface.faces),
            "waterHeight": None if self.water is None else float(self.water.vertices[0, 2]),
            "objects": sum(not item.junction for item in self.structures),
            "junctions": sum(item.junction for item in self.structures),
            "pieces": sum(len(s.pieces) for s in self.structures),
            "roads": len(self.roads),
            "noGeometry": self.empty,
            "markers": len(self.markers),
        }
