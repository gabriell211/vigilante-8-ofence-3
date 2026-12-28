"""Validate V8D1 scene attachments against the paired V8M1 structure batches."""

import gzip
import math
import struct
import unittest
from pathlib import Path

SCENERY = Path(__file__).resolve().parents[1] / "Assets/Resources/Scenery"


def structure_count(path):
    """Read the packed triangle count after float32 filtering, not the OBJ count."""
    data = gzip.decompress(path.read_bytes())
    header = struct.Struct("<4s24s9shh12fH")
    magic, stage, *_, count = header.unpack_from(data)
    if magic != b"V8M1" or stage.rstrip(b"\0") != path.stem.encode():
        raise ValueError("Incorrect base arena")
    offset = header.size
    structures = []
    for _ in range(count):
        kind, width, height = struct.unpack_from("<BHH", data, offset)
        offset += 5 + width * height * 4
        vertices, triangles = struct.unpack_from("<II", data, offset)
        offset += 8 + vertices * 23 + triangles * 12
        if kind == 1:
            structures.append(triangles)
    if len(structures) != 1 or offset != len(data):
        raise ValueError("Missing or ambiguous V8M1 structure batch")
    return structures[0]


class RestoredDetailsTests(unittest.TestCase):
    def test_paired_detail_packages(self):
        expected = {p.name for p in (SCENERY / "Original").glob("*.bytes")}
        self.assertEqual(len(expected), 8)
        self.assertEqual({p.name for p in (SCENERY / "Details").glob("*.bytes")}, expected)
        for name in sorted(expected):
            with self.subTest(package=name):
                self.check_package(name)

    def check_package(self, name):
        base_faces = structure_count(SCENERY / "Original" / name)
        path = SCENERY / "Details" / name
        packed = path.read_bytes()
        self.assertEqual(packed[:10], bytes.fromhex("1f8b08000000000002ff"))
        data = memoryview(gzip.decompress(packed))
        offset = 0

        def read(size):
            nonlocal offset
            offset += size
            if offset > len(data):
                raise ValueError(f"Truncated V8D1 package in {name}")
            return data[offset - size : offset]

        def fields(fmt):
            record = struct.Struct("<" + fmt)
            return record.unpack(read(record.size))

        magic, stage, removed = fields("4s24sI")
        self.assertEqual((magic, stage.rstrip(b"\0")), (b"V8D1", path.stem.encode()))
        self.assertLess(removed, base_faces)
        last = -1
        for (face,) in struct.iter_unpack("<I", read(4 * removed)):
            self.assertGreater(face, last)
            self.assertLess(face, base_faces)
            last = face

        (models,) = fields("H")
        self.assertTrue(1 <= models <= 512)
        unique_faces = visible_faces = instances = 0
        for _ in range(models):
            (colors,) = fields("B")
            self.assertTrue(1 <= colors <= 64)
            read(colors * 6)
            label, points, faces = fields("12sHI")
            self.assertTrue(label.rstrip(b"\0"))
            self.assertGreaterEqual(points, 3)
            self.assertTrue(1 <= faces <= 40000)
            read(points * 6)
            for a, b, c, paint in struct.iter_unpack("<3HB", read(faces * 7)):
                if max(a, b, c) >= points or a == b or b == c or c == a or paint >= colors:
                    self.fail(f"Invalid triangle or palette slot in {label!r}")
            (copies,) = fields("H")
            self.assertTrue(1 <= copies <= 256)
            for pose in struct.iter_unpack("<7f", read(copies * 28)):
                self.assertTrue(all(abs(x) <= 32768 for x in pose[:3]))
                self.assertLess(abs(math.fsum(x * x for x in pose[3:]) - 1), 0.001)
            unique_faces += faces
            visible_faces += copies * faces
            instances += copies
        self.assertLessEqual(unique_faces, 600000)
        self.assertLessEqual(visible_faces, 4000000)
        self.assertLessEqual(instances, 2048)
        self.assertEqual(offset, len(data))
