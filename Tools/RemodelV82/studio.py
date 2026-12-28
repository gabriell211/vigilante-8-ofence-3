"""Metre-scale studio, re-framed from the evaluated bounding box of each vehicle."""

from math import radians

import bpy
import geometry as g
import hangar
import numpy as np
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


def projected_bounds():
    """Project evaluated vertices. Object bounding boxes include empty space at the tyre corners."""
    scene = bpy.context.scene
    cam = scene.camera
    depsgraph = bpy.context.evaluated_depsgraph_get()
    transform = (
        cam.calc_matrix_camera(depsgraph, x=scene.render.resolution_x, y=scene.render.resolution_y)
        @ cam.matrix_world.inverted()
    )
    all_pts = []
    for ob in next(c for c in bpy.data.collections if c.name.startswith("01 •")).objects:
        if ob.type != "MESH":
            continue
        oo = ob.evaluated_get(depsgraph)
        n = len(oo.data.vertices)
        coords = np.empty((n, 3), dtype=np.float32)
        oo.data.vertices.foreach_get("co", coords.ravel())
        proj = np.asarray(transform @ oo.matrix_world)
        pts = coords @ proj[:, :3].T + proj[:, 3]
        all_pts.append(0.5 + pts[:, :2] / pts[:, 3:] * 0.5)
    all_pts = np.vstack(all_pts)
    return all_pts.min(axis=0), all_pts.max(axis=0)


def protect_edges():
    scene = bpy.context.scene
    cam = scene.camera
    cam.data.shift_x = cam.data.shift_y = 0
    bpy.context.view_layer.update()
    low, high = projected_bounds()
    if min(*low, *(1 - high)) >= 0.06:
        return
    # Keep perspective and focus intact by shifting the sensor after fitting the largest axis.
    ratio = scene.render.resolution_y / scene.render.resolution_x
    scale = min(1.0, 0.858 / max(high - low))
    cam.data.lens *= scale
    offset = ((low + high) * 0.5 - 0.5) * scale
    cam.data.shift_x = float(offset[0])
    cam.data.shift_y = float(offset[1] * ratio)


def camera(center, span, view):
    cam = bpy.context.scene.camera
    dx, dy, dz = {
        "front": (-1.31, -1.77, 0.457),
        "rear": (1.26, -1.79, 0.819),
        "side": (0, -2.24, 0.27),
        "top": (-1.12, -1.32, 1.58),
    }[view]
    target = center.copy()
    target.z -= 0.008 * span
    if view == "front":
        target.x -= 0.044 * span
    if view == "rear":
        target.x += 0.03 * span
    cam.location = target + Vector((dx, dy, dz)) * span
    cam.data.angle = radians(30.3)
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (cam.location - target).length - 0.075 * span
    cam.data.dof.aperture_fstop = 4.87 / span
    cam.data.dof.aperture_blades = 8
    cam.data.shift_x = cam.data.shift_y = 0
    aim(cam, target)
    if view == "front":
        protect_edges()


def setup(center, span, size, samples, threads):
    g.owner = None
    c = collection("03 • Garagem")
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
    scene.view_settings.exposure = -1.46
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = scene.world = bpy.data.worlds.new("Hangar")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.47, 0.58, 0.72, 1)
    bg.inputs[1].default_value = 0.325
    hangar.build(span)

    def light(name, pos, rgb, strength, w, h):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "RECTANGLE"
        data.size = w * span
        data.size_y = h * span
        data.energy = strength * span**2
        data.color = rgb
        obj = g.link(name, data, center + Vector(pos) * span)
        aim(obj, center)

    light("Difusor", (-0.94, -0.59, 1.027), (1, 0.878, 0.779), 29, 1.17, 0.26)
    light("Janela", (-0.13, 1.08, 0.76), (1, 0.559, 0.294), 43, 0.73, 0.159)
    light("Contorno", (0.57, 0.749, 0.863), (0.592, 0.79, 1), 76, 1.39, 0.108)
    light("Friso", (0.94, -0.75, 0.57), (1, 0.84, 0.67), 33, 0.887, 0.066)
    light("Painel", (-0.21, -1.33, 0.342), (0.618, 0.786, 1), 15, 1.54, 0.123)
    light("Canaleta", (0.19, -0.027, 1.347), (0.78, 0.881, 1), 32, 1.42, 0.066)
    light("Teto", (-0.386, 0.179, 1.371), (0.795, 0.93, 1), 24, 1.07, 0.072)
    light("Bancada", (-1.037, 0.28, 0.218), (1, 0.85, 0.63), 9, 0.51, 0.106)

    # Narrow pools of sodium light by the gate and blue spill at the roll-up door.
    def pool(pos, color, power, r):
        bulb = bpy.data.lights.new("Luz de serviço", "POINT")
        bulb.color = color
        bulb.energy = power * span**2
        bulb.shadow_soft_size = r * span
        g.link("Balizador", bulb, Vector(pos) * span)

    pool((0.236, 1.08, 0.074), (1, 0.286, 0.036), 0.38, 0.032)
    pool((0.131, 1.294, 0.264), (1, 0.49, 0.123), 0.94, 0.067)
    pool((1.058, 0.448, 0.335), (0.24, 0.571, 1), 2.47, 0.105)
    pool((0.993, 0.219, 0.105), (1, 0.369, 0.06), 0.56, 0.044)
    pool((0.743, 0.972, 0.35), (0.275, 0.613, 1), 1.63, 0.09)
    pool((-0.654, -0.56, 0.051), (1, 0.421, 0.147), 0.235, 0.055)
    scene.camera = g.link("Câmera", bpy.data.cameras.new("Garagem"))
    camera(center, span, "front")
    scene.use_nodes = True
    nodes = scene.node_tree.nodes
    glow = nodes.new("CompositorNodeGlare")
    glow.glare_type = "FOG_GLOW"
    glow.quality = "HIGH"
    glow.size = 8
    glow.threshold = 1.22
    glow.mix = -0.25
    scene.node_tree.links.new(nodes.get("Render Layers").outputs[0], glow.inputs[0])
    scene.node_tree.links.new(glow.outputs[0], nodes.get("Composite").inputs[0])
    return c
