"""Read the grouped, absolute-index OBJ files from the unmodified vehicle export."""

import math
from pathlib import Path


def load(path):
    groups = {}
    verts = []
    offset = 0
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        tokens = line.split()
        if not tokens or tokens[0].startswith("#") or tokens[0] == "o":
            continue
        if tokens[0] == "g":
            index = int(tokens[1].split("_")[-1])
            if index in groups:
                raise ValueError(f"Duplicate group in {path}")
            if groups:
                offset += len(verts)
            verts, faces = groups[index] = ([], [])
        elif tokens[0] == "v" and groups:
            p = tuple(map(float, tokens[1:]))
            if len(p) != 3 or not all(math.isfinite(v) for v in p):
                raise ValueError(f"Invalid vertex in {path}")
            verts.append(p)
        elif tokens[0] == "f" and groups:
            ids = tuple(int(i) - offset - 1 for i in tokens[1:])
            if len(ids) != 3 or not all(0 <= i < len(verts) for i in ids):
                raise ValueError(f"Invalid indices in {path}")
            faces.append(ids)
        else:
            raise ValueError(f"Unexpected data in {path}")
    if not groups or any(not v or not f for v, f in groups.values()):
        raise ValueError(f"Empty group in {path}")
    return groups
