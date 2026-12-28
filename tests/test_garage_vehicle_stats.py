"""Check the menu's 400-point scores directly against all 18 archived DAT_2C quartets."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "LegacySources/Vigilante2Unity/Assets/Scripts/GameManager.cs"
HANDLING = ROOT / "Assets/GameContent/LegacyHandlingV82/manifest.json"
RUNTIME = ROOT / "Assets/Scripts/Gameplay/GarageVehicleStats.cs"
ROSTER = ROOT / "Assets/Resources/Catalog/roster.json"


def display_scores():
    # The handling manifest maps the original enum to the official ID. DAT_2C
    # is separate from its provisional steering, throttle and damage fields.
    vehicles = json.loads(HANDLING.read_text("utf8"))["vehicles"]
    ids = {item["sourceEnum"]: item["vehicleId"] for item in vehicles}
    text = ARCHIVE.read_text("utf-8-sig").split("public static VehicleData[] vehicleConfigs", 1)[1]
    section = text.split("public struct TerrainJob", 1)[0]
    result = {}
    for record in re.split(r"\bnew VehicleData\b", section)[1:]:
        original = re.search(r"\bvehicleID\s*=\s*_VEHICLE\.(\w+)", record).group(1)
        key = ids[original]
        values = re.search(r"\bDAT_2C\s*=\s*new byte\[4\]\s*\{([^}]+)\}", record).group(1)
        if key in result:
            raise ValueError(f"Repeated vehicle ID: {key}")
        result[key] = [2 * int(value.strip(), 0) for value in values.split(",")]
    return result


class GarageScoresTests(unittest.TestCase):
    def test_each_v82_rated_once_with_the_four_original_values(self):
        expected = display_scores()
        roster = json.loads(ROSTER.read_text("utf8"))["vehicles"]
        self.assertEqual(set(expected), {v["id"] for v in roster if v["game"] == "v82"})
        self.assertEqual(len(expected), 18)
        runtime = RUNTIME.read_text("utf8")
        entries = re.findall(r'\["(\w+)"\]\s*=\s*new GarageVehicleStats\(([^)]+)\)', runtime)
        self.assertEqual(len(entries), 18)
        self.assertEqual({k: [int(x) for x in raw.split(",")] for k, raw in entries}, expected)
        self.assertIn("const int MaxRating = 400;", runtime)
        for key, scores in expected.items():
            self.assertEqual(len(scores), 4, key)
            self.assertTrue(all(0 < score <= 400 for score in scores), key)

    def test_menu_scale_and_order(self):
        scores = display_scores()
        self.assertEqual(scores["v82_thunderbolt"], [400, 344, 182, 104])
        self.assertEqual(scores["v82_wapiti_4wd"], [374, 232, 158, 190])
