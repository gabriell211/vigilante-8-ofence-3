"""Reconstruct the supplied levels in Blender 4.3 with editable Cycles materials."""

import argparse
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atelier import atmosphere, make, object_in, rgb
from land import ZONES, sockets
from source_archives import open_sources
from world_source import ORDER, World, continuous

VIEWS = {
    "meteor_crater": ((6298, 8355, -251), (6391, 8219, -241), 35),
    "winter_games": ((5811, 8681, -117), (5490, 8786, -99), 25),
    "ghastly_bayou": ((6076, 7964, -249), (5977, 8137, -268), 39),
    "launch_site": ((5758, 8363, -255), (5913, 8535, -226), 28),
    "steel_mill": ((6242, 9419, -220), (6392, 9298, -245), 32),
    "nuclear_plant": ((6170, 8595, -216), (5855, 8333, -185), 32),
    "alaskan_pipeline": ((8425, 7065, -249), (8610, 6900, -274), 33),
    "pacific_harbor": ((5631, 8474, -243), (5790, 8584, -255), 29),
}


def packed_image(name, array, mask=False):
    h, w = array.shape[:2]
    image = bpy.data.images.new(name, w, h, alpha=mask)
    image.colorspace_settings.name = "sRGB"
    v = array.astype(np.float32) / 255.0
    # 127 is the TIM STP flag. A cutout pass keeps all nonzero samples.
    v[:, :, 3] = (v[:, :, 3] > 0) if mask else 1.0
    image.pixels.foreach_set(v.ravel())
    image.pack()
    return image


def coat(name, key, image=None, kind="soil"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    connect = tree.links.new
    shader = tree.nodes.get("Principled BSDF")
    shader.location = (470, 250)
    tree.nodes.get("Material Output").location = (830, 250)

    def val(node, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            connect(value, node.inputs[socket])
        else:
            node.inputs[socket].default_value = value

    def product(x, y, a, b, amount=1.0):
        mix = make(tree, "MixRGB", x, y)
        mix.blend_type = "MULTIPLY"
        val(mix, 0, amount)
        val(mix, 1, a)
        val(mix, 2, b)
        return mix.outputs[0]

    def ramp(x, y, control, stops):
        node = make(tree, "ValToRGB", x, y)
        for e, (pos, c) in zip(node.color_ramp.elements, stops):
            e.position = pos
            e.color = (c, c, c, 1)
        val(node, 0, control)
        return node.outputs[0]

    position = make(tree, "NewGeometry", -1820, -300)

    def noise(x, y, scale, detail, rough):
        n = make(tree, "TexNoise", x, y)
        val(n, "Vector", position.outputs["Position"])
        val(n, "Scale", scale)
        val(n, "Detail", detail)
        val(n, "Roughness", rough)
        return n.outputs["Fac"]

    def bump(x, y, source, strength, distance, normal=None):
        b = make(tree, "Bump", x, y)
        val(b, "Strength", strength)
        val(b, "Distance", distance)
        val(b, "Height", source)
        if normal is not None:
            val(b, "Normal", normal)
        return b.outputs["Normal"]

    if kind == "water":
        color = "233826" if key == "ghastly_bayou" else "143843"
        mat.diffuse_color = rgb(color)
        val(shader, "Base Color", rgb(color))
        val(shader, "Roughness", 0.13)
        val(shader, "IOR", 1.333)
        val(shader, "Metallic", 0.25)
        val(shader, "Coat Weight", 0.36)
        swell = noise(-1300, 220, 0.23, 4, 0.56)
        ripples = noise(-1290, -200, 2.95, 3.3, 0.5)
        val(shader, "Normal", bump(-200, 40, ripples, 0.31, 0.069, bump(-680, 20, swell, 0.45, 0.3)))
        return mat
    tex = make(tree, "TexImage", -1630, 620)
    tex.image = image
    tex.interpolation = "Linear" if kind != "soil" else "Cubic"
    tex.extension = "REPEAT" if kind == "road" else "EXTEND"
    soil, structure = kind == "soil", kind == "prop"
    wet = key in ("ghastly_bayou", "pacific_harbor", "steel_mill")
    broad = noise(-1460, 128, 0.094 if soil else 0.54, 6, 0.71)
    grit = noise(-1460, -326, 3.8 if soil else 12, 5, 0.75)
    grain = ramp(-1110, -340, grit, [(0.30, 0.47), (0.67, 1.35)])
    patina = ramp(-1110, 95, broad, [(0.30, 0.62 if soil else 0.7), (0.72, 1.4 if soil else 1.26)])
    color = tex.outputs["Color"]
    if structure:
        attr = make(tree, "VertexColor", -1320, 883)
        attr.layer_name = "Pigmento"
        color = product(-1030, 686, color, attr.outputs[0])
        cut = make(tree, "Math", -458, 914)
        cut.operation = "GREATER_THAN"
        val(cut, 0, tex.outputs["Alpha"])
        val(cut, 1, 0.39)
        val(shader, "Alpha", cut.outputs[0])
    base = product(-759, 520, color, patina)
    tinted = product(-517, 477, base, grain, 0.58)
    val(shader, "Base Color", tinted)
    val(shader, "Metallic", 0.115 if structure else 0.01)
    val(
        shader,
        "Roughness",
        ramp(-293, 58, broad, [(0.17, 0.26 if wet else 0.41), (0.71, 0.72 if structure else 0.88)]),
    )
    relief = bump(-784, -330, tex.outputs["Color"], 0.32 if structure else 0.27, 0.21 if structure else 0.49)
    relief = bump(-511, -375, broad, 0.35, 0.45 if soil else 0.045, relief)
    relief = bump(-256, -360, grit, 0.36, 0.087 if soil else 0.023, relief)
    val(shader, "Normal", relief)
    return mat


def geometry(s, mat, smooth=False):
    mesh = bpy.data.meshes.new(s.label)
    xyz, tri = s.vertices, s.faces
    if smooth:
        # Weld tile boundaries without welding the discontinuous UVs on their loops.
        xyz, remap = np.unique(xyz, axis=0, return_inverse=True)
        tri = remap.ravel()[tri]
    mesh.vertices.add(len(xyz))
    mesh.vertices.foreach_set("co", np.ascontiguousarray(xyz, np.float32).ravel())
    mesh.loops.add(tri.size)
    mesh.loops.foreach_set("vertex_index", np.ascontiguousarray(tri, np.int32).ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set("loop_start", np.arange(0, tri.size, 3, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.materials.append(mat)
    uv = mesh.uv_layers.new(name="UV · origem")
    uv.data.foreach_set("uv", s.uv.ravel())
    if smooth:
        mesh.polygons.foreach_set("use_smooth", np.ones(len(tri), dtype=bool))
    if s.label.startswith("TMD "):
        colors = mesh.color_attributes.new(name="Pigmento", type="BYTE_COLOR", domain="CORNER")
        a = np.ones((tri.size, 4), np.float32)
        a[:, :3] = (s.tint.reshape(-1, 3) / 255.0) ** 2.2
        colors.data.foreach_set("color", a.ravel())
    mesh.update()
    return mesh


def terrain(world, group, original):
    g = world.ground
    mat = coat("Estratos · " + world.folder, world.key, packed_image(g.texture_path, world.soil))
    raw = continuous(g.vertices, g.faces, g.uvs, "Geo · arquivo de origem")
    obj = object_in(original, geometry(raw, mat), "Geo · coordenadas do editor")
    obj["origem"] = world.scene_path
    obj["triângulos"] = len(g.faces)
    land = object_in(group, geometry(world.surface, mat, smooth=True), "Solo · altura de jogo")
    land["fonte"] = "VigTerrain"
    land["unidade_vertical"] = 0.2048
    mask = land.vertex_groups.new(name="Encostas")
    vertices = land.data.vertices
    normals = np.empty((len(vertices), 3), np.float32)
    vertices.foreach_get("normal", normals.ravel())
    weights = np.clip((0.95 - normals[:, 2]) * 3, 0, 1)
    for i in range(1, 17):
        ix = np.flatnonzero(np.rint(weights * 16) == i)
        if len(ix):
            mask.add(ix.tolist(), i / 16, "REPLACE")
    sub = land.modifiers.new("Refino · encostas", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels, sub.render_levels = 1, 2
    sub.uv_smooth = "NONE"
    texture = bpy.data.textures.new("Rocha fragmentada", "CLOUDS")
    texture.noise_scale, texture.noise_depth = 3.45, 2
    disp = land.modifiers.new("Erosão · rocha", "DISPLACE")
    disp.texture = texture
    disp.vertex_group = mask.name
    disp.strength = 1.32 if world.key == "meteor_crater" else 0.77
    disp.direction = "Z"
    if world.water is not None:
        water = coat("Ondas curtas", world.key, kind="water")
        object_in(group, geometry(world.water, water), "Água · cota do cenário")
    return land


def objects(world, group, roads):
    mat = coat(
        "XOBF00 · estruturas", world.key, packed_image("TIM · " + world.folder, world.paint, True), "prop"
    )
    cache, pictures = {}, {}
    roots = []
    for item in world.structures:
        p = item.source
        coll = roads if item.junction else group
        root = object_in(coll, None, f"{p.name} · {p.object_id}", p.position)
        root.rotation_mode = "QUATERNION"
        root.rotation_quaternion = Matrix(p.rotation).to_quaternion()
        root["config"] = p.config
        root["origem"] = "JUNC" if item.junction else "HEAD"
        root["flags"] = p.flags
        roots.append(root)
        for geo in item.pieces:
            if id(geo) not in cache:
                cache[id(geo)] = geometry(geo, mat)
            prop = object_in(coll, cache[id(geo)], p.name + " · " + geo.label)
            prop.parent = root
            if item.junction or len(geo.faces) < 6:
                continue
            chamfer = prop.modifiers.new("Quinas · acabamento", "BEVEL")
            chamfer.limit_method = "ANGLE"
            chamfer.angle_limit = math.radians(36)
            chamfer.width = min(0.135, float(np.ptp(geo.vertices, axis=0).max()) * 0.004)
            chamfer.segments = 3
            chamfer.harden_normals = True
            chamfer.use_clamp_overlap = True
    for i, (geo, image) in enumerate(world.roads):
        key = image.tobytes()
        if key not in pictures:
            tex = packed_image(f"XRTP {len(pictures):02d}", image)
            pictures[key] = coat("Pavimento · " + tex.name, world.key, tex, "road")
        object_in(roads, geometry(geo, pictures[key], smooth=True), geo.label)
    return roots


def cameras(world, sc, group):
    lo, hi = world.extent
    mid = (lo + hi) / 2
    span = max((hi - lo)[:2])

    def camera(label, where, look, mm):
        data = bpy.data.cameras.new(label)
        data.lens = mm
        data.clip_end = 7900
        cam = object_in(group, data, label, where)
        cam.rotation_euler = (Vector(look) - Vector(where)).to_track_quat("-Z", "Y").to_euler()
        return cam

    main = camera("01 · Perspectiva", *VIEWS[world.key])
    full = camera("02 · Vista aérea", mid + np.array([0, -span * 0.54, span * 1.15]), mid, 42)
    full.data.type = "ORTHO"
    full.data.ortho_scale = max((hi[0] - lo[0]) * 1.075, (hi[1] - lo[1]) * 1.35)
    plan = camera("03 · Planta", mid + np.array([0, 0, span * 1.35]), mid, 50)
    plan.data.type = "ORTHO"
    plan.data.ortho_scale = span * 1.06
    sc.camera = main
    return full, plan


def configure(sc, world, group, samples):
    palette = list(ZONES[world.key])
    if world.key == "meteor_crater":
        palette[2:7] = ("ffe3c4", "36689a", "ffd09a", 25, 62)
    elif world.key == "steel_mill":
        palette[2:7] = ("ffbe8d", "39456a", "ffb36f", 15, 27)
    elif world.key == "pacific_harbor":
        palette[2:7] = ("ffd5b0", "466898", "ffbc86", 19, 112)
    elif world.key == "nuclear_plant":
        palette[6] = 32
    elif world.key == "ghastly_bayou":
        palette[6] = -21
    atmosphere(sc, SimpleNamespace(stage=world.key, params=palette), group)
    sc.world.mist_settings.start = 115
    sc.world.mist_settings.depth = 2300 if world.key != "ghastly_bayou" else 1420
    sc.render.engine = "CYCLES"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 7
    sc.cycles.use_denoising = True
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.samples = samples
    sc.cycles.max_bounces = 4
    sc.cycles.volume_bounces = 2
    sc.cycles.transparent_max_bounces = 16
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.36
    sc.render.filepath = "//" + world.key + ".png"
    sc.world.mist_settings.depth *= 1.35
    for area in bpy.context.screen.areas:
        if area.type != "VIEW_3D":
            continue
        space = area.spaces.active
        space.clip_end = 36000
        space.overlay.show_overlays = False
        space.region_3d.view_location = Vector((world.extent[0] + world.extent[1]) / 2)
        space.region_3d.view_distance = 750
        space.region_3d.view_perspective = "CAMERA"
        space.shading.type = "SOLID"
        space.shading.color_type = "TEXTURE"


def build(world, args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = world.key.replace("_", " ").title()

    def collection(name, hidden=False):
        group = bpy.data.collections.new(name)
        sc.collection.children.link(group)
        if hidden:
            group.hide_render = group.hide_viewport = True
        return group

    soil = collection("01  ·  Relevo e água")
    buildings = collection("02  ·  Estruturas originais")
    roads = collection("03  ·  Vias e entroncamentos")
    finish = collection("04  ·  Detalhes de superfície")
    photography = collection("05  ·  Luz e câmeras")
    anchors = collection("06  ·  Referências de jogo", True)
    backup = collection("07  ·  Terreno do editor", True)
    land = terrain(world, soil, backup)
    if args.draft:
        land.modifiers[0].render_levels = 1
    roots = objects(world, buildings, roads)
    if not args.draft:
        from surface_detail import enrich
        from vegetation import foliage

        enrich(world, roots, finish)
        if world.key in ORDER[4:]:
            from fabrication import industrial

            industrial(world, roots, finish)
        foliage(world, roots, finish)
    for k, xyz in world.markers.items():
        object_in(anchors, None, f"Partida {k}", xyz)
    for x, y, tag in sockets(world.key):
        obj = object_in(anchors, None, "Coleta " + str(tag), (x, y, world.ground.native_height(x, y)))
        obj.empty_display_type = "SPHERE"
        obj.empty_display_size = 1.5
    configure(sc, world, photography, args.samples)
    full, plan = cameras(world, sc, photography)
    if not args.draft:
        from cinema import architecture
        from photoreal import atmosphere_pass

        atmosphere_pass(world, sc, collection("08  ·  Ambiente natural"))
        architecture(world, roots, collection("09  ·  Arquitetura e iluminação local"))
    sc.render.resolution_x, sc.render.resolution_y = args.width, args.width * 9 // 16
    bpy.context.view_layer.objects.active = land
    bpy.context.view_layer.update()
    if args.save:
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(args.dest / (world.key + ".blend")), compress=True)

    def render(suffix):
        sc.render.filepath = str(args.dest / (world.key + suffix + ".png"))
        bpy.ops.render.render(write_still=True)

    if not args.no_views:
        render("")
    # Orthographic views intentionally show just the actual map boundary.
    for item in finish.objects:
        if item.name.startswith("Horizonte"):
            item.hide_render = True
    if args.aerial:
        sc.cycles.samples = min(4, args.samples)
        sc.camera = full
        sc.render.resolution_y = round(args.width * 0.85)
        sc.world.mist_settings.start = 3400
        sc.world.mist_settings.depth = 4200
        render("-aerea")
    if args.plan:
        sc.camera = plan
        sc.render.resolution_y = args.width
        sc.world.mist_settings.start = 3400
        render("-planta")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("stages", nargs="*")
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--samples", type=int, default=16)
    for attr in ("save", "draft", "aerial", "plan", "no-views"):
        parser.add_argument("--" + attr, action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    args.dest = args.dest.resolve()
    args.dest.mkdir(parents=True, exist_ok=True)
    with open_sources(args.source, require_scenes=True) as sources:
        for key in args.stages or ORDER:
            world = World(key, sources)
            print(world.audit(), flush=True)
            build(world, args)


if __name__ == "__main__":
    main()
