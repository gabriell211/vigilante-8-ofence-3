"""Four freestanding, metre-scale course landmarks. The front faces negative Y."""

import itertools
from math import cos, degrees, pi, radians, sin
from random import Random


def _post(s, x, y, bottom, top, radius, mat, n=12, end=None):
    s.pipe((x, y, bottom), (x, y, top), radius, mat, n=n, top=end)


def _circle(x, y, z, r, count):
    return [(x + r * cos(i * 2 * pi / count), y + r * sin(i * 2 * pi / count), z) for i in range(count)]


def _rim(s, x, y, z, r, width, mat, count=16):
    ring = _circle(x, y, z, r, count)
    for i, v in enumerate(ring):
        s.beam(ring[i - 1], v, width, mat)


def _walkrail(s, a, b, sections, mat="yellow", height=1.15, first_post=True):
    x, y, z = a
    dx, dy, dz = (b[i] - a[i] for i in range(3))
    for i in range(0 if first_post else 1, sections + 1):
        t = i / sections
        p = x + t * dx, y + t * dy, z + t * dz
        s.beam(p, (p[0], p[1], p[2] + height), 0.115, mat)
    for h in (0.48 * height, height):
        s.beam((x, y, z + h), (b[0], b[1], b[2] + h), 0.11, mat)


def _cable(s, a, b, sag, width=0.11, mat="black", count=8):
    last = a
    for i in range(1, count + 1):
        t = i / count
        v = tuple(a[j] + t * (b[j] - a[j]) for j in range(3))
        pos = (v[0], v[1], v[2] - 4 * sag * t * (1 - t))
        s.beam(last, pos, width, mat)
        last = pos


def _ladder(s, x, y, lo, hi, mat="yellow", gap=0.52):
    for side in (-0.55, 0.55):
        s.box((x + side, y, (lo + hi) / 2), (0.14, 0.17, hi - lo), mat)
    for i in range(1, int((hi - lo) / gap) + 1):
        s.box((x, y, lo + gap * i), (1.15, 0.13, 0.1), mat)


def _tower(s, x, y, levels, legs, braces, width=0.55):
    """Tapered trestle. Each level gives height and X/Y half-spans."""
    last = None
    for z, a, b in levels:
        ring = [(x + u * a, y + v * b, z) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if last is not None:
            for i, p in enumerate(ring):
                s.beam(last[i], p, width, legs)
                s.beam(last[i - 1], p, width * 0.51, braces)
                s.beam(last[i], ring[i - 1], width * 0.51, braces)
                s.beam(ring[i - 1], p, width * 0.82, legs)
        last = ring


def _panes(s, x, y, z, w, d, h, count, frame="silver", glass="glass"):
    """Ribbon windows with separate mullions and a projecting sill."""
    s.box((x, y, z), (w, d, h), glass)
    for j in range(count + 1):
        s.box((x + w * (j / count - 0.5), y, z), (0.18, d + 0.12, h), frame)
    for side in (-1, 1):
        s.box((x, y, z + side * h / 2), (w + 0.46, d + 0.28, 0.18), frame)


def _gable(s, x, y, z, w, d, rise, roof, wall, trim):
    """Closed gable prism, ridge parallel to Y."""
    left, right = x - w / 2, x + w / 2
    front, back = y - d / 2, y + d / 2
    a, b, c = (left, front, z), (right, front, z), (x, front, z + rise)
    e, f, g = (left, back, z), (right, back, z), (x, back, z + rise)
    s.face([a, b, c], wall)
    s.face([e, g, f], wall)
    s.face([a, c, g, e], roof)
    s.face([c, b, f, g], roof)
    s.face([b, a, e, f], wall)
    for v, u in ((a, c), (b, c), (a, e), (b, f), (e, g), (f, g), (c, g)):
        s.beam(v, u, 0.34, trim)


def _beacon(s, x, y, z):
    _post(s, x, y, z, z + 0.56, 0.38, "dark", 8)
    _post(s, x, y, z + 0.56, z + 1.24, 0.32, "hot", 8)
    _post(s, x, y, z + 1.24, z + 1.37, 0.36, "silver", 8)


def _tank(s, x, y, radius, high):
    r = radius
    _post(s, x, y, 0, 1.1, r + 0.8, "concrete", 28)
    _post(s, x, y, 1.1, high, r, "ivory", 28)
    for z in (1.2, high * 0.34, high * 0.63, high - 0.2):
        _post(s, x, y, z, z + 0.23, r + 0.12, "silver", 28)
    for z, h, mat in ((high - 4, 1.7, "orange"), (high - 1.96, 0.35, "red")):
        _post(s, x, y, z, z + h, r + 0.07, mat, 28)
    _post(s, x, y, high, high + 1.35, r + 0.22, "snow", 28, 1.6)
    _post(s, x, y, high + 1.35, high + 2, 1.6, "steel")
    _post(s, x, y, high + 2, high + 2.3, 1.68, "snow")
    for p in _circle(x, y, high + 0.03, r, 16):
        s.box((p[0], p[1], high + 0.66), (0.13, 0.13, 1.4), "yellow")
    _rim(s, x, y, high + 1.36, r, 0.14, "yellow")
    _ladder(s, x, y - r - 0.38, 0.8, high + 1.36, "dark")
    for z in (2.5, high / 2, high - 2):
        s.box((x, y - r - 0.19, z), (1.46, 0.56, 0.19), "steel")
    for side in (-1, 1):
        _post(s, x + side * 2.1, y - r, 0.42, high * 0.46, 0.34, "steel")
        s.pipe((x + side * 2.1, y - r, high * 0.46), (x + side * 2.1, y - r + 1, high * 0.46), 0.36, "steel")


def _pipeline(s):
    _tank(s, -38, 9, 10.3, 20)
    _tank(s, -17, 21, 8.5, 26)
    # Pump house with two roll-up bays and an offset glazed dispatch room.
    s.box((1, 4, 1.1), (30, 22, 2.2), "concrete")
    s.box((1, 4, 8), (29, 21, 12), "blue")
    for x in (-9, 0, 9):
        s.box((x, -6.65, 6.12), (7.2, 0.45, 8.12), "ivory")
        s.box((x, -6.92, 6.02), (6.6, 0.22, 7.63), "steel")
        for j in range(6):
            s.box((x, -7.08, 3.04 + j * 1.12), (6.58, 0.16, 0.15), "silver")
        s.box((x, -7.1, 10.82), (3.4, 0.32, 0.27), "light")
    for z, h, mat in ((12, 1, "orange"), (13.62, 0.85, "dark"), (14.45, 0.83, "snow")):
        s.box((1, 4, z), (30.3, 22, h), mat)
    s.box((4, 5, 17.1), (19, 13, 5.5), "ivory")
    _panes(s, 4, -1.6, 17.55, 18.5, 0.38, 2.7, 7, "dark")
    for x in (-5.55, 13.55):
        s.box((x, 5, 17.55), (0.3, 12.6, 2.72), "glass")
        for j in range(5):
            s.box((x, j * 3.1 - 1.2, 17.55), (0.47, 0.18, 2.77), "dark")
    s.box((4, 5, 19.85), (20.1, 14.1, 0.48), "red")
    s.box((4, 5, 20.43), (20.3, 14.3, 0.78), "snow")
    for x in (-9, -6):
        _post(s, x, 8, 14.5, 18.8, 0.72, "steel")
        _post(s, x, 8, 18.8, 19.13, 1, "snow")
    _walkrail(s, (-13, -6.5, 14.8), (15, -6.5, 14.8), 10)
    _ladder(s, 14, -7.32, 0.4, 16.1)
    # Derrick, lifting block, access platforms and elevated flare pipe.
    stages = [(1, 7.7, 6.4), (10, 6.4, 5.5), (19, 5, 4.5), (28, 3.9, 3.4), (36, 2.9, 2.6), (43, 2.1, 2)]
    _tower(s, 28, 4, stages, "red", "ivory", 0.78)
    for side in (-1, 1):
        for end in (-1, 1):
            s.box((28 + side * 7.7, 4 + end * 6.4, 0.72), (3.1, 3.1, 1.44), "concrete")
        _post(s, 28 + side * 0.78, 4, 1, 43, 0.54, "steel")
    for z, a, b in stages[1::2]:
        s.box((28, 4, z), (2 * a + 2.8, 2 * b + 2.8, 0.55), "dark")
        _walkrail(s, (27 - a, 3 - b, z + 0.25), (29 + a, 3 - b, z + 0.25), 5)
    s.box((28, 4, 44.6), (4.2, 4.1, 3), "orange")
    s.box((28, 4, 46.3), (4.8, 4.6, 0.5), "snow")
    _beacon(s, 28, 4, 46.5)
    _ladder(s, 28, 1.3, 1, 43, "yellow", 0.68)
    for x, h in ((42, 34), (48, 28)):
        _post(s, x, 14, 0, 6, 2.45, "concrete")
        _post(s, x, 14, 6, h, 1.45, "silver")
        for z in (h - 9, h - 4):
            _post(s, x, 14, z, z + 2.3, 1.5, "red")
        _post(s, x, 14, h, h + 0.55, 1.61, "dark")
        _post(s, x, 14, h + 0.55, h + 0.8, 1.28, "amber")
        _cable(s, (x, 14, h - 6), (x + 6, 23, 0.4), 0.7)
    # Twin insulated lines, pressure couplings and concrete saddles on a dogleg.
    line = [(-56, -12), (-42, -12), (-30, -20), (12, -20), (26, -12), (56, -12)]
    for off, z, rad, color in ((0, 7.5, 1.56, "silver"), (3.25, 6.9, 0.96, "steel")):
        for (x, y), (u, v) in itertools.pairwise(line):
            s.pipe((x, y + off, z), (u, v + off, z), rad, color, n=16)
            if x != -56:
                s.ball((x, y + off, z), (rad * 1.08,) * 3, color, n=10)
    for x, y in (
        (-51, -12),
        (-41, -12.7),
        (-29, -20),
        (-16, -20),
        (-3, -20),
        (10, -20),
        (27, -12),
        (39, -12),
        (51, -12),
    ):
        s.box((x, y + 1.65, 0.79), (4.2, 8, 1.58), "concrete")
        for yy in (y, y + 3.25):
            s.box((x, yy, 3.42), (1.18, 1.18, 3.92), "dark")
        s.box((x, y + 1.6, 5.57), (2, 7, 0.8), "orange")
        s.box((x, y - 1.98, 5.6), (1.38, 0.24, 0.34), "amber")
        for off, z, r in ((0, 7.5, 1.68), (3.25, 6.9, 1.05)):
            s.pipe((x - 0.41, y + off, z), (x + 0.41, y + off, z), r, "orange")
            for xx in (x - 0.5, x + 0.5):
                s.pipe((xx - 0.08, y + off, z), (xx + 0.08, y + off, z), r + 0.07, "dark")
        s.ball((x, y + 1.6, 0.42), (3.4, 4.9, 0.42), "snow", n=8)
    for x, y, z in ((-38, -12, 7.5), (-7, -20, 7.5), (7, -20, 7.5), (28, -12, 7.5)):
        s.pipe((x, y, z), (x, 2, z), 0.78, "silver")
        _post(s, x, y, z, z + 2.15, 0.46, "orange")
        _post(s, x, y, z + 2, z + 2.28, 1, "red")
    last_x = None
    for x in (-51, -25, 13, 48):
        _post(s, x, 35, 0, 21, 0.32, "steel", 8)
        s.box((x, 35, 20.4), (0.4, 6, 0.44), "dark")
        for dy in (-2.6, 0, 2.6):
            _post(s, x, 35 + dy, 20.6, 21.5, 0.26, "ivory", 8)
            if last_x is not None:
                _cable(s, (last_x, 35 + dy, 21.46), (x, 35 + dy, 21.46), 3.3)
        last_x = x
    for x in (-13.58, 15.58):
        for y in (-3, 4, 11):
            s.box((x, y, 8.3), (0.28, 5.7, 4.8), "dark")
            for i in range(8):
                s.box((x, y, 6.35 + 0.56 * i), (0.54, 5.4, 0.3), "silver")
    for x, y in ((-42, -2), (-25, 17), (-48, 21), (17, 12), (43, 7), (47, 20)):
        s.ball((x, y, 0.68), (6.7, 5.9, 0.68), "snow", n=12)


def _wharf(s, x, y, w, d, along=False):
    # Leave a dark seam between individual planks.
    s.box((x, y, 2.83), (w, d, 0.55), "dark")
    n = int((d if along else w) / 0.86)
    for i in range(n):
        t = (i + 0.5) / n - 0.5
        pos = (x, y + t * d, 3.19) if along else (x + t * w, y, 3.19)
        size = (w, d / n - 0.04, 0.21) if along else (w / n - 0.04, d, 0.21)
        s.box(pos, size, "wood" if i % 9 else "rust")
    for side in (-1, 1):
        for i in range(int(n / 7) + 1):
            t = i / int(n / 7) - 0.5
            px, py = (x + side * w / 2, y + t * d) if along else (x + t * w, y + side * d / 2)
            _post(s, px, py, 0, 4.12, 0.38, "wood", 7)
            _post(s, px, py, 3.77, 3.98, 0.4, "dark", 7)


def _lantern(s, x, y, z, mat):
    s.box((x, y, z + 0.45), (0.6, 0.6, 0.9), mat)
    for t in (0, 0.92):
        s.box((x, y, z + t), (0.84, 0.84, 0.18), "black")
    for dx in (-0.3, 0.3):
        s.box((x + dx, y - 0.3, z + 0.43), (0.08, 0.08, 0.93), "dark")


def _bayou(s):
    rng = Random(681)
    _wharf(s, 0, -15, 89, 8)
    _wharf(s, 0, -32, 8, 26, True)
    _wharf(s, 0, 4, 31, 30, True)
    _wharf(s, -33, -2, 20, 18, True)
    _wharf(s, 33, -1, 17, 20, True)
    # Double gallery with louvred shutters, boarded windows and a steep loft.
    s.box((0, 5, 10.3), (25, 21, 14), "wood")
    for i in range(19):
        s.box((0, 5, 3.75 + i * 0.73), (25.12, 21.12, 0.095), "rust")
    for z in (3.3, 10.2):
        for side in (-1, 1):
            s.box((side * 14, 4, z + 0.21), (3, 29, 0.4), "wood")
            for j in range(5):
                s.box((side * 14.9, 16 - j * 5, z + 3.5), (0.38, 0.38, 7), "ivory")
                s.box((side * 12.56, 12 - j * 3.8, z + 3.43), (0.24, 1.92, 3.64), "glass")
            _walkrail(
                s, (side * 14.9, -9.3, z + 0.4), (side * 14.9, 16, z + 0.4), 12, "wood", first_post=False
            )
            _walkrail(s, (side * 2.6, -9.3, z + 0.4), (side * 14.9, -9.3, z + 0.4), 10, "ivory")
        s.box((0, -7.6, z + 0.21), (31, 5.5, 0.4), "wood")
        s.box((0, -10.38, z + 0.18), (31, 0.2, 0.45), "ivory")
        for x in (-15, -10, -5, -2.6, 2.6, 5, 10, 15):
            s.box((x, -9.3, z + 3.55), (0.42, 0.42, 7.1), "ivory")
            for side in (-1, 1):
                s.beam((x, -9.3, z + 5.1), (x + side * 1.2, -9.3, z + 6.8), 0.24, "wood")
        for x in (-10, -5, 0, 5, 10):
            if x == 0 and z < 5:
                s.box((0, -5.61, 6.3), (3.7, 0.42, 5.4), "black")
                for dx in (-0.8, 0.8):
                    s.box((dx, -5.87, 6.2), (1.41, 0.23, 4.82), "teal")
                    s.box((dx, -6.01, 7.54), (0.93, 0.14, 1.73), "amber")
                continue
            color = rng.choice(("amber", "aqua", "black", "glass"))
            _panes(s, x, -5.66, z + 3.41, 2.24, 0.28, 3.5, 2, "ivory", color)
            s.box((x, -5.94, z + 3.5), (2.4, 0.13, 0.12), "dark")
            for side in (-1, 1):
                s.box((x + side * 1.61, -5.75, z + 3.5), (0.82, 0.38, 3.67), "teal", side * 13)
            if color == "black":
                s.beam((x - 1.34, -6, z + 2.4), (x + 1.34, -6, z + 4.53), 0.42, "wood")
    s.box((0, 4, 17.37), (32, 30, 0.52), "teal")
    _gable(s, 0, 4, 17.63, 32.5, 30.6, 8.72, "dark", "wood", "ivory")
    for x in (-12, 12):
        for j in range(7):
            y = j * 4.5 - 9
            s.beam((0, y, 26.36), (x * 1.35, y, 17.73), 0.22, "teal")
    s.pipe((0, -11.39, 21.35), (0, -11.74, 21.35), 2.09, "ivory", n=16)
    s.pipe((0, -11.74, 21.35), (0, -11.86, 21.35), 1.75, "aqua", n=16)
    for i in range(8):
        a = i * pi / 4
        s.beam((0, -11.93, 21.35), (1.9 * cos(a), -11.93, 21.35 + 1.9 * sin(a)), 0.19, "black")
    # Octagonal cupola, chimney, spire and weather vane.
    _post(s, 0, 6, 22, 32, 4, "wood", 8)
    for z in (26, 31.4):
        _post(s, 0, 6, z, z + 0.52, 4.56, "ivory", 8)
    for j in range(8):
        t = (j + 0.5) * pi / 4
        s.box(
            (3.72 * cos(t), 6 + 3.72 * sin(t), 29),
            (1.84, 0.31, 3.58),
            "amber" if j % 3 else "black",
            degrees(t) - 90,
        )
    _post(s, 0, 6, 32, 38, 5.45, "teal", 8, 0.8)
    _post(s, 0, 6, 38, 41.4, 0.25, "dark", 8, 0.09)
    s.box((0, 6, 40.63), (4.44, 0.12, 0.17), "silver")
    s.face([(-2.8, 6, 40.63), (-1.22, 6, 39.87), (-1.22, 6, 41.4)], "silver")
    s.box((8, 12, 24), (2.5, 3, 10), "rust")
    s.box((8, 12, 29), (3, 3.5, 0.8), "stone")
    # Old paddle-wheel shed and its exposed spokes.
    s.box((-33, -1, 6.8), (15, 13, 7), "rust")
    _gable(s, -33, -1, 10.3, 17, 15, 4.9, "teal", "wood", "dark")
    _panes(s, -33, -7.61, 7, 12.4, 0.37, 3.5, 5, "dark", "amber")
    for y in (-23, -20.3):
        for r in (3.5, 6.4):
            ring = [(-29 + r * cos(i * pi / 8), y, 6.86 + r * sin(i * pi / 8)) for i in range(16)]
            for j, point in enumerate(ring):
                s.beam(ring[j - 1], point, 0.35, "rust")
                if r > 4 and j % 2 == 0:
                    s.beam((-29, y, 6.86), point, 0.33, "wood")
                    if y == -23:
                        s.beam(point, (point[0], -20.3, point[2]), 0.84, "wood")
    s.pipe((-29, -23.6, 6.86), (-29, -7, 6.86), 0.86, "steel")
    # Cistern and drain with iron bands.
    _tower(s, 33, -1, [(3.3, 6, 6), (11, 5.1, 5.1), (19, 4.4, 4.4)], "wood", "rust", 0.71)
    _post(s, 33, -1, 18.8, 19.47, 7.63, "dark", 16)
    _post(s, 33, -1, 19.47, 29.4, 6.63, "wood", 20)
    for z in (19.8, 21.5, 26.9, 28.61):
        _post(s, 33, -1, z, z + 0.39, 6.81, "steel", 20)
    for x, y, z in _circle(33, -1, 24.5, 6.57, 20):
        s.box((x, y, z), (0.18, 0.18, 9.77), "rust")
    _post(s, 33, -1, 29.4, 33.2, 7.65, "rust", 20, 0.48)
    _ladder(s, 33, -8.18, 3.3, 30, "steel")
    _post(s, 36, -1, 4, 19, 0.75, "steel")
    s.pipe((36, -1, 4.24), (43, -1, 4.24), 0.75, "steel")
    # Lost grave markers and bare cypress trunks with hanging tendrils.
    for x, y in ((-49, 14), (-23, 24), (45, 21), (47, -20), (-48, -22)):
        h = rng.uniform(14, 22)
        _post(s, x, y, 0, h, 2.03, "wood", 7, 0.4)
        for i in range(5):
            a = 2 * pi * i / 5
            dx, dy = cos(a), sin(a)
            p = (x + 4.7 * dx, y + 4.7 * dy, h * 0.62 + i * 1.12)
            q = (x + 8.63 * dx, y + 8.63 * dy, p[2] + rng.uniform(2, 5))
            s.pipe((x, y, p[2] - 3), p, 0.68, "wood", n=6, top=0.44)
            s.pipe(p, q, 0.42, "wood", n=6, top=0.1)
            s.pipe((x, y, 4), (x + dx * 3.83, y + dy * 3.83, 0.51), 0.7, "wood", n=6, top=0.39)
            sag = rng.uniform(2, 5)
            _cable(s, p, q, sag, 0.28, "teal", 4)
            for k in range(1, 4):
                t = k * 0.25
                tx, ty, tz = (p[m] + (q[m] - p[m]) * t for m in range(3))
                tz -= 4 * t * (1 - t) * sag
                s.pipe((tx, ty, tz), (tx + 0.15, ty + 0.18, tz - 1.2 - 0.7 * k), 0.21, "teal", n=5, top=0.04)
    for x in (-19, 19):
        for i in range(4):
            z = rng.uniform(2.4, 4.6)
            y = 1 + i * 4
            s.box((x, y, z / 2), (0.72, 0.51, z), "stone")
            s.box((x, y, z * 0.67), (2.37, 0.6, 0.6), "stone")
    for side in (-1, 1):
        for j in range(4):
            y = -19 - j * 8.6
            x = side * 4
            _post(s, x, y, 0, 6.1, 0.29, "wood", 8)
            _lantern(s, x, y, 6.1, "aqua" if j % 2 else "amber")
            if j:
                _cable(s, (x, y, 5.45), (x, y + 8.6, 5.45), 1, 0.15, "rust", 4)
        _cable(s, (side * 34, -8, 13), (side * 11, -10, 16.3), 4.45)


def _dish(s, x, y, z, radius, azimuth, elevation):
    """Parabolic petals in a local orthonormal frame, with a suspended receiver."""
    az, el = radians(azimuth), radians(elevation)

    def point(a, b, depth):
        right = radius * a
        ahead = radius * (depth * cos(el) - b * sin(el))
        return (
            x + right * cos(az) + ahead * sin(az),
            y + right * sin(az) - ahead * cos(az),
            z + radius * (b * cos(el) + depth * sin(el)),
        )

    def bowl(k, t, h=0):
        angle = 2 * pi * k / 24
        return point(t * cos(angle), t * sin(angle), 0.29 * t * t + h)

    _post(s, x, y, 0, 1, radius * 0.52, "concrete", 16)
    _post(s, x, y, 1, z - 3, radius * 0.26, "steel", 12, radius * 0.13)
    for i in (-1, 1):
        s.beam((x + i * 0.26 * radius, y, 1), (x, y, z - 4), 0.59, "orange")
        s.beam((x, y, z - 4), point(i * 0.18, 0, -0.05), 0.95, "yellow")
    s.pipe(point(-0.22, 0, -0.04), point(0.22, 0, -0.04), 0.13 * radius, "dark")
    for k in range(24):
        s.face([point(0, 0, 0), bowl(k, 0.25), bowl(k + 1, 0.25)], "steel")
        for j in range(1, 4):
            a, b = j / 4, (j + 1) / 4
            quad = [bowl(k, a), bowl(k, b), bowl(k + 1, b), bowl(k + 1, a)]
            s.face(quad, "silver" if k % 6 == 0 else "ivory")
            inner = [bowl(k, a, -0.012), bowl(k + 1, a, -0.012), bowl(k + 1, b, -0.012), bowl(k, b, -0.012)]
            s.face(inner, "steel")
        s.beam(bowl(k, 1), bowl(k + 1, 1), 0.026 * radius, "orange")
        if k % 2 == 0:
            s.beam(point(0, 0, -0.08), bowl(k, 1, -0.02), 0.025 * radius, "steel")
            s.beam(bowl(k, 0.25), bowl(k, 1), 0.014 * radius, "silver")
        if k % 6 == 0:
            s.beam(bowl(k, 0.89), point(0, 0, 0.93), 0.016 * radius, "dark")
    s.pipe(point(0, 0, 0.78), point(0, 0, 1.05), 0.092 * radius, "red")
    s.pipe(point(0, 0, 1.05), point(0, 0, 1.1), 0.071 * radius, "aqua")


def _crystal(s, x, y, r, h, dx, dy):
    base = _circle(x, y, 0.4, r, 6)
    ring = _circle(x + 0.73 * dx, y + 0.73 * dy, 0.76 * h, 0.81 * r, 6)
    tip = x + dx, y + dy, h
    for j in range(6):
        s.face(
            [base[j - 1], base[j], ring[j], ring[j - 1]],
            ("blue", "glass", "teal", "glass", "aqua", "teal")[j],
        )
        s.face([ring[j - 1], ring[j], tip], ("aqua", "light", "glass")[j % 3])
        s.beam(base[j], ring[j], min(0.13, r * 0.09), "aqua")


def _meteor(s):
    rng = Random(263)
    # Survey station on the west bench, with paired dishes and a clean room.
    _dish(s, -26, 20, 23, 14.2, 18, 38)
    _dish(s, -46, -5, 13, 8.8, -36, 54)
    for x, y, w, h in ((-26, 3, 21, 9), (-36, -9, 17, 6.4)):
        s.box((x, y, 1), (w + 1, 12, 2), "concrete")
        s.box((x, y, 1 + h / 2), (w, 11, h - 1), "ivory")
        for dz, mat in ((1.9, "blue"), (h - 0.31, "orange")):
            s.box((x, y, dz), (w + 0.3, 11.3, 0.8), mat)
        _panes(s, x, y - 5.56, h - 2.1, w - 2, 0.4, 2.41, 6, "dark")
        s.box((x, y, h + 0.28), (w + 1.15, 11.9, 0.5), "dark")
        _walkrail(s, (x - w / 2, y - 5.36, h + 0.55), (x + w / 2, y - 5.36, h + 0.55), 7)
        for u in (-4, 4):
            s.box((x + u, y, h + 1.13), (5.8, 3.6, 1.25), "steel")
            for i in range(7):
                s.box((x + u - 2.1 + i * 0.7, y, h + 1.79), (0.33, 2.9, 0.15), "black")
        _beacon(s, x + w / 2, y, h + 0.55)
    _ladder(s, -43.5, -15.12, 0.5, 8)
    # Stepped digging rim and a fractured outcrop of luminous ore.
    cx, cy = 0, -9
    for radius, z, mat in ((17.8, 0.8, "stone"), (15.8, 0.95, "dark"), (14.3, 1, "black")):
        _post(s, cx, cy, 0, z, radius, mat, 28)
    for i, (x, y, z) in enumerate(_circle(cx, cy, 1, 16.9, 24)):
        t = 15 * i
        s.box((x, y, z), (1.65, 4.23, 0.62), "steel" if i % 3 else "yellow", t)
        s.box((x, y, z + 0.46), (0.33, 2, 0.35), "amber" if i % 3 == 0 else "dark", t)
        if 3 < i < 15:
            _post(s, x, y, z, 3.2, 0.14, "yellow", 6)
    for j in range(54):
        t = j * pi * 0.763
        r = rng.uniform(6, 14)
        a, b, h = rng.uniform(1.3, 3.4), rng.uniform(1, 2.5), rng.uniform(1.2, 3)
        s.ball((cx + r * cos(t), cy + r * sin(t), h), (a, b, h), rng.choice(("stone", "dark", "steel")), n=7)
    _crystal(s, -1, -8, 4.72, 23.6, -2.5, 0.7)
    for i in range(11):
        a = i * 2 * pi / 11
        dx, dy = cos(a), sin(a)
        h = rng.uniform(7.4, 13.5) + dy * 4.4
        _crystal(s, 6.6 * dx, cy + 6.6 * dy, rng.uniform(1.21, 2.72), h, 4.9 * dx, 4.9 * dy)
    # Headframe, sheave deck, suspended cage and pivoting grab.
    _tower(
        s,
        20,
        10,
        [(1, 8, 7), (12, 6.5, 5.7), (23, 5.3, 4.7), (34, 4, 4), (43, 3, 3)],
        "yellow",
        "steel",
        0.94,
    )
    s.box((20, 10, 0.8), (19, 17, 1.6), "concrete")
    for z in (12, 34, 43):
        s.box((20, 10, z), (15.5, 13.1, 0.77), "dark")
        _walkrail(s, (12.6, 3.71, z + 0.38), (27.4, 3.71, z + 0.38), 6)
    _ladder(s, 25, 3.24, 0.8, 44, "orange", 0.71)
    s.box((20, 10, 45), (10, 8, 4.2), "orange")
    _panes(s, 20, 5.81, 45.2, 9.6, 0.62, 2.33, 4, "dark")
    s.box((20, 10, 47.27), (11.2, 9.2, 0.5), "silver")
    for x in (15, 25):
        _beacon(s, x, 10, 47.52)
    # The cantilever follows the diagonal from the machinery room to the pit.
    for side in (-1, 1):

        def pos(i, dz, side=side):
            return (20 - i * 3.2 + side * 1.53, 10 - i * 3.2 - side * 1.53, 38 + dz)

        for dz in (0, 3.28):
            s.beam(pos(0, dz), pos(7, dz), 0.47, "orange")
        for i in range(7):
            s.beam(pos(i, 0), pos(i + 1, 3.28), 0.36, "yellow")
            s.beam(pos(i, 3.28), pos(i + 1, 0), 0.36, "yellow")
            if side == 1:
                s.beam(
                    pos(i + 1, 0), (20 - (i + 1) * 3.2 - 1.53, 10 - (i + 1) * 3.2 + 1.53, 38), 0.32, "steel"
                )
        s.beam((20, 10, 47), pos(7, 3.28), 0.22, "dark")
        s.beam(pos(6, 0), (0.8 + side * 0.76, -9.2, 31), 0.17, "black")
    s.box((0.8, -9.2, 31), (3, 2.5, 2.18), "yellow")
    for side in (-1, 1):
        s.beam((0.8 + side, -9.2, 31), (0.8 + side * 3.4, -9.2, 27), 0.76, "steel")
        s.beam((0.8 + side * 3.4, -9.2, 27), (0.8 + side, -9.2, 25.5), 0.68, "orange")
    # Sloping conveyor with a grated belt and a crusher at the raised end.
    s.box((40, 10, 8), (13, 14, 16), "steel")
    s.box((40, 10, 17), (15, 15, 2), "yellow")
    _post(s, 40, 10, 18, 23, 2.48, "rust", 12, 6.23)
    _post(s, 40, 10, 23, 23.48, 6.35, "orange", 12)
    _post(s, 40, 10, 23.47, 23.52, 5.83, "black", 12)
    for i in range(8):
        t = i * pi / 4
        s.ball((40 + 3.3 * cos(t), 10 + 3.3 * sin(t), 23.51), (1.8, 1.4, 1 + i % 3 * 0.42), "stone", n=7)
    for side in (-1, 1):
        for y in (4, 10, 16):
            s.box((40 + side * 6.5, y, 8), (0.6, 0.7, 16), "dark")
        for z in (4, 9, 14):
            s.box((40 + side * 6.5, 10, z), (0.54, 14, 0.37), "silver")
        _walkrail(s, (40 + side * 7, 3, 18), (40 + side * 7, 17, 18), 5)
    _ladder(s, 44.8, 2.46, 0.5, 19)
    for x in (37, 43):
        for dz in (0, 2):
            s.beam((x, -29, 1 + dz), (x, 4, 16 + dz), 0.51, "yellow")
        for j in range(11):
            s.beam((x, -29 + j * 3, 1 + j * 15 / 11), (x, -26 + j * 3, 3 + (j + 1) * 15 / 11), 0.32, "steel")
        for j in (2, 6, 10):
            _post(s, x, -29 + j * 3, 0, 1 + j * 15 / 11, 0.44, "dark", 8)
    for i in range(22):
        s.box((40, -28.25 + 1.5 * i, 2.48 + 15 * i / 22), (5.6, 1.63, 0.91), "dark")
        if i % 3 == 0:
            s.ball((40, -28.25 + 1.5 * i, 3.41 + 15 * i / 22), (1.3, 0.84, 0.83), "stone", 7)
    for x, y in ((40, -31), (47, -23), (-34, -22), (-14, 26), (37, 26)):
        for j in range(11):
            r = rng.uniform(1.7, 4.6)
            s.ball(
                (x + rng.uniform(-5, 5), y + rng.uniform(-4, 4), 0.83 * r),
                (r, 0.83 * r, 0.83 * r),
                rng.choice(("stone", "rust", "dark")),
                n=7,
            )


def _flag(s, x, y, z, h, tint):
    _post(s, x, y, z, z + h, 0.135, "silver", 7)
    for j in range(4):
        x0, x1 = x + j * 1.21, x + (j + 1) * 1.21
        y0, y1 = y + sin(j * 1.7) * 0.55, y + sin((j + 1) * 1.7) * 0.55
        h0, h1 = z + h - 0.11 * j, z + h - 0.11 * (j + 1)
        for k, mat in enumerate((tint, "ivory", tint)):
            d, b = k * 0.82, (k + 1) * 0.82
            quad = [(x0, y0, h0 - b), (x1, y1, h1 - b), (x1, y1, h1 - d), (x0, y0, h0 - d)]
            s.face(quad, mat)
            s.face([(u, v + 0.04, w) for u, v, w in reversed(quad)], mat)


def _flood(s, x, y, h):
    _post(s, x, y, 0, 2, 1.45, "concrete")
    _post(s, x, y, 2, h, 0.81, "steel", 10, 0.41)
    s.box((x, y, h), (7.4, 1.23, 4), "dark")
    s.box((x, y, h + 2.2), (7.7, 1.7, 0.41), "snow")
    for i in range(-2, 3):
        for j in (-1, 0, 1):
            s.pipe(
                (x + i * 1.39, y - 0.7, h + j * 1.2),
                (x + i * 1.39, y - 1.06, h + j * 1.2),
                0.47,
                "light",
                n=8,
            )
    _beacon(s, x, y, h + 2.38)


def _slope(s, path, tall):
    """Continuous ribbon with a closed box girder and bank markers."""
    for i, ((y, z, w), (v, h, b)) in enumerate(itertools.pairwise(path)):
        top = [(-w, y, z), (w, y, z), (b, v, h), (-b, v, h)]
        base = [(x, py, pz - 1.6) for x, py, pz in top]
        s.face(top, "snow")
        s.face(base[::-1], "dark")
        for j in range(4):
            if (j == 0 and i > 0) or (j == 2 and i < len(path) - 2):
                continue
            k = (j + 1) % 4
            s.face([base[j], base[k], top[k], top[j]], "blue")
        for side in (-1, 1):
            s.beam((side * w, y, z), (side * b, v, h), 0.68, "red" if i % 3 else "ivory")
            s.beam((side * w, y, z - 1.51), (side * b, v, h - 1.51), 0.36, "steel")
            s.beam((side * 1.23, y, z + 0.02), (side * 1.23, v, h + 0.02), 0.18, "silver")
            if tall:
                _walkrail(s, (side * w, y, z + 0.21), (side * b, v, h + 0.21), 3, "blue", 1.33, i == 0)
            else:
                s.beam((side * w, y, z + 0.2), (side * w, y, z + 2.7), 0.21, "orange")
        if not tall:
            s.beam((-w, y, z + 0.03), (w, y, z + 0.03), 0.27, "blue")
    for y, z, w in path:
        s.box((0, y, z - 1.74), (w * 2 + 0.9, 0.72, 0.53), "steel")
        if z <= 3:
            continue
        for side in (-1, 1):
            x = (w - 1) * side
            s.box((x, y, 0.65), (3, 3, 1.3), "concrete")
            s.box((x, y, (z - 1) / 2), (1.16, 1.14, z - 1), "steel")
        n = max(1, round((z - 2) / 10))
        for j in range(n):
            za, zb = 0.72 + (z - 2.55) * j / n, 0.72 + (z - 2.55) * (j + 1) / n
            for side in (-1, 1):
                s.beam((side * (w - 1), y, za), (-side * (w - 1), y, zb), 0.49, "blue")
            s.box((0, y, za), (2 * w - 2, 0.48, 0.48), "silver")
    if tall:
        for (y, z, w), (v, h, b) in itertools.pairwise(path):
            for side in (-1, 1):
                s.beam((side * (w - 1), y, z - 2), (side * (b - 1), v, h - 10), 0.48, "red")
                s.beam((side * (w - 1), y, z - 10), (side * (b - 1), v, h - 2), 0.48, "steel")


def _winter(s):
    # Ski jump: distinct takeoff lip, air gap and flaring landing slope.
    _slope(
        s,
        [
            (-17, 13, 7),
            (-11, 13.7, 7),
            (-5, 15.4, 7),
            (1, 18.5, 7),
            (9, 24, 7),
            (17, 31, 7),
            (25, 38.7, 7),
            (33, 46.4, 7),
            (41, 54, 7),
            (50, 54, 7),
        ],
        True,
    )
    _slope(s, [(-55, 2.08, 13), (-48, 2.84, 12), (-40, 4.5, 11), (-32, 6.97, 9.5), (-24, 9.8, 8.3)], False)
    s.box((0, -51, 0.61), (25, 8.2, 1.22), "snow")
    # Starter's box and timing gate at the summit.
    s.box((0, 46, 54), (27, 11.4, 1.42), "dark")
    for side in (-1, 1):
        x = 10 * side
        s.box((x, 46, 58.21), (6.2, 10.2, 7.1), "red" if side < 0 else "blue")
        _panes(s, x, 40.81, 59.1, 5.87, 0.7, 3.58, 3, "ivory")
        s.box((x + side * 3.14, 46, 59.1), (0.31, 9.72, 3.58), "glass")
        s.beam((side * 6, 41, 42), (side * 12.2, 41, 53.5), 0.85, "steel")
        _flag(s, x, 46, 62.73, 6.38, "red" if side < 0 else "blue")
    s.box((0, 46, 61.86), (28.1, 12, 0.71), "ivory")
    s.box((0, 46, 62.51), (28.51, 12.34, 0.78), "snow")
    s.box((0, 40, 61.48), (26, 0.33, 1.04), "blue")
    for i in range(7):
        s.box((i * 1.35 - 4.05, 39.73, 61.49), (0.98, 0.32, 0.48), "light" if i > 1 else "hot")
    for side in (-1, 1):
        for i, (y, z) in enumerate(((-48, 2.84), (-32, 6.97), (-14, 13.5))):
            x = side * (12 if i == 0 else 9.5 if i == 1 else 7)
            _flag(s, x, y, z, 5, ("blue", "red", "teal")[i])
    # Raised cableway, with return line, pylons and glazed suspended cabins.
    for y, z in ((-43, 14), (-13, 32), (17, 50), (47, 68)):
        _post(s, 23, y, 0, 2, 2.33, "concrete")
        _post(s, 23, y, 2, z - 0.6, 1.11, "steel", 10, 0.72)
        s.box((23, y, z - 0.59), (14, 1.34, 0.73), "dark")
        for dx in (-5.5, 5.5):
            s.beam((23, y, z - 6), (23 + dx, y, z - 0.85), 0.52, "silver")
            s.pipe((22.43 + dx, y, z), (23.57 + dx, y, z), 0.82, "red")
            if y == 47:
                continue
            x = 23 + dx
            _cable(s, (x, y, z + 0.83), (x, y + 30, z + 18.83), 1.32, 0.17)
            cy, cz = y + 15, z + 8.51
            s.box((x, cy, cz - 1.6), (0.33, 0.38, 3.4), "steel")
            s.box((x, cy, cz - 3.6), (5.12, 5.32, 0.59), "snow")
            s.box((x, cy, cz - 5.17), (4.87, 5.1, 2.69), "glass")
            s.box((x, cy, cz - 6.88), (4.98, 5.21, 1.12), "red" if dx > 0 else "blue")
            for side in (-1, 1):
                s.box((x + side * 2.38, cy - 2.5, cz - 5.17), (0.24, 0.24, 2.8), "ivory")
                s.box((x + side * 2.38, cy, cz - 5.17), (0.24, 0.24, 2.8), "ivory")
    # Stepped grandstand with separated seat blocks and a cantilevered snow roof.
    for i in range(9):
        y, z = -26 + 1.91 * i, 1.5 + 1.18 * i
        s.box((-35, y, z / 2), (33.2, 1.92, z), "concrete")
        for k in range(3):
            x = -46 + 11 * k
            s.box((x, y, z + 0.29), (9.36, 0.87, 0.58), "dark")
            for j in range(6):
                s.box(
                    (x - 3.8 + 1.52 * j, y + 0.41, z + 0.8),
                    (1.4, 0.28, 1.04),
                    ("blue", "ivory", "red")[(i // 3 + k) % 3],
                )
        if i % 2 == 0:
            s.box((-35, y - 0.97, z - 0.23), (33.4, 0.17, 0.23), "yellow")
    for x in (-51, -40, -30, -19):
        s.box((x, -9.3, 10), (0.82, 0.83, 20), "steel")
        s.beam((x, -9.3, 12), (x, -20, 18.2), 0.52, "blue")
        s.beam((x, -8, 20), (x, -24, 17.1), 0.55, "steel")
    _walkrail(s, (-51, -8.9, 11), (-19, -8.9, 11), 11, "red")
    for j in range(8):
        s.box((-35, -23 + j * 2, 17.51 + j * 0.36), (35.6, 2.13, 0.63), "snow")
    s.box((-35, -24.1, 17.2), (35.7, 0.47, 1.4), "red")
    for i in range(4):
        _flag(s, -50 + 9 * i, -9.3, 20.12, 6.28, ("blue", "orange", "red", "teal")[i])
    # Officials' tower and spare floodlight banks.
    _tower(s, 41, 1, [(1, 5.5, 5.5), (9, 4.5, 4.5), (17, 4, 4)], "steel", "red", 0.78)
    s.box((41, 1, 0.67), (13, 13, 1.34), "concrete")
    s.box((41, 1, 19.5), (14, 12, 5.9), "blue")
    _panes(s, 41, -5.3, 20, 13.51, 0.77, 3.34, 6)
    s.box((41, 1, 22.57), (15.4, 13.41, 0.85), "snow")
    _ladder(s, 41, -5.96, 0.42, 23.8)
    for x, y, h in ((-51, -32, 29), (49, -29, 31), (-26, 25, 45)):
        _flood(s, x, y, h)
    for x, y in ((-29, 19), (-43, -9), (42, 9), (34, -28), (-24, -39)):
        s.ball((x, y, 0.63), (8, 5, 0.63), "snow", n=10)


def build(s, stage):
    builders = {
        "alaskan_pipeline": _pipeline,
        "ghastly_bayou": _bayou,
        "meteor_crater": _meteor,
        "winter_games": _winter,
    }
    builders[stage](s)
