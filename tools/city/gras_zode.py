"""Grass v2 (07-12, Rafi: "het gras is echt nog lelijk", look at RDR2 / Bodycam): opaque geometric blade patches for
Nanite, placed by PCG on a dense jittered grid so the ground texture is hidden near the camera.

Two kinds, three seed variants each, a PATCH x PATCH m square with blades centred in it (they overhang a little):
  gazon  mown city lawn: short, dense, even, blunt tips
  weide  pasture / verge: taller and rougher, pointed tips, some seed stalks
Per vertex colour (linear, read by M_GrasBlad): R = height along the blade (0 base .. 1 tip), G = random per blade
(hue / value), B = dry per blade (0 green .. 1 straw), A = 1 for clover / weed leaves. UV0 = (G, R) as a fallback.
gazon variants 3-4 carry white clover, 5 a weed rosette (polder_pcg gives them a small weight).

Run: blender -b --factory-startup --python tools/city/gras_zode.py   -> unreal/export/gras/SM_Gras_<kind>_<v>.fbx
"""
import math
import pathlib
import random

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "unreal" / "export" / "gras"
PATCH = 0.6
KINDS = dict(
    # blades per patch, height (min, mode, max) m, base width m, tip width fraction, lean deg max, segments, stalks share
    gazon=dict(n=1150, h=(0.03, 0.048, 0.07), w=(0.003, 0.0045), tip=0.6, lean=30, seg=3, stalk=0.0),   # v3: read 15 cm
    # pasture in tussocks (v2 test 07-12: an even sward read as a carpet): blades around TUFT centres, each tussock its
    # own height, the open ground between them shorter
    weide=dict(n=520, h=(0.07, 0.2, 0.42), w=(0.004, 0.0075), tip=0.0, lean=45, seg=4, stalk=0.04, tufts=9),
)


def blade(rng, k, verts, faces, cols):
    lo, mode, hi = k["h"]
    tufts = k.get("_tufts")
    if tufts and rng.random() < 0.75:                  # in a tussock: near its centre, its height +-20 %
        tx, ty, th = rng.choice(tufts)
        x, y = tx + rng.gauss(0, 0.05), ty + rng.gauss(0, 0.05)
        h = th * rng.uniform(0.8, 1.2)
    else:
        x, y = rng.uniform(-PATCH / 2, PATCH / 2), rng.uniform(-PATCH / 2, PATCH / 2)
        h = rng.triangular(lo, hi, mode) * (0.6 if tufts else 1.0)
    w = rng.uniform(*k["w"])
    seg, tipw = k["seg"], k["tip"]
    stalk = rng.random() < k["stalk"]
    if stalk:                                           # seed stalk: thin, tall, nearly upright
        h, w, tipw = rng.uniform(0.38, 0.6), 0.0018, 0.6
    yaw = rng.uniform(0, 2 * math.pi)
    lean = math.radians(rng.uniform(0, k["lean"] * (0.3 if stalk else 1)))
    face = yaw + rng.uniform(-0.6, 0.6)                 # blade face roughly across the lean
    dx, dy = math.cos(yaw), math.sin(yaw)
    nx, ny = -math.sin(face), math.cos(face)
    g, dry = rng.random(), (rng.random() ** 3 if not stalk else rng.uniform(0.5, 1.0))
    base = len(verts)
    for s in range(seg + 1):
        t = s / seg
        bend = lean * t * (0.6 + 0.4 * t)               # bends more towards the tip
        r = h * math.sin(bend) * t * 0.9
        z = h * t * math.cos(bend * 0.7)
        cx, cy = x + dx * r, y + dy * r
        hw = w / 2 * (1 - t * (1 - tipw)) if s < seg or tipw > 0 else 0.0
        if s == seg and tipw == 0:
            verts.append((cx, cy, z))
            cols.append((1.0, g, dry))
        else:
            verts += [(cx - nx * hw, cy - ny * hw, z), (cx + nx * hw, cy + ny * hw, z)]
            cols += [(t, g, dry)] * 2
    for s in range(seg):
        a = base + 2 * s
        if s == seg - 1 and tipw == 0:
            faces.append((a, a + 1, a + 2))
        else:
            faces.append((a, a + 1, a + 3, a + 2))


def leaf(verts, faces, cols, pts, g, lift):
    """A flat leaf as a fan from pts[0] round the outline pts[1:]; colour alpha 1 = leaf (M_GrasBlad: clover green)."""
    base = len(verts)
    verts += pts
    cols += [(lift, g, 0.0, 1.0)] * len(pts)
    for i in range(1, len(pts) - 1):
        faces.append((base, base + i, base + i + 1))


def clover(rng, verts, faces, cols, cx, cy):
    """White clover: a cluster of trefoils on short stems, leaflets ~1 cm round, lying near horizontal 2-4 cm up."""
    for _ in range(rng.randint(10, 18)):
        x, y = cx + rng.gauss(0, 0.04), cy + rng.gauss(0, 0.04)
        z, rot, g = rng.uniform(0.018, 0.04), rng.uniform(0, 2 * math.pi), rng.random()
        r = rng.uniform(0.006, 0.009)
        for k in range(3):
            a = rot + k * 2 * math.pi / 3
            ox, oy = x + math.cos(a) * r, y + math.sin(a) * r          # leaflet centre
            pts = [(x, y, z)] + [(ox + math.cos(a + b) * r, oy + math.sin(a + b) * r, z + 0.002 * math.cos(b))
                                 for b in [i * 2 * math.pi / 7 - math.pi for i in range(8)]]
            leaf(verts, faces, cols, pts, 0.6, g)


def rosette(rng, verts, faces, cols, cx, cy):
    """A dandelion/plantain rosette: 7-10 long leaves flat on the ground, tips a little up."""
    g = rng.random()
    for k in range(rng.randint(7, 10)):
        a = k * 2 * math.pi / 9 + rng.uniform(-0.2, 0.2)
        ln, wd = rng.uniform(0.06, 0.11), rng.uniform(0.012, 0.02)
        ca, sa = math.cos(a), math.sin(a)
        pts = [(cx, cy, 0.006)]
        for t in (0.25, 0.55, 0.85, 1.0, 0.85, 0.55, 0.25):
            side = 1 if len(pts) <= 4 else -1
            w = wd * math.sin(math.pi * min(t, 0.999)) * (0 if t == 1.0 else side)
            d = ln * t
            pts.append((cx + ca * d - sa * w, cy + sa * d + ca * w, 0.006 + 0.02 * t * t))
        leaf(verts, faces, cols, pts, 0.4, g)


def patch(kind, v):
    rng = random.Random(f"{kind}{v}")
    k = dict(KINDS[kind])
    if k.get("tufts"):
        lo, mode, hi = k["h"]
        k["_tufts"] = [(rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.triangular(lo * 1.5, hi, mode * 1.3))
                       for _ in range(k["tufts"])]
    verts, faces, cols = [], [], []
    for _ in range(k["n"]):
        blade(rng, k, verts, faces, cols)
    if kind == "gazon" and v in (3, 4):                # lawn variants with white clover (PCG picks them rarely)
        for _ in range(rng.randint(1, 3)):
            clover(rng, verts, faces, cols, rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2))
    if kind == "gazon" and v == 5:                     # one weed rosette
        rosette(rng, verts, faces, cols, rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1))
    name = f"SM_Gras_{kind}_{v}"
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        for li in p.loop_indices:
            c = cols[me.loops[li].vertex_index]
            ca.data[li].color = (c[0], c[1], c[2], c[3] if len(c) > 3 else 0.0)   # alpha: 0 blade, 1 leaf
            uv.data[li].uv = (c[1], c[0])
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o, len(faces)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for kind in KINDS:
        for v in range(6 if kind == "gazon" else 3):
            o, nf = patch(kind, v)
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            f = OUT / f"{o.name}.fbx"
            bpy.ops.export_scene.fbx(filepath=str(f), use_selection=True, colors_type="LINEAR", mesh_smooth_type="FACE",
                                     apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Y", axis_up="Z")
            print(f"[gras] {f.name}: {nf} faces, {len(o.data.vertices)} verts")


main()
