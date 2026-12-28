"""Initial scene placements from LevelManager's uploaded objData/OBJ HEAD records.

Use the same XOBF slot resolution as the runtime. Unity editor Transform positions
and preview VigMesh components are unrelated to this object list. This does not
simulate individual gameplay scripts, damage, animation or deferred spawns.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass

if __package__:
    from .bank_parts import Matrix, Point, rotation_matrix, stage_info, to_blender
else:
    from bank_parts import Matrix, Point, rotation_matrix, stage_info, to_blender


@dataclass(frozen=True)
class Placement:
    config: int
    position: Point
    rotation: Matrix
    name: str
    object_id: int = 0
    kind: int = 0
    flags: int = 0
    angles: tuple[int, int, int] = (0, 0, 0)
    health: int = 0
    head_index: int = -1
    tag: int = 0


_HEAD = struct.Struct(">bBhIiiihhhhhI")


def _entries(text, key):
    header = f"\n  {key}:\n"
    if text.count(header) != 1:
        raise ValueError(f"Expected a unique {key} list")
    block = re.compile(r"(?:  - [^\n]+\n)+").match(text, text.index(header) + len(header))
    if not block:
        raise ValueError(f"Missing entries in {key}")
    return block[0].splitlines()


def _head(buffer):
    if not buffer.startswith(b"OBJ "):
        raise ValueError("Invalid level object signature")
    pos = 4
    while pos + 8 <= len(buffer):
        key, size = struct.unpack_from(">4sI", buffer, pos)
        pos += 8
        if size > len(buffer) - pos:
            raise ValueError("Truncated object record")
        if key == b"HEAD":
            if size < _HEAD.size:
                raise ValueError("Truncated HEAD")
            return buffer[pos : pos + size]
        pos += size + size % 2
    raise ValueError("Missing HEAD in objData")


def load_placements(stage, sources, divisor=10000):
    """Read every directly instantiated XOBF00 object, in scene order."""
    info = stage_info(stage, sources["objects"])
    scene_path = info["sourceScenePath"].split("/Levels/")[1]
    meta_path = info["sourcePath"].split("/LEVELS/")[1] + ".meta"
    scene = sources["Levels"].read(scene_path).decode("utf-8-sig")
    meta = sources["LEVELS"].read(meta_path).decode("utf-8-sig")
    guid = re.search(r"^guid: ([\da-f]{32})$", meta, re.MULTILINE)
    if not guid:
        raise ValueError(f"Missing XOBF00 GUID in {meta_path}")
    # IMP_OBJ adds 42 to each signed bank number before indexing xobfList.
    matches = [i - 42 for i, row in enumerate(_entries(scene, "xobfList")) if guid[1] in row]
    if len(matches) != 1:
        raise ValueError(f"Missing or ambiguous XOBF00 slot in {scene_path}")
    placements = []
    for head_index, entry in enumerate(_entries(scene, "objData")):
        data = _head(bytes.fromhex(entry.removeprefix("  - buffer: ")))
        tag, kind, oid, flags, x, y, z, rx, ry, rz, slot, index, health = _HEAD.unpack_from(data)
        # Kinds 5/6 are spawn references and logic points, not initial meshes.
        if slot != matches[0] or kind not in (0, 2, 3, 4):
            continue
        if index < 0:
            raise ValueError(f"Invalid configuration in {scene_path}")
        position = to_blender((x, y - 0x100000, z), divisor)
        angles = (rx, ry, rz)
        name = data[_HEAD.size :].rstrip(b"\0").decode("ascii")
        placements.append(
            Placement(
                index,
                position,
                rotation_matrix(angles),
                name,
                oid,
                kind,
                flags,
                angles,
                health & 0xFFFF,
                head_index,
                tag,
            )
        )
    return placements
