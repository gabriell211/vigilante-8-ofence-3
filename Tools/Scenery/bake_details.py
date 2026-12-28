"""Bake visible local attachments from the Blender files as linked Unity geometry.

Use with Blender 4.3 in background mode. This reads the project's own saved
files without auto-executing scripts and verifies the source batch first.
"""

import argparse
import gzip
import struct
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bake_source import OUT, encode, starting_grid
from source_archives import open_sources
from world_source import ORDER, World

DEST = OUT.parent / "Details"


def palette(mat):
    node = mat.node_tree.nodes.get("Principled BSDF")

    def value(name):
        return node.inputs[name].default_value

    rgb = [round(255 * max(0, min(float(c), 1)) ** (1 / 2.2)) for c in mat.diffuse_color[:3]]
    return bytes(
        rgb
        + [
            round(value("Metallic") * 255),
            round((1 - value("Roughness")) * 255),
            min(255, round(value("Emission Strength"))),
        ]
    )


def muted_faces(world):
    owners = [o for o in bpy.data.objects if o.type == "EMPTY" and o.get("origem") == "HEAD"]
    offset = 0
    discard = []
    for item in world.structures:
        if item.junction:
            continue
        p = item.source
        matches = [
            o
            for o in owners
            if o["config"] == p.config and max(abs(a - b) for a, b in zip(o.location, p.position)) < 0.002
        ]
        if not matches:
            raise ValueError(f"Missing pivot {p.name}")
        root = matches[0]
        owners.remove(root)
        for part in item.pieces:
            actor = next(o for o in root.children if o.type == "MESH" and o.data.name.startswith(part.label))
            mask = next((m for m in actor.modifiers if m.type == "MASK"), None)
            if mask:
                layer = actor.vertex_groups[mask.vertex_group].index
                visible = [
                    any(g.group == layer and g.weight > 0.5 for g in v.groups) for v in actor.data.vertices
                ]
            coords = item.world(part)[:, (0, 2, 1)].astype(np.float32)[part.faces]
            a, b, c = coords.transpose(1, 0, 2)
            for valid, face in zip(np.any(np.cross(b - a, c - a) != 0, axis=1), part.faces):
                if not valid:
                    continue
                if actor.hide_render or (mask and not all(visible[k] for k in face)):
                    discard.append(offset)
                offset += 1
    if owners:
        raise ValueError("Extra HEAD pivot in scene")
    return discard


def models(geom, instances, code):
    colors = bytes([len(geom.materials)]) + b"".join(palette(m) for m in geom.materials)
    xyz = np.empty((len(geom.vertices), 3), np.float32)
    geom.vertices.foreach_get("co", xyz.ravel())
    xyz = np.rint(xyz * 100).astype(np.int32)
    if np.abs(xyz).max() >= 32767:
        raise ValueError("Detail exceeds local centimetre range")
    tris = geom.loop_triangles
    ids = np.empty((len(tris), 3), np.int32)
    mats = np.empty(len(tris), np.int32)
    tris.foreach_get("vertices", ids.ravel())
    tris.foreach_get("material_index", mats)
    a, b, c = xyz[ids].transpose(1, 0, 2)
    good = np.any(np.cross(b - a, c - a) != 0, axis=1)
    ids, mats = ids[good], mats[good]
    poses = bytearray(struct.pack("<H", len(instances)))
    for obj in instances:
        pos, q, scale = obj.matrix_world.decompose()
        if max(abs(v - 1) for v in scale) > 1.0e-4:
            raise ValueError("Unexpected local scale")
        poses += struct.pack("<7f", pos.x, pos.z, pos.y, -q.x, -q.z, -q.y, q.w)
    # Limit each chunk to 60k positions even for fully disconnected leaves.
    for part, start in enumerate(range(0, len(ids), 20000)):
        selection = ids[start : start + 20000]
        used, inv = np.unique(selection, return_inverse=True)
        out = np.zeros(len(selection), [("tri", "<3u2"), ("color", "u1")])
        out["tri"] = inv.reshape(-1, 3)
        out["color"] = mats[start : start + 20000]
        header = struct.pack("<12sHI", f"D{code:03d}_{part}".encode(), len(used), len(selection))
        yield colors + header + xyz[used].astype("<i2").tobytes() + out.tobytes() + poses


def bake(world, folder):
    primary = OUT / (world.key + ".bytes")
    if gzip.decompress(primary.read_bytes()) != gzip.decompress(encode(world, starting_grid(world))):
        raise ValueError("Base arena must be regenerated first")
    bpy.ops.wm.open_mainfile(filepath=str(folder / (world.key + ".blend")), load_ui=False, use_scripts=False)
    bpy.context.view_layer.update()
    remove = muted_faces(world)
    groups = defaultdict(list)
    details = next(g for g in bpy.data.collections if g.name.startswith("04 "))
    for obj in details.objects:
        if obj.type == "MESH" and obj.parent and not obj.hide_render:
            groups[obj.data].append(obj)
    batches = [
        record for code, (geo, items) in enumerate(groups.items()) for record in models(geo, items, code)
    ]
    payload = struct.pack("<4s24sI", b"V8D1", world.key.encode(), len(remove))
    payload += np.asarray(remove, dtype="<u4").tobytes() + struct.pack("<H", len(batches)) + b"".join(batches)
    data = gzip.compress(payload, compresslevel=9, mtime=0)
    DEST.mkdir(exist_ok=True)
    (DEST / (world.key + ".bytes")).write_bytes(data[:9] + b"\xff" + data[10:])
    print(world.key, len(remove), "hidden triangles", len(batches), "models", len(data), "bytes", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("upload", type=Path)
    cli.add_argument("blends", type=Path)
    cli.add_argument("stages", nargs="*")
    args = cli.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    with open_sources(args.upload, require_scenes=True) as src:
        for stage in args.stages or ORDER:
            bake(World(stage, src), args.blends.resolve())
