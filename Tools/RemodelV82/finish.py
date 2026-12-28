"""Shared car shaders. Keep socket defaults as portable PBR fallbacks for both exporters."""

import bpy
from hangar import noise


def window(m):
    name = m.name.lower()
    return "smoked" in name or "canopy" in name


def weather(tree, shader, rubber, body, heavy):
    xyz = tree.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    fine = noise(tree, xyz, 200 if rubber else 115, 2.0)
    patch = noise(tree, xyz, 7.2 if rubber else 4.4, 5, 0.74)

    def math_node(a, op, b, clamp=False):
        n = tree.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, operand in enumerate((a, b)):
            if isinstance(operand, (float, int)):
                n.inputs[i].default_value = operand
            else:
                tree.links.new(operand, n.inputs[i])
        return n.outputs[0]

    def vary(value, signal, gain):
        return math_node(
            math_node(signal, "MULTIPLY", gain), "ADD", value - 0.5 * gain, True
        )

    # Dust and road film below the beltline, with finer flecks on sills and tyres.
    color = shader.inputs["Base Color"].default_value[:]
    height = tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(xyz, height.inputs[0])
    mask = math_node(
        1.0,
        "SUBTRACT",
        math_node(height.outputs["Z"], "MULTIPLY", 1.1 if heavy else 1.85),
        True,
    )
    speck = math_node(math_node(fine, "SUBTRACT", 0.57), "MULTIPLY", 5.8, True)
    stain = math_node(math_node(patch, "SUBTRACT", 0.29), "MULTIPLY", 1.56, True)
    mix = tree.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = color
    mix.inputs[2].default_value = (
        (0.074, 0.06, 0.045, 1) if not rubber else (0.061, 0.052, 0.046, 1)
    )
    blemish = math_node(stain, "MULTIPLY", math_node(0.32, "ADD", speck))
    dirt = math_node(
        blemish, "MULTIPLY", math_node(0.29 if rubber else 0.037, "ADD", mask), True
    )
    tree.links.new(dirt, mix.inputs[0])
    tree.links.new(mix.outputs[0], shader.inputs["Base Color"])
    rough = shader.inputs["Roughness"]
    gloss = vary(rough.default_value, patch, 0.23 if body else 0.17)
    tree.links.new(
        math_node(gloss, "ADD", math_node(dirt, "MULTIPLY", 0.35), True), rough
    )
    if body:
        shader.inputs["Coat Weight"].default_value = 0.39 if heavy else 0.54
        shader.inputs["Coat Roughness"].default_value = 0.134
        tree.links.new(
            vary(0.176 if heavy else 0.123, patch, 0.136),
            shader.inputs["Coat Roughness"],
        )
    bump = tree.nodes.new("ShaderNodeBump")
    tree.links.new(fine, bump.inputs["Height"])
    bump.inputs["Strength"].default_value = 0.22 if rubber else 0.118
    bump.inputs["Distance"].default_value = 0.00087 if rubber else 0.00028
    tree.links.new(bump.outputs[0], shader.inputs["Normal"])


def arrange(tree):
    # Lay out the connected graph from right to left for editing.
    levels = {}

    def visit(node, level):
        if levels.get(node, -1) >= level:
            return
        levels[node] = level
        for socket in node.inputs:
            for l in socket.links:
                visit(l.from_node, level + 1)

    visit(tree.nodes["Material Output"], 0)
    rows = {}
    for node, depth in levels.items():
        y = rows.get(depth, 0)
        node.location = (550 - 284 * depth, y)
        rows[depth] = y - {
            "TEX_NOISE": 524,
            "BSDF_PRINCIPLED": 800,
            "MIX_RGB": 288,
        }.get(node.type, 270)


def apply(key):
    heavy = key in (
        "samson_tow_truck",
        "xanadu_rv",
        "blue_burro_bus",
        "grubb_dual_loader",
        "livingston_truck",
        "goliath_halftrack",
        "moon_trekker",
        "wapiti_4wd",
    )
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        t = mat.node_tree
        main = t.nodes.get("Principled BSDF")
        if not main:
            continue
        name = mat.name.lower()
        body = any(
            n in name
            for n in [
                "coachwork",
                "enamel",
                "_pearl",
                "_livery",
                "_stripe",
                "porcelain",
            ]
        )
        tire = name in ("rubber_tread", "rubber_side")
        if window(mat):
            main.inputs["Metallic"].default_value = 0.12
            main.inputs["Coat Weight"].default_value = 0.23
            main.inputs["Roughness"].default_value = 0.139
            main.inputs["Base Color"].default_value = (0.016, 0.024, 0.034, 1)
            main.inputs["Alpha"].default_value = 0.66 if heavy else 0.43
            mat.surface_render_method = "DITHERED"
        elif (
            body
            or tire
            or any(
                n in name
                for n in ["alloy", "alumin", "titanium", "chrome", "nickel", "graphite"]
            )
        ):
            weather(t, main, tire, body, heavy)
        else:
            continue
        arrange(t)


def for_export():
    # A procedural texture has no UV bitmap. Export the authored underlying paint.
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        t = mat.node_tree
        bs = t.nodes.get("Principled BSDF")
        if not bs:
            continue
        for node in list(t.nodes):
            if node.type not in {"BSDF_PRINCIPLED", "OUTPUT_MATERIAL"}:
                t.nodes.remove(node)
