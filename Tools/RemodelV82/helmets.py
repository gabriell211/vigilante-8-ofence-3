"""Render the original, unoccupied racing helmets for the vehicle selector.

Run in a clean Blender process. Use --models with bare vehicle names to limit the batch.
"""

import argparse
import sys
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import geometry as g

DEST = HERE.parents[1] / "Assets" / "Resources" / "RemodelV82" / "Helmets"
CREAM = (0.87, 0.792, 0.652)
CHALK = (0.79, 0.844, 0.887)
COAL = (0.016, 0.019, 0.024)
# Linear RGB. The two enamel colors echo the paint and trim of each vehicle.
LIVERIES = {
    "blue_burro_bus": ((0.016, 0.122, 0.395), CHALK),
    "chrono_stinger": ((0.168, 0.035, 0.34), (0.038, 0.575, 0.624)),
    "dakota_stunt_cycle": ((0.671, 0.021, 0.011), CREAM),
    "el_guerrero": ((0.425, 0.009, 0.011), (0.78, 0.398, 0.084)),
    "excelsior_stretch": ((0.009, 0.012, 0.019), (0.538, 0.604, 0.652)),
    "goliath_halftrack": ((0.225, 0.211, 0.092), (0.619, 0.524, 0.309)),
    "grubb_dual_loader": ((0.042, 0.163, 0.055), (0.923, 0.444, 0.017)),
    "livingston_truck": ((0.31, 0.009, 0.007), (0.636, 0.601, 0.517)),
    "marathon": ((0.928, 0.398, 0.008), COAL),
    "moon_trekker": ((0.751, 0.781, 0.751), (0.849, 0.158, 0.009)),
    "palomino_xiii": ((0.844, 0.137, 0.012), COAL),
    "samson_tow_truck": ((0.766, 0.097, 0.007), (0.985, 0.585, 0.036)),
    "thunderbolt": ((0.015, 0.067, 0.302), CHALK),
    "tsunami": ((0.594, 0.009, 0.007), CHALK),
    "vertigo": ((0.009, 0.185, 0.149), (0.429, 0.803, 0.811)),
    "wapiti_4wd": ((0.068, 0.087, 0.035), (0.453, 0.165, 0.039)),
    "wonderwagon": ((0.025, 0.197, 0.133), CREAM),
    "xanadu_rv": ((0.681, 0.549, 0.354), (0.61, 0.094, 0.012)),
}


def _point(a, z, offset=0):
    """Ellipsoid crown blending into an extended chin guard and tucked neck."""
    dome = sqrt(max(0.00001, 1 - (max(0, z) / 1.128) ** 2))
    lower = max(0, -z)
    lip = max(0, (-z - 0.793) / 0.104)
    front = (1 + 0.141 * lower + 0.082 * lower**2 - 0.031 * lip**2) * dome
    back = (1.055 - 0.29 * lower**2 - 0.101 * lip**2) * dome
    width = (0.904 - 0.067 * lower**2 - 0.023 * lip**2) * dome
    return Vector(((front - back) / 2 + ((front + back) / 2 + offset) * cos(a), (width + offset) * sin(a), z))


def _profile(name, levels, material):
    g.grid(
        name,
        [[(x + rx * cos(a), ry * sin(a), z) for a in g.series(0, tau, 96)[:-1]] for z, rx, ry, x in levels],
        material,
        loop=True,
    )


def _paint():
    """Join the crown ribbons to the original finish using a procedural masking band."""
    paint = g.material("Two-tone enamel", CHALK, 0.43, 0.234, 0.91)
    tree = paint.node_tree

    def math(op, u, v=0):
        node = tree.nodes.new("ShaderNodeMath")
        node.operation = op
        tree.links.new(u, node.inputs[0])
        if isinstance(v, (float, int)):
            node.inputs[1].default_value = v
        else:
            tree.links.new(v, node.inputs[1])
        return node.outputs[0]

    xyz = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"], xyz.inputs[0])
    offset = math("ADD", xyz.outputs[1], 0.0)
    scaled = math("MULTIPLY", offset, 1.0)
    y = math("ABSOLUTE", scaled)
    main = math("MULTIPLY", math("GREATER_THAN", y, 0.024), math("LESS_THAN", y, 0.159))
    pin = math("MULTIPLY", math("GREATER_THAN", y, 0.195), math("LESS_THAN", y, 0.211))
    bands = math("MAXIMUM", main, pin)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    tree.links.new(bands, mix.inputs[0])
    tree.links.new(mix.outputs[0], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return paint, mix, offset.node.inputs[1], scaled.node.inputs[1]


def _hardware(paint, trim):
    seal = g.material("EPDM", (0.006, 0.008, 0.011), 0.08, 0.44)
    black = g.material("Graphite", (0.026, 0.029, 0.034), 0.72, 0.254)
    alloy = g.material("Polished bezel", (0.54, 0.6, 0.636), 0.86, 0.208)
    steel = g.material("Brushed metal", (0.138, 0.167, 0.192), 0.88, 0.321)
    mirror = g.material("Smoked mirrored shield", (0.022, 0.046, 0.071), 0.876, 0.108, 0.78)
    aperture = g.material("Vent interior", (0.001, 0.0014, 0.0018), 0, 0.96)
    angles = g.series(-pi, pi, 156)[:-1]
    zs = g.series(-0.897, 0.0, 29)[:-1] + [1.128 * sin(t) for t in g.series(0, pi / 2, 43)]
    g.grid("Moulded shell", [[_point(a, z) for a in angles] for z in zs], paint, loop=True)
    g.drum("Crown button", (-0.001, 0, 1.127), 0.006, 0.002, trim, (0, 0, 1), 16)
    for z, radius, finish in [(-0.885, 0.043, seal), (-0.826, 0.008, alloy), (-0.799, 0.012, black)]:
        g.pipe("Lower gasket", [_point(a, z, 0.005) for a in angles], radius, finish, 10, True)
    for shift, thickness in [(0, 0.058), (-0.091, 0.012)]:
        g.grid(
            "Swept pinstripe",
            [[_point(a, -0.563 - 0.106 * cos(a) + shift + h, 0.004) for a in angles] for h in (0, thickness)],
            trim,
            loop=True,
        )

    # A convex visor with radiused ends, recessed seal and a separate rubber bead.
    def shield(a, h, d):
        f = min(1, abs(a) / 1.57)
        reach = 0.331 - 0.107 * f**2 - 0.082 * f**8
        z = 0.103 + 0.062 * f**2 + reach * h
        return _point(a, z, d + 0.032 * (1 - f * f) * (1 - h * h))

    def layer(label, material, wide, tall, depth):
        rows = []
        for h in g.series(-1, 1, 34):
            end = wide - 0.092 * abs(h) ** 5
            rows.append([shield(a, h * tall, depth) for a in g.series(-end, end, 126)])
        g.grid(label, rows, material)
        edge = rows[0] + [row[-1] for row in rows[1:-1]] + rows[-1][::-1] + [row[0] for row in rows[-2:0:-1]]
        g.pipe("Edge seal", edge, 0.017 if material == seal else 0.011, black, 8, True)

    layer("Recessed viewport", seal, 1.594, 1.143, 0.034)
    layer("Visor", mirror, 1.556, 1, 0.064)
    g.pipe("Visor brow", [shield(a, 1.128, 0.05) for a in g.series(-1.49, 1.49, 74)], 0.0125, alloy, 8)
    for s in (-1, 1):
        axis = (0, s, 0)
        center = _point(1.468 * s, 0.135)
        for radius, dx, depth, finish in [
            (0.168, 0.054, 0.073, seal),
            (0.146, 0.092, 0.037, alloy),
            (0.124, 0.115, 0.023, black),
            (0.092, 0.127, 0.018, steel),
            (0.064, 0.143, 0.025, alloy),
            (0.042, 0.157, 0.011, black),
        ]:
            g.drum("Visor pivot", center + Vector((0, s * dx, 0)), radius, depth, finish, axis, 40, 0.003)
        g.box(
            "Locking tab",
            center + Vector((0, s * 0.165, 0)),
            (0.066, 0.007, 0.012),
            alloy,
            0.003,
            (0, 0.54, 0),
        )
        for t in (0, pi * 0.5, pi, 1.5 * pi):
            g.drum(
                "Retainer",
                center + Vector((0.11 * cos(t), s * 0.131, 0.11 * sin(t))),
                0.012,
                0.009,
                alloy,
                axis,
                8,
            )
        # Perforated jaw vents on the cheek panel.
        for j in range(5):
            a = s * (0.63 + j * 0.1)
            z = -0.387 + j * 0.025
            normal = Vector((cos(a), 1.2 * sin(a), 0.08)).normalized()
            v = Vector((0, 0, 1))
            u = normal.cross(v).normalized()
            for width, height, offset, finish in [
                (0.036, 0.084, 0.009, steel),
                (0.028, 0.073, 0.017, aperture),
            ]:
                c = _point(a, z, offset)
                ring = [
                    c + width * cos(t) * u + height * sin(t) * (v - 0.33 * s * u)
                    for t in g.series(0, tau, 24)[:-1]
                ]
                g.solid("Louver", ring, [p + 0.007 * normal for p in ring], finish, 0.002)
        for a, z in [(1.75, 0.124), (1.39, -0.338), (0.463, -0.32), (0.87, 0.53)]:
            p = _point(s * a, z)
            normal = Vector((cos(a), s * sin(a), z * 0.7)).normalized()
            g.drum("Rivet", p + normal * 0.008, 0.029, 0.022, alloy, normal, 20, 0.004)
            g.drum("Rivet socket", p + normal * 0.021, 0.012, 0.006, seal, normal, 6)
        for j in range(3):
            a = s * (0.43 + 0.142 * j)
            g.pipe(
                "Ram air inlet",
                [_point(a + u, 0.55 + 0.04 * u, 0.009) for u in g.series(-0.041, 0.041, 6)],
                0.021,
                seal,
            )
        for j in range(3):
            z = -0.165 - 0.079 * j
            line = [_point(s * t, z + 0.39 * (t - 1.4), 0.005) for t in g.series(1.41, 2.187 - 0.14 * j, 28)]
            g.grid(
                "Temple flash",
                [[p + Vector((0, 0, h)) for p in line] for h in (0, 0.036)],
                trim,
                reverse=s < 0,
            )
    for i in range(-3, 4):
        z = -0.374 + 0.008 * abs(i)
        a = i * 0.082
        g.pipe(
            "Intake lip", [_point(a, h, 0.004) for h in g.series(z - 0.079, z + 0.079, 5)], 0.026, black, 9
        )
        g.pipe(
            "Intake port", [_point(a, h, 0.02) for h in g.series(z - 0.07, z + 0.07, 5)], 0.017, aperture, 9
        )
    g.pipe("Shield release", [shield(a, -1, 0.083) for a in g.series(-0.51, -0.294, 16)], 0.032, black, 10)


def _suit(trim):
    cloth = g.material("Padded leather", (0.014, 0.017, 0.022), 0.045, 0.527, 0.085)
    welt = g.material("Top stitching", (0.064, 0.071, 0.084), 0.077, 0.448)
    _profile(
        "Shoulders",
        [
            (-2.3, 1.4, 2.24, -0.1),
            (-1.89, 1.14, 1.91, -0.1),
            (-1.55, 0.98, 1.63, -0.1),
            (-1.39, 0.91, 1.37, -0.09),
            (-1.31, 0.884, 1.02, -0.089),
            (-1.17, 0.704, 0.73, -0.086),
            (-0.72, 0.533, 0.58, -0.042),
        ],
        cloth,
    )
    _profile(
        "Collar",
        [
            (-1.306, 0.86, 0.811, -0.052),
            (-1.24, 0.892, 0.831, -0.052),
            (-1.108, 0.824, 0.783, -0.05),
            (-0.976, 0.766, 0.741, -0.043),
            (-0.815, 0.686, 0.676, -0.05),
        ],
        cloth,
    )
    for z, rx, ry, r, m in [
        (-1.29, 0.878, 0.836, 0.016, welt),
        (-1.225, 0.892, 0.84, 0.024, trim),
        (-1.165, 0.871, 0.815, 0.006, welt),
        (-1.081, 0.818, 0.779, 0.012, welt),
        (-0.963, 0.76, 0.74, 0.022, welt),
    ]:
        g.pipe(
            "Collar welt",
            [(-0.05 + rx * cos(a), ry * sin(a), z) for a in g.series(0, tau, 96)[:-1]],
            r,
            m,
            8,
            True,
        )
    for s in (-1, 1):
        for dx, mat, r in [(0, welt, 0.021), (0.055, trim, 0.041), (0.135, welt, 0.011)]:
            g.pipe(
                "Suit piping",
                [
                    (0.5 + dx, 0.62 * s, -1.25),
                    (0.42 + dx, 1 * s, -1.338),
                    (0.25 + dx, 1.354 * s, -1.433),
                    (0.178 + dx, 1.628 * s, -1.596),
                    (0.076 + dx, 1.837 * s, -1.803),
                    (-0.08 + dx, 2.062 * s, -2.149),
                ],
                r,
                mat,
                10,
            )
    for j in range(60):
        a = j * tau / 60
        g.pipe(
            "Top stitch",
            [(-0.046 + 0.859 * cos(t), 0.806 * sin(t), -1.138) for t in (a, a + 0.059)],
            0.0043,
            welt,
            4,
        )
    g.box("Collar closure", (0.819, 0, -1.151), (0.094, 0.285, 0.24), cloth, 0.044, (0, -0.36, 0))
    g.drum("Press stud", (0.867, 0, -1.157), 0.053, 0.031, welt, (1, 0, 0.36), 20, 0.008)


def _studio(size, samples, threads):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.cycles.sample_clamp_indirect = 4
    scene.render.resolution_x = size
    scene.render.resolution_y = round(size * 1.25)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 94
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.7
    world = scene.world = bpy.data.worlds.new("Night")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.017, 0.021, 0.031, 1)
    camera = scene.camera = g.link("Portrait", bpy.data.cameras.new("Portrait"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.97
    camera.location = (5.35, -7.51, 0.736)
    target = Vector((0.021, 0, -0.271))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()

    def softbox(name, pos, color, power, w, h):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "RECTANGLE"
        data.size = w
        data.size_y = h
        data.energy = power
        data.color = color
        lamp = g.link(name, data, pos)
        lamp.rotation_euler = (Vector((0, 0, 0)) - lamp.location).to_track_quat("-Z", "Y").to_euler()

    softbox("Key", (2.8, -2.4, 3.66), (0.98, 0.975, 0.962), 368, 3.83, 0.83)
    softbox("Cobalt", (-2.53, -1.1, 1.52), (0.22, 0.52, 1), 519, 0.64, 3.7)
    softbox("Amber", (2.58, 1.28, 1.03), (1, 0.562, 0.197), 554, 0.68, 3.23)
    softbox("Sky", (-0.89, 1.24, 3.23), (0.393, 0.679, 1), 741, 3.37, 0.54)
    softbox("Fill", (1.64, -2.96, -0.61), (0.48, 0.657, 0.91), 69, 3.21, 0.48)
    wall = g.material("Atmosphere", (0.03, 0.037, 0.046), 0, 0.984)
    tree = wall.node_tree
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.98
    noise.inputs["Detail"].default_value = 5.83
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"], noise.inputs["Vector"])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.26
    ramp.color_ramp.elements[0].color = (0.002, 0.0024, 0.0031, 1)
    ramp.color_ramp.elements[1].position = 0.74
    ramp.color_ramp.elements[1].color = (0.039, 0.051, 0.078, 1)
    tree.links.new(noise.outputs["Fac"], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], tree.nodes["Principled BSDF"].inputs["Base Color"])
    backdrop = g.box("Haze", (-2.9, 4, 0), (15, 12, 0.06), wall)
    backdrop.rotation_euler = camera.rotation_euler
    return scene


def main():
    if not bpy.app.background:
        raise RuntimeError("Use a fresh Blender background process.")
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", choices=list(LIVERIES), nargs="+", default=list(LIVERIES))
    parser.add_argument("--out", type=Path, default=DEST)
    parser.add_argument("--width", type=int, default=560)
    parser.add_argument("--samples", type=int, default=6)
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    if args.width < 1 or args.threads < 1 or args.samples < 1:
        parser.error("Width, samples and thread count must be positive.")
    args.out.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paint, mix, offset, density = _paint()
    trim = g.material("Accent", CREAM, 0.255, 0.299, 0.46)
    _hardware(paint, trim)
    _suit(trim)
    scene = _studio(args.width, args.samples, args.threads)
    for name in args.models:
        color, accent = LIVERIES[name]
        # The racing cars have paired central bands. Work vehicles offset the
        # stripe toward the visible side. Endurance racers use a wider band.
        offset.default_value = (
            0.32
            if name
            in {"blue_burro_bus", "grubb_dual_loader", "livingston_truck", "samson_tow_truck", "wapiti_4wd"}
            else 0.0
        )
        density.default_value = (
            1.45
            if name in {"goliath_halftrack", "excelsior_stretch", "moon_trekker", "chrono_stinger", "tsunami"}
            else 0.76
            if name in {"vertigo", "xanadu_rv", "marathon", "el_guerrero"}
            else 1.0
        )
        paint.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = (
            0.368 if name in {"goliath_halftrack", "wapiti_4wd", "grubb_dual_loader"} else 0.234
        )
        mix.inputs[1].default_value = (*color, 1.0)
        mix.inputs[2].default_value = (*accent, 1.0)
        trim.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*accent, 1.0)
        scene.render.filepath = str(args.out.resolve() / (name + ".jpg"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
