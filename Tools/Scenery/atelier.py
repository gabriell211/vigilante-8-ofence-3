"""Run from the project root using Blender 4.3+ in background mode."""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bake import create
from geometry import PAINT
from land import HALF, PITCH, SIZE, ZONES

VIEWS = {
    # position, point of interest, focal length in mm
    "alaskan_pipeline": ((-98, -143, 28), (2, 1, 14), 36),
    "ghastly_bayou": ((-69, -110, 14), (1, -3, 12), 32),
    "launch_site": ((78, -194, 29), (0, 0, 54), 29),
    "meteor_crater": ((78, -136, 29), (0, 0, 14), 34),
    "nuclear_plant": ((-95, -194, 46), (0, 1, 40), 31),
    "pacific_harbor": ((103, -159, 31), (0, 0, 28), 32),
    "steel_mill": ((-106, -166, 40), (0, 0, 35), 31),
    "winter_games": ((-84, -162, 26), (0, 0, 29), 30),
}


def rgb(code):
    return tuple(pow(b / 255, 2.2) for b in bytes.fromhex(code)) + (1.0,)


def make(tree, kind, x, y):
    n = tree.nodes.new("ShaderNode" + kind)
    n.location = x, y
    return n


def paint(name, color, metal, gloss, emission):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = rgb(color)
    nodes = mat.node_tree
    join = nodes.links.new
    bsdf = nodes.nodes.get("Principled BSDF")
    bsdf.location = (0, 300)
    bsdf.inputs["Base Color"].default_value = rgb(color)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = 1 - gloss
    if emission:
        bsdf.inputs["Emission Color"].default_value = rgb(color)
        bsdf.inputs["Emission Strength"].default_value = emission
    else:
        position = make(nodes, "NewGeometry", -1120, 0)
        noise = make(nodes, "TexNoise", -895, 10)
        join(position.outputs["Position"], noise.inputs["Vector"])
        noise.inputs["Scale"].default_value = 2.1 if name in ("sea", "asphalt", "snow") else 0.83
        noise.inputs["Detail"].default_value = 5
        noise.inputs["Roughness"].default_value = 0.72
        wear = make(nodes, "ValToRGB", -655, 140)
        join(noise.outputs["Fac"], wear.inputs[0])
        rugged = name in ("ridge", "stone", "sand", "slate", "moss", "concrete", "asphalt")
        for e, t, mult in zip(wear.color_ramp.elements, (0.29, 0.69), (0.43 if rugged else 0.75, 1.18)):
            e.position = t
            e.color = (mult, mult, mult, 1)
        mix = make(nodes, "MixRGB", -297, 315)
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        mix.inputs[1].default_value = rgb(color)
        join(wear.outputs[0], mix.inputs[2])
        join(mix.outputs[0], bsdf.inputs["Base Color"])
        bump = make(nodes, "Bump", -283, -80)
        bump.inputs["Strength"].default_value = 0.44 if rugged else 0.2
        bump.inputs["Distance"].default_value = 0.28 if rugged else 0.06
        join(noise.outputs["Fac"], bump.inputs["Height"])
        join(bump.outputs[0], bsdf.inputs["Normal"])
    return mat


def mesh(name, coords, faces, mats, indices=None):
    item = bpy.data.meshes.new(name)
    item.from_pydata(coords, [], faces)
    for mat in mats:
        item.materials.append(mat)
    if indices is not None:
        item.polygons.foreach_set("material_index", np.asarray(indices, dtype=np.int32))
    item.update()
    return item


def object_in(group, data, name, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    obj.location = location
    return obj


def relief_texture(land, mat):
    # Make a packed control texture for the Blender version of the procedural road shader.
    n = 3072
    width = np.linspace(-HALF, HALF, n, dtype=np.float32)[None, :]
    buf = np.ones((n, n, 4), dtype=np.float32)
    c, d = [np.array(rgb(value)[:3], dtype=np.float32) for value in land.params[:2]]
    industrial = land.stage in ("launch_site", "steel_mill", "pacific_harbor", "nuclear_plant")
    for start in range(0, n, 128):
        end = start + 128
        x, y = width, width[:, start:end].T
        dx = np.abs(x - land.bend * (1 - np.cos(np.maximum(np.abs(y) - 180, 0) * 0.007)))
        dy = np.abs(y + 101 + 0.22 * land.bend * np.sin(x * 0.014))
        ring = np.abs(np.hypot(x * 0.90, y * 1.06) - 436)
        r = np.minimum(np.minimum(dx, dy), ring)
        var = (
            0.45
            + 0.14 * np.sin(x * 0.07 + y * 0.04)
            + 0.18 * np.cos(0.016 * x - 0.061 * y)
            + 0.15 * np.sin(x * 0.166 - y * 0.04)
        )
        color = c + (d - c) * var[:, :, None]
        texture = np.sin(x * 0.79 + y * 0.32) * np.cos(y * 0.6 - x * 0.22) + np.sin(y * 1.9 + x * 0.23)
        color *= (1 + 0.06 * texture)[:, :, None]
        if industrial:
            color = np.where((np.maximum(np.abs(x), np.abs(y)) < 60)[:, :, None], [0.18, 0.17, 0.16], color)
        body = np.clip((11 - r) / 1.0, 0, 1)[:, :, None]
        base = (
            np.array([0.067, 0.073, 0.082])
            * (0.96 - 0.17 * np.cos(2.7 * r) + 0.025 * texture)[:, :, None]
            * (1.34 if "winter" in land.stage else 1.0)
        )
        color = color * (1 - body) + base * body
        edge = np.clip(1 - np.abs(r - 8.65) * 2.3, 0, 1)[:, :, None]
        line = (np.clip(1 - np.abs(r - 0.41) * 2.7, 0, 1) * ((x + y) % 10.5 > 4))[:, :, None]
        buf[start:end, :, :3] = (color * (1 - line) + line * [0.90, 0.5, 0.052]) * (1 - edge) + edge * 0.72
    im = bpy.data.images.new("Pavimento • " + land.stage, n, n, alpha=False)
    im.pixels.foreach_set(buf.ravel())
    im.pack()
    tree = mat.node_tree
    tex = make(tree, "TexImage", -661, 508)
    tex.image = im
    node = next(node for node in tree.nodes if node.type == "MIX_RGB")
    tree.links.new(tex.outputs["Color"], node.inputs[1])


def terrain(land, group):
    mat = paint("asphalt", "ffffff", 0.025, 0.36, 0)
    relief_texture(land, mat)
    xyz = [(i % SIZE * PITCH - HALF, i // SIZE * PITCH - HALF, v * 0.01) for i, v in enumerate(land.grid)]
    faces = []
    for i in range(SIZE**2 - SIZE):
        if i % SIZE < SIZE - 1:
            faces.extend(((i, i + 1, i + SIZE), (i + 1, i + SIZE + 1, i + SIZE)))
    body = mesh("Malha contínua", xyz, faces, [mat])
    body.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    uv = body.uv_layers.new()
    uv.data.foreach_set(
        "uv",
        ((np.asarray(xyz, dtype=np.float32)[:, :2][np.asarray(faces).ravel()] + HALF) / (HALF * 2)).ravel(),
    )
    object_in(group, body, "Relevo • " + land.stage)


def atmosphere(sc, land, group):
    _, _, horizon, zenith, sun, elev, az = land.params[:7]
    world = bpy.data.worlds.new("Luz ambiente")
    sc.world = world
    world.use_nodes = True
    world.mist_settings.start = 52
    world.mist_settings.depth = 1950 if land.stage != "ghastly_bayou" else 950
    world.mist_settings.falloff = "LINEAR"
    tree = world.node_tree
    join = tree.links.new
    bg = tree.nodes.get("Background")
    bg.location = (230, 0)
    tree.nodes.get("World Output").location = (490, 0)
    d = make(tree, "TexCoord", -1150, 0)
    axis = make(tree, "SeparateXYZ", -937, 200)
    join(d.outputs["Normal"], axis.inputs[0])
    absolute = make(tree, "Math", -735, 200)
    absolute.operation = "ABSOLUTE"
    join(axis.outputs[2], absolute.inputs[0])
    grad = make(tree, "ValToRGB", -529, 215)
    grad.color_ramp.elements[0].color = rgb(horizon)
    grad.color_ramp.elements[1].color = rgb(zenith)
    grad.color_ramp.elements[1].position = 0.37
    join(absolute.outputs[0], grad.inputs[0])
    noise = make(tree, "TexNoise", -910, -220)
    join(d.outputs["Normal"], noise.inputs[0])
    noise.inputs["Scale"].default_value = 4.7
    noise.inputs["Detail"].default_value = 7
    noise.inputs["Roughness"].default_value = 0.67
    clouds = make(tree, "ValToRGB", -505, -170)
    clouds.color_ramp.elements[0].position = 0.48
    clouds.color_ramp.elements[1].position = 0.71
    join(noise.outputs["Fac"], clouds.inputs[0])
    sky = make(tree, "MixRGB", -91, 36)
    join(clouds.outputs[0], sky.inputs[0])
    join(grad.outputs[0], sky.inputs[1])
    sky.inputs[2].default_value = tuple(v * 1.35 for v in rgb(horizon)[:3]) + (1.0,)
    join(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.79 if elev > 12 else 0.54
    key = bpy.data.lights.new("Sol", "SUN")
    key.color = rgb(sun)[:3]
    key.energy = 5.2 if elev > 12 else 4.0
    key.angle = math.radians(2.3)
    sun_obj = object_in(group, key, "Sol", (0, 0, 220))
    a = math.radians(az)
    sun_obj.rotation_euler = (
        Vector((-math.cos(a), -math.sin(a), -math.tan(math.radians(elev))))
        .to_track_quat("-Z", "Y")
        .to_euler()
    )
    sc.view_layers[0].use_pass_mist = True
    sc.use_nodes = True
    tree = sc.node_tree
    tree.nodes.clear()
    inp = tree.nodes.new("CompositorNodeRLayers")
    fog = tree.nodes.new("CompositorNodeMixRGB")
    glow = tree.nodes.new("CompositorNodeGlare")
    glow.glare_type = "FOG_GLOW"
    glow.quality = "HIGH"
    glow.threshold = 1.5
    glow.size = 7
    glow.mix = -0.45
    out = tree.nodes.new("CompositorNodeComposite")
    fog.inputs[2].default_value = tuple(0.83 * x for x in rgb(horizon)[:3]) + (1.0,)
    for i, node in enumerate((inp, fog, glow, out)):
        node.location = (i * 265, 0)
    cutoff = tree.nodes.new("CompositorNodeMath")
    cutoff.operation = "LESS_THAN"
    cutoff.inputs[1].default_value = 0.99999
    cutoff.location = (15, -410)
    tree.links.new(inp.outputs["Mist"], cutoff.inputs[0])
    strength = tree.nodes.new("CompositorNodeMath")
    strength.operation = "MULTIPLY"
    strength.location = (265, -380)
    tree.links.new(inp.outputs["Mist"], strength.inputs[0])
    tree.links.new(cutoff.outputs[0], strength.inputs[1])
    tree.links.new(strength.outputs[0], fog.inputs[0])
    tree.links.new(inp.outputs["Image"], fog.inputs[1])
    tree.links.new(fog.outputs[0], glow.inputs[0])
    tree.links.new(glow.outputs[0], out.inputs[0])


def build(land, dest, width, samples, save):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def group(name):
        col = bpy.data.collections.new(name)
        sc.collection.children.link(col)
        return col

    main, ground, props, sky = (
        group(label) for label in ("01 • Marco", "02 • Terreno", "03 • Entorno", "04 • Fotografia")
    )
    terrain(land, ground)
    palette = {k: paint(k, *v) for k, v in PAINT.items()}
    bank = {}
    for name, x, y, z, yaw, scale in land.objects:
        if name not in bank:
            source = land.models[name]
            keys = sorted(set(source.paints))
            bank[name] = mesh(
                name,
                source.verts,
                source.faces,
                [palette[k] for k in keys],
                [keys.index(k) for k in source.paints],
            )
        obj = object_in(main if name == "landmark" else props, bank[name], name, (x, y, z))
        obj.rotation_euler.z = math.radians(yaw)
        obj.scale = (scale,) * 3
        if name == "landmark":
            bevel = obj.modifiers.new("Arestas de fabricação", "BEVEL")
            bevel.width = 0.037
            bevel.segments = 2
            bevel.harden_normals = True
    atmosphere(sc, land, sky)
    cam = bpy.data.cameras.new("Perspectiva")
    position, interest, cam.lens = VIEWS[land.stage]
    cam.clip_end = 4200
    sc.camera = object_in(sky, cam, "Vista geral", position)
    sc.camera.rotation_euler = (Vector(interest) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.clip_end = 5000
            area.spaces.active.overlay.show_overlays = False
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.shading.color_type = "MATERIAL"
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 7
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_percentage = 100
    sc.render.resolution_x, sc.render.resolution_y = width, width * 9 // 16
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.filepath = "//" + land.stage + ".png"
    if save:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(dest / (land.stage + ".blend")), compress=True)
    sc.render.filepath = str(dest / (land.stage + ".png"))
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    folder, w, n, *stages = sys.argv[sys.argv.index("--") + 1 :]
    dest = Path(folder).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    for key in stages or ZONES:
        build(create(key), dest, int(w), int(n), int(w) >= 1000)
