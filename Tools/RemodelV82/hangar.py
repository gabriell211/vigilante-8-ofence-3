"""Workshop in camera-oriented coordinates. The bay, yard and skyline are meshes."""

import math
import random

import geometry as g
from mathutils import Vector


def material(name, rgb, metal=0.0, rough=0.45, glow=None):
    m = g.material(name, rgb, metal, rough, emission=glow)
    m.cycles.emission_sampling = "NONE"
    return m


def noise(tree, origin, scale, detail, rough=0.62):
    t = tree.nodes.new("ShaderNodeTexNoise")
    tree.links.new(origin, t.inputs["Vector"])
    for k, v in [("Scale", scale), ("Detail", detail), ("Roughness", rough)]:
        t.inputs[k].default_value = v
    return t.outputs["Fac"]


def ramp(tree, fac, points):
    n = tree.nodes.new("ShaderNodeValToRGB")
    tree.links.new(fac, n.inputs[0])
    n.color_ramp.elements.remove(n.color_ramp.elements[1])
    for i, (p, col) in enumerate(points):
        e = n.color_ramp.elements.new(p) if i else n.color_ramp.elements[0]
        e.position = p
        e.color = (*col, 1)
    return n.outputs[0]


def concrete(span, mark=False):
    m = material(
        "Faixa de segurança" if mark else "Concreto | selador molhado",
        (0.066, 0.075, 0.088),
        0.19,
    )
    t = m.node_tree
    shader = t.nodes["Principled BSDF"]
    xyz = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    aggregate = noise(t, xyz, 5.4 / span, 6.7, 0.70)
    pores = noise(t, xyz, 258 / span, 2)
    pools = noise(t, xyz, 2.9 / span, 4, 0.68)
    values = [(0.34, (0.005, 0.006, 0.01)), (0.67, (0.035, 0.042, 0.054))]
    if mark:
        values = [
            (0.35, (0.06, 0.052, 0.042)),
            (0.53, (0.37, 0.22, 0.036)),
            (0.71, (0.79, 0.46, 0.09)),
        ]
    t.links.new(ramp(t, aggregate, values), shader.inputs["Base Color"])
    t.links.new(
        ramp(
            t, pools, [(0.32, (0.108,) * 3), (0.56, (0.25,) * 3), (0.69, (0.423,) * 3)]
        ),
        shader.inputs["Roughness"],
    )
    bump = None
    for h, amount, dist in [(aggregate, 0.21, 0.00049), (pores, 0.23, 0.000136)]:
        n = t.nodes.new("ShaderNodeBump")
        n.inputs["Strength"].default_value = amount
        n.inputs["Distance"].default_value = dist * span
        t.links.new(h, n.inputs["Height"])
        if bump:
            t.links.new(bump, n.inputs["Normal"])
        bump = n.outputs["Normal"]
    t.links.new(bump, shader.inputs["Normal"])
    return m


def sky():
    m = material("Poente | nuvens", (0.08, 0.16, 0.26))
    t = m.node_tree
    xyz = t.nodes.new("ShaderNodeTexCoord").outputs["Generated"]
    split = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(xyz, split.inputs[0])
    stretch = t.nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (2.8, 1, 7.2)
    t.links.new(xyz, stretch.inputs[0])
    n = noise(t, stretch.outputs[0], 2.5, 5)
    h = t.nodes.new("ShaderNodeMath")
    h.operation = "MULTIPLY_ADD"
    t.links.new(n, h.inputs[0])
    h.inputs[1].default_value = 0.142
    t.links.new(split.outputs[2], h.inputs[2])
    color = ramp(
        t,
        h.outputs[0],
        [
            (0.075, (7, 1.31, 0.25)),
            (0.17, (13.6, 4.95, 0.93)),
            (0.222, (3.6, 1.32, 0.55)),
            (0.317, (0.73, 0.588, 0.595)),
            (0.43, (0.197, 0.24, 0.347)),
            (0.65, (0.027, 0.065, 0.124)),
        ],
    )
    emission = t.nodes.new("ShaderNodeEmission")
    t.links.new(color, emission.inputs[0])
    t.links.new(emission.outputs[0], t.nodes["Material Output"].inputs[0])
    return m


def build(span):
    rng = random.Random(82)
    steel = material("Ferro laminado", (0.019, 0.029, 0.044), 0.66, 0.369)
    dark = material("Estrutura", (0.011, 0.017, 0.026), 0.57, 0.33)
    wall = material(
        "Chapas de aço", (0.019, 0.033, 0.052), 0.45, 0.476, (0.012, 0.024, 0.044)
    )
    wall_light = material(
        "Painel", (0.041, 0.064, 0.092), 0.29, 0.536, (0.019, 0.036, 0.06)
    )
    guard = material("Ocre industrial", (0.36, 0.17, 0.012), 0.4, 0.35)
    chrome = material("Tubulação", (0.105, 0.139, 0.18), 0.84, 0.31)
    orange = material("Balizador âmbar", (0.685, 0.221, 0.025), glow=(10, 3.2, 0.55))
    white = material("Fluorescente", (0.65, 0.89, 1), glow=(9, 16, 24))
    yard = material("Pátio", (0.02, 0.023, 0.041), 0.15, 0.46, (0.035, 0.038, 0.06))
    lit = material("Vidraça", (0.15, 0.23, 0.32), 0.26, 0.21, (0.028, 0.102, 0.189))
    floor = concrete(span)
    yellow = concrete(span, True)
    # Use shared batches to keep the Outliner compact even with many small fasteners.
    f = Vector((1.31, 1.77, 0)).normalized()
    side = Vector((f.y, -f.x, 0))
    zaxis = Vector((0, 0, 1))

    def p(u, v, h):
        return (u * side + v * f + h * zaxis) * span

    geom = {}

    def block(u, v, z, w, l, h, m, angle=0):
        points, faces = geom.setdefault(m, ([], []))
        org = p(u, v, z)
        cs, sn = math.cos(angle), math.sin(angle)
        dx = (cs * side + sn * zaxis) * (0.5 * w * span)
        dy = f * (0.5 * l * span)
        dz = (-sn * side + cs * zaxis) * (0.5 * h * span)
        start = len(points)
        for i in [-1, 1]:
            for j, k in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                points.append(org + i * dz + j * dx + k * dy)
        for face in [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ]:
            faces.append(tuple(start + k for k in face))

    # Floor joints and bay stripes run along the vehicle's axes.
    g.box("Subpiso", (0, 0, -0.032 * span), (9 * span, 9 * span, 0.060 * span), dark)
    tile = 0.337
    for i in range(-5, 7):
        for j in range(-5, 8):
            if i < -2 and j < -2:
                continue
            x, y = tile * (i + 0.24), tile * (j + 0.41)
            g.box(
                "Placa de concreto",
                (x * span, y * span, -0.0126 * span),
                ((tile - 0.00124) * span, (tile - 0.00124) * span, 0.025 * span),
                floor,
                0.00064 * span,
                segments=1,
            )
    for s in [-1, 1]:
        for j in range(-4, 6):
            g.box(
                "Faixa",
                (j * 0.337 * span, s * 0.413 * span, 0),
                (0.332 * span, 0.014 * span, 0.00011 * span),
                yellow,
            )
        for j in range(12):
            g.box(
                "Grelha",
                (s * 0.89 * span, (j * 0.102 - 0.54) * span, 0),
                (0.083 * span, 0.101 * span, 0.00014 * span),
                dark,
            )
            for i in range(7):
                g.box(
                    "Grade",
                    (
                        s * 0.89 * span,
                        (j * 0.102 - 0.582 + i * 0.0145) * span,
                        0.00023 * span,
                    ),
                    (0.081 * span, 0.005 * span, 0.0003 * span),
                    steel,
                )
    # Sunset visible through the open loading door.
    block(-0.8, 2.38, 0.315, 2.3, 0.009, 0.95, sky())
    for k in range(62):
        u = -1.65 + k * 0.025
        h = rng.uniform(0.022, 0.095)
        block(u, 1.98, h * 0.45 - 0.012, 0.035, 0.018, h, yard)
        if k % 4 == 0:
            block(u, 1.972, h + 0.005, 0.006, 0.01, 0.041, yard)
        if k % 2:
            block(u, 1.96, h * 0.71, 0.002, 0.002, 0.002, orange)
    for u in [-0.656]:
        block(u, 1.86, 0.072, 0.008, 0.012, 0.205, dark)
        for i in range(6):
            block(
                u - 0.011,
                1.855,
                0.025 + i * 0.018,
                0.018,
                0.009,
                0.004,
                dark,
                (-1) ** i * 0.68,
            )
        block(u - 0.012, 1.86, 0.067, 0.004, 0.01, 0.175, dark)
        block(u - 0.06, 1.86, 0.145, 0.028, 0.014, 0.022, dark)
        block(u - 0.009, 1.86, 0.136, 0.037, 0.014, 0.022, dark)
        block(u - 0.015, 1.84, 0.14, 0.013, 0.003, 0.008, orange)
        block(u, 1.86, 0.146, 0.177, 0.015, 0.008, dark)
        block(u + 0.035, 1.86, 0.166, 0.115, 0.01, 0.004, dark, -0.32)
        block(u - 0.024, 1.86, 0.167, 0.07, 0.01, 0.004, dark, 0.41)
        block(u + 0.061, 1.86, 0.108, 0.002, 0.005, 0.079, dark)
        block(u + 0.064, 1.86, 0.145, 0.004, 0.012, 0.004, orange)
    # Service buildings and the low parapet of the loading apron.
    for i in range(67):
        u = rng.uniform(-1.2, -0.38)
        z = rng.uniform(0.012, 0.056)
        block(u, 1.815, z, 0.004, 0.003, 0.0026, orange if i % 3 else white)
    for x in [-1.07, -0.812, -0.53, -0.505]:
        h = rng.uniform(0.059, 0.115)
        block(x, 1.83, h * 0.5, 0.015, 0.022, h, steel)
        block(x, 1.83, h, 0.014, 0.022, 0.0024, orange)
    for z in [0.016, 0.039]:
        block(-0.84, 1.591, z, 1.1, 0.006, 0.0033, steel)
    for i in range(15):
        block(-0.31 - 0.069 * i, 1.59, 0.018, 0.003, 0.005, 0.04, dark)
    block(-0.93, 1.53, 0.008, 0.335, 0.06, 0.016, dark)
    block(-0.93, 1.53, 0.017, 0.312, 0.05, 0.002, chrome)
    for i in range(4):
        block(-0.92 + i * 0.046, 1.54, 0.01, 0.014, 0.002, 0.004, orange)
    # Wall panels, windows and sector lights.
    for i in range(15):
        u = -0.276 + i * 0.127
        block(u, 1.46, 0.451, 0.126, 0.05, 0.903, wall if i % 2 else wall_light)
        for j in range(8):
            block(u - 0.058 + j * 0.016, 1.43, 0.471, 0.002, 0.006, 0.92, steel)
        if i % 3 != 2:
            for j in range(4):
                for k in range(2):
                    block(
                        u - 0.046 + j * 0.031,
                        1.413,
                        0.118 + 0.036 * k,
                        0.028,
                        0.009,
                        0.032,
                        rng.choice([wall, steel, lit, lit, dark]),
                    )
        block(u, 1.411, 0.228, 0.125, 0.008, 0.004, chrome)
        block(u, 1.41, 0.224, 0.113, 0.01, 0.003, dark)
        if i % 3 == 1:
            block(u, 1.4, 0.231, 0.056, 0.01, 0.004, orange)
    for i in range(12):
        block(0.477, 1.286, 0.014 + i * 0.019, 0.421, 0.015, 0.017, steel)
    for u in [0.259, 0.694]:
        block(u, 1.277, 0.119, 0.009, 0.022, 0.245, chrome)
    # Cast beams and tension cables in front of the distant ribbed partition.
    for u in [-0.887, -0.383, 0.704, 0.948]:
        block(u, 0.866, 0.447, 0.033, 0.044, 0.89, dark)
        for side_sign in [-1, 1]:
            block(u + 0.018 * side_sign, 0.858, 0.405, 0.004, 0.053, 0.81, steel)
            block(u + 0.016 * side_sign, 0.832, 0.4, 0.002, 0.001, 0.8, chrome)
            block(
                u + 0.073 * side_sign,
                0.862,
                0.372,
                0.21,
                0.035,
                0.021,
                steel,
                0.69 * side_sign,
            )
            block(
                u + 0.074 * side_sign,
                0.842,
                0.366,
                0.21,
                0.005,
                0.004,
                chrome,
                0.69 * side_sign,
            )
        block(u, 0.836, 0.08, 0.046, 0.035, 0.16, steel)
        block(u, 0.82, 0.11, 0.026, 0.013, 0.048, dark)
        block(u, 0.812, 0.115, 0.016, 0.002, 0.003, orange)
        block(u, 0.812, 0.103, 0.016, 0.002, 0.003, orange)
        block(u, 0.817, 0.29, 0.01, 0.02, 0.017, white)
        block(u, 0.866, 0.013, 0.077, 0.093, 0.024, dark)
    for i in range(3):
        pts = [
            p(
                -0.88 + 0.49 * k / 12,
                0.874 + 0.016 * i,
                0.39 - 0.022 * i - (0.052 + i * 0.006) * math.sin(k * math.pi / 12),
            )
            for k in range(13)
        ]
        g.pipe("Suspensão", pts, 0.0018 * span, steel, 5)
    for u in [-1.15, -0.32, 0.24, 0.81, 1.38]:
        for v in [1.298]:
            block(u, v, 0.424, 0.068, 0.055, 0.849, dark)
            for s in [-1, 1]:
                block(u + s * 0.032, v, 0.414, 0.009, 0.087, 0.84, steel)
                block(u + s * 0.031, v - 0.045, 0.419, 0.002, 0.005, 0.838, chrome)
                block(u + 0.121 * s, v, 0.394, 0.352, 0.045, 0.026, steel, s * 0.656)
                block(
                    u + 0.124 * s,
                    v - 0.024,
                    0.39,
                    0.352,
                    0.008,
                    0.005,
                    chrome,
                    s * 0.656,
                )
            block(u, v - 0.033, 0.215, 0.049, 0.009, 0.426, steel)
            block(u, v, 0.055, 0.087, 0.107, 0.11, steel)
            block(u, v, 0.011, 0.107, 0.123, 0.022, dark)
            block(u, v - 0.055, 0.059, 0.052, 0.004, 0.076, guard)
            for k in range(3):
                block(u, v - 0.058, 0.038 + k * 0.021, 0.058, 0.002, 0.01, dark, 0.375)
            for k in range(6):
                block(
                    u - 0.019, v - 0.041, 0.139 + 0.034 * k, 0.003, 0.004, 0.003, chrome
                )
            block(u, v - 0.055, 0.279, 0.029, 0.028, 0.032, dark)
            block(u, v - 0.073, 0.281, 0.013, 0.006, 0.018, orange)
    for h in [0.326, 0.387, 0.526]:
        block(0, 1.31, h, 3.7, 0.065, 0.028, steel)
        block(0, 1.269, h - 0.013, 3.7, 0.008, 0.004, chrome)
    for u in [-1.7 + i * 0.104 for i in range(34)]:
        block(u, 1.287, 0.361, 0.123, 0.014, 0.007, steel, 0.55)
        block(u + 0.05, 1.287, 0.361, 0.056, 0.014, 0.007, steel, 1.571)
    for u in [-0.88, 0.03, 0.57, 0.994]:
        block(u, 1.247, 0.319, 0.261, 0.03, 0.013, dark)
        for i in [-1, 1]:
            block(u + i * 0.062, 1.232, 0.314, 0.103, 0.014, 0.0065, white)
            block(u + i * 0.113, 1.261, 0.422, 0.003, 0.004, 0.214, steel)
    for h in [0.181, 0.194, 0.364, 0.407]:
        block(0.506, 1.235, h, 1.57, 0.007, 0.005, chrome)
    for i in range(7):
        block(-0.346 + i * 0.235, 1.224, 0.191, 0.004, 0.011, 0.052, steel)
    for u in [-1.11, -0.411, -0.227, 0.151, 0.779, 1.03]:
        block(u, 1.141, 0.043, 0.012, 0.012, 0.086, guard)
        for k in range(2):
            block(u, 1.14, 0.047 + k * 0.021, 0.013, 0.014, 0.013, dark)
        block(u, 1.14, 0.087, 0.015, 0.016, 0.002, orange)
    for u in [-1.12, -0.32, 0.24, 0.81, 1.38]:
        block(u, 1.1, 0.512, 0.05, 0.83, 0.027, steel)
        for k in range(3):
            block(u, 0.81 + 0.164 * k, 0.493, 0.009, 0.102, 0.01, white)
    # Cases by the wall, paired amber lamps and conduits on the uprights.
    for u in [-0.473, 0.452, 0.843]:
        for k in range(3):
            block(u + k * 0.048, 1.081, 0.021, 0.044, 0.059, 0.042, steel)
            block(u + k * 0.048, 1.081, 0.043, 0.046, 0.06, 0.005, chrome)
            block(u + k * 0.048, 1.046, 0.042, 0.009, 0.009, 0.003, orange)
        block(u, 1.083, 0.064, 0.044, 0.06, 0.043, dark)
    for i in range(11):
        block(-0.255 + i * 0.097, 1.098, 0.19, 0.042, 0.017, 0.002, steel)
        if i % 3 == 0:
            block(-0.255 + i * 0.097, 1.083, 0.191, 0.009, 0.007, 0.003, orange)
    for m, (vs, fs) in geom.items():
        g.mesh(m.name, vs, fs, m)
