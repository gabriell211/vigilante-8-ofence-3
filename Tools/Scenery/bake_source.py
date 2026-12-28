"""Pack the eight uploaded stage sources for the runtime arena loader.

    python -B Tools/Scenery/bake_source.py ../upload [--check] [--stage meteor_crater]

Requires NumPy to build. The independent package tests need only the standard library.
"""

import argparse
import gzip
import io
import struct
from math import hypot
from pathlib import Path

import numpy as np
from land import ROOT, ZONES, sockets
from source_archives import open_sources
from world_source import ORDER, World

OUT = ROOT / "Assets/Resources/Scenery/Original"
VERTEX = np.dtype([("xyz", "<f4", 3), ("uv", "<f4", 2), ("rgb", "u1", 3)])


def starting_grid(world):
    """Choose the closest dry, flat and clear bus footprint to each player marker."""
    height = world.ground.native_height
    pickups = sockets(world.key)
    if any(height(x, y) is None for x, y, _ in pickups):
        raise ValueError(f"{world.key}: pickup outside terrain")
    # Use individual triangle bounds so that a large arch or bridge can span a
    # perfectly clear location. Include suspended geometry up to bus height.
    triangles = np.concatenate(
        [obj.world(part)[part.faces] for obj in world.structures if not obj.junction for part in obj.pieces]
    )
    lo, hi = triangles.min(axis=1), triangles.max(axis=1)
    (xmin, ymin, _), (xmax, ymax, _) = world.extent
    shoreline = world.water.vertices[2] if world.water is not None else None
    starts = []

    def safe(x, y):
        if min(x - xmin, xmax - x, y - ymin, ymax - y) < 15:
            return None  # six-metre guard wall plus the complete vehicle
        if any(hypot(s - x, t - y) <= 34.1 for s, t, _ in starts):
            return None
        if any(hypot(s - x, t - y) <= 8.1 for s, t, _ in pickups):
            return None
        z = height(x, y)
        # Test both sides of a terrain edge, leaving room for float32 roundoff.
        dx = max(abs(height(x + d, y) - z) for d in (-0.01, 0.01))
        dy = max(abs(height(x, y + d) - z) for d in (-0.01, 0.01))
        if 0.01 / hypot(0.01, dx, dy) < 0.981:
            return None
        if shoreline is not None and y - 7 <= shoreline[1] and z < shoreline[2] + 0.6:
            return None
        if np.any(
            (lo[:, 0] <= x + 7)
            & (hi[:, 0] >= x - 7)
            & (lo[:, 1] <= y + 7)
            & (hi[:, 1] >= y - 7)
            & (lo[:, 2] <= z + 5)
            & (hi[:, 2] >= z - 0.5)
        ):
            return None
        for i in range(-14, 15):
            for j in range(-14, 15):
                if abs(height(x + i * 0.5, y + j * 0.5) - z) > 0.38:
                    return None
        return x, y, z

    offsets = sorted((i * i + j * j, i, j) for i in range(-64, 65) for j in range(-64, 65))
    for marker in (-1, -2, -3, -4):
        x, y, _ = world.markers[marker]
        for _, i, j in offsets:
            point = safe(x + 2 * i, y + 2 * j)
            if point is not None:
                starts.append(point)
                break
        else:
            raise ValueError(f"{world.key}: no safe start near {marker}")
    return starts


def continuous(mesh):
    """Terrain, water and road strips already have split vertices at UV seams."""
    data = np.zeros(len(mesh.vertices), dtype=VERTEX)
    data["xyz"] = mesh.vertices[:, (0, 2, 1)]
    data["uv"][mesh.faces] = mesh.uv
    data["rgb"][mesh.faces] = mesh.tint
    if not np.array_equal(data["uv"][mesh.faces], mesh.uv):
        raise ValueError(f"{mesh.label}: inconsistent UV seam")
    return data, mesh.faces[:, ::-1]


def objects(world, junction):
    """Retain each per-face UV and color, merging only fully identical vertex records."""
    records = []
    for obj in world.structures:
        if obj.junction != junction:
            continue
        for part in obj.pieces:
            data = np.empty(part.faces.shape, dtype=VERTEX)
            data["xyz"] = obj.world(part)[:, (0, 2, 1)][part.faces]
            data["uv"] = part.uv
            data["rgb"] = part.tint
            records.append(data[:, ::-1].reshape(-1))
    if not records:
        return None
    data, inverse = np.unique(np.concatenate(records), return_inverse=True)
    texture = world.paint
    if junction:
        # The draped junctions have no collider. Crop their shared atlas to the
        # used texels plus the four-pixel island gutter for this separate draw.
        size = np.array(texture.shape[1::-1])
        uv = data["uv"] * size
        x0, y0 = np.maximum(0, np.floor(uv.min(axis=0)).astype(int) - 4)
        x1, y1 = np.minimum(size, np.ceil(uv.max(axis=0)).astype(int) + 4)
        texture = texture[y0:y1, x0:x1]
        data["uv"] = (uv - (x0, y0)) / (x1 - x0, y1 - y0)
    return texture, data, inverse.reshape(-1, 3)


def blocks(world):
    yield 0, world.soil, *continuous(world.surface)
    yield 1, *objects(world, False)
    for mesh, texture in world.roads:
        yield 2, texture, *continuous(mesh)
    if world.water is not None:
        yield 3, np.full((1, 1, 4), 255, np.uint8), *continuous(world.water)
    junctions = objects(world, True)
    if junctions is not None:
        yield 4, *junctions


def encode(world, starts):
    chunks = list(blocks(world))
    colors = ZONES[world.key]
    sky = bytes.fromhex("".join(colors[2:5]))
    locations = [k for x, y, z in starts for k in (x, z, y)]
    out = io.BytesIO()
    out.write(
        struct.pack(
            "<4s24s9shh12fH", b"V8M1", world.key.encode("ascii"), sky, *colors[5:7], *locations, len(chunks)
        )
    )
    for kind, texture, vertices, faces in chunks:
        h, w, _ = texture.shape
        if not (0 < w <= 2048 and 0 < h <= 2048):
            raise ValueError("Unexpected atlas dimensions")
        pixels = texture.copy()
        pixels[:, :, 3] = (texture[:, :, 3] > 0) * 255 if kind in (1, 4) else 255
        # A clipped edge may collapse when coordinates are rounded to Unity float32.
        a, b, c = vertices["xyz"][faces].transpose(1, 0, 2)
        nonzero = np.any(np.cross(b - a, c - a) != 0, axis=1)
        if not nonzero.all() and kind == 0:
            raise ValueError("Degenerate ground triangles")
        faces = faces[nonzero].astype("<u4")
        out.write(struct.pack("<BHH", kind, w, h))
        out.write(pixels.tobytes())
        out.write(struct.pack("<II", len(vertices), len(faces)))
        out.write(vertices.tobytes())
        out.write(faces.tobytes())
    data = gzip.compress(out.getvalue(), compresslevel=9, mtime=0)
    return data[:9] + b"\xff" + data[10:]  # normalize gzip OS identifier


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", type=Path, nargs="+", help="Upload directory or three ZIP paths")
    cli.add_argument("--stage", choices=ORDER)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    with open_sources(*args.sources, require_scenes=True) as sources:
        for key in [args.stage] if args.stage else ORDER:
            world = World(key, sources)
            pads = starting_grid(world)
            data = encode(world, pads)
            target = OUT / (key + ".bytes")
            if args.check:
                if gzip.decompress(target.read_bytes()) != gzip.decompress(data):
                    raise ValueError(f"Outdated arena {key}")
            else:
                OUT.mkdir(exist_ok=True, parents=True)
                target.write_bytes(data)
            shifts = [
                round(hypot(x - world.markers[-i][0], y - world.markers[-i][1]), 1)
                for i, (x, y, _) in enumerate(pads, 1)
            ]
            print(key, len(data), "bytes, start shifts (m)", shifts, flush=True)


if __name__ == "__main__":
    main()
