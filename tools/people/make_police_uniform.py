"""Dutch police uniform on the guards' bodies, in Blender, to judge before anything goes to Unreal (Rafi's OK first).

Look: the current operational uniform as seen on Wikimedia Commons photos ("Politie Nederland nieuw uniform", "Politie was
alert tijdens het 1 april feest in Brielle", "Koppel Politie"): near-black navy, a wide fluorescent band with a thin one
above it round chest, back and sleeves, white POLITIE on chest, back, cap and thigh pocket, black duty belt, baseball cap.
No official logo, sleeve shield or vehicle striping: those are registered marks of the police.

Needs unreal/export/mensen (export_people_blender.py).
Run: blender -b --factory-startup -P tools/people/make_police_uniform.py -- <out.jpg> [names,comma] [front|back|both] [samples] [close]
Writes the shirt and trouser colour textures to unreal/export/mensen/politie/.
"""
import json
import math
import pathlib
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
from cycles_gpu import use_gpu  # noqa: E402

SRC = ROOT / "unreal" / "export" / "mensen"
OUT = SRC / "politie"
DATA = json.loads((SRC / "people.json").read_text())
A = sys.argv[sys.argv.index("--") + 1:]
SHOT = A[0]
NAMES = A[1].split(",") if len(A) > 1 else ["Bram", "Daan", "Sem", "Youssef"]
SIDES = {"front": ["front"], "back": ["back"], "side": ["side"]}.get(A[2] if len(A) > 2 else "both", ["front", "back"])
SAMPLES = int(A[3]) if len(A) > 3 else 96
CLOSE = len(A) > 4
SIZE = 4096
NAVY, FLUO, WHITE = (13, 16, 28), (206, 250, 40), (236, 238, 240)      # sRGB
# bands: metres below the shoulder seam, on the sleeve measured along the arm
BANDS = ((0.112, 0.128), (0.143, 0.198))


# ---------------------------------------------------------------- helpers
def lin(c):
    return tuple(((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in c) + (1.0,)


def image(path, data=False):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


def material(name, color=None, tex=None, nrm=None, rough=0.6, metal=0.0, bump=0.0, scale=900, sss=0.0, strength=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    if color:
        b.inputs["Base Color"].default_value = lin(color)
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = tex if isinstance(tex, bpy.types.Image) else image(tex)
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.01, 0.004, 0.002)
    n = None
    if nrm:                                  # Unreal normal maps are DirectX: flip green
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image(nrm, True)
        c = nt.nodes.new("ShaderNodeRGBCurve")
        c.mapping.curves[1].points[0].location, c.mapping.curves[1].points[1].location = (0, 1), (1, 0)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = strength
        nt.links.new(t.outputs[0], c.inputs["Color"])
        nt.links.new(c.outputs[0], nm.inputs["Color"])
        n = nm.outputs[0]
    if bump:                                 # weave
        tc, no, bu = (nt.nodes.new(x) for x in ("ShaderNodeTexCoord", "ShaderNodeTexNoise", "ShaderNodeBump"))
        no.inputs["Scale"].default_value = scale
        bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = bump, 0.0004
        nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
        nt.links.new(no.outputs[0], bu.inputs["Height"])
        if n:
            nt.links.new(n, bu.inputs["Normal"])
        n = bu.outputs[0]
    if n:
        nt.links.new(n, b.inputs["Normal"])
    return m


def mesh(name, verts, faces, mat, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    if uvs is not None:
        lay = me.uv_layers.new()
        for lo in me.loops:
            lay.data[lo.index].uv = uvs[lo.vertex_index]
    me.materials.append(mat)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return o


def box(name, size, at, out, mat, bevel=0.004, tilt=0.0):
    """A box of (width, depth, height) whose back lies on `at`, facing the horizontal direction `out`."""
    w, d, h = size
    v = [(x * w / 2, -y * d, z * h / 2) for x in (-1, 1) for y in (0, 1) for z in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh(name, v, f, mat)
    o.rotation_euler = (0, tilt, math.atan2(out.y, out.x) + math.pi / 2)
    o.location = at
    b = o.modifiers.new("b", "BEVEL")
    b.width, b.segments = min(bevel, min(size) * 0.45), 3
    return o


# ---------------------------------------------------------------- letters as masks (drawn once, sampled by position)
def letters(txt):
    """Coverage mask (rows from the bottom) of bold capitals, rasterised from the font outlines by Blender itself."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.font = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf", check_existing=True)
    cu.body, cu.size, cu.space_character = txt, 1.0, 1.18
    o = bpy.data.objects.new("t", cu)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = o.to_mesh()
    v = np.array([tuple(x.co)[:2] for x in me.vertices])
    me.calc_loop_triangles()
    tri = np.array([t.vertices for t in me.loop_triangles])
    lo, hi = v.min(0), v.max(0)
    H = 256
    W = int(H * (hi[0] - lo[0]) / (hi[1] - lo[1]))
    p = (v - lo) / (hi - lo) * (W - 1, H - 1)
    m = np.zeros((H, W), bool)
    for t in tri:
        raster(p[t], W, H, lambda ys, xs, w: m.__setitem__((ys, xs), True))
    o.to_mesh_clear()
    bpy.data.objects.remove(o)
    return m


def raster(p, W, H, put):
    x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int), (W - 1, H - 1))
    if x1 < x0 or y1 < y0:
        return
    X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    (ax, ay), (bx, by), (cx, cy) = p
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-9:
        return
    a = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
    b = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
    c = 1 - a - b
    k = (a > -0.02) & (b > -0.02) & (c > -0.02)
    if k.any():
        put(Y[k], X[k], np.stack((a[k], b[k], c[k]), 1))


def bake(o):
    """Per texel of the first UV map: position, normal and UV island of object o (one island per cut pattern piece)."""
    me = o.data
    me.calc_loop_triangles()
    P = np.array([tuple(o.matrix_world @ v.co) for v in me.vertices])
    uv = np.array([tuple(x.uv) for x in me.uv_layers[0].data])
    T = np.array([t.vertices for t in me.loop_triangles])
    L = np.array([t.loops for t in me.loop_triangles])
    N = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    _, key = np.unique(np.round(np.hstack((uv[L].reshape(-1, 2), P[T].reshape(-1, 3))), 4), axis=0, return_inverse=True)
    key = key.reshape(-1, 3)
    par = np.arange(key.max() + 1)

    def root(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for a, b, c in key:
        ra = root(a)
        par[root(b)] = ra
        par[root(c)] = ra
    isl = np.array([root(k[0]) for k in key])
    pos, nor = np.zeros((SIZE, SIZE, 3), np.float32), np.zeros((SIZE, SIZE, 3), np.float32)
    iid = np.full((SIZE, SIZE), -1, np.int32)
    for i in range(len(T)):
        def put(ys, xs, w, i=i):
            pos[ys, xs], nor[ys, xs], iid[ys, xs] = w @ P[T[i]], N[i], isl[i]
        raster(uv[L[i]] * SIZE - 0.5, SIZE, SIZE, put)
    parts = {k: P[T[isl == k]].reshape(-1, 3) for k in np.unique(isl)}
    return pos, nor, iid, parts


def stamp(img, where, u, v, mask, color):
    """Paint mask where `where`, with u, v in 0..1 over the mask."""
    H, W = mask.shape
    k = where & (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    hit = np.zeros(k.shape, bool)
    hit[k] = mask[(v[k] * H).astype(int), (u[k] * W).astype(int)]
    img[hit] = color


def save_tex(img, iid, path):
    """Grow the colours past the UV edges (no seams) and write the PNG."""
    have = iid >= 0
    for _ in range(12):
        for ax, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            h2, i2 = np.roll(have, s, ax), np.roll(img, s, ax)
            k = h2 & ~have
            img[k] = i2[k]
            have = have | k
    im = bpy.data.images.new(path.stem, SIZE, SIZE)
    im.pixels.foreach_set(np.dstack((img / 255.0, np.ones(img.shape[:2]))).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = str(path), "PNG"
    im.save()
    return im


# ---------------------------------------------------------------- the textures
def shirt_texture(o, word, name, sho):
    pos, nor, iid, parts = bake(o)
    img = np.empty((SIZE, SIZE, 3), np.float32)
    img[:] = NAVY
    s = sho - pos[..., 2]                          # distance below the shoulder
    torso = np.zeros(iid.shape, bool)
    for k, p in parts.items():
        here = iid == k
        if np.abs(p[:, 0]).max() < 0.36:
            torso |= here
            continue
        side = np.sign(p[:, 0].mean())                  # a sleeve: measure along the arm
        far = p[np.abs(p[:, 0]) > np.abs(p[:, 0]).max() - 0.04].mean(0)
        sh = np.array((side * 0.185, p[:, 1].mean(), sho - 0.02))
        ax = (far - sh) / np.linalg.norm(far - sh)
        s[here] = (pos[here] - sh) @ ax + 0.02
    for a, b in BANDS:
        img[(s > a) & (s < b) & (iid >= 0)] = FLUO
    x, z = pos[..., 0], pos[..., 2]
    r = word.shape[1] / word.shape[0]
    h = 0.013                                           # chest, on the wearer's left (+x), just above the thin band
    stamp(img, torso & (nor[..., 1] < -0.2), (x - 0.030) / (h * r), (z - (sho - BANDS[0][0] + 0.010)) / h, word, WHITE)
    h = 0.046                                           # back, seen from behind: x runs the other way
    stamp(img, torso & (nor[..., 1] > 0.1), 0.5 - x / (h * r), (z - (sho - BANDS[1][1] - 0.075)) / h, word, WHITE)
    return save_tex(img, iid, OUT / f"T_PoliceShirt_{name}_BaseColor.png")


def trouser_texture(o, word, name, waist):
    pos, nor, iid, _ = bake(o)
    img = np.empty((SIZE, SIZE, 3), np.float32)
    img[:] = NAVY
    h = 0.013
    r = word.shape[1] / word.shape[0]
    y, z = pos[..., 1], pos[..., 2]
    for side in (-1, 1):                                # outside of both thighs, on the pocket flap, readable from the side
        stamp(img, (pos[..., 0] * side > 0.1) & (nor[..., 0] * side > 0.5), 0.5 + side * (y + 0.05) / (h * r), (z - (waist - 0.462)) / h, word, WHITE)
    return save_tex(img, iid, OUT / f"T_PoliceTrousers_{name}_BaseColor.png")


# ---------------------------------------------------------------- the gear
def tree(objs):
    v, f = [], []
    for o in objs:
        b = len(v)
        v += [o.matrix_world @ x.co for x in o.data.vertices]
        f += [[i + b for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(v, f)


def outline(bvh, zs, n=96, c=(0.0, -0.02), smooth=3):
    """Outer radius per angle round the vertical axis through c, the largest over the heights zs."""
    r = []
    for i in range(n):
        a = 2 * math.pi * i / n
        d = Vector((math.cos(a), math.sin(a), 0))
        best = 0.0
        for z in zs:
            h = bvh.ray_cast(Vector((c[0], c[1], z)) + d * 0.32, -d, 0.32)
            if h[0]:
                best = max(best, 0.32 - h[3])
        r.append(best)
    r = np.array(r)
    for _ in range(smooth):
        r = np.maximum(r, (np.roll(r, 1) + r + np.roll(r, -1)) / 3)
    return r


def belt(bvh, mats, waist):
    """Duty belt on the waistband, with what hangs on it. Wearer's right = -x."""
    n, c = 96, (0.0, -0.02)
    r = outline(bvh, np.linspace(waist - 0.02, waist + 0.02, 5), n, c) + 0.003
    v, f = [], []
    prof = ((0, -0.024), (0.005, -0.025), (0.005, 0.025), (0, 0.024))
    for i in range(n):
        a = 2 * math.pi * i / n
        for dr, dz in prof:
            v.append((c[0] + math.cos(a) * (r[i] + dr), c[1] + math.sin(a) * (r[i] + dr), waist + dz))
        f += [(i * 4 + k, ((i + 1) % n) * 4 + k, ((i + 1) % n) * 4 + (k + 1) % 4, i * 4 + (k + 1) % 4) for k in range(4)]
    mesh("belt", v, f, mats["nylon"])

    def at(deg, dz=0.0, off=0.005):
        a = math.radians(deg)
        d = Vector((math.cos(a), math.sin(a), 0))
        return Vector((c[0], c[1], waist + dz)) + d * (float(np.interp(deg % 360, np.arange(n + 1) * 360 / n, np.append(r, r[0]))) + off), d

    p, d = at(270)
    box("buckle", (0.058, 0.010, 0.046), p, d, mats["plastic"], 0.006)
    # holster on the right hip with the grip of the pistol standing out
    p, d = at(186, -0.075)
    box("holster", (0.062, 0.040, 0.170), p, d, mats["leather"], 0.016)
    p, d = at(186, 0.022, 0.012)
    box("holster_hood", (0.052, 0.030, 0.040), p, d, mats["leather"], 0.010)
    p, d = at(179, 0.048, 0.014)
    box("grip", (0.040, 0.024, 0.082), p, d, mats["plastic"], 0.007, tilt=0.30)
    for deg, size, dz, mat in ((222, (0.045, 0.034, 0.085), -0.012, "leather"), (241, (0.034, 0.030, 0.095), -0.015, "nylon"),
                               (306, (0.070, 0.028, 0.080), -0.014, "leather"), (322, (0.030, 0.028, 0.075), -0.010, "leather"),
                               (60, (0.090, 0.040, 0.090), -0.012, "nylon"), (118, (0.070, 0.034, 0.085), -0.012, "nylon")):
        p, d = at(deg, dz)
        box(f"pouch{deg}", size, p, d, mats[mat], 0.009)
        p, d = at(deg, dz + size[2] * 0.22, 0.005 + size[1])
        box(f"flap{deg}", (size[0] * 1.02, 0.004, size[2] * 0.5), p, d, mats[mat], 0.002)
    # portable radio on the left hip, with its aerial
    p, d = at(352, 0.005)
    box("radio", (0.054, 0.036, 0.125), p, d, mats["plastic"], 0.006)
    top = p + d * 0.018 + Vector((0.0, 0.015, 0.062))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.0045, depth=0.075, location=top + Vector((0, 0, 0.037)))
    bpy.context.object.data.materials.append(mats["plastic"])
    p2, d2 = at(352, 0.030, 0.005 + 0.036)
    box("display", (0.036, 0.0015, 0.024), p2, d2, mats["screen"], 0.0004)
    return top


def speaker_mic(bvh, mats, start, sho):
    """Speaker microphone clipped high on the left chest, its curly lead down to the radio."""
    h = bvh.ray_cast(Vector((0.140, -0.5, sho - 0.042)), Vector((0, 1, 0)), 1.0)
    at, out = h[0], Vector((h[1].x * 0.4, h[1].y, 0)).normalized()
    box("mic", (0.050, 0.030, 0.072), at - out * 0.002, out, mats["plastic"], 0.008)
    for k in range(4):
        box(f"grille{k}", (0.030, 0.0012, 0.0024), at + out * 0.0285 + Vector((0, 0, 0.018 - k * 0.006)), out, mats["leather"], 0.0003)
    a, b = at + out * 0.016 + Vector((0, 0, -0.036)), start + Vector((0.012, 0, 0))
    pts, turns, n = [], 34, 34 * 10
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t)
        hit = bvh.ray_cast(Vector((p.x * 1.0, p.y - 0.4, p.z)), Vector((0, 1, 0)), 1.0)
        side = max(0.0, t - 0.75) / 0.25                     # the last bit swings round to the hip
        if hit[0]:
            p.y = (hit[0].y - 0.010) * (1 - side) + p.y * side
        p.x += 0.02 * math.sin(math.pi * t)
        w = 2 * math.pi * turns * t
        amp = 0.0048 * min(1, t * 12, (1 - t) * 12)
        pts.append(p + Vector((math.cos(w) * amp, math.sin(w) * amp, 0)))
    cu = bpy.data.curves.new("lead", "CURVE")
    cu.dimensions, cu.bevel_depth = "3D", 0.0014
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts):
        q.co = (*p, 1)
    cu.materials.append(mats["plastic"])
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("lead", cu))


def epaulettes(bvh, mats, sho):
    """Plain navy slides with four gold bars on both shoulders."""
    for side in (-1, 1):
        for k, (x, w, mat, up) in enumerate([(0.128, 0.085, "cloth", 0.0)] + [(0.142 + i * 0.008, 0.0042, "gold", 0.0012) for i in range(4)]):
            v, f, nx, ny = [], [], 6, 6
            dw = 0.044 if k == 0 else 0.036
            for i in range(nx + 1):
                for j in range(ny + 1):
                    px, py = side * (x - w / 2 + w * i / nx), -0.012 + dw * (j / ny - 0.5)
                    h = bvh.ray_cast(Vector((px, py, 2.0)), Vector((0, 0, -1)), 1.0)
                    v.append((px, py, (h[0].z if h[0] else sho) + 0.0035 + up))
            f = [(i * (ny + 1) + j, (i + 1) * (ny + 1) + j, (i + 1) * (ny + 1) + j + 1, i * (ny + 1) + j + 1) for i in range(nx) for j in range(ny)]
            o = mesh(f"epaulette{side}{k}", v, f, mats[mat])
            s = o.modifiers.new("s", "SOLIDIFY")
            s.thickness = 0.003 if k == 0 else 0.001


def cap(face, mats, word_mat, word_ratio):
    """Baseball cap over the head: crown from the head's own outline, curved peak, POLITIE on the front."""
    bvh = tree([face])
    V = np.array([tuple(face.matrix_world @ v.co) for v in face.data.vertices])
    top = V[:, 2].max()
    hd = V[V[:, 2] > top - 0.10]
    c = ((hd[:, 0].min() + hd[:, 0].max()) / 2, (hd[:, 1].min() + hd[:, 1].max()) / 2)
    n, z0 = 96, top - 0.090                                   # the rim: low on the brow, a little lower at the back
    ang = np.arange(n) * 2 * math.pi / n

    def rim(a):
        return z0 - 0.012 * np.sin(a)

    r = np.maximum(outline(bvh, np.linspace(z0 - 0.01, z0 + 0.035, 6), n, c, 6), 0.07) + 0.009
    crown = top + 0.014
    v, f = [], []
    rings = 14
    for k in range(rings + 1):
        t = k / rings
        q = math.cos(t * math.pi / 2) ** 0.66 if k < rings else 0.0
        for i in range(n):
            zz = rim(ang[i]) + (crown - rim(ang[i])) * math.sin(t * math.pi / 2) ** 0.92
            v.append((c[0] + math.cos(ang[i]) * r[i] * q, c[1] + math.sin(ang[i]) * r[i] * q, zz))
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(rings) for i in range(n)]
    o = mesh("cap", v, f, mats["cloth"])
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(o.data)
    bm.free()
    s = o.modifiers.new("s", "SOLIDIFY")
    s.thickness, s.offset = 0.003, -1
    # six panel seams and the button
    for a in range(6):
        i = int(round((a / 6 + 1 / 12) * n)) % n
        cu = bpy.data.curves.new("seam", "CURVE")
        cu.dimensions, cu.bevel_depth = "3D", 0.0011
        sp = cu.splines.new("POLY")
        sp.points.add(rings)
        for k in range(rings + 1):
            sp.points[k].co = (*v[k * n + i], 1)
        cu.materials.append(mats["cloth"])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("seam", cu))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.007, location=(c[0], c[1], crown))
    bpy.context.object.scale.z = 0.5
    bpy.context.object.data.materials.append(mats["cloth"])
    # peak: from the rim outwards over the brow, bent down at the sides
    span, nu, nv = math.radians(62), 28, 10
    pv = []
    for i in range(nu + 1):
        u = i / nu * 2 - 1
        a = -math.pi / 2 + u * span
        rr = float(np.interp(a % (2 * math.pi), np.append(ang, 2 * math.pi), np.append(r, r[0])))
        base = Vector((c[0] + math.cos(a) * (rr - 0.002), c[1] + math.sin(a) * (rr - 0.002), float(rim(a)) + 0.004))
        reach = 0.078 * (1 - abs(u) ** 2.6)
        for j in range(nv + 1):
            t = j / nv
            pv.append(base + Vector((math.cos(a) * 0.25 * reach * t, -reach * t, -0.012 * t - 0.020 * u * u * t - 0.004 * t * t)))
    pf = [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)]
    o = mesh("peak", pv, pf, mats["cloth"])
    o.modifiers.new("s", "SOLIDIFY").thickness = 0.0035
    # the word on the front panel: a strip that follows the crown
    h, w, nu = 0.014, 0.014 * word_ratio, 24
    sv, uv = [], []
    for i in range(nu + 1):
        for j in range(5):
            x = c[0] + (i / nu - 0.5) * w
            z = rim(-math.pi / 2) + 0.030 + h * j / 4
            hit = tree_cap(v, f).ray_cast(Vector((x, c[1] - 0.4, z)), Vector((0, 1, 0)), 1.0)
            sv.append(hit[0] + Vector((0, -0.0012, 0)))
            uv.append((i / nu, j / 4))
    mesh("cap_word", sv, [(i * 5 + j, (i + 1) * 5 + j, (i + 1) * 5 + j + 1, i * 5 + j + 1) for i in range(nu) for j in range(4)], word_mat, uvs=uv)


_cap = {}


def tree_cap(v, f):
    if id(v) not in _cap:
        _cap[id(v)] = BVHTree.FromPolygons([Vector(x) for x in v], f)
    return _cap[id(v)]


# ---------------------------------------------------------------- people
def eye(name, n, s):
    """Baked sclera with the baked iris over its middle."""
    m = material(f"eye{s}_{name}", tex=SRC / n / "textures" / f"T_EyeSclera{s}_BC.png", rough=0.08)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    base = b.inputs["Base Color"].links[0].from_node
    uv, sub, ln, mp, iris, mix, rmp = (nt.nodes.new(x) for x in ("ShaderNodeTexCoord", "ShaderNodeVectorMath", "ShaderNodeVectorMath", "ShaderNodeMapping",
                                                                 "ShaderNodeTexImage", "ShaderNodeMix", "ShaderNodeMapRange"))
    sub.operation, ln.operation = "SUBTRACT", "LENGTH"
    sub.inputs[1].default_value = (0.5, 0.5, 0)
    k = 0.155                                                 # iris radius in the eye's UV map
    mp.inputs["Scale"].default_value = (0.5 / k, 0.5 / k, 1)
    mp.inputs["Location"].default_value = (0.5, 0.5, 0)
    iris.image = image(SRC / n / "textures" / f"T_EyeIris{s}_BC.png")
    rmp.inputs["From Min"].default_value, rmp.inputs["From Max"].default_value = k * 0.93, k
    rmp.inputs["To Min"].default_value, rmp.inputs["To Max"].default_value = 1, 0
    mix.data_type = "RGBA"
    li = nt.links.new
    li(uv.outputs["UV"], sub.inputs[0])
    li(sub.outputs[0], ln.inputs[0])
    li(sub.outputs[0], mp.inputs[0])
    li(mp.outputs[0], iris.inputs[0])
    li(ln.outputs["Value"], rmp.inputs["Value"])
    li(rmp.outputs[0], mix.inputs[0])
    li(base.outputs[0], mix.inputs[6])
    li(iris.outputs[0], mix.inputs[7])
    li(mix.outputs[2], b.inputs["Base Color"])
    return m


def cut(o, gone):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if gone(o.matrix_world @ f.calc_center_median())], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


def hair(face, skin):
    """Grooms do not come along in the export: short hair below the cap, as colour on the scalp."""
    me = face.data
    P = np.array([tuple(face.matrix_world @ v.co) for v in me.vertices])
    top = P[:, 2].max()

    def ramp(x, a, b):
        return np.clip((x - a) / (b - a), 0, 1)
    k = ramp(P[:, 1], -0.052, -0.036) * ramp(P[:, 2], top - 0.182, top - 0.145)
    back = ramp(P[:, 1], 0.0, 0.02)
    k *= np.maximum(back, ramp(P[:, 2], top - 0.125, top - 0.112))            # in front of the ear only sideburns
    ear = (np.abs(P[:, 0]) > 0.0765) & (P[:, 2] < top - 0.085) & (P[:, 1] < 0.02)
    k[ear] = 0
    if sys.argv[-1] == "export":                               # for Unreal: the same short hair as a shell over the scalp
        fs = [list(p.vertices) for p in me.polygons if p.material_index == 0 and k[list(p.vertices)].max() > 0.02]
        ids = sorted({i for f in fs for i in f})
        new = {i: j for j, i in enumerate(ids)}
        N = face.matrix_world.to_3x3().normalized()
        mesh("haar", [face.matrix_world @ me.vertices[i].co + (N @ me.vertices[i].normal).normalized() * 0.0015 for i in ids],
             [[new[i] for i in f] for f in fs], material("haar", (30, 22, 18), rough=0.7), uvs=[(float(k[i]), 0.5) for i in ids])
    at = me.attributes.new("hair", "FLOAT", "POINT")
    at.data.foreach_set("value", k.astype(np.float32))
    nt = skin.node_tree
    b = nt.nodes["Principled BSDF"]
    src = b.inputs["Base Color"].links[0].from_socket
    a, no, mul, mix = (nt.nodes.new(x) for x in ("ShaderNodeAttribute", "ShaderNodeTexNoise", "ShaderNodeMath", "ShaderNodeMix"))
    a.attribute_name, mul.operation, mix.data_type = "hair", "MULTIPLY", "RGBA"
    no.inputs["Scale"].default_value = 9.0                                    # object space is in cm
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.72, 1.0
    nt.links.new(no.outputs[0], mr.inputs["Value"])
    nt.links.new(a.outputs["Fac"], mul.inputs[0])
    nt.links.new(mr.outputs[0], mul.inputs[1])
    nt.links.new(mul.outputs[0], mix.inputs[0])
    nt.links.new(src, mix.inputs[6])
    mix.inputs[7].default_value = lin((30, 22, 18))
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])


def person(name, mats, shared):
    n = f"{name}_Bewaker"
    tx, ged = SRC / n / "textures", SRC / "gedeeld" / "textures"
    before, parts = set(bpy.data.objects), {}
    for k in DATA["people"][n]:
        b = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(SRC / n / f"{k}.fbx"))
        o = next(x for x in bpy.data.objects if x not in b and x.type == "MESH")
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        parts["boots" if k.endswith("Outfits") else "trousers" if k.endswith("_2") else "shirt" if k.endswith("_3") else "face" if "Face" in k else "body"] = o
    bpy.context.view_layer.update()
    face, shirt, trousers = parts["face"], parts["shirt"], parts["trousers"]
    sho = max((shirt.matrix_world @ v.co).z for v in shirt.data.vertices) - 0.099      # shoulder seam, below the collar's top
    zt = max((trousers.matrix_world @ v.co).z for v in trousers.data.vertices)
    cloth = dict(shirt=material(f"shirt_{name}", tex=shirt_texture(shirt, shared["word"], name, sho), rough=0.78, bump=0.35),
                 trousers=material(f"trousers_{name}", tex=trouser_texture(trousers, shared["word"], name, zt), nrm=ged / "btm_cargopants_nrm_N.png", rough=0.8, bump=0.3),
                 boots=material(f"boots_{name}", (14, 14, 15), nrm=ged / "shs_boots_N.png", rough=0.42))
    for k in ("shirt", "trousers", "boots"):
        parts[k].data.materials.clear()
        parts[k].data.materials.append(cloth[k])
    skin = material(f"skin_{name}", tex=next(p for p in (tx / f"T_Head_LOD{k}_BC_VT.png" for k in (3, 1)) if p.exists()), nrm=tx / "T_Head_LOD1_N_VT.png", rough=0.48, sss=0.12)
    hands = material(f"hands_{name}", tex=tx / "T_Body_BC_VT.png", nrm=tx / "T_Body_N_VT.png", rough=0.5, sss=0.12)
    parts["body"].data.materials[0] = hands
    for lo in parts["body"].data.uv_layers[0].data:            # UDIM 1002
        lo.uv.x -= 1.0
    hide = bpy.data.materials.get("hide") or bpy.data.materials.new("hide")
    hide.use_nodes = True
    if "Transparent BSDF" not in hide.node_tree.nodes:
        t = hide.node_tree.nodes.new("ShaderNodeBsdfTransparent")
        hide.node_tree.links.new(t.outputs[0], hide.node_tree.nodes["Material Output"].inputs[0])
    teeth = material(f"teeth_{name}", tex=tx / "T_Teeth_BC.png", rough=0.2)
    new = [skin, teeth, hide, eye(name, n, "L"), eye(name, n, "R"), hide, hide, hide, hide]
    for i, m in enumerate(new):
        face.data.materials[i] = m
    cut(shirt, lambda c: c.z < zt - 0.035 and abs(c.x) < 0.25)                    # tucked in: nothing hangs below the belt
    cut(face, lambda c: c.z < sho + 0.065 and c.y > -0.02)          # the neck under the collar pokes through the cloth
    hair(face, skin)
    top = belt(tree([shirt, trousers]), mats, zt - 0.030)
    speaker_mic(tree([shirt]), mats, top, sho)
    epaulettes(tree([shirt]), mats, sho)
    cap(face, mats, shared["word_mat"], shared["word"].shape[1] / shared["word"].shape[0])
    col = bpy.data.collections.new(name)
    col["onder"] = round((zt - 0.035) * 100, 1)                                  # cm, for Unreal: the shirt ends here
    for o in set(bpy.data.objects) - before:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        if o.type in ("MESH", "CURVE"):
            col.objects.link(o)
    print("POLITIE", name, "broekband", round(zt, 3), "onderdelen", len(col.objects))
    return col


GROUPS = dict(Haar=("haar",), Pet=("cap", "seam", "peak", "Sphere"), Mic=("mic", "grille", "lead"), SchouderR=("epaulette-1",), SchouderL=("epaulette1",))


def export_gear(col):
    """The loose pieces for Unreal (tools/people/import_police.py), one FBX per bone they hang on, in the man's own
    reference pose: SM_<name>_Pet, _Mic, _SchouderL/R and _Koppel (all the rest: the belt with what hangs on it)."""
    sets = {}
    for o in list(col.objects):
        if o.parent or o.find_armature() or any(m and m.name.split("_")[0] in ("shirt", "trousers", "boots", "skin", "hands") for m in o.data.materials):
            continue
        g = next((k for k, pre in GROUPS.items() if o.name.startswith(pre)), "Koppel")
        sets.setdefault(g, []).append(o)
    dg = bpy.context.evaluated_depsgraph_get()
    for g, obs in sets.items():
        done = []
        for o in obs:
            if o.type == "CURVE":
                o.data.bevel_resolution = 1
        bpy.context.scene.collection.children.get(col.name) or bpy.context.scene.collection.children.link(col)
        dg = bpy.context.evaluated_depsgraph_get()
        for o in obs:
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
            me.transform(o.matrix_world)
            if not me.uv_layers:
                me.uv_layers.new(name="UVMap")
            me.uv_layers[0].name = "UVMap"
            n = bpy.data.objects.new("x", me)
            bpy.context.scene.collection.objects.link(n)
            done.append(n)
        bpy.ops.object.select_all(action="DESELECT")
        for n in done:
            n.select_set(True)
        bpy.context.view_layer.objects.active = done[0]
        bpy.ops.object.join()
        one = bpy.context.view_layer.objects.active
        one.name = f"SM_{col.name}_{g}"
        bpy.ops.object.material_slot_remove_unused()
        bpy.ops.export_scene.fbx(filepath=str(OUT / f"SM_{col.name}_{g}.fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="FACE")
        print("POLITIE export", one.name, len(obs), "delen", len(one.data.polygons), "vlakken", [m.name for m in one.data.materials],
              [round(v, 3) for v in one.bound_box[0]], [round(v, 3) for v in one.bound_box[6]])
        bpy.data.objects.remove(one)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    use_gpu(sc, "politie")
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = SAMPLES, True
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    word = letters("POLITIE")
    wm = bpy.data.images.new("word", word.shape[1], word.shape[0], alpha=True)
    wm.pixels.foreach_set(np.dstack((*[np.full(word.shape, c / 255) for c in WHITE], word)).astype(np.float32).ravel())
    wm.pack()
    word_mat = material("word", tex=wm, rough=0.6)
    nt = word_mat.node_tree
    nt.links.new(next(x for x in nt.nodes if x.type == "TEX_IMAGE").outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
    mats = dict(cloth=material("cloth", NAVY, rough=0.82, bump=0.4), leather=material("leather", (13, 13, 14), rough=0.36, bump=0.15, scale=350),
                nylon=material("nylon", (15, 15, 17), rough=0.75, bump=0.5), plastic=material("plastic", (17, 17, 18), rough=0.45),
                screen=material("screen", (60, 74, 66), rough=0.15), gold=material("gold", (214, 170, 60), rough=0.5))
    shared = dict(word=word, word_mat=word_mat)
    cols = [person(x, mats, shared) for x in NAMES]
    if sys.argv[-1] == "export":
        wm.filepath_raw, wm.file_format = str(OUT / "T_PoliceWord.png"), "PNG"
        wm.save()
        (OUT / "politie.json").write_text(json.dumps({c.name: c["onder"] for c in cols}))
        for c in cols:
            export_gear(c)
        return
    gap = 1.16
    w = len(NAMES) * gap
    for i, c in enumerate(cols):
        for k, side in enumerate(SIDES):
            e = bpy.data.objects.new(f"{c.name}_{side}", None)
            e.instance_type, e.instance_collection = "COLLECTION", c
            e.location = ((i - (len(cols) - 1) / 2) * gap, k * 40.0, 0)
            e.rotation_euler = (0, 0, dict(front=0, back=math.pi, side=1.15)[side])
            sc.collection.objects.link(e)
    wall = material("wall", (150, 152, 155), rough=0.9)
    for k in range(len(SIDES)):
        y = k * 40.0
        mesh("bg", [(-9, y - 8, 0), (9, y - 8, 0), (9, y + 1.6, 0), (-9, y + 1.6, 0), (9, y + 2.4, 0.8), (-9, y + 2.4, 0.8), (9, y + 2.4, 6), (-9, y + 2.4, 6)],
             [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7)], wall)
        for loc, size, pw in (((-3.2, -4.0, 3.6), 2.4, 330), ((3.6, -3.2, 2.2), 2.4, 230), ((0, 1.4, 4.2), 3.0, 120)):
            li = bpy.data.lights.new("l", "AREA")
            li.size, li.energy = size, pw
            o = bpy.data.objects.new("l", li)
            o.location = (loc[0], y + loc[1], loc[2])
            o.rotation_euler = (Vector((0, y, 1.1)) - o.location).to_track_quat("-Z", "Y").to_euler()
            sc.collection.objects.link(o)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.52, 0.55, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.ortho_scale = "PERSP", 1
    cam.data.lens = 85
    height = 0.80 if CLOSE else 2.02
    sc.render.resolution_y = 1100
    sc.render.resolution_x = int(1100 * (w) / height)
    sc.render.image_settings.file_format = "PNG"
    vfov = 2 * math.atan(36 / 85 / 2 * sc.render.resolution_y / max(sc.render.resolution_x, sc.render.resolution_y))
    files = []
    for k, side in enumerate(SIDES):
        mid = 1.43 if CLOSE else 0.93
        cam.location = (0, k * 40.0 - height / 2 / math.tan(vfov / 2), mid)
        cam.rotation_euler = (math.pi / 2, 0, 0)
        sc.render.filepath = str(pathlib.Path(bpy.app.tempdir) / f"pol_{side}.png")
        bpy.ops.render.render(write_still=True)
        files.append(sc.render.filepath)
    ims = []
    for p in files:                                            # rows below each other
        im = bpy.data.images.load(p)
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        ims.append(a.reshape(im.size[1], im.size[0], 4))
    a = np.vstack(ims[::-1])
    im = bpy.data.images.new("out", a.shape[1], a.shape[0])
    im.pixels.foreach_set(a.ravel())
    sc.render.image_settings.file_format, sc.render.image_settings.quality = "JPEG", 90
    im.filepath_raw, im.file_format = SHOT, "JPEG"
    im.save()
    print("POLITIE klaar", SHOT, a.shape)


if __name__ == "__main__":
    main()
