"""Deterministic sets, skyline, vegetation and roadside furniture."""

from math import cos, hypot, pi, sin
from random import Random

from geometry import Model
from land import road, smooth


def outcrop(s, snow, desert, seed):
    r = Random(seed)
    # Interlocking slabs with a windward slope and fractured, tilted bedding.
    for j in range(4):
        x, y = r.uniform(-4, 4), r.uniform(-4, 4)
        height = (10 if j == 0 else r.uniform(2.5, 7)) * (1.8 if desert else 1)
        n = 8
        outline = [
            (
                cos(i * 2 * pi / n) * r.uniform(3, 5),
                sin(i * 2 * pi / n) * r.uniform(3, 5),
                r.uniform(-0.08, 0.08),
            )
            for i in range(n)
        ]
        prev = []
        for z, f in (
            (-0.32, 1.3),
            (0.36, 1),
            (0.43, 0.94),
            (0.84, 0.83 if desert else 0.57),
            (0.87, 0.78 if desert else 0.5),
            (0.98, 0.70 if desert else 0.27),
        ):
            ring = [(x + a * f + z, y + b * f, z * height + height * c) for a, b, c in outline]
            mat = (
                "sand"
                if desert and z not in (0.43, 0.87)
                else "snow"
                if snow and z > 0.8
                else "slate"
                if snow
                else "ridge"
                if z in (0.43, 0.87)
                else "stone"
            )
            if prev:
                s._join(prev, ring, mat, False)
            prev = ring
        for i in range(n):
            s.face([ring[i - 1], ring[i], (x + 1, y, height * 1.06)], mat)


def mountain(s, snow, desert):
    # Jagged high skyline. Each radial profile follows the ridges of its neighbours.
    r = Random(54)
    n = 33
    jag = [r.uniform(0.7, 1.2) for _ in range(n)]
    prev = []
    for j in range(13):
        t = j / 12
        ring = []
        for i in range(n):
            a = 2 * pi * i / n
            f = (1.04 - t) * 14 * jag[i] * r.uniform(0.86, 1.15)
            height = 10 * t * (0.75 + jag[i] * 0.25) + r.uniform(-0.68, 0.68) - 0.34
            ring.append((cos(a) * f + 2 * t, sin(a) * f - 1.3 * t, height))
        if prev:
            for i in range(n):
                pale = snow and (j > 9 or (j > 5 and r.random() < 0.22))
                mat = "snow" if pale else "slate" if snow else "sand" if desert else "ridge"
                s.face([prev[i - 1], prev[i], ring[i], ring[i - 1]], mat)
        prev = ring
    for i in range(n):
        s.face([ring[i - 1], ring[i], (2, -1.3, 10.7)], "snow" if snow else "stone")


def pine(s, snowy):
    r = Random(29)
    s.pipe((0, 0, -1), (0, 0, 13), 0.39, "wood", 6, 0.08)
    for j in range(6):
        z = j * 1.7 + 2.2
        radius = 3.25 - j * 0.42
        ring, top = [], []
        for i in range(16):
            t = i * pi / 8 + j * 0.36
            d = radius * r.uniform(0.84, 1.12) * (1 if i % 2 else 0.60)
            ring.append((d * cos(t), d * sin(t), z + r.uniform(-0.6, 0.4)))
            top.append((d * 0.88 * cos(t), d * 0.88 * sin(t), z + r.uniform(0.3, 0.75)))
        s._join(ring, top, "fir", False)
        for i in range(16):
            s.face([top[i - 1], top[i], (0.1, 0.1, z + 4)], "snow" if snowy else "fir")
            s.face([ring[i], ring[i - 1], (0, 0, z + 0.45)], "fir")


def cypress(s):
    r = Random(84)
    s.pipe((0, 0, -1), (0, 0, 11), 1.25, "wood", 7, 0.25)
    for i in range(7):
        x, y = cos(i * 2.4), sin(i * 2.4)
        z = 6 + i
        p = x * 3, y * 3, z + 1.2
        s.pipe((x * 2, y * 2, -1), (0, 0, 3), 0.55, "wood", 5, 0.16)
        s.pipe((0, 0, z - 2), p, 0.46, "wood", 6, 0.20)
        s.ball(p, (3.4, 3.1, 2.7), "fir" if i % 2 else "moss", 7)
        for j in range(5):
            a, b = x * 3 + r.uniform(-2, 2), y * 3 + r.uniform(-2, 2)
            s.face([(a, b, z + 1), (a + 0.65, b, z + 1), (a + 0.2, b + 0.23, z - r.uniform(1.7, 5))], "moss")


def grasses(s, desert):
    r = Random(751)
    for j in range(21):
        x, y = r.uniform(-1, 1), r.uniform(-1, 1)
        a, b = cos(j * 0.81), sin(j * 0.81)
        z = r.uniform(0.38, 1.42)
        s.face(
            [(x, y, -0.18), (x + b * 0.18, y - a * 0.18, -0.18), (x + a * 0.55, y + b * 0.55, z)],
            "reed" if j % 3 or desert else "moss",
        )


def lamp(s):
    s.box((0, 0, 0.32), (0.86, 0.86, 1.34), "concrete")
    s.pipe((0, 0, 0.8), (0, 0, 9.1), 0.18, "steel", 8, 0.08)
    s.beam((0, 0, 8.5), (1.9, 0, 9.65), 0.13, "silver")
    s.beam((0, 0, 9.08), (1.9, 0, 9.65), 0.12, "steel")
    s.box((2.3, 0, 9.65), (1.55, 0.65, 0.26), "dark")
    s.box((2.38, 0, 9.5), (1.31, 0.55, 0.10), "light")
    for i in range(3):
        s.pipe((0, 0, 0.92 + i * 0.22), (0, 0, 1.04 + i * 0.22), 0.19, "yellow", 8)


def barrier(s):
    s.box((0, 0, 0.4), (5, 0.68, 1.25), "concrete")
    s.box((0, 0, 0.90), (4.95, 0.72, 0.37), "black")
    for i in range(7):
        x = i * 0.67 - 2.25
        s.face(
            [(x, -0.37, 0.73), (x + 0.31, -0.37, 0.73), (x + 0.58, -0.37, 1.07), (x + 0.27, -0.37, 1.07)],
            "yellow",
        )
    for x in (-2, 2):
        s.box((x, 0, 1.09), (0.26, 0.3, 0.18), "amber")


def mast(s):
    for i in range(3):
        a, b = cos(i * 2 * pi / 3), sin(i * 2 * pi / 3)
        u, v = cos((i + 1) * 2 * pi / 3), sin((i + 1) * 2 * pi / 3)
        s.beam((a * 3, b * 3, -3), (a * 3, b * 3, 52), 0.43, "steel")
        for k in range(10):
            z = k * 5
            mat = "ivory" if k % 3 else "red"
            s.beam((a * 3, b * 3, z), (u * 3, v * 3, z + 5), 0.24, mat)
            s.beam((a * 3, b * 3, z), (u * 3, v * 3, z), 0.23, mat)
    s.pipe((0, 0, 49), (0, 0, 52), 3.65, "dark", 10)
    s.pipe((0, 0, 51), (0, 0, 61), 0.35, "red", 8)
    s.ball((0, 0, 61), (0.6, 0.6, 0.72), "hot", 8)


def depot(s, stage):
    paint = {
        "pacific_harbor": "teal",
        "steel_mill": "rust",
        "nuclear_plant": "blue",
        "winter_games": "red",
        "ghastly_bayou": "wood",
    }.get(stage, "orange")
    snow = stage in ("winter_games", "alaskan_pipeline")
    s.box((0, 0, 4), (30, 18, 15), "steel" if paint != "wood" else "wood")
    s.box((0, 0, 10.6), (30.4, 18.3, 2), paint)
    s.box((0, 0, 11.85), (31, 19, 0.6), "snow" if snow else "dark")
    for k in range(3):
        x = (k - 1) * 9
        s.box((x, -9.16, 3.76), (7, 0.38, 7.7), "black")
        s.box((x, -9.41, 3.31), (6.5, 0.2, 7.3), "silver")
        for j in range(7):
            s.box((x, -9.56, j + 0.56), (6.5, 0.1, 0.088), "dark")
        s.box((x, -9.38, 8.6), (4.8, 0.4, 0.28), "amber")
    for x in range(-14, 15, 4):
        s.box((x, 0, 12.4), (0.48, 18.6, 0.51), "silver")
        s.box((x, 9.1, 7.4), (3, 0.4, 2.1), "glass")
    for x in (-11, 11):
        s.box((x, 4, 13), (3, 2, 2), "concrete")
        s.pipe((x, 4, 13.7), (x, 4, 16), 0.64, "dark", 8)


def containers(s):
    for x, y, z, paint in ((-1, -1.5, 1.3, "red"), (1, 1.5, 1.3, "blue"), (0, 1.5, 3.9, "teal")):
        s.box((x, y, z), (12.1, 2.7, 2.6), paint)
        for j in range(21):
            s.box((x + (0.558 * j - 5.6), y, z), (0.113, 2.86, 2.44), paint)
        for k in (-1, 1):
            s.box((x + 6 * k, y, z), (0.27, 2.86, 2.71), "dark")
            for l in (-1, 1):
                s.box((x + 6.2 * k, y + l * 0.8, z), (0.13, 0.12, 2.53), "silver")


def decorate(land, hero):
    stage = land.stage
    r = land.random
    snow = stage in ("winter_games", "alaskan_pipeline")
    desert = stage == "meteor_crater"
    swamp = stage == "ghastly_bayou"
    shore = stage == "pacific_harbor"

    def register(name, fun, *args):
        s = Model()
        fun(s, *args)
        land.models[name] = s

    register("landmark", hero, stage)
    register("wall", barrier)
    register("tree", cypress if swamp else pine, *(() if swamp else (snow,)))
    register("grass", grasses, desert)
    pebbles = Model()
    for j in range(4):
        pebbles.ball(
            (0.82 * cos(2 * j), 0.9 * sin(2 * j), 0.03), (0.69, 0.43, 0.39), "sand" if desert else "slate", 6
        )
    land.models["gravel"] = pebbles
    register("lamp", lamp)
    register("mast", mast)
    register("store", depot, stage)
    register("freight", containers)
    register("rocks", outcrop, snow, desert, 1)
    register("cliff", mountain, snow, desert)
    footprints = []

    def put(name, x, y, a=0, k=1, z=None):
        h = land.level(x, y) if z is None else z
        land.objects.append((name, x, y, h, a, k))

    put("landmark", 0, 0)

    def clear(x, y, d, margin=13):
        if max(abs(x), abs(y)) < 70 + d or (abs(x) < 68 + d and -188 - d < y < -55):
            return False
        if road(x, y, land.bend) < margin + d:
            return False
        if any(hypot(x - u, y - v) < d + 10 for u, v in land.sockets):
            return False
        return all(hypot(x - u, y - v) > d + t + 2 for u, v, t in footprints)

    # A portal framed by service roads, aprons and safety rails.
    for side in (-1, 1):
        for i in range(5):
            x, y = side * (15 + i * 2), -191 + 27 * i
            if min(hypot(x - u, y - v) for u, v in land.sockets) > 10 and road(x, y, land.bend) > 11:
                put("lamp", x, y, 0 if side == -1 else 180)
        for j in range(8):
            x = side * (20 + 5.15 * j)
            put("wall", x, -58)
    for name, count, dist in [
        ("store", 5 if swamp else 16, 19),
        ("mast", 3 if swamp else 8, 5),
        ("freight", 28 if shore else 5, 8),
        ("rocks", 49 if desert else 24, 11),
    ]:
        for i in range(count):
            for _ in range(50):
                x, y = r.uniform(-602, 602), r.uniform(-602, 602)
                k = r.uniform(0.8, 1.05)
                if clear(x, y, dist * k):
                    footprints.append((x, y, dist * k))
                    put(name, x, y, r.choice((0, 90, 180, 270)) if name != "rocks" else r.random() * 360, k)
                    break
    # Biome-specific groups around the central vista, always outside the four starts.
    if swamp or snow:
        for _ in range(135):
            x, y = r.uniform(-138, 138), r.uniform(-58, 145)
            if (
                max(abs(x), abs(y)) > 57
                and road(x, y, land.bend) > 14
                and all(hypot(x - u, y - v) > 11 for u, v in land.sockets)
            ):
                put("tree", x, y, r.uniform(0, 360), r.uniform(0.54, 1.50))
    if desert:
        for _ in range(26):
            x, y = r.uniform(-158, 158), r.uniform(-34, 132)
            if clear(x, y, 15):
                put("rocks", x, y, r.uniform(0, 360), r.uniform(0.72, 1.48))
    for i in range(37 if desert else (480 if snow or swamp else 182)):
        x, y = r.uniform(-670, 670), r.uniform(-670, 670)
        if desert:
            continue
        if clear(x, y, 2.5, 10):
            put("tree", x, y, r.random() * 360, r.uniform(0.51, 1.64))
    if not snow:
        for _ in range(680):
            x, y = r.uniform(-455, 455), r.uniform(-455, 455)
            if road(x, y, land.bend) > 11.5 and max(abs(x), abs(y)) > 63:
                put("grass", x, y, r.random() * 360, r.uniform(0.42, 1.27))
    # Distant, non-drivable rim. Stagger the skyline to break the square horizon.
    for i in range(126):
        a = i * 2 * pi / 126
        d = (760 + r.uniform(-13, 65)) / max(abs(sin(a)), abs(cos(a)))
        k = land.params[-2] * r.uniform(0.25, 0.79) / 10
        d += 18 * k
        put("cliff", d * cos(a), d * sin(a), r.uniform(0, 360), k, -7)
    # Low verge detail, avoiding lanes and vehicle outlines.
    for _ in range(175):
        x, y = r.uniform(-120, 120), r.uniform(-134, 88)
        if max(abs(x), abs(y)) < 60 or road(x, y, land.bend) < 12:
            continue
        if snow or desert:
            put("gravel", x, y, r.uniform(0, 360), r.uniform(0.16, 0.5))
        else:
            put("grass", x, y, r.uniform(0, 360), r.uniform(0.4, 1.16))
    if shore or swamp:
        water = Model()
        # Shallow, isolated basins outside traffic lanes; surface sampled by the water shader.
        water.face([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], "sea")
        land.models["water"] = water
        if swamp:
            # The pier rests above a broad shallow ford. Depth never submerges a chassis.
            put("water", 0, 0, 0, 55, 0.18)
        if shore:
            put("water", 39, -13, 0, 18, 0.12)
            pier = land.models["landmark"]
            for x in (20, 58):
                pier.box((x, -13, 0.29), (2, 47, 0.67), "concrete")
                for i in range(7):
                    pier.box((x, -34 + i * 7, 0.62), (0.92, 4, 0.17), "yellow")
            for y in (-32, 6):
                pier.box((39, y, 0.29), (40, 2, 0.67), "concrete")
            # Paint and deck details on the service barge below the crane.
            pier.box((34, -12, 1), (11, 33, 2), "dark")
            pier.box((34, -12, 2), (11.2, 33, 0.41), "rust")
            pier.box((34, -22, 4.1), (9, 7, 4), "ivory")
            pier.box((34, -22, 6.9), (7, 5, 2.1), "blue")
            pier.box((34, -22, 7.2), (7.1, 5.1, 0.9), "glass")
            pier.box((34, -22, 8.1), (8, 5.8, 0.32), "ivory")
            pier.pipe((34, -23, 8), (34, -23, 12), 0.15, "steel", 8)
            pier.ball((34, -23, 12), (0.3, 0.3, 0.3), "hot", 8)
            for i in range(10):
                for x in (28.3, 39.7):
                    pier.pipe((x, -26 + i * 3, 0.6), (x, -26 + i * 3, 1.98), 0.55, "black", 10)
            for x in (31, 34, 37):
                pier.box((x, -5, 3.5), (2.6, 12, 2.6), "teal" if x == 31 else "orange")
            for j in range(5):
                put("freight", -40, -1 + j * 8, 0, 1)
        for j in range(48):
            x, y = r.uniform(-575, 575), r.uniform(-575, 575)
            k = r.uniform(15, 43)
            if clear(x, y, k * 1.45):
                footprints.append((x, y, k * 1.45))
                depth = land.level(x, y) - 0.22
                from land import HALF, PITCH, SIZE

                for iy in range(int((y - k + HALF) / PITCH), int((y + k + HALF) / PITCH) + 2):
                    for ix in range(int((x - k + HALF) / PITCH), int((x + k + HALF) / PITCH) + 2):
                        t = hypot(ix * PITCH - HALF - x, iy * PITCH - HALF - y) / k
                        off = iy * SIZE + ix
                        h = land.grid[off] * 0.01
                        land.grid[off] = round(
                            100
                            * (
                                (depth - 0.38 + 0.87 * smooth(t, 0.4, 0.8)) * (1 - smooth(t, 1.14, 1.36))
                                + h * smooth(t, 1.14, 1.36)
                            )
                        )
                put("water", x, y, 0, k, depth)
        # Banks may move during the pool pass. Anchor stems to the final triangles.
        land.objects = [
            (name, x, y, land.level(x, y) if name not in ("water", "cliff") else h, a, k)
            for name, x, y, h, a, k in land.objects
        ]
