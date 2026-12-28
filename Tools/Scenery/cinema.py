"""Architectural cladding, mechanical assemblies and practical lighting for Cycles."""

import random
from math import cos, radians, sin, tau

import bpy
from atelier import object_in, paint
from geometry import PAINT, Model
from mathutils import Vector
from surface_detail import link

FINISH = {
    "travertine": ("af8766", 0, 0.26, 0),
    "adobe": ("966443", 0, 0.25, 0),
    "cork": ("674a3b", 0, 0.24, 0),
    "flint": ("443e3b", 0.05, 0.24, 0),
    "porcelain": ("e4dbbf", 0.22, 0.46, 0),
    "pine": ("29403b", 0, 0.31, 0),
    "gas": ("ffad54", 0.05, 0.5, 18),
    "torch": ("ff5c1d", 0.1, 0.26, 34),
    "lantern": ("ffb462", 0.25, 0.32, 1.3),
    "oxide": ("9a3125", 0.32, 0.35, 0),
    "glasshouse": ("153746", 0.5, 0.89, 0),
    "coral": ("ef4c23", 0.23, 0.6, 0),
    "beam": ("ceeaff", 0.12, 0.66, 20),
}
WARM = (1, 0.42, 0.15)
ICE = (0.44, 0.76, 1)


class Shop:
    def __init__(self, group, root, palette):
        self.group, self.root, self.palette = group, root, palette
        self.m = Model()
        self.rng = random.Random(127 + int(root.location.y))

    def light(self, point, power=480, tint=WARM, radius=1.25):
        lamp = bpy.data.lights.new("Refletor", "POINT")
        lamp.energy = power
        lamp.shadow_soft_size = radius
        lamp.color = tint
        obj = object_in(self.group, lamp, "Luz · " + self.root.name, point)
        obj.parent = self.root

    def text(self, body, point, angle, size, col):
        data = bpy.data.curves.new(body, "FONT")
        data.body = body
        data.size = size
        data.align_x = data.align_y = "CENTER"
        data.extrude = 0.038
        data.bevel_depth = 0.017
        if col not in self.palette:
            self.palette[col] = paint(col, *PAINT[col])
        data.materials.append(self.palette[col])
        obj = object_in(self.group, data, body, point)
        obj.rotation_euler = (tau / 4, 0, radians(angle))
        obj.parent = self.root

    def antenna(self, x, y, z, h):
        m = self.m
        m.pipe((x, y, z), (x, y, z + h), 0.23, "silver", 10, 0.08)
        for i in range(3):
            m.beam((x - 1.1, y, z + h - 2 - i * 1.35), (x + 1.1, y, z + h - 2 - i * 1.35), 0.13, "black")
        for i in range(4):
            a = i * tau / 4
            m.pipe((x + cos(a) * 4, y + sin(a) * 4, z), (x, y, z + h * 0.53), 0.055, "steel", 5)
        m.ball((x, y, z + h), (0.36, 0.36, 0.43), "torch")

    def cabinet(self, x, y, z):
        m = self.m
        m.box((x, y, z + 1.65), (5, 4, 3.3), "steel")
        for i in range(11):
            m.box((x, y + 2, z + 0.42 + i * 0.22), (4.4, 0.21, 0.12), "dark")
        for i in (-1, 1):
            m.pipe((x + i * 1.2, y, z + 3.29), (x + i * 1.2, y, z + 3.51), 1.07, "black", 24)
            for j in range(-4, 5):
                a = x + i * 1.2 + j * 0.21
                m.beam((a, y - 0.94, z + 3.54), (a, y + 0.94, z + 3.54), 0.09, "silver")

    def finish(self):
        obj = link(self.group, self.root.name + " · Apliques", self.m, self.palette)
        obj.parent = self.root
        bevel = obj.modifiers.new("Arestas de luz", "BEVEL")
        bevel.width = 0.043
        bevel.segments = 2
        bevel.angle_limit = 0.62
        bevel.harden_normals = True


def lodge(a, world):
    m, rng = a.m, a.rng
    # Random bond with staggered joints, preserving both window openings.
    for face in range(4):
        for i in range(24):
            z = -6.45 + i * 1.35
            segments = (
                ((-11.6, -3.86), (3.86, 11.6))
                if face % 2 == 0 and min(abs(z + 1), abs(z - 16.34)) < 4
                else ((-11.6, 11.6),)
            )
            for start, end in segments:
                while start < end:
                    w = rng.uniform(1.3, 3.95)
                    if start + w > end - 1:
                        w = end - start
                    along = start + 0.5 * w
                    dx, dy = [(along, 12), (-12, along), (along, -12), (12, along)][face]
                    m.box(
                        (-33.84 + dx, 1.08 + dy, z),
                        (w - 0.046, rng.uniform(0.33, 0.81), 1.31),
                        rng.choice(("adobe", "cork", "travertine", "stone", "adobe")),
                        90 * face,
                    )
                    start += w
    for z in (-1, 16.34):
        for y in (14.08, -11.86):
            for dh in (-3.6, 3.6):
                m.box((-33.84, y, z + dh), (8.4, 1.07, 0.49), "porcelain")
            for x in (-36.83, -30.86):
                m.box((x, y, z), (0.3, 0.44, 7.1), "cork")
    for x in range(-42, 39, 10):
        m.pipe((x, 13.82, -7.43), (x, 16.64, -7.43), 0.128, "black")
        m.pipe((x, 16.64, -7.94), (x, 16.64, -7.33), 0.76, "dark", 16, 0.19)
        m.ball((x, 16.64, -8.08), (0.43, 0.43, 0.24), "gas")
        a.light((x, 16.6, -8.62), 390)
    for x in (-42.55, -14.23, 7.68, 35.94):
        for direction in (-1, 1):
            m.beam((x, 31.55, -19.47), (x + direction * 3.4, 31.55, -15.46), 0.44, "cork")
        a.light((x, 33.71, -16.93), 430)
    for x in (-7, 0, 7):
        a.cabinet(x, -13, -7.48)
    a.antenna(-33.84, 1.08, 43.86, 9.8)
    a.light((-37, 5, 33), 2200)
    for s in (-1, 1):
        m.pipe((-33.84 + s * 11.4, 13.78, -7), (-33.84 + s * 11.4, 13.78, 25.7), 0.23, "rust")
        for z in (-1, 7, 14, 23):
            m.box((-33.84 + s * 11.4, 13.78, z), (1.1, 0.73, 0.29), "dark")


def jump(a, world):
    m = a.m
    matrix = a.root.matrix_world
    for j in range(5):
        y = -72 + j * 37
        top = 15.06 + 0.702 * y - 12.2
        bottom = []
        for x in (-10, 10):
            p = matrix @ Vector((x, y, 0))
            z = world.ground.native_height(p.x, p.y) - p.z - 1
            bottom.append(z)
            if z >= top - 2:
                continue
            m.box((x, y, z), (6, 8, 4), "concrete")
            m.box((x, y, z + 2.02), (6.25, 8.21, 0.34), "snow")
            m.pipe((x, y, z), (x, y, top), 1.64, "steel", 20, 1.17)
            for t in (z + 2.5, top - 1):
                m.pipe((x, y, t - 0.51), (x, y, t), 1.86, "oxide", 18)
            m.beam((x, y, top - 5), (x, y, top + 3), 1.57, "steel")
        z = max(bottom) + 1
        while top - z > 5:
            end = min(top, z + 17)
            m.beam((-10, y, z), (10, y, end), 0.79, "dark")
            m.beam((10, y, z), (-10, y, end), 0.79, "dark")
            m.beam((-10, y, end), (10, y, end), 0.86, "oxide")
            z = end
    for s in (-1, 1):
        for y in (-98, -52, -6, 40, 86):
            z = 15.06 + 0.702 * y
            x = s * 14
            m.pipe((x, y, z), (x, y, z + 12.4), 0.19, "dark")
            m.box((x, y, z + 12), (3.57, 0.84, 1.65), "steel")
            for dx in (-1, 0, 1):
                m.box((x + dx, y - 0.51, z + 12), (0.8, 0.36, 1.36), "beam")
            a.light((x, y - 1, z + 11), 1800, ICE)
        for x in (s * 2.8, s * 4.4):
            m.beam((x, -98, -53.77), (x, 86, 75.88), 0.24, "slate")
    m.box((0, 115.35, 96), (36.8, 58.83, 0.81), "snow")
    m.box((0, 86.29, 92), (35.66, 0.92, 6.66), "oxide")
    a.text("WINTER GAMES", (0, 85.7, 92), 0, 3.88, "snow")
    a.antenna(0, 108, 96, 15)


def mansion(a, world):
    m, rng = a.m, a.rng
    for s in (-1, 1):
        for z in (-12, 2.5):
            for x in (-21, 21):
                a.light((x, s * 48, z), 840)
            for y in (-25, -9, 9, 25):
                if rng.random() < 0.72:
                    m.box((23.53 * s, y, z - 0.33), (0.09, 5.51, 7.79), "lantern")
                for dy in (-4.61, 4.61):
                    m.box((23.3 * s, y + dy, z - 0.33), (0.33, 2.68, 8.67), "pine")
                    for step in range(19):
                        m.box((23.54 * s, y + dy, z - 4.13 + step * 0.42), (0.23, 2.41, 0.22), "fir")
        for i in range(39):
            t = i / 39
            x = (46.1 - 28.26 * t) * s
            y = (49.65 - 29.9 * t) * s
            z = 9.31 + 17.04 * t
            m.beam((x, -y, z), (x, y, z), 0.18, "flint")
            m.beam((-x, y, z), (x, y, z), 0.18, "flint")
        for k in range(34):
            y = rng.uniform(-46, 46)
            x = s * 46.37
            for _ in range(rng.randint(3, 8)):
                h = rng.uniform(0.24, 6.57) * (1 if abs(y) > 29 else 0.39)
                dy = y + rng.uniform(-1, 1)
                m.pipe((x, dy, 9.07), (x + 0.44 * s, dy, 9 - h), 0.16, "pine", 5, 0.03)
                for p in range(int(h * 2)):
                    m.ball(
                        (x + 0.41 * s, dy + rng.uniform(-0.15, 0.15), 8.72 - p * 0.48),
                        (0.19, 0.32, 0.47),
                        rng.choice(("moss", "pine", "fir")),
                        5,
                    )
        m.box((13 * s, -12, 24), (4.1, 5.04, 16), "cork")
        for z in (30, 31.5):
            m.box((13 * s, -12, z), (5, 6, 0.63), "flint")
        for y in (-33, 0, 33):
            a.light((34 * s, y, -11.12), 1150)
    for y in (-51, 51):
        for i in range(6):
            m.box((0, y * (1 + 0.025 * i), -22.58 - i * 0.64), (16, 1.54, 0.71), "stone")


def soften_volume_mist(sc):
    """Filter the stochastic Cycles volume depth, keeping the color pass sharp."""
    tree = sc.node_tree
    fog = next(node for node in tree.nodes if node.type == "MIX_RGB")
    source = fog.inputs[0].links[0].from_socket
    blur = tree.nodes.new("CompositorNodeBlur")
    blur.filter_type = "GAUSS"
    blur.size_x = blur.size_y = 8
    blur.location = (428, -440)
    tree.links.new(source, blur.inputs[0])
    tree.links.new(blur.outputs[0], fog.inputs[0])


def architecture(world, roots, group):
    if world.key in ("steel_mill", "nuclear_plant"):
        soften_volume_mist(bpy.context.scene)
    PAINT.update(FINISH)
    palette = {}
    bpy.context.view_layer.update()
    features = {
        "Observatory": lodge,
        "SkiJump": jump,
        "Mansion": mansion,
        "LaunchVehicle": pad,
        "Furnace2": stack,
        "Furnace1": furnace,
        "ContBuilding": reactor,
        "CoolStack": coolant,
        "Silo": depot,
        "CraneLarge": crane,
    }
    for obj, root in zip(world.structures, roots, strict=True):
        callback = features.get(obj.source.name)
        if callback is not None:
            a = Shop(group, root, palette)
            callback(a, world)
            a.finish()


def pad(a, world):
    m = a.m

    def band(z, zt, r, rt, color):
        m.pipe((0.03, -18.04, z), (0.03, -18.04, zt), r, color, 72, rt)

    for z, h, r, rt, color in [
        (21.27, 25.1, 5.43, 5.43, "black"),
        (25.1, 31, 5.43, 5.43, "porcelain"),
        (31, 33.89, 5.43, 5.43, "black"),
        (33.89, 45, 5.43, 5.43, "ivory"),
        (45, 48.82, 5.43, 5.43, "black"),
        (48.82, 71.72, 5.43, 5.43, "porcelain"),
        (71.72, 78.37, 5.43, 5.43, "ivory"),
        (78.37, 84.05, 5.43, 3.29, "black"),
        (84.05, 94.7, 3.29, 3.29, "ivory"),
        (94.7, 103.5, 3.29, 1.51, "silver"),
        (103.5, 107.37, 1.51, 1.51, "ivory"),
        (107.37, 117.46, 1.51, 0.14, "coral"),
    ]:
        band(z, h, r, rt, color)
        band(z, z + 0.085, r + 0.055, r + 0.055, "steel")
    for i in range(60):
        angle = tau * i / 60
        x, y = 0.03 + cos(angle) * 5.46, -18.04 + sin(angle) * 5.46
        for z, h in ((25, 30.6), (42.6, 44.94), (74, 78.34)):
            m.pipe((x, y, z), (x, y, h), 0.089, "silver" if i % 15 >= 6 else "black", 6)
        if i % 15 == 0:
            m.pipe((x, y, 28), (x, y, 76), 0.16, "dark")
            for z in range(35, 76, 5):
                m.pipe((x, y, z), (x, y, z + 0.27), 0.215, "silver")
        if i % 15 == 7:
            for j, c in enumerate("USA"):
                a.text(
                    c,
                    (0.03 + cos(angle) * 5.53, -18.04 + sin(angle) * 5.53, 65.8 - j * 4.3),
                    i * 6 + 90,
                    4.78,
                    "oxide",
                )
    for s in (-1, 1):
        for y in range(-27, 19, 6):
            m.beam((s * 13.94, y, 5.97), (s * 13.94, y + 5.92, 16.5), 0.47, "yellow")
            m.beam((s * 13.94, y + 5.92, 5.97), (s * 13.94, y, 16.5), 0.47, "yellow")
        a.light((s * 8, -25, 22.1), 2100, ICE)
    a.cabinet(0, 8, 20)


def plume(a, at, scale, steam=False):
    """Local tapered volume, not a camera-facing transparent card."""
    from atelier import make, mesh

    mat = bpy.data.materials.new("Vapor" if steam else "Fumaça")
    mat.use_nodes = True
    t = mat.node_tree
    t.nodes.remove(t.nodes["Principled BSDF"])
    coords = make(t, "TexCoord", -1140, 200)
    noise = make(t, "TexNoise", -950, 200)
    t.links.new(coords.outputs["Generated"], noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 5.1
    noise.inputs["Detail"].default_value = 5.8
    noise.inputs["Roughness"].default_value = 0.62
    ramp = make(t, "MapRange", -640, 155)
    for i, value in enumerate((0.41, 0.64, 0, 0.19 if steam else 0.116), 1):
        ramp.inputs[i].default_value = value
    t.links.new(noise.outputs["Fac"], ramp.inputs[0])
    pos = make(t, "SeparateXYZ", -713, -125)
    t.links.new(coords.outputs["Generated"], pos.inputs[0])
    fade = make(t, "Math", -441, -130)
    fade.operation = "SUBTRACT"
    fade.inputs[0].default_value = 1
    t.links.new(pos.outputs[2], fade.inputs[1])
    density = make(t, "Math", -255, 155)
    density.operation = "MULTIPLY"
    t.links.new(fade.outputs[0], density.inputs[0])
    t.links.new(ramp.outputs[0], density.inputs[1])
    node = make(t, "VolumePrincipled", -49, 150)
    node.inputs["Color"].default_value = (0.96, 0.98, 1, 1) if steam else (0.28, 0.24, 0.21, 1)
    t.links.new(density.outputs[0], node.inputs["Density"])
    t.links.new(node.outputs[0], t.nodes["Material Output"].inputs["Volume"])
    shape = Model()
    previous = None
    for j in range(28):
        f = j / 27
        edge = []
        for i in range(32):
            theta = i * tau / 32
            r = (0.68 + 2.91 * f) * (1 + 0.23 * sin(theta * 5 + f * 24) + 0.14 * sin(theta * 9 + f * 13))
            edge.append(
                (scale * (f * f * 8 + cos(theta) * r), scale * (f * 0.5 + sin(theta) * r), scale * f * 10)
            )
        if not previous:
            shape.face(edge[::-1], "black")
        else:
            shape._join(previous, edge, "black", False)
        previous = edge
    shape.face(previous, "black")
    obj = object_in(a.group, mesh(mat.name, shape.verts, shape.faces, [mat]), mat.name, at)
    obj.parent = a.root


def stack(a, world):
    m = a.m
    for i in range(16):
        t = i * tau / 16
        x, y = cos(t), sin(t)
        m.pipe((x * 6.32, y * 6.32, -11.94), (x * 5.18, y * 5.18, 39.29), 0.15, "dark", 6)
        if i % 4 == 0:
            m.pipe((x * 7, y * 7, -29), (x * 6.7, y * 6.7, -13.5), 0.66, "silver")
    for j in range(16):
        r = 6.37 - j * 0.078
        z = -12 + j * 3.2
        m.pipe(
            (0, 0.1, z),
            (0, 0.1, z + 3.16),
            r,
            "oxide" if j in (12, 14) else "cork" if j < 11 else "concrete",
            48,
            r - 0.07,
        )
        m.pipe((0, 0.1, z), (0, 0.1, z + 0.17), r + 0.17, "black", 48)
    m.pipe((0, 0.1, 39.32), (0, 0.1, 39.68), 4.58, "torch", 36)
    a.light((0, 0, 41), 4500, (1, 0.13, 0.034), 3)
    plume(a, (0, 0, 39.68), 5.4)


def furnace(a, world):
    m = a.m
    for s in (-1, 1):
        for dy in (-2, 2):
            x = s * 10.61
            m.pipe((x, -17 + dy, -27), (x, -17 + dy, -7), 0.89, "rust")
            m.pipe((x, -17 + dy, -7), (x, -11 + dy, -1), 0.89, "rust")
            m.pipe((x, -11 + dy, -1), (x, 6 + dy, -1), 0.89, "rust")
            for z in (-24, -15, -9):
                m.pipe((x, -17 + dy, z), (x, -17 + dy, z + 0.4), 1.09, "steel")
        for z in range(-25, -16, 2):
            m.box((s * 9.21, -17, z), (0.94, 6.44, 1.15), "torch")
        a.light((s * 11, -17, -19), 13500, (1, 0.19, 0.025), 3)


def reactor(a, world):
    m = a.m
    a.antenna(-8.2, 0, 74, 11)
    for j in range(1, 8):
        theta = tau * (0.25 + j / 16)
        x, y = cos(theta), sin(theta)
        for r, col in ((76.5, "steel"), (77.39, "dark")):
            m.pipe((r * x, r * y, -54), (r * x, r * y, 43.5), 0.53, col)
            for z in range(-49, 44, 9):
                m.pipe((r * x, r * y, z), (r * x, r * y, z + 0.39), 0.79, "silver")
        if j % 2 == 0:
            m.box((77 * x, 77 * y, 44), (6, 3.3, 1.74), "dark", j * 22.5)
            m.box((78.27 * x, 78.27 * y, 44), (4.53, 0.91, 1.18), "beam", j * 22.5)
            a.light((79.5 * x, 79.5 * y, 40), 3200, ICE)
            a.light((80 * x, 80 * y, -49), 5400)
        if j == 4:
            label = "01" if a.root.location.x > 5850 else "02"
            a.text(label, (-75.75, 0, 7), -90, 19, "oxide")
    for j in range(19):
        angle = tau * (0.25 + j / 36)
        for r, z, rr, zz in ((2, 75.52, 31, 70.71), (31, 70.71, 57, 61), (57, 61, 75.52, 43.58)):
            x, y = cos(angle), sin(angle)
            m.beam((r * x, r * y, z), (rr * x, rr * y, zz), 0.42, "silver")


def coolant(a, world):
    m = a.m
    for z in (7, 9, 12, 15.75):
        m.pipe((0, 0, z), (0, 0, z + 0.42), 9.12 if z > 14 else 8.42, "steel", 36)
    plume(a, (0, 0, 15.98), 6.1, True)


def depot(a, world):
    m = a.m
    for i in range(12):
        angle = i * tau / 12
        x, y = cos(angle), sin(angle)
        for k in range(13):
            u = k - 6
            xx, yy = 26.52 * x + u * y, 26.52 * y - u * x
            m.pipe((xx, yy, -6.7), (xx, yy, 9.78), 0.104, "steel", 6)
        if i % 3 == 0:
            m.pipe((28 * x, 28 * y, -7.9), (28 * x, 28 * y, 11.83), 0.64, "orange")
            m.pipe((28 * x, 28 * y, 11.83), (23 * x, 23 * y, 13.51), 0.69, "silver")
            m.pipe((23 * x, 23 * y, 13.51), (23 * x, 23 * y, 11.8), 0.68, "silver")
            a.light((29 * x, 29 * y, 9.5), 690)
        if i % 3 == 1:
            for j in range(12):
                u = j - 5.5
                xx, yy = 26.64 * x + u * y, 26.64 * y - u * x
                m.pipe((xx, yy, 11.88), (xx, yy, 10.91 - 1.86 * a.rng.random()), 0.15, "snow", 6, 0.014)
    a.cabinet(-9, 6, 11.84)
    m.pipe((0, 0, 11.81), (0, 0, 12.12), 25.89, "snow", 72)
    for s in (-1, 1):
        label = str(round(a.root.location.x) % 100).zfill(2)
        a.text("T " + label, (26.92 * s, 0, 2), s * 90, 3.45, "oxide")


def crane(a, world):
    m = a.m
    for side in (-1, 1):
        y = 76.44 + side * 11.33
        m.box((0, y, 16.24), (39.21, 0.41, 14.53), "yellow")
        for x in range(-18, 19, 3):
            m.box((x, y + 0.28 * side, 16.21), (0.18, 0.33, 14.29), "rust")
        m.box((0, y + 0.54 * side, 16.24), (24, 0.36, 6.46), "dark")
        a.text("PIER   8", (0, y + 0.79 * side, 16.24), 180 if side > 0 else 0, 4.34, "ivory")
        for x in (-16, 16):
            for h in range(6):
                m.box((x, y + 0.62 * side, 14 + h * 0.79), (4.2, 0.37, 0.41), "black")
    for s in (-1, 1):
        x = s * 19.7
        m.box((x, 76.47, 16.27), (0.54, 22.3, 14.74), "yellow")
        for j in range(4):
            y = 68.51 + j * 5.39
            m.box((x + s * 0.42, y, 17.94), (0.61, 4.97, 6.91), "glasshouse")
            m.box((x + s * 0.81, y, 17.94), (0.33, 5.09, 0.29), "steel")
        for y in (66.3, 86.7):
            for z in (9.4, 22.6):
                m.box((x + s * 0.51, y, z), (0.81, 2.01, 0.81), "beam")
                a.light((x + s * 1.38, y, z - 1), 1200, ICE)
        for y in range(-96, 33, 8):
            m.pipe((s * 2.89, y, 9.06), (s * 2.89, y + 7.72, 9.06), 0.22, "dark")
        for dy in (-2.31, 2.31):
            m.pipe((s * 1.94, -73 + dy, 7.71), (s * 1.94, -73 + dy, -12.27), 0.1, "black", 8)
            m.beam((s * 1.94, -73 + dy, -12.27), (s * 10, -73 + dy, -18.36), 0.19, "steel")
            m.beam((s * 10, -73 + dy, -18.36), (s * 10, -73 + dy, -25.87), 0.35, "ivory")
        a.cabinet(12 * s, 76, 23.59)
    m.box((0, -73, 5.16), (8.55, 8.46, 6.22), "yellow")
    m.box((0, -73, -12.31), (5.23, 6.18, 2.2), "black")
    m.box((0, -73, -22), (20, 5.5, 7.46), "oxide")
    for i in range(32):
        for s in (-1, 1):
            m.box((-9.6 + i * 0.62, -73 + s * 2.8, -22), (0.22, 0.19, 7.21), "rust")
    a.text("PACIFIC", (0, -75.98, -22), 0, 2.29, "ivory")
    a.antenna(-6.8, 77.1, 23.74, 11)
