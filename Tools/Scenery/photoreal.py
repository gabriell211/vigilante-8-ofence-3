"""Cycles atmosphere, layered geology, water and ground cover for the restored arenas.

Call atmosphere_pass(world, sc, group) after cameras and lighting. All detail is
procedural and local to Blender. The play mesh, object atlas and pivots are untouched.
"""

import random
from math import cos, radians, sin, tau

import bpy
import numpy as np
from mathutils import Vector

# Horizon, high sky, sun, elevation, cloud threshold, air visibility (metres).
WEATHER = {
    "alaskan_pipeline": ("b8cfdf", "2e608d", "ffdcb2", 20, 0.44, 1860),
    "winter_games": ("bcd8ee", "1c5592", "fff2d8", 29, 0.50, 2310),
    "meteor_crater": ("e8c9aa", "2a5581", "ffdaaa", 23, 0.55, 2350),
    "ghastly_bayou": ("bbc9b7", "436f80", "ffe3b6", 21, 0.43, 1270),
    "launch_site": ("cfe1ec", "14548c", "fff1d3", 35, 0.51, 2370),
    "nuclear_plant": ("bbd1e0", "2f5c94", "ffe5bd", 26, 0.49, 2160),
    "steel_mill": ("e2b39c", "424e75", "ffb97c", 13, 0.46, 1890),
    "pacific_harbor": ("d8cabc", "335886", "ffd09a", 18, 0.48, 2080),
}
COLD = {"alaskan_pipeline", "winter_games"}
WET = {"ghastly_bayou", "launch_site", "pacific_harbor"}


def _color(code, gain=1.0):
    return tuple(gain * (v / 255) ** 2.2 for v in bytes.fromhex(code)) + (1,)


class Graph:
    def __init__(self, tree):
        self.tree = tree

    def node(self, kind, x, y, **settings):
        n = self.tree.nodes.new("ShaderNode" + kind)
        n.location = x, y
        for name, value in settings.items():
            setattr(n, name, value)
        return n

    def wire(self, node, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, node.inputs[socket])
        else:
            node.inputs[socket].default_value = value

    def op(self, op, x, y, a, b=None, vector=False):
        n = self.node("VectorMath" if vector else "Math", x, y, operation=op)
        self.wire(n, 0, a)
        if b is not None:
            self.wire(n, 1, b)
        return n.outputs[1 if op == "DOT_PRODUCT" else 0]

    def ramp(self, x, y, field, *pairs):
        node = self.node("ValToRGB", x, y)
        stops = node.color_ramp.elements
        for idx, (p, value) in enumerate(pairs):
            target = stops[idx] if idx < 2 else stops.new(p)
            target.position = p
            target.color = value if isinstance(value, tuple) else (value, value, value, 1)
        self.wire(node, 0, field)
        return node.outputs[0]

    def mix(self, x, y, f, a, b, op="MIX"):
        node = self.node("MixRGB", x, y, blend_type=op)
        for i, value in enumerate((f, a, b)):
            self.wire(node, i, value)
        return node.outputs[0]

    def noise(self, x, y, p, scale, detail, rough=0.6, warp=0.0):
        node = self.node("TexNoise", x, y)
        for name, value in (
            ("Vector", p),
            ("Scale", scale),
            ("Detail", detail),
            ("Roughness", rough),
            ("Distortion", warp),
        ):
            self.wire(node, name, value)
        return node.outputs["Fac"]

    def bump(self, x, y, height, strength, distance, normal=None):
        n = self.node("Bump", x, y)
        self.wire(n, "Height", height)
        self.wire(n, "Distance", distance)
        self.wire(n, "Strength", strength)
        if normal is not None:
            self.wire(n, "Normal", normal)
        return n.outputs["Normal"]


def _atmosphere(sc, key):
    horizon, zenith, sun, elevation, cover, depth = WEATHER[key]
    light = next(o for o in sc.objects if o.type == "LIGHT" and o.data.type == "SUN")
    # Keep the original art-directed azimuth. The glare follows the physical sun.
    v = light.rotation_euler.to_matrix() @ Vector((0, 0, 1))
    v.z = 0
    v.normalize()
    angle = radians(elevation)
    v = v * cos(angle) + Vector((0, 0, sin(angle)))
    light.rotation_euler = (-v).to_track_quat("-Z", "Y").to_euler()
    light.data.color = _color(sun)[:3]
    light.data.energy = 4.6 if key == "ghastly_bayou" else 6.2 if key in COLD else 6.7
    light.data.angle = radians(1.5 if cover < 0.47 else 0.82)
    sky = sc.world
    graph = Graph(sky.node_tree)
    sky.node_tree.nodes.clear()
    coord = graph.node("TexCoord", -2210, 220).outputs["Generated"]
    separate = graph.node("SeparateXYZ", -2000, 510)
    graph.wire(separate, 0, coord)
    z = graph.op("MAXIMUM", -1800, 680, separate.outputs["Z"], 0)
    grad = graph.ramp(
        -1440, 860, z, (0, _color(horizon, 1.45)), (0.31, _color(zenith, 1.55)), (0.86, _color(zenith, 0.57))
    )
    # Perspective projection onto two cloud decks. Offset the second sample
    # toward the sun to produce bright edges and a shaded underside.
    scale = graph.op("ADD", -1810, 370, z, 0.082)
    p = graph.op("DIVIDE", -1610, 360, coord, scale, vector=True)
    drift = graph.op("ADD", -1400, 45, p, tuple(v * 0.092), vector=True)
    field = graph.noise(-1170, 460, p, 1.38, 7.1, 0.62, 0.21)
    blocking = graph.noise(-1170, 50, drift, 1.38, 4.6, 0.61, 0.21)
    fringe = graph.op("SUBTRACT", -940, -80, field, blocking)
    fringe = graph.op("MULTIPLY", -745, -90, fringe, 2.35)
    density = graph.op("SUBTRACT", -520, -120, field, fringe)
    shadow = graph.ramp(
        -280,
        -100,
        density,
        (0.32, _color(sun, 2.75)),
        (0.60, _color("8497b2", 1.43)),
        (0.49, _color("e4e9ee", 1.48)),
    )
    opacity = graph.ramp(-930, 425, field, (cover - 0.028, 0), (cover + 0.076, 1))
    mask = graph.ramp(-930, 730, z, (0, 0.04), (0.21, 1))
    alpha = graph.op("MULTIPLY", -580, 460, opacity, mask)
    cloud = graph.mix(20, 450, alpha, grad, shadow)
    cosine = graph.op("DOT_PRODUCT", -1020, -420, coord, tuple(v), vector=True)
    halo = graph.op("MAXIMUM", -810, -430, cosine, 0)
    glow = graph.op("POWER", -580, -400, halo, 19)
    disc = graph.op("POWER", -580, -620, halo, 3800)
    color = graph.mix(220, 210, glow, cloud, _color(sun, 1.55), "ADD")
    color = graph.mix(420, 210, disc, color, _color(sun, 21), "ADD")
    # Simplify the environment for secondary diffuse rays. Reflections keep clouds.
    path = graph.node("LightPath", 410, -140)
    ambient = graph.mix(630, 260, path.outputs["Is Diffuse Ray"], color, _color("b2cae4", 0.96))
    bg = graph.node("Background", 850, 260)
    graph.wire(bg, "Color", ambient)
    graph.wire(bg, "Strength", 0.88 if key in COLD else 1.06)
    graph.wire(graph.node("OutputWorld", 1060, 260), 0, bg.outputs[0])
    sky.mist_settings.start = 92
    sky.mist_settings.depth = depth * 1.13
    sky.cycles.sampling_method = "MANUAL"
    sky.cycles.sample_map_resolution = 512
    # The mist pass reaches one before the far shore in the bayou. Test for
    # an actual camera hit so distant ridges never abruptly lose their haze.
    sc.view_layers[0].use_pass_z = True
    layers = next(n for n in sc.node_tree.nodes if n.type == "R_LAYERS")
    for node in sc.node_tree.nodes:
        if node.type == "MIX_RGB":
            node.inputs[2].default_value = _color(horizon, 0.85)
        elif node.type == "MATH" and node.operation == "LESS_THAN":
            sc.node_tree.links.new(layers.outputs["Depth"], node.inputs[0])
            node.inputs[1].default_value = sc.camera.data.clip_end
        elif node.type == "GLARE":
            node.threshold = 2.6
            node.mix = -0.76
    sc.view_settings.exposure = -0.24 if key in COLD else -0.04
    sc.cycles.sample_clamp_indirect = 5


def _waves(obj, key):
    swamp = key == "ghastly_bayou"
    mat = obj.active_material
    tree = mat.node_tree
    tree.nodes.clear()
    g = Graph(tree)
    p = g.node("NewGeometry", -1740, 110).outputs["Position"]
    q = g.op("MULTIPLY", -1530, 420, p, (0.64, 2.1, 0.7), vector=True)
    swell = g.noise(-1290, 410, q, 0.126, 3.2, 0.53, 0.20)
    p2 = g.op("MULTIPLY", -1530, -150, p, (1.18, 3.5, 0.6), vector=True)
    ripple = g.noise(-1280, -165, p2, 0.73, 3.5, 0.59, 0.27)
    wind = g.noise(-1290, 840, p, 0.022, 3.2)
    tint = g.ramp(
        -980,
        780,
        wind,
        (0.27, _color("0e1e19" if swamp else "08222d")),
        (0.67, _color("435337" if swamp else "175064")),
    )
    rough = g.ramp(-961, 390, wind, (0.29, 0.072), (0.66, 0.205))
    mask = g.ramp(-953, -110, wind, (0.28, 0.07), (0.66, 0.35))
    normal = g.bump(-560, 160, swell, 0.37, 0.13 if swamp else 0.42)
    normal = g.bump(-280, 170, ripple, mask, 0.044 if swamp else 0.089, normal)
    bsdf = g.node("BsdfPrincipled", 50, 430)
    for name, value in (
        ("Base Color", tint),
        ("Roughness", rough),
        ("IOR", 1.333),
        ("Metallic", 0.18),
        ("Coat Weight", 0.43),
        ("Coat Roughness", 0.108),
        ("Normal", normal),
        ("Coat Normal", normal),
    ):
        g.wire(bsdf, name, value)
    g.wire(g.node("OutputMaterial", 430, 350), 0, bsdf.outputs[0])


def _rock(mat, key):
    # Preserve the scene's UV atlas on flats and introduce strata only on slopes.
    g = Graph(mat.node_tree)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.location = 1500, 390
    mat.node_tree.nodes.get("Material Output").location = 1870, 390
    surface = shader.inputs["Base Color"].links[0].from_socket
    base_bump = shader.inputs["Normal"].links[0].from_socket
    geo = g.node("NewGeometry", -1770, -1120)
    slopes = g.node("SeparateXYZ", -1550, -820)
    g.wire(slopes, 0, geo.outputs["Normal"])
    position = geo.outputs["Position"]
    dry = key == "meteor_crater"
    cold = key in COLD
    stone = (
        ("512c22", "cc8451", "a6532b")
        if dry
        else (("303540", "9ba3a7", "56606f") if cold else ("39312c", "998470", "645448"))
    )
    erosion = g.noise(-1450, -1140, position, 0.11, 4.5, 0.71)
    warped = g.op("MULTIPLY", -1170, -1120, erosion, 0.22)
    slope = g.op("ADD", -965, -845, slopes.outputs[2], warped)
    blend = g.ramp(-760, -801, slope, (0.78 if cold else 0.84, 1), (0.955 if cold else 1, 0))
    layer = g.op("MULTIPLY", -1510, -1590, position, (0.038, 0.05, 0.84), vector=True)
    contour = g.noise(-1260, -1570, layer, 0.66, 4.3, 0.65, 0.075)
    pigment = g.ramp(
        -955,
        -1540,
        contour,
        (0.22, _color(stone[0])),
        (0.72, _color(stone[1])),
        (0.46, _color(stone[2])),
        (0.52, _color(stone[0], 1.43)),
    )
    # Broken vertical erosion channels rather than a repeating Voronoi outline.
    flutes = g.op("MULTIPLY", -1480, -1990, position, (1.1, 1.1, 0.19), vector=True)
    seams = g.noise(-1230, -1990, flutes, 0.53, 5.2, 0.72, 0.39)
    cut = g.ramp(-936, -2040, seams, (0.26, 0.42), (0.65, 1.15), (0.43, 0.78))
    strata = g.mix(-600, -1480, 1, pigment, cut, "MULTIPLY")
    var = g.ramp(-585, -1130, erosion, (0.24, 0.48), (0.78, 1.64))
    strata = g.mix(-340, -1100, 1, strata, var, "MULTIPLY")
    flat = g.mix(580, 350, 0.20, surface, var, "MULTIPLY")
    if cold:
        frost = g.ramp(-120, -840, slopes.outputs[2], (0.77, 0), (0.995, 0.37))
        flat = g.mix(810, 280, frost, flat, _color("d5e3eb"))
    result = g.mix(1110, 220, blend, flat, strata)
    g.wire(shader, "Base Color", result)
    ridges = g.mix(100, -1030, 1, contour, cut, "MULTIPLY")
    amount = g.op("MULTIPLY", 560, -670, blend, 0.50)
    g.wire(shader, "Normal", g.bump(980, -490, ridges, amount, 0.46, base_bump))


def _skyline(world, sc):
    """Sculpt the decorative skyline only. The map and archived mesh stay distinct."""
    ridge = sc.objects.get("Horizonte · exterior")
    if ridge is None:
        return
    from mathutils import noise

    key = world.key
    dry, cold = key == "meteor_crater", key in COLD
    marsh = key == "ghastly_bayou"
    geometry = ridge.data
    xyz = np.empty((len(geometry.vertices), 3), np.float32)
    geometry.vertices.foreach_get("co", xyz.ravel())
    z = xyz[:, 2] - float(world.extent[0][2])

    # Two interleaved frequencies create long exposed ridges with smaller cuts.
    def ridge_field(scale, seed):
        return (
            np.fromiter(
                (
                    noise.ridged_multi_fractal(
                        (x / scale, y / scale, seed), 0.91, 2.09, 4, 1.03, 1.94, noise_basis="PERLIN_NEW"
                    )
                    for x, y in xyz[:, :2]
                ),
                dtype=np.float32,
            )
            - 0.89
        )

    folds = ridge_field(116, 9.41)
    cracks = ridge_field(36, 4.68)
    strength = 68 if key == "winter_games" else 38 if cold else 11 if marsh else 23
    relief = z + strength * (folds * 0.81 + cracks * 0.35)
    if dry:
        # Broad, slightly tilted benches with eroded rims and softer talus below.
        floor = np.floor(relief / 48)
        fraction = relief / 48 - floor
        relief = 48 * (floor + 0.50 + 0.41 * np.tanh((fraction - 0.5) * 11) + 0.18 * (fraction - 0.5))
        relief += 3.4 * cracks
    xyz[:, 2] += (relief - z) * np.clip((z + 15) / 44, 0, 1)
    geometry.vertices.foreach_set("co", xyz.ravel())
    geometry.update()
    texture = bpy.data.textures.new("Arestas · rocha exposta", "CLOUDS")
    texture.noise_type = "HARD_NOISE"
    texture.noise_scale = 18.4 if cold else 12.3
    texture.noise_depth = 3
    modifier = ridge.modifiers.new("Desgaste · cristas", "DISPLACE")
    modifier.texture = texture
    modifier.direction = "Z"
    modifier.strength = 29 if cold else 6.5 if marsh else 14
    # Original materials here are also used by structural details. Keep them
    # intact and replace only the skyline's slots with a dedicated rock shader.
    mat = bpy.data.materials.new("Horizonte · afloramentos")
    mat.use_nodes = True
    g = Graph(mat.node_tree)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    geo = g.node("NewGeometry", -1870, 240)
    normal = g.node("SeparateXYZ", -1620, 580)
    g.wire(normal, 0, geo.outputs["Normal"])
    p = geo.outputs["Position"]
    veins = g.op("MULTIPLY", -1610, -30, p, (0.14, 0.13, 1.38) if dry else (1, 1, 0.36), vector=True)
    bedding = g.noise(-1390, -60, veins, 0.084, 5.7, 0.65, 0.33)
    gullies = g.noise(-1390, -460, p, 0.043, 6.4, 0.70)
    coarse = g.noise(-1380, 380, p, 0.0104, 4.1, 0.66)
    stone = (
        ("612f20", "d18555", "995539")
        if dry
        else ("212a35", "85929b", "495363")
        if cold
        else ("1c2420", "696945", "333f29")
        if key in WET or key == "nuclear_plant"
        else ("332b28", "99816c", "665145")
    )
    mat.diffuse_color = _color(stone[2])
    rock = g.ramp(
        -1100, -70, bedding, (0.28, _color(stone[0])), (0.74, _color(stone[1])), (0.49, _color(stone[2]))
    )
    drift = g.ramp(-1120, 300, coarse, (0.26, 0.42), (0.71, 1.56))
    color = g.mix(-775, 120, 0.87, rock, drift, "MULTIPLY")
    if cold:
        edge = g.op("MULTIPLY", -1100, 710, gullies, 0.86)
        fill = g.op("ADD", -850, 665, normal.outputs[2], edge)
        snow = g.ramp(-635, 655, fill, (0.84, 0), (0.99, 1))
        frost = g.ramp(-770, 370, bedding, (0.23, _color("8494af")), (0.71, _color("eff8ff")))
        color = g.mix(-350, 535, snow, color, frost)
    base = g.bump(-764, -350, gullies, 0.74, 13.2)
    surface = g.bump(-430, -180, bedding, 0.58, 4.26, base)
    g.wire(bsdf, "Normal", surface)
    g.wire(bsdf, "Base Color", color)
    g.wire(bsdf, "Roughness", 0.92)
    for i in range(len(geometry.materials)):
        geometry.materials[i] = mat


def _protected(world):
    """Conservative grid of paving, structures, junctions and start positions."""
    x0, _, y0, _ = world.ground.bounds
    origin = np.array((x0, y0))
    pitch = 65536 / 10000
    occupied = np.zeros((256, 256), bool)

    def rectangle(lo, hi, padding):
        i, j = np.maximum(0, np.floor((lo[:2] - origin - padding) / pitch).astype(int))
        a, b = np.maximum(0, np.ceil((hi[:2] - origin + padding) / pitch).astype(int))
        occupied[i : a + 1, j : b + 1] = True

    for structure in world.structures:
        rectangle(*structure.bounds(), 1.7)
    for point in world.markers.values():
        rectangle(np.asarray(point), np.asarray(point), 9)
    for road, _ in world.roads:
        ij = np.rint((road.vertices[:, :2] - origin) / pitch).astype(int)
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                occupied[(ij[:, 0] + u).clip(0, 255), (ij[:, 1] + v).clip(0, 255)] = True

    def blocked(xy):
        index = np.floor((xy - origin) / pitch).astype(int).clip(0, 255)
        return occupied[index[:, 0], index[:, 1]]

    return blocked


def _erosion(land, blocked, key):
    verts = land.data.vertices
    p = np.empty((len(verts), 3), np.float32)
    n = np.empty_like(p)
    verts.foreach_get("co", p.ravel())
    verts.foreach_get("normal", n.ravel())
    mask = land.vertex_groups["Encostas"]
    mask.remove(list(range(len(verts))))
    # A broad falloff avoids the single-vertex spikes of hard slope thresholds.
    weights = np.clip((0.96 - n[:, 2]) * 3.6, 0, 1)
    weights = weights * weights * (3 - 2 * weights)
    weights[blocked(p[:, :2])] = 0
    for level in range(1, 17):
        ids = np.flatnonzero(np.rint(16 * weights) == level)
        if len(ids):
            mask.add(ids.tolist(), level / 16, "REPLACE")
    disp = next(m for m in land.modifiers if m.type == "DISPLACE")
    disp.strength = 2.08 if key == "meteor_crater" else 1.17 if key in COLD else 0.87
    disp.texture.noise_scale = 5.4
    disp.texture.noise_depth = 3


def _batch(group, label, vertices, triangles, palette, indices):
    if not triangles:
        return
    m = bpy.data.meshes.new(label)
    m.from_pydata(vertices, [], triangles)
    for code in palette:
        mat = bpy.data.materials.new(label + " · " + code)
        mat.diffuse_color = _color(code)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = mat.diffuse_color
        bsdf.inputs["Roughness"].default_value = 0.87
        m.materials.append(mat)
    m.polygons.foreach_set("material_index", indices)
    m.polygons.foreach_set("use_smooth", [True] * len(indices))
    m.update()
    group.objects.link(bpy.data.objects.new(label, m))


def _cover(world, sc, group, blocked):
    """Sample real dry triangles; roots and rock bases intersect the sampled plane."""
    rng = random.Random(world.key + "|meadow")
    key = world.key
    snowy = key in COLD
    dry = key == "meteor_crater"
    mire = key == "ghastly_bayou"
    rough = (
        ("86593b", "b2764b", "794a34", "b8865c")
        if dry
        else (("58616b", "756e67", "9ca0a0", "d2d8db") if snowy else ("685f51", "494641", "807664", "64635a"))
    )
    leaves = (
        ("a38949", "938455", "afa05d", "76683c")
        if dry or snowy
        else (("465024", "3b4b23", "677234", "868249") if mire else ("616336", "4a5927", "757845", "a49452"))
    )
    rock_v, rock_f, rock_ids = [], [], []
    grass_v, grass_f, grass_ids = [], [], []
    land = world.surface
    a, b, c = land.vertices[land.faces].transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    normal /= np.maximum(1.0e-6, np.linalg.norm(normal, axis=1)[:, None])
    pos = (a + b + c) / 3
    valid = ~blocked(pos[:, :2]) & (normal[:, 2] > 0.885)
    if world.water is not None:
        valid &= pos[:, 2] > world.water.vertices[0, 2] + 0.11
    # Use original atlas colour to favour natural soil over grey concrete.
    uv = np.mean(land.uv, axis=1)
    h, w = world.soil.shape[:2]
    tint = world.soil[(uv[:, 1] * h).astype(int), (uv[:, 0] * w).astype(int), :3].astype(float)
    if not dry and not snowy:
        valid &= (tint[:, 1] > tint[:, 2] * 1.12) & (tint[:, 1] > tint[:, 0] * 0.85)
    camera = np.array(sc.camera.location)
    aim = np.array(sc.camera.rotation_euler.to_matrix() @ Vector((0, 0, -1)))
    distance = np.linalg.norm(pos - camera, axis=1)
    visible = ((pos - camera) @ aim > 0.73 * distance) & (distance < 545)
    candidates = np.flatnonzero(valid)
    nearby = np.flatnonzero(valid & visible)
    if not len(candidates):
        return
    sites = rng.sample(list(candidates), min(800, len(candidates)))
    sites += rng.sample(list(nearby), min(1580, len(nearby)))
    for k in sites:
        # Barycentric locations stay inside the tested face, away from seams.
        u, v = rng.uniform(0.09, 0.76), rng.uniform(0.09, 0.76)
        if u + v > 0.93:
            u, v = 0.85 - u, 0.85 - v
        x, y, z = a[k] + (b[k] - a[k]) * u + (c[k] - a[k]) * v
        x, y, z = float(x), float(y), float(z)
        if rng.random() < (0.61 if dry or snowy else 0.22):
            radius = 0.21 + 1.32 * rng.random() ** 2
            # Scattered scree with a low, chipped crown and buried lower ring.
            for j in range(3):
                d = radius if not j else radius * rng.uniform(0.16, 0.54)
                px, py = (
                    (x, y) if not j else (x + rng.uniform(-2, 2) * radius, y + rng.uniform(-2, 2) * radius)
                )
                base = world.ground.native_height(px, py)
                if base is None:
                    continue
                start = len(rock_v)
                color = rng.randrange(3)
                heading = rng.random() * tau
                outline = [rng.uniform(0.7, 1.15) for _ in range(7)]
                for tier, (height, scale) in enumerate(((-0.72, 0.97), (0.19, 1), (0.55, 0.58))):
                    for l in range(7):
                        th = heading + l * tau / 7
                        r = d * outline[l] * scale
                        rock_v.append(
                            (
                                px + r * cos(th) + tier * d * 0.067,
                                py + r * sin(th) * 0.81,
                                base + d * (height + rng.uniform(-0.105, 0.105)),
                            )
                        )
                        if tier:
                            m = start + (tier - 1) * 7
                            right, left = m + l, m + (l + 1) % 7
                            rock_f.append((right, left, left + 7, right + 7))
                            rock_ids.append(3 if snowy and tier == 2 else color)
                rock_f.append(tuple(range(start + 14, start + 21)))
                rock_ids.append(3 if snowy else color)
            continue
        if snowy or normal[k, 2] < 0.956:
            continue
        size = rng.uniform(0.45, 1.28) * (0.72 if dry else 1.68 if mire else 1)
        tone = rng.randrange(3)
        for i in range(19):
            t = i * 2.4 + rng.uniform(-0.25, 0.25)
            dx, dy = cos(t), sin(t)
            step = size * rng.uniform(0.03, 0.51)
            px, py = x + dx * step, y + dy * step
            height = world.ground.native_height(px, py)
            if height is None:
                continue
            start = len(grass_v)
            rise = size * rng.uniform(0.51, 1.13)
            arch = size * rng.uniform(0.16, 0.79)
            width = size * rng.uniform(0.025, 0.069)
            for s in (-1, 1):
                grass_v.append((px + s * width * dy, py - s * width * dx, height - 0.125))
            for s in (-1, 1):
                grass_v.append(
                    (
                        px + arch * 0.32 * dx + s * width * dy,
                        py + arch * 0.32 * dy - s * width * dx,
                        height + rise * 0.69,
                    )
                )
            grass_v.append((px + arch * dx, py + arch * dy, height + rise))
            grass_f.extend(((start, start + 1, start + 3, start + 2), (start + 2, start + 3, start + 4)))
            grass_ids.extend((tone, tone if rng.random() < 0.57 else 3))
    _batch(group, "Afloramentos · seixos", rock_v, rock_f, rough, rock_ids)
    _batch(group, "Gramíneas · margem", grass_v, grass_f, leaves, grass_ids)


def atmosphere_pass(world, sc, group):
    """Apply the environment once, after restored_blender.configure and cameras."""
    _atmosphere(sc, world.key)
    land = sc.objects["Solo · altura de jogo"]
    _skyline(world, sc)
    blocked = _protected(world)
    _erosion(land, blocked, world.key)
    _rock(land.active_material, world.key)
    if world.water is not None:
        _waves(sc.objects["Água · cota do cenário"], world.key)
    _cover(world, sc, group, blocked)
