"""Editable attachments in local coordinates of the surviving TMD geometry."""

import itertools
import random
from math import cos, sin, tau

import numpy as np
from atelier import mesh, object_in, paint
from geometry import PAINT, Model


def balusters(m, start, end, height, color="ivory", step=2.0):
    a, b = np.array(start), np.array(end)
    length = np.linalg.norm(b - a)
    for f, r in ((0.13, 0.09), (0.48, 0.08), (1, 0.16)):
        offset = (0, 0, height * f)
        m.beam(a + offset, b + offset, r * 2, color)
    for i, p in enumerate(np.linspace(a, b, int(length / step) + 1)):
        main = i % 5 == 0
        m.beam(p, p + (0, 0, height), 0.38 if main else 0.16, color)
        if main:
            m.box(p + (0, 0, height + 0.16), (0.62, 0.62, 0.34), color)


def mansion(m):
    for x in (-42.52, 42.52):
        for y in (-45.9, -16.35, 13.25, 46):
            for z, r in [
                (-22, 4.16),
                (-21.1, 3.94),
                (-20.5, 3.58),
                (-5.34, 3.75),
                (-4.18, 3.72),
                (7.04, 3.65),
                (7.61, 4.02),
                (8.41, 4.24),
            ]:
                m.box((x, y, z), (2 * r, 2 * r, 0.65), "concrete")
            for a in range(12):
                dx, dy = 3.54 * cos(tau * a / 12), 3.54 * sin(tau * a / 12)
                m.pipe((x + dx, y + dy, -20.3), (x + dx, y + dy, 7), 0.19, "ivory", 7)
        for z in (-21.98, -3.9):
            balusters(m, (x * 0.91, -48, z), (x * 0.91, 48, z), 3.1, step=1.22)
    for y in (-49.28, 49.54):
        for x in (-31, -13, 13, 31):
            m.box((x, y, -6.61), (1.57, 1.57, 30.94), "ivory")
            for z in (-21.5, -6, -4.2, 8):
                m.box((x, y, z), (2.64, 2.64, 1.25), "concrete")
        for z in (-22, -3.9):
            for x in (-1, 1):
                balusters(m, (9 * x, y, z), (39 * x, y, z), 3.2, step=1.12)
        for z in (-5.63, -4.17, 8.75, 9.4):
            m.box((0, y, z), (92, 0.82, 0.57), "ivory")
        for x in (-21, 21):
            for z in (-12, 2.5):
                m.box((x, y, z), (0.64, 0.64, 2.2), "amber")
                m.box((x, y, z + 1.22), (1.46, 1.46, 0.36), "dark")
                m.pipe((x, y, z + 1.31), (x, y, z + 6.2), 0.06, "dark", 6)
        top = np.sign(y)
        for i in range(39):
            x = -45.8 + i * 91.6 / 38
            m.beam((x, y, 9.04), (0.386 * x, top * 19.7, 26.4), 0.22, "slate")
    for x in (-45.83, 45.88):
        for z in (8.66, 9.4):
            m.box((x, 0.11, z), (0.65, 100, 0.51), "ivory")
        for i in range(41):
            y = -49.25 + i * 98.76 / 40
            m.beam((x, y, 9.01), (x * 0.387, y * 0.399, 26.29), 0.23, "slate")
        for y in (-25, -9, 9, 25):
            for z in (-13, 2.54):
                k = np.sign(x) * 23.01
                m.box((k, y, z), (0.5, 6.3, 8.7), "dark")
                m.box((k + np.sign(x) * 0.38, y, z), (0.17, 5.67, 8), "glass")
                for dy in (-2.88, 0, 2.88):
                    m.box((k + np.sign(x) * 0.6, y + dy, z), (0.32, 0.31, 8.5), "ivory")
                for dz in (-4.12, -1.35, 1.35, 4.12):
                    m.box((k + np.sign(x) * 0.6, y, z + dz), (0.32, 6.46, 0.25), "ivory")


def observatory(m):
    cx, cy = -33.84, 1.08
    for sign in (-1, 1):
        x, y = cx + sign * 11.96, cy + sign * 11.96
        for a, b in [((x, cy - 12, 26.2), (x, cy + 12, 26.2)), ((cx - 12, y, 26.2), (cx + 12, y, 26.2))]:
            balusters(m, a, b, 3.25, "dark", 1.1)
        for z in (-7.27, 25.96, 37.13):
            m.box((x, cy, z), (0.86, 24.6, 0.62), "wood")
            m.box((cx, y, z), (24.6, 0.86, 0.62), "wood")
        for t in (-1, 1):
            m.beam((x, cy + 12 * t, 37.37), (cx, cy, 44.01), 0.45, "dark")
            m.box((x, cy + 11.95 * t, 31.6), (0.85, 0.85, 11), "wood")
    # Raised painted sign, trim and a stone cornice over the original fascia.
    m.box((-3.24, 13.35, -10.56), (85.2, 0.88, 5.83), "wood")
    for z in (-7.6, -13.45):
        m.box((-3.24, 13.86, z), (85.7, 0.86, 0.44), "black")
        m.box((-3.24, 14.36, z), (85.7, 0.27, 0.21), "yellow")
    for x in (-45.84, -21.87):
        for y in (-10.93, 13.1):
            for k in range(19):
                m.box(
                    (x, y, -6.58 + k * 1.73), (1.3 if k % 2 else 2.28, 2.28 if k % 2 else 1.3, 1.66), "stone"
                )
    for x in np.linspace(-44.12, 38.33, 44):
        m.beam((x, 13.1, -13.31), (x, 32.8, -15.29), 0.24, "rust")
    for x in (-42.55, -14.23, 7.68, 35.94):
        m.pipe((x, 31.55, -22.3), (x, 31.55, -15.43), 0.74, "wood", 12)
        m.box((x, 32.39, -16.81), (0.77, 0.77, 1.48), "amber")
        m.box((x, 32.4, -16.01), (1.23, 1.26, 0.31), "black")
    for y in (-32.73, 13.12):
        m.box((-3.24, y, -7.53), (86.3, 0.74, 0.86), "dark")
    m.box((-3.23, 32.78, -15.45), (86.4, 0.65, 0.68), "wood")
    # Brass telescope and pier turn inside the top floor, using its original centre.
    m.pipe((cx, cy, 26.21), (cx, cy, 31.04), 1.5, "steel", 24, 0.93)

    def endpoint(t):
        return cx - 0.61 * t, cy + 0.74 * t, 31.11 + t * 0.32

    m.pipe(endpoint(-5), endpoint(12), 1.24, "yellow", 24, 1.82)
    for t in (-5, -1, 2, 9, 11.6):
        m.pipe(endpoint(t), endpoint(t + 0.41), 1.56 + 0.033 * t, "dark", 24)
    m.pipe(endpoint(12), endpoint(12.11), 1.66, "glass", 24)
    for y in (13.43, -11.17):
        for z in (-1, 16.34):
            m.box((cx, y, z), (7.5, 0.7, 7), "wood")
            m.box((cx, y, z), (6.53, 1, 6.37), "glass")
            for dx in (-2, 0, 2):
                m.box((cx + dx, y, z), (0.27, 1.11, 6.52), "silver")
            m.box((cx, y, z), (6.63, 1.11, 0.25), "silver")


def jump(m):
    for x in (-13.82, 13.82):
        points = [
            (-144, -66.76),
            (-132.92, -68.71),
            (-121.09, -67.53),
            (-98.15, -54.12),
            (-52.17, -21.56),
            (-5.84, 10.96),
            (40.5, 43.57),
            (86.84, 76.13),
        ]
        for (a, b), (c, d) in itertools.pairwise(points):
            balusters(m, (x, a, b), (x, c, d), 2.3, "steel", 4.3)
            m.beam((x, a, b + 0.17), (x, c, d + 0.17), 0.9, "red")
            m.beam((x, a, b + 0.68), (x, c, d + 0.68), 0.32, "snow")
            if a >= -98.15:
                for i in range(7):
                    t = i / 7
                    z = b + (d - b) * t
                    y = a + (c - a) * t
                    m.beam((x, y, z - 12), (x, y + (c - a) / 7, z + 2.83), 0.42, "dark")
                    m.beam((x, y, z - 0.15), (x, y + (c - a) / 7, z - 7.2), 0.38, "steel")
        for y in (88, 142):
            m.pipe((x, y, 95.9), (x, y, 109), 0.27, "dark")
            m.box((x, y, 108), (6.43, 1, 2.43), "steel")
            for dx in (-2.37, -0.79, 0.79, 2.37):
                m.box((x + dx, y - 0.61, 108), (1.23, 0.3, 1.73), "light")
        for z in (64.2, 88.5, 95.8):
            m.box((np.sign(x) * 17.8, 115.44, z), (0.92, 57.81, 1.2), "red")
        for y in range(90, 144, 6):
            xx = np.sign(x) * 17.78
            m.box((xx, y, 82), (0.81, 4.88, 7.25), "glass")
            m.box((xx, y + 2.7, 82), (1.08, 0.54, 7.55), "silver")


def rocket(m):
    # Radii follow the six-sided rings of the supplied launch vehicle.
    def band(z, h, r, mat, rt=None):
        m.pipe((0.03, -18, z), (0.03, -18, z + h), r, mat, 56, rt)

    for z, r in [
        (30.6, 5.4),
        (34.1, 5.42),
        (45.4, 5.4),
        (49.2, 5.4),
        (77.1, 5.4),
        (78.37, 5.4),
        (84.08, 3.26),
        (93.68, 3.28),
        (103.5, 1.48),
        (107.37, 1.47),
    ]:
        band(z, 0.27, r, "silver")
        band(z + 0.27, 0.11, r + 0.01, "dark")
    for sign in (-1, 1):
        for a in np.linspace(0, tau, 6, endpoint=False):
            x, y = 0.04 + 5.33 * cos(a), -18 + 5.33 * sin(a)
            m.pipe((x, y, 27), (x, y, 78.39), 0.13, "silver", 9)
        x = sign * 13.46
        balusters(m, (x, -30.84, 19.91), (x, 21.53, 19.91), 2.38, "yellow", 3)
        for y in np.arange(-29, 21, 3.2):
            m.box((x, y, 12.02), (0.61, 1.76, 11.48), "dark")
            m.box((x, y, 18.09), (0.71, 1.05, 0.48), "amber")
        for y in (-14, 14):
            for i in range(-7, 8, 2):
                m.pipe((10 * sign, y + i, 2.46), (12 * sign, y + i, 2.46), 1.54, "steel", 16)
        for i in range(16):
            m.box((sign * 5, -33.23, 4.86 + i * 0.98), (4, 0.37, 0.21), "yellow")
    for z in (23.82, 29.95, 44.72, 48.12):
        band(z, 0.81, 5.4, "black")


def gantry(m):
    for x in (-23.51, 23.51):
        for y in (-17.9, 17.9):
            m.beam((x, y, -61.4), (x, y, 61.8), 0.81, "red")
            m.ball((x, y, 62.51), (0.6, 0.6, 1.02), "hot")
        for i in range(10):
            z = -61.41 + i * 12.28
            m.beam((x, -18, z), (x, 18, z + 12.28), 0.62, "ivory")
            m.beam((x, 18, z), (x, -18, z + 12.28), 0.62, "ivory")
            m.beam((x, 18, z), (x, -18, z), 0.77, "red")


def skyline(world, group, materials):
    """Distant silhouette entirely outside the rectangular playfield."""
    key = world.key
    lo, hi = world.extent
    cx, cy = (lo[:2] + hi[:2]) / 2
    radius = np.linalg.norm(hi[:2] - lo[:2]) * 0.53
    from mathutils import noise

    amp = {
        "winter_games": 484,
        "alaskan_pipeline": 172,
        "meteor_crater": 124,
        "ghastly_bayou": 34,
        "steel_mill": 131,
        "pacific_harbor": 86,
    }.get(key, 66)
    n, steps = 784, 28
    vertices, faces, ids = [], [], []
    cold = key in ("winter_games", "alaskan_pipeline")
    desert = key == "meteor_crater"
    colors = ["slate", "snow"] if cold else ["sand", "stone"] if desert else ["slate", "ridge"]
    for k in colors:
        if k not in materials:
            materials[k] = paint(k, *PAINT[k])
    for layer in range(2):
        origin = len(vertices)
        for col in range(n):
            angle = tau * col / n
            dx, dy = cos(angle), sin(angle)
            base = radius + layer * 365 + 36 * cos(angle * 4)
            for row in range(steps + 1):
                t = row / steps
                r = base + t * 356
                x, y = dx * r, dy * r
                p = (x / 257, y / 257, layer * 7.81 + 2.95)
                peak = noise.ridged_multi_fractal(p, 1.13, 2.13, 6, 1.09, 1.93, noise_basis="PERLIN_NEW")
                a = noise.fractal((x / 790, y / 790, 21.13), 1.05, 2, 5, noise_basis="PERLIN_NEW")
                crag = noise.fractal((x / 26, y / 26, 117.7), 1.0, 2, 3, noise_basis="PERLIN_NEW")
                h = max(0.12, 0.53 + 0.27 * peak + 0.66 * a + 0.086 * crag)
                top = h * (0.59 + 0.51 * layer) * (max(0.0, sin(t * tau * 0.5)) ** 1.5) * amp
                if desert:
                    top = top * 0.8 + 4.6 * round(top / 18.5) + crag * 3.4
                z = lo[2] + top - 59 * (2 * t - 1) ** 4
                vertices.append((float(cx + x), float(cy + y), float(z)))
                if row:
                    a0 = origin + col * (steps + 1) + row
                    b0 = origin + ((col + 1) % n) * (steps + 1) + row
                    faces.append((a0 - 1, a0, b0, b0 - 1))
                    ids.append(
                        1
                        if key == "alaskan_pipeline"
                        else int(top / amp > 0.42 + 0.19 * crag)
                        if cold
                        else int(layer == 1)
                    )
    data = mesh("Relevo distante", vertices, faces, [materials[k] for k in colors], ids)
    data.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    obj = object_in(group, data, "Horizonte · exterior")
    mod = obj.modifiers.new("Cristas", "SUBSURF")
    mod.levels = 0
    mod.render_levels = 1
    obj.visible_shadow = False
    return obj


def scree(world, group, materials):
    """Scatter talus only on real steep faces, away from the driving surface."""
    s = world.surface
    a, b, c = s.vertices[s.faces].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    z = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1.0e-6)
    mask = (z > 0.12) & (z < 0.79)
    if world.water is not None:
        mask &= a[:, 2] > world.water.vertices[0, 2] - 0.45
    ids = np.flatnonzero(mask)
    if not len(ids):
        return
    rng = random.Random(world.key)
    m = Model()
    sandstone = world.key == "meteor_crater"
    cold = world.key in ("winter_games", "alaskan_pipeline")
    for i in rng.choices(ids, k=min(3900, len(ids) * 2)):
        u, v = rng.random(), rng.random()
        if u + v > 1:
            u, v = 1 - u, 1 - v
        x, y, h = a[i] + u * (b[i] - a[i]) + v * (c[i] - a[i])
        size = 0.24 + 2.15 * rng.random() ** 3
        color = rng.choice(("sand", "stone", "rust") if sandstone else ("slate", "stone", "ridge"))
        axis = tau * rng.random()
        points = []
        for k in range(6):
            theta = axis + k * tau / 6
            r = size * rng.uniform(0.72, 1.24)
            points.append(
                (
                    float(x) + r * cos(theta),
                    float(y) + r * sin(theta),
                    float(h) + r * rng.uniform(-0.35, 0.41),
                )
            )
        for k in range(6):
            m.face(
                [points[k - 1], points[k], (float(x), float(y), float(h) + size * 0.77)],
                "snow" if cold else color,
            )
            m.face([points[k], points[k - 1], (float(x), float(y), float(h) - size * 1.12)], color)
    link(group, "Fragmentos · encostas", m, materials)


def link(group, name, m, materials):
    keys = sorted(set(m.paints))
    for k in keys:
        if k not in materials:
            materials[k] = paint(k, *PAINT[k])
    body = mesh(name, m.verts, m.faces, [materials[k] for k in keys], [keys.index(k) for k in m.paints])
    return object_in(group, body, name)


def enrich(world, roots, group):
    palette = {}
    features = {
        "Mansion": mansion,
        "SkiJump": jump,
        "Observatory": observatory,
        "LaunchVehicle": rocket,
        "Gantry": gantry,
    }
    for item, root in zip(world.structures, roots):
        name = item.source.name
        if name not in features:
            continue
        if name == "Observatory":
            import bpy

            lettering = bpy.data.curves.new("Letreiro · relevo", "FONT")
            lettering.body = "THE OBSERVATORY LODGE"
            lettering.align_x = "CENTER"
            lettering.align_y = "CENTER"
            lettering.size = 5.34
            lettering.space_character = 1.19
            lettering.extrude = 0.117
            lettering.bevel_depth = 0.046
            lettering.materials.append(paint("ivory", *PAINT["ivory"]))
            obj = object_in(group, lettering, "Letreiro", (-3.24, 13.87, -10.56))
            obj.rotation_euler = (tau / 4, 0, tau / 2)
            obj.parent = root
        detail = Model()
        features[name](detail)
        obj = link(group, name + " · acabamento", detail, palette)
        obj.parent = root
        bevel = obj.modifiers.new("Bordas metálicas", "BEVEL")
        bevel.width = 0.054
        bevel.segments = 2
        bevel.angle_limit = 0.65
    scree(world, group, palette)
    skyline(world, group, palette)
