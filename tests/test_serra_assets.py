"""Fast checks for the preview assets on CI hosts without Blender."""
import json
import unittest
from pathlib import Path


class SerraAssetTests(unittest.TestCase):
    root = Path(__file__).resolve().parents[1]
    art = root / "Assets" / "Art" / "Serra"

    def test_binary_models_and_wheel_nodes(self):
        for stem in ("BrasaGT", "SerraSeca"):
            with self.subTest(stem=stem):
                content = (self.art / f"{stem}.fbx").read_bytes()
                self.assertTrue(content.startswith(b"Kaydara FBX Binary  \x00\x1a\x00"))
                if stem == "BrasaGT":
                    for suffix in (b"FL", b"FR", b"RL", b"RR"):
                        for prefix in (b"Axle_", b"Wheel_"):
                            self.assertIn(prefix + suffix + b"\x00\x01Model", content)
                else:
                    self.assertIn(b"Highway - asphalt", content)

    def test_material_contract(self):
        colors = json.loads((self.art / "palette.json").read_text(encoding="utf-8"))["materials"]
        names = {c["name"] for c in colors}
        self.assertEqual(len(names), len(colors))
        self.assertTrue({"Brasa_Copper", "GT_Brake", "Serra_Arenito", "Highway Basalt and bitumen"} <= names)
        for color in colors:
            with self.subTest(name=color["name"]):
                self.assertEqual(len(color["color"]), 4)
                self.assertEqual(len(color["emission"]), 3)
                for v in [*color["color"], color["metallic"], color["smoothness"]]:
                    self.assertTrue(0 <= v <= 1)
                self.assertTrue(all(0 <= v < float("inf") for v in color["emission"]))
