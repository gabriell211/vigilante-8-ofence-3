"""Small mesh tools, in metres. Work directly with data to avoid context-dependent operators."""

import math

import bpy  # isort: split

import bmesh
from mathutils import Matrix, Vector

TAU = 2 * math.pi
owner = None


def material(name, color, metallic=0, roughness=0.36, coat=0, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    p = mat.node_tree.nodes.get("Principled BSDF").inputs
    p["Base Color"].default_value = mat.diffuse_color
    p["Metallic"].default_value = metallic
    p["Roughness"].default_value = roughness
    p["Coat Weight"].default_value = coat
    p["Coat Roughness"].default_value = 0.115
    if emission:
        p["Emission Color"].default_value = (*emission, 1)
        p["Emission Strength"].default_value = 1
    return mat


def link(name, data, position=(0, 0, 0)):
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = position
    obj.parent = owner
    return obj


def mesh(name, verts, faces, mat, smooth=False, bevel=0, segments=2):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(mat)
    if smooth or bevel:
        data.polygons.foreach_set("use_smooth", [True] * len(faces))
    obj = link(name, data)
    if bevel:
        mod = obj.modifiers.new("Edge radius", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        mod.harden_normals = True
        weighted = obj.modifiers.new("Panel normals", "WEIGHTED_NORMAL")
        weighted.keep_sharp = True
    return obj


def grid(name, rows, mat, reverse=False, loop=False, smooth=True):
    w = len(rows[0])
    faces = []
    for j in range(len(rows) - 1):
        for i in range(w if loop else w - 1):
            k = (i + 1) % w
            face = (j * w + i, j * w + k, (j + 1) * w + k, (j + 1) * w + i)
            faces.append(face[::-1] if reverse else face)
    return mesh(name, [p for row in rows for p in row], faces, mat, smooth)


def box(name, pos, size, mat, bevel=0, rot=None, segments=3):
    x, y, z = (v * 0.5 for v in size)
    vs = [(a, b, c) for c in (-z, z) for a, b in [(-x, -y), (x, -y), (x, y), (-x, y)]]
    fs = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)]
    obj = mesh(name, vs, fs, mat, bevel=bevel, segments=segments)
    obj.location = pos
    if rot is not None:
        obj.rotation_euler = rot
    return obj


def solid(name, ring1, ring2, mat, bevel=0):
    n = len(ring1)
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces.extend([tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))])
    obj = mesh(name, ring1 + ring2, faces, mat, bevel=bevel)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def pipe(name, line, r, mat, sides=6, closed=False):
    pts = [Vector(p) for p in line]
    frame = None
    rows = []
    for i, p in enumerate(pts):
        prev = pts[i - 1] if i or closed else p
        after = pts[(i + 1) % len(pts)] if i + 1 < len(pts) or closed else p
        t = (after - prev).normalized()
        u = t.orthogonal().normalized() if frame is None else t.cross(frame).normalized()
        frame = u.cross(t).normalized()
        rows.append(
            [
                p + r * (math.cos(j * TAU / sides) * u + math.sin(j * TAU / sides) * frame)
                for j in range(sides)
            ]
        )
    if closed:
        rows.append(rows[0])
    return grid(name, rows, mat, reverse=True, loop=True)


def turned(name, pos, profile, mat, axis=(0, 1, 0), sides=48, smooth=True):
    """Profile runs from the outer wall on the inboard end toward the outboard end."""
    t = Vector(axis).normalized()
    u = t.orthogonal().normalized()
    v = t.cross(u)
    rays = [math.cos(i * TAU / sides) * u + math.sin(i * TAU / sides) * v for i in range(sides)]
    rows = [[Vector(pos) + x * t + r * ray for ray in rays] for x, r in profile]
    return grid(name, rows, mat, loop=True, smooth=smooth)


def drum(name, pos, r, depth, mat, axis=(0, 1, 0), sides=40, bevel=0):
    t = Vector(axis).normalized()
    u = t.orthogonal().normalized()
    v = t.cross(u)

    def ring(sign):
        c = Vector(pos) + sign * 0.5 * depth * t
        return [
            c + r * (math.cos(i * TAU / sides) * u + math.sin(i * TAU / sides) * v) for i in range(sides)
        ]

    return solid(name, ring(-1), ring(1), mat, bevel)


def text_mesh(name, label, pos, direction, up, size, mat, slant=0, spacing=1.15):
    font = bpy.data.curves.new(name, "FONT")
    font.resolution_u = 3
    font.body, font.align_x, font.align_y = label, "CENTER", "CENTER"
    font.size, font.extrude, font.shear, font.space_character = size, 0.0008, slant, spacing
    font.materials.append(mat)
    obj = link(name, font, pos)
    obj.rotation_euler = (
        Matrix([direction, up, Vector(direction).cross(Vector(up))]).transposed().to_euler()
    )
    return obj


def series(lo, hi, n):
    return [lo + (hi - lo) * i / n for i in range(n + 1)]
