"""Spline reconstruction of the two sports cars. Stations use indices from the supplied OBJ parts."""

import itertools
from math import cos, exp, pi, sin, sqrt

import geometry as g
import rolling
from geometry import box, drum, grid, pipe, series, solid, turned


def sampled(knots, x):
    # Shape-preserving cubic interpolation. Zero slope at local extrema.
    for i in range(len(knots) - 1):
        if x <= knots[i + 1][0]:
            break

    def slope(j):
        if j == 0 or j == len(knots) - 1:
            return 0
        (u, a), (v, b), (w, c) = knots[j - 1 : j + 2]
        left = (b - a) / (v - u)
        right = (c - b) / (w - v)
        return 2 * left * right / (left + right) if left * right > 0 else 0

    (a, u), (b, v) = knots[i : i + 2]
    t = max(0, min(1, (x - a) / (b - a)))
    return (
        u
        + (v - u) * t * t * (3 - 2 * t)
        + (b - a) * t * (1 - t) * ((1 - t) * slope(i) - t * slope(i + 1))
    )


def finishes(key):
    global paint, carbon, black, bronze, chrome, hot, clear, white, ruby, glass
    paint = g.material(
        key + "_pearl",
        (0.576, 0.011, 0.009) if key == "tsunami" else (0.012, 0.198, 0.185),
        0.49,
        0.22,
        0.71,
    )
    carbon = g.material("Composite", (0.018, 0.021, 0.027), 0.54, 0.315, 0.19)
    black = g.material("Intake", (0.004, 0.005, 0.008), 0.06, 0.54)
    bronze = g.material("Titanium", (0.257, 0.159, 0.084), 0.845, 0.305)
    chrome = g.material("Nickel", (0.46, 0.50, 0.54), 0.91, 0.18)
    white = g.material("Porcelain", (0.92, 0.896, 0.807), 0.22, 0.221, 0.395)
    hot = g.material(
        "Marker", (0.99, 0.179, 0.008), 0.32, 0.21, 0.53, (0.84, 0.11, 0.003)
    )
    ruby = g.material(
        "Ruby", (0.525, 0.002, 0.003), 0.35, 0.165, 0.53, (0.65, 0.001, 0.002)
    )
    clear = g.material(
        "Headlight", (0.724, 0.845, 1), 0.286, 0.144, 0.46, (8.1, 5.27, 2.93)
    )
    glass = g.material("Smoked", (0.009, 0.026, 0.044), 0.39, 0.114, 0.44)


def prism(name, outline, depth, mat, r=0.004):
    return solid(
        name,
        outline,
        [(x + depth[0], y + depth[1], z + depth[2]) for x, y, z in outline],
        mat,
        r,
    )


def formula(d):
    # TMD 001 / 021 share the lower shell seam at 100 units behind the datum.
    scale = 0.00758

    def coords(k):
        return [
            (
                -round(z * 256) * scale,
                (round(x * 256) - 0.5) * scale,
                round(y * 256) * scale + 0.373,
            )
            for x, y, z in d[k][0]
        ]

    f, r = coords(1), coords(21)
    top = [(f[j][0], f[j][2]) for j in [33, 18, 17, 30, 32]] + [
        (r[j][0], r[j][2]) for j in [13, 15]
    ]
    waist = [(f[j][0], f[j][2]) for j in [33, 35, 26, 19, 21, 20, 22]] + [
        (r[j][0], r[j][2]) for j in [11, 15]
    ]
    foot = [(f[j][0], f[j][2]) for j in [33, 34, 25, 28, 27]] + [
        (r[j][0], r[j][2]) for j in [18, 16, 17, 15]
    ]
    breadth = [(f[j][0], max(0.018, abs(f[j][1]))) for j in [33, 35, 26, 21, 22]] + [
        (r[j][0], r[j][1]) for j in [11, 15]
    ]
    crest = [(f[j][0], max(0.008, abs(f[j][1]))) for j in [33, 18, 17, 30, 32]] + [
        (r[j][0], r[j][1]) for j in [13, 15]
    ]
    nose, tail = f[33][0], r[15][0]

    def dims(x):
        t = max(sampled(top, x), sampled(foot, x) + 0.057)
        w = sampled(breadth, x)
        b = min(t - 0.029, sampled(foot, x))
        a = max(b + 0.012, min(t - 0.022, sampled(waist, x)))
        k = min(0.853 * w, sampled(crest, x))
        return t, w, b, a, k

    def upper(x, q, dz=0):
        t, _w, _b, _a, k = dims(x)
        return (x, q * k, t - 0.051 * q * q + dz)

    xs = sorted(
        set(series(nose + 0.004, tail - 0.006, 108) + [a for a, b in top[1:-1]])
    )
    rows = []
    for x in xs:
        t, w, b, a, k = dims(x)
        roll = min(0.051, (t - a) * 0.47)
        h = min(0.056, (a - b) * 0.35)
        half = [
            (0, t),
            (0.44 * k, t - roll * 0.12),
            (0.8 * k, t - roll * 0.43),
            (k, t - roll),
            (k + 0.27 * (w - k), t - roll - 0.32 * (t - roll - a)),
            (0.94 * w, a + 0.016),
            (0.99 * w, a),
            (w, a - h * 0.47),
            (0.975 * w, a - h),
            (0.849 * w, b + 0.022),
            (0.827 * w, b + 0.006),
            (0.77 * w, b),
            (0.36 * w, b - 0.012),
        ]
        row = [(x, -y, z) for y, z in half[:0:-1]] + [(x, y, z) for y, z in half]
        rows.append(row)
    shell = grid("TMD_001_021 | carenagem", rows, paint, True, True)
    shell["source"] = "001 + 021"
    # Recess the central monocoque under the new clear canopy.
    shell.data.materials.append(black)

    def cockpit(x, y):
        u = (x + 0.816) / 1.584
        if u <= 0 or u >= 1:
            return 0
        w = (dims(x)[4] + 0.109) * sin(pi * u) ** 0.37
        return max(0, min(1, (w - abs(y)) / 0.114)) * sin(pi * u) ** 0.74

    for v in shell.data.vertices:
        x, y, z = v.co
        if z > dims(x)[0] - 0.105:
            v.co.z -= 0.244 * cockpit(x, y)
    shell.data.update()
    for poly in shell.data.polygons:
        x, y, z = poly.center
        if cockpit(x, y) > 0.006 and z > dims(x)[0] - 0.39:
            poly.material_index = 1
    suede = g.material("Alcantara", (0.036, 0.031, 0.028), 0.06, 0.63)
    box(
        "Banco moldado",
        (0.349, 0, 1.095),
        (0.161, 0.382, 0.338),
        suede,
        0.072,
        (0, -0.25, 0),
        5,
    )
    box("Apoio de cabeça", (0.44, 0, 1.254), (0.152, 0.218, 0.101), carbon, 0.039)
    for s in [-1, 1]:
        pipe(
            "Cinto de competição",
            [
                (0.315, 0.114 * s, 1.239),
                (0.209, 0.108 * s, 1.109),
                (0.171, 0.075 * s, 0.996),
            ],
            0.018,
            paint,
            9,
        )
    box("Instrumentação", (-0.36, 0, 0.948), (0.153, 0.379, 0.087), carbon, 0.03)
    box("Volante", (-0.159, 0, 0.996), (0.047, 0.324, 0.086), black, 0.02)
    for s in [-1, 1]:
        box(
            "Empunhadura",
            (-0.154, s * 0.154, 1.008),
            (0.067, 0.038, 0.152),
            suede,
            0.018,
        )
        for j in range(4):
            drum(
                "Controle",
                (-0.132, s * (0.034 + 0.024 * j), 1.013),
                0.006,
                0.018,
                hot if j == 0 else chrome,
                (1, 0, 0),
                10,
            )

    for row in [rows[0], rows[-1]]:
        g.mesh("Fecho", row, [tuple(range(len(row)))], carbon)
    # Curved fighter canopy following the narrow central spine.
    cover = series(-0.816, 0.768, 48)

    def hood(x, q):
        t, _w, _b, _a, k = dims(x)
        u = (x + 0.816) / 1.584
        half = (k + 0.109) * max(0.007, sin(pi * u)) ** 0.37
        return (
            x,
            q * half,
            t + 0.035 - 0.118 * q * q + 0.078 * sin(pi * u) * (1 - q * q),
        )

    grid(
        "Canopy", [[hood(x, q) for q in series(-1, 1, 28)] for x in cover], glass, True
    )
    for q in [-1, 1]:
        pipe("Selante", [hood(x, q) for x in cover], 0.021, carbon, 8)
        pipe("Filete", [hood(x, q * 0.969) for x in cover], 0.006, white)
    for x in [-0.54, 0.63]:
        pipe("Arco", [hood(x, q) for q in series(-1, 1, 26)], 0.014, carbon, 8)
    # Central vent and split raised spine.
    for x in series(0.825, 1.236, 9):
        pipe(
            "Grelha",
            [upper(x, q, 0.006) for q in series(-0.67, 0.67, 11)],
            0.015,
            carbon,
            8,
        )
    for s in [-1, 1]:
        # Shoulder stripes taper and follow the source's flared side pods.
        for u, v, m in [(0.08, 0.244, white), (0.282, 0.313, bronze)]:
            ribbon = []
            for x in series(-1.32, 0.78, 66):
                t, w, b, a, k = dims(x)
                ribbon.append(
                    [
                        (
                            x,
                            s * (k + (w - k) * (1 - j)),
                            a + 0.012 + (t - 0.042 - a) * j + 0.026,
                        )
                        for j in [u, v]
                    ]
                )
            grid("Faixa", ribbon, m, s < 0)
        # The side intakes are inset in the source panel, with metal air dividers.
        wall = []
        for x in series(-0.346, 0.707, 29):
            t, w, b, a, k = dims(x)
            wall.append(
                [
                    (x, s * (w + 0.005), a - 0.052),
                    (x, s * (0.91 * w + 0.014), b + 0.129),
                ]
            )
        grid("Duto do radiador", wall, black, s < 0)
        pipe(
            "Moldura",
            [pt[0] for pt in wall] + [pt[1] for pt in wall[::-1]],
            0.019,
            carbon,
            8,
            True,
        )
        for line in wall[2:-1:2]:
            pipe("Aleta", line, 0.009, chrome)
        # Rear exhaust, mirrors and exposed pushrod suspension.
        pipe(
            "Retrovisor",
            [
                (-0.41, s * 0.413, 0.85),
                (-0.51, s * 0.618, 0.986),
                (-0.491, s * 0.7, 1.004),
            ],
            0.018,
            carbon,
            8,
        )
        box(
            "Retrovisor",
            (-0.488, s * 0.728, 1.011),
            (0.127, 0.228, 0.092),
            white,
            0.042,
            (0, 0, s * 0.32),
            5,
        )
        box(
            "Lente",
            (-0.43, s * 0.749, 1.011),
            (0.012, 0.181, 0.059),
            glass,
            0.005,
            (0, 0, s * 0.32),
        )
        for j in range(3):
            low = (0.368 + 0.13 * j, s * 0.363, 0.414 + 0.098 * j)
            high = (1.246, s * (0.31 + 0.087 * j), 0.685)
            pipe(
                "Coletor",
                [low, (0.844, s * (0.327 + 0.072 * j), 0.545 + 0.025 * j), high],
                0.042,
                bronze,
                14,
            )
            turned(
                "Escape",
                high,
                [
                    (-0.06, 0.051),
                    (0.196, 0.059),
                    (0.209, 0.058),
                    (0.211, 0.047),
                    (0.057, 0.043),
                ],
                chrome,
                (1, 0, 0.18),
                28,
            )
            drum("Fundo", (1.32, high[1], 0.7), 0.045, 0.023, black, (1, 0, 0.18), 24)
        prism(
            "Fundo plano",
            [
                (-0.917, s * 0.28, 0.084),
                (-0.68, s * 0.72, 0.084),
                (0.824, s * 0.743, 0.084),
                (1.21, s * 0.584, 0.084),
                (1.73, s * 0.41, 0.084),
                (1.73, 0, 0.084),
                (-0.917, 0, 0.084),
            ],
            (0, 0, 0.064),
            carbon,
            0.012,
        )
        for index, (x0, grp, yy) in enumerate([(-1.274, 7, 0.92), (1.283, 9, 0.956)]):
            section = d[grp][0]
            rad = (
                (max(pt[2] for pt in section) - min(pt[2] for pt in section))
                * 0.5
                * 256
                * scale
                * 0.865
            )
            wid = (
                (max(pt[0] for pt in section) - min(pt[0] for pt in section))
                * 256
                * scale
                * 0.666
            )
            rolling.wheel(
                ("F" if index == 0 else "R") + ("L" if s < 0 else "R"),
                x0,
                s * yy,
                rad,
                wid,
                "sport",
            )
            for z in (rad - 0.108, rad + 0.107):
                for dx in (-0.262, 0.276):
                    pipe(
                        "Triangulo",
                        [
                            (x0 + dx, s * 0.157, z - (0.169 if index == 0 else 0.074)),
                            (x0, s * (yy - 0.105), z),
                        ],
                        0.023,
                        carbon,
                        8,
                    )
            pipe(
                "Braço",
                [
                    (x0 + 0.128, s * 0.271, 0.432 if index == 0 else 0.712),
                    (x0, s * 0.808, rad - 0.068),
                ],
                0.022,
                chrome,
                8,
            )
            drum("Cubo", (x0, s * 0.562, rad), 0.061, 0.541, carbon, (0, 1, 0), 24)
            drum(
                "Junta",
                (x0, s * 0.663, rad),
                0.086,
                0.099,
                bronze,
                (0, 1, 0),
                24,
                0.012,
            )
    # Front wing uses the span and swept tips of group 003.
    span = max(p[0] for p in d[3][0]) * 256 * scale * 0.789
    for s in (-1, 1):
        for i, (x, h) in enumerate([(nose + 0.178, 0.116), (nose + 0.282, 0.206)]):
            outline = [
                (x - 0.17, 0, h),
                (x - 0.107, s * 0.79 * span, h + 0.003),
                (x - 0.156, s * span, h + 0.012),
                (x + 0.121, s * span, h + 0.044),
                (x + 0.168, s * 0.352, h + 0.052),
                (x + 0.15, 0, h + 0.042),
            ]
            prism(
                "TMD_003 | asa",
                outline,
                (0, 0, -0.031),
                carbon if i == 0 else white,
                0.009,
            )
        prism(
            "Deriva",
            [
                (nose - 0.028, s * span, 0.087),
                (nose + 0.421, s * span, 0.087),
                (nose + 0.443, s * span, 0.35),
                (nose + 0.18, s * span, 0.294),
                (nose - 0.017, s * span, 0.165),
            ],
            (0, s * 0.025, 0),
            paint,
            0.008,
        )
        box(
            "Luz",
            (nose + 0.041, s * 0.751, 0.176),
            (0.048, 0.294, 0.072),
            carbon,
            0.019,
        )
        box(
            "LED", (nose + 0.014, s * 0.751, 0.184), (0.013, 0.258, 0.029), clear, 0.005
        )
        for xx, zz in [(0.079, 0.134), (0.366, 0.279), (0.396, 0.128)]:
            drum(
                "Dzus",
                (nose + xx, s * (span + 0.027), zz),
                0.009,
                0.005,
                chrome,
                (0, s, 0),
                10,
            )
        # Rear wing rises with the two tail rails.
        x = tail - 0.14
        pipe(
            "Suporte",
            [
                (x - 0.34, s * 0.181, 1.144),
                (x - 0.134, s * 0.188, 1.475),
                (x, s * 0.193, 1.607),
            ],
            0.041,
            carbon,
            8,
        )
        prism(
            "Deriva traseira",
            [
                (x - 0.289, s * 0.903, 1.463),
                (x + 0.216, s * 0.903, 1.444),
                (x + 0.22, s * 0.903, 1.812),
                (x - 0.237, s * 0.903, 1.747),
            ],
            (0, s * 0.026, 0),
            paint,
            0.012,
        )
        for xx, zz in [
            (-0.235, 1.498),
            (-0.204, 1.704),
            (0.182, 1.754),
            (0.181, 1.497),
        ]:
            drum(
                "Parafuso da asa",
                (x + xx, s * 0.931, zz),
                0.012,
                0.008,
                chrome,
                (0, s, 0),
                10,
            )
        g.text_mesh(
            "Numero",
            "08",
            (x - 0.016, s * 0.934, 1.615),
            (-s, 0, 0),
            (0, 0, 1),
            0.217,
            white,
            0.113,
        )
        box(
            "Freio",
            (tail + 0.005, s * 0.164, 1.425),
            (0.029, 0.279, 0.042),
            ruby,
            0.009,
        )
    box(
        "Asa traseira",
        (tail - 0.16, 0, 1.609),
        (0.336, 1.843, 0.052),
        carbon,
        0.023,
        (0, -0.15, 0),
    )
    box(
        "Flap",
        (tail + 0.002, 0, 1.717),
        (0.14, 1.805, 0.042),
        white,
        0.017,
        (0, -0.326, 0),
    )
    for y in series(-0.405, 0.405, 7):
        prism(
            "Extrator",
            [(1.44, y, 0.088), (1.794, y, 0.071), (1.797, y, 0.27), (1.49, y, 0.146)],
            (0, 0.014, 0),
            carbon,
        )
    # White racing dart aligned with the original nose.
    for s in [-1, 1]:
        ps = []
        for x in series(nose + 0.102, -0.681, 36):
            t, w, b, a, k = dims(x)
            ps.append([(x, s * k * q, t - 0.042 * q * q + 0.006) for q in (0.18, 0.48)])
        grid("Filete", ps, white, s > 0)
    return [1, 21, 3, 7, 9]


def wedge(d):
    # TMD 000 and 003. Centred on the original transverse plane, in metres.
    k = 4.71 / (round(256 * d[0][0][15][2]) - round(256 * d[3][0][3][2]))

    def part(idx):
        return [
            (
                -round(z * 256) * k,
                abs(round(x * 256) - 0.5) * k,
                round(y * 256) * k + 0.363,
            )
            for x, y, z in d[idx][0]
        ]

    f, b = part(0), part(3)
    nose, tail = f[15][0], b[3][0]

    def landmarks(front, rear, index):
        return sorted(
            [(f[i][0], f[i][index]) for i in front]
            + [(b[i][0], b[i][index]) for i in rear]
        )

    widths = landmarks([15, 0, 2, 5, 6, 20, 23], [15, 16, 4, 1, 0, 3], 1)
    waist = landmarks([15, 12, 8, 7, 4, 17], [9, 12, 11, 3], 2)
    fore = (f[2][0] + f[6][0]) / 2
    aft = (b[16][0] + b[1][0]) / 2
    wheels = [(fore, (f[6][0] - f[2][0]) * 0.473), (aft, (b[1][0] - b[16][0]) * 0.502)]

    def length(x):
        return sampled(widths, x)

    def height(x):
        return (
            sampled(waist, x)
            + 0.033 * exp(-(((x - aft) / 0.49) ** 2))
            + 0.031 * exp(-(((x - fore) / 0.41) ** 2))
        )

    def foot(x):
        z = 0.19 + max(0, abs(x + 0.1) - 1.9) * 0.112
        for center, r in wheels:
            a = abs(x - center)
            if a <= r + 0.038:
                return r + sqrt(max(0, (r + 0.038) ** 2 - a * a))
            if a < r + 0.066:
                return r + (z - r) * (a - r - 0.038) / 0.028
        return z

    def side(x, s, z, offset=0):
        h = height(x)
        roll = (
            0.018 * exp(-(((h - z - 0.09) / 0.034) ** 2))
            - 0.035 * exp(-(((h - z - 0.29) / 0.148) ** 2))
            - 0.06 * max(0, (0.402 - z) / 0.232)
        )
        return (x, s * (length(x) + roll + offset), z)

    def upper(x, q, dz=0):
        rise = 0.018 * exp(-(((abs(q) - 0.813) / 0.074) ** 2))
        if x < -0.79:
            rise -= 0.078 * exp(-(((x + 1.513) / 0.474) ** 4)) * exp(-((q / 0.53) ** 6))
        return (x, q * length(x), height(x) + 0.017 - 0.033 * q * q + rise + dz)

    xs = series(nose, tail, 104)
    for center, r in wheels:
        xs.extend([center + (r + 0.038) * cos(t) for t in series(0, pi, 50)])
        xs.extend([center + s * (r + 0.066) for s in [-1, 1]])
    xs = sorted({round(x, 6) for x in xs})

    def cabin_floor(x, q):
        x, y, z = upper(x, q)
        cut = max(
            0, min(1, (x + 0.72) / 0.167, (1.68 - x) / 0.22, (0.716 - abs(y)) / 0.096)
        )
        return (x, y, z - cut * 0.234)

    deck = grid(
        "TMD_000_003 | deck",
        [[cabin_floor(x, q) for q in series(-0.917, 0.917, 46)] for x in xs],
        paint,
        True,
    )
    deck.data.materials.append(black)
    for face in deck.data.polygons:
        x, y, z = face.center
        if -0.785 < x < 1.739 and abs(y) < 0.741:
            face.material_index = 1
    trim = g.material("Leather", (0.047, 0.035, 0.028), 0.03, 0.47)
    for s in [-1, 1]:
        box(
            "Concha",
            (0.44, 0.345 * s, 0.839),
            (0.14, 0.428, 0.354),
            trim,
            0.062,
            (0, -0.21, 0),
            5,
        )
        box(
            "Encosto",
            (0.491, 0.345 * s, 1.035),
            (0.13, 0.258, 0.121),
            trim,
            0.048,
            (0, -0.21, 0),
            5,
        )
        box("Assento", (0.165, 0.345 * s, 0.674), (0.467, 0.438, 0.134), trim, 0.058)
        for j in range(4):
            pipe(
                "Pesponto",
                [
                    (0.325, 0.345 * s + 0.056 * (j - 1.5), 0.753),
                    (0.388, 0.345 * s + 0.056 * (j - 1.5), 0.956),
                ],
                0.004,
                black,
            )
    box("Painel", (-0.475, 0, 0.813), (0.36, 1.314, 0.162), carbon, 0.053)
    box("Mostradores", (-0.352, -0.343, 0.887), (0.21, 0.415, 0.107), black, 0.043)
    turned(
        "Volante",
        (-0.231, -0.345, 0.862),
        [(0.013 * cos(a), 0.137 + 0.013 * sin(a)) for a in series(0, 2 * pi, 8)],
        black,
        (1, 0, 0.46),
        32,
    )
    drum("Centro", (-0.221, -0.345, 0.862), 0.054, 0.064, carbon, (1, 0, 0.46), 24)
    pipe(
        "Raio",
        [(-0.222, -0.48, 0.862), (-0.217, -0.345, 0.862), (-0.222, -0.211, 0.862)],
        0.017,
        chrome,
    )
    pipe("Raio", [(-0.222, -0.345, 0.862), (-0.17, -0.345, 0.74)], 0.017, chrome)
    box("Espelho central", (-0.136, 0, 1.113), (0.051, 0.24, 0.061), carbon, 0.019)

    for s in [-1, 1]:
        lines = []
        for x in xs:
            h = height(x)
            line = [
                upper(x, s * 0.917),
                upper(x, s * 0.963, -0.006),
                upper(x, s * 0.989, -0.024),
            ]
            line.extend([side(x, s, z) for z in series(h - 0.062, foot(x), 14)])
            low = line[-1]
            line.append((x, low[1] - s * 0.07, low[2] + 0.006))
            lines.append(line)
        grid("Painel", lines, paint, s > 0)
        for index, (center, r) in enumerate(wheels):
            arch = [(center - r - 0.066, foot(center - r - 0.066), -1, 0)]
            arch.extend(
                [
                    (
                        center + (r + 0.038) * cos(t),
                        r + (r + 0.038) * sin(t),
                        cos(t),
                        sin(t),
                    )
                    for t in series(pi, 0, 58)
                ]
            )
            arch.append((center + r + 0.066, foot(center + r + 0.066), 1, 0))
            grid(
                "Paralama",
                [
                    [
                        side(x + dx * j, s, z + dz * j, delta)
                        for j, delta in [
                            (0, 0.001),
                            (0.011, 0.01),
                            (0.022, 0.009),
                            (0.038, -0.001),
                        ]
                    ]
                    for x, z, dx, dz in arch
                ],
                paint,
                s < 0,
            )
            pipe(
                "Rebordo",
                [side(x, s, z, 0.002) for x, z, dx, dz in arch],
                0.006,
                carbon,
            )
            grid(
                "Caixa da roda",
                [
                    [
                        (x, s * y, z + 0.005)
                        for y in [0.497, abs(side(x, s, z)[1]) - 0.029]
                    ]
                    for x, z, dx, dz in arch
                ],
                black,
                s < 0,
            )
            rolling.wheel(
                ("F" if index == 0 else "R") + ("L" if s < 0 else "R"),
                center,
                s * 0.796,
                r,
                0.26 if index == 0 else 0.303,
                "sport",
            )
        box("Saia", (0.004, s * 0.881, 0.176), (2.133, 0.129, 0.092), carbon, 0.022)
        box("Friso", (0.004, s * 0.94, 0.204), (2.115, 0.026, 0.014), chrome, 0.006)

        def skin(points, d, s=s):
            return [
                side(u + (v - u) * t, s, z + (h - z) * t, d)
                for ((u, z), (v, h)) in itertools.pairwise(points)
                for t in series(0, 1, 13)[:-1]
            ]

        path = [
            (-0.76, 0.764),
            (-0.882, 0.635),
            (-0.9, 0.401),
            (-0.79, 0.242),
            (-0.702, 0.229),
            (0.412, 0.229),
            (0.521, 0.407),
            (0.626, 0.788),
        ]
        pipe("Porta", skin(path, 0.004), 0.0042, black)
        box("Maçaneta", (0.34, s * 0.959, 0.723), (0.149, 0.031, 0.031), chrome, 0.009)
        wedge = [
            (0.638, 0.691),
            (1.153, 0.711),
            (0.988, 0.507),
            (0.765, 0.288),
            (0.562, 0.283),
        ]
        border = skin(wedge + wedge[:1], 0.024)
        pipe("Recorte", border, 0.012, carbon, 8, True)
        for j in range(6):
            z = 0.31 + j * 0.066
            line = [
                side(x, s, z, 0.022)
                for x in series(0.575 + 0.011 * j, 0.79 + 0.058 * j, 12)
            ]
            pipe("Tomada de ar", line, 0.026, black, 8)
            pipe("Aleta", [(x, y, z + 0.027) for x, y, z in line], 0.012, carbon)
        box(
            "Retrovisor",
            (-0.584, s * 1.055, 0.927),
            (0.161, 0.225, 0.101),
            paint,
            0.048,
            (0, 0, s * 0.247),
            6,
        )
        box(
            "Lente",
            (-0.507, s * 1.079, 0.93),
            (0.016, 0.179, 0.075),
            glass,
            0.007,
            (0, 0, s * 0.247),
        )
        pipe(
            "Haste",
            [(-0.576, s * 0.785, 0.865), (-0.598, s * 0.972, 0.921)],
            0.023,
            carbon,
            8,
        )

        # Recessed headlamp covers follow the slope of the original nose.
        def lamp(x, q, h, s=s):
            return upper(x, s * q, h)

        light_x = series(nose + 0.126, nose + 0.395, 10)
        grid(
            "Farol",
            [[lamp(x, q, 0.009) for q in series(0.418, 0.885, 12)] for x in light_x],
            glass,
            s > 0,
        )
        pipe(
            "Acabamento",
            [lamp(x, 0.418, 0.011) for x in light_x]
            + [lamp(light_x[-1], q, 0.011) for q in series(0.418, 0.885, 14)[1:]]
            + [lamp(x, 0.885, 0.011) for x in light_x[::-1][1:]]
            + [lamp(light_x[0], q, 0.011) for q in series(0.885, 0.418, 14)[1:-1]],
            0.008,
            carbon,
            8,
            True,
        )
        for q0 in [0.451, 0.666]:
            grid(
                "Projetor selado",
                [
                    [lamp(x, q, 0.018) for q in series(q0, q0 + 0.187, 8)]
                    for x in light_x[1:9]
                ],
                clear,
                s > 0,
            )
            for q in series(q0, q0 + 0.187, 5):
                pipe(
                    "Prisma", [lamp(x, q, 0.022) for x in light_x[1:9]], 0.0026, chrome
                )
            for x in [light_x[1], light_x[8]]:
                pipe(
                    "Lábio",
                    [lamp(x, q, 0.021) for q in series(q0, q0 + 0.187, 9)],
                    0.006,
                    chrome,
                )
        box(
            "Farol inferior",
            (nose - 0.024, s * 0.512, 0.302),
            (0.022, 0.123, 0.071),
            hot,
            0.009,
        )
        for j in range(4):
            x = nose + 0.912 + j * 0.071
            pipe(
                "Extrator lateral",
                [upper(x, q * s, 0.014) for q in series(0.748, 0.911, 9)],
                0.014,
                carbon,
                7,
            )

        pipe(
            "Borda do capo",
            [upper(x, s * 0.586, 0.003) for x in series(nose + 0.411, -0.785, 38)],
            0.004,
            carbon,
        )
        for x, z, mat in [(nose + 0.551, 0.424, hot), (tail - 0.191, 0.56, ruby)]:
            box("Marcador", side(x, s, z, 0.006), (0.137, 0.025, 0.044), mat, 0.009)

    # Tinted glass and slim A-pillars. Each glass edge uses the same rail as the roof.
    def cab(t, u, s):
        a = f[7][0] * (1 - t) + f[10][0] * t
        c = b[12][0] * (1 - t) + b[10][0] * t
        x = a * (1 - u) + c * u
        y = (f[7][1] * (1 - u) + b[12][1] * u) * (1 - t) + f[10][1] * t
        base = upper(x, y / length(x))[2] - 0.018
        z = base * (1 - t) + (f[10][2] + 0.019 * sin(pi * u)) * t
        return (x, s * (y + 0.03 * sin(pi * t)), z)

    def windshield(t, q, back):
        x, y, z = cab(t, int(back), 1)
        return (
            x + (0.105 if back else -0.153) * (1 - q * q),
            y * q,
            z + (0.045 + 0.02 * t) * (1 - q * q),
        )

    for back in (False, True):
        grid(
            "Vidro",
            [
                [windshield(t, q, back) for q in series(-1, 1, 32)]
                for t in series(0, 1, 16)
            ],
            glass,
            not back,
        )
        for t in [0.06, 1]:
            pipe(
                "Guarnição",
                [windshield(t, q, back) for q in series(-1, 1, 32)],
                0.016,
                carbon,
                8,
            )
        if not back:
            for start in [-0.84, -0.05]:
                pipe(
                    "Limpador",
                    [
                        (x - 0.019, y, z + 0.021)
                        for x, y, z in [
                            windshield(0.121 + (q - start) * 0.059, q, back)
                            for q in series(start, start + 0.745, 14)
                        ]
                    ],
                    0.01,
                    black,
                )
    grid(
        "Teto",
        [
            [
                tuple(
                    a + (b - a) * u + (0.019 * sin(pi * u) if j == 2 else 0)
                    for j, (a, b) in enumerate(
                        zip(windshield(1, q, False), windshield(1, q, True))
                    )
                )
                for q in series(-1, 1, 32)
            ]
            for u in series(0, 1, 18)
        ],
        paint,
        True,
    )
    for s in [-1, 1]:
        grid(
            "Vidro lateral",
            [[cab(t, u, s) for u in series(0, 1, 38)] for t in series(0, 1, 14)],
            glass,
            s > 0,
        )
        for u in [0, 0.71, 1]:
            pipe(
                "Coluna",
                [cab(t, u, s) for t in series(0, 1, 16)],
                0.032 if u != 0.71 else 0.016,
                paint if u != 0.71 else carbon,
                10,
            )
        for t in [0.085, 1]:
            pipe(
                "Moldura",
                [cab(t, u, s) for u in series(0, 1, 38)],
                0.019,
                paint if t == 1 else carbon,
                8,
            )
        # Quarter panel sail from group 003 vertices 10, 12 and 11.
        lines = []
        for t in series(0, 1, 16):
            x, y, z = cab(t, 1, s)
            u, v, h = b[11]
            lines.append(
                [(x, y, z), (u - (1 - t) * 0.324, s * v, h + 0.011 * (t - 0.48))]
            )
        grid("Vela", lines, paint, s > 0)
        for i in range(3):
            x = tail - 0.61 + i * 0.079
            pipe(
                "Veneziana",
                [upper(x, q, 0.014) for q in series(-0.54, 0.54, 16)],
                0.023,
                carbon,
                8,
            )
        box(
            "Pé do aerofólio",
            (tail - 0.109, s * 0.516, 0.962),
            (0.12, 0.04, 0.162),
            carbon,
            0.013,
            (0, 0.18, 0),
        )
        box(
            "Lanterna",
            (tail - 0.002, s * 0.562, 0.648),
            (0.084, 0.472, 0.131),
            carbon,
            0.035,
        )
        for j in range(2):
            box(
                "Lente",
                (tail + 0.042, s * 0.562, 0.623 + 0.047 * j),
                (0.028, 0.407, 0.027),
                ruby,
                0.009,
            )
        for j in range(2):
            p = (tail - 0.071, s * (0.601 + j * 0.125), 0.222)
            turned(
                "Escape",
                p,
                [(-0.125, 0.055), (0.118, 0.059), (0.126, 0.052), (0.061, 0.049)],
                chrome,
                (1, 0, 0),
                36,
            )
            drum("Tubo", p, 0.052, 0.139, black, (1, 0, 0), 32)
    box(
        "Asa traseira",
        (tail - 0.061, 0, 1.054),
        (0.183, 1.764, 0.052),
        paint,
        0.024,
        (0, -0.137, 0),
    )
    for x, s in [(nose, -1), (tail, 1)]:
        line = []
        for q in series(-0.975, 0.975, 44):
            u, y, z = upper(x, q, -0.004)
            line.append(
                [
                    (u, y, z),
                    (u + s * 0.013, y, z - 0.033),
                    (u + s * 0.01, y, 0.305),
                    (u, y, 0.237),
                ]
            )
        grid("Saia", line, paint, s < 0)
    box("Frente", (nose + 0.093, 0, 0.348), (0.232, 1.356, 0.236), paint, 0.06)
    box("Entrada", (nose - 0.031, 0, 0.315), (0.056, 1.106, 0.153), carbon, 0.026)
    for z in [0.276, 0.316, 0.356]:
        box("Grelha", (nose - 0.064, 0, z), (0.017, 1.041, 0.017), black, 0.006)
    prism(
        "Spoiler",
        [
            (nose - 0.063, -0.681, 0.152),
            (nose - 0.063, 0.681, 0.152),
            (nose + 0.382, 0.91, 0.152),
            (nose + 0.53, 0.862, 0.152),
            (nose + 0.53, -0.862, 0.152),
            (nose + 0.382, -0.91, 0.152),
        ],
        (0, 0, 0.087),
        carbon,
        0.018,
    )
    box("Chassi", (-0.071, 0, 0.297), (4.362, 1.196, 0.234), carbon, 0.04)
    box("Traseira", (tail - 0.089, 0, 0.514), (0.191, 1.633, 0.507), paint, 0.061)
    box("Difusor", (tail - 0.129, 0, 0.219), (0.267, 1.69, 0.145), carbon, 0.037)
    box("Placa", (tail + 0.023, 0, 0.554), (0.034, 0.412, 0.152), black, 0.012)
    g.text_mesh(
        "Insignia",
        "VERTIGO",
        (tail + 0.044, 0, 0.554),
        (0, 1, 0),
        (0, 0, 1),
        0.067,
        white,
        0.13,
    )
    for j in range(5):
        x = nose + 0.58 + 0.071 * j
        pipe(
            "Respiro",
            [upper(x, q, 0.003) for q in series(-0.301, 0.301, 25)],
            0.023,
            carbon,
            8,
        )
    return [0, 3]


def build(key, groups):
    finishes(key)
    return (formula if key == "tsunami" else wedge)(groups)
