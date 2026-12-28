"""Brasa GT • original fastback. X runs from nose to tail. Z is height above the road."""

import itertools
from math import cos, exp, pi, sin, sqrt

import geometry as g
import wheels
from geometry import box, drum, grid, material, pipe, series, solid, text_mesh, turned

AXLES = [("F", -1.49, 0.358, 0.266), ("R", 1.443, 0.374, 0.294)]
FRONT, REAR = -2.426, 2.358


def finishes():
    global paint, deep, glass, black, carbon, chrome, steel, amber, ruby, lamp, ivory, leather
    paint = material("Brasa_Copper", (0.765, 0.103, 0.009), 0.48, 0.225, 0.62)
    deep = material("Brasa_Detail", (0.36, 0.036, 0.004), 0.48, 0.27, 0.38)
    carbon = material("GT_Graphite", (0.019, 0.022, 0.025), 0.52, 0.30, 0.23)
    black = material("GT_Shadow", (0.004, 0.005, 0.006), 0.1, 0.51)
    leather = material("GT_Leather", (0.034, 0.021, 0.015), 0.02, 0.52)
    chrome = material("GT_Chrome", (0.63, 0.67, 0.7), 0.96, 0.165, 0.14)
    steel = material("GT_Gunmetal", (0.11, 0.124, 0.13), 0.83, 0.255)
    glass = material("GT_Privacy", (0.012, 0.031, 0.042), 0.24, 0.145, 0.39)
    p = glass.node_tree.nodes.get("Principled BSDF").inputs
    p["Transmission Weight"].default_value = 0.47
    p["IOR"].default_value = 1.46
    amber = material("GT_Amber", (0.88, 0.16, 0.004), 0.35, 0.21, 0.6, (0.73, 0.105, 0.002))
    ruby = material("GT_Ruby", (0.39, 0.002, 0.004), 0.25, 0.21, 0.6, (0.34, 0.001, 0.002))
    lamp = material("GT_Projector", (0.52, 0.49, 0.397), 0.34, 0.15, 0.6, (2.8, 2.16, 1.49))
    ivory = material("GT_Ivory", (0.81, 0.755, 0.56), 0.18, 0.28)


def bump(x, centre, breadth):
    return exp(-(((x - centre) / breadth) ** 2))


def width(x):
    return (
        0.939
        + 0.055 * bump(x, -1.46, 0.585)
        + 0.075 * bump(x, 1.454, 0.675)
        - 0.036 * bump(x, -2.51, 0.22)
        - 0.026 * bump(x, 2.51, 0.28)
    )


def shoulder(x):
    return (
        0.856
        + 0.069 * bump(x, -1.4, 0.677)
        + 0.126 * bump(x, 1.68, 0.87)
        - 0.035 * bump(x, -2.54, 0.25)
        + 0.057 * bump(x, 2.46, 0.25)
    )


def deck(x, y):
    u = abs(y) / width(x)
    return (
        shoulder(x)
        + (0.037 - 0.046 * bump(x, -1.42, 0.91)) * (1 - u * u)
        - 0.024 * u**4
        + 0.016 * bump(u, 0.79, 0.126)
        + 0.009 * bump(u, 0.76, 0.032)
    )


def sidepoint(x, z, s, d=0):
    delta = shoulder(x) - z
    swell = sum(0.029 * bump(abs(x - c), 0.352, 0.24) * bump(delta, 0.27, 0.33) for _, c, _, _ in AXLES)
    w = width(x) + swell + 0.018 * bump(delta, 0.159, 0.052) - 0.018 * bump(delta, 0.348, 0.122)
    w -= 0.12 * max(0, delta - 0.42) + 0.049 * max(0, (0.323 - z) * 6) ** 2
    return (x, s * (w + d), z)


def arch(x):
    for _, c, r, _ in AXLES:
        d = abs(x - c)
        a = r + 0.048
        if d < a:
            return r + sqrt(a * a - d * d)
        if d < a + 0.028:
            return r - (d - a) / 0.028 * (r - 0.195)
    return 0.195 + max(0, -x - 1.95) * 0.14 + max(0, x - 1.91) * 0.195


def shell():
    xs = series(FRONT, REAR, 74)
    for _, c, r, _ in AXLES:
        xs += [c + (r + 0.048) * cos(t) for t in series(0, pi, 32)]
        for s in (-1, 1):
            xs += [c + s * (r + 0.076), c + s * (r + 0.058)]
    xs = sorted({round(x, 6) for x in xs})
    # Central deck and two rounded shoulders share their outermost edge.
    ys = sorted(
        set(series(-0.91, 0.91, 26) + [s * v for s in (-1, 1) for v in (0.728, 0.758, 0.778, 0.814, 0.87)])
    )
    grid(
        "Capo e cintura", [[(x, t * width(x), deck(x, t * width(x))) for t in ys] for x in xs], paint, True
    )
    for s in [-1, 1]:
        rows, rolls = [], []
        for x in xs:
            hi, low, w = shoulder(x), arch(x), width(x)
            profile = [
                (x, s * abs(y), deck(x, y) - offset)
                for y, offset in [(w * 0.91, 0), (w * 0.951, 0.006), (w * 0.983, 0.019)]
            ]
            profile += [sidepoint(x, hi - 0.063, s, -0.006), sidepoint(x, hi - 0.088, s)]
            profile += [sidepoint(x, z, s) for z in series(hi - 0.095, low, 10)]
            rows.append(profile)
            p = sidepoint(x, low, s)
            rolls.append([p, (x, p[1] - 0.009 * s, low + 0.003), (x, p[1] - 0.055 * s, low + 0.009)])
        grid("Painel lateral", rows, paint, s > 0)
        grid("Dobra do painel", rolls, deep, s > 0)
        for _, c, r, _ in AXLES:
            line, dark, lip = [], [], []
            a = r + 0.048
            path = [(c - a - 0.028, 0.195, -1, 0)]
            path += [(c + a * cos(t), r + a * sin(t), cos(t), sin(t)) for t in series(pi, 0, 56)]
            path.append((c + a + 0.028, 0.195, 1, 0))
            for x, z, dx, dz in path:
                line.append(sidepoint(x, z, s, 0.002))
                dark.append([(x, s * y, z + 0.012) for y in (0.57, abs(sidepoint(x, z, s)[1]) - 0.043)])
                lip.append(
                    [
                        sidepoint(x + dx * k, z + dz * k, s, d)
                        for k, d in [
                            (0, 0.003),
                            (0.008, 0.009),
                            (0.017, 0.007),
                            (0.034, 0.0005),
                            (0.043, -0.002),
                        ]
                    ]
                )
            grid("Alargador", lip, paint, s < 0)
            grid("Caixa de roda", dark, black, s < 0)
            pipe("Borda do arco", line, 0.006, carbon)
        # Door shut line, side marker, black sill and trim running into the rear arch.
        boundary = [
            (-0.814, 0.797),
            (-0.89, 0.682),
            (-0.909, 0.38),
            (-0.84, 0.275),
            (-0.766, 0.246),
            (0.642, 0.246),
            (0.748, 0.271),
            (0.787, 0.352),
            (0.787, 0.658),
            (0.762, 0.835),
        ]
        seam = []
        for (x, z), (xx, zz) in itertools.pairwise(boundary):
            seam.extend(
                [sidepoint(x + (xx - x) * t, z + (zz - z) * t, s, 0.002) for t in series(0, 1, 11)[:-1]]
            )
        pipe("Porta", seam, 0.0036, black)
        for z, h in [(0.29, 0.047), (0.351, 0.009)]:
            grid(
                "Faixa lateral",
                [[sidepoint(x, j, s, 0.003) for j in (z, z + h)] for x in series(-1.043, 0.995, 60)],
                carbon,
                s > 0,
            )
        box("Soleira", (-0.025, s * 0.888, 0.19), (2.042, 0.097, 0.076), carbon, 0.02)
        box("Cromado lateral", (-0.025, s * 0.937, 0.193), (2.027, 0.012, 0.018), chrome, 0.005)
        box("Puxador", (0.557, s * 0.978, 0.746), (0.182, 0.036, 0.028), chrome, 0.012)
        box("Cava", (0.557, s * 0.965, 0.732), (0.153, 0.023, 0.06), black, 0.011)
        for x, z, lens in [(-2.143, 0.547, amber), (2.13, 0.626, ruby)]:
            y = sidepoint(x, z, s)[1]
            box("Refletor", (x, y, z), (0.147, 0.025, 0.049), carbon, 0.011)
            box("Refletor", (x, y + s * 0.015, z), (0.121, 0.014, 0.029), lens, 0.006)
        for i in range(3):
            x = -0.997 + i * 0.048
            box(
                "Respiro",
                (x, sidepoint(x, 0.565, s, 0.006)[1], 0.565),
                (0.026, 0.022, 0.124),
                carbon,
                0.009,
                (0, -0.18, 0),
            )
        text_mesh("Tipo", "B R A S A", (-0.56, s * 0.978, 0.72), (-s, 0, 0), (0, 0, 1), 0.052, chrome, 0.18)
    box("Chassi", (0, 0, 0.341), (4.48, 1.326, 0.304), black, 0.05)
    box("Longarinas", (-0.03, 0, 0.474), (1.972, 1.80, 0.528), black, 0.033)
    for x in (-2.15, 2.13):
        box("Anteparo", (x, 0, 0.53), (0.397, 1.81, 0.48), black, 0.058)
    drum("Bocal", (1.995, -0.981, 0.816), 0.081, 0.036, chrome, (0, -1, 0), 48, 0.004)
    drum("Tampa", (1.995, -1.002, 0.816), 0.068, 0.009, carbon, (0, -1, 0), 48, 0.004)
    box("Trava", (1.995, -1.011, 0.816), (0.108, 0.012, 0.018), chrome, 0.005)


def hood():
    def point(x, y, d=0):
        k = max(0, min(1, (x + 2.317) / 0.562))
        rise = k * k * (3 - 2 * k) * (0.062 + 0.009 * bump(x, -1.6, 0.27))
        f = max(0, min(1, (0.473 - abs(y)) / 0.104))
        return (x, y, deck(x, y) + 0.003 + d + rise * f * f * (3 - 2 * f))

    xs = series(-2.336, -0.845, 38)
    grid("Power dome", [[point(x, y) for y in series(-0.478, 0.478, 44)] for x in xs], paint, True)
    for s in (-1, 1):
        for u, v in [(0.028, 0.282), (0.3, 0.316)]:
            grid(
                "Faixa do capo",
                [[point(x, s * y, 0.0017) for y in (u, (u + v) / 2, v)] for x in xs],
                carbon,
                s > 0,
            )
        pipe("Fresta", [(x, s * 0.695, deck(x, 0.695) + 0.001) for x in xs], 0.0031, black)
        # Raised induction slot, with recessed fins.
        for i in range(6):
            x = -1.423 + i * 0.048
            row = [point(x, s * y, 0.007) for y in series(0.071, 0.254, 9)]
            pipe("Respiro", row, 0.013, black, 8)
            pipe("Aleta", [(xx + 0.009, y, z + 0.007) for xx, y, z in row], 0.008, steel)
    for x in (xs[0], xs[-1]):
        pipe("Fresta", [point(x, y) for y in series(-0.696, 0.696, 48)], 0.003, black)


def cabin():
    def rail(t):
        return 0.854 - 0.15 * t + 0.02 * sin(pi * t)

    def ends(t):
        return -0.794 + 0.733 * t - 0.045 * sin(pi * t), 1.961 - 0.985 * t + 0.025 * sin(pi * t)

    def height(x, t):
        return (
            (deck(x, 0.851) - 0.018) * (1 - t)
            + t * (1.327 - 0.044 * (x - 0.442) ** 2)
            + 0.019 * sin(pi * t)
        )

    def screen(t, u, rear):
        x = ends(t)[int(rear)]
        x += (1 if rear else -1) * (0.088 - 0.047 * t) * (1 - u * u)
        return (x, rail(t) * u, height(x, t) + (0.048 - 0.013 * t) * (1 - u * u))

    def window(t, f, s, d=0):
        a, b = ends(t)
        x = a + (b - a) * f
        return (x, s * (rail(t) + d), height(x, t))

    for back in (False, True):
        for lo, hi, u, span, mat in [
            (0, 0.105, -1, 1, paint),
            (0.951, 1, -1, 1, paint),
            (0.105, 0.951, -1, -0.933, paint),
            (0.105, 0.951, 0.933, 1, paint),
            (0.105, 0.951, -0.933, 0.933, glass),
        ]:
            grid(
                "Vigia" if back else "Para-brisa",
                [
                    [screen(t, f, back) for f in series(u, span, 24 if abs(span - u) > 1 else 3)]
                    for t in series(lo, hi, 10 if hi - lo > 0.2 else 3)
                ],
                mat,
                not back,
            )
        border = [screen(0.105, u, back) for u in series(-0.933, 0.933, 24)[:-1]]
        border += [screen(t, 0.933, back) for t in series(0.105, 0.951, 12)[:-1]]
        border += [screen(0.951, u, back) for u in series(0.933, -0.933, 24)[:-1]]
        border += [screen(t, -0.933, back) for t in series(0.951, 0.105, 12)[:-1]]
        pipe("Borracha", border, 0.014, black, 8, True)
        pipe(
            "Friso",
            [(x + (0.009 if back else -0.009), y, z + 0.009) for x, y, z in border],
            0.005,
            chrome,
            6,
            True,
        )
        if not back:
            for j in (-0.79, -0.01):
                pipe(
                    "Limpador",
                    [
                        (x - 0.012, y, z + 0.016)
                        for x, y, z in [
                            screen(0.144 + 0.076 * (u - j), u, False) for u in series(j, j + 0.692, 14)
                        ]
                    ],
                    0.009,
                    carbon,
                )
    grid(
        "Teto",
        [
            [
                tuple(
                    a + (b - a) * f + (sin(f * pi) * 0.025 if k == 2 else 0)
                    for k, (a, b) in enumerate(zip(screen(1, u, False), screen(1, u, True)))
                )
                for u in series(-1, 1, 24)
            ]
            for f in series(0, 1, 16)
        ],
        paint,
        True,
    )
    for s in (-1, 1):
        for lo, hi, u, v, mat in [
            (0, 0.135, 0, 1, paint),
            (0.945, 1, 0, 1, paint),
            (0.135, 0.945, 0, 0.048, paint),
            (0.135, 0.945, 0.828, 1, paint),
            (0.135, 0.945, 0.048, 0.828, glass),
        ]:
            grid(
                "Coluna" if mat == paint else "Vidro lateral",
                [
                    [window(t, f, s) for f in series(u, v, 22 if v - u > 0.4 else 6)]
                    for t in series(lo, hi, 12 if hi - lo > 0.2 else 2)
                ],
                mat,
                s > 0,
            )
        trim = [window(0.135, f, s, 0.002) for f in series(0.048, 0.828, 36)[:-1]]
        trim += [window(t, 0.828, s, 0.002) for t in series(0.135, 0.945, 14)[:-1]]
        trim += [window(0.945, f, s, 0.002) for f in series(0.828, 0.048, 30)[:-1]]
        trim += [window(t, 0.048, s, 0.002) for t in series(0.945, 0.135, 14)[:-1]]
        pipe("Vedacao", trim, 0.016, black, 8, True)
        pipe("Moldura", [(x, y + 0.014 * s, z) for x, y, z in trim], 0.0055, chrome, 6, True)
        for x, r, mat in [(0.68, 0.013, carbon), (0.705, 0.005, chrome)]:
            pipe("Quebra vento", [(x, s * rail(t), height(x, t)) for t in series(0.135, 0.945, 14)], r, mat)
        pipe("Calha", [window(1, f, s) for f in series(0, 1, 36)], 0.012, paint)
        pipe(
            "Haste",
            [(-0.548, 0.863 * s, 0.87), (-0.521, s * 0.985, 0.969), (-0.492, 1.042 * s, 1.006)],
            0.022,
            steel,
            10,
        )
        box("Espelho", (-0.498, s * 1.035, 1.003), (0.126, 0.2, 0.098), paint, 0.046, (0, 0, s * 0.21), 5)
        box("Espelho", (-0.439, s * 1.048, 1.002), (0.017, 0.169, 0.072), carbon, 0.008, (0, 0, s * 0.21))
        box("Vidro", (-0.431, s * 1.05, 1.002), (0.012, 0.15, 0.058), chrome, 0.005, (0, 0, s * 0.21))
        box("Banco", (0.465, s * 0.415, 1.007), (0.13, 0.438, 0.299), leather, 0.06, (0, 0.27, 0))
        box("Encosto", (0.536, s * 0.415, 1.188), (0.131, 0.257, 0.141), black, 0.052, (0, 0.155, 0))
    box("Painel", (-0.573, 0, 0.917), (0.258, 1.455, 0.085), carbon, 0.042)
    pipe(
        "Volante",
        [
            (-0.253 + 0.061 * cos(t), -0.419 + 0.178 * sin(t), 1.017 + 0.166 * cos(t))
            for t in series(0, 2 * pi, 40)[:-1]
        ],
        0.017,
        leather,
        8,
        True,
    )


def nose():
    axis = (-1, 0, 0)
    # Wrap the painted lip around the lamp buckets and the inset radiator.
    for x, is_front in [(FRONT, True), (REAR, False)]:
        w = width(x)
        sign = -1 if is_front else 1

        def row(t, x=x, w=w, sign=sign, is_front=is_front):
            y = t * w
            z = deck(x, min(0.91, abs(t)) * w)
            return [
                (x, y, z),
                (x + 0.017 * sign, y, z - 0.012),
                (x + 0.019 * sign, y, z - 0.045),
                (x + 0.013 * sign, y, z - 0.068),
                (x - 0.013 * sign, y, z - 0.089),
                (x - 0.043 * sign, y, z - 0.091),
                (x - 0.043 * sign, y, 0.353),
                (x - 0.013 * sign, y, 0.281 if is_front else 0.292),
            ]

        grid("Saia", [row(t) for t in series(-1, 1, 64)], paint, is_front)
    box("Radiador", (-2.406, 0, 0.608), (0.084, 1.833, 0.321), black, 0.041)
    box("Grade central", (-2.456, 0, 0.617), (0.038, 0.975, 0.286), steel, 0.018)
    box("Recesso", (-2.48, 0, 0.617), (0.024, 0.934, 0.251), black, 0.011)
    for z in series(0.514, 0.721, 9):
        box("Lamina", (-2.495, 0, z), (0.015, 0.914, 0.008), steel, 0.002, segments=1)
    for y in series(-0.439, 0.439, 22):
        box("Colmeia", (-2.492, y, 0.617), (0.01, 0.007, 0.227), carbon)
    box("Divisor", (-2.508, 0, 0.615), (0.017, 0.032, 0.266), chrome, 0.006)
    box("Cresta", (-2.518, 0, 0.622), (0.023, 0.163, 0.087), carbon, 0.011)
    text_mesh("Emblema", "GT", (-2.531, 0, 0.623), (0, -1, 0), (0, 0, 1), 0.081, ivory, 0.24)
    for s in (-1, 1):
        solid(
            "Defletor lateral",
            [
                (x, s * y, z)
                for x, y, z in [
                    (-2.491, 0.894, 0.163),
                    (-2.404, 0.902, 0.309),
                    (-1.945, 0.931, 0.253),
                    (-1.95, 0.926, 0.195),
                ]
            ],
            [
                (x, s * y, z)
                for x, y, z in [
                    (-2.491, 0.787, 0.163),
                    (-2.404, 0.787, 0.309),
                    (-1.945, 0.787, 0.253),
                    (-1.95, 0.787, 0.195),
                ]
            ],
            carbon,
            0.01,
        )
        box("Pestana", (-2.446, s * 0.679, 0.618), (0.057, 0.422, 0.262), carbon, 0.026)
        box("Borda", (-2.432, s * 0.898, 0.599), (0.083, 0.062, 0.327), paint, 0.022)
        for y, r in [(0.577, 0.092), (0.783, 0.098)]:
            origin = (-2.45, y * s, 0.625)
            turned(
                "Luneta",
                origin,
                [
                    (0, r + 0.012),
                    (0.034, r + 0.01),
                    (0.045, r + 0.005),
                    (0.045, r - 0.002),
                    (0.04, r - 0.008),
                    (0.023, r - 0.011),
                    (0, r - 0.011),
                ],
                chrome,
                axis,
            )
            drum("Farol", (-2.475, y * s, 0.625), r - 0.004, 0.015, steel, axis, 48)
            turned(
                "Refletor",
                origin,
                [
                    (0.035, r * 0.87),
                    (0.04, r * 0.8),
                    (0.039, r * 0.76),
                    (0.032, r * 0.66),
                    (0.03, r * 0.47),
                    (0.037, r * 0.39),
                ],
                lamp,
                axis,
            )
            drum("Projetor", (-2.49, y * s, 0.625), r * 0.38, 0.018, lamp, axis, 40, 0.008)
            for i in range(-4, 5):
                z = 0.625 + i * r * 0.17
                h = sqrt((r * 0.839) ** 2 - (z - 0.625) ** 2)
                box("Lente", (-2.493, y * s, z), (0.003, 2 * h, 0.0023), chrome)
        box("Seta", (-2.45, s * 0.738, 0.342), (0.059, 0.257, 0.085), carbon, 0.019)
        box("Lanterna", (-2.482, s * 0.738, 0.342), (0.021, 0.222, 0.048), amber, 0.01)
        for i in range(9):
            box("Difusor", (-2.494, s * 0.738 + (i - 4) * 0.022, 0.342), (0.005, 0.004, 0.046), deep)
        box("Batente", (-2.503, s * 0.469, 0.453), (0.092, 0.063, 0.148), carbon, 0.02)
    box("Para-choque", (-2.451, 0, 0.453), (0.142, 1.937, 0.091), chrome, 0.038, segments=5)
    box("Faixa", (-2.517, 0, 0.448), (0.016, 1.851, 0.021), carbon, 0.006)
    box("Saia", (-2.405, 0, 0.331), (0.142, 1.822, 0.166), paint, 0.039)
    box("Entrada", (-2.476, 0, 0.326), (0.036, 1.113, 0.117), carbon, 0.016)
    for j in range(3):
        box("Fenda", (-2.495, 0, 0.298 + 0.027 * j), (0.012, 1.052, 0.015), black, 0.004)
    solid(
        "Spoiler",
        [(-2.538, -0.922, 0.155), (-2.538, 0.922, 0.155), (-2.282, 0.938, 0.155), (-2.282, -0.938, 0.155)],
        [(-2.483, -0.872, 0.271), (-2.483, 0.872, 0.271), (-2.283, 0.907, 0.271), (-2.283, -0.907, 0.271)],
        carbon,
        0.018,
    )
    box("Lamina", (-2.505, 0, 0.146), (0.162, 1.914, 0.026), carbon, 0.012)


def tail():
    box("Lanternas", (2.358, 0, 0.716), (0.097, 1.846, 0.292), carbon, 0.044)
    box("Painel traseiro", (2.411, 0, 0.727), (0.022, 1.763, 0.233), black, 0.01)
    for s in [-1, 1]:
        for i in range(3):
            y = s * (0.428 + i * 0.169)
            box("Moldura", (2.425, y, 0.731), (0.042, 0.153, 0.171), chrome, 0.017)
            box("Lanterna", (2.444, y, 0.731), (0.039, 0.136, 0.155), ruby, 0.017)
            for z in series(0.671, 0.791, 5):
                box("Lente", (2.464, y, z), (0.005, 0.107, 0.005), deep)
        for i in range(2):
            pos = (2.297, s * (0.647 + 0.124 * i), 0.205)
            turned(
                "Ponteira",
                pos,
                [(-0.147, 0.052), (0.113, 0.058), (0.131, 0.057), (0.135, 0.051), (0.117, 0.047)],
                chrome,
                (1, 0, 0),
                36,
            )
            turned("Escapamento", pos, [(0.117, 0.047), (-0.108, 0.047)], black, (1, 0, 0), 32)
            drum("Interno", pos, 0.048, 0.021, black, (1, 0, 0), 24)
        box("Batente", (2.416, s * 0.555, 0.491), (0.103, 0.062, 0.178), carbon, 0.022)
        for u, v in [(0.028, 0.282), (0.3, 0.316)]:
            grid(
                "Faixa traseira",
                [[(x, s * y, deck(x, y) + 0.002) for y in (u, v)] for x in series(1.911, 2.336, 21)],
                carbon,
                s > 0,
            )
    box("Saia traseira", (2.301, 0, 0.372), (0.179, 1.851, 0.185), paint, 0.036)
    box("Para-choque traseiro", (2.37, 0, 0.5), (0.163, 1.934, 0.104), chrome, 0.04)
    box("Borracha", (2.451, 0, 0.501), (0.013, 1.789, 0.022), carbon, 0.006)
    box("Placa", (2.425, 0, 0.708), (0.028, 0.41, 0.189), chrome, 0.013)
    box("Placa", (2.44, 0, 0.708), (0.019, 0.392, 0.171), carbon, 0.009)
    text_mesh("Matricula", "SS  1972", (2.452, 0, 0.704), (0, 1, 0), (0, 0, 1), 0.083, ivory)
    text_mesh("Insignia", "B R A S A", (2.381, 0, 0.914), (0, 1, 0), (0, 0, 1), 0.065, chrome, 0.12)
    box("Aerofolio", (2.296, 0, 1.002), (0.185, 1.814, 0.052), carbon, 0.024, (0, -0.229, 0))


def build():
    finishes()
    for group, assemble in [
        ("Carroceria", shell),
        ("Capo", hood),
        ("Cabine", cabin),
        ("Dianteira", nose),
        ("Traseira", tail),
    ]:
        g.owner = g.link(group, None)
        g.owner.empty_display_size = 0.035
        assemble()
        g.owner = None
    wheels.build(AXLES, black, chrome, carbon, paint)
