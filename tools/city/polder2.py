"""Polder v3 (Rafi 05-12: "te leeg, 1 grasveld, niet realistisch"): a review piece of the countryside round the city,
600 x 500 m, the way it looks just outside Amsterdam/Haarlem (Waterland, Haarlemmermeer):

- long narrow parcels between ditches every 100 m, each its own use: grazed pasture, a fresh mown field with hay rows,
  a field of wrapped silage bales, maize, a ploughed clay field; cross fences with field gates (landhek) and dams;
- grass from real scans (ambientCG Grass001-003 for pasture, Grass005 + withered_grass for mown), blended by
  world-space noise so no field is one flat colour; real grass blades near the cameras (groen.meadow);
- a narrow country road (polderweg) with pollard willows (knotwilgen), a roadside ditch with reeds, barbed-wire
  fences on wooden posts;
- a farmyard: the approved farmhouse + barn (rand_models), a modern cow shed, a silage clamp, bales, trees round
  the yard (erfbeplanting).

Run: python tools/city/polder2.py -- [--samples 32] [--res 1600x900] [--views weg,hek,lucht]
     ... -- --full --views overzicht,n201,dijkweg,oost,boer,dieren,wortel,wortel2: the whole ring (polder_full.py)
Writes renders/stad/polder/<view>.png. Review render only (Unreal comes after Rafi's OK).
"""
import argparse
import math
import pathlib
import random
import sys

import bpy  # noqa: I001
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import rand_models as rmo  # noqa: E402
from rand_models import rm, st, groen, bs, sp, prism, _curve, mat  # noqa: E402

TEX = rm.ROOT / "assets" / "textures"
X0, X1 = 0.0, 600.0                  # the piece: road along x at y = -12, parcels north of it up to y = 500
ROAD_Y, ROAD_W = -12.0, 4.6
DITCHES = (0.0, 100.0, 200.0, 300.0, 400.0)
HALF, BED, WL = 2.2, -0.85, -0.45     # ditch half width (bank top), bed, water level


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--views", default="weg,hek,lucht")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--full", action="store_true", help="the whole polder round the v2 city (polder_full.py)")
    ap.add_argument("--tiles", default="", help="--full only: export these 100 m tiles for Unreal (keys i_j, or 'auto' = "
                                                "the two test tiles) instead of rendering (polder_export.py)")
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------- ground materials
def _img(nt, path, cs, vec):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(path), check_existing=True)
    t.image.colorspace_settings.name = cs
    t.interpolation = "Cubic"
    nt.links.new(vec, t.inputs["Vector"])
    return t


def _set(tex):
    d = TEX / tex
    f = lambda k: next(p for p in d.iterdir() if k in p.name.lower())  # noqa: E731
    return f("diff"), f("nor"), f("rough")


def field_mat(name, layers, size=2.0, macro=35.0, tint=(1, 1, 1), stripes=0.0, hue_var=0.04, sat=1.0):
    """Ground from real scans: layers = [(texture, weight)], blended by large world-space noise (macro m) so a field
    has lighter and darker, lusher and thinner patches, plus a slow tint drift; stripes > 0 adds mowing stripes
    along x (every 6 m, the width of a mower) of that strength. Textures tile every `size` m, rotated per layer."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    col = rough = nor = None
    for i, (tex, w) in enumerate(layers):
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / size, 1 / size, 1 / size)
        mp.inputs["Rotation"].default_value = (0, 0, 0.7 * i)
        L.new(tc.outputs["Object"], mp.inputs["Vector"])
        dp, np_, rp = _set(tex)
        cd, cn, cr = (_img(nt, dp, "sRGB", mp.outputs[0]), _img(nt, np_, "Non-Color", mp.outputs[0]),
                      _img(nt, rp, "Non-Color", mp.outputs[0]))
        if col is None:
            col, rough, nor = cd.outputs[0], cr.outputs[0], cn.outputs[0]
            continue
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.0 / macro * (1 + 0.6 * i)
        nz.inputs["Detail"].default_value = 6.0
        nz.inputs["Roughness"].default_value = 0.6
        L.new(tc.outputs["Object"], nz.inputs["Vector"])
        mr = N.new("ShaderNodeMapRange")          # weight: share of this layer
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.5 - 0.25 * w, 0.75 - 0.25 * w
        L.new(nz.outputs["Fac"], mr.inputs["Value"])
        for a, bb, kind in ((col, cd.outputs[0], "RGBA"), (rough, cr.outputs[0], "FLOAT"), (nor, cn.outputs[0], "RGBA")):
            mx = N.new("ShaderNodeMix")
            mx.data_type = kind
            L.new(mr.outputs[0], mx.inputs["Factor"])
            L.new(a, mx.inputs[6 if kind == "RGBA" else 2])
            L.new(bb, mx.inputs[7 if kind == "RGBA" else 3])
            out = mx.outputs[2 if kind == "RGBA" else 0]
            if a is col:
                col = out
            elif a is rough:
                rough = out
            else:
                nor = out
    # slow drift in hue and value over tens of metres (wetter, more manured, more trodden spots)
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.0 / (macro * 1.7)
    nz.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    hs = N.new("ShaderNodeHueSaturation")
    hue = N.new("ShaderNodeMapRange")
    hue.inputs["To Min"].default_value, hue.inputs["To Max"].default_value = 0.5 - hue_var, 0.5 + hue_var
    L.new(nz.outputs["Fac"], hue.inputs["Value"])
    L.new(hue.outputs[0], hs.inputs["Hue"])
    val = N.new("ShaderNodeMapRange")
    val.inputs["To Min"].default_value, val.inputs["To Max"].default_value = 0.9, 1.06
    hs.inputs["Saturation"].default_value = sat
    L.new(nz.outputs["Color"], val.inputs["Value"])
    if stripes:
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(tc.outputs["Object"], sep.inputs[0])
        sw = N.new("ShaderNodeMath")
        sw.operation = "PINGPONG"
        sw.inputs[1].default_value = 6.0
        L.new(sep.outputs[1], sw.inputs[0])
        st_ = N.new("ShaderNodeMapRange")
        st_.inputs["From Max"].default_value = 6.0
        st_.inputs["To Min"].default_value, st_.inputs["To Max"].default_value = 1.0 - stripes, 1.0 + stripes
        st_.interpolation_type = "STEPPED"
        st_.inputs["Steps"].default_value = 1.0
        L.new(sw.outputs[0], st_.inputs["Value"])
        vm = N.new("ShaderNodeMath")
        vm.operation = "MULTIPLY"
        L.new(val.outputs[0], vm.inputs[0])
        L.new(st_.outputs[0], vm.inputs[1])
        val = vm
    L.new(val.outputs[0], hs.inputs["Value"])
    L.new(col, hs.inputs["Color"])
    tn = N.new("ShaderNodeMix")
    tn.data_type, tn.blend_type = "RGBA", "MULTIPLY"
    tn.inputs["Factor"].default_value = 1.0
    L.new(hs.outputs[0], tn.inputs[6])
    tn.inputs[7].default_value = (*tint, 1)
    L.new(tn.outputs[2], b.inputs["Base Color"])
    rr = N.new("ShaderNodeMapRange")              # grass and soil never shine: keep the sky out of the fields
    rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = 0.82, 1.0
    L.new(rough, rr.inputs["Value"])
    L.new(rr.outputs[0], b.inputs["Roughness"])
    nm = N.new("ShaderNodeNormalMap")
    L.new(nor, nm.inputs["Color"])
    L.new(nm.outputs[0], b.inputs["Normal"])
    b.inputs["Specular IOR Level"].default_value = 0.08
    return m


def M():
    return dict(
        wei=field_mat("P_wei", [("Grass001", 0), ("Grass002", 0.4), ("Grass003", 0.1), ("grass_ground", -1.2)],
                      size=2.0, macro=28.0),
        wei2=field_mat("P_wei2", [("Grass002", 0), ("Grass001", 0.2), ("leafy_grass", -0.4)], size=2.0, macro=22.0,
                       tint=(0.95, 1.0, 0.92)),
        maai=field_mat("P_maai", [("Grass003", 0), ("Grass001", 0.6)], size=2.0, macro=30.0,
                       tint=(1.05, 1.05, 0.85), stripes=0.06),
        ver=field_mat("P_ver", [("Grass001", 0), ("Grass002", 0.7)], size=2.5, macro=120.0),
        akker=field_mat("P_akker", [("brown_mud_02", 0), ("farm_soil", 0.6)], size=3.0, macro=40.0,
                        tint=(0.86, 0.78, 0.60), hue_var=0.0, sat=0.75),
        berm=field_mat("P_berm", [("Grass003", 0), ("withered_grass", -0.3), ("Grass001", 0.2)], size=2.0, macro=8.0),
        slib=mat("P_slib", lambda n: bs.lib("slib", n)),
        asfalt=mat("P_asfalt", lambda n: bs.lib("asfalt", n, color=(0.62, 0.62, 0.60), dirt=0.6, wear=0.5)),
        hooi=field_mat("P_hooi", [("withered_grass", 0)], size=1.5, macro=6.0, tint=(0.85, 0.90, 0.62),
                       hue_var=0.0),
        paal=mat("P_paal", lambda n: bs.lib("hout_kaal", n, dirt=0.7)),
        draad=mat("P_draad", lambda n: bs.simple(n, (0.45, 0.45, 0.43), 0.5, metallic=0.8)),
        hek=mat("P_hek", lambda n: bs.simple(n, (0.62, 0.64, 0.63), 0.45, metallic=0.9, noise=0.25, scale=3.0)),
        folie=mat("P_folie", lambda n: bs.simple(n, (0.80, 0.82, 0.80), 0.30, noise=0.05)),
        folie_z=mat("P_folie_z", lambda n: bs.simple(n, (0.02, 0.02, 0.02), 0.25)),
    )


# ---------------------------------------------------------------------------- ground and ditches
def ditch_profile(y):
    """(y, z) across a ditch centred on y, bank top to bank top."""
    return [(y - HALF, 0.0), (y - 1.6, -0.25), (y - 0.7, BED + 0.05), (y, BED), (y + 0.7, BED + 0.05),
            (y + 1.6, -0.25), (y + HALF, 0.0)]


def ground(coll, m, rng):
    """Parcels between the ditches, each split along x into fields with their own use; returns the field list."""
    fields, banks = [], []
    for k, y in enumerate(DITCHES):
        prof = ditch_profile(y)
        banks.append(groen.strip(f"P_sloot{k}", prof, X0, X1, 4.0, m["berm"], coll))
        groen.strip(f"P_bed{k}", [(y - 0.9, BED + 0.02), (y + 0.9, BED + 0.02)], X0, X1, 50.0, m["slib"], coll)
        w = groen.strip(f"P_water{k}", [(y - 1.25, WL), (y + 1.25, WL)], X0, X1, 50.0, groen.ditch_water(f"P_water{k}"),
                        coll)
    uses = ["wei", "maai", "mais", "wei2", "balen", "wei", "akker", "wei2", "maai", "wei"]   # field 2 (by the gate): maize
    for j, (ya, yb) in enumerate(zip(DITCHES, DITCHES[1:] + (500.0,))):
        cuts = [X0]
        while cuts[-1] < X1 - 120:
            cuts.append(min(X1, cuts[-1] + rng.uniform(140, 320)))
        cuts[-1] = X1
        for i, (xa, xb) in enumerate(zip(cuts, cuts[1:])):
            use = uses[(j * 3 + i) % len(uses)]
            y0, y1 = ya + HALF, yb - (HALF if yb < 500 else 0.0)
            # cross-section slightly cambered (rugvormig): water runs off to the ditches
            prof = [(y0 + (y1 - y0) * t, 0.18 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 26)]
            mat_ = m["akker" if use == "akker" else "maai" if use in ("maai", "balen") else "wei2" if use == "wei2"
                     else "wei"]
            if use == "akker":                                     # ploughed: real furrows along x every 0.55 m
                prof = []
                yy = y0
                while yy < y1:
                    hump = 0.18 * math.sin(math.pi * (yy - y0) / (y1 - y0))
                    prof += [(yy, hump - 0.06), (yy + 0.2, hump + 0.08), (yy + 0.35, hump + 0.06)]
                    yy += 0.55
            o = groen.strip(f"P_veld{j}_{i}", prof, xa, xb, 6.0 if use != "akker" else (xb - xa) / 8, mat_, coll)
            fields.append(dict(use=use, x0=xa, x1=xb, y0=y0, y1=y1, obj=o))
    return fields, banks


def road(coll, m, rng):
    """Polderweg: 4.6 m of worn asphalt, no lines, grass verges, the farm side flat; the ditch at y = 0 on the
    field side (so the road is on a slight dike, 0.3 m up)."""
    y0, y1 = ROAD_Y - ROAD_W / 2, ROAD_Y + ROAD_W / 2
    groen.strip("P_weg", [(y0, 0.3), (y1, 0.3)], X0 - 200, X1 + 200, 10.0, m["asfalt"], coll)
    vz = groen.strip("P_berm_n", [(y1, 0.3), (y1 + 0.6, 0.28), (-HALF - 0.01, 0.0)], X0 - 200, X1 + 200, 4.0,
                     m["berm"], coll)
    vs = groen.strip("P_berm_z", [(-60.0, 0.0), (y0 - 3.0, 0.05), (y0 - 0.6, 0.28), (y0, 0.3)], X0 - 200, X1 + 200,
                     4.0, m["wei"], coll)
    return [vz, vs]


# ---------------------------------------------------------------------------- dressing
def knotwilg(name, base, rng, coll):
    """Pollard willow: a short, fat, often hollow and leaning trunk (1.8-2.6 m), a knobby head, and 40-70 straight
    young rods (2-4 years since the last cut) fanning up, with narrow grey-green leaves."""
    bark = sp.materials()["bark"]
    x, y = base
    H = rng.uniform(1.8, 2.6)
    r = rng.uniform(0.25, 0.4)
    lean = Vector((rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), 1)).normalized()
    top = Vector((x, y, 0.3)) + lean * H
    trunk = [(x, y, 0.1, r * 1.5), (x, y, 0.3, r * 1.2)]
    for t in (0.3, 0.6, 0.85, 1.0):
        c = Vector((x, y, 0.3)) + lean * H * t
        trunk.append((c.x + rng.uniform(-0.05, 0.05), c.y + rng.uniform(-0.05, 0.05), c.z, r * (1.0 + 0.4 * t)))
    rods, leaves = [], []
    L = rng.uniform(2.0, 3.8)
    for k in range(rng.randint(40, 70)):
        a = rng.uniform(0, 2 * math.pi)
        spread = rng.uniform(0.15, 0.6)
        d = Vector((math.cos(a) * spread, math.sin(a) * spread, 1)).normalized()
        p0 = top + Vector((math.cos(a) * r * 1.2, math.sin(a) * r * 1.2, rng.uniform(-0.1, 0.15)))
        ln = L * rng.uniform(0.6, 1.1)
        mid, tip = p0 + d * ln * 0.5, p0 + d * ln + Vector((0, 0, -0.15 * spread * ln))
        rods.append([(*p0, 0.025), (*mid, 0.015), (*tip, 0.005)])
        for t in np.linspace(0.25, 1.0, 26):                        # narrow leaves all along the upper rod
            q = p0 + (tip - p0) * t
            leaves.append(q + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), rng.uniform(-0.1, 0.1))))
    out = [_curve(name + "_stam", [trunk], bark, coll, res=4), _curve(name + "_tenen", rods, bark, coll, res=1)]
    out.append(leaf_cards(name + "_blad", leaves, coll, rng, (0.10, 0.16)))
    return out


def leaf_cards(name, pts, coll, rng, size):
    """One small leaf card (the street trees' leaf textures) at each point, randomly turned."""
    sp.leaf_cards(sp.materials(), coll)
    mats = [rmo.nb.hedge_leaf(i) for i in range(4)]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for p in pts:
        nn = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1))).normalized()
        a1 = nn.orthogonal().normalized()
        a2 = nn.cross(a1)
        h = rng.uniform(*size) / 2
        f = bm.faces.new([bm.verts.new(p + a1 * (sx * h) + a2 * (sy * h)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        f.material_index = rng.randrange(4)
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m_ in mats:
        me.materials.append(m_)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def fence(name, pts, coll, m, rng, gate_at=None):
    """Wooden posts every 3.5 m with 3 strands of barbed wire; gate_at = distance along the line of a 4 m
    galvanised five-bar field gate (landhek) with its own heavy posts."""
    (xa, ya), (xb, yb) = pts
    L = math.dist(pts[0], pts[1])
    ux, uy = (xb - xa) / L, (yb - ya) / L
    posts, wires = [], []
    t, runs, last = 0.0, [], 0.0
    while t <= L:
        if gate_at is not None and gate_at - 0.3 < t < gate_at + 4.3:
            if not runs or runs[-1][1] != gate_at:
                runs.append((last, gate_at))
            t = gate_at + 4.3
            last = t
            continue
        x, y = xa + ux * t, ya + uy * t
        lean = rng.uniform(-0.04, 0.04)
        posts.append([(x, y, -0.2, 0.05), (x + lean, y + lean, 1.15 + rng.uniform(-0.05, 0.05), 0.045)])
        t += 3.5 + rng.uniform(-0.3, 0.3)
    runs.append((last, L))
    for s0, s1 in runs:
        for z in (0.45, 0.75, 1.05):
            wires.append([(xa + ux * s0, ya + uy * s0, z, 0.002), (xa + ux * s1, ya + uy * s1, z - 0.03, 0.002)])
    out = [_curve(name + "_palen", posts, m["paal"], coll, res=1), _curve(name + "_draad", wires, m["draad"], coll,
                                                                              res=0)]
    if gate_at is not None:
        gx, gy = xa + ux * gate_at, ya + uy * gate_at
        out.append(_curve(name + "_hekpalen", [[(gx - ux * 0.2, gy - uy * 0.2, -0.3, 0.1), (gx - ux * 0.2, gy - uy * 0.2,
                                                 1.35, 0.1)], [(gx + ux * 4.2, gy + uy * 4.2, -0.3, 0.1),
                                                               (gx + ux * 4.2, gy + uy * 4.2, 1.35, 0.1)]],
                          m["paal"], coll, res=2))
        bars = []
        for z in (0.25, 0.48, 0.71, 0.94, 1.17):
            bars.append([(gx, gy, z, 0.022), (gx + ux * 4.0, gy + uy * 4.0, z, 0.022)])
        for s in (0.0, 4.0):
            bars.append([(gx + ux * s, gy + uy * s, 0.2, 0.025), (gx + ux * s, gy + uy * s, 1.2, 0.025)])
        bars.append([(gx, gy, 0.25, 0.018), (gx + ux * 2.0, gy + uy * 2.0, 1.17, 0.018)])   # the diagonal brace
        bars.append([(gx + ux * 2.0, gy + uy * 2.0, 0.25, 0.018), (gx + ux * 2.0, gy + uy * 2.0, 1.17, 0.018)])
        out.append(_curve(name + "_hek", bars, m["hek"], coll, res=1))
    return out


def dam(name, x, y, coll, m):
    """A field entrance over a ditch: an earth dam with a concrete pipe under it, 4.5 m wide."""
    prof = [(y - HALF - 1, 0.0), (y - HALF, 0.05), (y + HALF, 0.05), (y + HALF + 1, 0.0)]
    o = prism(name, [(p[0], p[1]) for p in prof] + [(y + HALF + 1, -1.0), (y - HALF - 1, -1.0)], x - 2.5, x + 2.5,
              m["berm"], coll)
    return o


def hay_lib():
    """Cut grass drying in the sun: the scanned grass clumps with their own 'Dead Amount' turned up (straw tips),
    as private copies so the living grass keeps its green."""
    if "G_hooi_dood" in bpy.data.collections:
        return bpy.data.collections["G_hooi_dood"]
    src = groen.variants("grass_medium_01", keep=("mid", "large"), key="hooi_src")
    lib = bpy.data.collections.new("G_hooi_dood")
    for o in src.objects:
        c = o.copy()
        c.data = o.data.copy()
        for ms in c.material_slots:
            mm = ms.material.copy()
            for nd in mm.node_tree.nodes:
                if nd.type == "GROUP":
                    for k, v in (("Dead Amount", 0.6), ("Value", 1.35), ("Saturation", 0.85)):
                        if k in nd.inputs:
                            nd.inputs[k].default_value = v
            ms.material = mm
        lib.objects.link(c)
    return lib


def hay_rows(f, coll, m, rng, cams):
    """Freshly turned hay in windrows (zwad) along x every 7 m, 1.2 m wide, 0.35 m high: a low ridge of hay-coloured
    ground with cut grass lying on it every which way (dense near the cameras)."""
    y = f["y0"] + 4.0
    n = 0
    near = groen.near(cams, 40.0, 160.0)
    while y < f["y1"] - 3.0:
        w = rng.uniform(-0.15, 0.15)
        prof = [(y - 0.6, 0.0), (y - 0.4 + w, 0.18), (y + w, 0.28 + rng.uniform(-0.04, 0.04)), (y + 0.4 + w, 0.18),
                (y + 0.6, 0.0)]
        ground = groen.strip(f"P_zwadgrond{n}", prof, f["x0"] + 6, f["x1"] - 6, 4.0, m["hooi"], coll)
        groen.scatter(f"P_zwadhooi{n}", ground, hay_lib(), lambda x, yy, z: 260.0 * near(x, yy), coll, seed=60 + n,
                      scale=(0.7, 1.1), tilt=1.2)
        n += 1
        y += 7.0
    return n


def bales(f, coll, m, rng, wrapped=True):
    """Round bales (1.25 m), wrapped in white (or black) film for silage: scattered where the baler dropped them, and
    a stack of two rows by the gate."""
    out = []
    film = m["folie"] if wrapped else m["hooi"]
    for k in range(rng.randint(18, 30)):
        x, y = rng.uniform(f["x0"] + 10, f["x1"] - 10), rng.uniform(f["y0"] + 6, f["y1"] - 6)
        out.append(_bale(f"P_baal{k}", (x, y), rng.uniform(0, 6.3), film, coll))
    for k in range(14):
        x = f["x0"] + 12 + (k % 7) * 1.3
        out.append(_bale(f"P_stapel{k}", (x, f["y0"] + 4.0 + (k // 7) * 1.3), 0.0, film, coll,
                         z=0.0 if k < 7 else 0.0))
    return len(out)


def _bale(name, loc, yaw, film, coll, z=0.0):
    o = bs.lathe(name, [(0.0, 0.0), (0.58, 0.0), (0.62, 0.04), (0.625, 0.6), (0.62, 1.16), (0.58, 1.2), (0.0, 1.2)],
                 film, (0, 0, 0), segs=28, coll=coll)
    o.rotation_euler = (math.pi / 2, 0, yaw)
    o.location = (loc[0], loc[1], z + 0.62)
    return o


# ---------------------------------------------------------------------------- maize
def maize_plant(rng, name, coll, m):
    """One maize plant in late summer: a 2.2-2.8 m stalk, 12-14 long arching strap leaves, a tassel, one cob."""
    H = rng.uniform(2.2, 2.8)
    bm = bmesh.new()
    stalk = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.018, radius2=0.008, depth=H)
    bmesh.ops.translate(bm, vec=(0, 0, H / 2), verts=stalk["verts"])
    for k in range(rng.randint(12, 14)):
        z = 0.3 + (H - 0.6) * k / 13
        a = k * 2.4 + rng.uniform(-0.3, 0.3)                   # alternate leaves, roughly in one plane
        L = 0.9 * math.sin(math.pi * (0.15 + 0.7 * k / 13)) + 0.25
        W = 0.07
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        prev = None
        for i in range(7):
            t = i / 6
            c = d * L * t + Vector((0, 0, z + 0.45 * L * math.sin(math.pi * 0.6 * t) - 0.3 * L * t * t))
            w = W * math.sin(math.pi * min(1.0, 0.15 + t * 0.95)) * (1 - 0.6 * t)
            v = (bm.verts.new(c - side * w), bm.verts.new(c + side * w))
            if prev:
                bm.faces.new((prev[0], prev[1], v[1], v[0]))
            prev = v
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


def maize(f, coll, cams, rng):
    """Rows 0.75 m apart along x, a plant every 0.17 m; points as a mesh, instanced by geometry nodes."""
    lib = bpy.data.collections.new("P_mais_lib")
    leaf = mat("P_maisblad", lambda n: bs.simple(n, (0.09, 0.20, 0.04), 0.6, noise=0.2, scale=8.0))
    for i in range(6):
        maize_plant(rng, f"P_mais_v{i}", lib, leaf)
    verts = []
    y = f["y0"] + 1.0
    while y < f["y1"] - 1.0:
        x = f["x0"] + 1.0
        while x < f["x1"] - 1.0:
            verts.append((x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.04, 0.04), 0.1))
            x += 0.17
        y += 0.75
    me = bpy.data.meshes.new("P_mais_pts")
    me.from_pydata(verts, [], [])
    o = bs.link(bpy.data.objects.new("P_mais", me), coll)
    ng = bpy.data.node_groups.new("P_mais_gn", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = lib
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ip = N.new("GeometryNodeInstanceOnPoints")
    ip.inputs["Pick Instance"].default_value = True
    ri = N.new("FunctionNodeRandomValue")
    ri.data_type = "INT"
    ri.inputs["Min"].default_value, ri.inputs["Max"].default_value = 0, 5
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value, rr.inputs["Max"].default_value = (-0.05, -0.05, 0), (0.05, 0.05, 6.28)
    rs = N.new("FunctionNodeRandomValue")
    rs.inputs["Min"].default_value, rs.inputs["Max"].default_value = 0.85, 1.1
    L.new(gi.outputs[0], ip.inputs["Points"])
    L.new(ci.outputs[0], ip.inputs["Instance"])
    L.new(ri.outputs["Value"], ip.inputs["Instance Index"])
    L.new(rr.outputs["Value"], ip.inputs["Rotation"])
    L.new(rs.outputs["Value"], ip.inputs["Scale"])
    L.new(ip.outputs[0], go.inputs[0])
    o.modifiers.new("mais", "NODES").node_group = ng
    return len(verts)


# ---------------------------------------------------------------------------- scanned models (Sketchfab, CC BY)
SCANS = rm.ROOT / "assets" / "models" / "sketchfab"       # downloaded on the PC (not in git), INDEX.json lists them


# scans whose leaf texture is too lime next to the others (linde_2: mean leaf rgb 0.37/0.60/0.31, the oaks 0.23/0.33):
# desaturate and darken the image itself, so the same pixels go to Unreal with the export
TONE = {"linde_2": dict(mats=("leaf",), sat=0.70, val=0.72)}


def tone_scan(name, objs):
    t = TONE.get(name)
    if not t:
        return
    done = set()
    for o in objs:
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if not m or not m.use_nodes or not m.name.split(".")[0] in t["mats"]:
                continue
            for nd in m.node_tree.nodes:
                img = getattr(nd, "image", None)
                if nd.type != "TEX_IMAGE" or img is None or img.name in done:
                    continue
                px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
                lum = px[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
                px[:, :3] = (lum[:, None] + (px[:, :3] - lum[:, None]) * t["sat"]) * t["val"]
                img.pixels.foreach_set(px.ravel())
                img.update()
                done.add(img.name)
    print(f"[polder] scan {name}: toned {sorted(done)}", flush=True)


# 06-12: how deep each scanned tree goes into the soil, in its own metres (scaled with it): measured where the 95th
# percentile radius of the lowest 2 m falls to half its root-plate maximum, so the root flare sits in the ground
SINK = dict(italiaanse_populier_1=0.8, italiaanse_populier_2=1.0, italiaanse_populier_3=0.5, kastanje_1=0.3,
            kastanje_2=0.3, knotwilg_1=0.15, linde_1=1.2, linde_2=0.3, rode_eik_1=1.3, rode_eik_2=1.2,
            rode_eik_3=1.2, straat_iep_1=0.15, straat_iep_3=0.15, straat_esdoorn_1=0.15,
            straat_esdoorn_2=0.15, straat_esdoorn_3=0.15, zwarte_populier_1=1.4, zwarte_populier_2=1.4, zwarte_populier_3=1.4)   # root plate fully under (Rafi 07-12: roots still showed at 0.9;
# 10-12 rode eik per tree_rootplate.py, compromise 1.3/1.2/1.2 so the trunks keep their height)


# 09-12: linde_2 is a low-poly download (3.4k leaf cards of ~75 cm at street size: cartoon leaves up close), skip it
SKIP = {"linde_2"}


# 09-12: linde_1 stands on mangrove-like stilt roots (legs to ~1.1 m at street size; the coordinator saw "a trunk that
# splays oddly"). They are loose tubes in the bark mesh: every mesh island that stays below z (own m) and does not
# reach out past the trunk (0.7 m) goes; the trunk itself rises above z and keeps its own flare
ROOTS = {"linde_1": 2.6}


def drop_roots(objs, z1):
    import bmesh
    n = 0
    for o in objs:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        bm = bmesh.new()
        bm.from_mesh(o.data)
        seen, gone = set(), []
        for v0 in bm.verts:
            if v0.index in seen:
                continue
            isl, stack = [], [v0]
            seen.add(v0.index)
            while stack:
                v = stack.pop()
                isl.append(v)
                for e in v.link_edges:
                    w = e.other_vert(v)
                    if w.index not in seen:
                        seen.add(w.index)
                        stack.append(w)
            ws = [mw @ v.co for v in isl]
            if max(p.z for p in ws) < z1 and max(math.hypot(p.x, p.y) for p in ws) > 0.7:
                gone += isl
        if gone:
            bmesh.ops.delete(bm, geom=gone, context="VERTS")
            bm.to_mesh(o.data)
            n += 1
        bm.free()
    return n


def scan_lib(prefix):
    """The downloaded models whose folder starts with prefix (zwarte_populier, italiaanse_populier, rode_eik, koe,
    schaap, paard), each imported once into a hidden collection with its base at the origin; [] if none are here."""
    out = []
    for d in sorted(SCANS.glob(prefix + "_*")) if SCANS.exists() else []:
        if d.name in SKIP:
            continue
        cname = f"S_{d.name}"
        if cname in bpy.data.collections:
            out.append(bpy.data.collections[cname])
            continue
        glb = next(d.glob("*.glb"), None) or next(d.glob("*.gltf"), None)
        if glb is None:
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        new = [o for o in bpy.data.objects if o not in before]
        coll = bpy.data.collections.new(cname)
        for o in new:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            coll.objects.link(o)
        bpy.context.view_layer.update()
        meshes = [o for o in new if o.type == "MESH"]
        zs = [(o.matrix_world @ Vector(c)) for o in meshes for c in o.bound_box]
        z0 = min(v.z for v in zs)
        cx, cy = sum(v.x for v in zs) / len(zs), sum(v.y for v in zs) / len(zs)
        for o in new:
            if o.parent is None:
                o.location -= Vector((cx, cy, z0))
        coll["height"] = max(v.z for v in zs) - z0
        coll["sink"] = SINK.get(d.name, 0.0)          # animals stand on the ground
        tone_scan(d.name, new)
        if d.name in ROOTS:
            print(f"[polder] scan {d.name}: stilt roots off in {drop_roots(new, ROOTS[d.name])} meshes", flush=True)
        out.append(coll)
        print(f"[polder] scan {d.name}: {len(meshes)} meshes, {coll['height']:.1f} m", flush=True)
    return out


def place_scan(libs, name, loc, yaw, coll, rng, height=None):
    """A linked copy (collection instance) of one of the libs; height = wanted height in m (scaled), else as is."""
    lib = rng.choice(libs)
    o = bpy.data.objects.new(name, None)
    o.instance_type, o.instance_collection = "COLLECTION", lib
    coll.objects.link(o)
    s = (height / lib["height"]) if height else 1.0
    o.location, o.rotation_euler, o.scale = (loc[0], loc[1], loc[2] - s * lib.get("sink", 0.0)), (0, 0, yaw), (s, s, s)
    return o


def tree(kind, name, loc, rng, coll, height):
    """A scanned tree if one is downloaded, else the old procedural one (so the script still runs anywhere)."""
    libs = scan_lib(kind) or scan_lib("rode_eik")          # kastanje/linde may not be downloaded on every machine
    if libs:
        return [place_scan(libs, name, loc, rng.uniform(0, 6.28), coll, rng, height * rng.uniform(0.85, 1.1))]
    if "populier" in kind:
        return rmo.populier(name, loc[:2], rng, coll)
    return sp.tree(name, loc, rng, sp.materials(), coll)


def animals(fields, coll, rng):
    """Cows in the pastures (a herd of 15-40, loosely together, all grazing more or less one way), sheep in one
    smaller field, two or three horses in another."""
    koe, schaap, paard = scan_lib("koe"), scan_lib("schaap"), scan_lib("paard")
    H = (1.45, 0.85, 1.45, 1.65)                 # withers height in m: the downloads come in arbitrary units
    wei = [f for f in fields if f["use"] in ("wei", "wei2")]
    n = 0
    for k, f in enumerate(wei):
        kind = (koe, schaap, koe, paard)[k % 4]
        if not kind:
            continue
        cnt = {0: rng.randint(18, 35), 1: rng.randint(20, 40), 2: rng.randint(12, 25), 3: rng.randint(2, 3)}[k % 4]
        cx, cy = rng.uniform(f["x0"] + 30, f["x1"] - 30), rng.uniform(f["y0"] + 20, f["y1"] - 20)
        heading = rng.uniform(0, 6.28)
        for i in range(cnt):
            x = min(max(cx + rng.gauss(0, 18), f["x0"] + 4), f["x1"] - 4)
            y = min(max(cy + rng.gauss(0, 12), f["y0"] + 4), f["y1"] - 4)
            place_scan(kind, f"P_dier{k}_{i}", (x, y, 0.1), heading + rng.gauss(0, 0.8), coll, rng,
                       H[k % 4] * rng.uniform(0.92, 1.06))
            n += 1
    return n


# ---------------------------------------------------------------------------- farmyard
def stal(name, x, y, yaw, coll, rng):
    """Modern free-stall cow shed (ligboxenstal), 60 x 32 m: a 1.2 m concrete plinth, a band of dark green windbreak
    netting, green steel cladding to the 4.2 m eaves, a 18 degree roof of grey sandwich panels with an open ridge."""
    beton = mat("P_beton", lambda n: bs.lib("beton", n, dirt=0.7))
    groen_ = mat("P_stalgroen", lambda n: bs.simple(n, (0.10, 0.20, 0.14), 0.5, metallic=0.4, noise=0.15, scale=4.0))
    net = mat("P_windnet", lambda n: bs.simple(n, (0.03, 0.06, 0.04), 0.9))
    dak = mat("P_stalgdak", lambda n: bs.simple(n, (0.34, 0.35, 0.36), 0.5, metallic=0.3, noise=0.2, scale=6.0))
    W, D, He = 60.0, 32.0, 4.2
    rise = D / 2 * math.tan(math.radians(18))
    parts = [bs.slab(name + "_plint", (0, 0, 0), (W, D, 1.2), beton, coll=coll),
             bs.slab(name + "_net", (0.05, 0.05, 1.2), (W - 0.05, D - 0.05, 2.6), net, coll=coll),
             bs.slab(name + "_wand", (0, 0, 2.6), (W, D, He), groen_, coll=coll)]
    parts.append(prism(name + "_dak", [(-0.5, He - 0.15), (D / 2 - 0.4, He + rise - 0.1), (D / 2 - 0.4, He + rise + 0.05),
                                        (-0.5, He), ], -0.5, W + 0.5, dak, coll))
    parts.append(prism(name + "_dak2", [(D / 2 + 0.4, He + rise + 0.05), (D + 0.5, He), (D + 0.5, He - 0.15),
                                         (D / 2 + 0.4, He + rise - 0.1)], -0.5, W + 0.5, dak, coll))
    for xe in (0.0, W - 0.2):
        parts.append(prism(name + f"_kop{xe:.0f}", [(0, He), (D / 2, He + rise), (D, He)], xe, xe + 0.2, groen_, coll))
    return rmo.group(name, parts, (x, y, 0.0), yaw, coll)


# the yard's concrete (x0, y0, x1, y1) and the buildings on it, in this file's frame (polder_full keeps grass off both)
ERF_PAVE = ((228.0, ROAD_Y - 53.0, 270.0, ROAD_Y - 19.0), (258.0, ROAD_Y - 19.0, 266.0, ROAD_Y - 6.0),
            (200.0, ROAD_Y - 68.0, 270.0, ROAD_Y - 53.0), (270.0, ROAD_Y - 68.0, 326.0, ROAD_Y - 44.0))
ERF_BUILT = ((205.0, ROAD_Y - 95.0, 265.0, ROAD_Y - 63.0),)                     # the cow shed


def erf(coll, m, rng):
    """The farmyard south of the road at x 220-330: house + barn, the cow shed behind, silage clamp, trees."""
    out = []
    out += rmo.boerderij("P_boer", (250.0, ROAD_Y - 22.0, 0.0), math.pi, coll, rng)   # front to the road
    out += stal("P_stal", 205.0, ROAD_Y - 95.0, 0.0, coll, rng)
    clamp = prism("P_kuil", [(ROAD_Y - 60, 0.0), (ROAD_Y - 58.5, 2.2), (ROAD_Y - 48.5, 2.3), (ROAD_Y - 47, 0.0)],
                  275.0, 320.0, m["folie_z"], coll)
    out.append(clamp)
    k = 0
    for x in np.arange(276.5, 319.0, 1.15):                                     # tyres on the plastic, side by side
        for y in np.arange(ROAD_Y - 58.0, ROAD_Y - 48.6, 1.15):
            out.append(bs.lathe(f"P_band{k}", [(0.25, -0.1), (0.42, -0.1), (0.42, 0.1), (0.25, 0.1), (0.25, -0.1)],
                                sp.materials()["rubber"], (x + rng.uniform(-0.15, 0.15), y + rng.uniform(-0.15, 0.15),
                                                          2.3), segs=10, coll=coll))
            k += 1
    pave = mat("P_erfbeton", lambda n: bs.lib("beton", n, dirt=0.9, wear=0.6))
    for j, y0 in enumerate((ROAD_Y - 60.4, ROAD_Y - 47.0)):                     # the clamp's concrete side walls
        out.append(bs.slab(f"P_kuilwand{j}", (274.5, y0, 0.0), (320.5, y0 + 0.4, 2.5), pave, coll=coll))
    # 06-12: no longer one 135 x 94 m slab: concrete where the work is (round house and barn, the lane from the road,
    # the feed alley before the shed, the clamp pad); the rest of the yard is the farm's grass (polder_full erfgrond)
    for j, (x0, y0, x1, y1) in enumerate(ERF_PAVE):
        out.append(bs.slab(f"P_erfvloer{j}", (x0, y0, 0.0), (x1, y1, 0.04), pave, coll=coll))
    mats = sp.materials()
    for k, (x, y) in enumerate([(190, ROAD_Y - 10), (190, ROAD_Y - 30), (190, ROAD_Y - 52), (190, ROAD_Y - 75),
                                (190, ROAD_Y - 100), (210, ROAD_Y - 112), (245, ROAD_Y - 112), (285, ROAD_Y - 112),
                                (325, ROAD_Y - 108), (338, ROAD_Y - 80), (338, ROAD_Y - 45), (338, ROAD_Y - 14)]):
        out += tree(("kastanje", "rode_eik", "linde", "zwarte_populier")[k % 4], f"P_erfboom{k}",
                    (x + rng.uniform(-2, 2), y + rng.uniform(-2, 2), 0.0), rng, coll, (17.0, 19.0, 18.0, 24.0)[k % 4])
    return out


def village(coll, rng, cx, cy):
    """The next village on the horizon round its church: streets of 70s terraces and semi-detached houses, trees in
    between (the church tower and spire follow in far())."""
    mats = rmo.gevel.materials()
    nb_ = rmo.nb
    k = 0
    for row in range(-3, 4):
        for col in range(-2, 3):
            if abs(row) <= 1 and abs(col) <= 0:
                continue                      # the church square
            if rng.random() < 0.25:
                continue
            x, y = cx + col * 75 + rng.uniform(-6, 6), cy + row * 42
            parts, _ = (nb_.rijtjes_70(0.0, rng, mats, coll, n=rng.randint(4, 7)) if rng.random() < 0.6 else
                        nb_.tweekap(0.0, rng, mats, coll))
            rmo.group(f"P_dorp{k}", parts, (x, y, 0.0), 0.0, coll)   # fronts south, to the polder
            for j in range(2):
                tree(("linde", "kastanje", "rode_eik")[(k + j) % 3], f"P_dorpboom{k}_{j}",
                     (x + rng.uniform(-30, 30), y + rng.uniform(16, 24) * (1 if row >= 0 else -1), 0.0), rng, coll,
                     rng.uniform(12, 20))
            k += 1
    nave = rmo.nb.brick("P_kerkmuur", (0.70, 0.50, 0.40))
    parts = [bs.slab("P_schip", (0, 0, 0), (26, 12, 9), nave, coll=coll)]
    parts += nb_.pitched("P_schip", 0.0, 26, 9, 12, 50, nb_.roof_tiles("P_kerkdak", (0.30, 0.30, 0.32)), nave, coll)[0]
    rmo.group("P_kerkschip", parts, (cx + 8, cy - 2, 0.0), 0.0, coll)
    print(f"[polder] village: {k} house groups", flush=True)


def far(coll, m, rng):
    """Beyond the piece: the polder runs on to the horizon (texture only), with the things you see there in Holland:
    poplar rows round farmyards, a farm or two, a church spire of the next village."""
    for nm, lo, hi in (("N", (-20000, 500, -0.05), (20000, 20000, 0.0)), ("O", (600, -20000, -0.05), (20000, 500, 0.0)),
                       ("W", (-20000, -20000, -0.05), (0, 500, 0.0)), ("Z", (0, -20000, -0.05), (600, -200, 0.0))):
        bs.slab(f"P_ver{nm}", lo, hi, m["ver"], coll=coll)
    far_farms = ((1400, 900, 0.4), (-600, 1500, -0.2), (900, 2200, 0.1), (2300, 1300, 1.2), (-1500, 900, 0.9),
                 (-1900, 2600, 0.0), (300, 3400, -0.5), (3400, 2300, 0.3), (1700, 4200, 1.0))
    for k, (x, y, yaw) in enumerate(far_farms):
        rmo.boerderij(f"P_verboer{k}", (x, y, 0.0), yaw, coll, rng)
        c, s_ = math.cos(yaw), math.sin(yaw)
        if k % 3 != 2:                        # a windbreak of Lombardy poplars behind the yard (local y = 40 m)
            for j in range(14):
                lx, ly = -25 + j * 6.5, 40.0
                tree("italiaanse_populier", f"P_verpop{k}_{j}", (x + c * lx - s_ * ly, y + s_ * lx + c * ly, 0.0), rng, coll, 26.0)
        for j in range(rng.randint(3, 6)):    # and a few broad trees round the house
            lx, ly = rng.uniform(-14, 26), rng.uniform(-14, -6)
            tree(("kastanje", "linde", "rode_eik", "zwarte_populier")[j % 4], f"P_verboom{k}_{j}",
                 (x + c * lx - s_ * ly, y + s_ * lx + c * ly, 0.0), rng, coll, rng.uniform(15, 22))
    village(coll, rng, 2600, 3300)
    nb_ = rmo.nb
    toren = mat("P_toren", lambda n: bs.lib("baksteen", n, dirt=0.4))
    bs.slab("P_kerk", (2600, 3300, 0), (2608, 3308, 22), toren, coll=coll)
    bs.lathe("P_spits", [(0, 0), (4.5, 0), (0.2, 18), (0, 18.5)], mat("P_leidak", lambda n: bs.lib("leisteen", n)),
             (2604, 3304, 22), segs=8, coll=coll)


# ---------------------------------------------------------------------------- scene
VIEWS = dict(
    weg=((60.0, ROAD_Y + 0.8, 1.7), (260.0, ROAD_Y + 8.0, 2.0), 30),        # cycling along the polder road
    hek=((120.0, 4.0, 1.7), (260.0, 60.0, 1.2), 26),                         # at a field gate, over maize and pasture
    lucht=((-60.0, -140.0, 140.0), (300.0, 220.0, 0.0), 28),                 # from the air: the mosaic and the farm
    boer=((214.0, -24.0, 1.7), (244.0, -40.0, 3.0), 28),                     # the farmhouse gable from the yard road
    dorp=((2300.0, 2700.0, 40.0), (2600.0, 3300.0, 8.0), 50),                # test only: the village close up
)


def main():
    a = parse()
    if a.full:
        import polder_full
        return polder_full.main(a)
    out = rm.ROOT / "renders" / "stad" / "polder"
    out.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    coll = sc.collection
    rng = random.Random(4)
    m = M()
    fields, banks = ground(coll, m, rng)
    verges = road(coll, m, rng)
    mz = next(f for f in fields if f["use"] == "mais" and f["y0"] < 10)      # the gate view: maize on the right
    VIEWS["hek"] = ((mz["x0"] - 6.0, 4.0, 1.7), (mz["x0"] + 25.0, 70.0, 1.4), 24)
    cams = [(c[0][0], c[0][1]) for c in VIEWS.values() if c[0][2] < 10]
    for f in fields:
        u = f["use"]
        if u == "maai":
            hay_rows(f, coll, m, rng, cams)
        elif u == "balen":
            bales(f, coll, m, rng)
        elif u == "mais":
            print(f"[polder] maize: {maize(f, coll, cams, rng)} plants", flush=True)
    for k, x in enumerate(np.arange(X0 + 4, X1, 9.0)):                        # pollard willows along the road
        at = (x + rng.uniform(-1, 1), ROAD_Y + ROAD_W / 2 + 2.2)
        if scan_lib("knotwilg"):              # scanned pollard willows (Sketchfab) where downloaded
            place_scan(scan_lib("knotwilg"), f"P_wilg{k}", (*at, -0.3), rng.uniform(0, 6.28), coll, rng,
                       rng.uniform(4.5, 6.5))
        else:
            knotwilg(f"P_wilg{k}", at, rng, coll)
    fence("P_raster_weg", ((X0, -HALF - 0.4), (X1, -HALF - 0.4)), coll, m, rng)
    for f in fields:                                                           # cross fences, one gate + dam per field
        if f["x0"] > X0:
            fence(f"P_raster{f['x0']:.0f}_{f['y0']:.0f}", ((f["x0"], f["y0"] + 0.5), (f["x0"], f["y1"] - 0.5)),
                  coll, m, rng, gate_at=(f["y1"] - f["y0"]) * 0.5)
        if f["y0"] < 10:
            gx = (f["x0"] + f["x1"]) / 2
            dam(f"P_dam{gx:.0f}", gx, 0.0, coll, m)
    erf(coll, m, rng)
    far(coll, m, rng)
    print(f"[polder] animals: {animals(fields, coll, rng)}", flush=True)
    groen.meadow("PG_berm_n", verges[0], coll, cams, "ruig", seed=5, r_full=40.0, r_end=160.0)
    groen.meadow("PG_berm_z", verges[1], coll, cams, "weiland", seed=6, r_full=40.0, r_end=140.0)
    for k, b in enumerate(banks):
        groen.meadow(f"PG_sloot{k}", b, coll, cams, "ruig", seed=10 + k, r_full=30.0, r_end=140.0)
    for f in fields:
        if f["use"] in ("wei", "wei2"):
            groen.meadow(f"PG_{f['obj'].name}", f["obj"], coll, cams, "weiland", seed=20, r_full=35.0, r_end=150.0)
        elif f["use"] in ("maai", "balen"):
            groen.meadow(f"PG_{f['obj'].name}", f["obj"], coll, cams, "gazon", seed=30, r_full=25.0, r_end=100.0)
    for y in DITCHES:                                                          # reeds along the ditches near the cams
        x = X0
        while x < X1:
            if groen.near(cams, 60, 220)(x, y) > 0.2 and groen.patches(x, y, 9, 5) > 0.45:
                for s in (-1, 1):
                    groen.place("riet", coll, (x, y + s * rng.uniform(0.9, 1.3), WL), rng.uniform(0, 6.3), rng)
                x += rng.uniform(0.4, 0.8)
            else:
                x += rng.uniform(2.0, 5.0)
    print(f"[polder] fields: {[f['use'] for f in fields]}", flush=True)
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    for v in a.views.split(","):
        loc, tgt, f = VIEWS[v]
        st.camera(sc, v, loc, tgt, f).data.clip_end = 8000.0
        st.render(sc, v, out, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    main()
