"""Exercise source readers against the checkout, without private ZIPs or Blender."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from Tools.Scenery import bank_parts, ground_source, paint_source, placement_source, road_source
    from Tools.Scenery.source_archives import TREES
finally:
    sys.path.pop(0)


class CheckoutTree:
    """Minimal read-only substitute for a verified, case-sensitive archive."""

    def __init__(self, folder):
        self.files = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
        self.names = tuple(sorted(self.files))

    def read(self, name):
        return self.files[name].read_bytes()


class StageRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = {key: CheckoutTree(path) for key, path in TREES.items()}

    def test_banks_placements_and_per_triangle_paint(self):
        counts = {
            "v82_alaskan_pipeline": 73,
            "v82_ghastly_bayou": 127,
            "v82_launch_site": 122,
            "v82_meteor_crater": 136,
            "v82_nuclear_plant": 114,
            "v82_pacific_harbor": 86,
            "v82_steel_mill": 96,
            "v82_winter_games": 117,
        }
        self.assertEqual(set(counts), set(ground_source.STAGES))
        objects, assets = self.sources["objects"], self.sources["LEVELS"]
        for stage, expected in counts.items():
            with self.subTest(stage=stage):
                bank = bank_parts.load_bank(stage, assets, objects)
                info = bank_parts.stage_info(stage, objects)
                prefab = assets.read(info["sourcePath"].split("/LEVELS/")[1]).decode("utf-8-sig")
                paint = paint_source.surfaces(prefab)
                self.assertEqual(len(paint), info["tmdParts"])
                self.assertEqual(sum(map(len, paint)), info["triangles"])
                self.assertTrue(any(face[0] is not None for group in paint for face in group))
                for tmd, part in bank.parts.items():
                    self.assertEqual(len(paint[tmd]), len(part.faces))
                placements = placement_source.load_placements(stage, self.sources)
                self.assertEqual(len(placements), expected)
                self.assertTrue(all(0 <= item.config < len(bank.configs) for item in placements))
                if stage == "v82_meteor_crater":
                    first = placements[0]
                    self.assertEqual(first.name, "Observatory")
                    self.assertEqual(first.position, (6396.3136, 8205.1072, -252.1702))
                    self.assertEqual(len(bank.compose(first.config)), 3)
                    with self.assertRaises(ValueError):
                        bank.compose(len(bank.configs))

    def test_standalone_geometry_and_editor_boundary(self):
        ground = ground_source.load_ground("v82_steel_mill", self.sources)
        self.assertEqual(ground.source_path, "Steelmil/SteelmilGeo.asset")
        self.assertEqual(ground.linked_mesh_id, 4300000)
        self.assertEqual(ground.texture_size, (440, 160))
        self.assertEqual(len(ground.faces), 49152)
        # At the Steelmil edge the rounded float32 and fixed grids fall on
        # opposite sides of a tile boundary. Both must return a surface.
        for vertices, height in (
            (ground.vertices, ground.height),
            (ground.native_vertices, ground.native_height),
        ):
            for x, y, z in vertices[::997] + [min(vertices, key=lambda p: p[1])]:
                self.assertAlmostEqual(z, height(x, y), places=6)
            self.assertIsNone(height(0, 0))

    def test_embedded_mesh_texture_and_road_alignment(self):
        stage = "v82_meteor_crater"
        ground = ground_source.load_ground(stage, self.sources)
        self.assertEqual(ground.source_path, "Route66/ROUTE66.unity")
        self.assertEqual(ground.linked_mesh_id, 1835062423)
        self.assertEqual(ground.texture_path, "Route66/XBMP_FAR00.bmp")
        width, height, rgba = paint_source.raw_rgba(ground.texture)
        self.assertEqual((width, height, len(rgba)), (400, 160, 400 * 160 * 4))
        for attr in ("vertices", "native_vertices", "colors", "uvs", "sample_uvs"):
            self.assertEqual(len(getattr(ground, attr)), 98304)
        self.assertEqual(ground.sample_uvs[0], (39.5 / width, 1 - 0.5 / height))
        x, y, z = ground.native_vertices[0]
        self.assertAlmostEqual(z, -1312 * 2048 / 10000)
        self.assertAlmostEqual(ground.height(x, y), -1312 * 0.2 - 7, places=4)
        junctions = road_source.load_junctions(stage, self.sources, ground)
        self.assertEqual(len(junctions), 8)
        roads = road_source.load_roads(stage, self.sources, ground)
        self.assertEqual({r[0] for r in roads}, {"XRTP00", "XRTP01"})
        samples = [item.position for item in junctions]
        for _, vertices, triangles, uv, image in roads:
            self.assertTrue(triangles)
            self.assertEqual(len(uv), len(vertices))
            self.assertEqual(len(image[2]), image[0] * image[1] * 4)
            samples.extend(vertices[::101])
            for i, j, k in triangles[::101]:
                a, b, c = vertices[i], vertices[j], vertices[k]
                self.assertGreater((b[0] - a[0]) * (c[1] - a[1]), (b[1] - a[1]) * (c[0] - a[0]))
        for x, y, z in samples:
            self.assertAlmostEqual(z - ground.native_height(x, y), 0.06, places=5)

    def test_reject_invalid_input(self):
        with self.assertRaises(ValueError):
            ground_source.load_ground("unknown", self.sources)
        with self.assertRaises(ValueError):
            paint_source.raw_rgba(b"BM")
        with self.assertRaises(ValueError):
            bank_parts.load_bank(
                "v82_meteor_crater", self.sources["LEVELS"], self.sources["objects"], divisor=0
            )


if __name__ == "__main__":
    unittest.main()
