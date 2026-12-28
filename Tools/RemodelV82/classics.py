"""Retopology of five bodies using section and axle landmarks from the supplied OBJ groups.

Each index addresses the original group directly. Indices >= 100 are in the
second half. Lengths, paint, window splits and mechanical trim are art choices.
The input has no atlas, normals, pivots or real world scale.
"""

import itertools
from math import cos, pi, sin, sqrt
from types import SimpleNamespace

import geometry as g
import rolling

# Group pair, overall length, track and height corrections, rocker clearance,
# arch corners, roof corners, daylight openings, paint, tyre radius and style.
SPECS = {
    "thunderbolt": (
        (6, 11),
        4.68,
        0.99,
        1.03,
        0.205,
        (11, 12, 114, 110),
        (5, 7, 113, 102),
        (),
        (0.013, 0.054, 0.246),
        0.332,
        "sport",
    ),
    "el_guerrero": (
        (0, 2),
        4.77,
        1.0,
        1.05,
        0.22,
        (25, 27, 128, 129),
        (22, 20, 144, 142),
        (),
        (0.47, 0.012, 0.018),
        0.335,
        "sport",
    ),
    "marathon": (
        (0, 6),
        4.66,
        0.91,
        1.0,
        0.216,
        (19, 0, 107, 101),
        (5, 10, 104, 111),
        (0.456,),
        (0.914, 0.351, 0.008),
        0.343,
        "sport",
    ),
    "excelsior_stretch": (
        (0, 3),
        6.25,
        0.99,
        1.14,
        0.195,
        (35, 47, 123, 140),
        (26, 28, 125, 135),
        (0.235, 0.452, 0.685, 0.867),
        (0.009, 0.012, 0.019),
        0.32,
        "wire",
    ),
    "palomino_xiii": (
        (8, 13),
        4.23,
        0.925,
        1.07,
        0.158,
        (43, 32, 128, 125),
        (42, 39, 38, 122),
        (0.70,),
        (0.855, 0.147, 0.016),
        0.312,
        "sport",
    ),
}

# Longitudinal stations: an exact source vertex for each hood, belt and tail feature.
SECTIONS = {
    "thunderbolt": ((6, 10, 9, 111, 100, 128), (15, 11, 12, 1, 2, 114, 110, 106, 103)),
    "el_guerrero": ((41, 29, 37, 134, 126), (23, 25, 27, 26, 36, 128, 129, 137)),
    "marathon": ((17, 15, 50, 7, 100, 111), (20, 19, 4, 0, 2, 107, 108, 101, 102)),
    "excelsior_stretch": ((7, 5, 43, 134, 135, 145), (38, 35, 47, 46, 136, 123, 140, 141)),
    "palomino_xiii": ((28, 27, 34, 1, 35, 41, 109, 124, 116), (26, 29, 34, 32, 54, 33, 117, 118)),
}


def interp(a, b, t):
    return a + (b - a) * t


def profile(pairs):
    # Weighted cubic Hermite interpolation with horizontal tangents at extrema.
    p = sorted(dict(pairs).items())
    delta = [(b - a) / (v - u) for (u, a), (v, b) in itertools.pairwise(p)]
    grad = (
        [0.0]
        + [2 * a * b / (a + b) if a * b > 0 else 0.0 for a, b in itertools.pairwise(delta)]
        + [0.0]
    )

    def at(x):
        if x <= p[0][0]:
            return p[0][1]
        for i, ((x0, y0), (x1, y1)) in enumerate(itertools.pairwise(p)):
            if x <= x1:
                t = (x - x0) / (x1 - x0)
                return interp(y0, y1, t * t * (3 - 2 * t)) + (x1 - x0) * t * (1 - t) * (
                    (1 - t) * grad[i] - t * grad[i + 1]
                )
        return p[-1][1]

    return at


class Coachwork:
    def __init__(self, key, groups):
        self.key = key
        ids, L, wy, hz, clear, axles, cabin, self.splits, rgb, self.r, self.style = SPECS[key]
        self.ids = list(ids)
        self.sport = key == "palomino_xiii"
        self.limo = key == "excelsior_stretch"
        self.pickup = key == "el_guerrero"
        self.cab = key == "marathon"
        self.gt = key == "thunderbolt"
        v = {i + 100 * j: p for j, idx in enumerate(ids) for i, p in enumerate(groups[idx][0])}
        lo = min(p[1] for p in v.values())
        z0 = min(p[2] for p in v.values())
        z1 = max(p[2] for p in v.values())
        scale = L / (z1 - z0)
        mid = (z1 + z0) / 2
        self.p = {
            i: ((mid - z) * scale, abs(x) * scale * wy, clear + (y - lo) * scale * hz)
            for i, (x, y, z) in v.items()
        }
        self.A = -L / 2
        self.B = L / 2
        self.clear = clear
        self.ax = [(self.p[i][0] + self.p[j][0]) / 2 for i, j in zip(axles[::2], axles[1::2])]
        roof, width = SECTIONS[key]
        self.width = profile([(self.p[i][0], self.p[i][1]) for i in width])
        deck = [(self.p[i][0], self.p[i][2]) for i in roof]
        if self.sport:
            # Raise the top edge of the low wedge for tyre clearance.
            deck[1] = (deck[1][0], deck[1][1] + 0.012)
            deck[2] = (deck[2][0], 0.781)
            deck.insert(2, (self.ax[0] - 0.28, 0.715))
            deck.insert(3, (self.ax[0] - 0.13, 0.771))
        self.height = profile(deck)
        self.cabin = [self.p[i] for i in cabin]
        if not self.sport:
            # Raise the brow and give the original canopy a more upright profile.
            for i in (1, 2):
                x, y, z = self.cabin[i]
                delta = 0.074 if self.cab else 0.048 if self.limo else 0.072
                self.cabin[i] = (x + (-0.084 if i == 1 else 0.018), y + 0.038, z + delta)
        self.rw = 0.266 if self.sport else (0.237 if self.gt else 0.212)
        self.arch = self.r + 0.041

        def M(name, *args):
            return g.material(key + " " + name, *args)

        self.m = SimpleNamespace(
            body=M("Coachwork " + key, rgb, 0.48, 0.216, 0.93),
            chrome=M("Bright nickel", (0.72, 0.728, 0.745), 0.97, 0.18, 0.25),
            alloy=M("Satin aluminium", (0.435, 0.454, 0.465), 0.86, 0.305, 0.12),
            shadow=M("Intake recess", (0.003, 0.004, 0.006), 0.03, 0.63),
            black=M("Door seals", (0.009, 0.011, 0.015), 0.12, 0.39),
            window=M("Smoked laminated glass", (0.006, 0.019, 0.028), 0.51, 0.116, 0.94),
            red=M("Ruby lens", (0.42, 0.004, 0.003), 0.23, 0.22, 0.66, (0.155, 0.002, 0.001)),
            bulb=M("Halogen reflector", (0.98, 0.83, 0.56), 0.12, 0.207, 0.31, (6.2, 3.52, 1.42)),
            focus=M("Halogen core", (1, 0.899, 0.634), 0.21, 0.16, 0.56, (11.8, 8.35, 4.16)),
            flute=M("Fluted quartz", (0.637, 0.45, 0.282), 0.47, 0.213, 0.24, (2.6, 1.23, 0.51)),
            parchment=M("Pale enamel", (0.865, 0.796, 0.607), 0.09, 0.32, 0.28, (0.86, 0.643, 0.32)),
            amber=M(
                "Amber side markers", (0.79, 0.148, 0.004), 0.34, 0.19, 0.315, (1.38, 0.237, 0.012)
            ),
            white=M("Ivory racing inlay", (0.92, 0.92, 0.881), 0.07, 0.405, 0.21),
            gold=M("Anodized brass", (0.74, 0.444, 0.126), 0.86, 0.249, 0.36),
        )

    def sill(self, x):
        d = min(abs(x - u) for u in self.ax)
        f = self.arch
        if d < f:
            return self.r + sqrt(max(0, f * f - d * d))
        lip = self.clear + max(0, 1 - (d - f) / 0.049) * (self.r - self.clear)
        if x < self.ax[0] and not self.sport:
            return lip + (0.115 if self.limo else 0.096) * (d - f) / (self.ax[0] - self.A - f)
        if x > self.ax[1]:
            return lip + 0.145 * (d - f) / (self.B - self.ax[1] - f)
        return lip

    def crown(self, x, y):
        return self.height(x) - 0.055 * (abs(y) / self.width(x)) ** 2

    def edge(self, x, z, s, out=0):
        w = self.width(x)
        u = min(1, max(0, (z - self.clear) / (self.height(x) - self.clear)))
        return x, s * (w - 0.045 * (2 * u - 1) ** 2 + out), z

    def shell(self):
        a, b, m = self.A, self.B, self.m
        stations = g.series(a + 0.082, b - 0.085, 144)
        for x in self.ax:
            stations.extend(x - self.arch * cos(pi * j / 36) for j in range(37))
            stations.extend([x - self.arch - 0.049, x + self.arch + 0.049])
        stations = sorted(set(stations))
        rows = []
        for x in stations:
            w = self.width(x)
            top = self.height(x)
            f = self.sill(x)
            h = top - 0.096

            def side(s, x=x, w=w, top=top, h=h, f=f):
                return [
                    (x, s * (w - 0.118), top - 0.042),
                    (x, s * (w - 0.066), top - 0.056),
                    (x, s * (w - 0.043), top - 0.071),
                    self.edge(x, h, s),
                    *[self.edge(x, interp(h, f, t), s) for t in (0.115, 0.275, 0.45, 0.70, 0.93, 1)],
                    self.edge(x, f - 0.012, s, -0.027),
                    self.edge(x, f - 0.006, s, -0.097),
                    self.edge(x, f - 0.023, s, -self.rw - 0.069),
                ]

            # Fold the continuous body skin down to the cabin floor between
            # the glazed panels. The front and rear bulkheads close the tub.
            cabin0 = self.cabin[0][0]
            cabin1 = self.cabin[-1][0]
            opening = max(0.0, min(1.0, (x - cabin0 - 0.012) * 23, (cabin1 - 0.012 - x) * 23))
            lid = []
            for i, t in enumerate(g.series(-0.77, 0.77, 12)):
                # The two outer stations remain at the sill. The inner ten
                # intervals retain enough clear width for both seat cushions.
                outer = i in (0, 12)
                y = interp(w * t, (0.599 if t > 0 else -0.599) if outer else 0.113 * (i - 6), opening)
                floor = self.clear + 0.187
                lid.append((x, y, interp(self.crown(x, y), floor, 0 if outer else opening)))
            if self.pickup:
                # The deck is inset between the two pickup side rails. Keep the
                # inner wall editable without retaining any overlapping panels.
                depth = 0.247 * max(
                    0, min(1, (x - self.cabin[-1][0] - 0.137) * 30, (b - 0.22 - x) * 30)
                )
                lid = [(u, y, z - depth * (abs(y) < 0.595)) for u, y, z in lid]
            row = side(-1)[::-1] + lid + side(1)
            rows.append(row)
        g.grid(
            f"TMD {self.ids[0]:03d} and {self.ids[1]:03d} • continuous skin", rows, m.body, reverse=True
        )
        for side, row in zip((-1, 1), (rows[0], rows[-1])):
            x = row[0][0]
            center = (x, 0, (self.height(x) + self.clear) * 0.5)
            cap = [(i, (i + 1) % len(row), len(row)) for i in range(len(row))]
            if side == 1:
                cap = [f[::-1] for f in cap]
            g.mesh("Valance", row + [center], cap, m.body)
        g.box("Floor pan", (0, 0, self.clear + 0.065), (b - a - 0.43, 1.08, 0.14), m.shadow, 0.052)
        for q, x in enumerate(self.ax):
            for side in (-1, 1):
                d = self.rw
                tag = ("R" if q else "F") + ("L" if side < 0 else "R")
                rolling.wheel(tag, x, side * (self.width(x) - d * 0.46), self.r, d, self.style)
                g.drum(
                    "Wheelhouse",
                    (x, side * (self.width(x) - d - 0.052), self.r + 0.024),
                    self.arch - 0.02,
                    0.085,
                    m.black,
                    sides=40,
                )
                arc = [
                    self.edge(t, self.sill(t), side, 0.004)
                    for t in stations
                    if abs(t - x) <= self.arch + 0.05
                ]
                g.pipe("Rolled fender lip", arc, 0.015, m.body if self.sport else m.chrome, 8)
        for s in (-1, 1):
            path = g.series(self.ax[0] + self.arch + 0.044, self.ax[1] - self.arch - 0.044, 32)
            for dz, r, mat in ((0.034, 0.018, m.body), (0.065, 0.009, m.chrome)):
                g.pipe(
                    "Lower rocker", [self.edge(x, self.clear + dz, s, 0.012) for x in path], r, mat, 8
                )
            if not self.sport:
                self.band(s, a + 0.18, b - 0.18, 0.137, 0.016, m.chrome)
                self.band(s, a + 0.18, b - 0.18, 0.157, 0.012, m.gold if self.pickup else m.black)

    def band(self, s, x1, x2, h, size, mat):
        g.grid(
            "Coach line",
            [
                [self.edge(x, self.height(x) - h - t, s, 0.006) for t in (0, size)]
                for x in g.series(x1, x2, max(2, int((x2 - x1) * 32)))
            ],
            mat,
            reverse=s < 0,
        )

    def glasshouse(self):
        m = self.m
        A, B, C, D = self.cabin
        a, b, c, d = [p[0] for p in self.cabin]

        # Split the side glazing at the pillars, retaining the source roof rake.
        def edge(t, v, s, off=0):
            x = interp(interp(a, b, v), interp(d, c, v), t)
            w0 = interp(A[1], D[1], t)
            w1 = interp(B[1], C[1], t)
            if self.pickup:
                w0 = 0.762 - 0.088 * t
            w = interp(w0, w1, v) + 0.023 * sin(pi * v)
            z = interp(self.crown(x, w0) - 0.014, interp(B[2], C[2], t), v)
            return (x, s * (w + off), z)

        def panel(u, v, back=False):
            x, y, z = edge(int(back), v, 1)
            bend = 1 - u * u
            return (
                x + (1 if back else -1) * (0.107 - 0.069 * v) * bend,
                y * u,
                z + (0.026 + 0.024 * v) * bend,
            )

        for back in [False, True]:
            grid = [[panel(u, t, back) for u in g.series(-1, 1, 20)] for t in g.series(0, 1, 8)]
            g.grid("Backlight" if back else "Windshield", grid, m.window, reverse=not back)
            if not back:
                for u in (-0.814, -0.005):
                    pts = [panel(u + 0.724 * t, 0.109 - 0.045 * t) for t in g.series(0, 1, 14)]
                    g.pipe(
                        "Wiper blade", [(x - 0.012, y, z + 0.013) for x, y, z in pts], 0.009, m.black, 6
                    )
                    g.pipe("Wiper arm", [panel(u + 0.11, 0.023), pts[7]], 0.009, m.black, 6)
            for row in [grid[0], grid[-1]]:
                g.pipe("Screen seal", row, 0.019, m.black, 8)
                g.pipe("Screen trim", [(x, y, z + 0.015) for x, y, z in row], 0.007, m.chrome, 6)
        front = panel(0, 1)
        rear = panel(0, 1, True)

        def roof(u, t):
            x, y, z = edge(t, 1, 1)
            x += (1 - u * u) * interp(front[0] - b, rear[0] - c, t)
            return x, u * y, z + 0.05 * (1 - u * u) + 0.031 * sin(pi * t)

        g.grid(
            "Crowned roof",
            [[roof(u, t) for u in g.series(-1, 1, 18)] for t in g.series(0, 1, 14)],
            m.body,
            reverse=True,
        )
        for s in (-1, 1):

            def pane(name, t0, t1, mat, off, s=s):
                rows = [[edge(t, v, s, off) for t in g.series(t0, t1, 8)] for v in g.series(0, 1, 8)]
                g.grid(name, rows, mat, reverse=s > 0)

            pane("Quarter glass", 0, 1, m.window, 0)
            post = 0.044 / (c - b)
            for q in [0, *self.splits, 1]:
                lo = max(0, q - post * 0.48)
                hi = min(1, q + post * 0.48)
                if q == 1:
                    lo = 1 - (0.069 if self.limo else (0.215 if self.sport or self.pickup else 0.134))
                pane("Window pillar", lo, hi, m.body if q in (0, 1) else m.black, 0.006)
                for u in [lo, hi]:
                    g.pipe(
                        "Pillar moulding",
                        [edge(u, v, s, 0.008) for v in g.series(0, 1, 12)],
                        0.017 if u in (0, 1) else 0.006,
                        m.body if u in (0, 1) else m.chrome,
                        8,
                    )
            for v in (0, 1):
                pts = [edge(t, v, s, 0.007) for t in g.series(0, 1, 42)]
                g.pipe(
                    "Roof drip rail" if v else "Belt seal",
                    pts,
                    0.023 if v else 0.016,
                    m.body if v else m.black,
                    8,
                )
                g.pipe("Window reveal", [(x, y + s * 0.019, z) for x, y, z in pts], 0.009, m.chrome, 8)
            for u in (0.018, 0.936 if self.limo else 0.876):
                g.pipe(
                    "Glass gasket",
                    [edge(u, v, s, 0.009) for v in g.series(0.013, 0.984, 12)],
                    0.011,
                    m.black,
                    6,
                )
                g.pipe(
                    "Glazing channel",
                    [edge(u, v, s, 0.018) for v in g.series(0.013, 0.984, 12)],
                    0.008,
                    m.chrome,
                    6,
                )
            door_end = self.ax[1] - self.arch - 0.075
            door_start = max(a + 0.041, self.ax[0] + self.arch + 0.07)
            divs = [door_start, door_end]
            if self.cab or self.limo:
                divs.insert(1, interp(a, d, self.splits[0]))
                if self.limo:
                    divs.insert(2, interp(a, d, self.splits[2]))
            for q in divs:

                def door_x(t, q=q, door_end=door_end):
                    if q == door_end and self.cab:
                        return q + 0.314 * max(0, (t - 0.48) / 0.52) ** 2
                    return q + 0.036 * (1 - t)

                path = [
                    self.edge(
                        door_x(t), interp(self.clear + 0.066, self.height(q) - 0.084, t), s, 0.005
                    )
                    for t in g.series(0, 1, 16)
                ]
                g.pipe("Door gap", path, 0.004, m.shadow, 6)
            for q in divs[1:]:
                if self.limo and q == divs[2]:
                    continue
                for dz, w, h, mat in ((0, 0.177, 0.051, m.black), (0.011, 0.146, 0.022, m.chrome)):
                    p = self.edge(
                        q - 0.149 + (0.156 if self.cab and q == door_end else 0),
                        self.height(q) - (0.367 if self.cab else 0.232) + dz,
                        s,
                        0.011 + dz,
                    )
                    g.box("Door lever", p, (w, 0.025, h), mat, 0.008)
                px, py, pz = p
                g.drum(
                    "Recessed lock",
                    (px + 0.055, py + s * 0.003, pz - 0.058),
                    0.016,
                    0.022,
                    m.chrome,
                    (0, s, 0),
                    16,
                )
                g.box(
                    "Keyway", (px + 0.055, py + s * 0.015, pz - 0.058), (0.004, 0.003, 0.015), m.shadow
                )
            g.pipe(
                "Door return",
                [
                    self.edge(t, self.clear + 0.089, s, 0.002)
                    for t in g.series(door_start + 0.037, door_end + 0.037, 24)
                ],
                0.0035,
                m.shadow,
                6,
            )
            if self.limo or self.pickup or self.gt:
                for dz, material in ((0.041, m.alloy), (0.072, m.chrome)):
                    g.pipe(
                        "Sill plate",
                        [
                            self.edge(t, self.clear + dz, s, 0.017)
                            for t in g.series(
                                self.ax[0] + self.arch + 0.053, self.ax[1] - self.arch - 0.053, 18
                            )
                        ],
                        0.017,
                        material,
                        8,
                    )
            p = edge(0.054, 0.116, s)
            q = (p[0] - 0.065, s * (self.width(a) + 0.096), p[2] + 0.075)
            g.pipe("Mirror post", [p, q], 0.021, m.chrome, 10)
            g.box("Mirror foot", p, (0.078, 0.064, 0.065), m.black, 0.025)
            g.box(
                "Mirror joint",
                (q[0], q[1] - 0.069 * s, q[2] - 0.019),
                (0.064, 0.052, 0.068),
                m.alloy,
                0.018,
            )
            g.box(
                "Mirror cap",
                q,
                (0.102, 0.181, 0.094),
                m.body if self.sport else m.chrome,
                0.038,
                segments=5,
            )
            g.box("Mirror glass", (q[0] + 0.049, q[1], q[2]), (0.011, 0.132, 0.061), m.window, 0.005)
        self.roof = roof
        self.interior()

    def interior(self):
        m = self.m
        A, B, C, _ = self.cabin
        a, b, c, d = (p[0] for p in self.cabin)
        leather = g.material(
            self.key + " leather",
            (0.081, 0.047, 0.035) if self.pickup or self.cab else (0.034, 0.032, 0.031),
            0.017,
            0.54,
        )
        z0 = self.clear + 0.213
        g.box("Interior tub", ((a + d) * 0.5, 0, z0), (d - a - 0.129, 1.118, 0.052), m.shadow, 0.021)
        dash = self.crown(a, 0) - 0.061
        g.box("Padded dashboard", (a + 0.072, 0, dash), (0.258, 1.245, 0.162), m.black, 0.054)
        g.box(
            "Instrument cover", (a + 0.121, -0.343, dash + 0.077), (0.241, 0.329, 0.073), leather, 0.034
        )
        # The glass is tinted. Keep the interior geometry focused on silhouettes.
        row = min(c - 0.084, max(b + 0.183, a + 0.72))
        rows = [row]
        if self.limo or self.cab:
            rows.append(min(c - 0.054, d - 0.21))
        for ix in rows:
            roofline = interp(B[2], C[2], (ix - b) / (c - b))
            back = roofline - 0.265
            height = back - z0 - 0.076
            for s in (-1, 1):
                y = s * 0.333
                g.box("Seat pan", (ix - 0.197, y, z0 + 0.087), (0.438, 0.436, 0.136), leather, 0.054)
                g.box(
                    "Seat back",
                    (ix - 0.034, y, back - height * 0.5),
                    (0.152, 0.439, height),
                    leather,
                    0.056,
                    (0, 0.085, 0),
                )
                g.box(
                    "Seat insert",
                    (ix - 0.111, y, back - height * 0.5),
                    (0.052, 0.319, height * 0.797),
                    m.black,
                    0.023,
                    (0, 0.085, 0),
                )
                g.box("Headrest", (ix, y, back + 0.103), (0.101, 0.277, 0.137), leather, 0.041)
                for dy in (-0.081, 0.081):
                    g.drum(
                        "Head restraint post",
                        (ix, y + dy, back + 0.011),
                        0.008,
                        0.093,
                        m.alloy,
                        (0, 0, 1),
                        10,
                    )
        steering = (a + 0.325, -0.343, dash - 0.018)
        g.pipe("Steering column", [(a + 0.145, -0.343, dash - 0.124), steering], 0.026, m.black, 10)
        ring = [
            (steering[0] - 0.072 * sin(t), steering[1] + 0.155 * cos(t), steering[2] + 0.137 * sin(t))
            for t in g.series(0, 2 * pi, 40)
        ]
        g.pipe("Steering rim", ring, 0.017, m.black, 8)
        for index in (0, 20, 30):
            g.pipe("Wheel spoke", [steering, ring[index]], 0.013, m.alloy, 6)
        g.drum("Horn button", steering, 0.043, 0.045, leather, (1, 0, 0.522), 18)
        g.box("Cabin mirror", (b + 0.042, 0, B[2] - 0.052), (0.044, 0.215, 0.073), m.black, 0.015)
        g.pipe(
            "Mirror stem",
            [(b + 0.038, 0, B[2] + 0.033), (b + 0.042, 0, B[2] - 0.049)],
            0.009,
            m.black,
            6,
        )
        for side in (-1, 1):
            x = interp(a, b, 0.934)
            g.pipe(
                "A-pillar lining",
                [(a - 0.005, side * A[1], self.crown(a, A[1])), (x, side * B[1], B[2] - 0.011)],
                0.017,
                m.black,
                8,
            )

    def scoop(self, s):
        # Sculpted twin inlets fade flush with the existing longitudinal stripes.
        a = self.A
        m = self.m
        x0 = a + 0.693
        cy = 0.16 * s

        def point(t, u):
            x = x0 + t * 0.685
            y = cy + (0.098 + 0.004 * t) * u
            return (x, y, self.crown(x, y) + 0.0075 + 0.064 * (1 - t * t) ** 2 * (1 - 0.339 * u * u))

        g.grid(
            "Induction blister",
            [[point(t, u) for u in g.series(-1, 1, 8)] for t in g.series(0, 0.985, 16)],
            m.white,
            reverse=True,
        )
        for u in (-1, 1):
            wall = []
            for t in g.series(0, 0.985, 16):
                x, y, z = point(t, u)
                wall.append([(x, y, z), (x, y + u * 0.019, self.crown(x, y) - 0.001)])
            g.grid("Scoop flank", wall, m.body, reverse=u > 0)
        x, y, z = point(0, 0)
        g.box("Intake throat", (x + 0.004, y, z - 0.039), (0.022, 0.192, 0.06), m.shadow, 0.011)
        g.pipe("Intake rim", [point(0, u) for u in g.series(-1, 1, 12)], 0.008, m.white, 6)
        for dz in (-0.026, -0.042, -0.057):
            g.box("Cold air vane", (x - 0.008, y, z + dz), (0.009, 0.192, 0.004), m.alloy)
        for dy in (-0.082, 0.082):
            g.box("Splitter tab", (x - 0.009, y + dy, z - 0.044), (0.011, 0.005, 0.043), m.black)

    def sealed_beam(self, y, z, r):
        m = self.m
        center = (self.A - 0.006, y, z)
        axis = (-1, 0, 0)
        g.turned(
            "Rolled headlight bezel",
            center,
            [
                (-0.034, r * 0.94),
                (-0.016, r),
                (0.012, r),
                (0.019, r * 0.94),
                (0.018, r * 0.869),
                (0.008, r * 0.834),
                (-0.024, r * 0.834),
            ],
            m.chrome,
            axis,
            40,
        )
        g.drum("Lamp gasket", center, r * 0.869, 0.025, m.black, axis, 36)
        g.turned(
            "Parabolic reflector",
            center,
            [(0.012, r * 0.824), (0.018, r * 0.755), (0.023, r * 0.602), (0.026, r * 0.472)],
            m.bulb,
            axis,
            36,
        )
        g.drum("Hot spot", (self.A - 0.031, y, z), r * 0.478, 0.0025, m.focus, axis, 36)
        for j in (-6, -4, -2, 0, 2, 4, 6):
            dy = j * 0.112 * r
            dz = sqrt((0.79 * r) ** 2 - dy**2)
            g.pipe(
                "Refractor rib",
                [(self.A - 0.034 + 0.013 * t * t, y + dy, z + dz * t) for t in g.series(-1, 1, 6)],
                0.0018,
                m.flute,
                5,
            )
        for angle in (pi * 0.25, pi * 0.75, pi * 1.25, pi * 1.75):
            g.drum(
                "Lens screw",
                (self.A - 0.027, y + r * 0.945 * cos(angle), z + r * 0.945 * sin(angle)),
                0.004,
                0.006,
                m.black,
                axis,
                8,
            )

    def quadrature(self, x, y, z, width, height, pitch):
        m = self.m
        for shift, sizing, panel in (
            (0, 1, m.chrome),
            (0.006, 0.921, m.black),
            (0.013, 0.812, m.bulb),
            (0.016, 0.576, m.focus),
        ):
            g.box(
                "Headlight insert",
                (x - shift * cos(pitch), y, z + shift * sin(pitch)),
                (0.011, width * sizing, height * sizing),
                panel,
                0.004,
                (0, pitch, 0),
                2,
            )
        for t in g.series(-0.335, 0.335, 7):
            g.box(
                "Lamp fluting",
                (x - 0.024 * cos(pitch), y + width * t, z + 0.024 * sin(pitch)),
                (0.002, 0.0035, height * 0.748),
                m.flute,
                0,
                (0, pitch, 0),
            )

    def wedge_lamps(self, s):
        a, m = self.A, self.m
        # Twin lamps mounted flush in a shared inclined pod.
        pitch = 0.876
        x, y = a + 0.327, s * 0.421
        z = self.crown(x, y) - 0.003
        g.box(
            "Lamp carrier",
            (x + 0.016, y, z - 0.041),
            (0.091, 0.382, 0.177),
            m.black,
            0.014,
            (0, pitch, 0),
        )
        g.box("Lamp frame", (x, y, z), (0.019, 0.382, 0.185), m.body, 0.008, (0, pitch, 0))
        for u in (-0.091, 0.091):
            self.quadrature(x - 0.007, y + u, z + 0.008, 0.176, 0.16, pitch)
        g.box("Auxiliary inlet", (a + 0.065, s * 0.393, 0.29), (0.103, 0.371, 0.112), m.shadow, 0.032)
        g.box("Fog light", (a + 0.016, s * 0.485, 0.291), (0.034, 0.119, 0.062), m.bulb, 0.011)
        for j in (-1, 0, 1):
            g.box(
                "Intake fins",
                (a + 0.006, s * 0.308, 0.291 + j * 0.028),
                (0.014, 0.183, 0.009),
                m.alloy,
                0.002,
            )
        g.box(
            "Side marker", self.edge(a + 0.267, 0.366, s, 0.007), (0.096, 0.018, 0.034), m.amber, 0.007
        )

    def nose(self):
        a, m = self.A, self.m
        h = self.height(a + 0.09)
        w = self.width(a + 0.09)
        if self.sport:
            for s in (-1, 1):
                self.wedge_lamps(s)
            g.box("Chin splitter", (a + 0.122, 0, 0.189), (0.229, 2 * w + 0.067, 0.044), m.black, 0.02)
            g.box("Center air dam", (a + 0.041, 0, 0.279), (0.09, 0.333, 0.104), m.shadow, 0.025)
            for j in range(-3, 4):
                g.box("Inlet divider", (a - 0.005, j * 0.041, 0.279), (0.019, 0.012, 0.086), m.black)
            return
        y = 0.367 if self.limo else 0.47 if self.cab else 0.377 if self.gt else 0.328
        z = h - 0.188
        ht = 0.392 if self.limo else 0.235
        cz = z - (0.063 if self.limo else 0)
        # A single black recess joins the grille and both pairs of lamps.
        g.box(
            "Full-width lamp housing", (a + 0.058, 0, z), (0.088, 2 * w - 0.019, 0.272), m.chrome, 0.026
        )
        g.box("Black fascia", (a + 0.026, 0, z), (0.041, 2 * w - 0.051, 0.237), m.shadow, 0.016)
        for u, dy, dz, mat in ((0.012, 0.045, 0.025, m.chrome), (-0.005, 0, 0, m.shadow)):
            g.box("Radiator edging", (a + u, 0, cz), (0.034, y * 2 + dy, ht + dz), mat, 0.012)
        for t in g.series(-y + 0.014, y - 0.014, 28):
            g.box(
                "Grille ribs",
                (a - 0.027, t, cz),
                (0.012, 0.007, ht - 0.013),
                m.alloy if self.limo else m.black,
                0.002,
                segments=1,
            )
        for t in g.series(-ht * 0.43, ht * 0.43, 6 if self.limo else 4):
            g.box(
                "Radiator blade",
                (a - 0.034, 0, cz + t),
                (0.02, 2 * y - 0.019, 0.009),
                m.chrome if self.pickup or self.cab else m.alloy,
                0.003,
                segments=2,
            )
        g.box("Crest plate", (a - 0.044, 0, cz), (0.024, 0.078, 0.077), m.black, 0.01)
        g.box("Radiator crest", (a - 0.06, 0, cz), (0.016, 0.043, 0.055), m.gold, 0.006, (0.69, 0, 0))
        bz = cz - 0.5 * ht - 0.089
        g.box("Impact bar", (a + 0.042, 0, bz), (0.192, 2 * w + 0.079, 0.146), m.chrome, 0.044)
        g.box("Impact insert", (a - 0.053, 0, bz), (0.025, 2 * w - 0.016, 0.036), m.black, 0.012)
        g.box("Lower radiator", (a + 0.076, 0, bz - 0.112), (0.051, 0.754, 0.088), m.shadow, 0.015)
        for j in range(-1, 2):
            g.box(
                "Air dam blade", (a + 0.046, 0, bz - 0.112 + j * 0.024), (0.017, 0.716, 0.008), m.alloy
            )
        self.plate(a - 0.069, bz - 0.042)
        for s in (-1, 1):
            span = w - y - 0.057
            ym = s * (y + 0.025 + 0.5 * span)
            for j in (-1, 1):
                if self.limo:
                    self.quadrature(a + 0.002, ym + span * j * 0.242, z, span * 0.451, 0.184, 0)
                else:
                    self.sealed_beam(ym + span * j * 0.244, z, min(0.108, span * 0.241))
            g.box("Signal bezel", (a - 0.041, ym, bz), (0.057, span * 0.607, 0.074), m.black, 0.016)
            g.box("Turn signal", (a - 0.069, ym, bz), (0.021, span * 0.528, 0.046), m.amber, 0.009)
            for j in range(-3, 4):
                g.box(
                    "Signal flute",
                    (a - 0.082, ym + span * 0.061 * j, bz),
                    (0.006, 0.004, 0.037),
                    m.flute,
                )
            x = a + 0.265
            g.box(
                "Corner repeater",
                self.edge(x, self.height(x) - 0.228, s, 0.009),
                (0.111, 0.022, 0.033),
                m.amber,
                0.009,
            )
            g.box(
                "Bumper return",
                (a + 0.094, s * (w + 0.007), bz),
                (0.219, 0.052, 0.118),
                m.chrome,
                0.023,
            )
            g.box("Overrider", (a - 0.052, s * 0.313, bz), (0.088, 0.058, 0.192), m.chrome, 0.022)
            g.drum("Bar bolt", (a - 0.099, s * 0.313, bz), 0.009, 0.009, m.alloy, (-1, 0, 0), 10)

    def plate(self, x, z):
        m = self.m
        g.box("Registration frame", (x, 0, z), (0.037, 0.342, 0.164), m.shadow, 0.014)
        g.box("Registration face", (x - 0.022, 0, z), (0.015, 0.314, 0.133), m.alloy, 0.006)
        for y in (-0.126, 0.126):
            g.drum("Plate bolt", (x - 0.032, y, z + 0.048), 0.006, 0.009, m.black, (-1, 0, 0), 10)
        for j, character in enumerate(
            ("101101101101010", "111101111101111", "000000111000000", "111001111100111")
        ):
            for i, ink in enumerate(character):
                if ink == "1":
                    g.box(
                        "Embossed type",
                        (x - 0.032, 0.093 - 0.051 * j - 0.012 * (i % 3), z + 0.027 - 0.015 * (i // 3)),
                        (0.006, 0.012, 0.015),
                        m.black,
                    )

    def end_trim(self):
        b, m = self.B, self.m
        self.nose()
        satin = m.body if self.sport else m.chrome
        h = self.height(b - 0.086)
        w = self.width(b - 0.086)
        g.box(
            "Lower rear valance",
            (b - 0.194, 0, self.clear + 0.109),
            (0.269, 2 * w - 0.132, 0.159),
            m.black,
            0.06,
            segments=4,
        )
        g.box("Back panel", (b - 0.074, 0, h - 0.16), (0.075, 2 * w - 0.084, 0.197), m.black, 0.029)
        g.box("Back bumper", (b - 0.059, 0, h - 0.344), (0.158, 2 * w + 0.035, 0.13), satin, 0.037)
        for s in (-1, 1):
            if self.gt:
                for n in (0, 1):
                    center = s * (w - 0.177 - n * 0.205)
                    for x, r, mat in (
                        (0.037, 0.091, m.chrome),
                        (0.023, 0.078, m.red),
                        (0.016, 0.032, m.amber if n else m.red),
                    ):
                        g.drum(
                            "Tail lens", (b - x, center, h - 0.16), r, 0.027, mat, (1, 0, 0), 32, 0.006
                        )
            elif self.limo:
                for mat, dx, ly, lz in ((m.chrome, 0.043, 0.173, 0.274), (m.red, 0.022, 0.141, 0.245)):
                    g.box(
                        "Opera lamp", (b - dx, s * (w - 0.128), h - 0.158), (0.045, ly, lz), mat, 0.02
                    )
                for n in range(3):
                    g.box(
                        "Tail brightwork",
                        (b + 0.002, s * (w - 0.128), h - 0.094 - n * 0.068),
                        (0.011, 0.136, 0.012),
                        m.gold,
                        0.004,
                    )
            elif self.sport:
                for n in range(3):
                    g.box(
                        "Rear blade",
                        (b - 0.035, s * (w - 0.235), h - 0.103 - n * 0.052),
                        (0.035, 0.331, 0.034),
                        m.red if n != 2 else m.amber,
                        0.012,
                    )
            elif self.pickup:
                for n, mat in enumerate((m.red, m.red, m.amber)):
                    g.box(
                        "Pickup stacked lens",
                        (b - 0.03, s * (w - 0.186), h - 0.092 - n * 0.072),
                        (0.045, 0.205, 0.062),
                        mat,
                        0.016,
                    )
                g.box(
                    "Tailgate latch",
                    (b - 0.019, s * 0.326, h - 0.153),
                    (0.036, 0.165, 0.039),
                    m.chrome,
                    0.012,
                )
            else:
                for n in range(3):
                    g.box(
                        "Tail light",
                        (b - 0.033, s * (w - 0.133 - n * 0.119), h - 0.16),
                        (0.036, 0.108, 0.132),
                        m.amber if n == 0 else m.red,
                        0.013,
                    )
            for r, dx, mat in ((0.054, 0.024, m.chrome), (0.043, 0.038, m.shadow)):
                g.drum(
                    "Tail pipe",
                    (b - 0.108 + dx, s * 0.455, self.clear + 0.081),
                    r,
                    0.181,
                    mat,
                    (1, 0, 0),
                    32,
                    0.004,
                )
        g.box("Plate mount", (b - 0.028, 0, h - 0.167), (0.036, 0.354, 0.138), m.alloy, 0.014)
        for y in [-0.142, 0.142]:
            g.drum("Plate stud", (b - 0.006, y, h - 0.137), 0.009, 0.013, m.black, (1, 0, 0), 12)

    def accents(self):
        a, b, m = self.A, self.B, self.m
        for s in (-1, 1):
            seam = []
            for x in g.series(a + 0.103, self.cabin[0][0] - 0.041, 34):
                y = s * (0.292 if self.sport else self.width(x) * 0.674)
                seam.append((x, y, self.crown(x, y) + 0.002))
            g.pipe("Hood shut line", seam, 0.004, m.black, 6)
        if self.gt:
            for s in (-1, 1):
                self.scoop(s)
                for y in (0.038, 0.283):
                    g.pipe(
                        "Pinstripe keyline",
                        [
                            (x, s * y, self.crown(x, y) + 0.006)
                            for x in g.series(a + 0.085, self.cabin[0][0] - 0.08, 42)
                        ],
                        0.004,
                        m.black,
                        6,
                    )
                for j in range(5):
                    x = a + 1.029 + 0.061 * j
                    y = 0.426 * s
                    z = self.crown(x, y)
                    g.box(
                        "Heat extractor",
                        (x, y, z + 0.004),
                        (0.043, 0.168, 0.012),
                        m.shadow,
                        0.005,
                        (0, -0.056, -0.15 * s),
                        2,
                    )
                    g.box(
                        "Louver lip",
                        (x - 0.009, y, z + 0.013),
                        (0.021, 0.167, 0.01),
                        m.body,
                        0.004,
                        (0, -0.31, -0.15 * s),
                        2,
                    )
                for lo, hi in [
                    (a + 0.084, self.cabin[0][0] - 0.048),
                    (self.cabin[-1][0] + 0.097, b - 0.086),
                ]:
                    for u, v in [(0.043, 0.278), (0.291, 0.307)]:
                        g.grid(
                            "Racing stripe",
                            [
                                [(x, y, self.crown(x, y) + 0.006) for y in (s * u, s * v)]
                                for x in g.series(lo, hi, 44)
                            ],
                            m.white,
                            reverse=s > 0,
                        )
                g.grid(
                    "Roof stripe",
                    [
                        [
                            tuple(v + (i == 2) * 0.004 for i, v in enumerate(self.roof(u, t)))
                            for u in (s * 0.074, s * 0.441)
                        ]
                        for t in g.series(0.01, 0.99, 18)
                    ],
                    m.white,
                    reverse=s > 0,
                )
                g.box(
                    "Deck spoiler support",
                    (b - 0.308, s * 0.602, self.height(b - 0.308) + 0.057),
                    (0.144, 0.048, 0.198),
                    m.black,
                    0.014,
                )
            g.box(
                "Deck spoiler",
                (b - 0.289, 0, self.height(b - 0.308) + 0.134),
                (0.218, 1.719, 0.063),
                m.body,
                0.023,
                (0, -0.14, 0),
            )
        if self.pickup:
            x0 = self.cabin[-1][0] + 0.192
            x1 = b - 0.278
            for y in g.series(-0.478, 0.478, 16):
                g.pipe(
                    "Raised pickup bed ribs",
                    [(x, y, self.crown(x, y) - 0.194) for x in g.series(x0, x1, 32)],
                    0.011,
                    m.alloy,
                    8,
                )
            g.grid(
                "Load bed liner",
                [
                    [(x, y, self.crown(x, y) - 0.202) for y in g.series(-0.571, 0.571, 18)]
                    for x in g.series(x0, x1, 44)
                ],
                m.black,
                reverse=True,
            )
            for s in (-1, 1):
                g.pipe(
                    "Bed rail",
                    [(x, s * 0.699, self.crown(x, 0.699) + 0.036) for x in g.series(x0, x1, 36)],
                    0.028,
                    m.chrome,
                    10,
                )
                # The stainless bed rail sits above the outer side of the tub.
                for mark in (0.06, 0.956):
                    x = interp(x0, x1, mark)
                    g.drum(
                        "Tub stanchion",
                        (x, s * 0.699, self.crown(x, 0.699) + 0.034),
                        0.021,
                        0.133,
                        m.chrome,
                        (0, 0, 1),
                        14,
                    )
                for j in range(3):
                    x = a + 1.255 + j * 0.058
                    g.box(
                        "Fender brake duct",
                        self.edge(x + 0.019, 0.627, s, 0.005),
                        (0.043, 0.021, 0.157),
                        m.shadow,
                        0.007,
                        (0, -0.32, 0),
                    )
                    g.box(
                        "Fender scalpel",
                        self.edge(x, 0.633, s, 0.002),
                        (0.026, 0.019, 0.161),
                        m.chrome,
                        0.008,
                        (0, -0.32, 0),
                    )
        if self.cab:
            for s in (-1, 1):
                for i in range(63):
                    x = a + 0.28 + 0.065 * i
                    self.band(s, x, x + 0.065, 0.18, 0.065, m.black if i % 2 else m.white)
                    self.band(s, x, x + 0.065, 0.245, 0.065, m.white if i % 2 else m.black)
            x, y, z = self.roof(0, 0.42)
            g.box("Meter plinth", (x, 0, z + 0.008), (0.246, 0.58, 0.065), m.black, 0.021)
            g.box("Taxi roof lamp", (x, 0, z + 0.103), (0.194, 0.524, 0.171), m.parchment, 0.042)
            # Block lettering remains mesh data on FBX export.
            for j, letter in enumerate(
                ("111010010010010", "010101111101101", "101101010101101", "111010010010111")
            ):
                for i, on in enumerate(letter):
                    if on == "1":
                        g.box(
                            "Taxi lettering",
                            (
                                x - 0.099,
                                0.171 - 0.098 * j - 0.022 * (i % 3),
                                z + 0.146 - 0.022 * (i // 3),
                            ),
                            (0.009, 0.022, 0.022),
                            m.black,
                        )
        if self.limo:
            for s in (-1, 1):
                g.pipe(
                    "Opera chrome strip",
                    [
                        self.edge(v, self.height(v) - 0.123, s, 0.013)
                        for v in g.series(a + 0.174, b - 0.193, 56)
                    ],
                    0.012,
                    m.chrome,
                    8,
                )
                for x in (self.ax[1] - 0.271, self.ax[1] - 0.197, self.ax[1] - 0.123):
                    g.box(
                        "Opera moulding",
                        self.edge(x, 0.969, s, 0.012),
                        (0.018, 0.024, 0.102),
                        m.gold,
                        0.007,
                        (0, 0.39, 0),
                    )
            x = a + 0.153
            z = self.height(x)
            g.drum("Mascot foot", (x, 0, z + 0.019), 0.041, 0.037, m.gold, (0, 0, 1), 24, 0.005)
            g.pipe(
                "Bonnet ornament",
                [(x, 0.039 * cos(t), z + 0.076 + 0.052 * sin(t)) for t in g.series(0, 2 * pi, 24)],
                0.006,
                m.gold,
                6,
            )
        if self.sport:
            for s in (-1, 1):
                g.box(
                    "Side radiator well",
                    self.edge(0.385, 0.531, s, 0.007),
                    (0.468, 0.039, 0.284),
                    m.shadow,
                    0.017,
                    (0, 0.273, 0),
                )
                for i in range(7):
                    x = 0.179 + 0.069 * i
                    p = self.edge(x, 0.532, s, 0.032)
                    g.box(
                        "Louver blade",
                        p,
                        (0.026, 0.048, 0.305),
                        m.black,
                        0.007,
                        (0, 0.273, -s * 0.33),
                        2,
                    )
                for dz in (-0.151, 0.151):
                    x = 0.385 + dz * 0.273
                    g.box(
                        "Vent flange",
                        self.edge(x, 0.531 + dz, s, 0.029),
                        (0.486, 0.041, 0.027),
                        m.body,
                        0.011,
                    )
                g.box(
                    "Wing support",
                    (b - 0.311, s * 0.474, 0.952),
                    (0.126, 0.054, 0.331),
                    m.black,
                    0.014,
                    (0, 0.224, 0),
                )
                g.box(
                    "Wing endplate",
                    (b - 0.254, s * 0.832, 1.124),
                    (0.262, 0.04, 0.164),
                    m.body,
                    0.016,
                    (0, -0.11, 0),
                )
            g.box(
                "Aerofoil", (b - 0.226, 0, 1.118), (0.242, 1.655, 0.048), m.body, 0.023, (0, -0.114, 0)
            )


def build(key, groups):
    car = Coachwork(key, groups)
    car.shell()
    car.glasshouse()
    car.end_trim()
    car.accents()
    return car.ids
