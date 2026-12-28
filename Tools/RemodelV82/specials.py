"""Detailed body kits for the five unconventional vehicles in the supplied meshes.

Dimensions below use the original integer model grid, 256 steps per OBJ unit.
Part placements stay relative to that grid until the final conversion to metres.
"""

from math import cos, pi, sin

import bmesh
import geometry as g
import rolling
from mathutils import Vector

# Groups, metres per step, road offset, base coat and secondary enamel.
_SPECS = {
    "wonderwagon": ((0, 4), 0.0077, 61, (0.026, 0.169, 0.123), (0.834, 0.757, 0.575)),
    "chrono_stinger": ((0, 3), 0.00775, 46, (0.151, 0.047, 0.317), (0.082, 0.477, 0.548)),
    "moon_trekker": ((0, 7), 0.0157, 59, (0.766, 0.788, 0.746), (0.815, 0.224, 0.034)),
    "goliath_halftrack": ((15, 20), 0.0153, 48, (0.22, 0.209, 0.098), (0.354, 0.321, 0.171)),
    "dakota_stunt_cycle": ((0,), 0.00675, 48, (0.672, 0.02, 0.011), (0.853, 0.824, 0.709)),
}
_SIDES = ((-1, "L"), (1, "R"))
_X = (1, 0, 0)
_FRONT = (-1, 0, 0)
_Z = (0, 0, 1)


class _Kit:
    def __init__(self, key, groups):
        self.key = key
        ids, self.scale, self.lift, color, accent = _SPECS[key]
        self.ids = ids
        self.parts = {}
        for i in ids:
            vertices, faces = groups[i]
            self.parts[i] = (
                [(round(-z * 256), round(-x * 256), round(y * 256)) for x, y, z in vertices],
                faces,
            )
        v = [point for vertices, _ in self.parts.values() for point in vertices]
        self.cx, self.cy = ((min(c) + max(c)) * 0.5 for c in list(zip(*v))[:2])
        military = key == "goliath_halftrack"

        def material(name, *params):
            return g.material(key + "_" + name, *params)

        self.paint = material(
            "Enamel",
            color,
            0.25 if military else 0.49,
            0.44 if military else 0.201,
            0.11 if military else 0.76,
        )
        self.accent = material("Livery", accent, 0.23, 0.255, 0.45)
        self.alloy = material("Alloy", (0.441, 0.449, 0.421), 0.85, 0.28)
        self.chrome = material("Chrome", (0.702, 0.721, 0.746), 0.934, 0.154)
        self.black = material("Graphite", (0.026, 0.031, 0.037), 0.62, 0.30)
        self.seal = material("Rubber", (0.008, 0.01, 0.012), 0.03, 0.562)
        self.glass = material("Canopy", (0.012, 0.043, 0.064), 0.57, 0.105, 0.8)
        self.lamp = material("Headlamp", (0.853, 0.827, 0.703), 0.38, 0.156, 0.8, (8.65, 5.04, 1.98))
        self.reflector = material("Reflector", (0.72, 0.48, 0.21), 0.67, 0.18, 0.3, (2.4, 1.2, 0.31))
        self.halogen = material("Halogen", (0.998, 0.929, 0.845), 0.19, 0.16, 0.42, (15.3, 11.2, 5.8))
        self.leather = material("Leather", (0.021, 0.018, 0.016), 0.016, 0.493, 0.031)
        self.red = material("Tail", (0.582, 0.007, 0.004), 0.18, 0.18, 0.75, (0.443, 0.004, 0.003))
        self.turn = material("Amber", (0.867, 0.183, 0.004), 0.12, 0.19, 0.75, (0.652, 0.104, 0.003))

    def pos(self, pt):
        x, y, z = pt
        return Vector((x - self.cx, y - self.cy, z + self.lift)) * self.scale

    def hull(self, masks):
        """Weld section joins, stripping the duplicate back faces found in the source."""
        vertices, polygons, materials, slots = [], [], [], []
        for group, (points, faces) in self.parts.items():
            lookup = {idx: mat for mat, indices in masks.get(group, ()) for idx in indices}
            base = len(vertices)
            vertices.extend(self.pos(point) for point in points)
            used = set()
            for j, face in enumerate(faces):
                key = tuple(sorted(face))
                if key in used or len(set(face)) < 3:
                    continue
                used.add(key)
                polygons.append(tuple(base + k for k in face))
                mat = lookup.get(j, self.paint)
                if mat not in materials:
                    materials.append(mat)
                slots.append(materials.index(mat))
        obj = g.mesh(self.key + "_TMD_body", vertices, polygons, materials[0])
        mesh = obj.data
        for material in materials[1:]:
            mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index", slots)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0001)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bmesh.ops.dissolve_limit(
            bm, angle_limit=0.009, edges=list(bm.edges), verts=list(bm.verts), delimit={"MATERIAL"}
        )
        edges = [
            e
            for e in bm.edges
            if e.is_manifold
            and e.calc_face_angle() > 0.28
            and e.calc_length() > self.scale * 7
            and e.calc_face_angle() < 2.65
        ]
        bmesh.ops.bevel(
            bm,
            geom=edges,
            offset=self.scale * (2.1 if self.scale < 0.01 else 1.0),
            segments=3,
            material=-1,
            affect="EDGES",
            clamp_overlap=False,
            profile=0.56,
        )
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0001)
        bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=0.0001)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if self.key == "moon_trekker":
            # A bevel on the canopy seam can leave an overlapping corner when
            # triangulated during export. Validate those triangles here first.
            bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
        for face in bm.faces:
            face.smooth = True
        bm.to_mesh(mesh)
        bm.free()
        mesh.validate()
        mesh.update()
        obj.modifiers.new("Panel reflection", "WEIGHTED_NORMAL").keep_sharp = True
        obj["source_tmd"] = ",".join(map(str, self.ids))

    def pipe(self, name, points, radius, mat, closed=False):
        return g.pipe(name, [self.pos(pt) for pt in points], radius * self.scale, mat, 9, closed)

    def box(self, name, point, dims, mat, radius=0, rot=None):
        return g.box(name, self.pos(point), Vector(dims) * self.scale, mat, radius * self.scale, rot)

    def disc(self, name, point, radius, depth, mat, axis, bevel=0, sides=24):
        return g.drum(
            name,
            self.pos(point),
            radius * self.scale,
            depth * self.scale,
            mat,
            axis,
            sides,
            bevel * self.scale,
        )

    def badge(self, label, point, size, mat, side=-1):
        g.text_mesh("Insignia", label, self.pos(point), (-side, 0, 0), _Z, size * self.scale, mat)

    def axle(self, tag, x, half, radius, width, style):
        self.disc("Axle", (x, 0, radius - self.lift), radius * 0.143, half * 2, self.black, (0, 1, 0))
        for side, letter in _SIDES:
            self.wheel(tag + letter, x, side * half - 0.5, radius, width, style)

    def wheel(self, tag, x, y, radius, width, style):
        px, py, _ = self.pos((x, y, 0))
        return rolling.wheel(tag, px, py, radius * self.scale, width * self.scale, style)

    def light(self, center, radius, axis, mat, rim=None):
        p, n = Vector(center), Vector(axis).normalized()
        self.disc("Lamp housing", p, radius * 1.16, radius * 0.81, rim or self.chrome, n, radius * 0.11)
        self.disc(
            "Lens seal",
            p + n * (radius * 0.395),
            radius * 0.997,
            radius * 0.154,
            self.seal,
            n,
            radius * 0.031,
        )
        if mat != self.lamp:
            self.disc(
                "Glass lens", p + n * (radius * 0.489), radius * 0.9, radius * 0.19, mat, n, radius * 0.081
            )
            return

        # Section of a sealed-beam lamp. The flutes and retaining ring survive FBX export.
        def ring(name, section, material):
            g.turned(
                name,
                self.pos(p),
                [(a * radius * self.scale, r * radius * self.scale) for a, r in section],
                material,
                n,
                32,
            )

        ring(
            "Retaining ring",
            [(0.36, 1.03), (0.45, 1.045), (0.54, 0.995), (0.55, 0.922), (0.48, 0.901)],
            self.chrome,
        )
        ring(
            "Parabolic reflector", [(0.48, 0.92), (0.506, 0.796), (0.53, 0.755), (0.54, 0.71)], self.reflector
        )
        ring("Prismatic lens", [(0.54, 0.71), (0.563, 0.64), (0.61, 0.36), (0.62, 0.26)], self.lamp)
        self.disc(
            "Quartz core",
            p + n * (radius * 0.602),
            radius * 0.275,
            radius * 0.057,
            self.halogen,
            n,
            radius * 0.017,
        )
        u = Vector(_Z).cross(n).normalized()
        v = n.cross(u)
        for i in (-3, -2, -1, 1, 2, 3):
            d = 0.202 * i
            reach = (0.69**2 - d * d) ** 0.5
            self.pipe(
                "Diffuser flute",
                [
                    p + radius * (n * (0.626 - 0.17 * (d * d + z * z)) + d * u + z * v)
                    for z in g.series(-reach, reach, 6)
                ],
                0.014 * radius,
                self.reflector,
            )
        for d in (-1, 1):
            self.disc(
                "Rim screw",
                p + radius * (n * 0.55 + d * u * 0.976),
                radius * 0.033,
                radius * 0.024,
                self.black,
                n,
                0,
                6,
            )

    def cockpit(self, x, half, z, width, height, back):
        """Closed interior, separate bucket seats and an inclined steering column."""
        self.box("Parcel shelf", (x, 0, z - 2), (back * 2, half * 2.15, 6), self.black, 2)
        self.box("Dashboard", (x - back * 0.86, 0, z + 1), (back * 0.34, half * 2, 12), self.leather, 4.2)
        for side, _ in _SIDES:
            center = half * 0.51 * side
            self.box(
                "Seat shell",
                (x + back * 0.38, center, z + height * 0.21),
                (width * 0.34, width, height * 0.91),
                self.leather,
                width * 0.134,
                (0, 0.181, 0),
            )
            self.box(
                "Headrest",
                (x + back * 0.46, center, z + height * 0.75),
                (width * 0.31, width * 0.63, height * 0.36),
                self.leather,
                width * 0.117,
                (0, 0.17, 0),
            )
            for q in (-1, 1):
                self.pipe(
                    "Seat welt",
                    [
                        (x + back * 0.38 - width * 0.14, center + q * width * 0.39, z),
                        (x + back * 0.38 - width * 0.064, center + q * width * 0.39, z + height * 0.52),
                    ],
                    width * 0.021,
                    self.black,
                )
        wheel = Vector((x - back * 0.47, -half * 0.51, z + height * 0.18))
        self.pipe("Steering column", [(x - back * 0.85, -half * 0.51, z), wheel], width * 0.066, self.black)
        self.pipe(
            "Steering rim",
            [
                wheel + width * 0.34 * Vector((-0.43 * sin(a), cos(a), 0.9 * sin(a)))
                for a in g.series(0, 2 * pi, 28)[:-1]
            ],
            width * 0.034,
            self.leather,
            True,
        )
        self.disc("Steering hub", wheel, width * 0.107, width * 0.1, self.alloy, (1, 0, 0.46), 0.51)
        for i in range(3):
            a = i * 2 * pi / 3 + 0.42
            self.pipe(
                "Wheel spoke",
                [wheel, wheel + width * 0.34 * Vector((-0.43 * sin(a), cos(a), 0.9 * sin(a)))],
                width * 0.022,
                self.alloy,
            )

    def stripe(self, name, path, y, width, material):
        rows = [[self.pos((x, y + d * width / 2, h)) for x, h in path] for d in (-1, 1)]
        g.grid(name, rows, material)


def _wonderwagon(k):
    k.hull(
        {
            0: [
                (k.glass, [68, 69, 76, *range(97, 105)]),
                (k.accent, range(91, 97)),
                (k.chrome, range(105, 119)),
                (k.black, [8, 14, 15, 42, 48, 49, 72, 73, 74, 75]),
            ],
            4: [
                (k.glass, [7, 8, 9, 31, 32, 33, 48, 50]),
                (k.accent, [2, 4, 5, 6, 26, 28, 29, 30, 56, 57, 58, 59]),
                (k.black, [0, 1, 3, 24, 25, 27, *range(60, 80), *range(86, 102)]),
            ],
        }
    )
    k.cockpit(44, 72, 67, 49, 44, 102)
    k.axle("F", -183, 95, 45, 35, "classic")
    k.axle("R", 192, 94, 51, 37, "classic")
    k.box("Floorpan", (0, 0, -28), (350, 151, 10), k.black, 3)
    wind = [(-87, -80, 74), (-91, 0, 81), (-87, 79, 74), (-46, 70, 126), (-47, -70, 126)]
    k.pipe("Windshield gasket", wind, 3.1, k.seal, True)
    k.pipe("Windshield bead", [(x - 2, y, z + 0.7) for x, y, z in wind], 1.35, k.chrome, True)
    k.pipe(
        "Rear glass bead",
        [(182, -61, 115), (220, -57, 86), (220, 56, 86), (182, 60, 115)],
        2.7,
        k.chrome,
        True,
    )
    k.pipe(
        "Hood seam",
        [
            (-223, -52, 36),
            (-168, -68, 65),
            (-92, -69, 80),
            (-89, 0, 83),
            (-92, 68, 80),
            (-168, 67, 65),
            (-223, 51, 36),
        ],
        1.13,
        k.chrome,
    )
    k.pipe("Hood spine", [(-90, 0, 83), (-165, 0, 66), (-216, 0, 43), (-238, 0, 4)], 1.91, k.chrome)
    k.disc("Nose emblem", (-216, 0, 43), 8, 2.26, k.chrome, (-0.56, 0, 0.82), 0.8)
    k.disc("Nose inlay", (-217, 0, 44.1), 5.76, 1.32, k.paint, (-0.56, 0, 0.82))
    k.box("Front bumper", (-261, 0, -18), (11, 186, 13), k.chrome, 5.1)
    k.box("Rear bumper", (291, 0, -18), (11, 182, 13), k.chrome, 5.0)
    k.box("Nose valance", (-239, 0, 17), (39, 105, 57), k.paint, 16)
    k.box("Grille rim", (-258, 0, 13), (13, 72, 42), k.chrome, 6.2)
    k.box("Grille recess", (-264, 0, 13), (5, 63, 34), k.seal, 2.42)
    for j in range(-5, 6):
        k.box("Grille bar", (-267, j * 5.31, 13), (1.7, 1.65, 31), k.alloy, 0.76)
    for j in range(-2, 3):
        k.box("Grille crossbar", (-268, 0, 13 + j * 5.47), (1.35, 60, 1.4), k.black, 0.51)
    k.box("Bumper strip", (-267, 0, -18), (2.2, 174, 4), k.black, 0.81)
    k.box("Rear bumper strip", (297, 0, -18), (1.9, 172, 4), k.seal, 0.8)
    k.box("Engine cowl", (274, 0, 20), (31, 85, 59), k.paint, 9)
    k.pipe(
        "Hood perimeter", [(-238, -42, 12), (-218, -61, 40), (-165, -75, 63), (-83, -80, 75)], 0.97, k.seal
    )
    k.pipe("Hood perimeter", [(-238, 42, 12), (-218, 61, 40), (-165, 75, 63), (-83, 80, 75)], 0.97, k.seal)
    k.box("Rear apron", (233, 0, 9), (31, 172, 61), k.paint, 13)
    for j in range(5):
        k.box("Cooling slot", (290, 0, 10 + 6 * j), (2, 64, 2.51), k.black, 0.8)
    for s, _ in _SIDES:
        # The original side window has a gentle taper from the belt to the roof.
        win = [
            (-74, s * 95, 70),
            (-41, s * 81, 120),
            (47, s * 85, 125),
            (133, s * 84, 115),
            (175, s * 82, 94),
            (175, s * 90, 70),
            (48, s * 99, 70),
        ]
        k.pipe("Quarter-window gasket", win, 2.4, k.seal, True)
        k.pipe("Polished window surround", [(x, y + 1.6 * s, z) for x, y, z in win], 1.24, k.chrome, True)
        k.pipe("B pillar", [(46, s * 99, 70), (46, s * 85, 125)], 5.4, k.accent)
        k.pipe(
            "Door reveal",
            [(-72, 95 * s, 68), (-71, 94 * s, -24), (60, 95 * s, -24), (69, 97 * s, 22), (49, 99 * s, 69)],
            0.83,
            k.seal,
        )
        k.pipe(
            "Side brightwork",
            [
                (-213, s * 110, 25),
                (-165, s * 112, 30),
                (-77, s * 96, 53),
                (48, s * 99, 53),
                (140, s * 98, 52),
                (190, s * 106, 52),
                (243, s * 97, 52),
            ],
            1.77,
            k.chrome,
        )
        k.box("Step", (2, 97 * s, -25), (249, 22, 9), k.seal, 3)
        k.box("Step sill", (2, 108 * s, -25), (248, 2.6, 5.2), k.chrome, 1.1)
        k.box("Door handle", (32, s * 101, 59), (19, 6, 4.5), k.chrome, 2.1)
        k.pipe("Mirror stalk", [(-64, s * 96, 71), (-73, s * 111, 86)], 1.65, k.chrome)
        k.box("Mirror casing", (-73, 114 * s, 87), (8, 20, 14), k.chrome, 3.8)
        k.box("Mirror glass", (-68, 114 * s, 87), (2, 16, 10), k.glass, 0.94)
        # Arched lamp buckets fair into the wing instead of floating above its edge.
        axis = (-0.989, 0, 0.147)
        k.disc("Lamp nacelle", (-215, 72 * s, 34), 23.25, 48, k.paint, axis, 9.8, 36)
        k.light((-237, 72 * s, 37), 17.9, axis, k.lamp)
        k.disc("Auxiliary bracket", (-266, 43 * s, -9), 4.7, 20, k.chrome, _Z, 0.75)
        k.light((-270, 43 * s, 2), 12, _FRONT, k.lamp)
        k.pipe(
            "Bumper return", [(-261, 90 * s, -18), (-256, 102 * s, -18), (-233, 108 * s, -16)], 5, k.chrome
        )
        k.box("Overrider pad", (-271, 62 * s, -12), (3, 6, 20), k.seal, 1.25)
        k.box("Rear overrider", (292, 65 * s, -16), (16, 8, 30), k.chrome, 3.4)
        k.box("Rear reflector", (300, 65 * s, -12), (3.4, 6, 13), k.red, 1.38)
        k.box("Quarter signal", (-182, 112 * s, 27), (11, 2, 4.1), k.turn, 0.91)
        k.pipe(
            "Wing fillet",
            [(-222, 97 * s, 21), (-188, 109 * s, 37), (-162, 111 * s, 31), (-119, 102 * s, 8)],
            1.22,
            k.chrome,
        )
        # The twin stripes follow the vertex rows of the three bonnet panels.
        path = [(-234, 12), (-216, 42.65), (-165, 65.36), (-88, 82.6)]
        k.stripe("Rally stripe", path, 32 * s, 18, k.accent)
        k.stripe("Rally pinstripe", path, 45 * s, 2.6, k.accent)
        k.pipe(
            "Edge piping",
            [(-46, 73 * s, 125), (47, 78 * s, 132), (133, 76 * s, 124), (180, 64 * s, 115)],
            1.29,
            k.chrome,
        )
        for j in range(9):
            k.box("Step tread", (-108 + 24 * j, 103 * s, -20.3), (4, 10, 1.3), k.alloy, 0.48)
        k.light((-230, 90 * s, 13), 6.3, (-0.83, 0.45 * s, 0.25), k.turn)
        k.light((249, 79 * s, 47), 10.4, _X, k.red)
        k.box("Overrider", (-263, s * 62, -12), (16, 8, 32), k.chrome, 3.94)
        k.box("Bumper mount", (-243, s * 47, -17), (36, 6, 7), k.black)
        k.box("Bumper mount", (267, s * 48, -17), (46, 7, 7), k.black)
        k.pipe("Tailpipe", [(220, s * 41, -32), (284, s * 45, -32), (293, s * 50, -28)], 4.2, k.chrome)
        k.disc("Tailpipe bore", (293, s * 50, -28), 3.3, 1, k.seal, _X)
        for x, z, r, y in [(-183, -16, 49.5, 111), (192, -10, 55.5, 108)]:
            arch = [(x + r * cos(t), s * y, z + r * sin(t)) for t in g.series(0.25, pi - 0.23, 25)]
            inner = [(a, s * (y - 19), h + 2) for a, _, h in arch]
            g.grid("Flared arch", [[k.pos(v) for v in row] for row in (arch, inner)], k.paint, reverse=s < 0)
            k.pipe("Arch lip", arch, 1.91, k.chrome)
        k.pipe("Wiper", [(-86, 45 * s, 81), (-77, 17 * s, 94), (-76, 63 * s, 90)], 1.16, k.black)
        k.disc("Rosette border", (-17, s * 97, 18), 28.6, 2.86, k.black, (0, s, 0), 1, 40)
        k.disc("Door rosette", (-17, s * 98.5, 18), 26.61, 1.27, k.accent, (0, s, 0), 0.52, 40)
        k.badge("68", (-17, s * 99.4, 18), 33, k.black, s)


def _chrono(k):
    k.hull(
        {
            0: [
                (k.glass, [0, 2, 4, 39, 41, 43, 83]),
                (k.accent, [21, 23, 60, 62]),
                (k.black, [11, 50, 78, 79, 80, 81, 82, *range(84, 100)]),
            ],
            3: [
                (k.glass, [26, 27, 90, 91, 154, 157]),
                (
                    k.black,
                    [0, 1, 8, 9, 10, 11, 64, 65, 72, 73, 74, 75, 40, 42, 104, 106, 134, 136, 138, 140],
                ),
                (k.accent, [14, 16, 31, 78, 80, 95]),
            ],
        }
    )
    k.cockpit(67, 82, 87, 51, 40, 73)
    k.axle("F", -179, 93, 47, 40, "sport")
    k.axle("R", 242, 123, 52, 58, "sport")
    k.box("Ground effect", (20, 0, -25), (379, 148, 13), k.black, 5)
    k.box("Splitter", (-243, 0, -22), (19, 238, 11), k.black, 4)
    k.box("Splitter edge", (-252, 0, -24), (4, 235, 4.5), k.accent, 1.8)
    k.pipe(
        "Glass seal",
        [(-25, -91, 92), (-41, 0, 99), (-25, 90, 92), (31, 75, 140), (31, -76, 140)],
        2.94,
        k.black,
        True,
    )
    k.pipe("Glass header", [(32, -77, 140), (32, 0, 141), (32, 76, 140)], 1.52, k.accent)
    k.pipe("Nose ridge", [(-306, 0, -10), (-264, 0, 66), (-41, 0, 99)], 2.3, k.accent)
    k.pipe("Screen wiper", [(-35, 0, 103), (-18, -43, 112), (-15, 42, 115)], 1.6, k.black)
    for j in range(6):
        k.box("Louver", (205 + j * 15, 0, 118 - 3.71 * j), (9, 146 + j * 4, 4.5), k.black, 1.7, (0, 0.238, 0))
    k.box("Rear diffuser", (329, 0, 16), (24, 185, 43), k.black, 8)
    k.box("Brake strip", (342, 0, 34), (4, 153, 8), k.red, 1.9)
    for y in range(-69, 70, 23):
        k.box("Diffuser vane", (313, y, -2), (56, 2.5, 23), k.alloy, 0.86, (0, -0.22, 0))
    for side, _ in _SIDES:
        k.pipe(
            "Canopy frame",
            [
                (-25, 91 * side, 92),
                (-6, 111 * side, 87),
                (149, 126 * side, 99),
                (119, 98 * side, 140),
                (40, 90 * side, 134),
                (31, 75 * side, 140),
            ],
            2.12,
            k.black,
            True,
        )
        k.pipe(
            "Cockpit spine",
            [(-6, 111 * side, 87), (40, 90 * side, 134), (32, 76 * side, 141)],
            3.1,
            k.paint,
        )
        k.pipe(
            "Intake edge",
            [(-26, 111 * side, -23), (151, 126 * side, -23), (177, 126 * side, 58), (149, 126 * side, 99)],
            2.4,
            k.accent,
        )
        k.pipe(
            "Nose flank",
            [
                (-263, 1 * side, 65),
                (-253, 45 * side, 57),
                (-218, 69 * side, 63),
                (-171, 63 * side, 68),
                (-6, 111 * side, 88),
            ],
            1.84,
            k.alloy,
        )
        k.box("Projector enclosure", (-234, 61 * side, 44), (36, 48, 27), k.black, 6.4, (0, 0, -0.21 * side))
        for u in (-1, 1):
            k.light(
                (-251 + 2.2 * u, (64 + 10 * u) * side, 45), 8.23, (-0.961, 0.23 * side, 0.11), k.lamp, k.black
            )
        k.pipe(
            "Open suspension",
            [(-210, 65 * side, 30), (-179, 91 * side, 10), (-114, 70 * side, 39)],
            3.3,
            k.black,
        )
        k.pipe(
            "Upper rail", [(-223, 64 * side, 63), (-144, 66 * side, 72), (-30, 94 * side, 91)], 1.36, k.paint
        )
        k.pipe(
            "Canopy trim", [(-33, 88 * side, 92), (31, 75 * side, 140), (118, 99 * side, 140)], 1.42, k.alloy
        )
        k.box("Front marker", (-150, 72 * side, 64), (11, 3, 3.6), k.turn, 1.28, (0, -0.12, 0.227 * side))
        for u in range(6):
            k.disc("Intake fastener", (98 + u * 8, 124 * side, 68), 1.25, 1.71, k.alloy, (0, side, 0), 0, 6)
        k.pipe(
            "Cowl lip",
            [
                (191, 150 * side, 45),
                (215, 157 * side, 59),
                (242, 159 * side, 65),
                (269, 154 * side, 56),
                (293, 145 * side, 44),
            ],
            2.14,
            k.alloy,
        )
        k.pipe("Front edge", [(-303, 0, -7), (-274, 26 * side, 37), (-253, 45 * side, 57)], 1.31, k.paint)
        k.light((-248, 106 * side, -10), 4.36, _FRONT, k.turn, k.alloy)
        k.pipe(
            "Rocker pinstripe",
            [(-119, 82 * side, 6), (-32, 106 * side, 10), (31, 110 * side, 16), (100, 118 * side, 36)],
            1.84,
            k.accent,
        )
        k.pipe(
            "Scissor door",
            [
                (-3, 111 * side, 86),
                (-36, 102 * side, 5),
                (60, 113 * side, 4),
                (97, 118 * side, 36),
                (107, 123 * side, 96),
            ],
            1.11,
            k.black,
        )
        k.box("Flush release", (80, 120 * side, 79), (27, 4, 5.2), k.black, 1.9, (0, 0, side * 0.096))
        k.box("Release blade", (81, 122 * side, 79), (20, 1.2, 2.6), k.alloy, 0.56, (0, 0, side * 0.096))
        k.pipe(
            "Lower wishbone",
            [(-224, 62 * side, -9), (-179, 93 * side, 1), (-130, 62 * side, -9)],
            4.3,
            k.alloy,
        )
        k.box("Winglet", (-241, 116 * side, -12), (24, 5, 26), k.paint, 2.1)
        k.pipe("Mirror arm", [(8, 108 * side, 91), (-3, 136 * side, 104)], 2.73, k.black)
        k.box("Mirror", (-6, 139 * side, 106), (17, 26, 12), k.accent, 5.1)
        k.box("Mirror glass", (3, 139 * side, 106), (2, 21, 9), k.glass, 0.87)
        k.box("Side intake", (120, 119 * side, 51), (51, 9, 32), k.black, 4, (0, 0, side * 0.089))
        for j in range(3):
            k.box(
                "Intake blade",
                (119, 124 * side, 41 + j * 10),
                (46, 3, 2.41),
                k.alloy,
                1,
                (0, 0, side * 0.089),
            )
        for y in (65, 33):
            k.disc("Tail jet", (338, y * side, 13), 11.7, 21, k.chrome, _X, 1.7)
            k.disc("Tail jet core", (349, y * side, 13), 9.67, 2, k.seal, _X)
        k.pipe(
            "Tail chine",
            [(184, 99 * side, 109), (263, 98 * side, 107), (309, 91 * side, 85), (337, 80 * side, 38)],
            2.7,
            k.accent,
        )
        k.box("Wing pylon", (281, 78 * side, 130), (14, 8, 77), k.black, 3.61, (0, 0.32, 0))
        k.box("Wing foot", (270, 78 * side, 106), (34, 17, 6), k.alloy, 2.41, (0, 0.28, 0))
        k.box("Pylon bracket", (293, 78 * side, 165), (29, 16, 5), k.black, 2)
        k.box("Endplate", (294, 151 * side, 172), (60, 6, 33), k.paint, 2.93, (0, -0.088, 0))
        k.box("Endplate recess", (294, 154 * side, 174), (31, 2.4, 7), k.black, 0.94, (0, -0.088, 0))
        for u in (-1, 1):
            k.disc(
                "Endplate bolt",
                (294 + u * 22, 154 * side, 166 + u * 2),
                1.44,
                1.91,
                k.chrome,
                (0, side, 0),
                0,
                6,
            )
            k.box(
                "Wing marker",
                (294 + u * 7, 155.4 * side, 174 + u * 0.6),
                (8, 2, 3),
                k.red,
                0.73,
                (0, -0.088, 0),
            )
        k.box("Splitter lens", (-242, 119 * side, -10), (11, 2, 4), k.red, 0.92)
    k.box("Tail aerofoil", (285, 0, 169), (46, 304, 8), k.paint, 3.86, (0, -0.09, 0))
    k.box("Aerofoil flap", (315, 0, 178), (17, 302, 4), k.paint, 1.72, (0, -0.345, 0))
    k.box("Gurney lip", (323, 0, 182), (2.6, 302, 5.7), k.black, 1.14, (0, -0.107, 0))
    k.box("Trailing band", (306, 0, 171), (4, 298, 3.4), k.alloy, 1.32)


def _moon(k):
    k.hull(
        {
            0: [
                (k.glass, [4, 5, 6, 7, 19, 22, 23, 24, 29, 30, 31, 32, 44, 47, 48, 49, 51, 52]),
                (k.accent, [8, 9, 10, 20, 21, 33, 34, 35, 45, 46, 53, 54]),
                (k.black, [61, 62, 63, 64, 85, 86, 87, 88, *range(89, 101)]),
                (k.alloy, range(65, 85)),
            ],
            7: [
                (k.black, [6, 13, 20, 29, 36, 43, *range(46, 54), *range(56, 84)]),
                (k.accent, [7, 14, 30, 37]),
            ],
        }
    )
    k.box("Control console", (-16, 0, 43), (20, 46, 12), k.black, 4)
    k.box("Pilot bucket", (2, 0, 48), (12, 34, 22), k.leather, 5, (0, 0.13, 0))
    k.box("Pilot headrest", (5, 0, 59), (10, 20, 9), k.leather, 3.9)
    k.box("Visor recess", (-32, 0, 36), (14, 20, 6), k.black, 1.6)
    k.box("Instrument cover", (-39, 0, 36), (2, 17, 4.1), k.accent, 0.86)
    k.box("Keel", (25, 0, -9), (126, 58, 13), k.black, 5)
    for x, tag in [(-96, "F"), (-1, "M"), (95, "R")]:
        k.axle(tag, x, 67, 32, 36, "offroad")
        for s, _ in _SIDES:
            k.pipe("Rocker", [(x + 26, 32 * s, -6), (x, 64 * s, -27), (x - 4, 44 * s, -10)], 2.2, k.alloy)
            lower = Vector((x, 51 * s, -20))
            upper = Vector((x + 12, 43 * s, 17))
            axis = (upper - lower).normalized()
            k.disc("Upper pivot", upper, 4.37, 19, k.black, (0, s, 0), 0.93)
            k.disc("Lower pivot", lower, 4.17, 15, k.alloy, (0, s, 0), 0.93)
            k.disc("Damper", (lower + upper) * 0.5, 2.8, (upper - lower).length, k.chrome, axis)
            a = axis.orthogonal().normalized()
            b = axis.cross(a)
            k.disc("Shock nut", upper + Vector((0, 10 * s, 0)), 2.23, 2.1, k.alloy, (0, s, 0), 0, 6)
            k.disc("Shock collar", upper - axis * 4.3, 5.61, 2.36, k.accent, axis, 0.58, 16)
            k.disc("Shock collar", lower + axis * 4.6, 5.61, 2.36, k.accent, axis, 0.58, 16)
            spring = [
                lower.lerp(upper, t) + 4.1 * (cos(12 * pi * t) * a + sin(12 * pi * t) * b)
                for t in g.series(0.09, 0.88, 64)
            ]
            k.pipe("Coil", spring, 0.83, k.turn)

    def contour(name, indices, r, mat):
        k.pipe(name, [k.parts[0][0][i] for i in indices], r, mat, True)

    contour("Canopy rail", [11, 6, 7, 8, 9, 27, 26, 25, 24, 30], 1.93, k.chrome)
    contour("Canopy header", [2, 0, 3, 4, 5, 23, 22, 21, 19, 20], 1.21, k.black)
    contour("Armour band", [12, 10, 13, 31, 28, 29], 1.35, k.black)
    k.pipe(
        "Bow guard",
        [(-88, -42, 15), (-113, -35, 9), (-115, 0, 8), (-113, 35, 9), (-88, 42, 15)],
        2.95,
        k.black,
    )
    k.box("Bow grille", (-98, 0, 14), (8, 22, 15), k.seal, 2.1)
    for j in range(4):
        k.box("Air slot", (-102.3, 0, 9 + j * 3), (1.46, 21, 1.1), k.alloy, 0.41)
    k.box("Service panel", (-66, 0, 28.6), (31, 51, 2.9), k.alloy, 1.32, (0, -0.124, 0))
    for j in range(6):
        k.box(
            "Cooling vane",
            (-78 + 4.8 * j, 0, 28.9 + j * 0.6),
            (2.3, 42, 1.9),
            k.black,
            0.78,
            (0, -0.124, 0),
        )
    k.box("Roof beacon", (-9, 0, 73), (16, 26, 6), k.accent, 2.42)
    k.box("Beacon slit", (-17.3, 0, 74), (2, 21, 2.18), k.lamp, 0.91)
    # Deployable instrument deck and insulated battery boxes.
    solar = g.material("Moon_Photovoltaic", (0.009, 0.061, 0.349), 0.12, 0.412, 0.068)

    def array_part(name, point, size, finish, radius=0):
        # Incline the entire cell grid together about the forward hinge.
        x, y, z = point
        k.box(name, (x, y, z + (x - 28) * 0.084), size, finish, radius, (0, -0.084, 0))

    for s, _ in _SIDES:
        k.pipe("Window mullion", [(-25, 7 * s, 63), (-37, 11 * s, 43)], 1.17, k.chrome)
        k.pipe("Window mullion", [(-6, 22 * s, 66), (-4, 36 * s, 48)], 1.31, k.black)
        k.pipe("Window mullion", [(13, 7 * s, 69), (29, 11 * s, 53)], 1.25, k.black)
        k.disc("Pod mounting", (-103, 21 * s, 25), 12.6, 15, k.black, _X, 2.94)
        k.light((-111, 21 * s, 25), 11.8, _FRONT, k.lamp, k.black)
        k.box("Fog lamp tab", (-108, 38 * s, 10), (9, 9, 8), k.black, 1.5)
        k.light((-112, 39 * s, 10), 5.15, (-0.97, 0.23 * s, 0.035), k.lamp, k.black)
        k.pipe(
            "Pod cable",
            [(-102, 22 * s, 24), (-94, 30 * s, 28), (-90, 32 * s, 23), (-86, 30 * s, 21)],
            1.3,
            k.seal,
        )
        k.box("Forward trim", (-44, 48 * s, 25), (82, 2.25, 3.6), k.black, 0.85, (0, -0.13, s * 0.19))
        k.box("Rear service panel", (117, 58 * s, 40), (62, 5, 14), k.paint, 2.3, (0, -0.076, s * 0.006))
        k.box("Identification band", (117, 61 * s, 36), (62, 2.21, 7), k.accent, 0.94, (0, -0.076, s * 0.006))
        for j in range(5):
            k.disc(
                "Panel retainer", (94 + 12 * j, 61 * s, 42 + j * 0.89), 0.92, 1.61, k.black, (0, s, 0), 0, 6
            )
        for u in (-1, 1):
            k.disc("Retaining cap", (53 + 29 * u, 62 * s, 39), 1.12, 1.73, k.black, (0, s, 0), 0, 8)
            array_part("Solar frame", (80, (32 + 18 * u) * s, 66.72), (104, 1.33, 2.21), k.chrome, 0.57)
            array_part("Bus ribbon", (80, (32 + 8 * u) * s, 66.66), (99, 0.38, 0.51), k.alloy)
            k.box("Array hinge", (80 + 29 * u, 54 * s, 55), (16, 6, 8), k.black, 1.1)
            k.disc("Pivot lock", (80 + 29 * u, 57 * s, 55), 2.15, 1.68, k.chrome, (0, s, 0), 0, 6)
        for j in range(8):
            for dy in (-9, 9):
                array_part("Cell conductor", (38 + j * 12, (32 + dy) * s, 66.67), (0.33, 16, 0.44), k.alloy)
        k.box("Side navigation light", (145, 56 * s, 41), (6.3, 4.4, 5.2), k.turn, 1.7)
        k.pipe("Bumper return", [(-111, 35 * s, 9), (-102, 41 * s, 11), (-83, 42 * s, 12)], 2.3, k.alloy)
        k.light((-95, 34 * s, 19), 3.2, _FRONT, k.turn, k.alloy)
        k.light((155, 42 * s, 41.5), 4.74, _X, k.red, k.alloy)
        k.box("Rear array brace", (123, 32 * s, 68), (7, 35, 12), k.black, 1.65)
        k.box("Battery bank", (80, 32 * s, 59), (107, 39, 13), k.alloy, 3.6)
        array_part("Solar blanket", (80, 32 * s, 65), (101, 36, 3), solar, 1.17)
        for j in range(9):
            array_part("Cell rib", (32 + 12 * j, 32 * s, 66.6), (0.73, 35, 0.51), k.alloy)
        array_part("Cell bar", (80, 32 * s, 66.6), (99, 0.56, 0.51), k.alloy)
        k.pipe(
            "Tie rail",
            [(24, 54 * s, 52), (29, 55 * s, 67), (139, 55 * s, 75), (145, 54 * s, 51)],
            1.67,
            k.black,
        )
        k.box("Side panel", (53, 58 * s, 33), (65, 6, 21), k.paint, 2.1)
        k.box("Side stripe", (53, 61 * s, 26), (64, 1.5, 5.35), k.accent, 0.68)
        k.badge("MT 68", (53, 61.34 * s, 35), 13.5, k.black, s)
        k.pipe(
            "Hydraulic line",
            [(-82, 38 * s, 22), (-46, 48 * s, 28), (-4, 57 * s, 33), (23, 57 * s, 30)],
            1.3,
            k.black,
        )
    k.box("Rear impact beam", (153, 0, 32), (14, 102, 8), k.black, 2)
    k.disc("Antenna base", (118, 0, 59), 10, 14, k.black, _Z, 2)
    k.disc("Antenna mast", (118, 0, 72), 2.4, 23, k.alloy, _Z)
    k.disc("Transponder", (118, 0, 83), 9.48, 5.3, k.paint, _Z, 1.7)
    k.disc("Radar ring", (118, 0, 85), 8.7, 2.35, k.accent, _Z, 0.85)


def _track(k, side):
    """Continuous rubber belt, separate steel shoes and six hub assemblies."""
    center_y = 65 * side
    x0, x1, z, r = 65, 196, -11.91, 32.6
    span = x1 - x0
    perimeter = 2 * (span + pi * r)

    def point(t):
        if t <= span:
            return x0 + t, z - r, 0
        if t <= span + pi * r:
            a = (t - span) / r
            return x1 + r * sin(a), z - r * cos(a), a
        if t <= 2 * span + pi * r:
            return x1 - (t - span - pi * r), z + r, pi
        a = pi + (t - 2 * span - pi * r) / r
        return x0 + r * sin(a), z - r * cos(a), a

    sections = []
    for t in g.series(0, perimeter, 104):
        x, h, a = point(t)
        sections.append(
            [
                k.pos((x + d * sin(a), center_y + y, h - d * cos(a)))
                for y, d in [(-17, -4), (-17, 1), (17, 1), (17, -4)]
            ]
        )
    g.grid("Endless track", sections, k.seal, loop=True, smooth=False)
    for i in range(46):
        x, h, a = point(i * perimeter / 46)
        k.box(
            "Track shoe",
            (x + 2 * sin(a), center_y, h - 2 * cos(a)),
            (7.9, 37, 2.8),
            k.black,
            0.46,
            (0, -a, 0),
        )
    k.box("Bogies", (131, 54 * side, -9), (150, 15, 22), k.black, 5)
    for x, h, radius in [
        (65, -12, 27.3),
        (196, -12, 27.3),
        (111, -22, 16.8),
        (150, -22, 16.8),
        (110, 6, 8.7),
        (151, 6, 8.7),
    ]:
        normal = (0, side, 0)
        k.disc("Return roller", (x, center_y, h), radius, 31, k.seal, normal, 1)
        k.disc("Road wheel", (x, 79 * side, h), radius * 0.865, 4, k.paint, normal, 1.2)
        k.disc("Hub plate", (x, 81 * side, h), radius * 0.61, 2, k.black, normal, 0.58)
        k.disc("Hub rim", (x, 82 * side, h), radius * 0.43, 3, k.accent, normal, 0.91)
        k.disc("Bogie axle", (x, 84 * side, h), radius * 0.246, 3, k.paint, normal, 0.36, 12)
        if radius > 20:
            for j in range(8):
                a = j * pi / 4
                k.disc(
                    "Wheel stud",
                    (x + radius * 0.7 * cos(a), 82 * side, h + radius * 0.7 * sin(a)),
                    1.34,
                    2,
                    k.alloy,
                    normal,
                    0,
                    6,
                )


def _goliath(k):
    k.hull(
        {
            15: [
                (k.glass, [9, 11, 39, 41, 78, 80]),
                (k.black, [14, 15, 18, 19, 20, 43, 44, 47, 48, 49, 68, 69]),
            ],
            20: [(k.black, [*range(31, 53), 76]), (k.accent, [0, 1, 4, 61, 63, 66, 67, 70, 71])],
        }
    )
    k.cockpit(-7, 61, 61.4, 32, 24, 18)
    k.box("Cab lining", (14, 0, 76), (3, 144, 29), k.leather, 1.2)
    k.axle("F", -132, 63, 38, 31, "truck")
    k.box("Chassis", (36, 0, -8), (359, 67, 18), k.black, 4)
    k.box("Radiator casing", (-165, 0, 27), (24, 76, 50), k.paint, 4.3, (0, 0.195, 0))
    k.box("Radiator recess", (-179, 0, 28), (7, 66, 40), k.seal, 2, (0, 0.195, 0))
    for y in range(-30, 31, 5):
        k.box("Grille bar", (-184, y, 27), (4.6, 2.52, 40), k.paint, 0.91, (0, 0.195, 0))
    k.box("Bumper", (-183, 0, 3), (16, 153, 15), k.black, 1.65)
    k.box("Tow frame", (-192, 0, 7), (11, 54, 20), k.paint, 2.4)
    k.disc("Winch drum", (-199, 0, 10), 6.3, 43, k.alloy, (0, 1, 0), 1)
    for y in range(-18, 19, 3):
        k.disc("Hawser", (-199, y, 10), 7.5, 1.85, k.black, (0, 1, 0), 0.62, 14)
    k.box("Hood ridge", (-95, 0, 58.8), (122, 3.1, 2.2), k.black, 0.9, (0, -0.125, 0))
    k.pipe(
        "Windshield frame",
        [(-36, -69, 65), (-23, -69, 90), (-23, 69, 90), (-36, 69, 65)],
        2.3,
        k.paint,
        True,
    )
    k.pipe("Center mullion", [(-36, 0, 65), (-23, 0, 90)], 1.8, k.paint)
    k.box("Cab visor", (-34, 0, 95), (19, 129, 5), k.paint, 1.75)
    for y in range(-52, 53, 26):
        k.light((-42, y, 96), 2.2, _FRONT, k.turn, k.black)
    k.box("Tail beam", (250, 0, 1), (14, 168, 14), k.black, 2)
    k.box("Bed floor", (128, 0, 54), (220, 82, 6), k.black, 1.5)
    for i in range(13):
        k.box("Floor rib", (27 + i * 17, 0, 57), (2.5, 75, 2.2), k.alloy, 0.53)
    for s, _ in _SIDES:
        _track(k, s)
        k.pipe(
            "Fender edge",
            [
                (-177, s * 69, 20),
                (-157, s * 81, 32),
                (-109, s * 81, 32),
                (-50, s * 81, -4),
                (14, s * 81, -9),
            ],
            1.95,
            k.paint,
        )
        k.box("Step", (-21, s * 82, -7), (65, 17, 6), k.black, 1.3)
        k.light((-165, s * 61, 38), 11.3, _FRONT, k.lamp, k.paint)
        k.light((-176, s * 64, 19), 4.1, _FRONT, k.turn, k.black)
        k.light((250, s * 64, 18), 5, _X, k.red, k.black)
        k.pipe(
            "Guard hoop",
            [(-174, s * 47, 24), (-174, s * 47, 51), (-174, s * 75, 51), (-174, s * 75, 24)],
            1.3,
            k.black,
        )
        k.box("Headlamp bracket", (-160, s * 61, 29), (27, 16, 7), k.paint, 1.4)
        k.box("Hood trim", (-99, s * 54, 58), (117, 2.5, 2.5), k.paint, 0.8, (0, -0.125, s * 0.225))
        for j in range(6):
            k.disc("Hood bolt", (-136 + 17 * j, s * (45 + 4 * j), 53 + 2.16 * j), 1.02, 2, k.black, _Z, 0, 6)
        for hh in (23, 48):
            k.box("Door hinge", (-35, 77 * s, hh), (11, 5, 5.6), k.paint, 1.14)
            k.disc("Hinge pin", (-34, 80 * s, hh), 1.31, 8, k.black, _Z, 0, 8)
        k.box("Bin lid", (55, 89 * s, 74), (48, 20, 4.5), k.paint, 1.52)
        for dx in (-17, 17):
            k.box("Case strap", (55 + dx, 97 * s, 58), (4.7, 2.5, 34), k.paint, 0.92)
            k.disc("Case stud", (55 + dx, 99 * s, 47), 1.07, 1.41, k.black, (0, s, 0), 0, 6)
        k.box("Side grille", (196, 83 * s, 61), (46, 5, 40), k.seal, 1.47)
        for dx in range(176, 219, 6):
            k.box("Side fin", (dx, 87 * s, 61), (3.45, 5.8, 40), k.paint, 1.2)
        k.box("Door step lip", (-21, 89 * s, -5), (59, 4, 6.3), k.paint, 1.1)
        for j in range(8):
            k.box("Non-slip strip", (-45 + j * 7, 84 * s, -3.8), (2, 11, 1.7), k.seal, 0.53)
        for z in (19, 48):
            k.box("Radiator support", (-193 + z * 0.195, s * 29, z), (3.1, 7.6, 3.6), k.paint, 0.69)
        for x in (44, 111, 189, 228):
            k.pipe(
                "Grab handle",
                [(x - 6, s * 83, 85), (x - 6, s * 88, 85), (x + 6, s * 88, 85), (x + 6, s * 83, 85)],
                0.92,
                k.black,
            )
        k.box("Tow lug", (-193, 48 * s, 1), (10, 10, 16), k.paint, 2.3)
        k.pipe(
            "Tow eye",
            [
                (-193, 48 * s, 5),
                (-204, 48 * s, 3),
                (-207, 48 * s, -4),
                (-202, 48 * s, -9),
                (-191, 48 * s, -9),
            ],
            1.6,
            k.alloy,
            True,
        )
        k.pipe("Wiper", [(-26, 37 * s, 90), (-34, 50 * s, 69), (-33, 12 * s, 70)], 1.01, k.black)
        k.box("Side vent", (-103, s * 56, 44), (44, 5, 15), k.black, 1.72, (0, 0, s * 0.214))
        for j in range(7):
            k.box(
                "Louver",
                (-121 + j * 6, s * (54.8 + j * 1.25), 44),
                (3.3, 3, 13),
                k.paint,
                0.94,
                (0, 0.13, s * 0.214),
            )
        k.pipe(
            "Door seam",
            [(-35, 69 * s, 64), (-36, 76 * s, 20), (-26, 80 * s, 5), (15, 81 * s, 5), (15, 81 * s, 65)],
            0.87,
            k.black,
        )
        k.pipe(
            "Window surround",
            [(-34, 70 * s, 65), (-21, 70 * s, 89), (16, 82 * s, 89), (16, 82 * s, 65)],
            1.76,
            k.paint,
            True,
        )
        k.pipe("Mirror stay", [(-31, 70 * s, 74), (-41, 95 * s, 86), (-41, 95 * s, 92)], 1.37, k.black)
        k.box("Mirror casing", (-41, 96 * s, 96), (5, 11, 16), k.paint, 1.75)
        k.box("Mirror face", (-38, 96 * s, 96), (1, 9, 13), k.glass, 0.38)
        k.box("Door handle", (6, 83 * s, 53), (14, 4, 3), k.black, 0.91)
        k.box("Sponson", (131, 82 * s, 28), (207, 12, 6), k.paint, 1.5)
        for z in (34, 89):
            k.box("Armour seam", (131, 81 * s, z), (226, 4, 4), k.paint, 1)
            for u in range(10):
                k.disc("Rivet", (28 + 23 * u, 84 * s, z), 1.36, 1.58, k.black, (0, s, 0), 0.24, 8)
        for x in (22, 84, 160, 235):
            k.box("Brace", (x, 82 * s, 62), (5.5, 4.4, 56), k.paint, 1)
        k.box("Storage bin", (55, 88 * s, 58), (45, 17, 34), k.accent, 2.2)
        k.box("Bin latch", (55, 97 * s, 64), (10, 3, 7), k.black, 0.97)
        k.box("Field marking", (122, 82 * s, 63), (65, 3, 25), k.accent, 1.1)
        k.badge("H-12", (122, 84 * s, 63), 16, k.black, s)

        k.pipe(
            "Bed rail",
            [(25, 77 * s, 94), (25, 77 * s, 103), (234, 77 * s, 103), (234, 77 * s, 94)],
            1.97,
            k.black,
        )
        for x in (85, 160):
            k.box("Rail support", (x, 77 * s, 97), (3, 4, 12), k.black, 0.8)
        for x in (61, 128, 192):
            k.box("Bench cushion", (x, 51 * s, 60), (60, 29, 8), k.black, 3.2)
            k.box("Bench back", (x, 68 * s, 73), (60, 6, 24), k.black, 2.42)
        k.box("Tailgate hinge", (252, 43 * s, 18), (7, 23, 8), k.black, 2)
    for z in range(22, 93, 22):
        k.box("Tailgate rib", (247, 0, z), (4, 151, 4), k.paint, 1)


def _dakota(k):
    k.hull(
        {
            0: [
                (
                    k.black,
                    [
                        0,
                        1,
                        2,
                        4,
                        6,
                        7,
                        8,
                        10,
                        11,
                        12,
                        13,
                        14,
                        15,
                        16,
                        25,
                        26,
                        *range(52, 58),
                        64,
                        65,
                        *range(110, 120),
                    ],
                ),
                (k.seal, [21, 22, 27, 28, 29]),
                (
                    k.accent,
                    [
                        46,
                        47,
                        49,
                        50,
                        78,
                        79,
                        80,
                        81,
                        88,
                        89,
                        90,
                        91,
                        92,
                        93,
                        96,
                        97,
                        104,
                        105,
                        106,
                        107,
                        108,
                        109,
                    ],
                ),
            ],
        }
    )
    y = 103.5
    k.wheel("F", -119, y, 48, 25, "wire")
    k.wheel("R", 133, y, 49.5, 32, "wire")
    k.wheel("Side", 58, -94, 45, 29, "wire")
    k.disc("Sidecar axle", (58, 5, -3), 6.7, 193, k.black, (0, 1, 0), 1)
    for x in (-34, 82):
        k.pipe("Outrigger", [(x, 30, 7), (x, 72, 2), (x, 95, 48)], 4.5, k.chrome)
        k.pipe("Chassis brace", [(x, 40, 52), (x, 91, 5)], 3.1, k.black)
    for x, cy, z, r, width, t0, t1 in [
        (-119, y, 0, 54, 34, 0.34, 2.6),
        (133, y, 1.5, 56, 39, 0.35, 2.74),
        (58, -94, -3, 51, 35, 0.11, 3.01),
    ]:
        rows = []
        for t in g.series(t0, t1, 30):
            rows.append(
                [
                    k.pos((x + (r + d) * cos(t), cy + w * width, z + (r + d) * sin(t)))
                    for w, d in [
                        (-0.52, -6),
                        (-0.45, -1),
                        (-0.3, 1.2),
                        (0, 2.1),
                        (0.3, 1.2),
                        (0.45, -1),
                        (0.52, -6),
                    ]
                ]
            )
        g.grid("Mudguard", rows, k.paint)
        for side in (-1, 1):
            k.pipe(
                "Arch band",
                [
                    (x + (r - 4) * cos(t), cy + side * 0.52 * width, z + (r - 4) * sin(t))
                    for t in g.series(t0, t1, 26)
                ],
                1.3,
                k.chrome,
            )
    k.box("Saddle", (57, y, 101), (93, 43, 14), k.leather, 6.7)
    k.pipe(
        "Saddle seam",
        [
            (17, y - 20, 105),
            (97, y - 20, 105),
            (101, y - 17, 105),
            (101, y + 17, 105),
            (97, y + 20, 105),
            (17, y + 20, 105),
        ],
        0.76,
        k.black,
        True,
    )
    k.disc("Speedometer", (-65, y, 132), 10, 9, k.chrome, (0.41, 0, 0.91), 1.67)
    k.disc("Dial", (-63, y, 136), 8.22, 1.78, k.black, (0.41, 0, 0.91), 0.74)
    k.pipe("Needle", [(-63, y, 137), (-61, y + 6, 136)], 0.74, k.red)
    k.pipe(
        "Front brake line",
        [(-67, y - 37, 144), (-82, y - 26, 114), (-91, y - 25, 82), (-95, y - 26, 34), (-112, y - 21, 8)],
        1.28,
        k.seal,
    )
    k.pipe(
        "Clutch cable",
        [(-68, y + 38, 144), (-75, y + 23, 119), (-68, y + 22, 93), (-61, y + 26, 55), (-40, y + 27, 34)],
        1.31,
        k.black,
    )
    for j in range(9):
        k.box("Seat pleat", (22 + 9 * j, y, 108), (8.5, 38, 4.2), k.leather, 1.97)
    k.disc("Fuel cap", (-23, y, 128), 5.74, 3.1, k.chrome, _Z, 1.1)
    k.pipe(
        "Throttle bar",
        [
            (-62, y - 62, 144),
            (-65, y - 31, 144),
            (-68, y - 18, 128),
            (-68, y + 18, 128),
            (-65, y + 31, 144),
            (-62, y + 62, 144),
        ],
        3.2,
        k.chrome,
    )
    k.pipe("Steering neck", [(-50, y, 81), (-73, y, 125)], 7.3, k.black)
    k.box("Fork clamp", (-78, y, 91), (13, 50, 13), k.alloy, 3.1)
    k.box("Fork clamp", (-68, y, 115), (12, 51, 9), k.black, 2.79)
    k.light((-95, y, 102), 18.9, (-1, 0, 0.07), k.lamp)
    k.light((177, y, 81), 7.7, _X, k.red, k.black)
    for s, _ in _SIDES:
        k.pipe("Upper fork", [(-119, y + s * 19, 0), (-66, y + s * 19, 118)], 4.4, k.chrome)
        k.pipe("Fork slider", [(-119, y + s * 19, 0), (-100, y + s * 19, 43)], 6.1, k.black)
        k.disc("Axle cap", (-119, y + s * 22, 0), 4.1, 4.74, k.alloy, (0, s, 0), 0.8, 8)
        k.disc("Hand grip", (-64, y + s * 54, 144), 4.4, 22, k.seal, (0, s, 0), 1.3)
        k.disc("Bar end", (-64, y + s * 65, 144), 4.18, 2.3, k.chrome, (0, s, 0), 0.68)
        k.box("Rocker switch", (-65, y + s * 41, 144), (11, 8, 10), k.black, 2.32)
        k.box("Switch cap", (-63, y + s * 41, 149), (4, 5, 3), k.red, 0.89)
        k.pipe(
            "Lever", [(-66, y + s * 41, 144), (-74, y + s * 44, 145), (-74, y + s * 61, 144)], 1.33, k.chrome
        )
        k.disc("Tank emblem", (-22, y + s * 21, 94), 5.4, 2.5, k.chrome, (0, s, 0), 0.86)
        k.disc("Tank enamel", (-22, y + s * 22.5, 94), 3.87, 1.82, k.black, (0, s, 0), 0.58)
        k.pipe("Mirror stalk", [(-64, y + s * 36, 143), (-70, y + s * 47, 166)], 1.48, k.chrome)
        k.disc("Mirror", (-71, y + s * 50, 166), 9.6, 5.7, k.chrome, _X, 2.4)
        k.disc("Mirror glass", (-68, y + s * 50, 166), 8.2, 1.4, k.glass, _X, 0.62)
        k.light((-82, y + s * 32, 96), 5.4, _FRONT, k.turn)
        k.pipe(
            "Swing arm", [(26, y + s * 21, 0), (132, y + s * 21, 1.5), (68, y + s * 21, 57)], 4.37, k.black
        )
        k.pipe("Spring shaft", [(111, y + s * 24, 2), (89, y + s * 24, 77)], 3.13, k.chrome)
        k.pipe(
            "Spring",
            [
                (111 - 22 * t + 5.5 * cos(18 * pi * t), y + s * 24 + 5.5 * sin(18 * pi * t), 2 + 75 * t)
                for t in g.series(0.13, 0.89, 88)
            ],
            1.34,
            k.accent,
        )
        k.disc("V twin casing", (4, y + s * 23, 23), 20, 10, k.alloy, (0, s, 0), 3)
        for j in range(8):
            angle = j * pi / 4
            k.disc(
                "Cover bolt",
                (4 + 17 * cos(angle), y + s * 28.4, 23 + 17 * sin(angle)),
                1.32,
                1.82,
                k.black,
                (0, s, 0),
                0,
                6,
            )
        k.disc("Clutch cover", (4, y + s * 28, 23), 14, 4, k.chrome, (0, s, 0), 1.7)
        for j in range(6):
            k.box(
                "Cylinder fin",
                (-20 - j * 1.47, y + s * 22, 43 + j * 4),
                (24, 12, 2.1),
                k.alloy,
                0.85,
                (0, -0.33, 0),
            )
        k.pipe(
            "Header",
            [
                (-35, y + s * 23, 47),
                (-48, y + s * 30, 27),
                (-43, y + s * 30, 6),
                (-23, y + s * 30, -3),
                (75, y + s * 30, 1),
                (123, y + s * 30, 17),
            ],
            4.2,
            k.chrome,
        )
        k.disc("Silencer", (138, y + s * 30, 22), 7.83, 70, k.chrome, (1, 0, 0.33), 2.8)
        k.disc("Outlet", (171.5, y + s * 30, 33), 5.52, 2, k.seal, (1, 0, 0.33))
        k.pipe(
            "Fuel return", [(25, y + s * 23, 65), (18, y + s * 26, 45), (20, y + s * 26, 33)], 2.42, k.alloy
        )
        k.disc("Cylinder cover", (31, y + s * 25, 41), 12, 12, k.chrome, (0, s, 0), 3)
        k.disc("Cylinder inset", (31, y + s * 31, 41), 7, 2, k.black, (0, s, 0), 0.85)
        k.pipe(
            "Tank accent",
            [(-54, y + s * 19, 93), (-17, y + s * 21, 82), (12, y + s * 20, 90)],
            2.2,
            k.accent,
        )
    k.box("Passenger seat", (47, -14, 12), (96, 84, 23), k.leather, 8)
    for j in range(7):
        k.box("Seat channel", (71, -47 + 11 * j, 53), (6.5, 9.8, 54), k.leather, 2.92, (0, 0.21, 0))
    k.box("Bolstered seat back", (84, -14, 47), (25, 84, 85), k.leather, 11, (0, 0.21, 0))
    k.box("Padded headrest", (95, -14, 99), (18, 48, 28), k.leather, 6.7, (0, 0.21, 0))
    for s, _ in _SIDES:
        k.pipe(
            "Harness",
            [(90, -14 + s * 20, 86), (74, -14 + s * 20, 76), (55, -14 + s * 14, 21)],
            3.73,
            k.black,
        )
        k.light((-168, -14 + s * 27, 32), 8.4, (-1, 0, 0.08), k.accent)
        k.pipe(
            "Tub rail",
            [
                (-160, -14 + s * 40, 38),
                (-47, -14 + s * 60, 63),
                (-23, -14 + s * 63, 68),
                (104, -14 + s * 63, 70),
            ],
            1.6,
            k.chrome,
        )
        k.pipe(
            "Side seam",
            [(-177, -14 + s * 46, 11), (-22, -14 + s * 72, 11), (103, -14 + s * 72, 11)],
            1.25,
            k.chrome,
        )
        for j in range(6):
            k.disc(
                "Sidecar bolt",
                (-142 + 17 * j, -14 + s * (53 + 2.74 * j), 13),
                1.11,
                1.79,
                k.alloy,
                (0, s, 0),
                0,
                6,
            )
        k.disc("Glass clamp", (-22, -14 + s * 60, 69), 3.83, 6, k.black, (0, s, 0), 1.2)
        k.disc("Clamp screw", (-22, -14 + s * 63, 69), 1.97, 1.21, k.chrome, (0, s, 0), 0, 6)
        k.light((143, -14 + s * 41, 27), 7.8, _X, k.red)
        k.pipe(
            "Sidecar accent",
            [
                (-158, -14 + s * 40, 37),
                (-24, -14 + s * 64, 66),
                (103, -14 + s * 64, 66),
                (130, -14 + s * 49, 55),
            ],
            2.16,
            k.accent,
        )
    k.pipe(
        "Sidecar push bar", [(-133, -71, 15), (-181, -59, 11), (-184, 29, 11), (-133, 42, 15)], 3, k.chrome
    )
    k.pipe(
        "Roll hoop",
        [(112, -63, 56), (112, -63, 103), (112, -49, 117), (112, 21, 117), (112, 35, 103), (112, 35, 56)],
        3.55,
        k.chrome,
    )
    wind = [(-23, -76, 67), (-46, -14, 68), (-23, 47, 67), (-10, 27, 99), (-23, -14, 106), (-10, -55, 99)]
    k.pipe("Flyscreen gasket", wind, 1.95, k.chrome, True)
    g.mesh("Flyscreen", [k.pos(v) for v in wind], [(0, 5, 4), (0, 4, 1), (1, 4, 3), (1, 3, 2)], k.glass)
    k.pipe("Flyscreen seal", [(x + 0.49, y, z - 0.72) for x, y, z in wind], 2.47, k.seal, True)
    k.pipe("Glass bead", [(x - 1.94, y, z + 0.64) for x, y, z in wind], 1.38, k.chrome, True)
    k.disc("Sidecar number rim", (-34, -83, 33), 24.5, 3.92, k.black, (0, -1, 0), 1.39, 36)
    k.disc("Sidecar medallion", (-34, -84, 33), 22, 4.1, k.accent, (0, -1, 0), 1.23)
    k.badge("07", (-34, -86.2, 33), 30, k.black)
    k.pipe("Nose stripe", [(-164, -14, 41), (-48, -14, 70)], 4.65, k.accent)


def build(key, groups):
    kit = _Kit(key, groups)
    if key == "wonderwagon":
        _wonderwagon(kit)
    elif key == "chrono_stinger":
        _chrono(kit)
    elif key == "moon_trekker":
        _moon(kit)
    elif key == "goliath_halftrack":
        _goliath(kit)
    elif key == "dakota_stunt_cycle":
        _dakota(kit)
    return list(kit.ids)
