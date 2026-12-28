"""Batch QA for editable and exchange files. Run only in a fresh Blender process."""

import hashlib
import json
import math
import struct
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import source
import studio


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_geometry(meta):
    parts = [p for p in bpy.context.scene.objects if p.type == "MESH"]
    require(
        not any(o.type in {"LIGHT", "CAMERA"} for o in bpy.context.scene.objects),
        "Studio leaked into export",
    )
    allowed = (
        {"Body"}
        | {name + "_Geo" for name in meta["roll"]}
        | {name.replace("Wheel_", "Axle_") + "_Geo" for name in meta["roll"]}
    )
    require(all(o.name in allowed for o in parts), "Unexpected geometry in export")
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


def check_display_file(meta, file):
    # Validate glTF metadata before the Blender importer translates shaders.
    data = file.read_bytes()
    magic, version, length, chunk, tag = struct.unpack_from("<4sIII4s", data)
    require(
        magic == b"glTF" and version == 2 and length == len(data) and tag == b"JSON", "Invalid GLB header"
    )
    info = json.loads(data[20 : 20 + chunk])
    expected = {m["name"]: m["color"][3] for m in meta["materials"] if m["color"][3] < 1}
    baked = {
        m["name"]: m["pbrMetallicRoughness"]["baseColorFactor"][3]
        for m in info["materials"]
        if m.get("alphaMode") == "BLEND"
    }
    require(expected and expected.keys() == baked.keys(), "Window materials missing")
    for name, value in expected.items():
        require(math.isclose(baked[name], value, abs_tol=1e-4), f"Opacity mismatch on {name}")
    require(not info.get("cameras") and not info.get("animations"), "Unexpected scene data")
    require(
        not any("uri" in src for src in info.get("buffers", []) + info.get("images", [])),
        "External file dependency",
    )


def check_scene():
    low, high = studio.projected_bounds()
    require(min(*low, *(1 - high)) >= 0.05, f"Vehicle outside camera margins: {low}, {high}")
    garage = bpy.data.collections.get("03 • Garagem")
    require(garage and any(o.type == "LIGHT" for o in garage.objects), "Garage lighting missing")
    require(bpy.context.scene.camera in list(garage.objects), "Preview camera missing")
    require(bpy.context.scene.camera.data.dof.use_dof, "Depth of field missing")
    require(
        bpy.context.scene.use_nodes and any(n.type == "GLARE" for n in bpy.context.scene.node_tree.nodes),
        "Glare effect missing",
    )
    require(
        any(
            "Concreto" in mat.name and mat.node_tree and any(n.type == "BUMP" for n in mat.node_tree.nodes)
            for mat in bpy.data.materials
        ),
        "Missing wet floor",
    )


def verify(base, palette):
    meta = json.loads(palette.read_text(encoding="utf-8"))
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
        check_scene()
        check_display_file(meta, base.with_suffix(".glb"))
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


def vehicle_files(root):
    """Pair runtime assets by stem, or use the adjacent JSON from a Blender export."""
    if root.name == "Models" and (root.parent / "Palettes").is_dir():
        root = root.parent
    models, palettes = root / "Models", root / "Palettes"
    if models.is_dir() or palettes.is_dir():
        paths = sorted(models.glob("*.fbx"))
        unmatched = {path.stem for path in paths} ^ {path.stem for path in palettes.glob("*.json")}
        require(not unmatched, f"Unpaired models or palettes: {sorted(unmatched)}")
        return [(path, palettes / (path.stem + ".json")) for path in paths]
    paths = sorted(root.glob("*.fbx")) + sorted(root.glob("*/*.fbx"))
    return [(path, path.with_suffix(".json")) for path in paths]


def main():
    require(bpy.app.background, "Use a background process")
    args = sys.argv[sys.argv.index("--") + 1 :]
    root = Path(args[0]).resolve()
    paths = vehicle_files(root)
    require(paths, "No vehicles found")
    errors = []
    for path, palette in paths:
        if len(args) > 1 and path.stem not in args[1:]:
            continue
        try:
            verify(path.with_suffix(""), palette)
        except (RuntimeError, ValueError, OSError, KeyError, TypeError, AttributeError, IndexError) as exc:
            errors.append((path.stem, str(exc)))
            print("FAIL", path.stem, exc, flush=True)
    require(not errors, str(errors))


if __name__ == "__main__":
    main()
