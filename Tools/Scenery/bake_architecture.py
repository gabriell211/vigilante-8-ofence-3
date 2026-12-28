"""Export collection 09 from the final Blender scenes as optional Unity attachments.

    python -B Tools/Scenery/bake_architecture.py -- ../blends [meteor_crater] [--check]

Use Blender 4.3's Python environment. Source files remain read-only. Raw meshes
omit Cycles bevels and volumetric effects. Font outlines are evaluated as meshes
when they fit the package budget. No scene script is executed.
"""

import argparse
import gzip
import struct
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bake_details import models
from bake_source import OUT
from cinema import FINISH
from geometry import PAINT
from world_source import ORDER

DEST = OUT.parent / "Architecture"


def pack(stage, parts):
    if not 0 < len(parts) <= 512:
        raise ValueError(f"{stage}: missing or excessive architecture meshes")
    header = struct.pack("<4s24sIH", b"V8A1", stage.encode(), 0, len(parts))
    stream = gzip.compress(header + b"".join(parts), compresslevel=9, mtime=0)
    return stream[:9] + b"\xff" + stream[10:]


def bake(stage, directory):
    PAINT.update(FINISH)
    path = (directory / (stage + ".blend")).resolve()
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    group = next(g for g in bpy.data.collections if g.name.startswith("09 "))
    meshes, labels = [], []
    for code, obj in enumerate(group.objects):
        if obj.type not in ("FONT", "MESH") or obj.hide_render:
            continue
        if not obj.parent or obj.parent.get("origem") != "HEAD":
            raise ValueError(f"{stage}: missing HEAD parent for {obj.name}")
        # Volume-only smoke/steam geometry would appear as opaque shells in Unity.
        if any(not m.node_tree.nodes.get("Principled BSDF") for m in obj.data.materials):
            continue
        if obj.type == "MESH":
            # Export the source topology before optional high-resolution modifiers.
            meshes.extend(models(obj.data, [obj], code))
        else:
            # Bake the lettering's local offset and orientation into vertex positions.
            # Every exported instance then has the same pivot as its damage owner.
            evaluated = obj.evaluated_get(graph)
            font = evaluated.to_mesh()
            try:
                font.transform(obj.parent.matrix_world.inverted() @ obj.matrix_world)
                font.calc_loop_triangles()
                labels.extend(models(font, [obj.parent], code))
            finally:
                evaluated.to_mesh_clear()

    def allowed(parts):
        count = sum(struct.unpack_from("<I", record, 15 + 6 * record[0])[0] for record in parts)
        return count <= 250000 and len(pack(stage, parts)) <= 1024 * 1024

    if not allowed(meshes):
        raise ValueError(f"{stage}: architecture exceeds budget")
    if labels and allowed(meshes + labels):
        meshes.extend(labels)
    elif labels:
        print(stage, "omitting lettering to respect package limit")
    return pack(stage, meshes)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    cli.add_argument("stages", nargs="*")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    directory = args.directory.resolve()
    for stage in args.stages or ORDER:
        if stage not in ORDER:
            cli.error(f"Unknown stage {stage}")
        packed = bake(stage, directory)
        path = DEST / (stage + ".bytes")
        if args.check:
            if gzip.decompress(path.read_bytes()) != gzip.decompress(packed):
                raise ValueError(f"Outdated architecture: {stage}")
        else:
            DEST.mkdir(exist_ok=True)
            path.write_bytes(packed)
        print(stage, len(packed), "bytes", flush=True)


if __name__ == "__main__":
    main()
