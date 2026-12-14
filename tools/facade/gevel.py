"""Niveau 5: generator for Dutch canal houses (grachtenpanden), front facade + the visible body, in three LODs.

Import from a Blender script:  sys.path.insert(0, "tools/facade"); import gevel
  spec = gevel.random_spec(rng)                 # or build a dict yourself, see SPEC_DOC
  objs = gevel.build(spec, x0=0.0, lod=0, mats=gevel.materials())
A house stands on the quay with its front facade in the plane y = 0 (facing -y, the canal), x from x0 to x0 + width.

Real sizes (Amsterdam canal houses, 17th-18th century; checked against the CC0 reference photos in refs/):
  * width 4.6-8.0 m (most 5-7 m), facade wall 300 mm (one and a half brick), plinth of blue stone 0.6 m
  * ground floor 3.6-3.9 m (raised: front door up a stoop of 2-4 steps), upper floors 3.2 -> 2.7 m, 3-5 storeys
  * sash windows (schuifvensters) 1.05-1.30 m wide, two sashes, glazing bars 2-over-2 / 3-over-3 / 6-over-6 or none
  * piers between windows at least 0.45 m; frames 80 mm, sashes 55 mm, bars 22 mm; blue-stone sills
  * gable tops: trap (stepped), hals (neck with scroll ornaments and a pediment), tuit (spout), lijst (flat top with a
    wooden cornice); a hoisting beam (hijsbalk) under the top of every gable house
  * roofs behind the gable: saddle roof with the ridge running back from the facade (trap/hals/tuit) or parallel to it (lijst)
LODs (same silhouette, so they swap without popping):
  0  full: openings cut through the wall, frames, sashes, bars, glass, rooms behind the glass, sills, stoop, ornaments
  1  openings cut, one frame ring + one glass pane per window, dark plane behind, no bars/ornaments/stoop detail
  2  one extruded outline per house, windows/doors as textured quads on the wall (frame and bars painted on)
"""
import math
import pathlib
import random
import sys
import zlib

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "room"))
sys.path.insert(0, str(ROOT / "tools" / "materials"))
sys.path.insert(0, str(ROOT / "tools" / "aging"))
import age  # noqa: E402
import build_shed as bs  # noqa: E402  (slab, uv_world, lib, simple, mesh_obj, link: the niveau 4 helpers)
import matlib  # noqa: E402

WALL = 0.30          # facade thickness
PLINTH = 0.60
ROOM = 0.90          # depth of the dark room behind each window
DEPTH = 12.0         # house depth (for the roof and the side walls seen above lower neighbours)
PIER_MIN = 0.45
GABLES = ("lijst", "hals", "trap", "tuit", "klok")
BARS = {"geen": (1, 1), "2x2": (2, 1), "3x3": (3, 1), "6x6": (3, 2)}   # (columns, rows) per sash
SPEC_DOC = """spec keys: width, floors (list of storey heights, ground first), gable, bays, win_w, bars, brick (rgb tint),
stucco (bool: painted plaster instead of brick), frame (rgb), door (rgb), door_side (0 = left, 1 = right), steps, seed"""

# brick tints over the red_brick scan: red-brown, dark brown, purple-brown, orange, and painted brick (black, dark grey,
# deep red, ochre): in the CC0 canal photos about a third of the facades is painted
PALETTE_BRICK = [(0.78, 0.60, 0.56), (0.52, 0.36, 0.32), (0.40, 0.27, 0.25), (0.86, 0.62, 0.50), (0.62, 0.42, 0.36),
                 (0.10, 0.10, 0.105), (0.26, 0.26, 0.27), (0.45, 0.12, 0.09), (0.95, 0.78, 0.50)]
PALETTE_FRAME = [(0.80, 0.80, 0.76)] * 6 + [(0.78, 0.73, 0.60), (0.05, 0.12, 0.08), (0.10, 0.10, 0.10),
                                           # stadsaudit 09-12: cream, oxblood, grey-blue frames
                                           (0.85, 0.80, 0.66), (0.35, 0.07, 0.05), (0.35, 0.42, 0.48)]
PALETTE_DOOR = [(0.04, 0.12, 0.08), (0.03, 0.03, 0.03), (0.30, 0.04, 0.03), (0.10, 0.15, 0.20), (0.35, 0.22, 0.10)]
PALETTE_STUCCO = [(0.85, 0.82, 0.74), (0.70, 0.70, 0.68), (0.82, 0.76, 0.62),
                  # stadsaudit 09-12: grey-green, warm yellow, pinkish beige, grey-blue plaster
                  (0.60, 0.70, 0.58), (0.92, 0.76, 0.46), (0.88, 0.64, 0.58), (0.58, 0.66, 0.78)]


# ---------------------------------------------------------------------------- spec


def random_spec(rng, gable=None):
    g = gable or rng.choices(GABLES, weights=(32, 18, 18, 12, 20))[0]
    width = round({"lijst": rng.uniform(5.6, 8.4), "tuit": rng.uniform(4.6, 5.8)}.get(g, rng.uniform(4.8, 7.4)), 2)
    n_up = rng.choice((2, 3, 3, 4)) if g != "lijst" else rng.choice((3, 3, 4))
    floors = [round(rng.uniform(3.6, 3.9), 2)] + [round(3.2 - 0.15 * i + rng.uniform(-0.05, 0.05), 2) for i in range(n_up)]
    bays = 2 if width < 5.4 else (3 if width < 7.4 else 4)
    win_w = math.floor(min(rng.uniform(1.05, 1.30), (width - (bays + 1) * PIER_MIN) / bays) * 100) / 100   # floor: piers stay >= PIER_MIN
    return dict(width=width, floors=floors, gable=g, bays=bays, win_w=win_w,
                bars=rng.choice(("geen", "2x2", "2x2", "3x3", "6x6")),
                brick=rng.choice(PALETTE_BRICK), stucco=(rng.random() < (0.40 if g == "lijst" else 0.15)),
                frame=rng.choice(PALETTE_FRAME), door=rng.choice(PALETTE_DOOR), door_side=rng.randint(0, 1),
                steps=rng.randint(2, 4), seed=rng.randint(0, 10 ** 6), stucco_col=rng.choice(PALETTE_STUCCO),
                brick_tex=rng.choice(("baksteen",) * 3 + ("baksteen_donker",) * 2 + ("baksteen_oud", "baksteen_bont")), age=rng.uniform(0.35, 0.9),
                dirt=rng.uniform(0.25, 0.7), wear=rng.uniform(0.1, 0.45),
                shop=(bays >= 2 and rng.random() < 0.3), dormer=(g == "lijst" and rng.random() < 0.65),
                chimney=rng.random() < 0.8)


def check_spec(s):
    """Plausibility rules ("no facade looks weird"): raise ValueError with the reason."""
    w, b, ww = s["width"], s["bays"], s["win_w"]
    pier = (w - b * ww) / (b + 1)
    if pier < PIER_MIN - 1e-6:   # float tolerance: 0.449999 is 0.45
        raise ValueError(f"piers {pier:.2f} m < {PIER_MIN}")
    if not 2.4 <= w <= 9.0:                      # niveau 7 v2: one-bay houses from 2.4 m
        raise ValueError(f"width {w}")
    if not (1 <= len(s["floors"]) <= 10):    # niveau 7 v2: from a 1-storey shed to a 10-storey block
        raise ValueError("storeys")
    if any(b > a + 0.05 for a, b in zip(s["floors"][1:], s["floors"][2:])):
        raise ValueError("upper storeys must not grow upwards")


# ---------------------------------------------------------------------------- gable outlines (local x 0..W, z 0 = top of body)


def gable_outline(s):
    """Polygon (list of (x, z)) of the gable above the body, counter-clockwise, base on z = 0. Empty for lijst.
    Also returns the roof ridge height and the gable 'top(x)' function used to check that the roof stays hidden."""
    W, g = s["width"], s["gable"]
    rng = random.Random(s["seed"])
    pitch = math.radians(50)
    if g == "lijst":
        return [], 0.0, None
    if g == "klok":
        # bell gable: convex bell-shaped shoulders rising steeply from the side walls to a neck, round top
        wn = max(1.7, min(W * 0.42, 2.8))
        xn0, xn1 = W / 2 - wn / 2, W / 2 + wn / 2
        hb_, hn = rng.uniform(1.9, 2.4), rng.uniform(3.9, 4.6)
        bell = [(xn0 * t, hb_ * math.sin(math.pi * t / 2) ** 0.7) for t in (i / 10 for i in range(1, 11))]
        arc = [(W / 2 + (wn / 2) * math.cos(a), hn + 0.55 * math.sin(a)) for a in (math.pi * i / 10 for i in range(1, 10))]
        pts = [(0, 0), (W, 0)] + [(W - x, z) for x, z in bell] + [(xn1, hn)] + arc + [(xn0, hn)] + bell[::-1]
        ridge = min((W / 2) * math.tan(pitch), hn - 0.3, 0.95 * hb_ * (W / 2) / xn0)
        return pts, ridge, None
    if g == "tuit":
        t = rng.uniform(0.9, 1.2)
        hg = (W / 2 - t / 2) * math.tan(math.radians(64))
        pts = [(0, 0), (W, 0), (W / 2 + t / 2, hg), (W / 2, hg + 0.35), (W / 2 - t / 2, hg)]
        ridge = (W / 2) * math.tan(pitch)
        ridge = min(ridge, hg - 0.4)
    elif g == "trap":
        k = 3 if W < 6.2 else 4
        top_w = rng.uniform(1.1, 1.4)
        sx = (W / 2 - top_w / 2) / k
        sz = rng.uniform(0.9, 1.1)
        left = [(0, sz)]                 # left chain bottom -> top (step i rises at x = (i-1) sx to z = i sz)
        for i in range(1, k + 1):
            left += [(i * sx, i * sz), (i * sx, (i + 1) * sz)]
        right = [(W - x, z) for x, z in left]
        pts = [(0, 0), (W, 0)] + right + left[::-1]
        # roof under every step: at x <= i sx the gable is i sz high
        ridge = min((W / 2) * math.tan(pitch), (k + 1) * sz - 0.3, 0.97 * sz * (W / 2) / sx)
    else:   # hals
        wn = max(1.7, min(W * 0.46, 3.2))
        xn0, xn1 = W / 2 - wn / 2, W / 2 + wn / 2
        hn = rng.uniform(4.0, 4.8)
        hp = rng.uniform(0.7, 1.0)
        pts = [(xn0, 0), (xn1, 0), (xn1, hn), (W / 2, hn + hp), (xn0, hn)]
        ridge = min((W / 2) * math.tan(pitch), hn - 0.3)
    return pts, ridge, None


def gable_top(s, pts, x):
    """Highest z of the gable polygon at x (sampled), 0 outside it."""
    best = 0.0
    n = len(pts)
    for i in range(n):
        (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
        if min(x0, x1) - 1e-6 <= x <= max(x0, x1) + 1e-6:
            z = z0 if abs(x1 - x0) < 1e-9 else z0 + (z1 - z0) * (x - x0) / (x1 - x0)
            if abs(x1 - x0) < 1e-9:
                z = max(z0, z1)
            best = max(best, z)
    return best


def gable_span(pts, z):
    """Horizontal extent [xa, xb] of the polygon at height z (convex-ish outlines; the narrowest chord at z)."""
    xs = []
    n = len(pts)
    for i in range(n):
        (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
        if min(z0, z1) <= z <= max(z0, z1) and abs(z1 - z0) > 1e-9:
            xs.append(x0 + (x1 - x0) * (z - z0) / (z1 - z0))
    return (min(xs), max(xs)) if len(xs) >= 2 else None


def free_span(pts, z0, z1, margin=0.35):
    a, b = gable_span(pts, z0 + 1e-3), gable_span(pts, z1 - 1e-3)
    if not a or not b:
        return None
    lo, hi = max(a[0], b[0]) + margin, min(a[1], b[1]) - margin
    # stepped gables: the chord at an intermediate height can be narrower
    for t in (0.25, 0.5, 0.75):
        c = gable_span(pts, z0 + (z1 - z0) * t)
        if c:
            lo, hi = max(lo, c[0] + margin), min(hi, c[1] - margin)
    return (lo, hi) if hi - lo > 0.6 else None


# ---------------------------------------------------------------------------- materials


def materials():
    """Shared materials (per-house brick/frame copies are made in build())."""
    if "Gevel_stone" in bpy.data.materials:
        return {k: bpy.data.materials[v] for k, v in (("stone", "Gevel_stone"), ("blue", "Gevel_bluestone"),
                                                       ("glass", "Gevel_glass"), ("room", "Gevel_room"),
                                                       ("roof", "Gevel_roof"), ("far", "Gevel_window_far"),
                                                       ("iron", "Gevel_iron"), ("curtain", "Gevel_curtain"),
                                                       ("roof_dark", "Gevel_roof_dark"), ("brass", "Gevel_brass"),
                                                       ("shopglass", "Gevel_shopglass"),
                                                       ("winglass", "Gevel_winglass"))}
    glass = bs.shadow_transparent(bs.lib("glas", "Gevel_glass", dirt=0.3, wear=0.35))
    wavy_glass(glass)
    roof = bs.lib("dakpannen", "Gevel_roof", dirt=0.5, wear=0.3)
    m = dict(stone=bs.simple("Gevel_stone", (0.50, 0.47, 0.41), 0.8, noise=0.15, scale=8.0),
             roof_dark=bs.lib("dakpannen", "Gevel_roof_dark", color=(0.34, 0.32, 0.31), dirt=0.5, wear=0.2),
             blue=bluestone(),
             glass=glass, roof=roof,
             room=bs.simple("Gevel_room", (0.035, 0.03, 0.025), 0.9, noise=0.5, scale=1.5),
             curtain=bs.simple("Gevel_curtain", (0.75, 0.72, 0.65), 0.95, noise=0.2, scale=30.0),
             iron=bs.simple("Gevel_iron", (0.03, 0.03, 0.03), 0.5, metallic=0.6),
             brass=bs.simple("Gevel_brass", (0.62, 0.46, 0.20), 0.3, metallic=1.0, noise=0.2, scale=40.0),
             far=window_far_material())
    # 10-12: shop windows get their own copy: in Unreal they go to see-through M_GlassClear (export_ue.material_info),
    # house windows stay on the opaque dark M_Glass, else the display behind the pane is never seen
    m["shopglass"] = glass.copy()
    m["shopglass"].name = "Gevel_shopglass"
    # 10-12: house windows get their own copy too: in Unreal M_Interior (a fake room behind the pane, interior mapping);
    # its UV is set per window opening by pane(win=...), see window_uv
    m["winglass"] = glass.copy()
    m["winglass"].name = "Gevel_winglass"
    return m


def wavy_glass(m):
    """Old (drawn/cylinder) window glass: slow waves of a few tenths of a mm over the pane distort the reflections,
    each pane differently (Object Info random), so a row of windows never mirrors the street as one flat sheet."""
    nt = m.node_tree
    g = matlib.G(nt)
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED" and n.inputs["Transmission Weight"].default_value > 0.5)
    prev = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].is_linked else None
    co = g.n("TexCoord").outputs["Object"]
    rnd = g.n("ObjectInfo").outputs["Random"]
    v = g.n("VectorMath", {0: co, 1: g.n("CombineXYZ", {0: g.math("MULTIPLY", rnd, 50.0), 1: 3.0, 2: 0.0}).outputs[0]},
            operation="ADD").outputs[0]
    wav = g.n("VectorMath", {0: v, 1: (1.0, 1.0, 4.0)}, operation="MULTIPLY").outputs[0]   # waves run horizontally
    h = g.noise(wav, 2.2, detail=2.0)
    bump = g.n("Bump", {"Height": h, "Strength": 0.12, "Distance": 0.002})   # subtle: 0.35 looked like a funhouse mirror
    if prev is not None:
        g.feed(bump.inputs["Normal"], prev)
    g.feed(b.inputs["Normal"], bump.outputs[0])


def bluestone():
    """Belgian blue stone (hardsteen) of stoops, sills and plinths: a stone scan made dark blue-grey, worn pale on
    the edges and treads, dirty in the corners (N6 r4: the flat dark material looked like plastic)."""
    m = bs.lib("beton", "Gevel_bluestone", color=(0.30, 0.32, 0.36), dirt=0.6, wear=0.6)
    age.wrap_material(m)
    age.set_age(m, 0.9, moss=0.2, rain=0.6, grey=0.0, fresh=0.0)
    return m


def window_far_material():
    """LOD2 window: frame, sash bars and dark glass painted on a quad (UV 0..1 over the opening).
    The frame colour comes from the object colour (Object Info), so one material serves every house."""
    m = bpy.data.materials.new("Gevel_window_far")
    m.use_nodes = True
    nt = m.node_tree
    g = matlib.G(nt)
    uv = g.n("SeparateXYZ", {0: g.n("UVMap", uv_map="UVMap").outputs[0]})
    u, v = uv.outputs[0], uv.outputs[1]
    fr = 0.07
    edge = g.math("MINIMUM", g.math("MINIMUM", u, g.math("SUBTRACT", 1.0, u)),
                  g.math("MINIMUM", v, g.math("SUBTRACT", 1.0, v)))
    frame = g.math("LESS_THAN", edge, fr)
    mid = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", v, 0.5)), 0.025)
    # bars: object attribute 'bars' would be nicer; 2 columns is the common case at distance
    bar = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", u, 0.5)), 0.015)
    paint = g.math("MAXIMUM", g.math("MAXIMUM", frame, mid), bar)
    info = g.n("ObjectInfo")
    sky = g.ramp(v, 0.1, 1.0, 0.03, 0.10)               # glass reflects more sky towards the top
    col = g.mix(paint, g.n("CombineColor", {0: sky, 1: sky, 2: g.math("MULTIPLY", sky, 1.15)}).outputs[0],
                info.outputs["Color"])
    b = nt.nodes["Principled BSDF"]
    g.feed(b.inputs["Base Color"], col)
    g.feed(b.inputs["Roughness"], g.mix(paint, 0.08, 0.5, "FLOAT"))
    return m


# ---------------------------------------------------------------------------- geometry


def outline_wall(name, pts, mat, coll, ox, y0=0.0, depth=WALL, cutters=()):
    """Extrude a facade outline (x, z) from y0 to y0 + depth; cut the openings with boolean boxes; UVs in meters."""
    bm = bmesh.new()
    vs = [bm.verts.new((ox + x, y0, z)) for x, z in pts]
    f = bm.faces.new(vs)
    bm.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    nv = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, depth, 0), verts=nv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = bs.mesh_obj(name, bm, mat, coll)
    if cutters:
        cb = bmesh.new()
        for (x0, z0, x1, z1) in cutters:
            r = bmesh.ops.create_cube(cb, size=1.0)
            bmesh.ops.scale(cb, vec=(x1 - x0, depth + 0.2, z1 - z0), verts=r["verts"])
            bmesh.ops.translate(cb, vec=(ox + (x0 + x1) / 2, y0 + depth / 2, (z0 + z1) / 2), verts=r["verts"])
        cme = bpy.data.meshes.new(name + "_cut")
        cb.to_mesh(cme)
        cb.free()
        co = bpy.data.objects.new(name + "_cut", cme)
        bpy.context.scene.collection.objects.link(co)
        mod = o.modifiers.new("Openings", "BOOLEAN")
        mod.operation, mod.object, mod.solver = "DIFFERENCE", co, "EXACT"
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        o.modifiers.clear()
        o.data = me
        bpy.data.objects.remove(co)
        bpy.data.meshes.remove(cme)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    # boolean n-gons wrap around the openings with zero-width bridges; adaptive subdivision would treat such a face
    # as one patch and close the hole again (seen in N5 round 3): triangles subdivide correctly
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    bs.uv_world(bm)
    bm.to_mesh(o.data)
    bm.free()
    if not o.data.materials:
        o.data.materials.append(mat)
    return o


def frame_ring(name, ox, x0, z0, x1, z1, y0, y1, w, mat, coll, bevel=0.003):
    return [bs.slab(f"{name}_b", (ox + x0, y0, z0), (ox + x1, y1, z0 + w), mat, grain=0, bevel=bevel, coll=coll),
            bs.slab(f"{name}_t", (ox + x0, y0, z1 - w), (ox + x1, y1, z1), mat, grain=0, bevel=bevel, coll=coll),
            bs.slab(f"{name}_l", (ox + x0, y0, z0 + w), (ox + x0 + w, y1, z1 - w), mat, grain=2, bevel=bevel, coll=coll),
            bs.slab(f"{name}_r", (ox + x1 - w, y0, z0 + w), (ox + x1, y1, z1 - w), mat, grain=2, bevel=bevel, coll=coll)]


def window_uv(x0, z0, x1, z1, name):
    """Interior-mapping key of one window opening (for pane(win=...)): the room number (0..15, the U integer) and the
    height/width ratio in quarters (0..15, the V integer); the fraction is the 0-1 position in the opening. Integers
    stay below 16 so the fraction keeps ~8 mm on Unreal's 16-bit UVs. The room comes from a hash of the window's name,
    not from the tile rng, so the rest of the facade stays as it was."""
    return x0, z0, x1, z1, zlib.crc32(name.encode()) % 16, min(15, max(1, round(4 * (z1 - z0) / max(x1 - x0, 0.1))))


def pane(name, ox, x0, z0, x1, z1, y, mat, coll, win=None):
    bm = bmesh.new()
    v = [bm.verts.new((ox + x, y, z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
    f = bm.faces.new(v)
    uvl = bm.loops.layers.uv.new("UVMap")
    if win:        # one 0-1 frame over the whole window opening, room and aspect in the integer parts (window_uv)
        wx0, wz0, wx1, wz1, room, asp = win
        uvs = [(room + (x - wx0) / (wx1 - wx0), asp + (z - wz0) / (wz1 - wz0)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
        # stap 20 (Rafi: wide panes showed a giant room): the opening's real size in metres, for M_Interior (UV 1)
        szl = bm.loops.layers.uv.new("Size")
        for lp in f.loops:
            lp[szl].uv = (wx1 - wx0, wz1 - wz0)
    else:
        uvs = ((0, 0), (2, 0), (2, 2), (0, 2))
    for lp, uv in zip(f.loops, uvs):
        lp[uvl].uv = uv
    return bs.mesh_obj(name, bm, mat, coll)


def room_box(name, ox, x0, z0, x1, z1, mats, coll, rng, lod):
    """Dark room behind a window: an open box seen from inside (so the reveal and depth read), maybe curtains."""
    y0, y1 = WALL, WALL + ROOM
    if lod > 0:
        return [pane(name, ox, x0 - 0.05, z0 - 0.05, x1 + 0.05, z1 + 0.05, y1, mats["room"], coll)]
    bm = bmesh.new()
    pts = [(x0 - 0.3, z0 - 0.4), (x1 + 0.3, z0 - 0.4), (x1 + 0.3, z1 + 0.3), (x0 - 0.3, z1 + 0.3)]
    back = [bm.verts.new((ox + x, y1, z)) for x, z in pts]
    front = [bm.verts.new((ox + x, y0 + 0.01, z)) for x, z in pts]
    bm.faces.new(back[::-1])
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((front[i], front[j], back[j], back[i]))
    bs.uv_world(bm)
    out = [bs.mesh_obj(name, bm, mats["room"], coll)]
    if rng.random() < 0.55:      # net curtain (vitrage) or drawn curtains on one side
        kind = rng.random()
        cz1 = z1 - 0.02
        cz0 = z0 + (z1 - z0) * (0.45 if kind < 0.5 else 0.0)
        cx0, cx1 = (x0, x1) if kind < 0.5 else ((x0, x0 + (x1 - x0) * 0.35) if rng.random() < 0.5 else
                                                 (x1 - (x1 - x0) * 0.35, x1))
        out.append(pane(name + "_curtain", ox, cx0, cz0, cx1, cz1, WALL + 0.12, mats["curtain"], coll))
    return out


def sash_window(name, ox, x0, z0, x1, z1, s, frame_m, mats, coll, rng, lod):
    """Kozijn (80 mm) in the reveal 100 mm behind the face, two sashes (55 mm) with glazing bars, glass, sill."""
    out = []
    yf0, yf1 = 0.10, 0.19
    out += [bs.slab(f"{name}_sill", (ox + x0 - 0.06, -0.05, z0 - 0.09), (ox + x1 + 0.06, yf0 + 0.02, z0),
                    mats["blue"], bevel=0.004, coll=coll)]
    out += frame_ring(f"{name}_kozijn", ox, x0, z0, x1, z1, yf0, yf1, 0.08, frame_m, coll)
    win = window_uv(x0 + 0.08, z0 + 0.08, x1 - 0.08, z1 - 0.08, name)
    if lod > 0:
        out.append(pane(f"{name}_glass", ox, x0 + 0.08, z0 + 0.08, x1 - 0.08, z1 - 0.08, 0.14, mats["winglass"], coll, win))
        return out
    cols, rows = BARS[s["bars"]]
    zm = (z0 + z1) / 2 + rng.uniform(-0.04, 0.04) * 0  # meeting rail
    # lower sash may be pushed up a little (open) on some windows
    lift = rng.choice((0.0,) * 7 + (0.12, 0.25))
    for k, (a, b, y) in enumerate(((z0 + 0.08 + lift, zm + 0.03 + lift, 0.15), (zm - 0.03, z1 - 0.08, 0.12))):
        sx0, sx1 = x0 + 0.08, x1 - 0.08
        out += frame_ring(f"{name}_sash{k}", ox, sx0, a, sx1, b, y, y + 0.045, 0.055, frame_m, coll, bevel=0.002)
        gx0, gx1, gz0, gz1 = sx0 + 0.055, sx1 - 0.055, a + 0.055, b - 0.055
        out.append(pane(f"{name}_glass{k}", ox, gx0, gz0, gx1, gz1, y + 0.022, mats["winglass"], coll, win))
        for c in range(1, cols):
            xc = gx0 + (gx1 - gx0) * c / cols
            out.append(bs.slab(f"{name}_barv{k}{c}", (ox + xc - 0.011, y + 0.008, gz0), (ox + xc + 0.011, y + 0.036, gz1),
                               frame_m, coll=coll))
        for r in range(1, rows + (1 if s["bars"] == "6x6" else 0)):
            if s["bars"] != "6x6" and rows == 1:
                break
            zc = gz0 + (gz1 - gz0) * r / (rows + (1 if s["bars"] == "6x6" else 0))
            out.append(bs.slab(f"{name}_barh{k}{r}", (ox + gx0, y + 0.008, zc - 0.011), (ox + gx1, y + 0.036, zc + 0.011),
                               frame_m, coll=coll))
    if not s.get("hollow"):      # a real interior behind the glass (stad stap 3: the crew base) needs no fake room
        out += room_box(f"{name}_room", ox, x0, z0, x1, z1, mats, coll, rng, lod)
    return out


def hatch(name, ox, x0, z0, x1, z1, frame_m, door_m, mats, coll, lod):
    """Loading hatch (luik) in a gable: kozijn plus two painted board leaves, closed."""
    out = frame_ring(f"{name}_kozijn", ox, x0, z0, x1, z1, 0.10, 0.19, 0.08, frame_m, coll)
    xm = (x0 + x1) / 2
    for k, (a, b) in enumerate(((x0 + 0.08, xm - 0.003), (xm + 0.003, x1 - 0.08))):
        out.append(bs.slab(f"{name}_leaf{k}", (ox + a, 0.13, z0 + 0.08), (ox + b, 0.17, z1 - 0.08), door_m, grain=2,
                           bevel=0.003, coll=coll))
    out.append(bs.slab(f"{name}_sill", (ox + x0 - 0.05, -0.04, z0 - 0.08), (ox + x1 + 0.05, 0.12, z0), mats["blue"],
                       bevel=0.004, coll=coll))
    return out


def field_panel(name, ox, x0, z0, x1, z1, mat, coll):
    """Raised and fielded door panel: a moulding frame standing proud of the leaf and a bevelled field inside it."""
    w, y0, y1 = 0.028, 0.118, 0.141
    out = frame_ring(f"{name}_mould", ox, x0, z0, x1, z1, y0, y1, w, mat, coll, bevel=0.008)
    out.append(bs.slab(f"{name}_field", (ox + x0 + w + 0.025, 0.126, z0 + w + 0.025), (ox + x1 - w - 0.025, y1, z1 - w - 0.025),
                       mat, grain=2, bevel=0.014, coll=coll))
    return out


def glazed(name, ox, x0, z0, x1, z1, cols, rows, mat, mats, coll):
    """Glass in a door: room behind, glass pane, wooden bars (roeden) in front."""
    out = [pane(f"{name}_room", ox, x0, z0, x1, z1, 0.45, mats["room"], coll),
           pane(f"{name}_glas", ox, x0, z0, x1, z1, 0.165, mats["glass"], coll)]
    for c in range(1, cols):
        x = x0 + (x1 - x0) * c / cols
        out.append(bs.slab(f"{name}_v{c}", (ox + x - 0.012, 0.15, z0), (ox + x + 0.012, 0.175, z1), mat, bevel=0.003, coll=coll))
    for r in range(1, rows):
        z = z0 + (z1 - z0) * r / rows
        out.append(bs.slab(f"{name}_h{r}", (ox + x0, 0.15, z - 0.012), (ox + x1, 0.175, z + 0.012), mat, bevel=0.003, coll=coll))
    return out


def leaf_with_glass(name, ox, x0, z0, x1, z1, zg, mat, mats, coll, cols, rows):
    """A door leaf whose upper part (above zg) is glazed: stiles and rails around the glass, panels below."""
    st = 0.12
    out = [bs.slab(f"{name}_onder", (ox + x0, 0.14, z0), (ox + x1, 0.19, zg), mat, grain=2, bevel=0.003, coll=coll),
           bs.slab(f"{name}_boven", (ox + x0, 0.14, z1 - st), (ox + x1, 0.19, z1), mat, grain=0, bevel=0.003, coll=coll),
           bs.slab(f"{name}_stijlL", (ox + x0, 0.14, zg), (ox + x0 + st, 0.19, z1 - st), mat, grain=2, bevel=0.003, coll=coll),
           bs.slab(f"{name}_stijlR", (ox + x1 - st, 0.14, zg), (ox + x1, 0.19, z1 - st), mat, grain=2, bevel=0.003, coll=coll)]
    out += glazed(f"{name}_ruit", ox, x0 + st, zg, x1 - st, z1 - st, cols, rows, mat, mats, coll)
    return out


DOOR_STYLES = ("vier", "zes", "glas", "dubbel", "vier", "zes")   # four and six panels are the most common
TRANSOMS = ("glad", "roeden", "waaier")


def front_door(name, ox, x0, z0, x1, z1, s, frame_m, door_m, mats, coll, rng, lod):
    """Amsterdam front door (Rafi 28-11: "all the same door in another colour, fake"). Styles: four or six raised and
    fielded panels, glazed upper half with bars, or a double door (wide openings); transom light plain, with vertical
    bars or a fan (waaier); brass or black knob in the middle, brass letterbox, bell plate on the frame.
    Panels are real relief (2-2.5 cm proud) and stay on every LOD that has a door at all."""
    out = frame_ring(f"{name}_kozijn", ox, x0, z0, x1, z1, 0.10, 0.20, 0.09, frame_m, coll)
    style = rng.choice(DOOR_STYLES)
    if style == "dubbel" and x1 - x0 < 1.35:
        style = "vier"
    tr = rng.choice(TRANSOMS)
    zt = z1 - rng.uniform(0.55, 0.70)                  # transom
    out.append(bs.slab(f"{name}_dorpel", (ox + x0 + 0.09, 0.10, zt - 0.05), (ox + x1 - 0.09, 0.20, zt + 0.05), frame_m,
                       grain=0, bevel=0.004, coll=coll))
    tx0, tx1, tz0, tz1 = x0 + 0.09, x1 - 0.09, zt + 0.05, z1 - 0.09
    out.append(pane(f"{name}_transom", ox, tx0, tz0, tx1, tz1, 0.15, mats["glass"], coll))
    if tr == "roeden":
        bars = glazed(f"{name}_tr", ox, tx0, tz0, tx1, tz1, rng.choice((3, 4, 5)), 1, frame_m, mats, coll)
        for o in bars[:2]:      # the transom pane above already glazes it: drop room+glass, else they stay unplaced at 0,0
            bpy.data.objects.remove(o, do_unlink=True)
        out += bars[2:]
    elif tr == "waaier" and lod < 2:                   # fan light: bars radiating from the middle of the sill
        cx, n = (tx0 + tx1) / 2, 7
        for k in range(1, n):
            ang = math.pi * k / n
            L = min((tx1 - tx0) / 2 / max(abs(math.cos(ang)), 1e-3), (tz1 - tz0) / max(math.sin(ang), 1e-3))
            out.append(bs.slab(f"{name}_waaier{k}", (ox + cx - 0.01, 0.13, tz0), (ox + cx + 0.01, 0.145, tz0 + L), frame_m,
                               bevel=0.002, coll=coll, rot=Matrix.Rotation(-(math.pi / 2 - ang), 3, "Y"),
                               pivot=(ox + cx, 0.1375, tz0)))
    lx0, lx1, lz0, lz1 = x0 + 0.095, x1 - 0.095, z0 + 0.01, zt - 0.055
    leaves = [(lx0, (lx0 + lx1) / 2 - 0.003), ((lx0 + lx1) / 2 + 0.003, lx1)] if style == "dubbel" else [(lx0, lx1)]
    for k, (a, b) in enumerate(leaves):
        nm = f"{name}_leaf{k}"
        if style == "glas":
            zg = lz0 + (lz1 - lz0) * 0.48
            out += leaf_with_glass(nm, ox, a, lz0, b, lz1, zg, door_m, mats, coll, 2, 3)
            out += field_panel(f"{nm}_p", ox, a + 0.1, lz0 + 0.16, b - 0.1, zg - 0.08, door_m, coll)
            continue
        out.append(bs.slab(nm, (ox + a, 0.14, lz0), (ox + b, 0.19, lz1), door_m, grain=2, bevel=0.003, coll=coll))
        if lod >= 2:
            continue
        rows = 3 if style == "zes" else 2
        cols = 1 if style == "dubbel" else 2
        m, gap = 0.09, 0.07
        hgt = lz1 - lz0 - 2 * m
        # the classic rhythm: a short panel at the top, taller ones below (rails at 1/3 and 2/3 for six panels)
        fr = (0.0, 0.34, 0.66, 1.0) if rows == 3 else (0.0, 0.42, 1.0)
        pw = (b - a - 2 * m - (cols - 1) * gap) / cols
        for r in range(rows):
            pz0 = lz0 + m + hgt * fr[r] + (gap / 2 if r else 0)
            pz1 = lz0 + m + hgt * fr[r + 1] - (gap / 2 if r < rows - 1 else 0)
            for c in range(cols):
                px0 = a + m + c * (pw + gap)
                out += field_panel(f"{nm}_p{r}{c}", ox, px0, pz0, px0 + pw, pz1, door_m, coll)
    if lod == 0:
        brass = rng.random() < 0.6
        knob = bs.lathe(f"{name}_knob", [(0, 0), (0.03, 0.0), (0.032, 0.012), (0.012, 0.03), (0, 0.045)],
                        mats["brass"] if brass else mats["iron"], (0, 0, 0), segs=20, coll=coll)
        knob.location = (ox + (x0 + x1) / 2, 0.118, z0 + 1.05)
        knob.rotation_euler.x = math.radians(90)
        out.append(knob)
        lb_z = z0 + rng.uniform(0.75, 0.9)                 # letterbox (brievenbus), brass flap
        out.append(bs.slab(f"{name}_brievenbus", (ox + (x0 + x1) / 2 - 0.15, 0.112, lb_z), (ox + (x0 + x1) / 2 + 0.15, 0.12, lb_z + 0.06),
                           mats["brass"], bevel=0.003, coll=coll))
        bx = x1 + 0.03 if s.get("door_side", 0) else x0 - 0.11   # bell plate on the wall beside the frame
        out.append(bs.slab(f"{name}_bel", (ox + bx, -0.012, z0 + 1.2), (ox + bx + 0.08, 0.0, z0 + 1.36),
                           mats["brass"], bevel=0.004, coll=coll))
        if not s.get("hollow"):
            out += room_box(f"{name}_room", ox, tx0, tz0, tx1, tz1, mats, coll, rng, 1)
    # stoop: steps up to the door sill
    n = s["steps"]
    rise = z0 / n if n else 0.0                         # steps 0: door at street level, no stoop
    for k in range(n):    # old stoop: every tread a little sunken/tilted and shifted, edges chipped (bevel), worn
        # (niveau 7: the lowest tread reaches 0.25 m into the ground, so it never floats over a sloping street)
        tilt = Matrix.Rotation(math.radians(rng.uniform(-0.8, 0.8)), 3, "X") @ Matrix.Rotation(
            math.radians(rng.uniform(-0.6, 0.6)), 3, "Y")
        dx = rng.uniform(-0.02, 0.02)
        out.append(bs.slab(f"{name}_step{k}", (ox + x0 - 0.15 + dx, -0.30 * (n - k) + rng.uniform(-0.015, 0.015), k * rise if k else -0.25),
                           (ox + x1 + 0.15 + dx, 0.10, (k + 1) * rise - rng.uniform(0.0, 0.012)), mats["blue"],
                           bevel=rng.uniform(0.008, 0.02), coll=coll, rot=tilt))
    return out


def hoist_beam(name, ox, x, z, wood, iron, coll, lod):
    out = [bs.slab(f"{name}", (ox + x - 0.07, -0.85, z - 0.10), (ox + x + 0.07, WALL, z + 0.10), wood, grain=1,
                   bevel=0.004, coll=coll)]
    if lod == 0:
        hook = bs.lathe(f"{name}_hook", [(0.0, 0.0), (0.03, 0.0), (0.03, 0.04), (0.0, 0.04)], iron,
                        (ox + x, -0.78, z - 0.14), segs=12, coll=coll)
        out.append(hook)
        # a little roof (kap) over the beam, typical on canal houses
        out.append(bs.slab(f"{name}_kap", (ox + x - 0.12, -0.9, z + 0.10), (ox + x + 0.12, 0.0, z + 0.13), wood,
                           bevel=0.003, coll=coll))
    return out


def cornice(name, ox, W, z, wood, coll, lod):
    """Wooden cornice (lijst) on a flat-topped facade: a moulded profile along the top plus consoles underneath."""
    prof = [(0.0, 0.0), (-0.06, 0.0), (-0.06, 0.06), (-0.16, 0.12), (-0.28, 0.24), (-0.42, 0.30), (-0.42, 0.40),
            (-0.30, 0.42), (0.0, 0.42)] if lod < 2 else [(0.0, 0.0), (-0.42, 0.25), (-0.42, 0.40), (0.0, 0.42)]
    bm = bmesh.new()
    a = [bm.verts.new((ox - 0.05, y, z + zz)) for y, zz in prof]
    b = [bm.verts.new((ox + W + 0.05, y, z + zz)) for y, zz in prof]
    n = len(prof)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm, grain=0)
    out = [bs.mesh_obj(name, bm, wood, coll)]
    if lod == 0:
        k = max(int(W / 0.75), 2)
        for i in range(k + 1):
            x = 0.12 + (W - 0.24) * i / k
            out.append(bs.slab(f"{name}_console{i}", (ox + x - 0.05, -0.22, z - 0.30), (ox + x + 0.05, 0.0, z),
                               wood, bevel=0.01, coll=coll))
    return out


def klauwstuk(name, ox, x0, x1, z, h, mirror, mat, coll):
    """Scroll ornament (claw piece) filling the shoulder of a neck gable: a quarter curve rising to the neck."""
    pts = []
    for i in range(13):
        t = i / 12
        xx = x0 + (x1 - x0) * t
        zz = h * (t ** 1.6) * (1 + 0.25 * math.sin(math.pi * t))
        pts.append((xx, min(zz, h)))
    pts += [(x1, 0.0)]
    pts = [(x0, 0.0)] + pts[1:]
    if mirror:
        pts = [(x0 + x1 - x, zz) for x, zz in pts][::-1]
    return outline_wall(name, [(x, z + zz) for x, zz in pts], mat, coll, ox, y0=-0.02, depth=WALL - 0.05)


def saddle_roof(name, ox, W, z, ridge, mat, coll, along="y", y0=WALL - 0.02, depth=DEPTH):
    """Pitched roof. along='y': ridge runs back from the facade (gable houses); 'x': ridge parallel to the street."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    if along == "y":
        quads = [((0, z), (W / 2, z + ridge)), ((W, z), (W / 2, z + ridge))]
        for (xa, za), (xb, zb) in quads:
            v = [bm.verts.new((ox + xa, y0, za)), bm.verts.new((ox + xb, y0, zb)),
                 bm.verts.new((ox + xb, depth, zb)), bm.verts.new((ox + xa, depth, za))]
            f = bm.faces.new(v)
            slope = math.hypot(xb - xa, zb - za)
            for lp, uv in zip(f.loops, ((0, 0), (0, slope), (depth, slope), (depth, 0))):
                lp[uvl].uv = (uv[0], uv[1])
    else:
        yr = DEPTH / 2
        for (ya, yb) in ((y0 - 0.3, yr), (DEPTH, yr)):
            v = [bm.verts.new((ox, ya, z)), bm.verts.new((ox, yb, z + ridge)), bm.verts.new((ox + W, yb, z + ridge)),
                 bm.verts.new((ox + W, ya, z))]
            f = bm.faces.new(v)
            slope = math.hypot(yb - ya, ridge)
            for lp, uv in zip(f.loops, ((0, 0), (0, slope), (W, slope), (W, 0))):
                lp[uvl].uv = (uv[1], uv[0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    o = bs.mesh_obj(name, bm, mat, coll)
    o.data.shade_flat()
    return o


# ---------------------------------------------------------------------------- the house


def build(s, x0=0.0, lod=0, mats=None, coll=None):
    check_spec(s)
    mats = mats or materials()
    coll = coll or bpy.context.scene.collection
    rng = random.Random(s["seed"])
    W, floors, ox = s["width"], s["floors"], x0
    Hb = sum(floors)                       # body height (the ground floor height includes the raised plinth)
    tag = f"H{s['seed']}_L{lod}"
    if s["stucco"]:
        wall_m = bs.lib("stucwerk", f"Stucco_{tag}", color=s["stucco_col"], dirt=0.4, wear=0.2)
    else:
        kind = s.get("brick_tex", "baksteen")
        tint = s["brick"] if kind == "baksteen" else tuple(min(1.0, c * 1.35) for c in s["brick"])
        if kind in ("baksteen_oud", "baksteen_bont"):    # these scans carry their own colours: as-is, a touch lighter/darker
            tint = (rng.uniform(0.85, 1.0),) * 3
        wall_m = bs.lib(kind, f"Brick_{tag}", color=tint, dirt=s.get("dirt", 0.35), wear=s.get("wear", 0.2))
    fc = tuple(c * f for c, f in zip(s["frame"], (1.0, rng.uniform(0.95, 1.0), rng.uniform(0.86, 0.98))))
    frame_m = bs.lib("hout_geverfd", f"Frame_{tag}", color=fc, wear=0.5, dirt=0.4, paint=1.0)
    door_m = bs.lib("hout_geverfd", f"Door_{tag}", color=s["door"], wear=0.3, dirt=0.25, paint=1.0)
    wood_m = bs.lib("hout_geverfd", f"Beam_{tag}", color=(0.12, 0.08, 0.05), wear=0.4, dirt=0.4, paint=1.0)
    out = []

    # openings: (kind, x0, z0, x1, z1)
    b, ww = s["bays"], s["win_w"]
    pier = (W - b * ww) / (b + 1)
    xs = [pier + i * (ww + pier) for i in range(b)]
    openings = []
    z = 0.0
    for f, h in enumerate(floors):
        if f == 0:
            zd = PLINTH
            for i, x in enumerate(xs):
                is_door = (i == 0 and s["door_side"] == 0) or (i == b - 1 and s["door_side"] == 1)
                if s.get("portiek"):      # stad stap 3: 1930s portiek flat, the shared entrance in the middle bay
                    is_door = i == b // 2
                if is_door:
                    dw = min(1.6 if s.get("portiek") else 1.15, ww + 0.1)
                    cx = x + ww / 2
                    openings.append(("door", cx - dw / 2, zd, cx + dw / 2, zd + 2.95))
                else:
                    openings.append(("win", x, zd + 0.75, x + ww, z + h - 0.35))
        else:
            sill = 0.75 if f < len(floors) - 1 else 0.70
            top = h - (0.38 if f < len(floors) - 1 else 0.40)
            openings.append(("row", f, z + sill, z + top))
            for x in xs:
                openings.append(("win", x, z + sill, x + ww, z + top))
        z += h
    openings = [o for o in openings if o[0] != "row"]
    if s.get("shop"):     # winkelpui: the ground-floor windows become one glazed front
        gw = [o for o in openings if o[0] == "win" and o[2] < 2.0]
        if gw and s.get("shop_type"):   # stadsaudit 09-12: a real winkelpui, glass from ~0.4 m above the pavement,
            openings = [o for o in openings if o not in gw]          # wall to wall beside the house door
            a, c = 0.35, W - 0.35
            for d in (o for o in openings if o[0] == "door"):
                a, c = (d[3] + 0.40, c) if d[1] < W / 2 else (a, d[1] - 0.40)
            openings.append(("shop", a, 0.52, c, floors[0] - 0.40))
        elif gw:
            openings = [o for o in openings if o not in gw]
            openings.append(("shop", min(o[1] for o in gw), PLINTH + 0.45, max(o[3] for o in gw), floors[0] - 0.50))
    if s.get("warehouse"):    # stad stap 3, pakhuis: loading doors (luiken) up the middle bay instead of windows
        mid = xs[b // 2]
        openings = [("hatch",) + tuple(o[1:]) if o[0] == "win" and abs(o[1] - mid) < 1e-6 and o[2] > 2.0 else o
                    for o in openings]
    # hand-built: nothing is exactly in line (+-12 mm sideways, +-15 mm in height, per opening)
    openings = [(k, a + d, z0_ + e, c + d, z1_ + e) for (k, a, z0_, c, z1_), d, e in
                ((o, rng.uniform(-0.012, 0.012), rng.uniform(-0.015, 0.015)) for o in openings)]
    # basement windows (souterrain) in the plinth, half height, under the ground-floor windows
    for (k, a, z0_, c, z1_) in list(openings):
        if k == "win" and z0_ < 2.0 and not s.get("portiek"):      # 1930s flats have no souterrain
            openings.append(("cellar", a + 0.1, 0.12, c - 0.1, 0.48))

    # gable
    pts, ridge, _ = gable_outline(s)
    if pts and s.get("gable_h"):    # niveau 6: fit the gable to the real roof height from 3DBAG
        f = s["gable_h"] / max(zz for _, zz in pts)
        pts, ridge = [(x, zz * f) for x, zz in pts], ridge * f
    gable_openings = []
    if s["gable"] != "lijst":
        top_h = max(zz for _, zz in pts)
        # first gable row (windows) if it fits, then the hatch with the hoisting beam
        sp = free_span(pts, 0.45, 2.05)
        if sp and s["gable"] in ("trap", "hals", "klok"):
            room = sp[1] - sp[0]
            n = max(1, min(b, int((room + PIER_MIN) / (ww + PIER_MIN))))
            gp = (room - n * ww) / (n + 1)
            for i in range(n):
                xa = sp[0] + gp + i * (ww + gp)
                gable_openings.append(("win", xa, Hb + 0.45, xa + ww, Hb + 2.05))
            hz0 = 2.55
        else:
            hz0 = 0.45
        hz1 = min(hz0 + 1.45, top_h - 0.9)
        hsp = free_span(pts, hz0, hz1, margin=0.25)
        if hsp and hz1 - hz0 > 0.8:
            hw = min(0.95, hsp[1] - hsp[0])
            gable_openings.append(("hatch", W / 2 - hw / 2, Hb + hz0, W / 2 + hw / 2, Hb + hz1))
            beam_z = Hb + min(hz1 + 0.35, top_h - 0.3)
        else:
            beam_z = Hb + top_h - 0.5
        # roof must stay hidden behind the gable
        for i in range(41):
            x = W * i / 40
            roof_here = ridge * (1 - abs(x - W / 2) / (W / 2))
            assert roof_here <= gable_top(s, pts, x) + 1e-6 or s["gable"] == "hals", (s["gable"], x)

    all_open = openings + gable_openings
    cut = [] if lod == 2 else [(a, z0_, c, z1_) for _, a, z0_, c, z1_ in all_open]
    body = [(0, 0), (W, 0), (W, Hb), (0, Hb)] if s["gable"] != "lijst" else [(0, 0), (W, 0), (W, Hb + 0.42), (0, Hb + 0.42)]
    if lod == 2 and s["gable"] != "lijst":   # LOD2: body and gable in one outline
        full = body[:2] + [(W, Hb)] + [(x, Hb + zz) for x, zz in _ccw_top(pts, W)] + [(0, Hb)]
        out.append(outline_wall(f"Facade_{tag}", full, wall_m, coll, ox))
    else:
        out.append(outline_wall(f"Facade_{tag}", body, wall_m, coll, ox, cutters=[c for c in cut if c[1] < Hb]))
        if pts:
            gcut = [(a, z0_ - Hb, c, z1_ - Hb) for a, z0_, c, z1_ in cut if z0_ >= Hb]
            gpts = [(x, Hb + zz) for x, zz in pts]
            out.append(outline_wall(f"Gable_{tag}", gpts, wall_m, coll, ox,
                                    cutters=[(a, z0_ + Hb, c, z1_ + Hb) for a, z0_, c, z1_ in gcut]))
            if lod < 2 and s["gable"] in ("tuit", "klok", "hals"):
                cp = pts if s["gable"] != "hals" else [pt for pt in pts if pt[1] > 0.5]
                out += coping(f"Coping_{tag}", ox, cp, Hb, mats["stone"], coll, skip_flat=s["gable"] != "klok")
                if s["gable"] == "tuit":   # sandstone top piece with a ball
                    tz = Hb + max(zz for _, zz in pts)
                    out.append(bs.slab(f"Top_{tag}", (ox + W / 2 - 0.22, -0.08, tz - 0.05), (ox + W / 2 + 0.22, WALL,
                                                                                          tz + 0.25), mats["stone"],
                                       bevel=0.01, coll=coll))
                    out.append(bs.lathe(f"Ball_{tag}", [(0, 0), (0.06, 0), (0.12, 0.08), (0.12, 0.16), (0.05, 0.27),
                                                         (0, 0.28)], mats["stone"], (ox + W / 2, WALL / 2 - 0.04,
                                                                                     tz + 0.25), segs=24, coll=coll))
    if lod == 0:
        for o in out:
            if o.name.startswith(("Facade_", "Gable_")):
                sub = o.modifiers.new("Dice", "SUBSURF")
                sub.subdivision_type, sub.use_adaptive_subdivision = "SIMPLE", True
                sub.adaptive_pixel_size = 2.0
    # plinth of blue stone across the front (stops at the door)
    low = [o for o in openings if o[0] == "shop" and o[2] < PLINTH]     # a low winkelpui breaks the plinth
    for k, (pa, pc) in enumerate([(0.0, low[0][1]), (low[0][3], W)] if low else [(0.0, W)]):
        out.append(bs.slab(f"Plinth_{tag}{'_' * k}", (ox + pa, -0.03, 0.0), (ox + pc, 0.02, PLINTH - 0.05), mats["blue"],
                           coll=coll)
                   if lod == 2 else bs.slab(f"Plinth_{tag}{'_' * k}", (ox + pa, -0.03, PLINTH - 0.08), (ox + pc, 0.0, PLINTH),
                                            mats["blue"], bevel=0.004, coll=coll))

    # side walls and body behind the facade (seen above lower neighbours) and the roof
    # (niveau 6: body=False, the real building volume and roof come from 3DBAG)
    top_body = Hb + (0.42 if s["gable"] == "lijst" else 0.0)
    has_body = s.get("body", True)
    hollow = s.get("hollow", False)     # stad stap 3: an enterable house, the caller builds the inside
    if has_body and not hollow:
        out.append(bs.slab(f"Body_{tag}", (ox + 0.01, WALL + ROOM + 0.05, 0.0), (ox + W - 0.01, DEPTH, top_body), wall_m,
                       coll=coll))
    for k, (a, c) in enumerate(((0.0, 0.12), (W - 0.12, W))):
        out.append(bs.slab(f"Side_{tag}_{k}", (ox + a, WALL, 0.0), (ox + c, DEPTH if hollow else WALL + ROOM + 0.06, top_body), wall_m,
                           coll=coll))
    if s["gable"] == "lijst":
        # cornice houses mostly have dark (glazed or weathered) tiles; gable houses keep the red pantiles
        if has_body:
            out.append(saddle_roof(f"Roof_{tag}", ox, W, Hb + 0.42, 3.2, mats["roof_dark"], coll, along="x", y0=0.3))
        if s.get("portiek"):
            # 1930s: no wooden cornice but a brick parapet with a concrete coping, and concrete bands at every floor
            out.append(bs.slab(f"Coping_{tag}", (ox - 0.03, -0.05, Hb + 0.42), (ox + W + 0.03, WALL + 0.02, Hb + 0.50),
                               mats["stone"], bevel=0.005, coll=coll))
            zf = 0.0
            for h in floors[:-1]:
                zf += h
                out.append(bs.slab(f"Band_{tag}_{zf:.1f}", (ox, -0.035, zf - 0.12), (ox + W, 0.0, zf + 0.02),
                                   mats["stone"], coll=coll))
        else:
            out += cornice(f"Cornice_{tag}", ox, W, Hb, frame_m, coll, lod)
    elif has_body:
        out.append(saddle_roof(f"Roof_{tag}", ox, W, Hb, ridge, mats["roof"], coll))
    elif s.get("plug"):
        # niveau 7 (Rafi: "gap between the front and the roof"): without a body, a short roof runs back from the gable
        # into the 3DBAG volume and a brick back wall closes it, so there is never sky between gable and roof
        out.append(saddle_roof(f"Roof_{tag}", ox, W, Hb, ridge, mats["roof"], coll, depth=s["plug"]))
        out.append(outline_wall(f"Back_{tag}", [(0, Hb), (W, Hb), (W / 2, Hb + ridge)], wall_m, coll, ox,
                                y0=s["plug"] - WALL))

    # windows, door, hatch (LOD2: painted quads)
    for kind, a, z0_, c, z1_ in all_open:
        nm = f"{kind}_{tag}_{len(out)}"
        if lod == 2:
            q = pane(nm, ox, a, z0_, c, z1_, -0.004, mats["far"] if kind != "door" else door_m, coll)
            uvl = q.data.uv_layers["UVMap"]
            for d, uv in zip(uvl.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
                d.uv = uv
            q.color = (*s["frame"], 1.0)
            out.append(q)
        elif kind == "win":
            out += sash_window(nm, ox, a, z0_, c, z1_, s, frame_m, mats, coll, rng, lod)
        elif kind == "cellar":
            out += frame_ring(nm, ox, a, z0_, c, z1_, 0.08, 0.16, 0.06, frame_m, coll)
            out.append(pane(nm + "_g", ox, a + 0.06, z0_ + 0.06, c - 0.06, z1_ - 0.06, 0.12, mats["glass"], coll))
            if not s.get("hollow"):
                out.append(pane(nm + "_r", ox, a, z0_, c, z1_, 0.6, mats["room"], coll))
        elif kind == "shop":
            out += shopfront(nm, ox, a, z0_, c, z1_, s, frame_m, door_m, mats, coll, rng, lod)
        elif kind == "door":
            out += front_door(nm, ox, a, z0_, c, z1_, s, frame_m, door_m, mats, coll, rng, lod)
        elif kind == "hatch":
            out += hatch(nm, ox, a, z0_, c, z1_, frame_m, door_m, mats, coll, lod)
    # roof furniture: chimneys (most houses), dormers on cornice houses, wall anchors on every floor
    if s.get("chimney") and has_body:
        cx = W * rng.choice((0.28, 0.72))
        if s["gable"] == "lijst":
            zr = Hb + 0.42 + 3.2 * (4.5 / 6.0)
            out += chimney(f"Chimney_{tag}", ox, cx, 4.5, zr - 0.3, Hb + 0.42 + 3.2 + 0.8, wall_m, mats["blue"], coll)
        else:
            zr = Hb + ridge * (1 - abs(cx - W / 2) / (W / 2))
            out += chimney(f"Chimney_{tag}", ox, cx, 4.0, Hb if hollow else zr - 0.3, Hb + ridge + 0.9, wall_m, mats["blue"], coll)
    if s.get("dormer") and s["gable"] == "lijst" and lod < 2 and has_body:
        out += dormer(f"Dormer_{tag}", ox, W / 2, Hb + 0.42, frame_m, mats["roof_dark"], mats, coll, rng, lod)
    if lod == 0:
        out += anchors(f"Anchor_{tag}", ox, W, floors, mats["iron"], coll, rng)
    if lod < 2:
        for kind, a, z0_, c, z1_ in all_open:
            if kind in ("win", "door", "hatch"):
                out.append(strek(f"Strek_{tag}_{len(out)}", ox, a - 0.06, c + 0.06, z1_, wall_m, coll))
    if lod < 2 and s["gable"] != "lijst":
        out += hoist_beam(f"Beam_{tag}", ox, W / 2, beam_z, wood_m, mats["iron"], coll, lod)
    if lod == 0 and s["gable"] == "hals":
        xn0 = min(x for x, _ in pts)
        xn1 = max(x for x, _ in pts)
        h = ridge * xn0 / (W / 2) + 0.35
        out.append(klauwstuk(f"Klauw_{tag}_l", ox, 0.0, xn0, Hb, h, False, mats["stone"], coll))
        out.append(klauwstuk(f"Klauw_{tag}_r", ox, xn1, W, Hb, h, True, mats["stone"], coll))
        hn = sorted(zz for _, zz in pts)[-2]
        out.append(bs.slab(f"Cap_{tag}", (ox + xn0 - 0.08, -0.06, Hb + hn - 0.10), (ox + xn1 + 0.08, WALL, Hb + hn),
                           mats["stone"], bevel=0.006, coll=coll))
    if lod == 0 and s["gable"] == "trap":
        # stone copings on every step
        for (xa, za), (xb, zb) in zip(pts, pts[1:] + pts[:1]):
            if abs(za - zb) < 1e-6 and za > 0.01:
                out.append(bs.slab(f"Coping_{tag}_{len(out)}", (ox + min(xa, xb) - 0.03, -0.04, Hb + za),
                                   (ox + max(xa, xb) + 0.03, WALL + 0.02, Hb + za + 0.07), mats["stone"], bevel=0.005,
                                   coll=coll))
    weather_facade.age = s.get("age", 0.55)       # every house its own age (N6 round 2: "too perfect")
    weather_facade(out, wall_m, rng)
    # Amsterdam facades lean forward ("op vlucht" built, 1-3 % out of plumb): tilt the house about its foot line
    lean = rng.uniform(0.3, 1.4)
    piv = bpy.data.objects.new(f"House_{tag}", None)
    coll.objects.link(piv)
    piv.location = (ox, 0.0, 0.0)
    for o in out:
        if o.parent is None:
            o.parent = piv
            o.matrix_parent_inverse = Matrix.Translation((-ox, 0.0, 0.0))   # matrix_world is not updated yet
    tilt = rng.uniform(-0.12, 0.12)
    if s.get("hollow"):       # floors and stairs inside must stay level (the neighbours still lean)
        lean = tilt = 0.0
    piv.rotation_euler.x = math.radians(lean)     # positive about x: the top moves towards -y, the street
    piv.rotation_euler.y = math.radians(tilt)     # settled foundations: a slight sideways tilt
    return out


def strek(name, ox, x0, x1, z, mat, coll, h=0.21):
    """Lintel of bricks on end (strek): a band one brick-length high above the opening, bricks standing upright
    (the brick texture with its UVs turned 90 degrees), 3 mm proud of the wall."""
    o = bs.slab(name, (ox + x0, -0.003, z), (ox + x1, 0.02, z + h), mat, coll=coll)
    uvl = o.data.uv_layers["UVMap"]
    for d in uvl.data:
        d.uv = (d.uv.y * 1.0 + 0.37, d.uv.x)
    return o


def _ccw_top(pts, W):
    """The top chain of a gable outline from the right base corner back to the left one (drops the base edge)."""
    if (W, 0) in pts:                                   # tuit, trap: the base is the full width
        return pts[pts.index((W, 0)) + 1:]
    return [pts[1]] + pts[2:] + [pts[0]]                # hals: neck from its right foot to its left foot


def tri_count(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    n = 0
    for o in objs:
        if o.type not in ("MESH", "CURVE"):
            continue
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        n += len(me.loop_triangles)
        o.evaluated_get(dg).to_mesh_clear()
    return n


# ---------------------------------------------------------------------------- round 2: age, irregularity, roofs, details


def weather_facade(objs, wall_m, rng):
    """The niveau 3 aging layer on everything of the house (rain streaks under sills and on the wall, dirt in recesses
    and the splash zone, worn paint on frame edges) plus brick repairs and sun bleaching on the wall material."""
    skip = ("Gevel_glass", "Gevel_window_far", "Gevel_room", "Gevel_curtain")
    mats = {sl.material for o in objs if o.type in ("MESH", "CURVE") for sl in o.material_slots if sl.material}
    for m in mats:
        if m.name.startswith(skip) or m.get("glass") or m.get("noage") or "AGE" in m.node_tree.nodes:
            continue
        age.wrap_material(m)
        a = getattr(weather_facade, "age", 0.55)
        age.set_age(m, a, moss=0.0, rain=0.25 + 0.6 * a, grey=0.0, fresh=0.0)
    seed = rng.uniform(0, 100)

    def repairs(g, col, rough, nrm):
        pos = g.n("NewGeometry").outputs["Position"]
        p = g.n("VectorMath", {0: pos, 1: (seed, seed * 0.7, 0.0)}, operation="ADD").outputs[0]
        # repointed / replaced patches: blocky areas (noise on a coarse, stretched grid) slightly lighter or redder
        blk = g.n("VectorMath", {0: p, 1: (1.6, 1.6, 3.2)}, operation="MULTIPLY").outputs[0]
        flo = g.n("VectorMath", {0: blk}, operation="FLOOR").outputs[0]
        patch = g.ramp(g.n("TexWhiteNoise", {"Vector": flo}, noise_dimensions="3D").outputs["Value"], 0.86, 0.9)
        col = g.mix(g.math("MULTIPLY", patch, 0.5), col,
                    g.n("HueSaturation", {"Color": col, "Value": 1.18, "Saturation": 0.9}).outputs[0])
        # large soft variation of the whole wall (sun-bleached top, damp foot)
        z = g.n("SeparateXYZ", {0: pos}).outputs[2]
        big = g.ramp(g.noise(p, 0.35, detail=3.0), 0.3, 0.7, 0.88, 1.10)
        top = g.ramp(z, 6.0, 16.0, 1.0, 1.08)
        col = g.n("VectorMath", {0: col, "Scale": g.math("MULTIPLY", big, top)}, operation="SCALE").outputs[0]
        return col, rough, nrm
    bs.color_layer(wall_m, repairs)
    if not wall_m.name.startswith("Stucco"):
        brick_detail(wall_m, rng)


def brick_detail(m, rng):
    """Old brickwork up close: every brick its own shade (the scan's own brick-to-brick variation, stretched 1.7x),
    joints worn back and dark with dirt, now and then a spalled (frost-damaged) brick face, and the joints really
    recessed through displacement (set up by build(): adaptive subdivision on the wall)."""
    nt = m.node_tree
    disp_img = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and "_disp_" in n.image.name)
    dnode = next(n for n in nt.nodes if n.type == "DISPLACEMENT")

    def fn(g, col, rough, nrm):
        h = g.n("SeparateColor", {0: disp_img.outputs[0]}).outputs[0]
        pos = g.n("NewGeometry").outputs["Position"]
        bw = g.n("RGBToBW", {0: col}).outputs[0]
        # spread around the wall's mean shade: bricks that were a bit dark get darker, light ones lighter
        spread = g.math("ADD", 1.0, g.math("MULTIPLY", g.math("SUBTRACT", bw, 0.16), 2.2))
        col = g.n("VectorMath", {0: col, "Scale": g.math("MAXIMUM", spread, 0.55)}, operation="SCALE").outputs[0]
        col = g.n("HueSaturation", {"Color": col, "Saturation": 1.12}).outputs[0]
        joint = g.ramp(h, 0.31, 0.25)
        dirty = g.math("MULTIPLY", joint, g.ramp(g.noise(pos, 3.0, detail=4.0), 0.3, 0.7, 0.35, 0.8))
        col = g.mix(dirty, col, (0.035, 0.032, 0.028))
        spall = g.math("MULTIPLY", g.ramp(g.noise(pos, 9.0, detail=3.0), 0.72, 0.76), g.math("SUBTRACT", 1.0, joint))
        col = g.mix(g.math("MULTIPLY", spall, 0.7), col,
                    g.n("HueSaturation", {"Color": col, "Value": 1.25, "Saturation": 0.8}).outputs[0])
        rough = g.mix(g.math("MAXIMUM", joint, spall), rough, 0.97, "FLOAT")
        return col, rough, nrm
    bs.color_layer(m, fn)
    # displacement height: joints 6 mm further back, spalled patches 4 mm, on top of the scan's own relief
    g = bs.matlib.G(nt)
    src = dnode.inputs["Height"].links[0].from_socket if dnode.inputs["Height"].is_linked else dnode.inputs["Height"].default_value
    h = g.n("SeparateColor", {0: disp_img.outputs[0]}).outputs[0]
    pos = g.n("NewGeometry").outputs["Position"]
    joint = g.ramp(h, 0.31, 0.25)
    spall = g.math("MULTIPLY", g.ramp(g.noise(pos, 9.0, detail=3.0), 0.72, 0.76), g.math("SUBTRACT", 1.0, joint))
    newh = g.math("SUBTRACT", src, g.math("ADD", g.math("MULTIPLY", joint, 0.6), g.math("MULTIPLY", spall, 0.4)))
    g.feed(dnode.inputs["Height"], newh)
    m.displacement_method = "BOTH"


def anchors(name, ox, W, floors, iron, coll, rng):
    """Wall anchors (gevelankers): wrought-iron ties at every floor beam, near both sides and on some piers."""
    out = []
    z = 0.0
    for f, h in enumerate(floors[:-1]):
        z += h
        xs = [0.32, W - 0.32] + ([W / 2] if W > 6.5 and rng.random() < 0.6 else [])
        for x in xs:
            zz = z - 0.12 + rng.uniform(-0.03, 0.03)
            out.append(bs.slab(f"{name}_{f}_{x:.1f}", (ox + x - 0.016, -0.018, zz - 0.20), (ox + x + 0.016, 0.0, zz + 0.20),
                               iron, coll=coll))
            out.append(bs.slab(f"{name}_{f}_{x:.1f}h", (ox + x - 0.05, -0.022, zz - 0.012), (ox + x + 0.05, -0.016,
                                                                                           zz + 0.012), iron, coll=coll))
    return out


def coping(name, ox, pts, zb, mat, coll, skip_flat=True, t=0.09, over=0.05):
    """Stone coping along the sloped and curved edges of a gable outline (afdekking): a slab per edge segment,
    sitting on the edge, sticking out a little in front."""
    out = []
    n = len(pts)
    for i in range(n):
        (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
        if (abs(z0) < 1e-6 and abs(z1) < 1e-6) or (skip_flat and abs(z1 - z0) < 1e-6) or abs(x1 - x0) < 1e-6 and \
                skip_flat:
            continue
        L = math.hypot(x1 - x0, z1 - z0)
        ang = math.atan2(z1 - z0, x1 - x0)
        bm = bmesh.new()
        r = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(L + 0.04, WALL + over + 0.02, t), verts=r["verts"])
        bmesh.ops.translate(bm, vec=(0, 0, t / 2), verts=r["verts"])
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(-ang, 3, "Y"), verts=r["verts"])
        bmesh.ops.translate(bm, vec=(ox + (x0 + x1) / 2, (WALL - over) / 2 - 0.01, zb + (z0 + z1) / 2), verts=r["verts"])
        bs.uv_world(bm)
        out.append(bs.mesh_obj(f"{name}_{i}", bm, mat, coll))
    return out


def chimney(name, ox, x, y, z0, z1, brick, cap_mat, coll):
    out = [bs.slab(name, (ox + x - 0.28, y - 0.36, z0), (ox + x + 0.28, y + 0.36, z1), brick, coll=coll),
           bs.slab(name + "_cap", (ox + x - 0.33, y - 0.41, z1), (ox + x + 0.33, y + 0.41, z1 + 0.08), cap_mat,
                   bevel=0.01, coll=coll)]
    for k in (-1, 1):
        out.append(bs.lathe(f"{name}_pot{k}", [(0, 0), (0.09, 0), (0.08, 0.32), (0.10, 0.34), (0.10, 0.38), (0, 0.38)],
                            cap_mat, (ox + x, y + k * 0.18, z1 + 0.08), segs=16, coll=coll))
    return out


def dormer(name, ox, xc, Hz, frame_m, roof_m, mats, coll, rng, lod):
    """Dakkapel on the front plane of a lijst roof (roof rises 3.2 m over 6 m from y = 0 at height Hz)."""
    w, h = rng.uniform(1.4, 2.0), 1.45
    yd = 1.1
    zr = Hz + 3.2 * (yd / 6.0)
    depth = h / (3.2 / 6.0) + 0.2
    out = [bs.slab(name + "_front", (ox + xc - w / 2, yd, zr - 0.1), (ox + xc + w / 2, yd + 0.08, zr + h), frame_m,
                   coll=coll),
           bs.slab(name + "_cheekL", (ox + xc - w / 2, yd, zr - 0.1), (ox + xc - w / 2 + 0.06, yd + depth, zr + h),
                   frame_m, coll=coll),
           bs.slab(name + "_cheekR", (ox + xc + w / 2 - 0.06, yd, zr - 0.1), (ox + xc + w / 2, yd + depth, zr + h),
                   frame_m, coll=coll),
           bs.slab(name + "_roof", (ox + xc - w / 2 - 0.08, yd - 0.12, zr + h), (ox + xc + w / 2 + 0.08, yd + depth,
                                                                                    zr + h + 0.08), roof_m, coll=coll)]
    # window in the front: cut by putting the frame + glass + dark room on top of the front board (it is wood anyway)
    wx0, wx1, wz0, wz1 = xc - w / 2 + 0.15, xc + w / 2 - 0.15, zr + 0.15, zr + h - 0.15
    out += frame_ring(name + "_kozijn", ox, wx0, wz0, wx1, wz1, yd - 0.03, yd + 0.01, 0.07, frame_m, coll)
    out.append(pane(name + "_glass", ox, wx0 + 0.07, wz0 + 0.07, wx1 - 0.07, wz1 - 0.07, yd - 0.012, mats["winglass"], coll,
                    window_uv(wx0 + 0.07, wz0 + 0.07, wx1 - 0.07, wz1 - 0.07, name)))
    out.append(pane(name + "_room", ox, wx0 + 0.07, wz0 + 0.07, wx1 - 0.07, wz1 - 0.07, yd - 0.006, mats["room"], coll))
    return out


def shopfront(name, ox, x0, z0, x1, z1, s, frame_m, door_m, mats, coll, rng, lod):
    """Winkelpui: a wide glazed front on the ground floor, wooden stallriser below, fascia board above, mullions.
    A typed shop (s["shop_type"], winkels.py) also gets its own glazed door in a recessed portiek at the far end."""
    out = frame_ring(name + "_kozijn", ox, x0, z0, x1, z1, 0.08, 0.20, 0.10, frame_m, coll)
    zt = z1 - 0.55       # transom bar with small upper lights
    dx = None            # the shop door's span (local x), away from the house door
    if s.get("shop_type") and x1 - x0 > 2.2:
        dx = (x1 - 1.15, x1 - 0.1) if s.get("door_side", 0) == 0 else (x0 + 0.1, x0 + 1.15)
    spans = [(x0, x1)] if not dx else [(x0, dx[0]), (dx[1], x1)]
    shop_glass = mats["shopglass"] if s.get("shop_type") else mats["glass"]
    spans = [(a, c) for a, c in spans if c - a > 0.05]
    for si, (a, c) in enumerate(spans):
        n = max(1, round((c - a) / 1.1))
        for k in range(1, n):
            xm = a + (c - a) * k / n
            out.append(bs.slab(f"{name}_mul{si}{k}", (ox + xm - 0.04, 0.08, z0 + 0.1), (ox + xm + 0.04, 0.2, zt), frame_m,
                               grain=2, bevel=0.003, coll=coll))
        out.append(pane(f"{name}_glass{si}", ox, max(a, x0 + 0.1), z0 + 0.1, min(c, x1 - 0.1), zt, 0.14, shop_glass, coll))
    nu = max(2, round((x1 - x0) / 1.1))
    for k in range(1, nu):      # upper lights over the whole width
        xm = x0 + (x1 - x0) * k / nu
        out.append(bs.slab(f"{name}_umul{k}", (ox + xm - 0.03, 0.08, zt), (ox + xm + 0.03, 0.2, z1 - 0.1), frame_m,
                           grain=2, bevel=0.003, coll=coll))
    out.append(pane(name + "_glassup", ox, x0 + 0.1, zt, x1 - 0.1, z1 - 0.1, 0.14, shop_glass, coll))
    out.append(bs.slab(name + "_transom", (ox + x0 + 0.1, 0.08, zt - 0.04), (ox + x1 - 0.1, 0.2, zt + 0.04), frame_m,
                       grain=0, bevel=0.003, coll=coll))
    # shop interior: lighter than a living room (white walls, shelves catch the light)
    room = mats.get("shop") or bs.simple("Gevel_shop", (0.25, 0.22, 0.18), 0.8, noise=0.5, scale=3.0)
    mats["shop"] = room
    out.append(pane(name + "_room", ox, x0, z0, x1, z1, WALL + 2.0, room, coll))
    if lod == 0 and not s.get("shop_type"):
        for k in range(3):   # shelves / goods silhouettes in the window
            zz = z0 + 0.5 + k * 0.55
            out.append(bs.slab(f"{name}_shelf{k}", (ox + x0 + 0.2, WALL + 0.6, zz), (ox + x1 - 0.2, WALL + 0.9, zz + 0.03),
                               door_m, coll=coll))
    # stallriser (wooden panel under the glass, down to the pavement under a low pui) and fascia
    rb = 0.0 if z0 < PLINTH else PLINTH
    for si, (a, c) in enumerate(spans):
        out.append(bs.slab(f"{name}_riser{si}", (ox + a, 0.02, rb), (ox + c, 0.12, z0 + 0.1), frame_m, bevel=0.004, coll=coll))
    out.append(bs.slab(name + "_fascia", (ox + x0 - 0.1, -0.06, z1), (ox + x1 + 0.1, 0.02, z1 + 0.42), door_m, bevel=0.006,
                       coll=coll))
    if dx:
        out += shop_door(name + "_deur", ox, dx[0], dx[1], zt, frame_m, mats, coll)
    if s.get("shop_type") and lod == 0:   # stadsaudit 09-12: the shop's own lettering, signs, display, pavement stuff
        import winkels
        disp = spans[0] if not dx or s.get("door_side", 0) == 0 else spans[-1]
        out += winkels.dress(s["shop_type"], name, ox, x0, z0, x1, z1, s, mats, coll, rng, disp=disp)
    return out


def shop_door(name, ox, a, c, zt, frame_m, mats, coll, R=0.85, step=0.12):
    """Recessed shop entrance (portiek): glass cheeks, a blue-stone floor at the pavement, a glazed door with a push bar."""
    steel = mats.get("steel") or bs.simple("Gevel_steel", (0.6, 0.6, 0.6), 0.25, metallic=1.0)
    mats["steel"] = steel
    out = [bs.slab(name + "_vloer", (ox + a, -0.02, 0.0), (ox + c, R + 0.05, step), mats["blue"], bevel=0.004, coll=coll),
           bs.slab(name + "_plafond", (ox + a, 0.14, zt - 0.06), (ox + c, R, zt), frame_m, coll=coll)]
    for k, x in enumerate((a, c)):          # glass cheeks: the display windows turn the corner into the portiek
        x += 0.02 if k == 0 else -0.02
        out.append(bs.slab(f"{name}_wang{k}", (ox + x - 0.004, 0.14, step), (ox + x + 0.004, R, zt), mats["glass"], coll=coll))
        out.append(bs.slab(f"{name}_post{k}", (ox + x - 0.04, 0.08, step), (ox + x + 0.04, 0.2, zt), frame_m, grain=2,
                           bevel=0.003, coll=coll))
    out += frame_ring(name + "_kozijn", ox, a + 0.02, step, c - 0.02, zt - 0.06, R, R + 0.08, 0.06, frame_m, coll)
    da, dc = a + 0.08, c - 0.08
    out += frame_ring(name + "_blad", ox, da, step + 0.01, dc, zt - 0.13, R + 0.01, R + 0.06, 0.09, frame_m, coll)
    out.append(pane(name + "_glas", ox, da + 0.09, step + 0.3, dc - 0.09, zt - 0.22, R + 0.035, mats["glass"], coll))
    out.append(bs.slab(name + "_onder", (ox + da + 0.09, R + 0.015, step + 0.1), (ox + dc - 0.09, R + 0.055, step + 0.3),
                       frame_m, coll=coll))
    out.append(bs.slab(name + "_greep", (ox + dc - 0.18, R - 0.05, step + 0.75), (ox + dc - 0.15, R - 0.02, step + 1.35),
                       steel, bevel=0.008, coll=coll))
    return out
