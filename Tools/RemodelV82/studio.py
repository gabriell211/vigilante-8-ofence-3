"""Metre-scale studio, re-framed from the evaluated bounding box of each vehicle."""

from math import radians

import bpy
import geometry as g
from mathutils import Vector


def collection(name):
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    view = bpy.context.view_layer
    view.active_layer_collection = view.layer_collection.children[coll.name]
    return coll


def bounds(objects):
    bpy.context.view_layer.update()
    corners = [
        ob.matrix_world @ Vector(v)
        for ob in objects
        if ob.type in {"MESH", "FONT", "CURVE"}
        for v in ob.bound_box
    ]
    low = Vector([min(p[k] for p in corners) for k in range(3)])
    high = Vector([max(p[k] for p in corners) for k in range(3)])
    return low, high


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def camera(center, span, view):
    cam = bpy.context.scene.camera
    dx, dy, dz = {
        "front": (-1.31, -1.77, 0.782),
        "rear": (1.26, -1.79, 0.819),
        "side": (0, -2.24, 0.27),
        "top": (-1.12, -1.32, 1.58),
    }[view]
    target = center.copy()
    target.z -= 0.026 * span
    if view == "front":
        target.x -= 0.054 * span
    if view == "rear":
        target.x += 0.03 * span
    cam.location = target + Vector((dx, dy, dz)) * span
    cam.data.angle = radians(31)
    aim(cam, target)


def setup(center, span, size, samples, threads):
    g.owner = None
    c = collection("03 • Estúdio")
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.use_denoising = True
    except TypeError:
        scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 2
    scene.cycles.sample_clamp_indirect = 4.5
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = size
    scene.render.resolution_y = round(size * 0.60)
    scene.view_settings.exposure = -1.38
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = scene.world = bpy.data.worlds.new("Studio")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.47, 0.58, 0.72, 1)
    bg.inputs[1].default_value = 0.52
    floor = g.material("Basalto", (0.093, 0.111, 0.142), 0.27, 0.375)
    g.box("Piso", (0, 0, -0.052), (span * 120, span * 120, 0.1), floor)

    def light(name, pos, rgb, strength, w, h):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "RECTANGLE"
        data.size = w * span
        data.size_y = h * span
        data.energy = strength * span**2
        data.color = rgb
        obj = g.link(name, data, center + Vector(pos) * span)
        aim(obj, center)

    light("Principal", (-0.89, -0.54, 1.24), (1, 0.945, 0.876), 97, 1.46, 0.55)
    light("Luz de recorte", (0.35, 0.834, 0.87), (0.725, 0.858, 1), 165, 1.8, 0.284)
    light("Friso", (0.79, -0.958, 0.521), (1, 0.764, 0.532), 58, 0.881, 0.132)
    light("Refletor", (-0.117, -1.3, 0.18), (0.68, 0.79, 1), 22, 1.41, 0.146)
    light("Teto", (0.25, -0.043, 1.823), (0.89, 0.945, 1), 69, 1.65, 0.272)
    light("Fundo", (-0.66, 1.68, 0.787), (0.72, 0.844, 1), 87, 1.9, 0.86)
    scene.camera = g.link("Camera", bpy.data.cameras.new("Estudio"))
    camera(center, span, "front")
    return c
