"""Batch QA for editable and exchange files. Run only in a fresh Blender process."""

import hashlib
import json
import math
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import source


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_geometry(meta):
    parts = [p for p in bpy.context.scene.objects if p.type == "MESH"]
    count = 0
    palette = {m["name"] for m in meta["materials"]}
    require(len(palette) == len(meta["materials"]) > 1, "Invalid material names")
    require(parts, "No meshes")
    bottom = math.inf
    for part in parts:
        mesh = part.data
        require(not mesh.validate(), f"Invalid mesh {part.name}")
        require(
            len(mesh.materials) > 0 and all(m and m.name in palette for m in mesh.materials),
            f"Unknown material on {part.name}: {[m.name for m in mesh.materials if m]}",
        )
        require(all(math.isfinite(v) for p in mesh.vertices for v in p.co), f"Bad vertex in {part.name}")
        require(
            all(len(p.vertices) == 3 and p.area > 1.0e-12 for p in mesh.polygons),
            f"Degenerate triangle on {part.name}",
        )
        count += len(mesh.polygons)
        bottom = min(bottom, min((part.matrix_world @ vert.co).z for vert in mesh.vertices))
    require(count == meta["triangles"], f"Triangle mismatch: {count} vs {meta['triangles']}")
    require(-0.05 < bottom < 0.01, f"Ground offset {bottom}")
    require(len(set(meta["roll"])) == len(meta["roll"]) >= 2, "Missing wheel controls")
    for name in meta["roll"]:
        wheel = bpy.data.objects[name]
        require(wheel.parent.name == name.replace("Wheel_", "Axle_"), "Detached axle " + name)
        tyre = bpy.data.objects[name + "_Geo"]
        require(tyre.parent == wheel, "Detached tyre " + name)
        origin = wheel.matrix_world.translation.copy()
        before = tyre.matrix_world.copy()
        fixed = wheel.parent.matrix_world.copy()
        wheel.rotation_mode = "XYZ"
        wheel.rotation_euler.y += math.pi / 3
        bpy.context.view_layer.update()
        require(
            tyre.matrix_world != before and wheel.parent.matrix_world == fixed, "Wheel rotation " + name
        )
        require((wheel.matrix_world.translation - origin).length < 0.00001, "Pivot drift " + name)
    return count


def verify(base):
    meta = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
    require(meta["id"] == "v82_" + base.name, "Unexpected vehicle id")
    model = HERE.parents[1] / "Assets" / "GameContent" / "ExtractedV82" / (meta["id"] + ".obj")
    source_groups = source.load(model)
    require(hashlib.sha256(model.read_bytes()).hexdigest() == meta["sourceSha256"], "Source changed")
    for k in meta["sourceGroups"]:
        require(k in source_groups, f"Missing source group {k}")
    if base.with_suffix(".blend").exists():
        bpy.ops.wm.open_mainfile(filepath=str(base.with_suffix(".blend")), load_ui=False, use_scripts=False)
        require(bpy.context.scene["source_obj"] == model.name, "Wrong blend file")
        require(
            bpy.context.scene.camera and not bpy.utils.blend_paths(absolute=True),
            "Missing camera or external reference",
        )
        require(all(bpy.data.objects.get(f"TMD_{i:03}") for i in source_groups), "Missing reference mesh")
        require(list(bpy.context.scene["source_groups"]) == meta["sourceGroups"], "Wrong source group list")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        require(
            bpy.ops.import_scene.gltf(filepath=str(base.with_suffix(".glb"))) == {"FINISHED"}, "Invalid GLB"
        )
        check_geometry(meta)
    fbx = base.with_suffix(".fbx")
    require(hashlib.sha256(fbx.read_bytes()).hexdigest() == meta["fbxSha256"], "FBX changed")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require(bpy.ops.import_scene.fbx(filepath=str(fbx)) == {"FINISHED"}, "Invalid FBX")
    n = check_geometry(meta)
    print(f"PASS {base.name} | {n} triangles | {len(meta['roll'])} wheel pivots", flush=True)


def main():
    require(bpy.app.background, "Use a background process")
    args = sys.argv[sys.argv.index("--") + 1 :]
    root = Path(args[0]).resolve()
    paths = sorted(root.glob("*.fbx")) + sorted(root.glob("*/*.fbx"))
    require(paths, "No vehicles found")
    errors = []
    for path in paths:
        if len(args) > 1 and path.stem not in args[1:]:
            continue
        try:
            verify(path.with_suffix(""))
        except (RuntimeError, ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as exc:
            errors.append((path.stem, str(exc)))
            print("FAIL", path.stem, exc, flush=True)
    require(not errors, str(errors))


if __name__ == "__main__":
    main()
