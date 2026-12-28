"""Cross-check HEAD identity, linked meshes, replacement stages and solid proxies."""

import gzip
import json
import math
import re
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENERY = ROOT / "Assets/Resources/Scenery"
MANIFEST = ROOT / "Assets/GameContent/ExtractedStageObjectsV82/manifest.json"


def base_count(name):
    data = gzip.decompress((SCENERY / "Original" / name).read_bytes())
    offset = struct.calcsize("<4s24s9shh12fH")
    while offset < len(data):
        layer, w, h = struct.unpack_from("<BHH", data, offset)
        offset += 5 + w * h * 4
        points, faces = struct.unpack_from("<II", data, offset)
        if layer == 1:
            return faces
        offset += 8 + points * 23 + faces * 12
    raise ValueError(name)


def extras(name, directory="Details"):
    packed = (SCENERY / directory / name).read_bytes()
    data = gzip.decompress(packed)
    magic, stage, count = struct.unpack_from("<4s24sI", data)
    if stage.rstrip(b"\0") != Path(name).stem.encode():
        raise ValueError("Mismatched detail stage")
    if directory == "Architecture" and (magic != b"V8A1" or count or len(packed) > 1024 * 1024):
        raise ValueError("Invalid architecture header")
    hidden = set(struct.unpack_from(f"<{count}I", data, 32))
    offset = 32 + count * 4
    (models,) = struct.unpack_from("<H", data, offset)
    offset += 2
    poses = []
    total = 0
    for _ in range(models):
        palette = data[offset]
        offset += 1 + 6 * palette
        _, v, t = struct.unpack_from("<12sHI", data, offset)
        offset += 18 + v * 6
        if not (1 <= palette <= 64 and v >= 3 and 1 <= t <= 40000):
            raise ValueError("Invalid geometry record")
        for a, b, c, color in struct.iter_unpack("<3HB", data[offset : offset + t * 7]):
            if max(a, b, c) >= v or color >= palette:
                raise ValueError("Invalid attachment index")
        total += t
        offset += t * 7
        (copies,) = struct.unpack_from("<H", data, offset)
        offset += 2
        for _ in range(copies):
            pose = struct.unpack_from("<7f", data, offset)
            if not abs(sum(n * n for n in pose[3:]) - 1) < 0.001:
                raise ValueError("Invalid attachment rotation")
            poses.append(pose)
            offset += 28
    if not poses or offset != len(data) or (directory == "Architecture" and total > 250000):
        raise ValueError("Unexpected attachment size")
    return hidden, poses


def orientation(angles):
    x, y, z = (-angles[0], angles[1], -angles[2])
    sx, sy, sz = (math.sin(a * math.pi / 4096) for a in (x, y, z))
    cx, cy, cz = (math.cos(a * math.pi / 4096) for a in (x, y, z))
    return (
        cy * sx * cz + sy * cx * sz,
        sy * cx * cz - cy * sx * sz,
        cy * cx * sz - sy * sx * cz,
        cy * cx * cz + sy * sx * sz,
    )


def damage_states(configs, root):
    """Check the native variant chain independently of the bake code."""
    visited = {root}
    item = configs[root][-1]
    while item != 65535:
        if item in visited:
            raise ValueError("Cycle in source configurations")
        visited.add(item)
        flag, collider, delay, sibling, child = configs[item]
        if flag >> 12 != 15:
            item = sibling
            continue
        tmd = flag & 2047
        yield item, (0 if delay == 43690 else delay), (-1 if tmd == 2047 else tmd), collider
        item = child


class ArenaDamageTests(unittest.TestCase):
    def test_all_arena_objects(self):
        manifest = json.loads(MANIFEST.read_text("utf-8"))["stages"]
        names = {row["stageId"].removeprefix("v82_") for row in manifest}
        for folder in ("Damage", "Architecture"):
            self.assertEqual({p.stem for p in (SCENERY / folder).glob("*.bytes")}, names)
        totals = [0, 0, 0, 0]
        for row in manifest:
            with self.subTest(stage=row["stageId"]):
                actual = self.check_stage(row)
                totals = [a + b for a, b in zip(totals, actual)]
        # Registered, transition-capable, two-stage, detail-only plants.
        self.assertEqual(totals, [864, 752, 71, 206])

    def check_stage(self, row):
        key = row["stageId"].removeprefix("v82_")
        name = key + ".bytes"
        src = (ROOT / row["sourceScenePath"]).read_text("utf-8-sig")
        blocks = re.match(r"(?:  - buffer: [a-f0-9]+\n)+", src.split("  objData:\n")[1])[0]
        heads = [bytes.fromhex(line.split(": ")[1]) for line in blocks.splitlines()]
        prefab = (ROOT / row["sourcePath"]).read_text("utf-8-sig")
        records = prefab.split("  configContainers:\n")[1].split("  pointerUnk1")[0]
        configs = [
            tuple(map(int, entry))
            for entry in re.findall(
                r"- flag: (\d+)\n    colliderID: (-?\d+)\n(?:    v3_\d: .+\n){2}"
                r"    objID: (\d+)\n    previous: (\d+)\n    next: (\d+)",
                records,
            )
        ]
        data = gzip.decompress((SCENERY / "Damage" / name).read_bytes())
        offset = 0

        def read(fmt):
            nonlocal offset
            spec = struct.Struct("<" + fmt)
            values = spec.unpack_from(data, offset)
            offset += spec.size
            return values

        magic, stage, count, groups = read("4s24sHH")
        self.assertEqual((magic, stage.rstrip(b"\0")), (b"V8B1", key.encode()))
        variants = {}
        for _ in range(groups):
            config, states = read("HB")
            self.assertNotIn(config, variants)
            self.assertLessEqual(states, 2)
            variants[config] = states
            expected = list(damage_states(configs, config))
            self.assertEqual(states, len(expected))
            for state in expected:
                index, ticks, tmd, collider = read("HHhh")
                self.assertEqual((index, ticks, tmd, collider), state)
                self.assertLessEqual(ticks, 360)
                if tmd == -1:
                    continue
                self.assertTrue(0 <= tmd < row["tmdParts"])
                nv, nt = read("II")
                self.assertTrue(nv >= 3 and nt > 0)
                for _ in range(nv):
                    x, y, z, u, v, *_ = read("5f3B")
                    self.assertTrue(max(abs(x), abs(y), abs(z)) < 32768 and 0 <= u <= 1 and 0 <= v <= 1)
                self.assertLess(max(read(f"{nt * 3}I")), nv)
        removed, poses = extras(name)
        _, architecture = extras(name, "Architecture")
        poses.extend(architecture)
        self.assertLessEqual(len(poses), 2048)
        start = 0
        previous = -1
        linked = set()
        plants = set()
        pivots = {}
        changed = twice = 0
        for _ in range(count):
            label, head, oid, config, kind, tag, flags, hp, x, y, z, rx, ry, rz, faces, box = read(
                "32sHhHBbIH3f3hHB"
            )
            self.assertGreater(head, previous)
            previous = head
            record = heads[head]
            self.assertEqual(record[:8], b"OBJ HEAD")
            size = int.from_bytes(record[8:12], "big")
            fields = struct.unpack_from(">bBhIiiihhhhhI", record, 12)
            self.assertEqual(fields[:4], (tag, kind, oid, flags))
            self.assertEqual(fields[7:12], (rx, ry, rz, 0, config))
            self.assertEqual(fields[-1] & 65535, hp)
            self.assertEqual(label.rstrip(b"\0"), record[46 : 12 + size].rstrip(b"\0"))
            px, py, pz = fields[4:7]
            self.assertLess(math.dist((x, y, z), (px / 10000, (0x100000 - py) / 10000, pz / 10000)), 0.001)
            pivots[head] = ((x, y, z), orientation((rx, ry, rz)))
            hidden = all(f in removed for f in range(start, start + faces))
            self.assertEqual(bool(box), hidden)
            if box:
                plants.add(head)
                self.assertGreater(min(read("6f")[3:]), 0)
            start += faces
            changed += int(variants[config] > 0)
            twice += int(variants[config] == 2)
        self.assertEqual(offset, len(data))
        self.assertEqual(start, base_count(name))
        for pose in poses:
            candidates = [
                (abs(sum(a * b for a, b in zip(q, pose[3:]))), h)
                for h, (p, q) in pivots.items()
                if math.dist(p, pose[:3]) < 0.002
            ]
            self.assertTrue(candidates)
            if len(candidates) > 1:
                self.assertEqual(sum(score > 0.9999 for score, _ in candidates), 1)
            linked.add(max(candidates)[1])
        self.assertFalse(plants - linked)
        return count, changed, twice, len(plants)
