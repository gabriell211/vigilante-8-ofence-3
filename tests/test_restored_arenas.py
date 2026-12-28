"""Independent V8M1 and car placement checks. No Unity, Blender or NumPy required."""

import gzip
import json
import math
import re
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "Assets/Resources"
OUTPUT = RESOURCES / "Scenery/Original"
LAYOUT = ROOT / "Assets/Scripts/Gameplay/V82PickupLayout.Data.cs"
PITCH = 65536 / 10000
WATER = {
    "ghastly_bayou": -309.248,
    "launch_site": -294.912,
    "steel_mill": -305.152,
    "nuclear_plant": -273.408,
    "alaskan_pipeline": -301.056,
    "pacific_harbor": -302.080,
}


def load(path):
    packed = path.read_bytes()
    if packed[:10] != bytes.fromhex("1f8b08000000000002ff"):
        raise ValueError("Non-reproducible header")
    buf = memoryview(gzip.decompress(packed))
    offset = 0

    def read(size):
        nonlocal offset
        offset += size
        if offset > len(buf):
            raise ValueError("Truncated arena")
        return buf[offset - size : offset]

    def fields(fmt):
        return struct.unpack("<" + fmt, read(struct.calcsize("<" + fmt)))

    magic, name, _, sun, azimuth = fields("4s24s9shh")
    if (
        magic != b"V8M1"
        or name.rstrip(b"\0") != path.stem.encode()
        or not (0 < sun < 90 and abs(azimuth) <= 360)
    ):
        raise ValueError("Invalid V8M1 header")
    starts = [fields("3f") for _ in range(4)]
    layers = []
    budget = 64 * 1024 * 1024
    points = faces = 2000000
    for _ in range(fields("H")[0]):
        kind, w, h = fields("BHH")
        budget -= w * h * 4
        if kind > 4 or not (1 <= w <= 2048 and 1 <= h <= 2048) or budget < 0:
            raise ValueError("Invalid texture block")
        pixels = read(w * h * 4)
        if kind != 3 and (len(pixels) < 16 or len(set(pixels[::4])) < 2):
            raise ValueError("Missing atlas")
        n, m = fields("II")
        if not (3 <= n <= points and 1 <= m <= faces):
            raise ValueError("Geometry exceeds runtime budget")
        points -= n
        faces -= m
        vertices = []
        for x, y, z, u, v, *_ in struct.iter_unpack("<5f3B", read(23 * n)):
            if not (
                abs(x) <= 32768
                and abs(y) <= 32768
                and abs(z) <= 32768
                and abs(u) <= 65536
                and abs(v) <= 65536
            ):
                raise ValueError("Invalid position or UV")
            if kind != 2 and not (0 <= u <= 1 and 0 <= v <= 1):
                raise ValueError("Texture coordinate outside atlas")
            vertices.append((x, y, z))
        # Indexing here also rejects out-of-bounds unsigned indices.
        triangles = [
            (vertices[a], vertices[b], vertices[c]) for a, b, c in struct.iter_unpack("<3I", read(12 * m))
        ]
        layers.append((kind, triangles))
    if offset != len(buf):
        raise ValueError("Trailing bytes")
    return starts, layers


def normal(a, b, c):
    u, v, w = (b[i] - a[i] for i in range(3))
    x, y, z = (c[i] - a[i] for i in range(3))
    return v * z - w * y, w * x - u * z, u * y - v * x


class Floor:
    def __init__(self, triangles):
        self.cells = {}
        for tri in triangles:
            x, _, z = zip(*tri)
            cell = round(min(x) / PITCH), round(min(z) / PITCH)
            if normal(*tri)[1] <= 0:
                raise ValueError("Ground normal points down")
            self.cells.setdefault(cell, []).append(tri)
        u, v = zip(*self.cells)
        self.bounds = (min(u) * PITCH, (max(u) + 1) * PITCH, min(v) * PITCH, (max(v) + 1) * PITCH)
        if len(self.cells) != (max(u) - min(u) + 1) * (max(v) - min(v) + 1) or any(
            len(t) != 2 for t in self.cells.values()
        ):
            raise ValueError("Incomplete terrain grid")

    def project(self, x, z):
        for a, b, c in self.cells.get((int(x / PITCH), int(z / PITCH)), ()):
            if all(
                (q[0] - p[0]) * (z - p[2]) - (q[2] - p[2]) * (x - p[0]) <= 0.01
                for p, q in ((a, b), (b, c), (c, a))
            ):
                nx, ny, nz = normal(a, b, c)
                return a[1] - (nx * (x - a[0]) + nz * (z - a[2])) / ny, ny / math.hypot(nx, ny, nz)
        raise ValueError(f"No surface at {x}, {z}")


class RestoredArenasTests(unittest.TestCase):
    def test_all_packaged_layouts(self):
        catalog = json.loads((RESOURCES / "Catalog/roster.json").read_text("utf-8"))
        expected = {a["id"][4:] for a in catalog["arenas"] if a["game"] == "v82"}
        self.assertEqual(len(expected), 8)
        self.assertEqual({path.stem for path in OUTPUT.glob("*.bytes")}, expected)
        total = 0
        for stage in sorted(expected):
            with self.subTest(stage=stage):
                total += self.check_arena(stage)
        self.assertEqual(total, 560)

    def check_arena(self, stage):
        starts, layers = load(OUTPUT / (stage + ".bytes"))
        kinds = [k for k, _ in layers]
        self.assertLessEqual(len(layers), 24)
        self.assertEqual(kinds.count(0), 1)
        self.assertIn(1, kinds)
        self.assertIn(2, kinds)
        self.assertEqual(kinds.count(3), int(stage in WATER))
        self.assertEqual(kinds.count(4), int(stage != "nuclear_plant"))
        by_kind = dict(layers)
        floor = Floor(by_kind[0])
        self.assertEqual(len(by_kind[0]), 73728 if stage == "winter_games" else 49152)
        if stage in WATER:
            self.assertEqual(len(by_kind[3]), 2)
            for triangle in by_kind[3]:
                self.assertGreater(normal(*triangle)[1], 0)
                for _, h, _ in triangle:
                    self.assertAlmostEqual(h, WATER[stage], places=3)

        section = LAYOUT.read_text("utf-8").split(f'["v82_{stage}"]')[1].split('["v82_')[0]
        raw = re.findall(r"new V82PickupPoint\(\d+, (\d+), -?\d+, (\d+),", section)
        self.assertEqual(len(raw), section.count("new V82PickupPoint("))
        sockets = [(int(x) / 10000, int(z) / 10000) for x, z in raw]
        for x, z in sockets:
            floor.project(x, z)
        left, right, bottom, top = floor.bounds
        for i, (x, y, z) in enumerate(starts):
            self.assertGreater(min(x - left, right - x, z - bottom, top - z), 14)
            self.assertTrue(all(math.hypot(x - s, z - t) > 34 for s, _, t in starts[:i]))
            self.assertTrue(all(math.hypot(x - s, z - t) > 8 for s, t in sockets))
            height, up = floor.project(x, z)
            self.assertAlmostEqual(height, y, delta=0.002)
            self.assertGreaterEqual(up, 0.98)
            for u in range(-14, 15):
                for v in range(-14, 15):
                    h = floor.project(x + u * 0.5, z + v * 0.5)[0]
                    self.assertLess(abs(h - y), 0.4)
                    if stage in WATER and z + v * 0.5 <= max(p[2] for tri in by_kind[3] for p in tri):
                        self.assertGreater(h, WATER[stage])
            for triangle in by_kind[1]:
                xs, ys, zs = zip(*triangle)
                if (
                    min(xs) <= x + 7
                    and max(xs) >= x - 7
                    and min(zs) <= z + 7
                    and max(zs) >= z - 7
                    and min(ys) <= y + 5
                    and max(ys) >= y - 0.5
                ):
                    self.fail(f"Structure intersects start {i + 1}")
        return len(sockets)
