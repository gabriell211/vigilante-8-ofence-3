"""Run in a clean background Blender process, see README.md."""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy  # isort: split

import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import brasa
import highway
import landscape


def new_collection(name):
    root = bpy.context.scene.collection
    collection = bpy.data.collections.new(name)
    root.children.link(collection)
    view = bpy.context.view_layer
    view.active_layer_collection = view.layer_collection.children[name]
    return collection


def frame(scene, angle):
    loc, target, fov = {
        "front": ((-6.5, -8, 1.44), (-0.20, 0.0, 0.88), 34),
        "rear": ((6.4, -7.8, 1.85), (0.13, 0, 0.843), 35),
        "side": ((1.77, -10.75, 1.12), (-0.09, 0, 0.776), 32),
        "pass": ((-19, -23, 9), (5, 6, 1.5), 55),
    }[angle]
    cam = scene.camera
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(fov)
    cam.data.clip_end = 1500
    cam.data.dof.focus_distance = (Vector(loc) - Vector(target)).length
    cam.data.dof.use_dof = angle != "pass"
    cam.data.dof.aperture_fstop = 2.45


def setup(scene):
    new_collection("Fotografia")
    scene.world = bpy.data.worlds.new("Fim de tarde")
    world = scene.world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(16)
    sky.sun_rotation = math.radians(154)
    sky.sun_disc = False
    sky.air_density = 1.05
    sky.dust_density = 0.85
    bg = nodes.get("Background")
    bg.inputs[1].default_value = 0.232
    world.node_tree.links.new(sky.outputs[0], bg.inputs[0])
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.object
    sun.rotation_euler = Vector((1, -0.55, -0.49)).to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 5.2
    sun.data.angle = 0.037
    sun.data.color = (1, 0.745, 0.495)
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
    scene.render.engine = "CYCLES"
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.use_denoising = True
    except TypeError:
        scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.sample_clamp_indirect = 5
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def swatch(mat):
    inputs = mat.node_tree.nodes.get("Principled BSDF").inputs
    strength = inputs["Emission Strength"].default_value
    return {
        "name": mat.name,
        "color": [round(c, 6) for c in inputs["Base Color"].default_value],
        "metallic": round(inputs["Metallic"].default_value, 6),
        "smoothness": round(1 - inputs["Roughness"].default_value, 6),
        "emission": [round(c * strength, 6) for c in inputs["Emission Color"].default_value[:3]],
    }


def select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def export(out, car, road):
    # Save the editable scene BEFORE applying the bevels and joining parts for Unity.
    select([bpy.context.scene.camera])
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.region_3d.view_perspective = "CAMERA"
                view.region_3d.view_camera_zoom = 10
                view.clip_end = 1500
                view.overlay.show_overlays = False
                view.shading.color_type = "MATERIAL"
                view.shading.show_cavity = True
    bpy.context.scene.render.filepath = "//BrasaGT-"
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "BrasaGT-SerraSeca.blend"), compress=True)
    letters = [part for part in car.objects if part.type == "FONT"]
    select([part for part in car.objects if part.type in {"MESH", "FONT"}])
    bpy.ops.object.convert(target="MESH")
    # Blender's font tessellator can leave collinear triangles along straight strokes.
    for label in letters:
        bm = bmesh.new()
        bm.from_mesh(label.data)
        bmesh.ops.triangulate(bm, faces=list(bm.faces), ngon_method="EAR_CLIP")
        flat = [f for f in bm.faces if f.calc_area() < 5e-10]
        if flat:
            bmesh.ops.delete(bm, geom=flat, context="FACES")
        bm.to_mesh(label.data)
        bm.free()
    for parent in [part for part in car.objects if part.type == "EMPTY"]:
        children = [obj for obj in parent.children if obj.type == "MESH"]
        if not children:
            raise ValueError("Empty assembly: " + parent.name)
        select(children)
        if len(children) > 1:
            bpy.ops.object.join()
        child = bpy.context.object
        child.name = parent.name + "_Geo"
        # Bake local transforms so the submesh and its pivot share an origin.
        child.data.transform(child.matrix_basis)
        child.matrix_basis = child.matrix_basis.Identity(4)
    materials = {}
    for collection, name in [(car, "BrasaGT"), (road, "SerraSeca")]:
        select(list(collection.objects))
        tris = 0
        for part in collection.objects:
            if part.type == "MESH":
                tris += sum(len(f.vertices) - 2 for f in part.data.polygons)
                for mat in part.data.materials:
                    materials[mat.name] = swatch(mat)
        print(name, tris, "triangles", len(collection.objects), "nodes")
        result = bpy.ops.export_scene.fbx(
            filepath=str(out / (name + ".fbx")),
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
        if result != {"FINISHED"}:
            raise RuntimeError("FBX export did not finish: " + name)
    palette = {"materials": [materials[key] for key in sorted(materials)]}
    (out / "palette.json").write_text(json.dumps(palette, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--angles", nargs="*", default=["front"])
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    if not bpy.app.background:
        raise RuntimeError("Use blender --background in a dedicated process.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    car = new_collection("Brasa GT")
    brasa.build()
    road = new_collection("Serra Seca")
    highway.build()
    landscape.build()
    scene = bpy.context.scene
    setup(scene)
    scene.render.resolution_x, scene.render.resolution_y = args.width, round(args.width * 9 / 16)
    scene.cycles.samples = args.samples
    frame(scene, "front")
    if args.export:
        export(out, car, road)
    for view in args.angles:
        frame(scene, view)
        scene.render.filepath = str(out / ("BrasaGT-" + view + ".png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
