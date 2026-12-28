"""Original landscapes. The only external input is the project's gameplay socket table."""

import random
import re
from math import cos, floor, hypot, sin
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIZE, PITCH = 257, 6
HALF = (SIZE - 1) * PITCH // 2
# soil, high ground, horizon, zenith, sun, solar elevation and azimuth,
# relief, amplitude of the mountain skyline, axial road bend
ZONES = {
    "alaskan_pipeline": ("95a9b6", "e6f1fa", "ffd7be", "315b88", "ffbc82", 14, -38, 22, 310, 104),
    "ghastly_bayou": ("444732", "777548", "b0cdb9", "23444e", "ffca7a", 23, -62, 7, 65, -155),
    "launch_site": ("ab8f63", "69774a", "ffdbaa", "266797", "ffe6ae", 33, -33, 14, 125, -75),
    "meteor_crater": ("974224", "e6894f", "ffbe83", "354666", "ffb277", 19, -24, 37, 240, 157),
    "nuclear_plant": ("626e46", "99937b", "c2d4dd", "233d62", "ffe4bb", 30, -55, 17, 185, -112),
    "pacific_harbor": ("605e53", "8d9390", "ffbfa0", "38577d", "ffab75", 12, -14, 9, 110, 83),
    "steel_mill": ("4f4744", "756053", "f7a06a", "302d47", "ff9a5a", 8, -55, 12, 155, -56),
    "winter_games": ("b4c7da", "f1f6ff", "cde9ff", "275698", "fff1d7", 27, -60, 33, 390, -197),
}


def smooth(d, low, high):
    t = min(1.0, max(0.0, (d - low) / (high - low)))
    return t * t * (3 - 2 * t)


def sockets(stage):
    text = (ROOT / "Assets/Scripts/Gameplay/V82PickupLayout.Data.cs").read_text("utf-8")
    group = text.split('["v82_' + stage + '"]')[1].split('["v82_')[0]
    points = re.findall(r"new V82PickupPoint\((\d+), (\d+), -?\d+, (\d+),", group)
    if len(points) < 4:
        raise ValueError(stage)
    return [(int(x) / 10000, int(y) / 10000, int(k)) for k, x, y in points]


def plan(stage):
    # Keep the main landmark and four starts clear of *every* socket, even quest locks.
    pts = sockets(stage)
    cx, cy = [(max(c) + min(c)) / 2 for c in zip(*pts)][:2]
    opening = next(((x, y) for x, y, k in pts if k == 256), (cx, cy))
    pads = [(-4, -163), (-3, -82), (-44, -111), (43, -113)]
    candidates = []
    for i in range(-48, 49):
        for j in range(-48, 49):
            x, y = round(cx) + i * 8, round(cy) + j * 8
            if max(max(abs(u - x), abs(v - y)) for u, v, k in pts) > 635:
                continue
            if min(max(abs(u - x), abs(v - y)) for u, v, k in pts) < 76:
                continue
            if any(hypot(u - x - a, v - y - b) < 14 for a, b in pads for u, v, k in pts):
                continue
            rank = hypot(x - opening[0], y - 121 - opening[1]) + hypot(x - cx, y - cy) * 0.3
            candidates.append((rank, x, y))
    if not candidates:
        raise ValueError("No clear plaza for " + stage)
    _, x, y = min(candidates)
    return (x, y), pads, [(u - x, v - y) for u, v, _ in pts]


def road(x, y, bend):
    # This analytic road field is also evaluated per pixel in the ground shader.
    w = max(abs(y) - 180, 0)
    dx = x - bend * (1 - cos(w * 0.007))
    dy = y + 101 + 0.22 * bend * sin(x * 0.014)
    ring = hypot(x * 0.90, y * 1.06) - 436
    return min(abs(dx), abs(dy), abs(ring))


class Land:
    def __init__(self, stage):
        self.stage = stage
        self.index = list(ZONES).index(stage)
        self.params = ZONES[stage]
        self.center, self.pads, self.sockets = plan(stage)
        self.random = random.Random(84261 + self.index)
        self.bend = self.params[-1]
        self.grid = self._sample()
        self.objects = []
        self.models = {}

    def level(self, x, y):
        # Same diagonal as the MeshCollider. The road surface is shaded on that mesh.
        i, j = (x + HALF) / PITCH, (y + HALF) / PITCH
        col, row = min(SIZE - 2, max(0, floor(i))), min(SIZE - 2, max(0, floor(j)))
        i, j = i - col, j - row
        a = row * SIZE + col
        z, r, b, d = (self.grid[k] / 100 for k in (a, a + 1, a + SIZE, a + SIZE + 1))
        return z + (r - z) * i + (b - z) * j + (d - r - b + z) * max(0, i + j - 1)

    def _sample(self):
        scatter = self.random
        field = [[scatter.uniform(-1, 1) for _ in range(128)] for _ in range(128)]

        def noise(x, y):
            i, j = floor(x), floor(y)
            u, v = x - i, y - j
            u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
            a, b = field[j % 128], field[(j + 1) % 128]
            return (1 - v) * (a[i % 128] * (1 - u) + a[(i + 1) % 128] * u) + v * (
                b[i % 128] * (1 - u) + b[(i + 1) % 128] * u
            )

        relief, horizon, bend = self.params[-3:]

        def elevation(x, y):
            d = road(x, y, bend)
            slow = noise(x / 231, y / 231)
            med = noise(x / 119, y / 119)
            rock = noise(x / 57, y / 57)
            detail = noise(x / 23, y / 23)
            margin = max(abs(x), abs(y))
            mask = smooth(d, 13, 110)
            hills = relief * (0.56 * slow + 0.27 * med + 0.09 * rock + mask * (0.08 * rock + 0.025 * detail))
            if self.stage == "meteor_crater":
                r = hypot(x + 220, y - 188)
                hills = hills * 0.42 + 27 * smooth(r, 50, 180) - 25 * smooth(r, 180, 292) - 20
            elif self.stage == "winter_games":
                hills = hills * 0.67 + 49 * smooth(y, -190, 570) - 24 * smooth(-y, 0, 480)
            elif self.stage == "ghastly_bayou":
                hills += 1.5 * sin(0.018 * x + 0.011 * y)
            elif self.stage in ("steel_mill", "pacific_harbor"):
                hills *= 0.5
            # A level foreground for buses, plus a raised perimeter backed by a distant skyline.
            plaza = smooth(max(abs(x) - 78, abs(y + 55) - 140), 0, 118)
            rim = smooth(margin, 639, 762) * (0.28 + 0.12 * med + 0.09 * rock + 0.06 * detail) * horizon
            return round((hills * plaza + rim) * 100)

        return [elevation(x, y) for y in range(-HALF, HALF + 1, PITCH) for x in range(-HALF, HALF + 1, PITCH)]
