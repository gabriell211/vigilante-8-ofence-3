"""Editable 3D vegetation for the uploaded XOBF stage instances, Blender 4.3.

Each replacement is a linked mesh parented to the existing HEAD pivot. The
original TMD, UVs, materials and transforms remain intact. To restore a card,
disable its detail child and turn the original's viewport and render flags on.
"""

from math import cos, pi, sin, tau
from random import Random

import bpy
from mathutils import Vector

UP = Vector((0, 0, 1))
ORIGIN = Vector((0, 0, 0))
SPECIES = {
    "Pine_1": "Pinheiro alto",
    "Pine_2": "Abeto",
    "Cypress_1": "Cipreste",
    "AlleyTree_1": "Alameda",
    "Skinny": "Tronco seco",
    "SugarC_1": "Cana",
    "SugarC_2": "Canavial",
    "Palm_1": "Coqueiro",
    "Palm_2": "Palmeira",
    "Cactus1": "Saguaro",
    "Cactus2": "Cacto",
    "Tree": "Carvalho",
    "Tree2": "Carvalho jovem",
    "BushLarge": "Arbusto",
    "BushSmalll": "Arbusto baixo",
}


def _dir(t):
    return Vector((cos(t), sin(t), 0))


def _material(hex_color, bark=False):
    mat = bpy.data.materials.new(("Casca · " if bark else "Folhagem · ") + hex_color)
    rgb = tuple((int(hex_color[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    surface = nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = mat.diffuse_color
    surface.inputs["Roughness"].default_value = 0.82 if bark else 0.64
    surface.inputs["Specular IOR Level"].default_value = 0.22
    if not bark:
        surface.inputs["Sheen Weight"].default_value = 0.085
    coord = nodes.new("ShaderNodeTexCoord")
    coord.location = -1000, 90
    stretch = nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (5, 5, 0.7) if bark else (1, 1, 1)
    stretch.location = -800, 90
    link(coord.outputs["Object"], stretch.inputs[0])
    texture = nodes.new("ShaderNodeTexNoise")
    texture.location = -600, 90
    texture.inputs["Scale"].default_value = 3.4 if bark else 1.75
    texture.inputs["Detail"].default_value = 4.5 if bark else 2.5
    texture.inputs["Roughness"].default_value = 0.68
    link(stretch.outputs[0], texture.inputs["Vector"])
    tint = nodes.new("ShaderNodeValToRGB")
    tint.location = -320, 280
    for stop, k, c in zip(tint.color_ramp.elements, (0.26, 0.72), (0.48, 1.38)):
        stop.position = k
        stop.color = (*(v * c for v in rgb), 1)
    link(texture.outputs["Fac"], tint.inputs["Fac"])
    link(tint.outputs[0], surface.inputs["Base Color"])
    if bark:
        relief = nodes.new("ShaderNodeBump")
        relief.location = -280, -50
        relief.inputs["Strength"].default_value = 0.47
        relief.inputs["Distance"].default_value = 0.085
        link(texture.outputs["Fac"], relief.inputs["Height"])
        link(relief.outputs["Normal"], surface.inputs["Normal"])
    return mat


class Plant:
    def __init__(self, item, variant):
        self.kind = item.source.name
        self.rng = Random(6219 + item.source.config * 157 + variant * 29)
        self.vertices, self.faces, self.indices = [], [], []
        self.slots = {}
        self.bark = "584338"
        # Work in proportions of the actual local TMD height. Some pivots
        # lie halfway up the plant, and the tall palm starts far off axis.
        source = [Vector(v) for part in item.pieces for v in part.vertices]
        lo, hi = (Vector([fn(axis) for axis in zip(*source)]) for fn in (min, max))
        self.span = hi - lo
        self.h = self.span.z
        foot = [p for p in source if p.z < lo.z + self.h * 0.015]
        self.base = sum(foot, ORIGIN) / len(foot)
        self.base.z = lo.z
        self.radius = (self.span.x + self.span.y) / (4 * self.h)
        self.center = ((lo + hi) * 0.5 - self.base) / self.h
        self.center.z = 0

    def patch(self, points, polygons, color):
        start = len(self.vertices)
        self.vertices.extend(points)
        self.faces.extend(tuple(start + i for i in face) for face in polygons)
        self.indices.extend([self.slots.setdefault(color, len(self.slots))] * len(polygons))

    def branch(self, path, radii, color=None, sides=6, ribs=0):
        """Transport the stem section along its axis to avoid twisting at elbows."""
        tube, faces = [], []
        tangent = (path[1] - path[0]).normalized()
        normal = tangent.orthogonal().normalized()
        for k, (p, radius) in enumerate(zip(path, radii)):
            tangent = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
            normal = (normal - tangent * normal.dot(tangent)).normalized()
            side = tangent.cross(normal)
            for i in range(sides):
                a = tau * i / sides
                f = 1 + ribs * (-1 if i % 2 else 1)
                tube.append(p + (normal * cos(a) + side * sin(a)) * (radius * f))
                if k:
                    j, l = (k - 1) * sides + i, (k - 1) * sides + (i + 1) % sides
                    faces.append((j, l, l + sides, j + sides))
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple(range(len(tube) - sides, len(tube))))
        self.patch(tube, faces, color or self.bark)

    def blade(self, a, b, across, width, arch, color):
        # Fold along the vein so the two sides catch light differently.
        m = a.lerp(b, 0.45) + UP * arch
        wing = across * width
        self.patch(
            (a, m - wing, b, m + wing, m + UP * (width * 0.33)),
            ((0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)),
            color,
        )

    def frond(self, a, b, spread, count, palette):
        """A spray of pointed leaves around one twig."""
        r = self.rng
        for i in range(count):
            t = i / count
            theta = i * 2.4 + r.random()
            u, v = _dir(theta), _dir(theta + pi / 2)
            p = a.lerp(b, t)
            q = p + u * (spread * r.uniform(0.55, 1.2)) + UP * (spread * r.uniform(-0.5, 0.7))
            self.blade(p, q, v, spread * r.uniform(0.17, 0.38), spread * 0.2, r.choice(palette))

    def pine(self):
        r, radius = self.rng, self.radius
        tall = self.kind == "Pine_1"
        self.bark = "4d3c30"
        self.branch(
            [UP * t for t in (-0.035, 0.04, 0.51, 0.95, 1)],
            [0.032, 0.019, 0.012, 0.005, 0.001],
            sides=10,
            ribs=0.12,
        )
        greens = ("12291f", "203a33", "324c41", "435748")
        snow = ("afc4d2", "dae5e9", "ebf0f1")
        phase = r.random() * tau
        levels = 14 if tall else 11
        for k in range(levels):
            level = k / levels
            height = (0.14 if tall else 0.065) + level * (0.84 if tall else 0.90)
            d = radius * (1 - level) ** (0.60 if tall else 0.89)
            for j in range(7):
                a = phase + k * 2.42 + tau * j / 7 + r.uniform(-0.21, 0.21)
                u, v = _dir(a), _dir(a + pi / 2)
                length = d * r.uniform(0.64, 1.07)
                origin = UP * (height + r.uniform(-0.016, 0.016))
                shoulder = origin + u * (length * 0.48) - UP * (length * 0.11)
                tip = origin + u * length + UP * (0.042 * level - 0.036 * (1 - level))
                self.branch([origin, shoulder, tip], [0.0063, 0.003, 0.00075], sides=4)
                for i in range(11):
                    t = (i + 0.6) / 12
                    start = origin.lerp(shoulder, 2 * t) if t < 0.5 else shoulder.lerp(tip, 2 * t - 1)
                    scale = (0.074 if tall else 0.112) * (1 - level * 0.59) * (1 - t * 0.49)
                    end = start + (v * ((-1) ** i) + u * 0.43) * scale * r.uniform(0.68, 1.3) + UP * 0.008
                    self.blade(start, end, u, scale * 0.47, scale * 0.22, r.choice(greens))
                    for side in (-1, 1):
                        self.blade(
                            start.lerp(end, 0.24),
                            end + u * (scale * 0.36 * side) - UP * (scale * 0.24),
                            v,
                            scale * 0.27,
                            scale * 0.11,
                            r.choice(greens),
                        )
                    if r.random() < (0.63 if tall else 0.84):
                        self.blade(
                            start + UP * 0.004,
                            end + UP * 0.003,
                            u,
                            scale * 0.45,
                            scale * 0.31,
                            r.choice(snow),
                        )
        self.frond(UP * 0.91, UP * 0.995, 0.027, 32, greens + snow)

    def palm(self):
        r = self.rng
        short = self.kind == "Palm_2"
        self.bark = "70533c"
        root = self.center
        height = 0.205 if short else 0.827

        def stem(t):
            return root * (t * t) + UP * (height * t)

        steps = 8 if short else 40
        path, radii = [], []
        for k in range(steps + 1):
            t = k / steps
            width = (0.081 if short else 0.017) * (1.25 - 0.46 * t + 0.042 * sin(26 * t))
            path.extend((stem(t - 0.022 / height / steps), stem(t)))
            radii.extend((width * 0.91, width * 1.05))
        self.branch(path, radii, sides=10)
        hub = stem(1)
        for k in range(23):
            theta = k * 2.399
            u, v = _dir(theta), _dir(theta + pi / 2)
            self.blade(
                hub - UP * (0.02 + r.random() * 0.045),
                hub + u * 0.053 - UP * r.uniform(0.056, 0.105),
                v,
                0.015,
                0.026,
                r.choice(("59432e", "8c6941", "9a773c")),
            )
        for j in range(20):
            theta = j * 2.399 + r.uniform(-0.16, 0.16)
            u, v = _dir(theta), _dir(theta + pi / 2)
            f = j / 19
            reach = self.radius * (0.29 + 0.73 * (1 - f) ** 0.54) * r.uniform(0.87, 1.05)
            arch = self.radius * r.uniform(0.47, 0.78)
            drop = 0.75 * f - 0.095 if short else 0.402 * f - 0.246

            def rachis(t, u=u, reach=reach, drop=drop, arch=arch):
                return hub + u * (t * reach) + UP * (t * drop + t * (1 - t) * arch)

            color = ("5b7025", "72882e", "849434") if f > 0.56 else ("244921", "345821", "4a6621")
            self.branch(
                [rachis(i / 9) for i in range(10)],
                [self.radius * (0.026 - 0.0025 * i) for i in range(10)],
                "758539",
                sides=4,
            )
            for i in range(22):
                for side in (-1, 1):
                    t = 0.085 + i * 0.041 + r.random() * 0.014
                    d = self.radius * (0.085 + 0.22 * sin(pi * t)) * r.uniform(0.72, 1.06)
                    p = rachis(t)
                    q = (
                        rachis(min(1.03, t + 0.1))
                        + v * (d * side)
                        + u * (0.15 * d)
                        - UP * (d * r.uniform(0.48, 1.23))
                    )
                    along = (rachis(t + 0.01) - p).normalized()
                    self.blade(p, q, along, self.radius * r.uniform(0.026, 0.042), d * 0.18, r.choice(color))

    def cane(self):
        r = self.rng
        wide = self.kind == "SugarC_2"
        colors = ("435228", "677431", "879044", "a49851", "7a7a35")
        for j in range(106 if wide else 23):
            p = self.center + Vector(
                (r.uniform(-0.44, 0.44) * self.span.x / self.h, r.uniform(-0.14, 0.14), 0)
            )
            u = _dir(r.random() * tau)
            q = p + UP * r.uniform(0.53, 0.92) + u * r.uniform(0.02, 0.105)
            self.branch([p - UP * 0.065, q], [0.013, 0.004], r.choice(colors), sides=4)
            for i in range(10):
                theta = 0.2 * j + i * 2.41
                a = p.lerp(q, 0.22 + 0.085 * i)
                b = a + _dir(theta) * r.uniform(0.085, 0.205) + UP * (0.022 * i - 0.106)
                self.blade(a, b, _dir(theta + pi / 2), r.uniform(0.013, 0.024), 0.083, r.choice(colors))

    def broadleaf(self):
        r, radius = self.rng, self.radius
        swamp, small = self.kind == "Cypress_1", self.kind.startswith("Bush")
        autumn = self.kind in ("Tree", "Tree2")
        colors = (
            ("4f2515", "70371f", "93502c", "a8642a", "6a2a1b")
            if autumn
            else ("162e21", "25402c", "314c38", "486043", "536137")
            if swamp
            else ("1c381d", "344f24", "51672c", "7d8631", "435c27")
        )
        self.bark = "4c4032" if swamp else "584432"
        scale = 0.036 if swamp else 0.016 if small else 0.03
        h = 0.07 if small else 0.41 if self.kind == "AlleyTree_1" else 0.25
        mid = UP * h + _dir(1.3) * 0.01
        self.branch(
            [UP * -0.04, UP * 0.046, mid, self.center * 0.6 + UP * 0.59, UP * 0.91],
            [scale * 2.4, scale * 1.81, scale, scale * 0.65, 0.004],
            sides=12,
            ribs=0.18,
        )
        if not small:
            for k in range(9):
                u = _dir(k * 2.4)
                self.branch(
                    [mid * 0.76, u * scale * 1.45 + UP * 0.05, u * scale * r.uniform(2.6, 4) - UP * 0.028],
                    [scale * 0.45, scale * 0.67, scale * 0.1],
                    sides=6,
                )
        branches = 19 if small else 15 if swamp else 12
        for k in range(branches):
            a = 2.39996 * k + r.random() * 0.35
            u, v = _dir(a), _dir(a + pi / 2)
            f = k / branches
            base = mid.lerp(UP * 0.76, f)
            reach = (0.27 + 0.49 * (1 - f) ** 0.58) * radius
            level = 0.082 + 0.78 * f if small else 0.43 + 0.44 * f
            end = self.center + u * reach + UP * (level + r.uniform(-0.05, 0.06))
            elbow = base.lerp(end, 0.54) + v * r.uniform(-0.052, 0.052) + UP * r.uniform(-0.074, 0.046)
            self.branch([base, elbow, end], [scale * 0.61, scale * 0.4, 0.0045])
            for i in range(6 if swamp else 5):
                t = (i + 0.1) / 5.25
                stem = elbow.lerp(end, t)
                tip = (
                    stem
                    + (v * ((-1) ** i) + u * 0.54) * radius * r.uniform(0.16, 0.34)
                    + UP * r.uniform(0.012, 0.14)
                )
                self.branch([stem, tip], [0.009, 0.002], sides=4)
                spread = radius * (0.115 if swamp else 0.16)
                for j in range(5):
                    fork = _dir(j * 2.4 + a)
                    point = tip + fork * spread + UP * r.uniform(-0.048, 0.058)
                    self.frond(stem.lerp(tip, 0.68), point, spread, 12, colors)
                    if swamp and r.random() < 0.74:
                        # Spanish moss droops below individual branches, not a flat canopy.
                        bottom = point + fork * 0.036 - UP * r.uniform(0.12, 0.34)
                        for side in (-1, 1):
                            m = bottom + v * (0.018 * side) + UP * r.uniform(-0.028, 0.064)
                            self.blade(point, m, v, 0.011, 0.039, r.choice(("4b582e", "6a7153", "334932")))
                            self.frond(point, m, 0.028, 10, colors)

    def snag(self):
        r = self.rng
        self.bark = "524338"
        path = [UP * t + _dir(t * 12) * 0.012 for t in (-0.055, 0.08, 0.38, 0.73, 0.98)]
        self.branch(path, [0.055, 0.038, 0.026, 0.016, 0.009], sides=12, ribs=0.17)
        for i in range(17):
            u = _dir(i * 2.4)
            p = path[3].lerp(path[4], r.random()) if i < 6 else path[1].lerp(path[2], r.random())
            self.branch([p, p + u * 0.035 + UP * r.uniform(0.01, 0.08)], [0.01, 0.003], sides=4)

    def cactus(self):
        r = self.rng
        first = self.kind == "Cactus1"
        skin = "50683b"

        def arm(points, widths):
            path = [Vector(p) for p in points]
            top, radius = path[-1], widths[-1]
            path.extend((top + UP * (radius * 0.59), top + UP * radius))
            widths.extend((radius * 0.81, 0.004))
            self.branch(path, widths, skin, 32, 0.125)
            for k in range(1, len(path) - 2):
                a, b = path[k], path[k + 1]
                if abs(b.z - a.z) < 0.05:
                    continue
                count = max(1, round((b.z - a.z) / 0.035))
                for j in range(count):
                    t = j / count
                    rad = (1 - t) * widths[k] + t * widths[k + 1]
                    for n in range(12):
                        u = _dir(n * pi / 6)
                        p = a.lerp(b, t) + u * (rad * 0.94)
                        self.blade(
                            p,
                            p + u * 0.021 + UP * 0.014,
                            _dir(n * pi / 6 + pi / 2),
                            0.0036,
                            0.003,
                            r.choice(("dcc17d", "aa8e52")),
                        )

        if first:
            arm(
                [(0, 0, -0.04), (0, 0, 0.08), (-0.018, 0.032, 0.28), (-0.083, 0, 0.58), (-0.087, 0, 0.949)],
                [0.063, 0.069, 0.059, 0.056, 0.051],
            )
            arm(
                [(-0.039, 0.007, 0.36), (-0.015, -0.087, 0.382), (0.006, -0.14, 0.43), (0.006, -0.14, 0.55)],
                [0.032, 0.037, 0.039, 0.034],
            )
            arm(
                [
                    (-0.066, 0.014, 0.51),
                    (-0.070, 0.12, 0.544),
                    (-0.081, 0.164, 0.595),
                    (-0.081, 0.164, 0.659),
                ],
                [0.029, 0.035, 0.035, 0.029],
            )
        else:
            arm(
                [(0, -0.06, -0.04), (0, -0.06, 0.18), (-0.017, -0.11, 0.51), (0, -0.082, 0.934)],
                [0.088, 0.072, 0.064, 0.066],
            )
            arm(
                [(-0.019, -0.049, -0.016), (-0.012, 0.054, 0.11), (0.049, 0.115, 0.23), (0.07, 0.12, 0.339)],
                [0.072, 0.08, 0.077, 0.073],
            )

    def mesh(self, materials):
        if self.kind.startswith("Pine"):
            self.pine()
        elif self.kind.startswith("Palm"):
            self.palm()
        elif self.kind.startswith("Cactus"):
            self.cactus()
        elif self.kind.startswith("SugarC"):
            self.cane()
        elif self.kind == "Skinny":
            self.snag()
        else:
            self.broadleaf()
        # Match the original width and height without moving the trunk off
        # its source root. Extend roots slightly down through the ground.
        bounds = [max(c) - min(c) for c in zip(*self.vertices)]
        factor = Vector(
            (self.span.x / bounds[0], self.span.y / bounds[1], self.span.z / max(p.z for p in self.vertices))
        )
        mesh = bpy.data.meshes.new(SPECIES[self.kind] + " · copa e raízes")
        mesh.from_pydata([p * factor + self.base for p in self.vertices], [], self.faces)
        for color in self.slots:
            key = color, color == self.bark
            if key not in materials:
                materials[key] = _material(*key)
            mesh.materials.append(materials[key])
        mesh.polygons.foreach_set("material_index", self.indices)
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.faces))
        mesh.update()
        return mesh


def foliage(world, roots, group):
    """Add linked 3D plants at matching Structure pivots; return instance count."""
    if len(world.structures) != len(roots):
        raise ValueError("Each source structure requires its matching Blender root")
    cache, materials = {}, {}
    count = 0
    for index, (item, root) in enumerate(zip(world.structures, roots)):
        name = item.source.name
        if name not in SPECIES or item.junction:
            continue
        variant = index % 2 if name in ("Tree", "Tree2", "Pine_1", "Pine_2") else 0
        key = (item.source.config, variant)
        if key not in cache:
            cache[key] = Plant(item, variant).mesh(materials)
        # Hide only the old plant geometry, never the pivot or unrelated children.
        for child in root.children:
            if child.type == "MESH" and child.data.name.startswith("TMD "):
                child.hide_viewport = child.hide_render = True
                child["original_editável"] = True
        detail = bpy.data.objects.new(SPECIES[name] + " · " + str(item.source.object_id), cache[key])
        group.objects.link(detail)
        detail.parent = root
        detail["origem"] = name
        count += 1
    return count
