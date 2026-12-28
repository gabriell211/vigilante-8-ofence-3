"""Four standalone industrial landmarks. Metres, Z up, front facing -Y."""

import itertools
from math import ceil, cos, hypot, pi, sin, sqrt, tau


def _add(a, b, scale=1):
    return tuple(x + scale * y for x, y in zip(a, b))


def _diff(a, b):
    return _add(a, b, -1)


def _unit(v):
    size = hypot(*v)
    return tuple(x / size for x in v)


def _cross(a, b):
    x, y, z = a
    i, j, k = b
    return (y * k - z * j, z * i - x * k, x * j - y * i)


def _radial(x, y, z, r, angle):
    return (x + r * cos(angle), y + r * sin(angle), z)


def _drum(s, x, y, low, high, r, mat, n=20, top=None):
    s.pipe((x, y, low), (x, y, high), r, mat, n=n, top=top)


def _skin(s, x, y, profile, n, inward=False):
    """Open surface of revolution. Each row colours the strip below that row."""
    previous = None
    for z, radius, mat in profile:
        ring = [_radial(x, y, z, radius, i * tau / n) for i in range(n)]
        if previous:
            for i in range(n):
                q = [previous[i - 1], previous[i], ring[i], ring[i - 1]]
                s.face(q[::-1] if inward else q, mat)
        previous = ring


def _duct(s, points, r, mat, n=10, bend=1.8):
    """A continuous tube with filleted bends, parallel-transported cross sections."""
    path = [points[0]]
    for p, corner, q in zip(points, points[1:], points[2:]):
        u, v = _diff(p, corner), _diff(q, corner)
        d = min(r * bend, hypot(*u) * 0.43, hypot(*v) * 0.43)
        a, b = _add(corner, _unit(u), d), _add(corner, _unit(v), d)
        for step in range(4):
            t = step / 3
            path.append(_add(_add(corner, _diff(a, corner), (1 - t) ** 2), _diff(b, corner), t**2))
    path.append(points[-1])
    tangent = _unit(_diff(path[1], path[0]))
    axis = (1, 0, 0) if abs(tangent[0]) < 0.8 else (0, 1, 0)
    last = []
    for j, center in enumerate(path):
        direction = _unit(_diff(path[min(j + 1, len(path) - 1)], path[max(j - 1, 0)]))
        v = _unit(_cross(direction, axis))
        axis = _cross(v, direction)
        ring = [_add(_add(center, axis, r * cos(i * tau / n)), v, r * sin(i * tau / n)) for i in range(n)]
        if j:
            for i in range(n):
                s.face([last[i - 1], last[i], ring[i], ring[i - 1]], mat)
        last = ring


def _rail(s, a, b, mat="yellow"):
    delta = _diff(b, a)
    count = max(1, ceil(hypot(*delta) / 4))
    for i in range(count + 1):
        foot = _add(a, delta, i / count)
        s.beam(foot, _add(foot, (0, 0, 1.12)), 0.09, mat)
    for h in (0.52, 1.08):
        s.beam(_add(a, (0, 0, h)), _add(b, (0, 0, h)), 0.085, mat)


def _platform(s, x, y, z, w, d, mat="steel"):
    s.box((x, y, z - 0.22), (w, d, 0.44), mat)
    for side in (-1, 1):
        _rail(s, (x - w / 2, y + side * d / 2, z), (x + w / 2, y + side * d / 2, z))
        _rail(s, (x + side * w / 2, y - d / 2, z), (x + side * w / 2, y + d / 2, z))


def _tower(s, x, y, base, height, width, depth, bays, mat, brace, thickness=0.44, taper=1):
    if base == 0:
        base = thickness * 0.48
        for sx in (-1, 1):
            for sy in (-1, 1):
                s.box(
                    (x + sx * width / 2, y + sy * depth / 2, base * 0.61),
                    (thickness * 2.4, thickness * 2.4, base * 1.22),
                    "concrete",
                )

    def corner(i, k):
        scale = 1 - (1 - taper) * i / bays
        return (
            x + (-1 if k % 4 in (0, 3) else 1) * width * scale / 2,
            y + (-1 if k % 4 < 2 else 1) * depth * scale / 2,
            base + height * i / bays,
        )

    for k in range(4):
        s.beam(corner(0, k), corner(bays, k), thickness, mat)
        for i in range(bays):
            s.beam(corner(i + 1, k), corner(i + 1, k + 1), thickness * 0.74, mat)
            direction = (i + k) % 2
            s.beam(corner(i, k + direction), corner(i + 1, k + 1 - direction), thickness * 0.58, brace)


def _truss(s, start, end, w, h, bays, mat, brace, thickness=0.35):
    axis = _diff(end, start)
    side = _unit(_cross((0, 0, 1), axis))
    up = _cross(_unit(axis), side)

    def joint(i, k, z):
        return _add(_add(_add(start, axis, i / bays), side, k * w / 2), up, z * h / 2)

    for side_sign in (-1, 1):
        for edge in (-1, 1):
            s.beam(joint(0, side_sign, edge), joint(bays, side_sign, edge), thickness, mat)
        for i in range(bays):
            low = 1 if i % 2 else -1
            s.beam(joint(i, side_sign, low), joint(i + 1, side_sign, -low), thickness * 0.65, brace)
            s.beam(joint(i, side_sign, -1), joint(i, side_sign, 1), thickness * 0.48, mat)
            s.beam(joint(i, -1, side_sign), joint(i, 1, side_sign), thickness * 0.56, mat)
        s.beam(joint(bays, side_sign, -1), joint(bays, side_sign, 1), thickness, mat)
        s.beam(joint(bays, -1, side_sign), joint(bays, 1, side_sign), thickness, mat)


def _cable(s, a, b, sag=0, width=0.11):
    p = a
    steps = 6 if sag else 1
    for i in range(1, steps + 1):
        t = i / steps
        q = _add(_add(a, _diff(b, a), t), (0, 0, -4 * sag * t * (1 - t)))
        s.beam(p, q, width, "black")
        p = q


def _hall(s, x, y, w, d, h, walls, trim, bays, glow="glass"):
    """Ridge vents, glazing, steel mullions and individual roller doors."""
    front = y - d / 2
    s.box((x, y, h / 2), (w, d, h), walls)
    s.box((x, y, 0.85), (w + 0.3, d + 0.3, 1.7), "concrete")
    s.box((x, y, h + 0.16), (w + 1.1, d + 1.1, 0.4), "dark")
    s.box((x, y, h - 0.65), (w + 0.35, d + 0.35, 0.85), trim)
    s.box((x, y, h * 0.76), (w + 0.11, d + 0.11, h * 0.18), glow)
    s.box((x, y, h * 0.76), (w + 0.16, d + 0.16, 0.11), "dark")
    s.box((x, y, h + 1.02), (w * 0.8, d * 0.27, 1.5), "steel")
    s.box((x, y, h + 1.9), (w * 0.83, d * 0.32, 0.32), "silver")
    for side in (-1, 1):
        for i in range(5):
            s.box((x + side * w / 2, front + i * d / 4, h / 2), (0.44, 0.33, h), "steel")
    span = w / bays
    for i in range(bays):
        cx = x - w / 2 + (i + 0.5) * span
        s.box((cx - span / 2, front, h / 2), (0.46, 0.5, h), "steel")
        s.box((cx, front - 0.1, h * 0.76), (0.14, 0.15, h * 0.19), "dark")
        s.box((cx, front - 0.22, h * 0.28), (span * 0.76, 0.24, h * 0.56), "dark")
        for j in range(5):
            s.box((cx, front - 0.36, (j + 0.5) * h * 0.105), (span * 0.68, 0.1, h * 0.095), "steel")
        s.box((cx, front - 0.65, h * 0.58), (span * 0.82, 1.4, 0.25), trim)
        s.box((cx, front - 1.01, h * 0.56), (1.7, 0.1, 0.18), "light")
        for side in (-1, 1):
            _drum(s, cx + side * span * 0.4, front - 0.87, 0, 1.3, 0.16, "yellow", 6)


def _launch(s):
    # Raised launch bed and open flame trench.
    s.box((-5, 0, 0.26), (46, 39, 0.52), "concrete")
    s.box((4, -15, 0.53), (10, 30, 0.24), "black")
    for x, w in ((-13, 24), (13, 8)):
        s.box((x, 1, 4), (w, 26, 8), "concrete")
        s.box((x, 1, 7.4), (w + 0.4, 26.5, 0.87), "steel")
        s.box((x, 1, 8.03), (w + 0.65, 26.8, 0.36), "yellow")
        for z in (2, 5):
            s.box((x, -12.04, z), (w, 0.12, 0.23), "steel")
        _rail(s, (x - w / 2, -12.8, 8.2), (x + w / 2, -12.8, 8.2))
    for y in (-9, 2):
        s.box((4, y, 7.8), (13, 2.6, 1.9), "dark")
        _truss(s, (-2, y - 1.42, 7.8), (10, y - 1.42, 7.8), 0.38, 1.75, 6, "red", "ivory", 0.19)
    for side in (-1, 1):
        x = 4 + side * 5.7
        _duct(s, [(x, -28, 0), (x, -28, 2), (x, -14, 2), (x, -14, 9.4), (x, -6, 9.4)], 0.73, "silver")
        for y in (-24, -19, -16):
            s.box((x, y, 0.94), (2.2, 0.58, 1.88), "steel")

    # Core, interstage roll markings, equipment skirt and payload ogive.
    x, y = 4, -3.5
    for i in range(5):
        px, py, _ = _radial(x, y, 0, 2.65, i * tau / 5)
        _drum(s, px, py, 8.5, 12.6, 1.42, "steel", 12, 0.65)
        _drum(s, px, py, 8.4, 8.73, 1.47, "silver", 12)
    _skin(
        s,
        x,
        y,
        [
            (11.8, 4.1, None),
            (14, 4.6, "steel"),
            (16, 4.6, "ivory"),
            (45, 4.6, "orange"),
            (46, 4.6, "rust"),
            (49, 4.6, "ivory"),
            (51, 4.6, "dark"),
            (55, 4.6, "ivory"),
            (58, 3.7, "silver"),
            (72, 3.7, "ivory"),
            (74, 3.7, "dark"),
            (76, 3.7, "red"),
            (80, 3.7, "ivory"),
            (83, 4.5, "silver"),
            (94, 4.5, "ivory"),
            (96, 4.31, "ivory"),
            (99, 3.62, "ivory"),
            (102, 2.44, "ivory"),
            (105, 0.66, "red"),
        ],
        32,
    )
    _drum(s, x, y, 105, 106, 0.66, "red", 16, 0)
    for z in (15, 22, 28, 34, 40, 46, 48, 54, 67, 73, 79, 84, 94):
        r = 4.6 if z < 58 else 3.7 if z < 81 else 4.5
        _drum(s, x, y, z, z + 0.17, r + 0.055, "silver", 32)
    for i in range(12):
        angle = i * tau / 12
        s.beam(_radial(x, y, 15.7, 4.58, angle), _radial(x, y, 45, 4.58, angle), 0.16, "rust")
        if i % 2 == 0:
            s.box(_radial(x, y, 53, 4.55, angle), (0.34, 1.48, 3.9), "black", yaw=i * 30)
    for side in (-1, 1):
        s.box((x + side * 1.18, y - 4.31, 31), (0.24, 0.48, 30), "silver")
        s.box((x + side * 0.95, y - 3.64, 65.5), (0.45, 0.18, 7.2), "blue")
        sx = x + side * 6.8
        _drum(s, sx, y, 8.2, 11.8, 1.74, "dark", 16, 0.82)
        _skin(
            s,
            sx,
            y,
            [
                (11, 2.2, None),
                (14, 2.1, "steel"),
                (16, 2.1, "red"),
                (46, 2.1, "ivory"),
                (48, 2.1, "black"),
                (53, 2.1, "ivory"),
                (57, 1.4, "ivory"),
                (60, 0.45, "red"),
            ],
            20,
        )
        _drum(s, sx, y, 60, 61, 0.45, "red", 12, 0)
        for z in (17, 22, 28, 34, 40, 45, 52):
            _drum(s, sx, y, z, z + 0.34, 2.17, "steel", 20)
        s.box((sx, y - 2.1, 31), (0.34, 0.24, 29), "steel")
        for z in (16, 44):
            s.box((x + side * 5, y, z), (2.4, 1.5, 1.45), "steel")
    for dx in (-1.2, 0, 1.2):
        s.beam((x + dx, y - 4.43, 86), (x + dx + 0.65, y - 4.43, 91), 0.49, "red")

    # Service spine, elevator, swing arms and crane.
    _tower(s, -16, 3, 8, 96, 11, 12, 12, "red", "ivory", 0.74)
    s.box((-17, 3, 57), (5, 5, 98), "dark")
    for i in range(4):
        _drum(s, -19.4 + i * 1.6, -0.7, 8, 104, 0.45, "silver" if i % 2 else "orange")
    for i, z in enumerate((16, 32, 48, 64, 80, 96)):
        _platform(s, -16, 3, z, 13, 14)
        s.box((-16, -4.1, z - 1), (4.1, 0.38, 0.42), "light")
        if i in (1, 3, 4, 5):
            _truss(s, (-11, 4, z + 1.3), (4, 4, z + 1.3), 2.2, 2.4, 5, "ivory", "red", 0.25)
            s.box((4, 2.15, z + 1.3), (2.6, 2.4, 2.6), "ivory")
            _duct(s, [(-12, 4, z + 3), (4, 4, z + 3), (4, 0, z + 3)], 0.32, "silver", 8)
    _platform(s, -16, 3, 104.4, 14, 14)
    _truss(s, (-29, 3, 109), (13, 3, 109), 3, 3.5, 12, "yellow", "yellow")
    _drum(s, -16, 3, 104, 108, 2.7, "steel")
    s.box((-26, 3, 106.2), (6, 4.3, 3.5), "steel")
    for dx in (-1, 1):
        _cable(s, (12 + dx * 0.5, 3, 108), (12, 3, 98))
    s.box((12, 3, 98), (1.25, 0.88, 1.35), "yellow")
    for side in (-1, 1):
        mx = 2 + side * 36
        _tower(s, mx, 21, 0, 113, 5.8, 5.8, 11, "steel", "silver", 0.39, 0.21)
        _drum(s, mx, 21, 113, 119, 0.19, "silver", 8)
        s.ball((mx, 21, 119), (0.37, 0.37, 0.42), "hot")
        _cable(s, (mx, 21, 108), (mx + side * 12, 38, 0.18), 3)
        s.box((mx + side * 12, 38, 0.24), (1.2, 1.2, 0.48), "concrete")
    _cable(s, (-34, 21, 116), (38, 21, 116), 4.6)
    _hall(s, -35, -5, 16, 18, 8.8, "ivory", "blue", 2)
    for ty in (-10, 6):
        _tower(s, 29, ty, 0, 7, 7, 7, 2, "steel", "steel")
        s.ball((29, ty, 10), (6.2, 6.2, 6.2), "ivory", n=16)
        _drum(s, 29, ty, 9.7, 10.3, 6.26, "blue")
        _duct(s, [(27, ty, 10), (25, ty, 10), (25, ty, 2), (16, ty, 2)], 0.55, "silver")


def _cooler(s, x, y, r, h):
    # Revolve a hyperbola rather than approximating the throat with cones.
    def radius(t):
        return r * sqrt(0.54**2 + (1 - 0.54**2) * ((t - 0.69) / 0.69) ** 2)

    foot = 6.5
    rings = [
        (foot + (h - foot) * t, radius(t), mat)
        for t, mat in (
            (0, None),
            (0.02, "steel"),
            (0.1, "concrete"),
            (0.2, "concrete"),
            (0.3, "concrete"),
            (0.4, "concrete"),
            (0.48, "concrete"),
            (0.56, "concrete"),
            (0.63, "concrete"),
            (0.69, "concrete"),
            (0.75, "concrete"),
            (0.81, "concrete"),
            (0.87, "concrete"),
            (0.90, "ivory"),
            (0.95, "red"),
            (0.99, "ivory"),
            (1, "steel"),
        )
    ]
    lip = radius(1)
    rings.extend(
        [
            (h + 0.18, lip + 0.46, "silver"),
            (h + 0.7, lip + 0.46, "steel"),
            (h + 0.7, lip - 0.3, "concrete"),
            (h - 1.7, lip - 0.58, "dark"),
            (h * 0.7, radius(0.69) - 0.28, "dark"),
        ]
    )
    _skin(s, x, y, rings, 36)
    _drum(s, x, y, h * 0.69, h * 0.701, radius(0.69) - 0.2, "black", 36)
    _drum(s, x, y, 0, 1.15, r + 1.8, "concrete", 36)
    _drum(s, x, y, 1.15, 1.38, r + 0.6, "teal", 36)
    _drum(s, x, y, 1.4, foot, r - 3.8, "dark", 28)
    for i in range(18):
        angle = tau * i / 18
        mid = _radial(x, y, 6.95, r - 0.6, angle)
        for sign in (-1, 1):
            s.beam(_radial(x, y, 1.25, r + 0.5, angle + sign * pi / 18), mid, 0.68, "concrete")
        if i % 3 == 0:
            base = _radial(x, y, h + 0.64, lip, angle)
            end = _add(base, (0, 0, 1.05))
            s.beam(base, end, 0.16, "steel")
            s.ball(end, (0.28, 0.28, 0.29), "hot", 6)
    # Service ladder follows the curvature of the shell.
    for j, ((a, ra, _), (b, rb, _)) in enumerate(itertools.pairwise(rings[:17])):
        for offset in (-0.56, 0.56):
            s.beam((x + offset, y - ra - 0.28, a), (x + offset, y - rb - 0.28, b), 0.13, "steel")
        steps = ceil((b - a) / 1.35)
        for i in range(steps):
            s.box(
                (x, y - ra - 0.28 - (rb - ra) * i / steps, a + (b - a) * i / steps),
                (1.2, 0.13, 0.13),
                "yellow",
            )
        if j in (3, 8, 12):
            _platform(s, x, y - rb - 0.9, b, 3.4, 1.9)


def _nuclear(s):
    _cooler(s, -23, 14, 18.2, 78)
    _cooler(s, 22, 23, 19.6, 87)
    _hall(s, -5, -23, 39, 18, 13, "ivory", "teal", 5)
    _hall(s, -38, -18, 16, 19, 10, "steel", "blue", 2)
    # Reactor housing and turquoise inspection band.
    x, y = 27, -14
    _drum(s, x, y, 0, 3, 11.5, "steel", 28)
    _drum(s, x, y, 3, 25.5, 10.6, "ivory", 28)
    _drum(s, x, y, 18, 20.4, 10.71, "teal", 28)
    _drum(s, x, y, 24, 25.7, 11.2, "steel", 28)
    s.ball((x, y, 25), (10.63, 10.63, 8.5), "ivory", 28)
    _drum(s, x, y, 33, 34, 2.2, "silver")
    _drum(s, x, y, 34, 39, 0.16, "steel", 8)
    s.ball((x, y, 39), (0.27, 0.27, 0.31), "hot", 8)
    for i in range(14):
        s.box(_radial(x, y, 10.6, 10.48, i * tau / 14), (0.75, 0.68, 15.5), "concrete", yaw=i * 360 / 14)
    for side in (-1, 1):
        # Two independent coolant circuits with joints and sleepers.
        for k, mat in enumerate(("teal", "silver")):
            cx = side * (16 + 2.7 * k)
            z = 2.12 + 0.25 * k
            _duct(
                s,
                [
                    (cx, 11, z),
                    (cx, -9.6, z),
                    (cx, -9.6, 8.7),
                    (cx - side * 9, -9.6, 8.7),
                    (cx - side * 9, -16, 8.7),
                ],
                1.05,
                mat,
            )
            for ty in (-7, -4):
                s.pipe((cx, ty, z), (cx, ty + 0.32, z), 1.27, "steel", n=12)
                s.box((cx, ty, 0.66), (2.4, 0.77, 1.32), "concrete")
    for k in range(3):
        y = -35 - k * 1.8
        _duct(
            s, [(-39, -26, 2), (-39, y, 2), (25, y, 2), (25, -22, 2)], 0.69, "silver" if k != 1 else "teal", 8
        )
        for cx in (-31, -16, -1, 14):
            s.pipe((cx, y, 2), (cx + 0.42, y, 2), 0.85, "dark", n=8)
            s.box((cx, y, 0.7), (0.88, 1.72, 1.4), "concrete")
    for side in (-1, 1):
        cx = side * 47
        _tower(s, cx, -36, 0, 31, 6.5, 5, 5, "steel", "silver", 0.35, 0.22)
        for z in (21, 27):
            s.box((cx, -36, z), (1.3, 14, 0.56), "steel")
            for shift in (-6, 6):
                s.beam((cx, -36, z + 3), (cx, -36 + shift, z), 0.25, "steel")
                _drum(s, cx, -36 + shift, z - 2, z, 0.21, "dark", 8)
                for i in range(4):
                    _drum(s, cx, -36 + shift, z - 1.95 + 0.44 * i, z - 1.79 + 0.44 * i, 0.38, "glass", 8)
                if side > 0:
                    _cable(s, (-47, -36 + shift, z - 2), (47, -36 + shift, z - 2), 4.3, 0.085)


def _container(s, x, y, z, mat, yaw=0):
    """Forty-foot cargo box with folded ribs and paired locking bars."""
    angle = yaw * pi / 180

    def part(dx, dy, dz, w, d, h, color):
        p = (x + cos(angle) * dx - sin(angle) * dy, y + sin(angle) * dx + cos(angle) * dy, z + dz)
        s.box(p, (w, d, h), color, yaw=yaw)

    part(0, 0, 1.3, 12.08, 2.29, 2.52, mat)
    for side in (-1, 1):
        for h in (0.09, 2.51):
            part(0, side * 1.16, h, 12.23, 0.13, 0.18, mat)
        for dx in (-6.02, 6.02):
            part(dx, side * 1.13, 1.3, 0.18, 0.16, 2.6, "steel")
        for i in range(16):
            part(-5.62 + 0.75 * i, side * 1.16, 1.29, 0.22, 0.09, 2.25, mat)
        part(6.055, side * 0.55, 1.3, 0.12, 1.04, 2.29, "dark")
        for dy in (0.25, 0.78):
            part(6.14, side * dy, 1.3, 0.08, 0.08, 2.37, "silver")
        part(6.18, side * 0.53, 0.82, 0.08, 0.61, 0.1, "silver")
        part(4.92, side * 1.2, 1.83, 1.18, 0.06, 0.51, "ivory")
        part(4.93, side * 1.24, 1.83, 0.66, 0.04, 0.15, "dark")


def _harbor(s):
    # Rail bogies on the quay, splayed legs, bracing and high portal ties.
    for side in (-1, 1):
        x = side * 13
        s.box((x, 0, 0.18), (2.5, 99, 0.36), "concrete")
        s.box((x, 0, 0.42), (0.5, 98, 0.18), "steel")
        for t in (-1, 1):
            y = t * 13.5
            s.box((x, y, 2.26), (3.3, 11.6, 1.95), "yellow")
            s.box((x, y, 3.54), (3.6, 6.5, 0.82), "dark")
            s.box((x, t * 48, 0.96), (1.6, 0.77, 1.22), "red")
            for offset in (-4.4, -1.45, 1.45, 4.4):
                cy = y + offset
                s.pipe((x - 1.8, cy, 1.52), (x + 1.8, cy, 1.52), 1.01, "dark")
                for face in (-1, 1):
                    s.pipe((x + face * 1.8, cy, 1.52), (x + face * 1.97, cy, 1.52), 0.53, "steel", 8)
            s.beam((x, y, 3), (x, t * 4.25, 43), 2.88, "yellow")
            s.beam((x, t * 11, 16), (x, -t * 4.25, 40), 0.62, "orange")
            s.beam((x, t * 9.52, 21), (0, t * 7, 32.5), 1.05, "yellow")
            s.box((x, t * 5.02, 39.72), (4.5, 4.5, 0.75), "steel")
            s.box((x, t * 5.02, 40.18), (2.12, 1.3, 0.29), "amber")
        s.box((x, 0, 16.8), (2, 23, 1.37), "yellow")
        s.box((x, 0, 42.63), (4.1, 18, 2.1), "yellow")
        _truss(s, (-13, side * 7, 34.5), (13, side * 7, 34.5), 1.7, 4, 7, "orange", "yellow")
    # The twin lattice girders straddle a clear slot for the travelling winch.
    for t in (-1, 1):
        y = 5.2 * t
        _truss(s, (-47, y, 46.5), (54, y, 46.5), 2.4, 5.2, 17, "yellow", "orange", 0.47)
        s.box((3.5, y - t * 1.1, 43.54), (101.2, 0.52, 0.57), "dark")
        _rail(s, (-46.9, y + t * 1.2, 49.38), (53.7, y + t * 1.2, 49.38))
        for x in (-13, 13):
            s.beam((x, y, 48), (1, y, 74), 1.84, "yellow")
        s.beam((-5, y, 61), (7, y, 61), 0.86, "orange")
        s.box((1, y, 74.1), (3.8, 2.42, 2.4), "red")
        s.ball((1, y, 75.5), (0.45, 0.45, 0.5), "hot", 8)
        for x in (-46, -32, 31, 53):
            _cable(s, (1, y, 74), (x, y, 49), 0.56, 0.22)
    for x in (-46, -31, 13, 53):
        s.box((x, 0, 48.95), (1.18, 12, 0.49), "yellow")
    _truss(s, (1, -5.2, 73), (1, 5.2, 73), 1.25, 2.4, 4, "yellow", "ivory")
    _platform(s, -31, 0, 49.58, 20, 14)
    s.box((-31, 0, 52.38), (17.2, 11, 5.7), "ivory")
    s.box((-31, 0, 53.44), (17.4, 11.2, 1.56), "glass")
    s.box((-31, 0, 55.48), (18, 11.85, 0.59), "teal")
    for j in range(8):
        s.box((-38 + j * 2, -5.65, 53.44), (0.18, 0.23, 1.62), "steel")
    for k in range(3):
        s.box((-44.1 + k * 2.6, 0, 40.65), (2.52, 9, 6.1), "concrete")
    # Suspended spreader, operator's cab, reeved lifting cables and payload.
    x = 32
    _platform(s, x, 0, 43.5, 8, 11)
    s.box((x, 0, 42.34), (6, 9, 1.75), "teal")
    s.box((x - 2.5, -5, 39.4), (3.4, 3.8, 4.1), "ivory")
    s.box((x - 2.5, -5, 39.85), (3.6, 3.92, 2.16), "glass")
    s.box((x - 2.5, -5, 41.42), (4, 4.26, 0.52), "teal")
    s.box((x, 0, 24.95), (2.7, 12.6, 0.77), "yellow")
    for i in (-1, 1):
        for j in (-1, 1):
            s.pipe((x + i * 1.3, j * 2.8, 41.4), (x + i * 2.5, j * 2.8, 41.4), 0.9, "dark")
            _cable(s, (x + i * 1.7, j * 2.24, 41.4), (x + i, j * 5.7, 25), width=0.13)
            _cable(s, (x + i * 2.1, j * 3.43, 41.4), (x + i, j * 5.7, 25), width=0.13)
            s.box((x + i, j * 5.7, 24.95), (0.53, 0.64, 1.12), "black")
    _container(s, x, 0, 22, "red", -90)
    # Service access and cargo staging. Slightly varied stacks keep the hook in silhouette.
    _tower(s, -16.7, -13.6, 0, 34.5, 3.5, 4.5, 7, "steel", "yellow", 0.24)
    for z in (9, 17, 25, 34.5):
        _platform(s, -16.7, -13.6, z, 4.16, 5.1)
    for cx, cy, color, above in (
        (-41, -13, "teal", "red"),
        (-41, -16, "blue", "ivory"),
        (-27, -16, "rust", None),
        (-27, -19, "orange", "blue"),
        (26, 16, "red", "teal"),
        (40, 16, "ivory", None),
        (26, 19, "orange", None),
        (40, 19, "teal", "blue"),
    ):
        _container(s, cx, cy, 0, color)
        if above:
            _container(s, cx, cy, 2.6, above)


def _mill(s):
    # Blast furnace with bustle main, twelve tuyeres and a glowing iron runner.
    x, y = -9, 3
    _drum(s, x, y, 0, 2.4, 12.2, "concrete", 24)
    _skin(
        s,
        x,
        y,
        [
            (2.4, 7.3, None),
            (4, 7.3, "black"),
            (8, 6.42, "steel"),
            (11, 6.42, "rust"),
            (17, 8.55, "dark"),
            (26, 8.55, "rust"),
            (45, 5.28, "rust"),
            (48, 5.28, "steel"),
            (53, 3.3, "dark"),
        ],
        24,
    )
    for z, r in (
        (4, 7.55),
        (10, 6.75),
        (16, 8.63),
        (21, 8.88),
        (24, 8.88),
        (27, 8.7),
        (33, 7.75),
        (39, 6.74),
        (45, 5.68),
        (48, 5.62),
    ):
        _drum(s, x, y, z, z + 0.52, r, "steel" if z != 10 else "amber", 24)
    for i in range(12):
        a = tau * i / 12
        b = a + tau / 12
        s.pipe(_radial(x, y, 13, 10.3, a), _radial(x, y, 13, 10.3, b), 1.03, "rust", n=10)
        _duct(s, [_radial(x, y, z, r, a) for z, r in ((13, 10.3), (7, 10.3), (7, 6.1))], 0.51, "silver", 8)
        s.box(_radial(x, y, 8.9, 10.3, a), (1.27, 1.32, 0.37), "steel", yaw=30 * i)
        s.box(_radial(x, y, 6, 6.96, a), (0.62, 0.65, 0.83), "hot", yaw=30 * i)
        s.beam(_radial(x, y, 26, 8.52, a), _radial(x, y, 45, 5.35, a), 0.23, "steel")
    _tower(s, x, y, 0, 53, 17, 17, 6, "steel", "dark", 0.67)
    for z in (18, 35.3, 52.8):
        _platform(s, x, y, z, 19.6, 19.6, "dark")
        for dx in (-7.5, 7.5):
            s.box((x + dx, y - 9.85, z - 0.54), (2.16, 0.32, 0.35), "amber")
    _drum(s, x, y, 52.8, 60, 3.42, "steel")
    _drum(s, x, y, 60, 63, 3.42, "rust", 20, 1.3)
    _drum(s, x, y, 63, 65.5, 1.4, "dark")
    for side in (-1, 1):
        _duct(
            s,
            [(x + side * 4, y, 45), (x + side * 7, y, 50), (x + side * 7, y, 65), (x, y, 69)],
            1.28,
            "rust",
            12,
        )
    for dx, mat in ((-1.5, "dark"), (1.5, "dark"), (0, "hot")):
        s.beam((x + dx, -3, 4), (x + dx, -23, 1.3), 1.43 if dx else 1.65, mat)
    _drum(s, x, -24, 0, 1.84, 3.4, "dark")
    _drum(s, x, -24, 1.84, 1.9, 3, "amber")
    # Dust catcher and gas main.
    _tower(s, 10, -10, 0, 17, 7.8, 7.8, 3, "steel", "steel")
    _drum(s, 10, -10, 5.1, 16, 1.1, "steel", 20, 5.1)
    _drum(s, 10, -10, 16, 32.5, 5.1, "rust")
    _drum(s, 10, -10, 32.5, 37, 5.1, "steel", 20, 2.4)
    _duct(s, [(x, y, 64), (x, y, 69), (10, -10, 46), (10, -10, 36)], 1.76, "steel", 12)
    for z in (17, 25, 31):
        _drum(s, 10, -10, z, z + 0.47, 5.37, "dark")
    _duct(s, [(10, -10, 24), (19, -10, 24), (19, -10, 8), (42, -10, 8), (42, 8, 8)], 1.53, "silver")
    for cx in (22, 30, 38):
        _tower(s, cx, -10, 0, 6.58, 2.6, 3.1, 2, "steel", "steel", 0.23)
    # Three refractory stoves linked by a hot blast header.
    for cx in (15, 28, 41):
        _drum(s, cx, 12, 0, 2, 5.73, "concrete")
        _drum(s, cx, 12, 2, 35, 4.93, "rust")
        s.ball((cx, 12, 35), (4.92, 4.92, 4.27), "steel", 16)
        for z in (4, 12, 21, 29, 35):
            _drum(s, cx, 12, z, z + 0.52, 5.17, "dark")
        _duct(s, [(cx, 12, 37), (cx, 12, 43.5), (cx, 3.2, 43.5), (cx, 3.2, 22)], 1.05, "rust")
        _drum(s, cx, 3.2, 35, 35.67, 1.34, "silver", 12)
        s.box((cx, 6.98, 7), (1.65, 0.3, 2.7), "black")
        s.box((cx, 6.8, 7), (1.1, 0.14, 1.9), "amber")
    s.pipe((0, 3.2, 22), (42, 3.2, 22), 1.38, "rust")
    for cx in (8, 21, 34):
        _tower(s, cx, 3.2, 0, 20.8, 3.1, 3.1, 3, "steel", "silver", 0.35)
    # Chimneys with white warning bands and dark flues.
    for cx, h in ((-41, 87), (-26, 74)):
        cy = 23
        _drum(s, cx, cy, 0, 4, 5.1, "concrete")
        _skin(
            s,
            cx,
            cy,
            [
                (4, 4.5, None),
                (h - 24, 2.48, "rust"),
                (h - 19, 2.41, "ivory"),
                (h - 14, 2.32, "red"),
                (h - 9, 2.24, "ivory"),
                (h - 4, 2.17, "red"),
                (h, 2.1, "dark"),
                (h, 1.82, "steel"),
                (h - 4, 1.82, "black"),
            ],
            20,
        )
        _drum(s, cx, cy, h - 4.5, h - 4, 1.84, "black")
        for dz in (26, 5):
            _drum(s, cx, cy, h - dz, h - dz + 0.52, 3.4, "steel")
        for side in (-1, 1):
            s.ball((cx + side * 2.79, cy, h - 4.36), (0.24, 0.24, 0.37), "hot", 8)
        _duct(s, [(cx, cy, 13), (cx, 15, 13), (cx, 15, 7), (cx, 1, 7)], 1.66, "dark")
    _hall(s, -35, -9, 28, 25, 17, "rust", "orange", 4, "amber")
    # Enclosed ore conveyor climbs from the charging shed to the furnace head.
    start, end = (33, -36, 9), (-9, 0, 58)
    _hall(s, 33, -36, 17, 13, 9, "steel", "rust", 2)
    _truss(s, start, end, 4.2, 3.4, 13, "rust", "yellow", 0.31)
    s.beam(start, end, 2.61, "dark")
    for t in (0.25, 0.46):
        cx, cy, h = _add(start, _diff(end, start), t)
        _tower(s, cx, cy, 0, h - 1.6, 3.7, 4, round(h / 6), "steel", "rust", 0.39)


def build(s, stage):
    factories = {
        "launch_site": _launch,
        "nuclear_plant": _nuclear,
        "pacific_harbor": _harbor,
        "steel_mill": _mill,
    }
    if stage not in factories:
        raise ValueError(f"Unknown industrial landmark: {stage}")
    factories[stage](s)
