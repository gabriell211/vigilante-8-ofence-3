"""Procedural desert highway. All geometry is in metres, with the pavement at Z = 0."""

import math
import random

import bpy
from mathutils import Vector


class _Batch:
    """Combine the hardware of each assembly into one exportable mesh."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.slots = {}
        self.indices = []

    def _face(self, material, vertices):
        self.faces.append(tuple(vertices))
        self.indices.append(self.slots.setdefault(material, len(self.slots)))

    def polygon(self, material, points):
        first = len(self.vertices)
        self.vertices.extend(points)
        self._face(material, range(first, len(self.vertices)))

    def sweep(self, material, rings):
        first = len(self.vertices)
        size = len(rings[0])
        self._face(material, reversed(range(first, first + size)))
        self.vertices.extend(rings[0])
        for ring in rings[1:]:
            self.vertices.extend(ring)
            for i in range(size):
                a, b = first + i, first + (i + 1) % size
                self._face(material, (a, b, b + size, a + size))
            first += size
        self._face(material, range(first, first + size))

    def box(self, material, center, size):
        x, y, z = center
        dx, dy, dz = (a / 2 for a in size)
        self.sweep(
            material,
            [
                [(x - dx, y - dy, h), (x + dx, y - dy, h), (x + dx, y + dy, h), (x - dx, y + dy, h)]
                for h in (z - dz, z + dz)
            ],
        )

    def tube(self, material, start, end, radius, sides=8, taper=1):
        a, b = Vector(start), Vector(end)
        axis = (b - a).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        circle = [
            radius * (math.cos(t) * u + math.sin(t) * v)
            for t in (math.tau * i / sides for i in range(sides))
        ]
        self.sweep(material, [[a + p for p in circle], [b + p * taper for p in circle]])

    def finish(self, name):
        if not self.faces:
            return
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for mat in self.slots:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", self.indices)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)


def _surface(name, color, roughness=0.7, metal=0.0):
    mat = bpy.data.materials.new("Highway " + name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    mat.metallic = metal
    mat.roughness = roughness
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    # Preserve a useful fallback when FBX drops procedural shader nodes.
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metal
    return mat


def _shader(tree, kind, xy, *inputs):
    node = tree.nodes.new("ShaderNode" + kind)
    node.location = xy
    for index, value in inputs:
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, node.inputs[index])
        else:
            node.inputs[index].default_value = value
    return node


def _noise(tree, coord, scale, detail, xy):
    return _shader(
        tree, "TexNoise", xy, ("Vector", coord), ("Scale", scale), ("Detail", detail), ("Roughness", 0.59)
    ).outputs["Fac"]


def _remap(tree, source, minimum, maximum, xy, low=0.28, high=0.72):
    return _shader(
        tree,
        "MapRange",
        xy,
        ("Value", source),
        ("From Min", low),
        ("From Max", high),
        ("To Min", minimum),
        ("To Max", maximum),
    ).outputs[0]


def _mul(tree, a, b, xy):
    node = _shader(tree, "Math", xy, (0, a), (1, b))
    node.operation = "MULTIPLY"
    return node.outputs[0]


def _grain_group():
    """Shared grain at world scale keeps patches and tyre marks on the same aggregate."""
    tree = bpy.data.node_groups.new("Highway aggregate", "ShaderNodeTree")
    for name in ("Value", "Relief", "Wear", "Roughness"):
        tree.interface.new_socket(name=name, in_out="OUTPUT", socket_type="NodeSocketFloat")
    out = tree.nodes.new("NodeGroupOutput")
    out.location = (670, 100)
    p = _shader(tree, "NewGeometry", (-1440, 300)).outputs["Position"]
    fine = _noise(tree, p, 116.0, 2.1, (-1160, 0))
    grit = _remap(tree, fine, 0.38, 1.85, (-900, 0), 0.32, 0.77)
    chip = _noise(tree, p, 19.0, 3.5, (-1160, -360))
    oxidation = _noise(tree, p, 0.42, 4.7, (-1160, 750))
    streaks = _shader(tree, "VectorMath", (-1450, 1110), (0, p), (1, (0.19, 3.2, 1.0)))
    streaks.operation = "MULTIPLY"
    rolled = _noise(tree, streaks.outputs[0], 1.2, 2.7, (-1160, 1120))
    weather = _mul(
        tree,
        _remap(tree, oxidation, 0.67, 1.39, (-900, 750)),
        _remap(tree, rolled, 0.84, 1.15, (-900, 1120)),
        (-610, 880),
    )
    minerals = _mul(tree, grit, _remap(tree, chip, 0.79, 1.21, (-900, -360)), (-380, 300))
    wear = _shader(tree, "MixRGB", (-440, -130), (0, 0.38), (1, chip), (2, fine)).outputs[0]
    tree.links.new(_mul(tree, weather, minerals, (0, 530)), out.inputs["Value"])
    tree.links.new(minerals, out.inputs["Relief"])
    tree.links.new(_remap(tree, wear, 0.0, 1.0, (0, -120), 0.485, 0.634), out.inputs["Wear"])
    tree.links.new(_remap(tree, chip, 0.58, 0.94, (0, -480)), out.inputs["Roughness"])
    return tree


def _pavement(group, name, color, paint=False):
    mat = _surface(name, color, 0.78)
    tree = mat.node_tree
    group_node = _shader(tree, "Group", (-1050, 220))
    group_node.node_tree = group
    grain = group_node.outputs
    bsdf = tree.nodes.get("Principled BSDF")
    base = tuple(mat.diffuse_color)
    if paint:
        base = _shader(
            tree, "MixRGB", (-760, 560), (0, grain["Wear"]), (1, base), (2, (0.076, 0.068, 0.065, 1.0))
        ).outputs[0]
    mix = _shader(tree, "MixRGB", (-455, 520), (0, 0.55 if paint else 1.0), (1, base), (2, grain["Value"]))
    mix.blend_type = "MULTIPLY"
    bump = _shader(
        tree, "Bump", (-440, 80), ("Height", grain["Relief"]), ("Strength", 0.54), ("Distance", 0.0017)
    )
    tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    tree.links.new(grain["Roughness"], bsdf.inputs["Roughness"])
    return mat


def _weathered(name, color, roughness, metal, scale, wood=False):
    mat = _surface(name, color, roughness, metal)
    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    p = _shader(tree, "NewGeometry", (-1500, 400)).outputs["Position"]
    if wood:
        axes = _shader(tree, "VectorMath", (-1280, 430), (0, p), (1, (1.0, 1.0, 0.066)))
        axes.operation = "MULTIPLY"
        p = axes.outputs[0]
    noise = _noise(tree, p, scale, 4.5, (-1030, 450))
    value = _remap(tree, noise, 0.35 if wood else 0.58, 1.48, (-800, 470))
    mix = _shader(tree, "MixRGB", (-480, 500), (0, 1.0), (1, tuple(mat.diffuse_color)), (2, value))
    mix.blend_type = "MULTIPLY"
    bump = _shader(
        tree,
        "Bump",
        (-480, 130),
        ("Height", noise),
        ("Strength", 0.31),
        ("Distance", 0.004 if wood else 0.001),
    )
    tree.links.new(mix.outputs[0], bsdf.inputs["Base Color"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return mat


def _strip(mesh, mat, x1, x2, y, width, z):
    mesh.polygon(
        mat,
        [(x1, y - width / 2, z), (x2, y - width / 2, z), (x2, y + width / 2, z), (x1, y + width / 2, z)],
    )


def _ribbon(mesh, mat, points, z):
    previous = None
    for i, (x, y, w) in enumerate(points):
        ax, ay = points[max(0, i - 1)][:2]
        bx, by = points[min(len(points) - 1, i + 1)][:2]
        k = 0.5 * w / max(1e-6, math.hypot(bx - ax, by - ay))
        dx, dy = (ay - by) * k, (bx - ax) * k
        right, left = (x - dx, y - dy, z), (x + dx, y + dy, z)
        if previous is not None:
            mesh.polygon(mat, (previous[0], right, left, previous[1]))
        previous = right, left


def _road(rng, mats):
    group = _grain_group()
    pavement = _pavement(group, "Basalt and bitumen", (0.078, 0.073, 0.069))
    shoulder = _pavement(group, "Dusty shoulder", (0.132, 0.108, 0.081))
    white = _pavement(group, "Chalk paint", (0.71, 0.695, 0.629), True)
    yellow = _pavement(group, "Chrome yellow", (0.91, 0.49, 0.034), True)
    patch = _pavement(group, "Repaved section", (0.055, 0.052, 0.049))
    seal = _surface("Crack sealant", (0.027, 0.025, 0.025), 0.56)
    rubber = _pavement(group, "Tyre rubber", (0.043, 0.041, 0.039))
    faded = _pavement(group, "Worn rubber", (0.061, 0.057, 0.054))
    road, lines, repairs, tyres = (_Batch() for _ in range(4))
    for x in range(-260, 260, 10):
        _strip(road, pavement, x, x + 10, 0, 10.06, 0)
        for sign in (1, -1):
            _strip(road, shoulder, x, x + 10, 5.265 * sign, 0.47, 0)
            _strip(lines, white, x, x + 10, 4.91 * sign, 0.135, 0.002)
        for y in (2.15, 2.36):
            _strip(lines, yellow, x, x + 10, y, 0.115, 0.002)
    for x in range(-252, 254, 12):
        _strip(lines, white, x - 1.35, x + 1.7, -1.79, 0.123, 0.002)
        lines.box(mats["steel"], (x, 2.255, 0.007), (0.109, 0.078, 0.014))
        lines.box(mats["amber"], (x, 2.255, 0.014), (0.114, 0.065, 0.008))
    for x, y, length, width in [
        (-15, 0.4, 3.61, 2.98),
        (7.8, -2.85, 4.45, 1.65),
        (-4, 3.54, 5.3, 1.47),
        (43, 0.34, 7.7, 2.53),
    ]:
        _strip(repairs, patch, x, x + length, y, width, 0.0004)
        for side in (-1, 1):
            _strip(repairs, seal, x, x + length, y + side * width / 2, 0.024, 0.0007)
        for end in (x, x + length):
            _strip(repairs, seal, end - 0.014, end + 0.014, y, width, 0.0008)

    for x, y, dx, dy in [
        (-4.6, -2.68, 3.34, -0.72),
        (-2.28, -2.91, 0.7, 1.18),
        (-7.1, 0.7, 1.35, -2.3),
        (3.09, 1.24, 1.9, 0.14),
        (1.5, -4.26, 2.6, -0.47),
        (10.3, 2.45, 1.13, 1.81),
    ]:
        path = [
            (
                x + dx * i / 37 + rng.uniform(-0.026, 0.026),
                y + dy * i / 37 + 0.084 * math.sin(i / 3.3) + rng.uniform(-0.031, 0.031),
                rng.uniform(0.009, 0.028),
            )
            for i in range(38)
        ]
        _ribbon(repairs, seal, path, 0.001)
    for y, start, stop, slope, curve in [
        (-0.8, -9, 2.2, -0.034, -0.009),
        (0.8, -9, 2.25, -0.034, -0.009),
        (-3.19, -9.5, 7.8, 0.09, 0.014),
        (3.74, 1.6, 13.4, 0.029, -0.002),
    ]:
        for offset, width, mat in [
            (-0.082, 0.034, faded),
            (-0.036, 0.041, rubber),
            (0.022, 0.05, faded),
            (0.078, 0.041, rubber),
        ]:
            path = []
            for i in range(57):
                x = start + (stop - start) * i / 56
                taper = min(1, (1 + min(i, 56 - i)) / 8.0)
                path.append(
                    (x, y + offset + slope * x + curve * x * x, width * taper * rng.uniform(0.81, 1.12))
                )
            _ribbon(tyres, mat, path, 0.0013)
    road.finish("Highway - asphalt")
    lines.finish("Highway - lane markings")
    repairs.finish("Highway - tar repairs")
    tyres.finish("Highway - brake marks")


def _barriers(mats):
    # The folded W profile is closed, including its back and thin rolled ends.
    front = [
        (5.167, 0.381),
        (5.167, 0.397),
        (5.088, 0.438),
        (5.088, 0.478),
        (5.154, 0.526),
        (5.154, 0.558),
        (5.088, 0.606),
        (5.088, 0.646),
        (5.167, 0.687),
        (5.167, 0.703),
    ]
    section = front[::-1] + [(y + 0.006, z) for y, z in front]
    steel, dark, wood = mats["steel"], mats["iron"], mats["wood"]
    pitch = 1.905
    for start, spans in [(-238.0, 28), (-55.0, 30), (91.0, 34)]:
        rail, posts = _Batch(), _Batch()
        for index in range(spans):
            x = start + index * pitch * 2
            rings = []
            for k in (0, 1, 2):
                t = index * 2 + k
                end = min(t, spans * 2 - t)
                drop, shift = (-0.77, 0.22) if end == 0 else (-0.22, 0.09) if end == 1 else (0, 0)
                rings.append(
                    [(x + k * pitch, y + shift + 0.004 * (index % 2), z + drop) for y, z in section]
                )
            rail.sweep(steel, rings)
        for i in range(1, 2 * spans):
            x = start + i * pitch
            end = i == 1 or i == 2 * spans - 1
            z = -0.22 if end else 0
            y = 0.09 if end else 0
            posts.box(wood, (x, 5.229 + y, 0.542 + z), (0.148, 0.112, 0.297))
            posts.box(dark, (x, 5.358 + y, 0.298 + z), (0.012, 0.155, 0.762))
            for face in (5.286, 5.43):
                posts.box(steel, (x, face + y, 0.298 + z), (0.119, 0.012, 0.762))
            posts.tube(dark, (x, 5.146 + y, 0.542 + z), (x, 5.156 + y, 0.542 + z), 0.023, 6)
            if i % 2 == 0 and abs(x) < 45:
                for h in (0.456, 0.628):
                    for dx in (-0.057, 0.057):
                        posts.tube(dark, (x + dx, 5.078, h), (x + dx, 5.092, h), 0.016, 6)
            if i % 5 == 0:
                posts.box(steel, (x, 5.235, 0.747), (0.091, 0.032, 0.158))
                posts.box(mats["white"], (x, 5.216, 0.77), (0.078, 0.01, 0.098))
                posts.box(mats["amber"], (x, 5.209, 0.77), (0.064, 0.007, 0.073))
        rail.finish(f"Highway - folded steel {start:g}")
        posts.finish(f"Highway - rail fittings {start:g}")


def _distribution(mats):
    poles, cables = _Batch(), _Batch()
    wood, iron = mats["wood"], mats["iron"]
    ceramic = _surface("Porcelain", (0.114, 0.148, 0.129), 0.26)
    wire = _surface("Cable", (0.018, 0.015, 0.012), 0.66, 0.39)
    y, step = 9.0, 42.5
    for i in range(-6, 7):
        x = 0.74 + i * step
        poles.tube(wood, (x, y, -1.1), (x, y, 8.14), 0.174, 10, 0.65)
        poles.box(wood, (x - 0.165, y, 7.82), (0.122, 2.78, 0.164))
        for side in (-1, 1):
            poles.tube(iron, (x - 0.1, y, 7.1), (x - 0.184, y + 0.94 * side, 7.82), 0.027, 5)
        for z in (1.68, 6.82, 7.19, 7.91):
            radius = 0.174 - 0.061 * (z + 1.1) / 9.24 + 0.004
            poles.tube(iron, (x, y, z), (x, y, z + 0.049), radius, 10)
        poles.box(iron, (x, y - 0.19, 6.82), (0.078, 0.33, 0.07))
        for dy, h in [(-1.16, 7.9), (0.44, 7.9), (1.18, 7.9), (-0.32, 6.855)]:
            center = (x - 0.165 if h > 7 else x, y + dy)
            poles.tube(iron, (*center, h), (*center, h + 0.242), 0.026, 6)
            for riser in (0.065, 0.115, 0.165):
                poles.tube(ceramic, (*center, h + riser), (*center, h + riser + 0.049), 0.077, 8, 0.59)
            if i == 6:
                continue
            sag = 0.89 if h < 7 else 1.05
            rings = []
            for j in range(21):
                t = j / 20
                u, v = center[0] + step * t, h + 0.234 - sag * 4 * t * (1 - t)
                rings.append(
                    [
                        (
                            u,
                            center[1] + 0.012 * math.cos(k * math.pi / 2),
                            v + 0.012 * math.sin(k * math.pi / 2),
                        )
                        for k in range(4)
                    ]
                )
            cables.sweep(wire, rings)
    poles.finish("Highway - distribution poles")
    cables.finish("Highway - overhead lines")


def _warning(mats, x, y):
    mesh = _Batch()
    yellow = _weathered("Safety yellow", (0.84, 0.49, 0.043), 0.48, 0.11, 13)
    ink = _surface("Traffic black", (0.011, 0.010, 0.008), 0.48)
    normal = Vector((-0.915, -0.404, 0)).normalized()
    right = Vector((-normal.y, normal.x, 0))
    origin = Vector((x, y, 2.28))

    def at(a, b, depth):
        return origin + right * a + Vector((0, 0, b)) + normal * depth

    def panel(mat, path, d):
        mesh.polygon(mat, [at(a, b, d) for a, b in path])

    def plate(mat, path, d0, d1):
        mesh.sweep(mat, [[at(a, b, d) for a, b in path] for d in (d0, d1)])

    def rectangle(a, b, w, h):
        return [
            (a - w / 2, b - h / 2),
            (a + w / 2, b - h / 2),
            (a + w / 2, b + h / 2),
            (a - w / 2, b + h / 2),
        ]

    def diamond(r):
        corner = 0.029
        return [
            (r - corner, corner),
            (corner, r - corner),
            (-corner, r - corner),
            (-r + corner, corner),
            (-r + corner, -corner),
            (-corner, -r + corner),
            (corner, -r + corner),
            (r - corner, -corner),
        ]

    plate(mats["steel"], rectangle(0, -1.59, 0.076, 3.96), -0.121, -0.025)
    plate(mats["steel"], diamond(0.693), -0.026, 0)
    panel(yellow, diamond(0.689), 0.002)
    panel(ink, diamond(0.661), 0.004)
    panel(yellow, diamond(0.625), 0.006)
    # A continuous winding-road symbol, built in the local plane of the sign.
    curve = [(0.112 * math.sin(math.tau * t), -0.381 + 0.57 * t) for t in (i / 32 for i in range(33))]
    panel(ink, [(a + 0.053, b) for a, b in curve] + [(a - 0.053, b) for a, b in reversed(curve)], 0.008)
    panel(ink, [(-0.154, 0.173), (0.154, 0.173), (0, 0.409)], 0.010)
    plate(mats["steel"], rectangle(0, -0.871, 0.615, 0.36), -0.026, 0)
    panel(yellow, rectangle(0, -0.871, 0.61, 0.355), 0.002)
    panel(ink, rectangle(0, -0.871, 0.59, 0.335), 0.004)
    panel(yellow, rectangle(0, -0.871, 0.554, 0.299), 0.006)
    for cx, strokes in [(-0.089, "abcde"), (0.089, "afcde")]:
        for key, a, b, w, h in [
            ("a", 0, 0.094, 0.132, 0.034),
            ("b", 0.049, 0.047, 0.034, 0.064),
            ("c", 0, 0, 0.132, 0.034),
            ("d", 0.049, -0.047, 0.034, 0.064),
            ("e", 0, -0.094, 0.132, 0.034),
            ("f", -0.049, 0.047, 0.034, 0.064),
        ]:
            if key in strokes:
                panel(ink, rectangle(cx + a, b - 0.871, w, h), 0.008)
    for h in (0.491, -0.505, -0.873):
        mesh.tube(mats["iron"], at(0, h, 0.005), at(0, h, 0.019), 0.013, 6)
    for n in range(19):
        h = -1.12 - n * 0.056
        mesh.tube(ink, at(0, h, -0.026), at(0, h, -0.024), 0.008, 6)
    mesh.finish(f"Highway - winding road {x:g}")


def _gravel(rng):
    stones = _Batch()
    colors = [
        _surface(f"Gravel {i}", c)
        for i, c in enumerate(
            [(0.21, 0.144, 0.092), (0.33, 0.216, 0.127), (0.097, 0.079, 0.056), (0.062, 0.053, 0.05)]
        )
    ]
    for side in (-1, 1):
        for i in range(660):
            x = rng.uniform(-14, 24) if i < 470 else rng.uniform(-90, 90)
            y = side * (5.49 - 0.75 * rng.random() ** 2)
            r = rng.uniform(0.004, 0.028) * (1.0 if abs(y) > 5.12 else 0.48)
            mat = rng.choice(colors)
            theta = rng.uniform(0, math.tau)
            base = [
                (
                    x + r * math.cos(theta + k * math.pi / 2),
                    y + r * 0.79 * math.sin(theta + k * math.pi / 2),
                    -0.001,
                )
                for k in range(4)
            ]
            tip = (x + r * 0.22, y, r * rng.uniform(0.3, 0.71))
            for k in range(4):
                stones.polygon(mat, [base[k - 1], base[k], tip])
    stones.finish("Highway - shoulder gravel")


def build():
    """Create only highway geometry and its materials in the active collection."""
    rng = random.Random(87501)
    mats = {
        "steel": _weathered("Galvanized steel", (0.328, 0.319, 0.294), 0.43, 0.73, 8.3),
        "wood": _weathered("Creosote", (0.124, 0.071, 0.04), 0.84, 0, 28, True),
        "iron": _weathered("Oxidized iron", (0.089, 0.071, 0.056), 0.56, 0.62, 7.8),
        "amber": _surface("Amber reflector", (0.96, 0.274, 0.022), 0.27, 0.19),
        "white": _surface("Porcelain white", (0.762, 0.71, 0.618), 0.43),
    }
    _road(rng, mats)
    _barriers(mats)
    _distribution(mats)
    _warning(mats, 12.65, 6.3)
    _gravel(rng)
