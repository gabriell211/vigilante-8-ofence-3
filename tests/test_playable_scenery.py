"""Check the shipped ALP1 scenes independently of the Python baker and Unity."""
import gzip
import itertools
import json
import math
from pathlib import Path
import re
import struct
import unittest


ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "Assets/Resources"
SCENERY = RESOURCES / "Scenery"
LAYOUT = ROOT / "Assets/Scripts/Gameplay/V82PickupLayout.Data.cs"
NO_COLLISION = {"grass", "water", "cliff", "gravel"}
SIZE, PITCH = 257, 6
HALF = (SIZE - 1) * PITCH / 2


class Scene:
    def __init__(self, path):
        data = gzip.decompress(path.read_bytes())  # Also checks gzip CRC and size.
        offset = 0

        def read(fmt):
            nonlocal offset
            values = struct.unpack_from("<" + fmt, data, offset)
            offset += struct.calcsize("<" + fmt)
            return values

        magic, name, cx, cy, size, pitch = read("4s24s2iHH")
        if (magic, name.rstrip(b"\0"), size, pitch) != (b"ALP1", path.stem.encode(), SIZE, PITCH):
            raise ValueError(f"Invalid ALP1 header in {path.name}")
        self.stage = path.stem
        self.palette, self.elevation, self.azimuth, self.bend = read("15s3h")
        self.pads = [read("hh") for _ in range(4)]
        self.grid = read(f"{SIZE * SIZE}h")
        self.materials = [read("6B") for _ in range(read("B")[0])]
        self.models = {}
        for _ in range(read("B")[0]):
            raw, vertices, triangles = read("12sHI")
            model = raw.rstrip(b"\0").decode("ascii")
            if not model or model in self.models or vertices < 3 or not 1 <= triangles <= 40000:
                raise ValueError(f"Invalid model header in {path.name}: {model!r}")
            self.models[model] = ([read("3h") for _ in range(vertices)],
                                  [read("3HB") for _ in range(triangles)])
        names = list(self.models)
        self.objects = []
        for _ in range(read("H")[0]):
            model, x, y, height, angle, scale = read("B5f")
            self.objects.append((names[model], x, y, height, angle, scale))
        if offset != len(data):
            raise ValueError(f"Trailing bytes in {path.name}")

        # This includes fixed items, alternative positions and locked groups.
        table = LAYOUT.read_text(encoding="utf-8").split(f'["v82_{path.stem}"]')[1].split('["v82_')[0]
        points = re.findall(r"new V82PickupPoint\(\d+, (-?\d+), -?\d+, (-?\d+),", table)
        if not points or len(points) != table.count("new V82PickupPoint("):
            raise ValueError(f"Incomplete pickup table for {path.stem}")
        self.items = [(int(x) / 10000 - cx, int(y) / 10000 - cy) for x, y in points]

    def ground(self, x, y):
        """Height and up component of the face normal, with the collider's B-C diagonal."""
        if max(abs(x), abs(y)) >= HALF:
            raise ValueError(f"Outside {self.stage} at {(x, y)}")
        col, u = divmod(x + HALF, PITCH)
        row, v = divmod(y + HALF, PITCH)
        k = int(row) * SIZE + int(col)
        a, b, c, d = (self.grid[n] / 100 for n in (k, k + 1, k + SIZE, k + SIZE + 1))
        if u + v <= PITCH:
            dx, dy = b - a, c - a
            height = a + (u * dx + v * dy) / PITCH
        else:
            dx, dy = d - c, d - b
            height = d - ((PITCH - u) * dx + (PITCH - v) * dy) / PITCH
        return height, PITCH / math.hypot(PITCH, dx, dy)

    def colliders(self):
        # Conservative local rectangles, transformed with each instance's yaw and scale.
        # Include landmark overhangs, but exclude lamp arms and non-solid tree crowns.
        bounds = {}
        for name, (vertices, _) in self.models.items():
            if name in NO_COLLISION:
                continue
            if name == "tree":
                vertices = [(-125, -125, 0), (125, 125, 0)]  # Thickest cypress trunk, cm.
            elif name == "lamp":
                vertices = [v for v in vertices if v[2] <= 200]
            bounds[name] = [(min(axis) / 100, max(axis) / 100) for axis in list(zip(*vertices))[:2]]
        for name, x, y, _, angle, scale in self.objects:
            if name in bounds:
                (l, r), (b, t) = bounds[name]
                yaw = math.radians(angle)
                yield (name, x, y, math.cos(yaw), math.sin(yaw),
                       l * scale, r * scale, b * scale, t * scale)


class PlayableSceneryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scenes = [Scene(path) for path in sorted(SCENERY.glob("*.bytes"))]

    def test_exact_catalog_and_scene_coverage(self):
        catalog = json.loads((RESOURCES / "Catalog/roster.json").read_text(encoding="utf-8"))
        expected = {a["id"] for a in catalog["arenas"] if a["game"] == "v82"}
        self.assertEqual(len(expected), 8)
        self.assertEqual({"v82_" + s.stage for s in self.scenes}, expected)
        self.assertEqual(sum(len(s.items) for s in self.scenes), 560)

    def test_preview_and_native_slots_match_the_same_arenas(self):
        code = (ROOT / "Assets/Scripts/Gameplay/ArenaRoute.cs").read_text(encoding="utf-8")
        locations = re.findall(r'"(v8(?:2)?_[a-z0-9_]+)"', code.split("Locations =", 1)[1].split("};", 1)[0])
        catalog = json.loads((RESOURCES / "Catalog/roster.json").read_text(encoding="utf-8"))
        self.assertEqual(set(locations), {a["id"] for a in catalog["arenas"]})
        self.assertEqual(len(locations), 19)
        slots = (ROOT / "LegacySources/Vigilante8ClassicRecomp/tools/recompone-v8-2/build_loading_cards.py")
        levels = re.findall(r'"LEVELS_(\w+)"', slots.read_text().split("ARENAS = [")[1].split("]")[0])
        crosswalk = {"ROUTE66": "meteor_crater", "OLYMPIC": "winter_games", "BAYOU": "ghastly_bayou",
                     "LAUNCH": "launch_site", "STEELMIL": "steel_mill", "NUCLEAR": "nuclear_plant",
                     "OILFIELD": "alaskan_pipeline", "HARBOR": "pacific_harbor"}
        self.assertEqual(locations[:8], ["v82_" + crosswalk[name] for name in levels[:8]])
        self.assertEqual({p.stem for p in (SCENERY / "Views").glob("*.jpg")}, set(crosswalk.values()))
        for name in crosswalk.values():
            image = (SCENERY / "Views" / (name + ".jpg")).read_bytes()
            self.assertTrue(image.startswith(b"\xff\xd8") and image.endswith(b"\xff\xd9"))
        pilots = re.findall(r'"(v82_\w+)"|\b(null)\b', code.split("CampaignVehicles =", 1)[1].split("};", 1)[0])
        self.assertEqual([i for i, (_, missing) in enumerate(pilots) if missing], [5, 11, 17])
        self.assertEqual(len(pilots), 18)
        self.assertTrue({car for car, _ in pilots if car} <= {v["id"] for v in catalog["vehicles"]})

    def test_model_indices_geometry_and_instance_limits(self):
        for scene in self.scenes:
            with self.subTest(stage=scene.stage):
                self.assertTrue(0 < scene.elevation <= 90)
                self.assertTrue(-360 <= scene.azimuth <= 360)
                self.assertTrue(1 <= len(scene.objects) <= 3000)
                self.assertEqual({obj[0] for obj in scene.objects}, set(scene.models))
                for name, (vertices, triangles) in scene.models.items():
                    for i, j, k, paint in triangles:
                        if max(i, j, k) >= len(vertices) or paint >= len(scene.materials):
                            self.fail(f"{name} references an invalid vertex or material")
                        # Integer cross product after centimetre quantization.
                        x, y, z = vertices[i]
                        a, b, c = vertices[j]
                        d, e, f = vertices[k]
                        u, v, w = a - x, b - y, c - z
                        r, s, t = d - x, e - y, f - z
                        if v*t == w*s and w*r == u*t and u*s == v*r:
                            self.fail(f"{name} has a zero-area triangle {(i, j, k)}")
                for name, *values in scene.objects:
                    self.assertTrue(all(map(math.isfinite, values)), name)
                    self.assertGreater(values[-1], 0, name)

    def test_ground_contact_and_central_landmark(self):
        for scene in self.scenes:
            with self.subTest(stage=scene.stage):
                self.assertEqual([o for o in scene.objects if o[0] == "landmark"],
                                 [("landmark", 0, 0, 0, 0, 1)])
                vertices, _ = scene.models["landmark"]
                self.assertLessEqual(max(max(abs(x), abs(y)) for x, y, z in vertices), 7000)
                self.assertLessEqual(min(z for x, y, z in vertices), 0)
                for name, x, y, height, _, _ in scene.objects:
                    if name not in NO_COLLISION:
                        self.assertAlmostEqual(height, scene.ground(x, y)[0], delta=0.01,
                                               msg=f"{name} at {(x, y)}")

    def test_flat_starts_and_pickup_projections(self):
        for scene in self.scenes:
            with self.subTest(stage=scene.stage):
                for a, b in itertools.combinations(scene.pads, 2):
                    self.assertGreaterEqual(math.dist(a, b), 16)
                for x, y in scene.pads:
                    for dx, dy in itertools.product((-6, 0, 6), repeat=2):
                        self.assertEqual(scene.ground(x + dx, y + dy), (0, 1))
                for point in scene.items:
                    self.assertTrue(76 <= max(map(abs, point)) <= 635, point)
                    self.assertGreaterEqual(min(math.dist(point, p) for p in scene.pads), 14, point)
                    # WeaponArena.Ground rejects triangles with normal.y below 0.55.
                    self.assertGreaterEqual(scene.ground(*point)[1], 0.55, point)

    def test_clearance_to_solid_objects_and_landmark(self):
        for scene in self.scenes:
            with self.subTest(stage=scene.stage):
                for name, x, y, c, s, left, right, bottom, top in scene.colliders():
                    for px, py in scene.items + scene.pads:
                        dx, dy = px - x, py - y
                        u, v = c * dx + s * dy, c * dy - s * dx
                        gap = math.hypot(max(left - u, 0, u - right), max(bottom - v, 0, v - top))
                        if gap < 8:
                            self.fail(f"{(px, py)} only {gap:.2f} m from {name} at {(x, y)}")


if __name__ == "__main__":
    unittest.main()
