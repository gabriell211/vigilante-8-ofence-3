"""Coachwork and equipment for the six large vehicles from the supplied OBJ set.

The front and rear TMD groups share an origin. Keep them in that coordinate
system until welded. Axles and trim below are authored in metres for each hull.
"""

from math import cos, pi, sin
from types import SimpleNamespace

import geometry as g  # isort: split

import bmesh
import rolling
from mathutils import Vector

# TMD sections, uniform scale, origin above pavement, enamel and accent.
_SPECS = {
    "blue_burro_bus": ((6, 8), 7.1, 0.62, (0.025, 0.135, 0.43), (0.77, 0.72, 0.57)),
    "grubb_dual_loader": ((2, 8), 3.5, 0.65, (0.049, 0.248, 0.125), (0.85, 0.47, 0.055)),
    "livingston_truck": ((0, 7), 3.5, 0.83, (0.39, 0.023, 0.017), (0.78, 0.45, 0.133)),
    "samson_tow_truck": ((3, 10), 3.45, 0.58, (0.72, 0.135, 0.022), (0.855, 0.664, 0.224)),
    "wapiti_4wd": ((2, 6), 3.4, 0.53, (0.068, 0.172, 0.165), (0.55, 0.34, 0.118)),
    "xanadu_rv": ((0, 7), 6.3, 0.56, (0.735, 0.655, 0.503), (0.451, 0.094, 0.029)),
}
_SIDES = (-1, 1)
_UP = (0, 0, 1)
_REAR = (1, 0, 0)


def _finish(key):
    def m(name, *args, **kwargs):
        return g.material(key + "_" + name, *args, **kwargs)

    _, _, _, body, accent = _SPECS[key]
    return SimpleNamespace(
        paint=m("enamel", body, 0.37, 0.245, 0.6),
        accent=m("stripe", accent, 0.20, 0.24, 0.45),
        glass=m("smoked glass", (0.015, 0.043, 0.060), 0.43, 0.204, 0.36),
        rubber=m("EPDM", (0.009, 0.010, 0.011), 0.03, 0.52),
        iron=m("graphite", (0.038, 0.043, 0.046), 0.62, 0.38),
        alloy=m("machined aluminum", (0.45, 0.455, 0.44), 0.84, 0.245),
        chrome=m("chrome", (0.65, 0.69, 0.71), 0.945, 0.148),
        lamp=m("quartz headlight", (0.76, 0.75, 0.59), 0.30, 0.185, 0.8, (1.25, 0.91, 0.60)),
        brake=m("tail lens", (0.469, 0.005, 0.003), 0.26, 0.19, 0.84, (0.18, 0.002, 0.001)),
        amber=m("indicator", (0.925, 0.217, 0.007), 0.13, 0.17, 0.76, (0.54, 0.102, 0.002)),
        white=m("ivory", (0.79, 0.76, 0.664), 0.15, 0.27, 0.39),
    )


def _body(key, groups, p):
    ids, scale, lift, *_ = _SPECS[key]
    all_v, all_f = [], []
    for group_id in ids:
        vertices, faces = groups[group_id]
        start = len(all_v)
        all_v.extend(vertices)
        all_f.extend(tuple(i + start for i in face) for face in faces)
    mx, _, mz = [(min(col) + max(col)) / 2 for col in zip(*all_v)]
    points = [((mz - z) * scale, (mx - x) * scale, lift + y * scale) for x, y, z in all_v]
    obj = g.mesh(key + "_TMD_body", points, all_f, p.paint, bevel=0.009, segments=3)
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.dissolve_limit(bm, angle_limit=0.006, edges=list(bm.edges), verts=list(bm.verts))
    # The RV includes loose vertices above the roof. Keep those only in the
    # source collection so the render frame matches the exported mesh.
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    for face in bm.faces:
        face.smooth = False
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate()
    mesh.update()
    obj["source_tmd"] = ",".join(str(i) for i in ids)
    return ids


def _chassis(p, axles, track, radius, width, style):
    g.box(
        "Ladder chassis",
        ((axles[0] + axles[-1]) / 2, 0, radius + 0.032),
        (axles[-1] - axles[0] + 0.86, track * 1.31, 0.28),
        p.iron,
        0.048,
    )
    for j, x in enumerate(axles):
        label = "F" if j == 0 else ("R" if j == len(axles) - 1 else "M")
        g.drum("Drive axle", (x, 0, radius), 0.116, track * 2, p.iron, sides=18)
        g.drum("Differential", (x, 0, radius), 0.193, 0.34, p.iron, sides=24, bevel=0.042)
        for side, letter in ((-1, "L"), (1, "R")):
            rolling.wheel(label + letter, x, side * track, radius, width, style)


def build(key, groups):
    p = _finish(key)
    ids = _body(key, groups, p)
    axles, track, radius, width, style = {
        "blue_burro_bus": ((-3.624, 1.25, 2.38), 1.069, 0.476, 0.358, "truck"),
        "grubb_dual_loader": ((-2.61, 1.33, 2.56), 1.051, 0.533, 0.392, "truck"),
        "livingston_truck": ((-2.67, 1.59, 2.79), 1.01, 0.525, 0.395, "truck"),
        "samson_tow_truck": ((-1.92, 1.828), 0.964, 0.444, 0.335, "truck"),
        "wapiti_4wd": ((-1.58, 1.49), 0.925, 0.408, 0.31, "offroad"),
        "xanadu_rv": ((-2.26, 1.066), 1.063, 0.401, 0.298, "classic"),
    }[key]
    _chassis(p, axles, track, radius, width, style)
    details = {
        "blue_burro_bus": _bus,
        "grubb_dual_loader": _loader,
        "livingston_truck": _tractor,
        "samson_tow_truck": _tow,
        "wapiti_4wd": _wagon,
        "xanadu_rv": _camper,
    }
    details[key](p)
    return list(ids)


def _panel(points, normal, thickness, mat, name="Panel", radius=0.008):
    front = [Vector(point) for point in points]
    return g.solid(name, [v - Vector(normal) * thickness for v in front], front, mat, radius)


def _window(p, corners, normal, rail=False):
    points = [Vector(c) for c in corners]
    middle = sum(points, Vector()) / len(points)
    n = Vector(normal)
    # Deep side returns keep flat glass seated on the original tapered hull.
    _panel(points, n, 0.112, p.rubber, "Window seal", 0.013)
    rim = [v.lerp(middle, 0.058) + n * 0.009 for v in points]
    _panel(rim, n, 0.016, p.glass, "Tinted glass", 0.006)
    g.pipe("Bright reveal", points, 0.010, p.alloy, 8, True)
    if rail:
        g.pipe("Slider rail", [rim[0].lerp(rim[-1], 0.57), rim[1].lerp(rim[2], 0.57)], 0.013, p.alloy, 8)


def _side_window(p, s, x1, x2, z1, z2, y1, y2=None, offset=0, rail=False):
    if y2 is None:
        y2 = y1
    _window(
        p,
        [(x1, s * y1, z1), (x2, s * y1, z1), (x2, s * y2, z2), (x1 + offset, s * y2, z2)],
        (0, s, 0),
        rail,
    )


def _screen(p, x1, x2, z1, z2, w1, w2, back=False, split=True, wrap=0.0):
    n = 1 if back else -1

    def bottom(f):
        return Vector((x1 - n * abs(f) * wrap, w1 * f, z1))

    def top(f):
        return Vector((x2 - n * abs(f) * wrap, w2 * f, z2))

    if wrap and split:
        for a, b in ((-1, 0), (0, 1)):
            _window(p, [bottom(a), bottom(b), top(b), top(a)], (n, 0, 0))
    else:
        _window(p, [(x1, -w1, z1), (x1, w1, z1), (x2, w2, z2), (x2, -w2, z2)], (n, 0, 0))
        wrap = 0

    if split:
        g.pipe("Windscreen divider", [(x1 + n * 0.018, 0, z1), (x2 + n * 0.018, 0, z2)], 0.021, p.alloy, 8)
    if back:
        return
    for s in _SIDES:
        pivot = bottom(0.76 * s) + Vector((-0.036, 0, -0.045))
        edge = bottom(0.82 * s).lerp(top(0.82 * s), 0.095) + Vector((-0.037, 0, 0))
        tip = bottom(0.13 * s).lerp(top(0.13 * s), 0.224) + Vector((-0.037, 0, 0))
        g.pipe("Wiper", [edge, tip], 0.016, p.rubber, 8)
        g.pipe("Wiper arm", [pivot, edge.lerp(tip, 0.46)], 0.012, p.iron, 8)


def _mirror(p, s, x, y, z, size=0.85):
    w = 0.235 * size
    h = 0.42 * size
    a = (x + 0.02, s * (y + 0.24 * size), z)
    for delta in (-0.32, 0.32):
        g.pipe(
            "Mirror bracket",
            [
                (x + 0.16, s * (y - 0.09), z + delta * h),
                (x, s * (y + 0.13 * size), z + delta * h),
                (x, a[1], z + delta * h),
            ],
            0.017,
            p.alloy,
            8,
        )
    g.box("Mirror shell", a, (0.104, w, h), p.iron, 0.042)
    g.box("Mirror glass", (x + 0.076, a[1], z), (0.017, w - 0.021, h - 0.022), p.chrome, 0.008)


def _lamp(p, x, y, z, r, material=None, back=False):
    d = 1 if back else -1
    axis = (d, 0, 0)
    g.drum("Lamp bucket", (x - d * 0.051, y, z), r, 0.203, p.chrome, axis, 28, 0.012)
    g.drum("Lamp seal", (x + d * 0.052, y, z), r * 0.884, 0.011, p.rubber, axis, 28)
    g.drum("Prismatic lens", (x + d * 0.063, y, z), r * 0.806, 0.024, material or p.lamp, axis, 28, 0.009)


def _grille(p, x, z, width, height, count=8, vertical=False):
    g.box("Radiator surround", (x, 0, z), (0.104, width, height), p.chrome, 0.042)
    g.box("Recess", (x - 0.056, 0, z), (0.019, width - 0.079, height - 0.079), p.rubber, 0.009)
    for j in range(count):
        q = (j + 0.5) / count - 0.5
        if vertical:
            pos = (x - 0.068, q * (width - 0.078), z)
            size = (0.024, 0.018, height - 0.072)
        else:
            pos = (x - 0.068, 0, z + q * (height - 0.074))
            size = (0.024, width - 0.074, 0.017)
        g.box("Cooling slat", pos, size, p.alloy, 0.006, segments=2)


def _bumper(p, x, z, w, height=0.24, back=False):
    d = 1 if back else -1
    g.box("Bumper", (x, 0, z), (0.22, w, height), p.alloy, 0.052)
    for s in _SIDES:
        g.box(
            "Bumper mount",
            (x - d * 0.138, s * w * 0.287, z),
            (0.291, 0.182, height * 0.629),
            p.iron,
            0.023,
        )
    g.box("Impact strip", (x + d * 0.109, 0, z + 0.018), (0.03, w - 0.082, 0.058), p.rubber, 0.014)
    for s in _SIDES:
        g.box("End cap", (x, s * (w / 2 - 0.053), z), (0.224, 0.123, height + 0.011), p.iron, 0.034)
        for t in (0.17, 0.34):
            g.drum("Fastener", (x + d * 0.116, s * w * t, z + 0.015), 0.017, 0.014, p.chrome, (d, 0, 0), 6)


def _handle(p, x, s, y, z):
    g.box("Escutcheon", (x, s * y, z), (0.174, 0.023, 0.052), p.iron, 0.011)
    g.box("Door handle", (x, s * (y + 0.021), z + 0.009), (0.172, 0.029, 0.027), p.chrome, 0.011)


def _beacon(p, x, y, z, r=0.1):
    g.drum("Beacon foot", (x, y, z), r * 1.16, 0.067, p.iron, _UP, 24, 0.012)
    g.drum("Beacon", (x, y, z + r * 0.89), r, r * 1.34, p.amber, _UP, 24, 0.025)
    g.drum("Beacon ring", (x, y, z + 0.049), r * 1.043, 0.018, p.alloy, _UP, 24)


def _arch(p, x, y, r, s, material=None):
    pts = [(x + r * cos(i * pi / 24), y * s, r - 0.022 + r * sin(i * pi / 24)) for i in range(25)]
    g.pipe("Arch molding", pts, 0.034, material or p.iron, 8)


def _marker(p, x, y, z, mat):
    g.box("Marker bezel", (x, y, z), (0.14, 0.075, 0.064), p.iron, 0.024)
    g.box("Marker lamp", (x, y, z + 0.014), (0.135, 0.089, 0.043), mat, 0.018)


def _bus(p):
    _screen(p, -4.772, -4.657, 1.60, 2.531, 0.966, 0.943, wrap=0.073)
    _screen(p, 4.768, 4.61, 1.59, 2.15, 0.674, 0.654, back=True, wrap=0.094)
    _bumper(p, -4.703, 0.457, 2.178)
    _bumper(p, 4.638, 0.46, 2.08, back=True)
    _grille(p, -4.694, 0.931, 0.97, 0.395, 6)
    g.box("Engine bay", (4.658, 0, 0.93), (0.113, 1.191, 0.628), p.iron, 0.044)
    for z in g.series(0.703, 1.143, 8):
        g.box("Vent slat", (4.722, 0, z), (0.023, 1.127, 0.025), p.alloy, 0.01)
    g.box("Destination board", (-4.594, 0, 2.716), (0.192, 1.54, 0.258), p.rubber, 0.052)
    g.text_mesh(
        "Destination", "BLUE BURRO", (-4.692, 0, 2.714), (0, -1, 0), _UP, 0.163, p.accent, spacing=1.36
    )
    g.box("Roof cap", (-0.475, 0, 3.009), (7.327, 1.708, 0.064), p.accent, 0.031)
    for z in (-0.73, -0.51, -0.29, 0, 0.29, 0.51, 0.73):
        g.pipe("Roof stiffener", [(-4.061, z, 3.044), (3.085, z, 3.044)], 0.013, p.alloy)
    for s in _SIDES:
        _mirror(p, s, -4.18, 1.24, 2.025)
        _lamp(p, -4.688, s * 0.72, 1.035, 0.14)
        _lamp(p, -4.684, s * 0.72, 1.345, 0.078, p.amber)
        _lamp(p, 4.652, s * 0.686, 1.072, 0.125, p.brake, True)
        _lamp(p, 4.652, s * 0.686, 1.357, 0.092, p.amber, True)
        for i in range(9):
            x = -4.17 + i * 0.839
            _side_window(p, s, x, x + 0.767, 1.632, 2.504, 1.267, rail=True)
        _window(
            p,
            [
                (3.38, 1.265 * s, 1.63),
                (4.131, 1.265 * s, 1.63),
                (4.083, 1.265 * s, 1.945),
                (3.54, 1.265 * s, 2.437),
                (3.38, 1.265 * s, 2.437),
            ],
            (0, s, 0),
        )
        # Slender, stepped brightwork following the tapered body.
        for x, y, z, w, h, m in [
            (-0.005, 1.246, 1.563, 8.485, 0.081, p.accent),
            (-0.015, 1.23, 1.372, 8.464, 0.235, p.accent),
            (-0.023, 1.208, 1.17, 8.43, 0.052, p.chrome),
            (-0.023, 1.196, 1.084, 8.43, 0.019, p.accent),
            (-0.587, 1.236, 2.572, 7.263, 0.045, p.alloy),
        ]:
            g.box("Coach line", (x, s * (y - 0.012), z), (w, 0.065, h), m, 0.008)
        g.text_mesh(
            "Coach badge",
            "B L U E   B U R R O",
            (-0.922, s * 1.253, 1.367),
            (-s, 0, 0),
            _UP,
            0.163,
            p.paint,
        )
        for a, b in [(-2.897, 0.556), (3.084, 4.212)]:
            for i in range(5):
                z = 0.365 + 0.125 * i
                g.box(
                    "Luggage fluting",
                    ((a + b) / 2, s * (1.14 + 0.011 * i), z),
                    (b - a, 0.025, 0.037),
                    p.alloy,
                    0.009,
                )
            for x in g.series(a, b, max(1, round(b - a))):
                g.pipe("Hatch gap", [(x, s * 1.139, 0.324), (x, s * 1.203, 1.025)], 0.009, p.rubber)
        for x in (-2.29, -1.135, 0.02):
            _handle(p, x, s, 1.196, 0.935)
        for x in (-3.624, 1.25, 2.38):
            _arch(p, x, 1.182, 0.512, s, p.chrome)
        for x in (-4.111, -1.195, 1.21, 2.94):
            _marker(p, x, s * 1.2, 2.686, p.amber)
        for x in (-4.147, 4.088):
            _marker(p, x, s * 1.154, 0.512, p.brake if x > 0 else p.amber)


def _loader(p):
    _screen(p, -3.835, -3.58, 1.807, 2.405, 0.992, 0.935)
    _bumper(p, -3.94, 0.528, 2.344, 0.299)
    _bumper(p, 3.967, 1.119, 2.506, 0.245, True)
    _grille(p, -3.931, 1.334, 1.412, 0.591, 8)
    _grille(p, -3.907, 0.833, 0.95, 0.217, 3)
    g.pipe("Loader cross shaft", [(-4.209, -1.373, 1.391), (-4.209, 1.373, 1.391)], 0.083, p.iron, 12)
    for s in _SIDES:
        g.pipe(
            "Fork assembly",
            [(-4.205, s * 0.836, 1.391), (-4.219, s * 0.836, 0.856), (-4.667, s * 0.836, 0.873)],
            0.068,
            p.accent,
            8,
        )
    g.box("Sump", (3.241, 0, 1.633), (1.182, 2.122, 1.174), p.iron, 0.112)
    g.box("Compactor lip", (3.79, 0, 1.201), (0.43, 2.438, 0.149), p.accent, 0.039)
    g.box("Top step", (-3.728, 0, 2.628), (0.114, 2.555, 0.088), p.accent, 0.024)
    for x in (-1.73, -1.209, -0.688, -0.167, 0.386):
        g.box("Hopper rib", (x, 0, 3.873 + 0.074 * (x - 0.42)), (0.137, 2.586, 0.098), p.paint, 0.024)
    for s in _SIDES:
        _side_window(p, s, -3.58, -2.477, 1.813, 2.387, 1.131, 1.061, 0.235)
        g.box("Mirror pad", (-3.40, s * 1.273, 2.088), (0.117, 0.235, 0.598), p.iron, 0.048)
        g.box("Mirror", (-3.339, s * 1.273, 2.088), (0.016, 0.205, 0.552), p.chrome, 0.007)
        for i in (-1, 1):
            _lamp(p, -3.924, s * 0.929, 1.03 + i * 0.137, 0.112, p.lamp if i > 0 else p.amber)
            _lamp(p, 3.923, s * 1.142, 1.588 + i * 0.119, 0.089, p.brake if i < 0 else p.amber, True)
        _beacon(p, -2.621, s * 0.936, 3.456)
        _handle(p, -2.533, s, 1.134, 1.646)
        g.pipe(
            "Door seam",
            [
                (-2.419, s * 1.099, 2.352),
                (-2.367, s * 1.162, 1.109),
                (-2.959, s * 1.182, 0.976),
                (-3.102, s * 1.178, 0.482),
            ],
            0.011,
            p.iron,
        )
        # Reinforcing ribs and hydraulic front-loader arms.
        for i in range(9):
            x = -1.877 + i * 0.586
            g.box("Compactor brace", (x, s * 1.264, 2.255), (0.075, 0.079, 2.31), p.paint, 0.016)
        for z, h, m in [(1.154, 0.155, p.iron), (1.329, 0.133, p.accent), (3.374, 0.139, p.paint)]:
            g.box("Compactor sill", (0.477, s * 1.302, z), (4.996, 0.088, h), m, 0.02)
        g.box("Hydraulic tank", (-0.94, s * 0.956, 0.712), (1.271, 0.447, 0.782), p.iron, 0.036)
        for x in (-1.401, -0.521):
            g.box("Tank belt", (x, s * 0.956, 0.716), (0.076, 0.471, 0.797), p.alloy, 0.024)
        outline = [
            (-0.66, 1.956),
            (-0.72, 2.304),
            (-2.556, 3.374),
            (-3.513, 3.069),
            (-4.128, 1.317),
            (-4.302, 1.312),
            (-3.771, 3.29),
            (-2.575, 3.664),
            (-0.531, 2.329),
        ]
        _panel([(x, s * 1.441, z) for x, z in outline], (0, s, 0), 0.135, p.accent, "Loader arm", 0.024)
        for x, z in [(-0.615, 2.178), (-3.656, 3.119), (-4.209, 1.391)]:
            g.drum("Pivot housing", (x, s * 1.398, z), 0.161, 0.201, p.iron, (0, s, 0), 24, 0.018)
            g.drum("Pin", (x, s * 1.509, z), 0.079, 0.044, p.alloy, (0, s, 0), 16, 0.007)
        g.pipe("Ram", [(-0.408, s * 1.366, 1.377), (-1.239, s * 1.367, 1.999)], 0.086, p.iron, 12)
        g.pipe("Piston", [(-1.239, s * 1.367, 1.999), (-1.907, s * 1.367, 2.622)], 0.047, p.chrome, 14)
        g.box("Livery plate", (1.407, s * 1.324, 2.356), (2.19, 0.057, 0.824), p.white, 0.026)
        g.text_mesh(
            "Fleet name",
            "GRUBB",
            (1.407, s * 1.358, 2.431),
            (-s, 0, 0),
            _UP,
            0.396,
            p.paint,
            0.11,
            1.22,
        )
        g.text_mesh("Unit name", "DUAL LOADER", (1.407, s * 1.358, 2.134), (-s, 0, 0), _UP, 0.145, p.iron)
        for i in range(10):
            x = -1.709 + i * 0.494
            _marker(p, x, s * 1.351, 1.144, p.brake if i % 2 else p.white)


def _tractor(p):
    _screen(p, -1.854, -1.648, 2.255, 2.727, 0.811, 0.766)
    _screen(p, -0.543, -0.539, 2.247, 2.616, 0.543, 0.536, back=True, split=False)
    _grille(p, -3.455, 1.548, 0.887, 1.335, 17, True)
    _bumper(p, -3.505, 0.719, 2.547, 0.34)
    g.box("Cross brace", (-3.529, 0, 1.499), (0.064, 0.905, 0.049), p.chrome, 0.017)
    g.box("Hood emblem", (-3.315, 0, 2.251), (0.282, 0.044, 0.057), p.accent, 0.019)
    g.box("Cab visor", (-1.651, 0, 2.778), (0.344, 1.865, 0.062), p.chrome, 0.022, (0, 0.174, 0))
    g.box("Roof paint", (-1.069, 0, 2.878), (0.862, 1.59, 0.055), p.white, 0.027)
    for y in g.series(-0.705, 0.705, 5):
        _marker(p, -1.441, y, 2.917, p.amber)
    # Fifth wheel and the grooved catwalk behind the day cab.
    g.box("Sliding plate", (2.083, 0, 1.114), (1.442, 0.929, 0.082), p.iron, 0.031)
    g.drum("Fifth wheel", (2.038, 0, 1.227), 0.47, 0.172, p.iron, _UP, 32, 0.038)
    g.drum("Kingpin seat", (2.038, 0, 1.31), 0.105, 0.018, p.rubber, _UP, 24)
    for x in g.series(-0.41, 1.115, 14):
        g.box("Deck tread", (x, 0, 1.116), (0.083, 0.91, 0.038), p.alloy, 0.01)
    for s in _SIDES:
        _side_window(p, s, -1.652, -0.659, 2.192, 2.728, 0.985, 0.913, 0.157)
        _mirror(p, s, -1.46, 0.975, 2.343, 1.18)
        g.pipe("Vent quarter", [(-1.309, s * 0.994, 2.21), (-1.309, s * 0.919, 2.703)], 0.018, p.chrome, 8)
        _handle(p, -0.782, s, 0.956, 1.961)
        _lamp(p, -3.492, s * 0.662, 1.14, 0.178)
        _lamp(p, -3.421, s * 0.98, 0.981, 0.096, p.amber)
        g.pipe(
            "Cab door",
            [
                (-1.669, s * 0.95, 2.101),
                (-1.669, s * 0.95, 1.036),
                (-0.668, s * 0.95, 1.036),
                (-0.668, s * 0.95, 2.101),
            ],
            0.008,
            p.iron,
        )
        g.box("Aluminum step", (-1.166, s * 1.119, 0.579), (1.254, 0.439, 0.085), p.alloy, 0.029)
        for i in range(4):
            g.box(
                "Non-slip tread",
                (-1.166, s * (0.991 + i * 0.088), 0.621),
                (1.187, 0.033, 0.014),
                p.rubber,
                0.005,
            )
        for z in (1.586, 1.777):
            g.box("Cab stripe", (-1.147, s * 0.948, z), (1.133, 0.029, 0.056), p.accent, 0.013)
        # Follow the tapered sides of the engine cowling.
        for i in range(12):
            x = -3.124 + 0.082 * i
            y = 0.572 + (x + 3.124) * 0.272
            g.box("Hood louver", (x, s * y, 1.826), (0.043, 0.05, 0.423), p.iron, 0.012, (0, 0.124, 0))
        for d in (-0.11, 0.11):
            _lamp(p, 3.49, s * (0.935 + d), 0.984, 0.085, p.brake, True)
        g.box("Mudflap", (3.467, s * 0.853, 0.483), (0.062, 0.849, 0.778), p.rubber, 0.016)
        g.box("Mudflap bar", (3.51, s * 0.853, 0.182), (0.027, 0.771, 0.077), p.chrome, 0.01)
        g.box("Bogie fender", (2.178, s * 0.932, 1.146), (2.234, 0.652, 0.082), p.paint, 0.03)
        g.pipe(
            "Front fender lip",
            [
                (-3.417, s * 1.298, 0.862),
                (-3.253, s * 1.298, 1.153),
                (-2.67, s * 1.298, 1.383),
                (-2.082, s * 1.298, 1.149),
                (-1.915, s * 1.298, 0.817),
            ],
            0.028,
            p.chrome,
            10,
        )
        g.drum("Diesel tank", (0.322, s * 0.783, 0.81), 0.311, 1.108, p.alloy, _REAR, 32, 0.042)
        for x in (-0.059, 0.696):
            g.drum("Tank clamp", (x, s * 0.783, 0.81), 0.321, 0.063, p.iron, _REAR, 32)
        g.drum("Muffler", (-0.403, s * 1.004, 1.715), 0.155, 1.817, p.chrome, _UP, 32, 0.021)
        for z in (0.915, 1.352, 2.275, 2.529):
            g.drum("Heat shield band", (-0.403, s * 1.004, z), 0.163, 0.053, p.iron, _UP, 28)
        g.drum("Stack", (-0.403, s * 1.004, 2.988), 0.103, 0.883, p.alloy, _UP, 32, 0.012)
        g.drum("Stack opening", (-0.403, s * 1.004, 3.431), 0.09, 0.009, p.rubber, _UP, 32)


def _tow(p):
    _screen(p, -1.234, -0.978, 1.454, 1.807, 0.888, 0.859)
    _screen(p, 0.207, 0.064, 1.435, 1.79, 0.806, 0.789, back=True, split=False)
    _grille(p, -2.711, 1.014, 1.165, 0.409, 6)
    _bumper(p, -2.798, 0.582, 2.202, 0.236)
    _bumper(p, 2.708, 0.579, 2.023, 0.221, True)
    _beacon(p, -0.219, 0, 1.918, 0.136)
    g.box("Recovery deck", (1.517, 0, 1.169), (2.146, 1.712, 0.123), p.iron, 0.047)
    g.drum("Cable spool", (0.883, 0, 1.517), 0.211, 0.688, p.alloy, (0, 1, 0), 32)
    for y in g.series(-0.266, 0.266, 12):
        g.drum("Wound cable", (0.883, y, 1.517), 0.222, 0.031, p.iron, (0, 1, 0), 24)
    g.drum("Sheave", (2.389, 0, 2.111), 0.137, 0.283, p.iron, (0, 1, 0), 24)
    g.pipe(
        "Hoist cable",
        [(0.874, 0, 1.735), (2.309, 0, 2.239), (2.456, 0, 2.217), (2.506, 0, 2.121), (2.744, 0, 1.083)],
        0.018,
        p.chrome,
        12,
    )
    g.pipe(
        "Hook",
        [(2.744, 0, 1.108), (2.797, 0, 1.023), (2.866, 0, 0.973), (2.946, 0, 1.015), (2.968, 0, 1.109)],
        0.037,
        p.accent,
        12,
    )
    for s in _SIDES:
        _window(
            p,
            [
                (-1.11, s * 1.072, 1.421),
                (0.084, s * 1.072, 1.421),
                (-0.144, s * 0.964, 1.803),
                (-0.897, s * 0.964, 1.803),
            ],
            (0, s, 0),
        )
        _handle(p, -0.121, s, 1.109, 1.128)
        _mirror(p, s, -0.933, 1.047, 1.483, 0.601)
        g.box("Headlight bezel", (-2.686, s * 0.855, 1.024), (0.155, 0.472, 0.252), p.iron, 0.036)
        for d in (-0.104, 0.104):
            _lamp(p, -2.761, s * (0.851 + d), 1.036, 0.096)
        _lamp(p, -2.697, s * 0.838, 0.819, 0.068, p.amber)
        _lamp(p, 2.667, s * 0.776, 0.798, 0.084, p.brake, True)
        g.pipe(
            "Cab door edge",
            [
                (-1.17, s * 1.113, 1.174),
                (-1.17, s * 1.049, 0.487),
                (0.097, s * 1.049, 0.487),
                (0.097, s * 1.113, 1.174),
            ],
            0.009,
            p.iron,
        )
        for z, h in [(1.269, 0.088), (1.172, 0.038)]:
            g.box(
                "Cab line",
                (-1.233, s * (1.082 if z > 1.2 else 1.112), z),
                (2.775, 0.032, h),
                p.accent,
                0.011,
            )
        for z, h in [(1.313, 0.154), (1.198, 0.036)]:
            g.box("Bed stripe", (1.255, s * 0.966, z), (2.157, 0.032, h), p.accent, 0.011)
        _arch(p, -1.915, 1.101, 0.48, s, p.iron)
        _arch(p, 1.832, 1.063, 0.477, s, p.iron)
        g.box("Toolbox", (0.748, s * 0.958, 0.826), (1.011, 0.071, 0.641), p.iron, 0.029)
        g.box("Louvered lid", (0.748, s * 1.002, 0.826), (0.923, 0.046, 0.568), p.alloy, 0.021)
        for z in g.series(0.632, 0.887, 4):
            g.box("Vent", (0.748, s * 1.029, z), (0.689, 0.015, 0.021), p.iron, 0.007)
        _handle(p, 0.748, s, 1.03, 1.029)
        g.box("Boom plate", (0.79, s * 0.39, 1.483), (0.636, 0.113, 0.517), p.accent, 0.035)
        g.pipe("Boom", [(0.776, s * 0.401, 1.438), (2.372, s * 0.117, 2.107)], 0.095, p.accent, 8)
        g.pipe("Brace", [(1.871, s * 0.361, 1.252), (1.391, s * 0.314, 1.702)], 0.063, p.iron, 8)
        g.drum("Sheave cap", (2.389, s * 0.172, 2.111), 0.087, 0.049, p.chrome, (0, s, 0), 16)
        for i in range(6):
            g.box(
                "Safety chevron",
                (1.273 + i * 0.164, s * 0.989, 1.309),
                (0.066, 0.016, 0.144),
                p.iron,
                0.004,
                (0, 0.481, 0),
            )


def _wagon(p):
    _screen(p, -1.014, -0.381, 1.271, 1.681, 0.784, 0.691, split=False)
    _screen(p, 2.371, 1.649, 1.289, 1.684, 0.781, 0.644, back=True, split=False)
    _grille(p, -2.477, 0.918, 0.972, 0.359, 11, True)
    _bumper(p, -2.625, 0.585, 1.936, 0.203)
    _bumper(p, 2.593, 0.571, 1.941, 0.225, True)
    g.box("Front fascia", (-2.438, 0, 0.915), (0.175, 1.819, 0.369), p.paint, 0.062, (0, 0.211, 0))
    g.box("Tailgate", (2.478, 0, 0.953), (0.102, 1.708, 0.449), p.paint, 0.047)
    g.box("Tailgate inset", (2.539, 0, 0.946), (0.042, 1.341, 0.247), p.iron, 0.02)
    g.text_mesh("Tail badge", "W A P I T I", (2.563, 0, 0.948), (0, 1, 0), _UP, 0.115, p.chrome)
    g.pipe(
        "Brush guard",
        [
            (-2.724, -0.527, 0.547),
            (-2.731, -0.527, 0.886),
            (-2.71, -0.472, 0.962),
            (-2.71, 0.472, 0.962),
            (-2.731, 0.527, 0.886),
            (-2.724, 0.527, 0.547),
        ],
        0.036,
        p.iron,
        10,
    )
    for s in _SIDES:
        _window(
            p,
            [
                (-0.749, s * 1.005, 1.248),
                (0.144, s * 1.005, 1.248),
                (0.118, s * 0.844, 1.619),
                (-0.266, s * 0.833, 1.619),
            ],
            (0, s, 0),
        )
        _side_window(p, s, 0.232, 0.779, 1.25, 1.625, 1.004, 0.846)
        _window(
            p,
            [
                (0.878, s * 1.001, 1.265),
                (1.777, s * 0.991, 1.318),
                (1.484, s * 0.825, 1.603),
                (0.858, s * 0.841, 1.624),
            ],
            (0, s, 0),
        )
        _mirror(p, s, -0.637, 0.973, 1.232, 0.486)
        _lamp(p, -2.545, s * 0.697, 0.938, 0.152)
        _lamp(p, -2.752, s * 0.368, 0.804, 0.096)
        g.box("Rear lamp bezel", (2.537, s * 0.782, 0.943), (0.058, 0.164, 0.394), p.iron, 0.024)
        for i, m in enumerate((p.white, p.brake, p.brake, p.amber)):
            g.box("Stacked lamp", (2.57, s * 0.782, 0.823 + i * 0.084), (0.024, 0.123, 0.074), m, 0.011)
        _marker(p, -2.24, s * 0.932, 0.862, p.amber)
        _marker(p, 2.224, s * 0.923, 0.863, p.brake)
        # Two-colour simulated wood siding, on its own inset panel per door.
        for a, b in [(-2.29, -0.809), (-0.774, 0.167), (0.203, 0.867), (0.911, 2.266)]:
            y1 = 0.979 if a < -2 else 1.017
            y2 = 0.985 if b > 2 else 1.017
            z1 = 1.072 if a < -2 else 1.151
            _panel(
                [(a, s * y1, 0.907), (b, s * y2, 0.907), (b, s * y2, 1.151), (a, s * y1, z1)],
                (0, s, 0),
                0.112,
                p.accent,
                "Bronze exterior panel",
            )
            for za, zb in ((0.901, 0.901), (z1 + 0.009, 1.16)):
                g.pipe(
                    "Bright molding",
                    [(a, s * (y1 + 0.01), za), (b, s * (y2 + 0.01), zb)],
                    0.013,
                    p.chrome,
                    8,
                )
            for z in (0.963, 1.021, 1.083):
                g.pipe(
                    "Wood grain",
                    [
                        (a, s * (y1 + 0.001), 0.907 + (z - 0.907) * (z1 - 0.907) / 0.244),
                        (b, s * (y2 + 0.001), z),
                    ],
                    0.003,
                    p.iron,
                    5,
                )
        for x in (0.048, 0.756):
            _handle(p, x, s, 1.025, 1.095)
        for x in (-0.787, 0.181, 0.886):
            g.pipe(
                "Door gap",
                [(x, s * 0.977, 0.459), (x, s * 0.998, 0.905), (x, s * 0.998, 1.216)],
                0.007,
                p.iron,
            )
        g.pipe(
            "Sill bar",
            [
                (-1.025, s * 0.941, 0.392),
                (-0.961, s * 1.019, 0.359),
                (0.793, s * 1.019, 0.359),
                (0.884, s * 0.941, 0.392),
            ],
            0.047,
            p.iron,
            10,
        )
        _arch(p, -1.58, 1.01, 0.441, s)
        _arch(p, 1.49, 1.01, 0.441, s)
        g.pipe(
            "Roof rail",
            [
                (-0.17, s * 0.588, 1.676),
                (-0.151, s * 0.588, 1.833),
                (1.509, s * 0.588, 1.833),
                (1.546, s * 0.588, 1.676),
            ],
            0.026,
            p.alloy,
            10,
        )
        for x in (-0.032, 1.339):
            g.box("Rack foot", (x, s * 0.588, 1.761), (0.147, 0.11, 0.149), p.iron, 0.03)
    for x in (-0.032, 0.665, 1.339):
        g.box("Rack crossbar", (x, 0, 1.845), (0.064, 1.382, 0.047), p.iron, 0.019)


def _camper(p):
    _screen(p, -2.993, -2.893, 1.572, 2.018, 1.051, 1.011, wrap=0.216)
    _bumper(p, -3.187, 0.577, 2.343, 0.225)
    _bumper(p, 3.083, 0.487, 2.326, 0.191, True)
    _grille(p, -3.164, 1.085, 1.171, 0.486, 6)
    _screen(p, 3.231, 3.224, 1.615, 2.258, 0.767, 0.767, back=True, split=False)
    g.box("Cab over band", (-3.085, 0, 2.244), (0.098, 2.078, 0.165), p.accent, 0.043, (0, 0.296, 0))
    g.text_mesh("Camper badge", "XANADU", (-3.162, 0, 2.251), (0, -1, 0), _UP, 0.115, p.white, 0.123, 1.65)
    for x, z in ((-0.547, 2.495), (1.414, 2.702)):
        g.box("Roof vent", (x, 0, z), (0.982, 0.839, 0.312), p.white, 0.071)
        for j in range(8):
            g.box("Vent slot", (x - 0.317 + 0.092 * j, 0, z + 0.157), (0.054, 0.541, 0.012), p.iron, 0.004)
    for s in _SIDES:
        _mirror(p, s, -2.708, 1.133, 1.712, 0.911)
        _side_window(p, s, -2.704, -1.833, 1.538, 2.03, 1.186, offset=0.104)
        _side_window(p, s, -1.67, -0.049, 1.571, 2.01, 1.186, rail=True)
        _side_window(p, s, 0.189, 0.634, 1.552, 2.015, 1.196)
        _side_window(p, s, 0.904, 1.916, 1.568, 2.021, 1.196, rail=True)
        _side_window(p, s, 2.105, 2.818, 1.562, 2.011, 1.188)
        for i in (-1, 1):
            _lamp(p, -3.145, s * (0.838 + i * 0.115), 1.079, 0.113)
            _lamp(p, 3.022, s * (0.824 + i * 0.108), 0.933, 0.092, p.brake, True)
        _marker(p, -2.695, s * 1.172, 0.922, p.amber)
        _marker(p, 2.721, s * 1.172, 0.921, p.brake)
        for y, z, h, m in [
            (1.175, 1.358, 0.208, p.accent),
            (1.176, 1.159, 0.107, p.iron),
            (1.179, 1.016, 0.074, p.accent),
            (1.153, 2.121, 0.051, p.chrome),
        ]:
            g.box("Touring stripe", (0.078, s * y, z), (5.568, 0.036, h), m, 0.013)
        # Doorway, baggage hatches and narrow aluminum siding.
        g.pipe(
            "Entry seal",
            [
                (0.071, s * 1.201, 0.419),
                (0.071, s * 1.201, 2.069),
                (0.746, s * 1.201, 2.069),
                (0.746, s * 1.201, 0.419),
            ],
            0.014,
            p.iron,
            8,
            True,
        )
        _handle(p, 0.585, s, 1.213, 1.282)
        g.box("Entry step", (0.387, s * 1.189, 0.343), (0.788, 0.242, 0.074), p.iron, 0.018)
        for a, b in [(-1.661, -0.879), (-0.82, 0.017), (1.622, 2.704)]:
            g.box("Storage hatch", ((a + b) / 2, s * 1.174, 0.681), (b - a, 0.043, 0.477), p.alloy, 0.019)
            g.box(
                "Hatch insert",
                ((a + b) / 2, s * 1.196, 0.681),
                (b - a - 0.064, 0.017, 0.407),
                p.paint,
                0.008,
            )
            _handle(p, (a + b) / 2, s, 1.213, 0.817)
        for x in (-2.257, 1.064):
            _arch(p, x, 1.176, 0.431, s, p.alloy)
        for x in (-2.645, -1.836, -0.786, 0.115, 1.016, 1.92, 2.739):
            _marker(p, x, s * 1.151, 2.243, p.amber)
        for i in range(3):
            g.box(
                "Siding",
                (0.069, s * (1.148 - i * 0.014), 2.191 + i * 0.059),
                (5.316, 0.014, 0.016),
                p.alloy,
                0.005,
            )
    for y in (-0.854, -0.375):
        g.pipe(
            "Ladder rail",
            [
                (3.124, y, 0.491),
                (3.293, y, 0.614),
                (3.293, y, 2.724),
                (3.203, y, 2.857),
                (2.957, y, 2.857),
                (2.883, y, 2.676),
            ],
            0.023,
            p.chrome,
            10,
        )
    for z in g.series(0.659, 2.702, 7):
        g.pipe("Ladder rung", [(3.301, -0.854, z), (3.301, -0.375, z)], 0.019, p.alloy, 8)
