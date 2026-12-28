"""Join supplied OBJ/HEAD instances with V8M1 triangle runs and XOBF damage states.

    python -B Tools/Scenery/bake_damage.py ../upload [--check]

Geometry in a variant is local to the initial HEAD pivot, in Unity coordinates.
Only the persistent replacement TMD belongs in this bank. The other child records
describe throwaway debris, particles, sounds, or later transitions.
"""

import argparse
import gzip
import re
import struct
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import numpy as np
from bake_source import OUT, VERTEX
from bank_parts import END, load_bank, rotation_matrix, stage_info, to_blender
from paint_source import surfaces
from placement_source import load_placements
from source_archives import open_sources
from world_source import ORDER, atlas, map_part

DEST = OUT.parent / "Damage"
PLANTS = {
    "Pine_1",
    "Pine_2",
    "Cypress_1",
    "AlleyTree_1",
    "Skinny",
    "SugarC_1",
    "SugarC_2",
    "Palm_1",
    "Palm_2",
    "Cactus1",
    "Cactus2",
    "Tree",
    "Tree2",
    "BushLarge",
    "BushSmalll",
}


def transitions(bank, index):
    """A 0xF node on the child chain replaces its parent, including empty states."""
    seen = {index}
    while True:
        i = bank.configs[index].next
        while i != END:
            if i in seen:
                raise ValueError("Cyclic damage state")
            seen.add(i)
            node = bank.configs[i]
            if node.flag >> 12 == 15:
                break
            i = node.previous
        if i == END:
            return
        yield i, node
        index = i


def geometry(surface, rotation, translation):
    result = np.zeros(surface.faces.shape, dtype=VERTEX)
    result["xyz"] = (surface.vertices @ rotation.T + translation)[:, (0, 2, 1)][surface.faces]
    result["uv"] = surface.uv
    result["rgb"] = surface.tint
    result = result[:, ::-1]
    a, b, c = result["xyz"].transpose(1, 0, 2)
    return result[np.any(np.cross(b - a, c - a) != 0, axis=1)]


def original_batch(stage):
    data = gzip.decompress((OUT / (stage + ".bytes")).read_bytes())
    header = struct.Struct("<4s24s9shh12fH")
    offset = header.size
    for _ in range(header.unpack_from(data)[-1]):
        kind, width, height = struct.unpack_from("<BHH", data, offset)
        offset += 5 + 4 * width * height
        points, faces = struct.unpack_from("<II", data, offset)
        offset += 8
        if kind == 1:
            verts = np.frombuffer(data, VERTEX, points, offset)
            indices = np.frombuffer(data, "<u4", faces * 3, offset + points * VERTEX.itemsize)
            return verts[indices.reshape(-1, 3)]
        offset += points * VERTEX.itemsize + faces * 12
    raise ValueError("Missing structure batch")


def plant_box(config, buffers, parts):
    # Type 1 CBB contains two signed native corners. Use the trunk instead of the
    # previous broad canopy plane. Slanted Palm_1 has a plane set, not a box.
    raw = buffers[config.collider] if config.collider >= 0 else b""
    if raw.startswith(b"\x01\x00"):
        x, y, z, a, b, c = struct.unpack_from("<6i", raw, 4)
        low = np.array([x, -b, z]) / 10000
        high = np.array([a, -y, c]) / 10000
    else:
        pts = np.vstack([p.vertices for p in parts])[:, (0, 2, 1)]
        low, high = pts.min(axis=0), pts.max(axis=0)
        stem = pts[pts[:, 1] <= low[1] + 0.5].mean(axis=0)
        low[[0, 2]] = stem[[0, 2]] - 0.85
        high[[0, 2]] = stem[[0, 2]] + 0.85
    if np.any(high <= low):
        raise ValueError("Empty plant hit box")
    return struct.pack("<6f", *((high + low) / 2), *(high - low))


def bake(stage, sources):
    info = stage_info(stage, sources["objects"])
    bank = load_bank(stage, sources["LEVELS"], sources["objects"])
    folder = Path(info["sourcePath"]).parent.name
    prefab = sources["LEVELS"].read(f"{folder}/XOBF00.prefab").decode("utf-8-sig")
    buffers = [
        bytes.fromhex(s)
        for s in re.findall(r"^  - buffer: ([0-9a-f]+)", prefab.split("  cbbList:\n", 1)[1], re.MULTILINE)
    ]
    paint = surfaces(prefab)
    sheet, rects = atlas(sources, folder, prefab)

    def surface(part):
        return map_part(part, paint[part.tmd], rects, len(sheet))

    source = original_batch(stage)
    offset = 0
    objects = []
    for p in load_placements(stage, sources):
        parts = bank.compose(p.config)
        if not parts:
            continue
        triangles = np.vstack([geometry(surface(part), np.array(p.rotation), p.position) for part in parts])
        faces = len(triangles)
        if not np.array_equal(source[offset : offset + faces], triangles):
            raise ValueError(f"Unexpected V8M1 triangle order at {stage} HEAD {p.head_index}")
        offset += faces
        box = plant_box(bank.configs[p.config], buffers, parts) if p.name in PLANTS else b""
        objects.append((p, faces, box))
    if offset != len(source):
        raise ValueError(f"{stage}: unowned triangles")

    out = BytesIO()
    groups = sorted({p.config for p, _, _ in objects})
    out.write(struct.pack("<4s24sHH", b"V8B1", stage.encode(), len(objects), len(groups)))
    for index in groups:
        states = list(transitions(bank, index))
        out.write(struct.pack("<HB", index, len(states)))
        rotation, position = np.eye(3), np.zeros(3)
        for cid, node in states:
            position += rotation @ to_blender(node.offset)
            rotation = rotation @ rotation_matrix(node.angles)
            delay = 0 if node.obj_id == 0xAAAA else node.obj_id
            out.write(
                struct.pack("<HHhh", cid, delay, node.tmd if node.tmd is not None else -1, node.collider)
            )
            if node.tmd is None:
                continue
            mesh = surface(replace(bank.parts[node.tmd], config=cid))
            triangles = geometry(mesh, rotation, position)
            verts, indices = np.unique(triangles, return_inverse=True)
            if not len(triangles):
                raise ValueError(f"Empty damage mesh at {stage} config {cid}")
            out.write(struct.pack("<II", len(verts), len(triangles)))
            out.write(verts.tobytes())
            out.write(indices.astype("<u4").tobytes())
    for p, faces, box in objects:
        x, y, z = p.position
        out.write(
            struct.pack(
                "<32sHhHBbIH3f3hHB",
                p.name.encode(),
                p.head_index,
                p.object_id,
                p.config,
                p.kind,
                p.tag,
                p.flags,
                p.health,
                x,
                z,
                y,
                *p.angles,
                faces,
                bool(box),
            )
        )
        out.write(box)
    return out.getvalue(), len(objects)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("sources", nargs="+", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    with open_sources(*args.sources, require_scenes=True) as sources:
        for stage in ORDER:
            data, count = bake(stage, sources)
            path = DEST / (stage + ".bytes")
            if args.check:
                if gzip.decompress(path.read_bytes()) != data:
                    raise ValueError(f"Outdated arena damage: {stage}")
            else:
                DEST.mkdir(exist_ok=True)
                packed = gzip.compress(data, compresslevel=9, mtime=0)
                path.write_bytes(packed[:9] + b"\xff" + packed[10:])
            print(stage, count, "objects,", path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
