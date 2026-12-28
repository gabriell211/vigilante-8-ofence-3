"""Four self-contained hubs with their local Y axes through the axle."""

from math import cos, pi, sin

import geometry as g
from geometry import TAU, box, drum, material, mesh, solid, turned


def build(axles, black, alloy, dark, paint):
    rubber = material("GT_Rubber", (0.014, 0.016, 0.018), 0.025, 0.58)
    side = material("GT_Sidewall", (0.027, 0.028, 0.029), 0.03, 0.46)
    rotor = material("GT_BrushedIron", (0.19, 0.18, 0.153), 0.77, 0.39)
    caliper = material("GT_Brake", (0.56, 0.028, 0.007), 0.48, 0.28)
    stamp = material("GT_Emboss", (0.083, 0.079, 0.071), 0.06, 0.51)
    for tag, x, radius, width in axles:
        for s in (-1, 1):
            old = g.owner
            corner = tag + ("L" if s < 0 else "R")
            hub = g.link("Axle_" + corner, None, (x, s * 0.852, radius))
            hub.empty_display_size = 0.09
            g.owner = hub
            box(
                "Pinca",
                (0.144, s * (width / 2 - 0.092), 0.028),
                (0.065, 0.054, 0.15),
                caliper,
                0.016,
                (0, -0.22, 0),
            )
            g.owner = g.link("Wheel_" + corner, None)
            g.owner.empty_display_size = 0.085
            a = (0, s, 0)

            def lathe(name, profile, mat, n=64, a=a):
                return turned(name, (0, 0, 0), profile, mat, a, n)

            h = width / 2
            # Open wheel centre and recessed grooves between tread blocks.
            profile = [
                (-h + 0.018, 0.231),
                (-h - 0.003, 0.24),
                (-h - 0.006, radius - 0.069),
                (-h, radius - 0.036),
                (-h + 0.009, radius - 0.012),
                (-h + 0.024, radius - 0.004),
            ]
            for k in (-1, 0, 1):
                u = k * h * 0.5
                profile.extend(
                    [
                        (u - 0.004, radius - 0.003),
                        (u - 0.003, radius - 0.009),
                        (u + 0.003, radius - 0.009),
                        (u + 0.004, radius - 0.003),
                    ]
                )
            profile.extend(
                [
                    (h - 0.023, radius - 0.004),
                    (h - 0.009, radius - 0.011),
                    (h, radius - 0.029),
                    (h + 0.006, radius - 0.061),
                    (h + 0.004, 0.259),
                    (h + 0.001, 0.246),
                    (h - 0.004, 0.238),
                    (h - 0.014, 0.232),
                    profile[0],
                ]
            )
            lathe("Pneu", profile, rubber)
            for r, off in [(radius - 0.052, 0.005), (0.256, 0.004), (0.269, 0.005)]:
                lathe(
                    "Friso",
                    [
                        (h + off - 0.002, r - 0.003),
                        (h + off + 0.001, r - 0.001),
                        (h + off + 0.001, r + 0.001),
                        (h + off - 0.002, r + 0.003),
                    ],
                    side,
                )
            for string, angle in [("S E R R A", pi / 2), ("R A D I A L", -pi / 2)]:
                for i, char in enumerate(string):
                    if char == " ":
                        continue
                    t = angle + s * (i - (len(string) - 1) / 2) * 0.05
                    mid = (radius - 0.052 + 0.269) / 2
                    g.text_mesh(
                        "Letra",
                        char,
                        (mid * cos(t), s * (h + 0.006), mid * sin(t)),
                        (-s * sin(t), 0, s * cos(t)),
                        (cos(t), 0, sin(t)),
                        0.025,
                        stamp,
                        0.15,
                    )
            verts, faces = [], []
            for k in range(68):
                for b in (-1, 1):
                    pts = []
                    for i, j, z in [
                        (0, 0, 0),
                        (1, 0, 0),
                        (1, 1, 0),
                        (0, 1, 0),
                        (0, 0, 1),
                        (1, 0, 1),
                        (1, 1, 1),
                        (0, 1, 1),
                    ]:
                        angle = (k + i * 0.84 + j * 0.56) * TAU / 68
                        r = radius - (0.01 if z == 0 else (0 if j else 0.007))
                        pts.append(
                            (r * cos(angle), b * (h - 0.014 - j * (h * 0.49 - 0.019)), r * sin(angle))
                        )
                    base = len(verts)
                    verts.extend(pts)
                    for f in [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
                        faces.append([base + i for i in (f if b > 0 else f[::-1])])
            mesh("Ombros", verts, faces, rubber)
            lathe(
                "Aro",
                [
                    (-h, 0.239),
                    (h - 0.015, 0.24),
                    (h, 0.242),
                    (h + 0.004, 0.24),
                    (h + 0.005, 0.231),
                    (h, 0.227),
                    (h - 0.033, 0.22),
                    (h - 0.05, 0.217),
                    (-h, 0.218),
                    (-h, 0.239),
                ],
                alloy,
            )
            lathe(
                "Tambor",
                [
                    (-h + 0.017, 0.217),
                    (h - 0.05, 0.216),
                    (h - 0.04, 0.217),
                    (h - 0.04, 0.21),
                    (-h + 0.017, 0.21),
                ],
                dark,
            )
            drum("Disco", (0, s * (h - 0.085), 0), 0.178, 0.017, rotor, a, 56, 0.0015)
            drum("Miolo", (0, s * (h - 0.067), 0), 0.088, 0.03, dark, a, 32, 0.002)
            for i in range(24):
                t = i * TAU / 24
                drum("Furo", (0.158 * cos(t), s * (h - 0.0755), 0.158 * sin(t)), 0.0047, 0.001, black, a, 7)
            # Five swept forged spokes. The polished face follows the dish.
            for k in range(5):
                t = TAU * k / 5 + 0.16

                def point(r, y, w, t=t, s=s, h=h):
                    return (r * cos(t) - w * sin(t), s * (h + y), r * sin(t) + w * cos(t))

                def blade(edge, thickness, mat, b):
                    solid(
                        "Raio",
                        [point(*p) for p in edge],
                        [point(r, y - thickness, w) for r, y, w in edge],
                        mat,
                        b,
                    )

                blade(
                    [
                        (0.034, -0.026, -0.029),
                        (0.112, -0.016, -0.025),
                        (0.222, -0.028, -0.029),
                        (0.224, -0.028, 0.048),
                        (0.154, -0.016, 0.023),
                        (0.095, -0.017, 0.025),
                        (0.034, -0.026, 0.029),
                    ],
                    0.036,
                    dark,
                    0.005,
                )
                blade(
                    [
                        (0.056, -0.021, -0.016),
                        (0.114, -0.011, -0.016),
                        (0.213, -0.023, -0.017),
                        (0.213, -0.023, 0.033),
                        (0.142, -0.012, 0.011),
                        (0.056, -0.021, 0.013),
                    ],
                    0.009,
                    alloy,
                    0.002,
                )
                drum("Porca", point(0.041, -0.012, 0), 0.009, 0.015, alloy, a, 6, 0.001)
            drum("Cubo", (0, s * (h - 0.03), 0), 0.057, 0.026, dark, a, 36, 0.004)
            drum("Tampa", (0, s * (h - 0.012), 0), 0.026, 0.012, alloy, a, 32, 0.002)
            drum("Centro", (0, s * (h - 0.005), 0), 0.020, 0.003, black, a, 32)
            drum("Esmalte", (0, s * (h - 0.003), 0), 0.011, 0.003, paint, a, 24)
            g.owner = old
