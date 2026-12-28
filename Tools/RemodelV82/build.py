"""Build editable Blender vehicles, Unity geometry, a portable GLB and studio renders."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy  # isort: split

import bmesh
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import finish
import geometry as g
import source
import studio

CARS = {
    "racers": ["tsunami", "vertigo"],
    "classics": [
        "thunderbolt",
        "el_guerrero",
        "marathon",
        "excelsior_stretch",
        "palomino_xiii",
    ],
    "utility": [
        "blue_burro_bus",
        "xanadu_rv",
        "livingston_truck",
        "wapiti_4wd",
        "samson_tow_truck",
        "grubb_dual_loader",
    ],
    "specials": [
        "wonderwagon",
        "chrono_stinger",
        "moon_trekker",
        "goliath_halftrack",
        "dakota_stunt_cycle",
    ],
}
MODULES = {v: k for k, cars in CARS.items() for v in cars}
NAMES = {
    "xanadu_rv": "Xanadu RV",
    "wapiti_4wd": "Wapiti 4WD",
    "palomino_xiii": "Palomino XIII",
    "wonderwagon": "Wonderwagon",
    "goliath_halftrack": "Goliath Halftrack",
}
ROOT = HERE.parents[1] / "Assets" / "GameContent" / "ExtractedV82"


def select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def reference(groups, indices, low, high):
    # Keep every source part as a separate, disabled mesh. Only the body pair is
    # visible when the source collection is enabled. Variant parts overlap.
    coll = studio.collection("02 • Fonte OBJ — oculta")
    clay = g.material("Referência", (0.32, 0.36, 0.41), 0.12, 0.54)
    parts = []
    for i, (verts, faces) in groups.items():
        name = f"TMD_{i:03}"
        seen = set()
        clean = []
        for tri in faces:
            token = tuple(sorted(tri))
            if token not in seen and len(set(tri)) == 3:
                seen.add(token)
                clean.append(tri)
        obj = g.mesh(name, [(-z, -x, y) for x, y, z in verts], clean, clay)
        obj["source_faces"] = len(faces)
        obj["used"] = i in indices
        obj.hide_render = True
        if i in indices[:2]:
            parts.append(obj)
        else:
            obj.hide_set(True)
    a, b = studio.bounds(parts)
    factor = (high.x - low.x) / max(0.00001, b.x - a.x)
    shift = (high + low) / 2 - (a + b) * factor / 2
    for obj in coll.objects:
        obj.scale = (factor,) * 3
        obj.location = shift
    coll.hide_viewport = True
    coll.hide_render = True


def paint_data(material):
    data = next(
        n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"
    ).inputs
    return {
        "name": material.name,
        "color": [round(x, 6) for x in data["Base Color"].default_value[:3]]
        + [round(data["Alpha"].default_value, 3)],
        "metallic": round(data["Metallic"].default_value, 5),
        "smoothness": round(1 - data["Roughness"].default_value, 5),
        "emission": [
            round(x * data["Emission Strength"].default_value, 5)
            for x in data["Emission Color"].default_value[:3]
        ],
    }


def bake(car):
    select([o for o in car.objects if o.type in ("MESH", "FONT", "CURVE")])
    bpy.ops.object.convert(target="MESH")
    parents = [None] + [o for o in car.objects if o.type == "EMPTY"]
    for parent in parents:
        pieces = [o for o in car.objects if o.parent == parent and o.type == "MESH"]
        if not pieces:
            continue
        select(pieces)
        if len(pieces) > 1:
            bpy.ops.object.join()
        obj = bpy.context.object
        obj.name = parent.name + "_Geo" if parent else "Body"
        obj.data.transform(obj.matrix_basis)
        obj.matrix_basis = Matrix.Identity(4)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(
            bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY"
        )

        def tiny(face):
            a, b, c = (v.co for v in face.verts)
            return (
                min((b - a).length, (b - c).length, (c - a).length) < 2e-6
                or (b - a).cross(c - a).length < 2.0e-10
            )

        flats = [face for face in bm.faces if tiny(face)]
        if flats:
            bmesh.ops.delete(bm, geom=flats, context="FACES")
        unused = [v for v in bm.verts if not v.link_faces]
        if unused:
            bmesh.ops.delete(bm, geom=unused, context="VERTS")
        bm.to_mesh(obj.data)
        bm.free()
        # Neighbouring n-gons can produce the same triangle along a welded seam.
        obj.data.validate()
        obj.data.update()
    bpy.context.view_layer.update()
    return sum(len(o.data.polygons) for o in car.objects if o.type == "MESH")


def export(car, folder, key):
    finish.for_export()
    total = bake(car)
    colors = {
        mat.name: paint_data(mat)
        for part in car.objects
        if part.type == "MESH"
        for mat in part.data.materials
    }
    select(list(car.objects))
    fbx = folder / (key + ".fbx")
    status = bpy.ops.export_scene.fbx(
        filepath=str(fbx),
        use_selection=True,
        object_types={"MESH", "EMPTY"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        use_space_transform=True,
        bake_space_transform=False,
        bake_anim=False,
        use_triangles=True,
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        path_mode="STRIP",
    )
    if status != {"FINISHED"}:
        raise RuntimeError(f"FBX failed for {key}")
    status = bpy.ops.export_scene.gltf(
        filepath=str(folder / (key + ".glb")),
        export_format="GLB",
        use_selection=True,
        export_animations=False,
        export_extras=True,
    )
    if status != {"FINISHED"}:
        raise RuntimeError(f"GLB failed for {key}")
    return {
        "triangles": total,
        "materials": list(colors.values()),
        "roll": [
            p.name
            for p in car.objects
            if p.name.startswith("Wheel_") and p.type == "EMPTY"
        ],
        "fbxSha256": hashlib.sha256(fbx.read_bytes()).hexdigest(),
    }


def generate(args, key):
    path = args.source / f"v82_{key}.obj"
    data = source.load(path)
    name = NAMES.get(key, key.replace("_", " ").title())
    folder = args.out / key
    folder.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g.owner = None
    car = studio.collection("01 • " + name)
    module = __import__(MODULES[key])
    groups = list(module.build(key, data))
    g.owner = None
    low, high = studio.bounds(car.objects)
    center = (high + low) / 2
    span = max((high - low).x, 1.76 * (high - low).z, (high - low).y * 1.54)
    if key == "tsunami":
        span *= 1.125
    finish.apply(key)
    reference(data, groups, low, high)
    studio.setup(center, span, args.width, args.samples, args.threads)
    scene = bpy.context.scene
    scene["source_obj"] = path.name
    scene["source_groups"] = groups
    scene["notes"] = (
        "Materiais e encaixes interpretados. A coleção 02 reúne os grupos da malha de referência."
    )
    scene.render.filepath = "//" + key + "-"
    select([scene.camera])
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.region_3d.view_perspective = "CAMERA"
                view.region_3d.view_camera_zoom = 10
                view.overlay.show_overlays = False
                view.shading.color_type = "MATERIAL"
                view.shading.show_cavity = True
    if not args.render_only:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(
            filepath=str(folder / (key + ".blend")), compress=True
        )
    for view in args.angles:
        studio.camera(center, span, view)
        scene.render.filepath = str(folder / (key + "-" + view + ".png"))
        bpy.ops.render.render(write_still=True)
    if not args.render_only:
        meta = dict(
            id="v82_" + key,
            name=name,
            sourceGroups=groups,
            sourceSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            dimensions=[round(x, 5) for x in high - low],
            **export(car, folder, key),
        )
        (folder / (key + ".json")).write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        print("BUILT", key, meta["triangles"], meta["roll"], flush=True)


def main():
    if not bpy.app.background:
        raise RuntimeError("Run in a new background process.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--models", nargs="+", choices=list(MODULES), default=list(MODULES)
    )
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--samples", type=int, default=16)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument(
        "--angles",
        nargs="*",
        choices=["front", "rear", "side", "top"],
        default=["front"],
    )
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.out = args.out.resolve()
    args.source = args.source.resolve()
    for key in args.models:
        generate(args, key)


if __name__ == "__main__":
    main()
