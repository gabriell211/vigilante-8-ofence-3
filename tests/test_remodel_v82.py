"""Regression checks for the submitted meshes and editor assets on hosts without Blender."""

import hashlib
import json
import math
import unittest
from pathlib import Path

from Tools.RemodelV82.source import load

ROOT = Path(__file__).resolve().parents[1] / "Assets"
SRC = ROOT / "GameContent" / "ExtractedV82"
RESOURCES = ROOT / "Resources" / "RemodelV82"
MODELS = RESOURCES / "Models"
PALETTES = RESOURCES / "Palettes"


class RemodelTests(unittest.TestCase):
    def test_roster_and_sources(self):
        models = json.loads((SRC / "manifest.json").read_text(encoding="utf8"))["vehicleModels"]
        expected = {model["vehicleId"].removeprefix("v82_") for model in models}
        self.assertEqual(len(expected), 18)
        for directory, suffix in ((MODELS, ".fbx"), (PALETTES, ".json")):
            files = set(RESOURCES.rglob("*" + suffix))
            self.assertEqual(files, {directory / (key + suffix) for key in expected})
        for model in models:
            with self.subTest(model=model["vehicleId"]):
                key = model["vehicleId"].removeprefix("v82_")
                path = SRC / (model["vehicleId"] + ".obj")
                data = json.loads((PALETTES / (key + ".json")).read_text(encoding="utf8"))
                self.assertEqual(model["vehicleId"], data["id"])
                self.assertEqual(data["sourceSha256"], hashlib.sha256(path.read_bytes()).hexdigest())
                groups = load(path)
                self.assertEqual(len(groups), model["tmdParts"])
                self.assertEqual(sum(len(faces) for _, faces in groups.values()), model["triangles"])
                self.assertTrue(data["sourceGroups"])
                self.assertTrue(set(data["sourceGroups"]).issubset(groups))

    def test_geometry_and_pivots(self):
        for file in MODELS.glob("*.fbx"):
            with self.subTest(model=file.stem):
                raw = file.read_bytes()
                meta = json.loads((PALETTES / (file.stem + ".json")).read_text(encoding="utf8"))
                self.assertTrue(raw.startswith(b"Kaydara FBX Binary  \x00\x1a\x00"))
                self.assertEqual(hashlib.sha256(raw).hexdigest(), meta["fbxSha256"])
                self.assertTrue(0 < meta["triangles"] <= 125000)
                self.assertEqual(len(meta["dimensions"]), 3)
                self.assertTrue(all(math.isfinite(x) and x > 0 for x in meta["dimensions"]))
                count = {
                    "dakota_stunt_cycle": 3,
                    "goliath_halftrack": 2,
                    "moon_trekker": 6,
                    "livingston_truck": 6,
                    "grubb_dual_loader": 6,
                    "blue_burro_bus": 6,
                }.get(file.stem, 4)
                self.assertEqual(len(set(meta["roll"])), count)
                self.assertEqual(len(meta["roll"]), count)
                for wheel in meta["roll"]:
                    self.assertTrue(wheel.startswith("Wheel_"))
                    for node in (wheel, wheel.replace("Wheel_", "Axle_"), wheel + "_Geo"):
                        self.assertTrue(node.encode() + b"\x00\x01Model" in raw, node)

    def test_palette_for_preview(self):
        for file in PALETTES.glob("*.json"):
            with self.subTest(model=file.stem):
                materials = json.loads(file.read_text(encoding="utf8"))["materials"]
                self.assertGreater(len(materials), 1)
                self.assertEqual(len(materials), len({m["name"] for m in materials}))
                for mat in materials:
                    self.assertTrue(mat["name"])
                    self.assertEqual(len(mat["color"]), 4)
                    self.assertEqual(len(mat["emission"]), 3)
                    self.assertTrue(
                        all(0 <= v <= 1 for v in [*mat["color"], mat["metallic"], mat["smoothness"]])
                    )
                    self.assertTrue(all(math.isfinite(v) and v >= 0 for v in mat["emission"]))

    def test_glass_and_lights(self):
        for file in PALETTES.glob("*.json"):
            with self.subTest(model=file.stem):
                materials = json.loads(file.read_text(encoding="utf8"))["materials"]
                window = [m for m in materials if m["color"][3] < 1]
                self.assertTrue(window)
                for pane in window:
                    self.assertGreater(pane["color"][3], 0)
                    self.assertRegex(pane["name"].lower(), r"smoked|canopy")
                self.assertTrue(any(max(m["emission"]) > 1 for m in materials))
