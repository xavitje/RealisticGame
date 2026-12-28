"""Mesh -> Blender: objects with the exact spline normals, materials, studio and cameras like the design sheets."""
import math
import bpy
import numpy as np


def principled(name, color, rough=.4, metal=0., coat=0., emit=None, power=0., alpha=1., trans=0., weave=0.):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    I = b.inputs
    I["Base Color"].default_value = (*color, 1)
    I["Roughness"].default_value, I["Metallic"].default_value = rough, metal
    I["Coat Weight"].default_value, I["Coat Roughness"].default_value = coat, .03
    I["Transmission Weight"].default_value = trans
    if emit:
        I["Emission Color"].default_value, I["Emission Strength"].default_value = (*emit, 1), power
    m.diffuse_color = (*color, 1)
    return m


def add(name, mesh, mats):
    """mesh: surf.Mesh, mats: material name -> bpy material."""
    used = np.unique(mesh.F)
    ix = np.full(len(mesh.V), -1)
    ix[used] = np.arange(len(used))
    V, N, F = mesh.V[used], mesh.N[used], ix[mesh.F]
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    ok = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10
    F, M = F[ok], mesh.M[ok]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    names = sorted(set(M))
    for n in names:
        assert n in mats, f"no material {n}"
        me.materials.append(mats[n])
    me.polygons.foreach_set("material_index", np.array([names.index(x) for x in M], dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    me.normals_split_custom_set_from_vertices(N.tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def studio(bright=1.0):
    """Dark studio with vertical light bars, like the sheets."""
    s = bpy.context.scene
    w = s.world or bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.03, .034, .04, 1)
    fl = principled("studio_vloer", (.03, .032, .036), .22)
    bpy.ops.mesh.primitive_plane_add(size=60)
    bpy.context.object.data.materials.append(fl)
    L = []

    def light(loc, rot, sx, sy, p):
        d = bpy.data.lights.new("l", "AREA")
        d.shape, d.size, d.size_y, d.energy = "RECTANGLE", sx, sy, p * bright
        o = bpy.data.objects.new("l", d)
        o.location, o.rotation_euler = loc, [math.radians(a) for a in rot]
        bpy.context.collection.objects.link(o)
        L.append(o)
    light((0, 0, 4.2), (0, 0, 0), 5.5, 2.2, 260)
    light((1, 6, 2.2), (-70, 0, 0), 7, 1.2, 160)
    light((1, -6, 2.2), (70, 0, 0), 7, 1.2, 160)
    light((6, 4.5, 3.6), (0, 50, 35), 3, 1.6, 170)
    light((8, 0, 2.4), (0, 70, 0), 1.2, 6, 130)
    light((-8, 0, 2.4), (0, -70, 0), 1.2, 6, 130)
    bar = principled("studio_bar", (1, 1, 1), emit=(.9, .95, 1), power=9)
    for x, y in ((-9, -9), (-3, -10), (3, -10), (9, -9), (-9, 9), (-3, 10), (3, 10), (9, 9), (12, -4), (-12, 4)):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 3), scale=(.10, .10, 6))
        bpy.context.object.data.materials.append(bar)
    return L


def shoot(path, loc, target, lens=70, size=(900, 420), spp=48, exposure=0.0, threads=4):
    from mathutils import Vector
    s = bpy.context.scene
    c = bpy.data.objects.get("cam") or bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    if c.name not in s.collection.all_objects:
        s.collection.objects.link(c)
    c.location = loc
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c.data.lens, c.data.clip_start = lens, .02
    s.camera = c
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces = spp, True, 6
    s.cycles.use_adaptive_sampling = True
    s.render.threads_mode, s.render.threads = "FIXED", threads
    s.render.resolution_x, s.render.resolution_y = size
    s.view_settings.view_transform, s.view_settings.exposure = "Khronos PBR Neutral", exposure
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 93
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


VIEWS = {   # name: (camera, target, lens, size) for a car of about 4.6 m
    "in_dash": ((-.50, -.02, 1.00), (.45, .08, .66), 19, (900, 600)),
    "in_open": ((-.75, -1.9, 1.75), (.12, .05, .5), 34, (900, 600)),
    "hero": ((7.6, 4.6, 1.25), (.1, 0, .5), 72, (960, 430)),
    "side": ((0, 13, .75), (0, 0, .58), 88, (960, 430)),
    "rear34": ((-7.6, 4.6, 1.3), (-.1, 0, .5), 72, (960, 430)),
    "front": ((13, 0, .9), (0, 0, .55), 150, (640, 360)),
    "rear": ((-13, 0, 1.0), (0, 0, .55), 150, (640, 360)),
    "top": ((0, 0.001, 14), (0, 0, 0), 90, (960, 540)),
}
