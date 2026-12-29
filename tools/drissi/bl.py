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
    q = np.array([str(x).startswith("ui_") for x in M])          # pictures: quads of two triangles, see parts.picture
    if q.any():
        uv = np.zeros((len(F), 3, 2))
        uv[np.flatnonzero(q)[0::2]] = [(0, 0), (1, 0), (1, 1)]
        uv[np.flatnonzero(q)[1::2]] = [(0, 0), (1, 1), (0, 1)]
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.reshape(-1))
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


def street(hdr, turn=0., strength=1.0, sun=1.0):
    """Daylight on a real street: the HDRI is the light and the view, and its own road is projected on the ground so shadows land on it."""
    s = bpy.context.scene
    w = s.world or bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    nt = w.node_tree
    N, L = nt.nodes.new, nt.links.new
    img = bpy.data.images.load(hdr, check_existing=True)
    co, mp, im = N("ShaderNodeTexCoord"), N("ShaderNodeMapping"), N("ShaderNodeTexEnvironment")
    im.image = img
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(turn))
    L(co.outputs["Generated"], mp.inputs[0]); L(mp.outputs[0], im.inputs[0]); L(im.outputs[0], nt.nodes["Background"].inputs[0])
    nt.nodes["Background"].inputs[1].default_value = strength
    m = principled("straat", (.1, .1, .1), .85)
    nt = m.node_tree
    N, L = nt.nodes.new, nt.links.new
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    g, sb, mp, im, ml = N("ShaderNodeNewGeometry"), N("ShaderNodeVectorMath"), N("ShaderNodeMapping"), N("ShaderNodeTexEnvironment"), N("ShaderNodeVectorMath")
    sb.operation, sb.inputs[1].default_value = "SUBTRACT", (0, 0, 1.7)
    mp.vector_type, mp.inputs["Rotation"].default_value = "POINT", (0, 0, math.radians(turn))
    im.image = img
    ml.operation, ml.inputs["Scale"].default_value = "SCALE", sun
    no = N("ShaderNodeTexNoise"); no.inputs["Scale"].default_value, no.inputs["Detail"].default_value = 90, 4
    bp = N("ShaderNodeBump"); bp.inputs["Distance"].default_value = .004
    L(g.outputs["Position"], sb.inputs[0]); L(sb.outputs[0], mp.inputs[0]); L(mp.outputs[0], im.inputs[0]); L(im.outputs[0], ml.inputs[0]); L(ml.outputs[0], b.inputs["Base Color"])
    L(g.outputs["Position"], no.inputs["Vector"]); L(no.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"])
    ln, mr, tr, mx = N("ShaderNodeVectorMath"), N("ShaderNodeMapRange"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader")      # further away the photo itself takes over
    ln.operation, mr.interpolation_type = "LENGTH", "SMOOTHSTEP"
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 5, 13
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    L(g.outputs["Position"], ln.inputs[0]); L(ln.outputs["Value"], mr.inputs["Value"]); L(mr.outputs[0], mx.inputs[0]); L(b.outputs[0], mx.inputs[1]); L(tr.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=14, fill_type="NGON")
    bpy.context.object.data.materials.append(m)
    maps = [n for t in (w.node_tree, m.node_tree) for n in t.nodes if n.type == "MAPPING"]

    def turned(deg):
        for n in maps:
            n.inputs["Rotation"].default_value = (0, 0, math.radians(turn + deg))
    return turned


def fill(loc, tg, watt, size=.5):
    """Soft photographer's light for inside the cabin."""
    import mathutils
    d = bpy.data.lights.new("vul", "AREA")
    d.size, d.energy = size, watt
    o = bpy.data.objects.new("vul", d)
    o.location = loc
    o.rotation_euler = (mathutils.Vector(tg) - mathutils.Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = o.visible_glossy = False
    bpy.context.collection.objects.link(o)
    return o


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
    s.render.use_persistent_data = True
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
