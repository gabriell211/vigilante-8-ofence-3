"""Editable industrial fittings for placed XOBF structures, in each HEAD's local frame.

Landmark vertex numbers below refer to the supplied TMD meshes. Keeping the
overlays local lets repeated segments share a mesh and move with their source.
"""

import itertools
from collections import defaultdict
from math import ceil, cos, dist, hypot, pi, sin

from atelier import mesh, object_in, paint
from geometry import PAINT, Model, cross, unit


def _at(a, b, t):
    return tuple(x + t * (y - x) for x, y in zip(a, b))


def _up(p, h):
    return p[0], p[1], p[2] + h


def _center(points):
    return tuple(sum(c) / len(points) for c in zip(*points))


def _sides(points):
    return zip(points, points[1:] + points[:1])


def _rim(s, points, w, color):
    for a, b in _sides(points):
        s.beam(a, b, w, color)


def _stiffeners(s, piece, width=0.32, mat="dark"):
    """Follow open borders and true creases. Ignore UV seams and reversed copies."""
    v = piece.vertices.tolist()
    seen, normals = set(), defaultdict(list)
    for i, j, k in piece.faces:
        a, b, c = v[i], v[j], v[k]
        face = tuple(sorted(map(tuple, (a, b, c))))
        if face in seen:
            continue
        seen.add(face)
        n = cross([y - x for x, y in zip(a, b)], [y - x for x, y in zip(a, c)])
        if hypot(*n) < 0.01:
            continue
        for u, w in _sides(face):
            normals[min(u, w), max(u, w)].append(unit(n))
    for (a, b), nn in normals.items():
        if dist(a, b) < 5 * width:
            continue
        if len(nn) == 1 or any(abs(sum(x * y for x, y in zip(nn[0], n))) < 0.91 for n in nn[1:]):
            s.beam(a, b, width, mat)


def _rail(s, a, b, color="yellow", height=1.65):
    count = ceil(dist(a, b) / 3.6)
    for j in range(count + 1):
        c = _at(a, b, j / count)
        s.beam(c, _up(c, height), 0.14, "steel")
    for w, h, mat in (
        (0.22, 0.1, "dark"),
        (0.1, height * 0.5, "silver"),
        (0.16, height, color),
    ):
        s.beam(_up(a, h), _up(b, h), w, mat)


def _beacon(s, p, color="hot", height=1.9):
    cap = _up(p, height)
    s.pipe(_up(p, -0.16), cap, 0.21, "dark", 8, top=0.14)
    s.pipe(_up(cap, -0.23), cap, 0.48, "steel", 10)
    s.pipe(cap, _up(cap, 0.67), 0.38, color, 12, top=0.32)
    s.pipe(_up(cap, 0.67), _up(cap, 0.8), 0.38, "dark", 10)


def _brace(s, a, b, c, d, steps, width=0.29, mat="steel"):
    """Lattice between two corresponding chords (a,b) and (c,d)."""
    for i in range(steps):
        u, v = i / steps, (i + 1) / steps
        lo, hi = _at(a, b, u), _at(c, d, u)
        s.beam(lo, hi, width, mat)
        s.beam(lo, _at(c, d, v), width * 0.8, mat)
        s.beam(hi, _at(a, b, v), width * 0.8, mat)


def _ladder(s, a, b, outward):
    # Mount off the surface with steel stand-offs, including on tapered stacks.
    x, y, _ = unit((*outward[:2], 0))

    def point(t, side, depth=0.57):
        u, v, h = _at(a, b, t)
        return u + x * depth - y * side, v + y * depth + x * side, h

    for m in (-0.67, 0.67):
        s.beam(point(0, m), point(1, m), 0.14, "yellow")
        n = ceil(dist(a, b) / 4)
        for i in range(n + 1):
            s.beam(point(i / n, m, -0.12), point(i / n, m), 0.15, "steel")
    n = ceil(dist(a, b) / 0.55)
    for i in range(n):
        s.beam(point(i / n, -0.67), point(i / n, 0.67), 0.1, "silver")


def _gallery(s, loop, depth, color="yellow"):
    mid = _center(loop)
    outer = [_at(mid, p, 1 + depth / dist(p, mid)) for p in loop]
    for (a, b), (u, v) in zip(_sides(loop), _sides(outer)):
        s.face([a, u, v, b], "steel")
        s.beam(u, v, 0.37, "dark")
        s.beam(_up(a, -depth), u, 0.24, "steel")
        _rail(s, u, v, color)
    return outer


def _containment(s, v):
    """Fit two half-shells per reactor to the measured wall, eave and dome rows."""
    bottom, eave, crown = v[22][2], v[15][2], v[2][2]
    r = max(hypot(*p[:2]) for p in v[15:36]) + 0.33
    steps = 96

    def ring(radius, z):
        return [
            (
                radius * cos(pi * (0.5 + i / steps)),
                radius * sin(pi * (0.5 + i / steps)),
                z,
            )
            for i in range(steps + 1)
        ]

    def skin(lo, hi, color):
        for i in range(steps):
            s.face([lo[i], lo[i + 1], hi[i + 1], hi[i]], color)

    def band(z, h, radius, color):
        skin(ring(radius, z), ring(radius, z + h), color)

    def walkway(z, depth, lamps):
        base, edge = ring(r - 0.1, z), ring(r + depth, z)
        skin(edge, base, "steel")
        band(z - 0.56, 0.56, r + depth, "dark")
        band(z - 0.26, 0.21, r + depth + 0.04, "orange")
        for i in range(0, steps, 2):
            a, b = edge[i], edge[i + 2]
            _rail(s, a, b, "silver")
            s.beam(_up(base[i], -depth), a, 0.29, "steel")
            if i % 12 == 6:
                _beacon(s, a, lamps, 2.3)

    # The original wall has two textured skins sharing a plane. The inner shell
    # and sliding door remain untouched inside the replacement pressure jacket.
    skin(ring(r, bottom), ring(r, eave), "concrete")
    skin(ring(r - 3.5, bottom), ring(r, bottom), "dark")
    for z, h, radius, color in (
        (bottom, 3.3, r + 0.16, "dark"),
        (bottom + 3.3, 1.0, r + 0.2, "orange"),
        (eave - 10.2, 9.9, r + 0.17, "steel"),
        (eave - 10.2, 0.7, r + 0.31, "dark"),
        (eave - 9.5, 0.62, r + 0.32, "orange"),
        (eave - 7.6, 4.75, r + 0.3, "glass"),
        (eave - 5.5, 0.24, r + 0.39, "silver"),
        (eave - 2.95, 0.41, r + 0.42, "steel"),
    ):
        band(z, h, radius, color)
    for k in range(1, 7):
        band(bottom + (eave - bottom - 10) * k / 7, 0.28, r + 0.09, "steel")
    for i, (a, b) in enumerate(zip(ring(r + 0.23, bottom)[:-1], ring(r + 0.23, eave))):
        if i % 4 == 0:
            s.beam(a, b, 0.59, "steel")
        else:
            s.beam(_up(b, -8), _up(b, -2.45), 0.34, "dark")
        if i % 16 == 8:
            for j, col in ((-1, "silver"), (1, "dark")):
                u, w = ring(r + 0.92, bottom)[i + j], ring(r + 0.92, eave - 10)[i + j]
                s.pipe(u, w, 0.58, col)
                for k in range(9):
                    p = _at(u, w, k / 9)
                    s.pipe(p, _up(p, 0.61), 0.82, "steel", 10)
            _ladder(s, a, b, a)
    walkway(bottom + 0.62, 3.7, "amber")
    walkway(eave - 1.45, 2.8, "hot")
    # Interpolate the measured radii with a convex crown, keeping clear of the
    # low-poly roof inside. The half-arc endpoints meet the rotated other half.
    profile = [
        (r, eave),
        (hypot(*v[8][:2]) + 0.43, v[8][2]),
        (hypot(*v[0][:2]) + 0.44, v[0][2]),
        (0, crown + 0.45),
    ]
    last = ring(*profile[0])
    for j, (a, b) in enumerate(itertools.pairwise(profile)):
        for k in range(1, 9):
            t = k / 8
            radius, z = _at(a, b, t)
            z += (10, 5.6, 4.8)[j] * t * (1 - t)
            current = ring(radius, z)
            skin(last, current, "ivory")
            for i in range(0, steps, 8):
                s.beam(last[i], current[i], 0.29, "silver")
            if k == 8 and radius:
                for u, w in itertools.pairwise(current):
                    s.beam(u, w, 0.43, "steel")
            last = current
    # Position the existing door's lintel, warning strips and recessed lamps.
    a, b = v[25], v[26]
    for p in (a, b):
        s.beam(_up(p, -25.9), p, 0.93, "dark")
        for j in range(6):
            s.beam(_up(p, -24 + 3 * j), _up(p, -22.6 + 3 * j), 1.0, "yellow")
    for t in (0.16, 0.5, 0.84):
        x, y, z = _at(a, b, t)
        s.box((x - 1.35, y, z - 1.5), (2.8, 4.9, 0.78), "dark")
        s.box((x - 2.7, y, z - 1.76), (0.42, 4.5, 0.55), "light")


def _stack(s, lower, upper):
    def row(t):
        return [_at(a, b, t) for a, b in zip(lower, upper)]

    for t in (0.05, 0.26, 0.47, 0.68, 0.9, 0.98, 1.0):
        _rim(s, row(t), 0.51 if t > 0.89 else 0.33, "rust" if t < 0.9 else "steel")
    for a, b in zip(lower, upper):
        s.beam(a, b, 0.19, "dark")
    deck = _gallery(s, row(0.82), 1.8)
    _beacon(s, deck[0], "hot", dist(lower[0], upper[0]) * 0.18 + 0.8)
    a, b = _center(lower[:2]), _center(upper[:2])
    _ladder(s, a, b, tuple(u - v for u, v in zip(a, _center(lower))))
    lip = [_up(p, 0.33) for p in upper]
    for (a, b), (u, w) in zip(_sides(upper), _sides(lip)):
        s.face([a, b, w, u], "dark")
    s.face(lip, "black")
    _rim(s, lip, 0.38, "dark")


def _steel(s, name, v):
    if name in ("Segment", "Middle"):
        for i in (72, 80) if name == "Segment" else (76, 84):
            _stack(s, [v[i + j] for j in (2, 3, 5, 7)], [v[i + j] for j in (0, 1, 4, 6)])
    elif name == "Furnace2":
        _stack(
            s,
            [v[i] for i in (14, 15, 17, 19, 21)],
            [v[i] for i in (12, 13, 16, 18, 20)],
        )
        _gallery(s, [v[i] for i in (0, 3, 2, 1)], 1.6)
        for a, b in ((4, 5), (7, 6), (8, 9), (10, 11)):
            _beacon(s, v[a], "amber", 0.75)
            s.pipe(v[b], v[a], 0.44, "rust")
    elif name == "Furnace1":
        # Hoods, elbow collars and the two existing decks of the blast furnace.
        for row in (
            (0, 1, 4, 6, 8, 10),
            (12, 13, 14, 15, 16, 17),
            (22, 23, 27, 26, 25, 24),
            (28, 29, 33, 32, 31, 30),
            (46, 47, 51, 50, 49, 48),
        ):
            _rim(s, [v[i] for i in row], 0.52, "steel")
        for row in ((52, 54, 55, 53), (34, 40, 43, 37)):
            deck = _gallery(s, [v[i] for i in row], 1.64)
            for i in (0, 2):
                _beacon(s, deck[i], "amber")
        for i, j, k, l in ((34, 40, 35, 41), (37, 43, 36, 44), (40, 43, 41, 44)):
            _brace(s, v[i], v[j], v[k], v[l], 2, 0.42, "rust")
        for i, j in ((38, 52), (39, 53), (42, 54), (45, 55)):
            s.pipe(v[i], v[j], 0.47, "silver")
        for a, b in ((18, 23), (19, 25), (20, 26), (21, 27)):
            s.beam(v[a], v[b], 0.24, "steel")
        for t in (0.23, 0.49, 0.76):
            _rim(
                s,
                [_at(v[i], v[j], t) for i, j in ((18, 23), (21, 27), (20, 26), (19, 25))],
                0.51,
                "dark",
            )
        for a, b in _sides([v[i] for i in (0, 1, 4, 6, 8, 10)]):
            s.beam(_up(a, -0.55), _up(b, -0.55), 0.49, "hot")
    elif name == "Platform":
        for i, j in ((2, 7), (3, 6)):
            _rail(s, v[i], v[j])


def _pipe(s, v, start, end, radius):
    a, b = _center([v[i] for i in start]), _center([v[i] for i in end])

    def sleeve(t, width, r, color):
        h = width / (2 * dist(a, b))
        s.pipe(_at(a, b, t - h), _at(a, b, t + h), radius * r, color, 32)

    for t in (0.08, 0.5, 0.92):
        sleeve(t, 0.27 * radius, 1.065, "steel")
        sleeve(t, 0.11 * radius, 1.11, "dark")
        for sign in (-1, 1):
            sleeve(t + sign * 0.094 * radius / dist(a, b), 0.042 * radius, 1.09, "orange")
    i = max(range(len(start)), key=lambda j: v[start[j]][2])
    s.pipe(v[start[i]], v[end[i]], radius * 0.077, "silver", 8)


def _nuclear(s, name, v):
    if name == "CoolStack":
        _gallery(s, [v[i] for i in (0, 1, 4, 6)], 1.1)
        _rim(s, v[20:26], 0.43, "red")
    elif name == "LPipe":
        _pipe(s, v, [2, 3, 5, 7, 9, 11], [0, 1, 4, 6, 8, 10], 3.33)
        _pipe(s, v, [8, 10, 12, 13, 15, 17], [22, 23, 18, 19, 20, 21], 3.33)
    elif name == "ElecrTower":
        for (i, j), (k, l) in _sides([(1, 0), (10, 9), (13, 12), (2, 3)]):
            _brace(s, v[i], v[j], v[k], v[l], 4)
        for i in (23, 56):
            _beacon(s, v[i])
        for i in (15, 16, 17, 19):
            a = v[i]
            s.pipe(a, _up(a, -3), 0.19, "steel", 8)
            for j in range(7):
                p = _up(a, -0.34 * j - 0.65)
                s.pipe(p, _up(p, 0.22), 0.48, "glass", 8)
    elif name.startswith("NPlant_Wall"):
        _wall(s, v)
    elif name == "ContBuilding":
        _containment(s, v)


def _wall(s, v):
    high = max(p[2] for p in v)
    upper = [p for p in v if p[2] == high]
    if len(upper) < 2:
        return
    a, b = max(
        ((p, q) for p in upper for q in upper if p != q and min(abs(p[0] - q[0]), abs(p[1] - q[1])) < 0.13),
        key=lambda pq: dist(*pq),
        default=(None, None),
    )
    if a and dist(a, b) > 10:
        _rail(s, a, b)
        _beacon(s, _at(a, b, 0.5), "amber")


def _factory(s, key, item):
    name = item.source.name
    piece = item.pieces[0]
    v = list(map(tuple, piece.vertices.tolist()))
    if name in ("SFence", "NFence", "NFence_Long", "Railing", "Lamp"):
        _utilities(s, name, v)
        return
    if name not in (
        "ContBuilding",
        "LPipe",
        "Silo",
        "Pipe",
        "PipeEnd",
        "GroundPipe_Segment",
    ):
        _stiffeners(s, piece)
    if key == "steel_mill":
        _steel(s, name, v)
    elif key == "nuclear_plant":
        _nuclear(s, name, v)
    elif key == "alaskan_pipeline":
        _alaska(s, name, v)
    elif key == "pacific_harbor":
        _harbor(s, name, v, item.pieces)


def _utilities(s, name, v):
    low, high = min(p[2] for p in v), max(p[2] for p in v)
    if name == "Lamp":
        foot = _center([p for p in v if p[2] == low])
        s.pipe(foot, _up(foot, high - low - 0.3), 0.36, "steel", 10, top=0.16)
        h = min(p[2] for p in v if p[2] > high - 1.1)
        for side in (-1, 1):
            s.box((side * 1.12, 0, h - 0.07), (1.39, 1.43, 0.31), "dark")
            s.box((side * 1.12, 0, h - 0.26), (1.28, 1.25, 0.12), "light")
        return
    x, y, _ = zip(*v)
    if max(x) - min(x) > max(y) - min(y):
        a, b = (min(x), 0, low), (max(x), 0, low)
    else:
        a, b = (0, min(y), low), (0, max(y), low)
    _rail(s, a, b, "steel", high - low)
    if name != "Railing":
        count = ceil(dist(a, b) / 4.5)
        for j in range(count):
            p, q = _at(a, b, j / count), _at(a, b, (j + 1) / count)
            s.beam(p, _up(q, high - low), 0.08, "steel")
            s.beam(q, _up(p, high - low), 0.08, "steel")


def _effects(item, parent):
    """The source engine adds glow over the image. Its beam proxies cast solid
    shadows in Cycles. Retain each original for editing, but skip the proxies."""
    name = item.source.name
    fx = {
        "CoolStack": (1,),
        "Lighthouse": (1,),
        "CraneSmall": (4,),
        "Lamp": (1, 2, 3, 4),
        "CraneLarge": (1,),
    }
    if name not in fx:
        return
    for index in fx[name]:
        if index >= len(item.pieces):
            continue
        part = item.pieces[index]
        for child in parent.children:
            if child.type != "MESH" or not child.name.startswith(name + " · " + part.label):
                continue
            if name == "CraneLarge":
                # Both lamp cones share a TMD with the carriage. Mask only
                # their disconnected end faces before evaluating the bevel.
                if len(part.vertices) != 30 or len(part.faces) != 45:
                    continue
                group = child.vertex_groups.new(name="Carro sem cones de projeção")
                group.add(list(range(4, 26)), 1.0, "REPLACE")
                mod = child.modifiers.new("Ocultar cones de projeção", "MASK")
                mod.vertex_group = group.name
                child.modifiers.move(len(child.modifiers) - 1, 0)
            else:
                child.hide_render = child.hide_viewport = True
                child["efeito"] = "Projeção original"


def industrial(world, roots, group):
    """Add linked meshes per configuration, retaining the original transforms."""
    if world.key not in (
        "steel_mill",
        "nuclear_plant",
        "alaskan_pipeline",
        "pacific_harbor",
    ):
        return
    cache, materials = {}, {}
    for item, parent in zip(world.structures, roots, strict=True):
        p = item.source
        if item.junction or p.name.startswith(
            ("Tree", "Bush", "Sign", "Orca", "Barrels", "Window", "weighSign")
        ):
            continue
        _effects(item, parent)
        key = p.name, p.config
        if key not in cache:
            s = Model()
            _factory(s, world.key, item)
            cache[key] = None
            if s.faces:
                palette = list(dict.fromkeys(s.paints))
                for mat in palette:
                    if mat not in materials:
                        materials[mat] = paint("Oficina · " + mat, *PAINT[mat])
                # Neighbouring extrusions often share a cap or a post.
                faces = {tuple(sorted(f)): (f, palette.index(m)) for f, m in zip(s.faces, s.paints)}
                polygons, indices = zip(*faces.values())
                cache[key] = mesh(
                    f"Oficina · {p.name} C{p.config}",
                    s.verts,
                    polygons,
                    [materials[m] for m in palette],
                    indices,
                )
        if cache[key] is not None:
            obj = object_in(group, cache[key], f"Montagem · {p.name} · {p.object_id}")
            obj.parent = parent


def _silo(s, v):
    # Stop the safety rail at each cardinal landing, clear of connecting ramps.
    roof = [v[i] for i in (0, 1, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22)]
    base = [v[i] for i in (2, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23)]
    for t, w, col in (
        (0.06, 0.53, "dark"),
        (0.12, 0.33, "rust"),
        (0.43, 0.25, "steel"),
        (0.76, 0.25, "steel"),
        (0.91, 0.6, "orange"),
        (0.95, 0.34, "dark"),
        (1.0, 0.51, "silver"),
    ):
        _rim(s, [_at(a, b, t) for a, b in zip(base, roof)], w, col)
    for i, (a, b) in enumerate(_sides(roof)):
        if i % 3 != 2:
            _rail(s, a, b, "orange")
        if i % 3 == 1:
            _beacon(s, a, "amber")
        s.beam(a, base[i], 0.36, "steel")
        s.beam(a, v[24], 0.145, "steel")
        if i in (1, 7):
            # Off-axis vent, capped riser and an external line down the shell.
            mid = _at(a, b, 0.5)
            vent = _at(v[24], mid, 0.76)
            for z, h, r, col in (
                (0, 0.5, 1.88, "dark"),
                (0.5, 2.5, 1.4, "steel"),
                (3, 0.27, 1.75, "rust"),
                (3.27, 0.52, 1.32, "dark"),
                (3.79, 0.38, 1.91, "snow"),
            ):
                s.pipe(_up(vent, z), _up(vent, z + h), r, col, 24)
            bend = _up(_at(v[24], mid, 1.045), 1.05)
            s.pipe(_up(vent, 1.05), bend, 0.52, "silver")
            foot = _up(bend, base[i][2] - bend[2])
            s.pipe(foot, bend, 0.52, "silver")
            for t in (0.2, 0.46, 0.72, 0.91):
                p = _at(foot, bend, t)
                s.pipe(p, _up(p, 0.35), 0.73, "dark")
                s.beam(p, _at(p, (0, 0, p[2]), 0.063), 0.4, "steel")
        if i == 3:
            _ladder(s, _at(base[i], base[i + 1], 0.5), _at(a, b, 0.5), _at(a, b, 0.5))


def _alaska(s, name, v):
    if name == "Silo":
        _silo(s, v)
    elif name in ("SiloCatwalk", "SiloRamp"):
        for i, j, k, l in ((0, 3, 11, 10), (2, 1, 8, 9)):
            a, b, c, d = v[i], v[j], v[k], v[l]
            _brace(s, a, b, c, d, ceil(dist(a, b) / 5), 0.19)
            s.beam(c, d, 0.32, "orange")
            s.beam(_up(c, 0.19), _up(d, 0.19), 0.15, "snow")
            s.pipe(_up(a, -0.76), _up(b, -0.76), 0.45, "rust")
            _beacon(s, d, "amber", 0.67)
    elif name in ("Pipe", "PipeEnd"):
        _pipe(s, v, [0, 1, 4, 6, 8, 10], [2, 3, 5, 7, 9, 11], 6.6)
        for a, b in ((1, 3), (6, 7)):
            s.pipe(v[a], v[b], 0.2, "silver", 8)
    elif name == "GroundPipe_Segment":
        _pipe(s, v, [8, 9, 12, 14, 16, 18], [10, 11, 13, 15, 17, 19], 1.15)
    elif name == "SphereTank":
        _gallery(s, [v[i] for i in (12, 11, 13, 14, 15, 16, 17, 18, 19, 20)], 1.41, "orange")
        s.pipe(v[2], _up(v[2], 1.1), 1.55, "steel", 16)
        _beacon(s, _up(v[2], 1.1))
    elif name in ("OilPump", "PipeSupport", "Tower", "Buoy"):
        _beacon(s, max(v, key=lambda p: p[2]), "hot" if name != "PipeSupport" else "amber")


def _gantry(s, v):
    # The boom has a triangular cross-section that tapers twice before the tip.
    for left, right in _sides([72, 73, 71]):
        s.beam(v[left], v[right], 0.53, "yellow")
    for back, front in (
        ((69, 68, 70), (75, 78, 74)),
        ((75, 78, 74), (77, 79, 76)),
        ((77, 79, 76), (72, 73, 71)),
    ):
        length = dist(v[back[0]], v[front[0]])
        for i in (0, 1):
            a, b, c, d = v[back[i]], v[front[i]], v[back[2]], v[front[2]]
            _brace(s, a, b, c, d, ceil(length / 8), 0.41, "yellow")
            _rail(s, a, b)
        s.pipe(c, d, 0.43, "steel")
    for i, j, k, l in (
        (3, 1, 5, 6),
        (13, 12, 15, 16),
        (23, 25, 24, 26),
        (35, 37, 36, 38),
        (1, 8, 6, 9),
        (12, 18, 16, 19),
        (25, 28, 26, 29),
        (37, 40, 38, 41),
    ):
        _brace(s, v[i], v[j], v[k], v[l], 4, 0.41, "yellow")
    for i in (72, 73, 77, 79, 68, 69):
        s.pipe(v[i], v[44], 0.148, "steel", 8)
    for i in (44, 72, 73):
        _beacon(s, v[i])
    deck = _gallery(s, [v[i] for i in (60, 61, 67, 64)], 1.8)
    for a in deck:
        _beacon(s, a, "amber")
    for a, b in ((v[62], v[66]), (v[62], v[63]), (v[66], v[65])):
        for j in range(4):
            p = _at(a, b, (j + 0.5) / 4)
            s.box(_up(p, -0.29), (2.36, 1.31, 0.62), "dark")
            s.box(_up(p, -0.63), (2.14, 1.07, 0.18), "light")
    _ladder(s, v[3], v[8], (-1, 0, 0))
    _ladder(s, v[13], v[18], (1, 0, 0))


def _derrick(s, v, pieces):
    for lo, hi in (
        ((2, 5, 15, 23), (3, 4, 14, 22)),
        ((3, 4, 14, 22), (7, 8, 17, 25)),
        ((7, 8, 17, 25), (10, 11, 19, 27)),
    ):
        for (a, b), (c, d) in zip(_sides(lo), _sides(hi)):
            _brace(s, v[a], v[c], v[b], v[d], 1, 0.3, "yellow")
    _stiffeners(s, pieces[1], 0.23)
    arm = pieces[2].vertices.tolist()
    for lower in ((2, 0, 4, 6, 8, 10), (1, 3, 5, 7, 9, 11)):
        upper = (13, 12, 14, 15, 16, 17)
        for i in range(5):
            a, b, c, d = [arm[j] for j in (lower[i], lower[i + 1], upper[i], upper[i + 1])]
            s.beam(a, b, 0.34, "yellow")
            _brace(s, a, b, c, d, 2, 0.22, "steel")
    hook = pieces[3].vertices.tolist()
    for a, b in ((30, 32), (36, 38)):
        s.pipe(hook[a], hook[b], 0.125, "dark", 8)
    _beacon(s, arm[17])


def _harbor(s, name, v, pieces):
    if name == "CraneLarge":
        _gantry(s, v)
    elif name == "CraneSmall":
        _derrick(s, v, pieces)
    elif name == "Lighthouse":
        _gallery(s, v[37:43], 1.32, "red")
        for (a, b), (c, d) in zip(_sides(v[43:49]), _sides(v[49:55])):
            for t in (0, 0.25, 0.5, 0.75):
                s.beam(_at(a, b, t), _at(c, d, t), 0.43, "dark")
            s.beam(_at(a, c, 0.5), _at(b, d, 0.5), 0.46, "light")
        _beacon(s, v[55], "hot", 3.3)
    elif name == "Container_1":
        for i, j, k, l in ((0, 1, 4, 5), (2, 3, 6, 7)):
            for m in range(1, 18):
                s.beam(_at(v[i], v[j], m / 18), _at(v[k], v[l], m / 18), 0.14, "steel")
        for i, j, k, l in ((0, 2, 4, 6), (1, 3, 5, 7)):
            for t in (0.24, 0.76):
                s.pipe(_at(v[i], v[j], t), _at(v[k], v[l], t), 0.12, "silver", 8)
    elif name.startswith(("Wrhs", "Warehouse", "Fact")):
        _wall(s, v)
    elif name == "Buoy":
        _beacon(s, max(v, key=lambda p: p[2]), "hot")
