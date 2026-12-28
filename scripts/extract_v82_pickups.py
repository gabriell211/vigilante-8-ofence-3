"""Extract the eight V82 pickup distributions. No model, texture or scene is emitted.

Source references under LegacySources/Vigilante2Unity/Assets/Scripts:
Importers/IMP_OBJ.cs 96–117,244–300 (big-endian HEAD, placement and groups),
GameManager.cs 971,2487–2527,3367–3393,4507–4575,4596–4628 (item table,
eligible groups, quotas and draws), Pickup.cs 132–194 (weapon tags and delay).
"""
from __future__ import annotations

import argparse
import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path

from audit_legacy_v82_scene_layouts import STAGES, git_blob_sha
from audit_v82_scene_mesh_references import meta_guid

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = Path("LegacySources/Vigilante2Unity/Assets")
OUTPUT = Path("Assets/Scripts/Gameplay/V82PickupLayout.Data.cs")
HEAD = struct.Struct(">8sIBBhIiiihhhhhI")
# Index in the draw table corresponds to flag bit 18 + index.
DRAW = (9, 3, 4, 2, 0, 7, 8, 12, 10, 11, 14, 13, 15, 6)
DIVISOR = 10000


@dataclass(frozen=True)
class Point:
    group: int
    xyz: tuple[int, int, int]
    angles: tuple[int, int, int]
    pickups: int
    weapons: int
    fixed: bool
    blocked: bool
    alternative: bool


@dataclass(frozen=True)
class Layout:
    quotas: tuple[int, int, int]
    interval: int
    standalone: bool
    embedded: bool
    points: tuple[Point, ...]
    fixed: tuple[Point, ...]


def unique(pattern: str, text: str) -> str:
    matches = re.findall(pattern, text, re.MULTILINE)
    if len(matches) != 1:
        raise ValueError(f"Missing or ambiguous source field: {pattern}")
    return matches[0]


def distribution(flags: int) -> tuple[int, int]:
    candidates = flags >> 18
    pickups = sum(1 << item for i, item in enumerate(DRAW) if candidates & (1 << i))
    return pickups, (flags >> 24) & 0xfe


def read_point(data: bytes, names: set[bytes], heads: dict[int, bool]) -> Point | None:
    if len(data) < HEAD.size:
        raise ValueError("Short OBJ header")
    magic, size, tag, kind, group, flags, x, y, z, rx, ry, rz, bank, item, value = HEAD.unpack_from(data)
    end = size + 12
    if magic != b"OBJ HEAD" or not HEAD.size <= end <= len(data):
        raise ValueError("Bad HEAD chunk")
    if data[HEAD.size:end] not in names:
        return None
    fixed = kind == 0
    # A subset of pickup-looking records are camera targets or placeholders.
    # The refill loop only visits type 5 sources with IDs >31 and an allowed item.
    if not fixed and (kind != 5 or group <= 31 or not flags >> 18):
        return None
    if bank != 1 or tag or value or item not in (*DRAW, 5):
        raise ValueError(f"Unsupported pickup configuration in group {group}")
    alternative = blocked = False
    if fixed:
        if item not in DRAW:
            raise ValueError("A fixed mystery item needs separate handling")
        pickups = 1 << item
        weapons = 1 << (DRAW.index(item) - 6) if DRAW.index(item) >= 7 else 0
    else:
        pickups, weapons = distribution(flags)
        alternative = group in heads
        # IMP_OBJ clears 0x8000 on load. Only bit 1 of the head is initially
        # relevant to the available-group check, even when child flags differ.
        blocked = heads.setdefault(group, bool(flags & 2))
    return Point(group, (x, 0x100000 - y, z), (rx, ry, rz),
                 pickups, weapons, fixed, blocked, alternative)


def read_scene(text: str, guid: str, names: set[bytes]) -> tuple:
    managers = [part for part in text.split("\n--- ") if part.startswith("!u!114 ") and
                re.search(r"^  m_Script: .*guid: " + re.escape(guid) + ",", part, re.MULTILINE)]
    if len(managers) != 1:
        raise ValueError("Expected exactly one archived LevelManager")
    manager = managers[0]
    limits = struct.unpack("<8H", bytes.fromhex(unique(r"^  DAT_C18: ([a-fA-F0-9]{32})$", manager)))
    records = unique(r"^  objData:\n((?:  - buffer: [^\n]+\n)+)", manager)
    heads, points, fixed = {}, [], []
    for row in records.splitlines():
        point = read_point(bytes.fromhex(row.split(": ", 1)[1]), names, heads)
        if point:
            (fixed if point.fixed else points).append(point)
    if not points or not any(p.weapons for p in points):
        raise ValueError("Missing weapon distribution")
    return (limits[1], limits[2], limits[4]), tuple(points), tuple(fixed)


def verify_terrain(root: Path, entry: dict, points: tuple[Point, ...]) -> None:
    path = root / entry["sourcePath"]
    if git_blob_sha(path) != entry["sourceGitBlobSha"]:
        raise ValueError(f"Terrain source mismatch: {path}")
    bounds = path.read_text().split("\n  m_LocalAABB:\n", 1)[1]
    for axis, index in (("x", 0), ("z", 2)):
        center, extent = (float(unique(r"^    m_" + field + r": .*\b" + axis +
                                      r": ([^,}]+)", bounds)) for field in ("Center", "Extent"))
        if not all(abs(p.xyz[index] / DIVISOR - center) <= extent for p in points):
            raise ValueError(f"Pickup outside native {axis} bounds: {path}")


def extract(root: Path = ROOT) -> dict[str, Layout]:
    source = root / ARCHIVE
    scripts = source / "Scripts"
    manager = (scripts / "GameManager.cs").read_text()
    draw = unique(r"DAT_63FA4 = \{ ([\d, ]+) \};", manager)
    if tuple(map(int, draw.split(",")))[:len(DRAW)] != DRAW:
        raise ValueError("Pickup draw table changed")
    if int(unique(r"public int translateFactor = (\d+);", manager)) != DIVISOR:
        raise ValueError("Native source scale changed")
    guid = meta_guid((scripts / "LevelManager.cs.meta").read_text())
    names = {name.encode() for name in re.findall(r'\("([^"]+)", typeof\(Pickup\)\)',
                                                (scripts / "Utilities.cs").read_text())}
    terrain = json.loads((root / "Assets/GameContent/LegacyTerrainV82/manifest.json").read_text())
    meshes = {row["stageId"]: row for row in terrain["terrains"]}
    if set(STAGES) - meshes.keys() != set(terrain["missingTerrainSource"]):
        raise ValueError("Unexpected standalone inventory")
    embedded = {row["stageId"] for row in terrain["sceneOnlyTerrains"]}
    if embedded != set(STAGES) - meshes.keys():
        raise ValueError("Unexpected embedded inventory")
    result = {}
    for stage, (relative, expected) in sorted(STAGES.items()):
        path = source / "Levels" / relative
        if git_blob_sha(path) != expected:
            raise ValueError(f"Scene source mismatch: {stage}")
        quotas, points, fixed = read_scene(path.read_text(), guid, names)
        if stage in meshes:
            verify_terrain(root, meshes[stage], points + fixed)
        level = source / "LEVELS" / path.stem / "Scripts"
        script, = (s for s in level.glob("*.cs") if s.stem.upper() == path.stem)
        interval = int(unique(r"FUN_34B34\(\);\s*GameManager.instance.FUN_30CB0\(this, (\d+)\);",
                              script.read_text()))
        result[stage] = Layout(quotas, interval, stage in meshes, stage in embedded, points, fixed)
    return result


def render(layouts: dict[str, Layout]) -> str:
    lines = [
        "// Generated from verified functional pickup data by scripts/extract_v82_pickups.py.",
        "using System;", "using System.Collections.Generic;", "",
        "namespace Vigilante8.Gameplay", "{", "    public sealed partial class V82PickupLayout", "    {",
        "        private static readonly Dictionary<string, V82PickupLayout> Stages =",
        "            new Dictionary<string, V82PickupLayout>(StringComparer.Ordinal)", "            {",
    ]
    for stage, layout in layouts.items():
        limits = ", ".join(map(str, (*layout.quotas, layout.interval)))
        flags = ", ".join(str(flag).lower() for flag in (layout.standalone, layout.embedded))
        lines.append(f'                ["{stage}"] = new V82PickupLayout({limits}, {flags},')
        for fixed, rows in ((False, layout.points), (True, layout.fixed)):
            lines.append("                    new V82PickupPoint[] {")
            for point in rows:
                fields = [str(point.group), *map(str, point.xyz),
                          f"0x{point.pickups:04x}", f"0x{point.weapons:02x}"]
                if any(point.angles):
                    fields.extend(map(str, point.angles))
                for flag, name in ((point.alternative, "alternative"), (point.blocked, "blocked"),
                                   (fixed, "fixedItem")):
                    if flag:
                        fields.append(name + ": true")
                lines.append(f'                        new V82PickupPoint({", ".join(fields)}),')
            lines.append("                    }" + (")," if fixed else ","))
    return "\n".join(lines + ["            };", "    }", "}", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare without rewriting")
    args = parser.parse_args()
    layouts = extract()
    output = render(layouts).encode()
    if args.check:
        if not (ROOT / OUTPUT).exists() or output != (ROOT / OUTPUT).read_bytes():
            raise SystemExit(f"{OUTPUT} needs regeneration")
    else:
        (ROOT / OUTPUT).write_bytes(output)
    for stage, layout in layouts.items():
        print(stage, len(layout.points), "candidates,", len(layout.fixed), "fixed")
