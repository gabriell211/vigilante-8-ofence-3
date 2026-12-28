"""Check runtime resources and independent gallery packaging without a GPU."""

import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from Tools.RemodelV82 import web_preview

ASSETS = Path(__file__).resolve().parents[1] / "Assets"
GARAGE = ASSETS / "Resources/RemodelV82"


def jpeg_size(path):
    raw = path.read_bytes()
    if raw[:2] != b"\xff\xd8" or raw[-2:] != b"\xff\xd9":
        raise ValueError(f"Invalid JPEG: {path}")
    pos = 2
    while pos + 9 < len(raw) and raw[pos] == 255:
        size = int.from_bytes(raw[pos + 2 : pos + 4], "big")
        if size < 2 or pos + size + 2 > len(raw):
            break
        if raw[pos + 1] in (192, 194):
            return (
                int.from_bytes(raw[pos + 7 : pos + 9], "big"),
                int.from_bytes(raw[pos + 5 : pos + 7], "big"),
            )
        pos += size + 2
    raise ValueError(f"Missing JPEG frame: {path}")


class GarageSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        roster = json.loads((ASSETS / "Resources/Catalog/roster.json").read_bytes())
        cls.keys = {v["id"][4:] for v in roster["vehicles"] if v["game"] == "v82"}

    def test_distinct_pictures_for_each_car_and_helmet(self):
        self.assertEqual(len(self.keys), 18)
        for group, expected in (("Renders", (1200, 720)), ("Helmets", (560, 700))):
            files = list((GARAGE / group).glob("*.jpg"))
            self.assertEqual({p.stem for p in files}, self.keys)
            self.assertEqual(
                len({hashlib.sha256(p.read_bytes()).digest() for p in files}), 18
            )
            for path in files:
                with self.subTest(name=path.name):
                    self.assertEqual(jpeg_size(path), expected)
        self.assertEqual(jpeg_size(GARAGE / "Hangar.jpg"), (1600, 900))

    def test_renderable_entries_and_ratings_match_the_vehicle_catalog(self):
        loader = (ASSETS / "Scripts/Gameplay/ShowroomRemodel.cs").read_text("utf-8")
        self.assertEqual(set(re.findall(r'"v82_(\w+)"', loader)), self.keys)
        self.assertEqual(set(web_preview.ratings()), {"v82_" + k for k in self.keys})
        for k in self.keys:
            palette = json.loads((GARAGE / "Palettes" / f"{k}.json").read_bytes())
            body = {k + "_enamel", k + "_pearl", f"{k} coachwork {k}"}
            self.assertEqual(
                sum(m["name"].lower() in body for m in palette["materials"]), 1, k
            )

    def test_stylesheet_resources_resolve(self):
        style = (GARAGE / "Garage.uss").read_text("utf-8")
        resources = re.findall(r'resource\("([^"]+)"\)', style)
        self.assertGreaterEqual(len(resources), 2)
        for name in resources:
            self.assertEqual(len(list(GARAGE.parent.glob(name + ".*"))), 1, name)

    def test_web_preview_rejects_corrupt_glb_without_overwriting_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "preview.html"
            out.write_bytes(b"old")
            for key in self.keys:
                (root / key).mkdir()
                (root / key / f"{key}.glb").write_bytes(b"glTF")
            with self.assertRaises(ValueError):
                web_preview.build(root, out)
            self.assertEqual(out.read_bytes(), b"old")
