"""The yard behind the museum gets a steel fence with two chained gates (20-12), for the bolt cutters. After real Dutch
bar fencing (spijlenhek, anthracite, 2.2 m) and photos of chained gates (Wikimedia Commons): the chain goes round both
middle stiles and hangs in a padlock, its ends dangle.

Parts, metres, their own origin: leaf_l / leaf_r (hinge axis on the ground, the leaf runs to +x / -x; y = 0 the middle),
post, panel (0.98 m of fixed fence, from x = 0), chain (middle of the gate, z from the ground; -y is the street side),
chain_floor (the same chain cut, on the ground).

  blender -b --factory-startup -P tools/props/achterhek.py -- [dag,nacht,slot,grond] [--export] [--samples 128]
--export writes unreal/export/achterhek/*.fbx (import: tools/unreal/wereld_achterhek.py)
"""
import argparse
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "render"))
for p in ROOT.glob("tools/**/cycles_gpu.py"):
    sys.path.insert(0, str(p.parent))
from cycles_gpu import use_gpu  # noqa: E402

H, LEAF, OPEN = 2.2, 1.97, 4.2         # height, leaf length, clear width between the posts
AIR = (OPEN - 2 * LEAF) / 2 / 2        # hinge side and middle gap share what is left
COL = dict(coat=((0.028, 0.034, 0.040), 0.48, 0.0), zinc=((0.50, 0.52, 0.54), 0.42, 1.0), brass=((0.62, 0.43, 0.17), 0.34, 1.0),
           steel=((0.72, 0.73, 0.75), 0.2, 1.0), rubber=((0.02, 0.02, 0.02), 0.8, 0.0), white=((0.82, 0.82, 0.80), 0.4, 0.0),
           red=((0.55, 0.02, 0.02), 0.4, 0.0), black=((0.012, 0.012, 0.012), 0.45, 0.0))


def mat(n):
    m = bpy.data.materials.get(n)
    if m:
        return m
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    t, (c, r, k) = m.node_tree, COL[n]
    b = t.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = (*c, 1), r, k
    noise = t.nodes.new("ShaderNodeTexNoise")           # no factory-new surface
    noise.inputs["Scale"].default_value = 35
    ramp = t.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = r - 0.1, r + 0.16
    geo = t.nodes.new("ShaderNodeNewGeometry")
    t.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    t.links.new(noise.outputs[0], ramp.inputs["Value"])
    t.links.new(ramp.outputs[0], b.inputs["Roughness"])
    return m


class Part:
    def __init__(self, name):
        self.name, self.bm, self.mats = name, bmesh.new(), []

    def add(self, tmp, m, M=Matrix(), smooth=True):
        if m not in self.mats:
            self.mats.append(m)
        tmp.transform(M)
        for e in tmp.edges:                             # not me.set_sharp_from_angle: that makes the flat faces smooth again
            e.smooth = e.calc_face_angle(0) < math.radians(50)
        me = bpy.data.meshes.new("t")
        tmp.to_mesh(me)
        tmp.free()
        n = len(self.bm.faces)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        self.bm.faces.ensure_lookup_table()
        for f in self.bm.faces[n:]:
            f.material_index, f.smooth = self.mats.index(m), smooth

    def box(self, lo, hi, m, bevel=0.002, M=Matrix()):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        lo, hi = Vector(lo), Vector(hi)
        for v in t.verts:
            v.co = Vector((lo[i] + (v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3)))
        if bevel:
            bmesh.ops.bevel(t, geom=t.edges[:], offset=bevel, segments=1, affect="EDGES", profile=0.5)
        self.add(t, m, M, False)                        # square tube: its bevels must not shade round

    def cyl(self, at, r, h, m, axis="Z", segs=20, bevel=0.0015):
        t = bmesh.new()
        bmesh.ops.create_cone(t, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h)
        if bevel:
            rim = [e for e in t.edges if any(len(f.verts) > 4 for f in e.link_faces)]
            bmesh.ops.bevel(t, geom=rim, offset=bevel, segments=2, affect="EDGES", profile=0.5)
        R = {"Z": Matrix(), "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
        self.add(t, m, Matrix.Translation(at) @ R)

    def tube(self, pts, r, m, closed, M=Matrix(), segs=8):
        """A round bar along points (chain link, shackle)."""
        t, n = bmesh.new(), len(pts)
        pts = [Vector(p) for p in pts]
        up, rings = None, []
        for i, p in enumerate(pts):
            a, b = pts[(i - 1) % n] if closed or i else p, pts[(i + 1) % n] if closed or i < n - 1 else p
            d = (b - a).normalized()
            if up is None:
                up = d.orthogonal().normalized()
            up = (up - d * up.dot(d)).normalized()
            s = d.cross(up)
            rings.append([t.verts.new(p + r * (math.cos(k * math.tau / segs) * up + math.sin(k * math.tau / segs) * s)) for k in range(segs)])
        for i in range(n if closed else n - 1):
            q, w = rings[i], rings[(i + 1) % n]
            off = min(range(segs), key=lambda o: (q[0].co - w[o].co).length) if i == n - 1 else 0
            for k in range(segs):
                t.faces.new((q[k], q[(k + 1) % segs], w[(k + 1 + off) % segs], w[(k + off) % segs]))
        if not closed:
            t.faces.new(rings[0][::-1])
            t.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(t, faces=t.faces[:])
        self.add(t, m, M)

    def done(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        for m in self.mats:
            me.materials.append(mat(m))
        uv = me.uv_layers.new(name="UV")                # box projection in metres
        for p in me.polygons:
            n = p.normal
            k = max(range(3), key=lambda i: abs(n[i]))
            for li in p.loop_indices:
                c = me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv = [(c.y, c.z), (c.x, c.z), (c.x, c.y)][k]
        o = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def bars(p, x0, x1, z0, z1):
    n = round((x1 - x0) / 0.125)
    for i in range(1, n):
        x = x0 + (x1 - x0) * i / n
        p.box((x - 0.0125, -0.0125, z0), (x + 0.0125, 0.0125, z1), "coat")
        p.box((x - 0.0135, -0.0135, z1), (x + 0.0135, 0.0135, z1 + 0.006), "rubber", 0.001)         # cap on the open tube


def leaf(name, s):
    """s = 1: runs to +x from its hinge, -1 to -x."""
    p = Part(name)

    def box(lo, hi, m, b=0.002):
        p.box((min(s * lo[0], s * hi[0]), lo[1], lo[2]), (max(s * lo[0], s * hi[0]), hi[1], hi[2]), m, b)
    a, e, z0, z1 = AIR, AIR + LEAF, 0.07, H
    for x in (a, e - 0.05):
        box((x, -0.025, z0), (x + 0.05, 0.025, z1), "coat", 0.004)
        box((x + 0.001, -0.024, z1), (x + 0.049, 0.024, z1 + 0.006), "rubber", 0.001)
    for z in (z0, 1.22, z1 - 0.19):
        box((a + 0.05, -0.02, z), (e - 0.05, 0.02, z + 0.04), "coat", 0.003)
    x0, x1 = sorted((s * (a + 0.05), s * (e - 0.05)))
    bars(p, x0, x1, z0 + 0.04, z1 - 0.01)
    for z in (0.35, 1.85):                               # adjustable eye hinges
        p.cyl((0, 0, z), 0.011, 0.11, "zinc")
        p.cyl((0, 0, z), 0.019, 0.034, "zinc")
        p.cyl((s * 0.016, 0, z), 0.008, 0.05, "zinc", "X")
        p.cyl((s * (a + 0.003), 0, z), 0.014, 0.012, "zinc", "X", 6)
    if s > 0:                                            # the standing leaf: a drop bolt into the ground and the stop plate
        x = e - 0.10
        p.cyl((x, -0.04, 0.31), 0.009, 0.60, "zinc")
        p.cyl((x, -0.062, 0.60), 0.008, 0.05, "zinc", "Y")
        for z in (0.12, 0.45):
            box((x - 0.022, -0.054, z), (x + 0.022, -0.022, z + 0.035), "zinc")
        for z in (0.72, 1.28):                           # the chain passes between them
            box((e - 0.004, 0.026, z), (e + 0.03, 0.031, z + 0.22), "coat")
    else:                                                # the sign on the street side
        x, w, h, z = -1.05, 0.40, 0.30, 1.48
        p.box((x - w / 2, -0.018, z), (x + w / 2, -0.015, z + h), "white", 0.001)
        p.box((x - w / 2 + 0.01, -0.0186, z + h - 0.085), (x + w / 2 - 0.01, -0.0179, z + h - 0.01), "red", 0)
        for txt, size, dz, m in (("VERBODEN TOEGANG", 0.036, h - 0.06, "white"), ("Art. 461 Wetboek", 0.034, 0.145, "black"),
                                 ("van Strafrecht", 0.034, 0.100, "black"), ("Leveringen: meld u bij de bewaking", 0.020, 0.035, "black")):
            c = bpy.data.curves.new("t", "FONT")
            c.body, c.size, c.align_x, c.resolution_u = txt, size, "CENTER", 3
            c.font = bpy.data.fonts.get("Arial Bold") or bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf", check_existing=True)
            o = bpy.data.objects.new("t", c)
            bpy.context.scene.collection.objects.link(o)
            t = bmesh.new()
            me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            t.from_mesh(me)
            bpy.data.objects.remove(o)
            p.add(t, m, Matrix.Translation((x, -0.0191, z + dz)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
        for dx in (-0.18, 0.18):                         # its bolts
            for dz in (0.02, h - 0.02):
                p.cyl((x + dx, -0.02, z + dz), 0.005, 0.004, "zinc", "Y", 6, 0)
    return p.done()


def post():
    p = Part("post")
    p.box((-0.05, -0.05, 0), (0.05, 0.05, H + 0.08), "coat", 0.006)
    p.box((-0.054, -0.054, H + 0.08), (0.054, 0.054, H + 0.094), "coat", 0.005)
    p.box((-0.10, -0.10, 0), (0.10, 0.10, 0.012), "coat", 0.002)
    for x in (-0.075, 0.075):
        for y in (-0.075, 0.075):
            p.cyl((x, y, 0.018), 0.010, 0.012, "zinc", "Z", 6)
            p.cyl((x, y, 0.028), 0.006, 0.012, "zinc")
    return p.done()


def panel(w=0.98):
    p = Part("panel")
    for z in (0.07, H - 0.19):
        p.box((0, -0.02, z), (w, 0.02, z + 0.04), "coat", 0.003)
    bars(p, 0, w, 0.11, H - 0.01)
    return p.done()


PITCH, WIRE = 0.0285, 0.0038


def link(p, at, along, roll, cut=False):
    """One oval link: inside length = the pitch, middle at `at`."""
    R, half = 0.0085, PITCH / 2 - 0.0085 + WIRE
    pts = [(half + R * math.cos(a), R * math.sin(a), 0) for a in [math.pi * (i / 10 - 0.5) for i in range(11)]]
    pts += [(-x, -y, 0) for x, y, _ in pts]
    if cut:
        pts = pts[5:] + pts[:2]
    x = Vector(along).normalized()
    y = x.orthogonal().normalized() if abs(x.z) > 0.95 else Vector((0, 0, 1)).cross(x).normalized()
    M = Matrix.Translation(at) @ Matrix((x, y, x.cross(y))).transposed().to_4x4() @ Matrix.Rotation(roll, 4, "X")
    p.tube(pts, WIRE, "zinc", not cut, M)


def chain_along(p, pts, first=0.0, cut_last=False, skew=0.0):
    pts = [Vector(q) for q in pts]
    L = [0.0]
    for a, b in zip(pts, pts[1:]):
        L.append(L[-1] + (b - a).length)

    def pos(s):
        s = min(max(s, 0), L[-1] - 1e-6)
        i = next(k for k in range(len(L) - 1) if L[k + 1] > s)
        return pts[i].lerp(pts[i + 1], (s - L[i]) / (L[i + 1] - L[i]))
    n = int(L[-1] / PITCH)
    for i in range(n + 1):
        s = i * PITCH
        link(p, pos(s), pos(s + PITCH / 2) - pos(s - PITCH / 2), first + skew + (i % 2) * math.pi / 2, cut_last and i == n)
    return pos(n * PITCH)


def padlock(p, M):
    """Body 50 x 22 x 42 mm, brass, its shackle upwards; origin = top middle of the shackle's inside."""
    p.box((-0.025, -0.011, -0.066), (0.025, 0.011, -0.024), "brass", 0.003, M)
    for z in (-0.034, -0.045, -0.056):                   # laminated plates
        p.box((-0.0254, -0.0114, z), (0.0254, 0.0114, z + 0.0012), "steel", 0, M)
    p.box((-0.004, -0.0065, -0.0675), (0.004, 0.0065, -0.0655), "black", 0, M)
    arch = [(-0.0165, 0, -0.028), (-0.0165, 0, -0.012)] + [(-0.0165 * math.cos(a), 0, -0.012 + 0.0165 * math.sin(a)) for a in
                                                         [math.pi * i / 10 for i in range(1, 10)]] + [(0.0165, 0, -0.012), (0.0165, 0, -0.028)]
    p.tube(arch, 0.0042, "steel", False, M, 10)


def loop(z, tilt, rnd, turn=0.0):
    """Once round both middle stiles (12 cm wide, 5 cm deep), sagging to the street side; starts and ends in front."""
    a, b, q = 0.074 + AIR, 0.037, []
    for i in range(41):
        t = -math.pi / 2 + math.tau * i / 40
        x, y = a * math.copysign(abs(math.cos(t)) ** 0.45, math.cos(t)), b * math.copysign(abs(math.sin(t)) ** 0.45, math.sin(t))
        q.append((x, y, z + tilt * x / a + turn * i / 40 - 0.02 * max(0.0, -math.sin(t)) + rnd.uniform(-0.001, 0.001)))
    return q


def chain():
    rnd, p = random.Random(4), Part("chain")
    chain_along(p, loop(1.10, 0.014, rnd, -0.045) + loop(1.055, -0.012, rnd, -0.03)[1:], skew=0.5)
    lock = Vector((0.008, -0.050, 1.035))
    for dx, ln in ((-0.018, 0.20), (0.030, 0.13)):       # the loose ends through the shackle
        chain_along(p, [(dx * 0.4, -0.046, 1.065), (dx * 0.5 + 0.004, -0.052, 1.035), (dx, -0.047, 1.0), (dx * 1.1, -0.044, 1.0 - ln)], skew=0.8)
    padlock(p, Matrix.Translation(lock) @ Euler((math.radians(-7), math.radians(9), math.radians(12))).to_matrix().to_4x4())
    return p.done()


def chain_floor():
    rnd, p = random.Random(9), Part("chain_floor")
    pts = []
    for i in range(60):                                  # it drops in a loose curl
        t = i / 59 * 2.7 * math.pi
        r = 0.16 - 0.035 * t / math.pi + 0.018 * math.sin(3.1 * t)
        pts.append((r * 1.25 * math.cos(t), r * math.sin(t), 0.0105 + 0.005 * (i > 44) + rnd.uniform(0, 0.001)))
    end = chain_along(p, pts, skew=math.pi / 4, cut_last=True)
    padlock(p, Matrix.Translation(Vector((end.x + 0.03, end.y - 0.01, 0.0115))) @ Euler((math.pi / 2, 0.1, 2.2)).to_matrix().to_4x4())
    return p.done()


def scan(name, size, axis):
    """A scanned ground or wall for the pictures only (the game has its own)."""
    d = ROOT / "assets" / "textures" / name
    if not d.exists():
        d = pathlib.Path("D:/RealisticGame/assets/textures") / name
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b, co, mp = t.nodes["Principled BSDF"], t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    mp.inputs["Rotation"].default_value = {"z": (0, 0, 0), "x": (0, -math.pi / 2, -math.pi / 2)}[axis]
    t.links.new(co.outputs["Position"], mp.inputs["Vector"])
    for key, sock in ((("diff", "col", "albedo"), "Base Color"), (("rough",), "Roughness"), (("nor_gl",), "Normal")):
        f = next((q for q in sorted(d.iterdir()) if q.suffix != ".blend" and any(k in q.name.lower() for k in key)), None)
        if f:
            i = t.nodes.new("ShaderNodeTexImage")
            i.image = bpy.data.images.load(str(f))
            t.links.new(mp.outputs[0], i.inputs[0])
            if sock != "Base Color":
                i.image.colorspace_settings.name = "Non-Color"
            if sock == "Normal" and axis == "z":
                n = t.nodes.new("ShaderNodeNormalMap")
                t.links.new(i.outputs[0], n.inputs["Color"])
                t.links.new(n.outputs[0], b.inputs[sock])
            elif sock != "Normal":
                t.links.new(i.outputs[0], b.inputs[sock])
    return m


def plane(lo, hi, m):
    p = Part("set")
    p.box(lo, hi, "coat", 0)
    o = p.done()
    o.data.materials.clear()
    o.data.materials.append(m)
    return o


def light(kind, at, energy, colour, size=0.2, rot=None):
    d = bpy.data.lights.new("l", kind)
    d.energy, d.color = energy, colour
    if kind == "AREA":
        d.size = size
    elif kind != "SUN":
        d.shadow_soft_size = size
    o = bpy.data.objects.new("l", d)
    o.location = at
    o.rotation_euler = rot or (0, 0, 0)
    bpy.context.scene.collection.objects.link(o)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shots", nargs="?", default="dag,nacht,slot,grond")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--samples", type=int, default=128)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    P = dict(leaf_l=leaf("leaf_l", 1), leaf_r=leaf("leaf_r", -1), post=post(), panel=panel(), chain=chain(), chain_floor=chain_floor())
    for n, o in P.items():
        print("DEEL", n, [round(v, 3) for v in o.dimensions], sum(len(f.vertices) - 2 for f in o.data.polygons), "tris")
    if a.export:
        out = ROOT / "unreal" / "export" / "achterhek"
        out.mkdir(parents=True, exist_ok=True)
        for n, o in P.items():
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.export_scene.fbx(filepath=str(out / f"SM_hek_{n}.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE")
    if not a.shots or a.shots == "geen":
        return
    use_gpu(sc, "achterhek")
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = a.samples, True
    sc.view_settings.view_transform = "AgX"
    G = OPEN / 2

    def put(n, x, show=True):
        o = P[n].copy()
        sc.collection.objects.link(o)
        o.location.x = x
        return o
    for o in P.values():
        o.hide_render = True
    inst = [put("leaf_l", -G), put("leaf_r", G), put("post", -G - 0.05), put("post", G + 0.05), put("panel", -G - 1.08), put("panel", G + 0.10)]
    ch, fl = put("chain", 0), put("chain_floor", 0)
    for o in inst + [ch, fl]:
        o.hide_render = False
    fl.location = (0.10, -0.28, 0.0)
    W = G + 1.08                                         # the gap of 6.4 m between the museum and the house
    plane((-9, -9, -0.05), (9, 20, 0), scan("brick_pavement_04", 2.0, "z"))
    plane((-W - 0.5, -9, 0), (-W, 18, 9), scan("red_brick", 2.0, "x"))
    plane((W, -9, 0), (W + 0.5, 18, 9), scan("mixed_brick_wall", 2.0, "x"))
    back = scan("red_brick", 2.0, "x")
    back.node_tree.nodes["Mapping"].inputs["Rotation"].default_value = (-math.pi / 2, 0, 0)
    plane((-9, 18, 0), (9, 18.3, 9), back)
    w = sc.world = bpy.data.worlds.new("w")
    w.use_nodes = True
    t = w.node_tree
    bg, env = t.nodes["Background"], t.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load("D:/RealisticGame/assets/hdri/kloofendal_48d_partly_cloudy_puresky_2k.exr")
    t.links.new(env.outputs[0], bg.inputs[0])
    night = [light("POINT", (-2.4, -4.6, 4.3), 480, (1.0, 0.62, 0.30), 0.12), light("POINT", (1.5, 16, 4.6), 260, (1.0, 0.83, 0.62), 0.15)]
    sun = light("SUN", (0, 0, 9), 3.2, (1.0, 0.93, 0.82), rot=(math.radians(52), 0, math.radians(-24)))
    sun.data.angle = 0.01
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    shots = dict(dag=((-1.9, -5.6, 1.65), (0.15, 0, 1.12), 28, False, False), nacht=((2.0, -5.2, 1.65), (-0.1, 0, 1.12), 28, True, False),
                 slot=((-0.16, -0.62, 1.16), (0.0, -0.02, 1.035), 48, False, False), grond=((-0.55, -1.25, 0.95), (0.08, -0.2, 0.10), 42, False, True))
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    out = ROOT / "renders" / "kraak"
    for n in a.shots.split(","):
        at, to, lens, dark, cut = shots[n]
        cam.location, cam.data.lens = at, lens
        cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        cam.data.dof.use_dof = n in ("slot", "grond")
        cam.data.dof.focus_distance, cam.data.dof.aperture_fstop = (Vector(to) - Vector(at)).length, 8.0
        ch.hide_render, fl.hide_render = cut, not cut
        inst[0].rotation_euler.z, inst[1].rotation_euler.z = (math.radians(62), math.radians(-48)) if cut else (0, 0)
        bg.inputs[1].default_value = 0.006 if dark else 1.0
        for li in night:
            li.hide_render = not dark
        sun.hide_render = dark
        sc.view_settings.exposure = 1.4 if dark else 1.3
        sc.render.filepath = str(out / f"stap56_hek_{n}.jpg")
        bpy.ops.render.render(write_still=True)
        print("KLAAR", sc.render.filepath, flush=True)


main()
