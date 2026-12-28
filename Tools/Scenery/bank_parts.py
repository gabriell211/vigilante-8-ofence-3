"""Compose the local, initial-pose meshes of a supplied XOBF00 bank.

    bank = load_bank("v82_meteor_crater", sources["LEVELS"], sources["objects"])
    for index in bank.roots:
        parts = bank.compose(index)

Read the uploaded OBJ in its original triangle and vertex order to keep per-corner
paint aligned. Coordinates use Blender axes and the arena's 10,000 units/metre.
"""

from __future__ import annotations

import json
import re
import struct
from dataclasses import dataclass, replace
from math import cos, isfinite, sin, tau

END = 65535
IDENTITY = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
Point = tuple[float, float, float]
Matrix = tuple[Point, Point, Point]


def to_blender(native, divisor=10000):
    x, y, z = native
    return x / divisor, z / divisor, -y / divisor


def _product(a, b):
    return tuple(tuple(sum(x * y for x, y in zip(row, col)) for col in zip(*b)) for row in a)


def rotation_matrix(angles):
    """Float equivalent of native Y-X-Z rotations after the (X,Z,-Y) basis change."""
    x, y, z = (a * tau / 4096 for a in angles)
    pitch = ((1, 0, 0), (0, cos(x), -sin(x)), (0, sin(x), cos(x)))
    yaw = ((cos(y), sin(y), 0), (-sin(y), cos(y), 0), (0, 0, 1))
    roll = ((cos(z), 0, sin(z)), (0, 1, 0), (-sin(z), 0, cos(z)))
    return _product(_product(yaw, pitch), roll)


def transform_point(rotation, position, point):
    x, y, z = point
    return tuple(a * x + b * y + c * z + t for (a, b, c), t in zip(rotation, position))


@dataclass(frozen=True)
class Config:
    flag: int
    collider: int
    offset: tuple[int, int, int]
    angles: tuple[int, int, int]
    obj_id: int
    previous: int
    next: int

    @property
    def tmd(self):
        index = self.flag & 2047
        return None if index == 2047 else index


@dataclass(frozen=True)
class Part:
    tmd: int
    exponent: int
    vertices: tuple[Point, ...]
    faces: tuple[tuple[int, int, int], ...]
    config: int | None = None


@dataclass
class Bank:
    stage: str
    name: str
    configs: tuple[Config, ...]
    roots: tuple[int, ...]
    parts: dict[int, Part]
    divisor: float

    def compose(self, index):
        """Root pose is supplied by HEAD. Only descendants use config transforms."""
        if not 0 <= index < len(self.configs):
            raise ValueError(f"{self.stage}: invalid config {index}")
        parts = []
        seen = set()
        pending = [(index, IDENTITY, (0, 0, 0))]
        while pending:
            i, rotation, position = pending.pop()
            if i in seen:
                raise ValueError(f"{self.stage}: repeated hierarchy node {i}")
            seen.add(i)
            node = self.configs[i]
            # VigConfig uses 'next' for first child and 'previous' for its siblings.
            if i != index and node.previous != END:
                pending.append((node.previous, rotation, position))
            if node.flag & 0x8000 or (i != index and 255 < node.obj_id < 32768):
                continue
            if i != index:
                position = transform_point(rotation, position, to_blender(node.offset, self.divisor))
                rotation = _product(rotation, rotation_matrix(node.angles))
            part = self.parts.get(node.tmd)
            if part is not None:
                verts = (
                    part.vertices
                    if i == index
                    else tuple(transform_point(rotation, position, p) for p in part.vertices)
                )
                parts.append(replace(part, vertices=verts, config=i))
            if node.next != END:
                pending.append((node.next, rotation, position))
        return parts


def stage_info(stage, objects):
    key = "v82_" + stage.removeprefix("v82_")
    rows = json.loads(objects.read("manifest.json"))["stages"]
    matches = [r for r in rows if r["stageId"] == key]
    if len(matches) != 1:
        raise ValueError(f"Unknown or duplicate stage: {stage}")
    return matches[0]


def _read_configs(text):
    entries = text.split("  configContainers:\n", 1)[1].split("  pointerUnk1", 1)[0]
    configs = []
    for item in entries.split("  - flag: ")[1:]:
        item = item.replace("v3_1:", "offset:").replace("v3_2:", "angles:")
        flag, collider, x, y, z, rx, ry, rz, oid, sibling, child = map(int, re.findall(r"-?\d+", item))
        configs.append(Config(flag, collider, (x, y, z), (rx, ry, rz), oid, sibling, child))
    for c in configs:
        if any(i != END and not 0 <= i < len(configs) for i in (c.next, c.previous)):
            raise ValueError("Config link outside the bank")
    roots = []
    i = 0
    while i != END:
        if i in roots or not configs:
            raise ValueError("Invalid root config chain")
        roots.append(i)
        i = configs[i].previous
    return tuple(configs), tuple(roots)


def _read_parts(obj, text, info, divisor):
    section = text.split("  tmdList:\n", 1)[1].split("  cbbList:", 1)[0]
    records = section.split("  - vertices: ")[1:]
    if len(records) != info["tmdParts"]:
        raise ValueError("Unexpected TMD count")
    parts = {}
    start = 1
    faces_total = 0
    for block in obj.split("\ng ")[1:]:
        name, *lines = block.splitlines()
        group = re.fullmatch(re.escape(info["stageId"]) + r"_tmd_(\d+)", name)
        if not group:
            raise ValueError(f"Unexpected OBJ group {name}")
        index = int(group[1])
        if index in parts or index >= len(records):
            raise ValueError(f"Invalid TMD {index}")
        record = records[index]
        exponent = int(re.search(r"^    DAT_18: (\d+)", record, re.MULTILINE)[1])
        raw = bytes.fromhex(re.search(r"^    vertexStream: ([\da-fA-F]*)", record, re.MULTILINE)[1])
        # VigMesh scales vertices by 2^(8-DAT_18) / 16 in a 4096-unit
        # world. Undo the OBJ exporter's preview scale and Y inversion first.
        factor = 2 ** (16 - exponent) / divisor
        vertices, faces = [], []
        for line in lines:
            if line.startswith("v "):
                x, ny, z = (round(float(v) * 256) for v in line.split()[1:])
                if struct.unpack_from("<hhh", raw, len(vertices) * 8) != (x, -ny, z):
                    raise ValueError(f"{name}: OBJ vertex does not match XOBF00")
                vertices.append((x * factor, z * factor, ny * factor))
            elif line.startswith("f "):
                triangle = tuple(int(i) - start for i in line.split()[1:])
                if len(triangle) != 3 or min(triangle) < 0 or max(triangle) >= len(vertices):
                    raise ValueError(f"{name}: invalid OBJ triangle")
                faces.append(triangle)
        if len(vertices) != int(record.splitlines()[0]) or not faces:
            raise ValueError(f"{name}: incomplete mesh")
        parts[index] = Part(index, exponent, tuple(vertices), tuple(faces))
        start += len(vertices)
        faces_total += len(faces)
    expected = info["emittedGroups"], info["vertices"], info["triangles"]
    if (len(parts), start - 1, faces_total) != expected:
        raise ValueError("OBJ geometry counts disagree with manifest")
    return parts


def load_bank(stage, levels, objects, divisor=10000):
    """Take the LEVELS and objects archives returned by open_sources()."""
    if not isfinite(divisor) or divisor <= 0:
        raise ValueError("Expected positive world divisor")
    info = stage_info(stage, objects)
    text = levels.read(info["sourcePath"].split("/LEVELS/")[1]).decode("utf-8-sig")
    obj = objects.read(info["objPath"].split("/")[-1]).decode("utf-8-sig")
    configs, roots = _read_configs(text)
    parts = _read_parts(obj, text, info, divisor)
    name = re.search(r"^  m_Name: (.+)$", text, re.MULTILINE)
    return Bank(info["stageId"], name[1] if name else "", configs, roots, parts, divisor)
