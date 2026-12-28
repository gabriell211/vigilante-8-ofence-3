"""Rebuild pickup distributions from hashed scenes and check gameplay semantics."""
import json
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import extract_v82_pickups as src

# Candidates, unique groups, weapon candidates, mixed candidates, fixed items,
# fixed special weapons, then weapon, powerup and wheel quotas.
EXPECTED = {
    "v82_alaskan_pipeline": (64, 51, 32, 8, 5, 2, 10, 8, 10),
    "v82_ghastly_bayou": (83, 65, 39, 11, 4, 0, 10, 6, 7),
    "v82_launch_site": (77, 55, 37, 22, 5, 2, 8, 5, 8),
    "v82_meteor_crater": (45, 38, 24, 10, 6, 1, 11, 7, 3),
    "v82_nuclear_plant": (48, 35, 34, 14, 9, 3, 10, 6, 3),
    "v82_pacific_harbor": (82, 58, 55, 18, 4, 1, 10, 6, 8),
    "v82_steel_mill": (57, 46, 34, 6, 3, 0, 10, 6, 3),
    "v82_winter_games": (64, 52, 36, 11, 4, 1, 10, 7, 4),
}


class PickupLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layouts = src.extract()

    def test_reproducible_and_exact_catalog_coverage(self):
        catalog = json.loads((ROOT / "Assets/Resources/Catalog/roster.json").read_text())
        self.assertEqual(set(self.layouts), {a["id"] for a in catalog["arenas"] if a["game"] == "v82"})
        self.assertEqual((ROOT / src.OUTPUT).read_text(), src.render(self.layouts))
        for stage, layout in self.layouts.items():
            points = layout.points
            self.assertEqual((len(points), len({p.group for p in points}),
                              sum(bool(p.weapons) for p in points),
                              sum(p.weapons == 0xfe for p in points), len(layout.fixed),
                              sum(p.weapons == 0x80 for p in layout.fixed),
                              *layout.quotas), EXPECTED[stage], stage)
            self.assertEqual(layout.interval, 240)
            self.assertEqual(layout.standalone, stage != "v82_meteor_crater")
            self.assertEqual(layout.embedded, stage == "v82_meteor_crater")

    def test_masks_agree_with_each_archived_weapon_tag(self):
        text = (ROOT / src.ARCHIVE / "Scripts/Pickup.cs").read_text()
        pairs = re.findall(r"case (\d+):\s+iVar3 = ([1-7]);", text)
        mapping = {int(item): int(tag) for item, tag in pairs}
        self.assertEqual(mapping, {12: 1, 10: 2, 11: 3, 14: 4, 13: 5, 15: 6, 6: 7})
        for index, item in enumerate(src.DRAW):
            bit = (1 << mapping[item]) if item in mapping else 0
            self.assertEqual(src.distribution(1 << (18 + index)), (1 << item, bit))
        for layout in self.layouts.values():
            for p in layout.points + layout.fixed:
                self.assertEqual(p.weapons, sum(1 << tag for item, tag in mapping.items()
                                                if p.pickups & (1 << item)))
                self.assertEqual(p.pickups & (1 << 5), 0)
                if p.fixed:
                    self.assertIn(p.pickups, (1, 1 << 6))

    def test_shared_cooldown_groups_and_opening_head(self):
        opening = set()
        for stage, layout in self.layouts.items():
            heads = {}
            for p in layout.points:
                self.assertEqual(p.alternative, p.group in heads)
                self.assertEqual(heads.setdefault(p.group, p).blocked, p.blocked)
            if 256 in heads and heads[256].weapons:
                opening.add(stage)
        self.assertEqual(opening, {"v82_meteor_crater", "v82_steel_mill",
                                   "v82_winter_games", "v82_pacific_harbor"})
        self.assertEqual([p.weapons for p in self.layouts["v82_launch_site"].points
                          if p.group == 256], [0, 0xfe])
        self.assertEqual([p.blocked for p in self.layouts["v82_nuclear_plant"].points
                          if p.group == 128], [True, True])

    def test_native_mesh_grid_spacing_axis_and_height_offset(self):
        # First neighboring X vertices from the actual serialized geometry.
        entries = json.loads((ROOT / "Assets/GameContent/LegacyTerrainV82/manifest.json")
                             .read_text())["terrains"]
        self.assertEqual(len(entries), 7)
        for row in entries:
            asset = (ROOT / row["sourcePath"]).read_text()
            raw = bytes.fromhex(re.search(r"_typelessdata: ([a-fA-F0-9]{48})", asset)[1])
            x0, x1 = struct.unpack("<f16xf", raw)
            self.assertAlmostEqual(x1 - x0, 65536 / src.DIVISOR, delta=0.002)
        point = next(p for p in self.layouts["v82_meteor_crater"].points if p.group == 256)
        self.assertEqual(point.xyz, (63343768, 1048576 - 3950592, 83485344))
        self.assertEqual(self.layouts["v82_alaskan_pipeline"].points[0].angles, (0, -3072, 0))

    def test_malformed_inputs_and_non_pickups_fail_closed(self):
        name = b"I_RocktL"
        def sample(flags, group=256):
            return src.HEAD.pack(b"OBJ HEAD", 34 + len(name), 0, 5, group, flags,
                                 10, 20, 30, 0, 0, 0, 1, 12, 0) + name
        for data in (b"", b"BAD" + sample(0xfe000000)[3:], sample(0xfe000000)[:-1]):
            with self.assertRaises(ValueError):
                src.read_point(data, {name}, {})
        self.assertIsNone(src.read_point(sample(0x10000), {name}, {}))
        self.assertIsNone(src.read_point(sample(0xfe000000, 31), {name}, {}))
        self.assertIsNone(src.read_point(sample(0xfe000000), {b"Other"}, {}))
        with self.assertRaises(ValueError):
            src.read_scene("  objData:\n", "0" * 32, {name})


if __name__ == "__main__":
    unittest.main()
