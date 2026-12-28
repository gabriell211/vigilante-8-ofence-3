"""Reopen the actual delivery files in a fresh Blender process and verify their contract."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inspect(folder, name, max_triangles, palette):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result = bpy.ops.import_scene.fbx(filepath=str(folder / f"{name}.fbx"))
    require(result == {"FINISHED"}, f"{name} failed to load")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    require(meshes, f"{name} has no meshes")
    count = 0
    for obj in meshes:
        mesh = obj.data
        require(not mesh.validate(), f"Invalid mesh {obj.name}")
        require(
            len(mesh.materials) and all(m and m.name in palette for m in mesh.materials),
            f"Missing color for {obj.name}",
        )
        require(
            all(math.isfinite(v) for p in mesh.vertices for v in p.co), f"Non-finite point in {obj.name}"
        )
        require(
            all(len(f.vertices) == 3 and f.area > 1e-11 for f in mesh.polygons),
            f"Invalid triangle in {obj.name}",
        )
        count += len(mesh.polygons)
    require(0 < count <= max_triangles, f"{name} triangle count out of bounds: {count}")
    print(f"{name} • {len(meshes)} meshes • {count} triangles")
    return meshes


def check_car():
    for tag, x, z in [("F", -1.49, 0.358), ("R", 1.443, 0.374)]:
        for side, y in [("L", -0.852), ("R", 0.852)]:
            key = tag + side
            wheel = bpy.data.objects["Wheel_" + key]
            axle = bpy.data.objects["Axle_" + key]
            require(wheel.parent == axle, f"Wheel {key} is detached")
            require(
                (wheel.matrix_world.translation - Vector((x, y, z))).length < 0.001, f"Invalid pivot {key}"
            )
            require(
                bpy.data.objects["Axle_" + key + "_Geo"].parent == axle,
                f"Brake caliper {key} rotates with wheel",
            )
            geo = bpy.data.objects["Wheel_" + key + "_Geo"]
            require(geo.parent == wheel, f"Detached tyre {key}")
            low = min((geo.matrix_world @ p.co).z for p in geo.data.vertices)
            require(abs(low) < 0.001, f"Tyre {key} does not touch the ground")
    # Spin an actual wheel and verify that neither the caliper nor opposite tyre follows.
    wheel = bpy.data.objects["Wheel_FL"]
    caliper = bpy.data.objects["Axle_FL_Geo"]
    other = bpy.data.objects["Wheel_FR_Geo"]
    tyre = bpy.data.objects["Wheel_FL_Geo"]
    fixed = [o.matrix_world.copy() for o in [caliper, other]]
    initial = tyre.matrix_world.copy()
    wheel.rotation_euler.y += math.pi / 2
    bpy.context.view_layer.update()
    require(
        tyre.matrix_world != initial and fixed == [caliper.matrix_world, other.matrix_world],
        "Coupled pivots",
    )


def main():
    require(bpy.app.background, "Run in a separate Blender process")
    folder = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
    colors = json.loads((folder / "palette.json").read_text(encoding="utf-8"))["materials"]
    palette = {entry["name"] for entry in colors}
    require(len(palette) == len(colors), "Duplicate color")
    for entry in colors:
        require(len(entry["color"]) == 4 and len(entry["emission"]) == 3, "Invalid swatch")
        require(
            all(math.isfinite(v) and v >= 0 for v in entry["color"] + entry["emission"]), "Invalid channel"
        )
        require(all(0 <= entry[key] <= 1 for key in ("metallic", "smoothness")), "Invalid finish")
    inspect(folder, "BrasaGT", 145000, palette)
    check_car()
    inspect(folder, "SerraSeca", 285000, palette)
    road = bpy.data.objects["Highway - asphalt"]
    require(
        abs(road.dimensions.x - 520) < 0.01 and abs(road.dimensions.y - 11) < 0.01, "Unexpected road scale"
    )
    print("OK • FBX, palette, hub hierarchy, wheel rotation and road scale")


if __name__ == "__main__":
    main()
