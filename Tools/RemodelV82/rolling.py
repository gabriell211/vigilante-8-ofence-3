"""Parametric wheels. The steering pivot owns the caliper, the spin pivot owns the rotor."""

from math import cos, sin, tau

import bpy
import geometry as g


def surface(name, color, metal=0, rough=0.35):
    return bpy.data.materials.get(name) or g.material(name, color, metal, rough)


def wheel(tag, x, y, radius, width, style):
    if radius <= 0 or width <= 0:
        raise ValueError("Invalid wheel dimensions")
    old = g.owner
    side = 1 if y > 0 else -1
    axis = (0, side, 0)
    h = width / 2
    r = radius
    rim = (
        r
        * {
            "sport": 0.634,
            "classic": 0.576,
            "wire": 0.618,
            "truck": 0.535,
            "offroad": 0.472,
        }[style]
    )
    rubber = surface("Rubber_Tread", (0.012, 0.014, 0.016), 0.015, 0.59)
    band = surface("Rubber_Side", (0.031, 0.032, 0.034), 0.05, 0.45)
    alloy = surface("Machined_Alloy", (0.59, 0.61, 0.63), 0.91, 0.215)
    dark = surface("Wheel_Graphite", (0.033, 0.038, 0.047), 0.74, 0.302)
    brake = surface("Brake_Disc", (0.183, 0.163, 0.14), 0.75, 0.39)
    red = surface("Brake_Paint", (0.68, 0.028, 0.009), 0.42, 0.28)
    emblem = surface("Burnished copper", (0.565, 0.172, 0.039), 0.82, 0.265)
    hub = g.link("Axle_" + tag, None, (x, y, r))
    hub.empty_display_size = r * 0.16
    g.owner = hub
    if style in ("sport", "wire", "classic"):
        g.box(
            "Caliper",
            (0.61 * rim, side * (h - 0.37 * rim), 0.105 * rim),
            (0.265 * rim, 0.21 * rim, 0.57 * rim),
            red,
            0.042 * rim,
            (0, -0.18, 0),
            2,
        )
    pivot = g.link("Wheel_" + tag, None)
    pivot.empty_display_size = r * 0.19
    g.owner = pivot

    def lathe(name, prof, m, n=48):
        return g.turned(name, (0, 0, 0), prof, m, axis, n)

    knobby = style in ("offroad", "truck")
    d = r * (0.947 if style == "offroad" else 0.981 if knobby else 0.995)
    shoulder = [
        (0, d * 0.991),
        (0.05 * h, d * 0.991),
        (0.07 * h, d),
        (0.49 * h, d),
        (0.52 * h, d * 0.98),
        (0.56 * h, d),
        (0.78 * h, d),
        (0.93 * h, d * 0.973),
        (h, d * 0.90),
        (h * 1.025, (rim + d) * 0.5),
        (h, rim * 1.03),
        (0.945 * h, rim * 0.958),
    ]
    lathe(
        "Pneu",
        [(-a, b) for a, b in shoulder[:0:-1]] + shoulder + [(-h * 0.945, rim * 0.958)],
        rubber,
        56,
    )
    z1 = rim + 0.39 * (d - rim)
    lathe(
        "Banda",
        [
            (h * 1.014, z1 + 0.041 * r),
            (h * 1.032, z1 + 0.022 * r),
            (h * 1.026, z1 - 0.02 * r),
            (h * 1.006, z1 - 0.044 * r),
        ],
        band,
    )
    # Moulded sidewall bead and lettering ribs.
    for r0 in (z1 - 0.053 * r, z1 + 0.066 * r):
        lathe(
            "Cordão",
            [(h * 1.02, r0 + 0.009 * r), (h * 1.039, r0), (h * 1.02, r0 - 0.009 * r)],
            band,
            52,
        )
    if style in ("sport", "classic", "offroad"):
        blocks = []
        quads = []
        for i in range(64):
            if i % 32 in (4, 5, 6, 7, 17, 18, 19, 20):
                continue
            start = len(blocks)
            for off, dr in [(0, -1), (0.67, -1), (0.66, 1), (0.17, 1)]:
                a = tau * (i + off) / 64
                rr = z1 + 0.028 * dr * r
                blocks.append((rr * cos(a), side * h * 1.034, rr * sin(a)))
            quads.append([start + k for k in range(4)])
        g.mesh("Marcas de molde", blocks, quads, band)
    # Alternating chevrons on the outer shoulders leave the centre grooves visible.
    vs, fs = [], []
    count = 36 if knobby else 52
    for i in range(count):
        for s in [-1, 1]:
            base = len(vs)
            for k in range(2):
                for a, b in [(0, 0), (1, 0), (1, 1), (0, 1)]:
                    t = (i + 0.74 * a + 0.38 * b + 0.35 * s) * tau / count
                    R = d * 0.924 if k == 0 else r * (1 if b else 0.975)
                    vs.append(
                        (
                            R * cos(t),
                            s * h * (0.96 - b * (0.90 if knobby else 0.41)),
                            R * sin(t),
                        )
                    )
            for f in [
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            ]:
                fs.append(tuple(base + u for u in (f if s > 0 else f[::-1])))
    g.mesh("Sulcos", vs, fs, rubber)
    lathe(
        "Aro",
        [
            (-h, rim),
            (h * 0.96, rim),
            (h * 1.02, rim * 0.962),
            (h * 1.012, rim * 0.93),
            (h * 0.83, rim * 0.9),
            (-h, rim * 0.876),
            (-h, rim),
        ],
        alloy,
    )
    g.drum(
        "Rotor",
        (0, side * (h - 0.398 * rim), 0),
        rim * 0.774,
        0.08 * rim,
        brake,
        axis,
        40,
    )
    g.drum(
        "Hub",
        (0, side * (h - 0.185 * rim), 0),
        rim * 0.273,
        0.24 * rim,
        dark,
        axis,
        32,
        0.016 * rim,
    )
    if style == "truck":
        lathe(
            "Pressed steel",
            [
                (h * 0.84, 0.91 * rim),
                (h * 0.66, 0.8 * rim),
                (h * 0.52, 0.48 * rim),
                (h * 0.97, 0.32 * rim),
            ],
            alloy,
        )
        for k in range(10):
            t = k * tau / 10
            g.drum(
                "Vent",
                (0.65 * rim * cos(t), side * h * 0.637, 0.65 * rim * sin(t)),
                rim * 0.098,
                0.14 * h,
                dark,
                axis,
                12,
            )
    else:
        for k in range({"classic": 5, "sport": 5, "offroad": 8, "wire": 18}[style]):
            t = k * tau / {"classic": 5, "sport": 5, "offroad": 8, "wire": 18}[style]

            def pt(length, off, dy, t=t):
                return (
                    rim * (length * cos(t) - off * sin(t)),
                    side * (h + dy * rim),
                    rim * (length * sin(t) + off * cos(t)),
                )

            if style == "wire":
                for a in [-1, 1]:
                    g.pipe(
                        "Raios",
                        [pt(0.176, 0.08 * a, -0.07), pt(0.876, -0.305 * a, -0.10)],
                        rim * 0.018,
                        alloy,
                        5,
                    )
            else:
                w = 0.143 if style == "classic" else 0.096
                strip = [
                    (0.18, -0.107, -0.095),
                    (0.53, -0.064, -0.044),
                    (0.935, -w, -0.098),
                    (0.934, w, -0.098),
                    (0.53, 0.083, -0.044),
                    (0.18, 0.12, -0.095),
                ]
                g.solid(
                    "Spoke",
                    [pt(*q) for q in strip],
                    [pt(a, b, c - 0.13) for a, b, c in strip],
                    dark,
                    rim * 0.018,
                )
                if style == "sport":
                    g.solid(
                        "Inlay",
                        [
                            pt(0.4, -0.032, -0.034),
                            pt(0.89, -0.055, -0.078),
                            pt(0.89, 0.039, -0.078),
                            pt(0.4, 0.02, -0.034),
                        ],
                        [
                            pt(0.4, -0.032, -0.10),
                            pt(0.89, -0.055, -0.112),
                            pt(0.89, 0.039, -0.112),
                            pt(0.4, 0.02, -0.10),
                        ],
                        brake,
                    )
    for i in range(6):
        t = tau * i / 6
        g.drum(
            "Fixador",
            (0.196 * rim * cos(t), side * (h - 0.05 * rim), 0.196 * rim * sin(t)),
            0.035 * rim,
            0.092 * rim,
            alloy,
            axis,
            6,
        )
    g.drum(
        "Cap",
        (0, side * h, 0),
        0.133 * rim,
        0.12 * rim,
        emblem if style in {"sport", "classic"} else alloy,
        axis,
        24,
        0.012 * rim,
    )
    g.owner = old
    return hub
