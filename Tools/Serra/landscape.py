"""Original sandstone pass. Metres, Z up. The road owns the middle 11 metres."""

from math import cos, hypot, pi, sin, tau
from random import Random

import bpy
from mathutils.bvhtree import BVHTree
from mathutils.noise import noise


class _Mesh:
    """Batch the small details into named editable meshes per stretch of terrain."""

    def __init__(self):
        self.vertices = []
        self.faces = []
        self.slots = {}
        self.indices = []
        self.smooth = []

    def point(self, x, y, z):
        self.vertices.append((x, y, z))
        return len(self.vertices) - 1

    def face(self, material, *points, smooth=False):
        self.faces.append(points)
        self.indices.append(self.slots.setdefault(material, len(self.slots)))
        self.smooth.append(smooth)

    def join_rings(self, lower, upper, material, smooth=False):
        for i in range(len(lower)):
            self.face(material, lower[i - 1], lower[i], upper[i], upper[i - 1], smooth=smooth)

    def create(self, name):
        if not self.faces:
            return
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for material in self.slots:
            mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index", self.indices)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)


def _stone(name, base, scale=0, relief=0, strata=False, haze=0):
    """Keep a flat PBR fallback for FBX. Cycles adds stratification and mineral grain."""
    mat = bpy.data.materials.new("Serra_" + name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    shader = nodes.get("Principled BSDF")
    mat.diffuse_color = (*base, 1)
    mat.roughness = 0.9
    shader.inputs["Roughness"].default_value = 0.9
    shader.inputs["Base Color"].default_value = (*base, 1)
    if haze:
        shader.inputs["Emission Color"].default_value = (0.49, 0.57, 0.71, 1)
        shader.inputs["Emission Strength"].default_value = haze
    if not scale:
        return mat

    def node(kind, x, y):
        item = nodes.new("ShaderNode" + kind)
        item.location = (x, y)
        return item

    pos = node("NewGeometry", -1260, 300).outputs["Position"]
    coord = pos
    if strata:
        stretch = node("VectorMath", -1020, 300)
        stretch.operation = "MULTIPLY"
        stretch.inputs[1].default_value = (0.11, 0.14, 3.5)
        link(pos, stretch.inputs[0])
        coord = stretch.outputs[0]
    bands = node("TexNoise", -800, 300)
    bands.inputs["Scale"].default_value = scale
    bands.inputs["Detail"].default_value = 5
    bands.inputs["Roughness"].default_value = 0.72
    link(coord, bands.inputs["Vector"])
    colors = node("ValToRGB", -560, 300)
    dark = colors.color_ramp.elements[0]
    dark.position = 0.28
    dark.color = (base[0] * 0.45, base[1] * 0.39, base[2] * 0.37, 1)
    light = colors.color_ramp.elements[1]
    light.position = 0.72
    light.color = (base[0] * 1.48, base[1] * 1.56, base[2] * 1.67, 1)
    link(bands.outputs["Fac"], colors.inputs[0])
    link(colors.outputs["Color"], shader.inputs["Base Color"])
    if relief:
        grain = node("TexNoise", -800, -90)
        grain.inputs["Scale"].default_value = relief
        grain.inputs["Detail"].default_value = 3
        grain.inputs["Roughness"].default_value = 0.68
        link(pos, grain.inputs["Vector"])
        bump = node("Bump", -300, -60)
        bump.inputs["Strength"].default_value = 0.56
        bump.inputs["Distance"].default_value = 0.17 / relief
        link(grain.outputs["Fac"], bump.inputs["Height"])
        link(bump.outputs[0], shader.inputs["Normal"])
    return mat


def _rise(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _height(x, y):
    d = abs(y) - 5.45
    ends = _rise((abs(x) - 245) / 17)
    return (
        -0.035
        + _rise(d * 1.2) * (0.04 + 0.13 * noise((x * 0.52, y, 13.1)))
        + _rise((d - 6) / 22) * (0.50 + 1.82 * noise((x * 0.14, y * 0.12, 7.8)))
        + _rise((d - 15) / 63) * (0.48 + 2.13 * noise((x * 0.038, y * 0.056, 4.5)))
        + _rise((d - 65) / 180) * (2 + 7 * noise((x * 0.019, y * 0.015, 2.7)))
        + ends * (6 + 8 * noise((x * 0.03, y * 0.04, 9.8)))
    )


def _valley(soil, dust):
    ground = {}
    xs = (
        [i * 0.78 for i in range(1, 46)]
        + [36 + i * 2.55 for i in range(21)]
        + [93, 99, 110, 125, 145, 163, 180, 201, 220, 238, 245, 250, 256, 264, 280, 331, 399, 481, 576, 698]
    )
    xs = [-x for x in reversed(xs)] + [0.0] + xs
    ys = (
        [5.45, 5.68, 6.05, 6.6, 7.2, 8.0, 9.0, 10, 11.3, 12.5]
        + [14 + 1.7 * i for i in range(16)]
        + [42 + i * 3.65 for i in range(15)]
        + [100, 110, 124, 143, 161, 180, 201, 235, 276, 331, 390, 470, 572, 678]
    )
    for sign, side in ((1, "Norte"), (-1, "Sul")):
        mesh = _Mesh()
        last = []
        for d in ys:
            row = [mesh.point(x, d * sign, _height(x, d * sign)) for x in xs[::sign]]
            if last:
                for i in range(1, len(row)):
                    mesh.face(soil, last[i - 1], last[i], row[i], row[i - 1], smooth=True)
            last = row
        mesh.create("Cascalho_" + side)
        ground[sign] = BVHTree.FromPolygons(mesh.vertices, mesh.faces)
    # Fill the gap beyond the asphalt ends to keep the distant horizon continuous.
    mesh = _Mesh()
    for sign in (1, -1):
        last = []
        for x in xs:
            if x < 238:
                continue
            row = [mesh.point(sign * x, y, _height(sign * x, y)) for y in (-5.45, 5.45)]
            if last:
                mesh.face(dust, *[last[0], row[0], row[1], last[1]][::sign], smooth=True)
            last = row
    mesh.create("Fim_do_vale")

    def surface_height(x, y):
        # The ground is deliberately coarser far from the lane. Snap details to
        # the actual triangles, not the high-frequency source function.
        tree = ground[1 if y >= 0 else -1]
        hit = tree.ray_cast((x, y, 100), (0, 0, -1))[0]
        return hit.z if hit else _height(x, y)

    return surface_height


def _horizon():
    for j, (distance, rgb) in enumerate(
        ((390, (0.191, 0.133, 0.119)), (515, (0.156, 0.151, 0.165)), (625, (0.211, 0.212, 0.246)))
    ):
        rock = _stone("Cordilheira_" + str(j), rgb, 0.19, 0.56, haze=0.19 + j * 0.12)
        mesh = _Mesh()
        last = []
        for dr, factor in [
            (-97, 0),
            (-62, 0.27),
            (-41, 0.48),
            (-27, 0.66),
            (-13, 0.83),
            (0, 1),
            (32, 0.51),
            (68, 0),
        ]:
            row = []
            for i in range(846):
                a = i * tau / 846
                u, v = cos(a), sin(a)
                h = (
                    28
                    + j * 10
                    + 18 * noise((u * 6, v * 6, j + 0.7))
                    + 7 * noise((u * 23, v * 23, j + 1.1))
                    + 5 * noise((u * 53, v * 53, j * 0.6))
                    + 3 * noise((u * 131, v * 131, j * 0.6))
                )
                r = distance + dr + 24 * noise((u * 14, v * 14, j + 0.3)) + 5 * noise((u * 40, v * 41, dr))
                z = -9 + h * factor + factor * 5 * noise((u * 61, v * 66, dr + 0.9))
                row.append(mesh.point(u * r, v * r, z))
            if last:
                for i in range(len(row)):
                    mesh.face(rock, last[i - 1], row[i - 1], row[i], last[i], smooth=True)
            last = row
        mesh.create("Horizonte_" + str(j))


# Fractions of cliff height and cross-section width. The broad talus fan gives
# way to steep jointed walls with recessed bedding and a resistant caprock.
_PROFILE = (
    (-0.32, 1.87),
    (0.08, 1.55),
    (0.24, 1.26),
    (0.38, 1),
    (0.41, 0.99),
    (0.48, 0.94),
    (0.51, 0.91),
    (0.56, 0.88),
    (0.74, 0.83),
    (0.76, 0.81),
    (0.87, 0.79),
    (0.90, 0.75),
    (0.915, 0.764),
    (0.95, 0.78),
    (0.99, 0.73),
    (1.0, 0.64),
)


def _butte(mesh, rng, materials, x, y, rx, ry, height, angle, count):
    base, rust, ochre = materials
    phase = rng.random() * 12
    slope = rng.uniform(-0.075, 0.075)
    contour = []
    for i in range(count):
        a = tau * i / count
        u, v = cos(a), sin(a)
        width = (
            1
            + 0.34 * noise((u * 2, v * 2, phase))
            + 0.19 * noise((u * 8.5, v * 8.5, phase - 2))
            + rng.uniform(-0.035, 0.035)
        )
        contour.append(
            (
                u * abs(u + 1.0e-9) ** -0.30 * width,
                v * abs(v + 1.0e-9) ** -0.30 * width,
                slope * u + 0.11 * noise((u * 2.3, v * 2.3, phase + 3.2)),
            )
        )
    last = []
    for layer, (t, radius) in enumerate(_PROFILE):
        ring = []
        for u, v, bias in contour:
            fissure = 0.065 * noise((u * rx * 1.3, v * ry * 1.3, phase + t))
            erosion = 0.058 * noise((u * 3.9, v * 4.3, t * 5.3 + phase))
            r = radius + fissure + erosion + rng.uniform(-0.017, 0.017)
            a = rx * u * r
            b = ry * v * r
            z = t + bias + rng.uniform(-0.005, 0.005) + 0.12 * noise((u * 6.9, v * 7.2, phase + t * 1.3))
            ring.append(
                mesh.point(
                    x + a * cos(angle) - b * sin(angle), y + a * sin(angle) + b * cos(angle), z * height
                )
            )
        if last:
            mat = base if layer <= 3 else (ochre if layer in {6, 9, 14, 15} else rust)
            mesh.join_rings(last, ring, mat, smooth=layer <= 3)
        last = ring
    centre = mesh.point(x, y, height * 1.006)
    for i in range(len(last)):
        mesh.face(ochre, centre, last[i - 1], last[i])


def _mesas(rng, dust):
    red = _stone("Arenito", (0.35, 0.113, 0.045), 0.69, 1.8, True, 0.082)
    gold = _stone("Ocre", (0.421, 0.158, 0.069), 0.81, 1.8, True, 0.082)
    far = _stone("Argila", (0.26, 0.116, 0.073), 0.55, 1.0, True, 0.128)
    pale = _stone("Siltito", (0.315, 0.15, 0.096), 0.68, 1.0, True, 0.128)
    # Centres, radii, height, orientation and the number of neighbouring stacks.
    shelves = (
        (59, 180, 43, 22, 18.6, -0.27, 3),
        (105, 171, 12, 12, 17, 0.1, 2),
        (126, 169, 5, 5, 16.5, -0.45, 0),
        (151, 224, 17, 14, 15, -0.23, 2),
        (175, 141, 19, 22, 20, -0.74, 3),
        (177, 110, 9, 8, 18.5, -0.55, 1),
        (128, 58, 38, 15, 11.8, -0.26, 2),
        (49, 99, 18, 9, 6.5, -0.16, 1),
        (-70, 178, 61, 38, 39, 0.51, 3),
        (-156, 95, 33, 25, 31, -0.4, 3),
        (200, -143, 62, 30, 48, 0.3, 3),
        (89, -109, 25, 21, 27, -0.46, 2),
        (-60, -135, 43, 21, 23, 0.7, 2),
        (-128, -94, 8, 7, 29, 0.64, 1),
        (-235, -95, 39, 25, 39, 0.01, 1),
    )
    for i, (x, y, rx, ry, h, a, n) in enumerate(shelves):
        mesh = _Mesh()
        materials = (dust, far, pale) if hypot(x, y) > 208 else (dust, red, gold)
        _butte(mesh, rng, materials, x, y, rx, ry, h, a, 101 if n > 1 else 64)
        for k in range(n):
            phi = -pi / 2 + (k - (n - 1) / 2) * 0.85
            dx, dy = cos(phi) * rx * 0.91, sin(phi) * ry * 0.91
            _butte(
                mesh,
                rng,
                materials,
                x + dx * cos(a) - dy * sin(a),
                y + dx * sin(a) + dy * cos(a),
                rx * rng.uniform(0.16, 0.35),
                ry * rng.uniform(0.23, 0.46),
                h * rng.uniform(0.56, 0.95),
                a,
                26,
            )
        mesh.create(f"Escarpa_{i + 1:02}")


def _stones(rng, soil, surface):
    palette = [
        soil,
        _stone("Quartzo", (0.47, 0.304, 0.188), 2.6, 11),
        _stone("Seixo", (0.24, 0.135, 0.078), 3.7, 11),
        _stone("Basalto", (0.112, 0.076, 0.053), 4.1, 11),
    ]
    for side in (1, -1):
        mesh = _Mesh()
        for j in range(326):
            if j < 190 and side == 1:
                x = rng.uniform(-8, 32)
                y = 5.55 + 13 * rng.random() ** 2
            else:
                x = rng.uniform(-98, 98)
                y = 5.6 + 46 * rng.random() ** 1.7
            y *= side
            r = min(0.036 + (abs(y) - 5.48) * 0.13, 0.73) * (0.20 + rng.random() ** 3)
            z = surface(x, y) - 0.15 * r - 0.009
            h = r * rng.uniform(0.51, 1.22)
            mat = rng.choice(palette)
            count = 5 if r < 0.22 else 7
            last = []
            for radius, t in ((0.80, -0.42), (1, 0.37), (0.67, 0.81)):
                ring = []
                for k in range(count):
                    a = (k + rng.uniform(-0.18, 0.18)) * tau / count
                    q = radius * r * rng.uniform(0.80, 1.12)
                    ring.append(
                        mesh.point(
                            x + q * cos(a), y + q * 0.8 * sin(a), z + h * (t + rng.uniform(-0.15, 0.15))
                        )
                    )
                if last:
                    mesh.join_rings(last, ring, mat)
                last = ring
                if r < 0.22 and t == 0.37:
                    break
            top = mesh.point(x - 0.18 * r, y, z + h)
            for k in range(count):
                mesh.face(mat, top, last[k - 1], last[k])
        mesh.create("Fragmentos_" + ("Norte" if side > 0 else "Sul"))


def _grass(mesh, rng, palette, x, y, size, count, surface, yucca=False):
    z = surface(x, y) - 0.041
    for j in range(count):
        a = rng.random() * tau
        u, v = cos(a), sin(a)
        t = (j + 0.4) / count
        reach = size * (0.14 + t * 0.88)
        h = size * (1 - t * 0.6) * rng.uniform(0.65, 1.15)
        w = size * rng.uniform(0.018, 0.04) * (1.42 if yucca else 1)
        b = t * size * (0.10 if yucca else 0.26)
        k = reach * 0.44
        mat = rng.choice(palette)
        base1 = mesh.point(x + u * b - w * v, y + v * b + w * u, z)
        base2 = mesh.point(x + u * b + w * v, y + v * b - w * u, z)
        mid1 = mesh.point(x + u * k - w * v, y + v * k + w * u, z + h * 0.70)
        mid2 = mesh.point(x + u * k + w * v, y + v * k - w * u, z + h * 0.70)
        top = mesh.point(x + reach * u, y + reach * v, z + h * (1 - 0.49 * t))
        mesh.face(mat, base1, base2, mid2, mid1)
        mesh.face(mat, mid1, mid2, top)


def _scrub(mesh, rng, palette, x, y, r, surface):
    z = surface(x, y) - 0.035
    for i in range(15):
        a = i * 2.39996
        p = rng.random()
        h = (0.86 - 0.45 * p) * r * rng.uniform(0.74, 1.24)
        u, v = cos(a), sin(a)
        bx, by = x + r * p * u, y + r * p * v
        w = r * 0.028
        mesh.face(
            palette[0],
            mesh.point(x - w * v, y + w * u, z),
            mesh.point(x + w * v, y - w * u, z),
            mesh.point(bx, by, z + h),
        )
        mat = rng.choice(palette[1:])
        for _ in range(8):
            f = rng.uniform(0.65, 1.08)
            angle = rng.random() * tau
            dx, dy = cos(angle) * r, sin(angle) * r
            lx, ly = x + f * (bx - x), y + f * (by - y)
            lz = z + f * h
            mesh.face(
                mat,
                mesh.point(lx, ly, lz - r * 0.13),
                mesh.point(lx + 0.16 * dx - 0.062 * dy, ly + 0.16 * dy + 0.062 * dx, lz + 0.062 * r),
                mesh.point(lx + 0.21 * dx, ly + 0.21 * dy, lz + r * rng.uniform(0.16, 0.28)),
                mesh.point(lx + 0.16 * dx + 0.062 * dy, ly + 0.16 * dy - 0.062 * dx, lz + 0.04 * r),
            )


def _plants(rng, surface):
    straw = [
        _stone("Capim", (0.35, 0.212, 0.066)),
        _stone("Palha", (0.56, 0.348, 0.123)),
        _stone("Semente", (0.208, 0.111, 0.046)),
    ]
    sage = [
        _stone("Galho", (0.093, 0.052, 0.024)),
        _stone("Artemisia", (0.115, 0.107, 0.043)),
        _stone("Folha", (0.219, 0.177, 0.058)),
        _stone("Salvia", (0.174, 0.16, 0.083)),
    ]
    yucca = [_stone("Iuca", (0.104, 0.124, 0.052)), _stone("Agave", (0.056, 0.079, 0.043)), straw[-1]]
    for side in (1, -1):
        for patch in range(3 if side > 0 else 2):
            mesh = _Mesh()
            close = patch == 0 and side > 0
            for i in range(28 if close else 20):
                x = rng.uniform(-6, 32) if close else rng.uniform(-104, 104)
                y = (6.35 + 11 * rng.random() ** 1.34 if close else 8 + 37 * rng.random()) * side
                if side < 0 and -9 < x < -2 and y > -12:
                    continue
                size = rng.uniform(0.26, 0.62) if close else rng.uniform(0.38, 1.1)
                if i % 7 == 0:
                    _grass(mesh, rng, yucca, x, y, size * 1.46, 37, surface, True)
                else:
                    _scrub(mesh, rng, sage, x, y, size, surface)
                for _ in range(rng.randint(4, 9)):
                    dx, dy = x + rng.uniform(-1.9, 1.9), y + rng.uniform(-1.2, 1.2)
                    if abs(dy) > 5.81:
                        _grass(mesh, rng, straw, dx, dy, rng.uniform(0.18, 0.39), 14, surface)
            mesh.create(f"Vegetacao_{'Norte' if side > 0 else 'Sul'}_{patch}")

    # Small clumps of scrub along remote washes. The low ridges retain sparse
    # vegetation instead of ending in a rectangular strip next to the road.
    for side, groups in ((1, 134), (-1, 52)):
        mesh = _Mesh()
        for _ in range(groups):
            x = rng.uniform(-39, 114) if side > 0 else rng.uniform(-123, 123)
            y = side * rng.uniform(22, 104)
            for _ in range(rng.randrange(4, 12)):
                dx, dy = x + rng.gauss(0, 3.8), y + rng.gauss(0, 1.6)
                if abs(dy) < 12:
                    continue
                z = surface(dx, dy) - 0.08
                r = rng.uniform(0.21, 0.61)
                mat = rng.choice([*sage[1:], *straw[1:]])
                for i in range(16):
                    a = i * 2.39996
                    u, v = r * cos(a), r * sin(a)
                    d = rng.uniform(0.25, 0.87)
                    tip = mesh.point(dx + d * u, dy + d * v, z + r * rng.uniform(0.42, 1.1))
                    b1 = mesh.point(dx + 0.33 * u - 0.09 * v, dy + 0.33 * v + 0.09 * u, z)
                    b2 = mesh.point(dx + 0.33 * u + 0.09 * v, dy + 0.33 * v - 0.09 * u, z)
                    mesh.face(mat, b2, b1, tip)
        mesh.create("Matagal_" + ("Norte" if side > 0 else "Sul"))


def build():
    """Build only the landscape. Leave lighting, road, camera and export to the caller."""
    rng = Random(5419)
    soil = _stone("Terra", (0.345, 0.193, 0.101), 0.91, 32.0)
    dust = _stone("Talude", (0.301, 0.135, 0.07), 0.25, 1.92, haze=0.036)
    surface = _valley(soil, dust)
    _horizon()
    _mesas(rng, dust)
    _stones(Random(1328), soil, surface)
    _plants(Random(8625), surface)
