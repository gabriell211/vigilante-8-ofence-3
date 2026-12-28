"""Small Z-up geometry vocabulary shared by the Unity bake and Blender."""

from math import cos, hypot, radians, sin, tau

# sRGB, metalness, smoothness, radiance
PAINT = {
    "concrete": ("908d83", 0, 0.30, 0),
    "ivory": ("ebe6d5", 0.35, 0.57, 0),
    "steel": ("657583", 0.72, 0.58, 0),
    "dark": ("343d46", 0.50, 0.42, 0),
    "silver": ("bac6c8", 0.87, 0.68, 0),
    "glass": ("256078", 0.65, 0.92, 0),
    "red": ("b52c1a", 0.42, 0.48, 0),
    "orange": ("e76419", 0.35, 0.51, 0),
    "yellow": ("efaa28", 0.33, 0.52, 0),
    "blue": ("18527b", 0.40, 0.5, 0),
    "teal": ("1c7776", 0.32, 0.5, 0),
    "rust": ("89482c", 0.47, 0.26, 0),
    "black": ("171a20", 0.14, 0.32, 0),
    "wood": ("684734", 0, 0.26, 0),
    "snow": ("deeff6", 0, 0.43, 0),
    "stone": ("665c54", 0.02, 0.24, 0),
    "amber": ("ff962d", 0.05, 0.54, 5),
    "light": ("c3ebff", 0.10, 0.51, 6),
    "hot": ("ff4314", 0.1, 0.51, 7),
    "aqua": ("36edff", 0.12, 0.55, 5),
    "fir": ("173b33", 0, 0.2, 0),
    "moss": ("586431", 0, 0.2, 0),
    "reed": ("938552", 0, 0.22, 0),
    "sand": ("a35031", 0.03, 0.17, 0),
    "ridge": ("493e38", 0.03, 0.23, 0),
    "slate": ("535d63", 0.02, 0.31, 0),
    "sea": ("316973", 0.23, 0.91, 0),
    "salvage": ("656042", 0.43, 0.26, 0),
}


def unit(v):
    d = hypot(*v)
    if d < 1e-8:
        raise ValueError("Zero length part")
    return tuple(x / d for x in v)


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return y * k - z * j, z * i - x * k, x * j - y * i


def frame(a, b):
    w = unit([v - u for u, v in zip(a, b)])
    u = unit(cross((0, 1, 0) if abs(w[2]) > 0.94 else (0, 0, 1), w))
    return u, cross(w, u)


class Model:
    def __init__(self):
        self.verts, self.faces, self.paints = [], [], []
        self._lookup = {}

    def face(self, points, mat):
        if mat not in PAINT:
            raise KeyError(mat)
        ids = []
        for point in points:
            vertex = tuple(round(x, 2) for x in point)
            index = self._lookup.get(vertex)
            if index is None:
                index = len(self.verts)
                self._lookup[vertex] = index
                self.verts.append(vertex)
            if index not in ids:
                ids.append(index)
        if len(ids) < 3:
            return
        self.faces.append(tuple(ids))
        self.paints.append(mat)

    def _join(self, base, lid, mat, caps):
        n = len(base)
        for i in range(n):
            self.face([base[i - 1], base[i], lid[i], lid[i - 1]], mat)
        if caps:
            self.face(base[::-1], mat)
            self.face(lid, mat)

    def box(self, center, size, mat, yaw=0):
        x, y, z = center
        h, w, r = (j / 2 for j in size)
        t = radians(yaw)
        xy = [
            (x + i * cos(t) - j * sin(t), y + i * sin(t) + j * cos(t))
            for i, j in ((-h, -w), (h, -w), (h, w), (-h, w))
        ]
        self._join([(i, j, z - r) for i, j in xy], [(i, j, z + r) for i, j in xy], mat, True)

    def _extrude(self, a, b, uv, r, s, mat):
        u, v = frame(a, b)

        def ring(c, radius):
            return [tuple(w + radius * (x * i + y * j) for w, i, j in zip(c, u, v)) for x, y in uv]

        self._join(ring(a, r), ring(b, s), mat, True)

    def beam(self, a, b, width, mat):
        self._extrude(a, b, [(-1, -1), (1, -1), (1, 1), (-1, 1)], width / 2, width / 2, mat)

    def pipe(self, a, b, r, mat, n=12, top=None):
        uv = [(cos(tau * i / n), sin(tau * i / n)) for i in range(n)]
        self._extrude(a, b, uv, r, r if top is None else top, mat)

    def ball(self, center, radii, mat, n=10):
        x, y, z = center
        a, b, c = radii
        m = max(3, n // 2)
        last = []
        for k in range(m + 1):
            f = tau * (0.5 * k / m - 0.25)
            ring = [
                (x + a * cos(tau * i / n) * cos(f), y + b * sin(tau * i / n) * cos(f), z + c * sin(f))
                for i in range(n)
            ]
            if k:
                self._join(last, ring, mat, False)
            last = ring

    def triangles(self):
        for face, mat in zip(self.faces, self.paints):
            for k in range(2, len(face)):
                yield face[0], face[k - 1], face[k], mat
