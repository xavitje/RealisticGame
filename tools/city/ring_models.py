"""Stad v2 step 4: the ring road as a real Dutch city motorway, its viaduct over a radial road, noise wall, lighting,
an overhead sign gantry, hectometre posts and a littered verge. Review render first (Rafi), Unreal later.

Run: python tools/city/ring_models.py -- [--samples 64] [--res 1600x900] [--views onder,weg]
Writes renders/stad/ring/<view>.png.

Cross-section (y, across the ring; the ring runs along x): middle verge 3.0 m with a double steel crash barrier,
each carriageway 0.5 m shoulder + 2 x 3.5 m lanes + 3.0 m hard shoulder (vluchtstrook) = 10.5 m, then a 1.5 m
verge with a barrier, the embankment slope 1:2 down to the polder. The ring runs 5.0 m up on an embankment
(dijklichaam); a radial city road (2 x 1 lanes, cycle paths, pavements) passes under it through a concrete viaduct.
Markings: lane lines 3 m dash / 9 m gap, edge lines 0.20 m solid, the hard shoulder line 0.20 m solid.
"""
import argparse
import math
import pathlib
import random
import sys

import bpy  # noqa: I001  (bpy first: it makes bmesh importable outside Blender)
import bmesh
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging", "street"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import street_props as sp  # noqa: E402
from street_props import _curve  # noqa: E402

Z = 5.0                         # ring deck above the polder
HW = 12.0                       # half width of the paved ring (middle verge to outer edge of the hard shoulder)
X0, X1 = -260.0, 260.0          # stretch of ring built
VX0, VX1 = -14.0, 14.0          # viaduct span (the radial road runs along y at x = 0)
DECALS = "ring"


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--views", default="onder,weg")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def mat(name, make):
    return bpy.data.materials.get(name) or make(name)


def M():
    return dict(
        asf=mat("R_zoab", lambda n: bs.lib("zoab", n, color=(0.40, 0.42, 0.45))),
        asf_stad=mat("R_asfalt", lambda n: bs.lib("asfalt", n, dirt=0.35, wear=0.3)),
        fiets=mat("R_fietspad", lambda n: bs.lib("asfalt", n, color=(0.55, 0.18, 0.14), dirt=0.3)),
        tegel=mat("R_tegel", lambda n: bs.lib("stoeptegels", n, dirt=0.45)),
        beton=mat("R_beton", lambda n: bs.lib("beton", n, color=(0.62, 0.61, 0.58), dirt=0.6)),
        gras=mat("R_gras", lambda n: bs.lib("weiland", n, color=(0.75, 0.85, 0.55))),
        lijn=mat("R_lijn", lambda n: bs.simple(n, (0.80, 0.80, 0.76), 0.6, noise=0.35, scale=20.0)),
        rail=mat("R_rail", lambda n: bs.simple(n, (0.55, 0.56, 0.56), 0.35, metallic=1.0, noise=0.25, scale=2.0)),
        mast=mat("R_mast", lambda n: bs.simple(n, (0.50, 0.51, 0.50), 0.45, metallic=1.0, noise=0.2, scale=3.0)),
        scherm=mat("R_scherm", lambda n: bs.lib("hout_kaal", n, dirt=0.5)),
        staal=mat("R_staal", lambda n: bs.lib("metaal_geverfd", n, color=(0.10, 0.12, 0.11), wear=0.3, rust=0.3,
                                              paint=1.0, dirt=0.5)),
        rubber=sp.materials()["rubber"],
    )


def prism(name, profile, x0, x1, m, coll, closed=True):
    """Extrude a (y, z) profile along x from x0 to x1 (a road deck, an embankment, a crash barrier beam)."""
    bm = bmesh.new()
    a = [bm.verts.new((x0, y, z)) for y, z in profile]
    b = [bm.verts.new((x1, y, z)) for y, z in profile]
    n = len(profile)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    if closed:
        bm.faces.new(a[::-1])
        bm.faces.new(b)
    bm.normal_update()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, m, coll)


def image_card(name, corners, png, coll, rough=0.4, emit=0.0, alpha=False):
    def make(n):
        m = bs.image_material(n, f"{DECALS}/{png}", rough, extend=True)
        if alpha:
            nt = m.node_tree
            tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
            nt.links.new(tex.outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
        if emit:
            nt = m.node_tree
            tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
            b = nt.nodes["Principled BSDF"]
            nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit
        return m
    m = mat("R_" + pathlib.Path(png).stem, make)
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(c) for c in corners])
    uvl = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uvl].uv = uv
    return bs.mesh_obj(name, bm, m, coll)


# ---------------------------------------------------------------------------- the ring
def deck_spans():
    """x-ranges of the ring that sit on the embankment (the viaduct span between them is a bridge deck)."""
    return [(X0, VX0), (VX1, X1)]


def embankment(m, coll):
    """Sand body with grass slopes 1:2, a maintenance strip at the foot; split at the viaduct, ending in abutments."""
    top = HW + 1.5
    foot = top + 2 * Z
    prof = [(-foot, 0.0), (foot, 0.0), (top, Z - 0.35), (-top, Z - 0.35)]
    out = []
    for i, (a, b) in enumerate(deck_spans()):
        e = prism(f"R_dijk{i}", prof, a + (0 if i == 0 else 2.5), b - (2.5 if i == 0 else 0), m["gras"], coll)
        out.append(e)
        # abutment (landhoofd): a concrete wall facing the radial road, wing walls along the slopes
        xa = b - 2.5 if i == 0 else a + 2.5
        xb = b if i == 0 else a
        out.append(bs.slab(f"R_landhoofd{i}", (min(xa, xb), -top, -0.5), (max(xa, xb), top, Z - 0.35), m["beton"],
                           coll=coll))
        for s in (-1, 1):
            out.append(prism(f"R_vleugel{i}{s}", [(s * top, Z - 0.35), (s * top, -0.5), (s * (top + 0.4), -0.5),
                                                  (s * (top + 0.4), Z - 0.35)], min(xa, xb) - (6 if i == 1 else 0),
                             max(xa, xb) + (6 if i == 0 else 0), m["beton"], coll))
    return out


def viaduct(m, coll):
    """Prestressed concrete deck (1.2 m deep, edge beams with a drip line), on two rows of round columns in the
    middle verge line of the radial; bearings; graffiti-free (for now) and streaked with rain stains."""
    top = HW + 1.5
    out = [bs.slab("R_brugdek", (VX0, -top, Z - 1.55), (VX1, top, Z - 0.35), m["beton"], coll=coll)]
    for s in (-1, 1):
        out.append(bs.slab(f"R_randbalk{s}", (VX0 - 0.3, s * top - 0.4 if s > 0 else -top, Z - 1.6),
                           (VX1 + 0.3, top if s > 0 else -top + 0.4, Z + 0.15), m["beton"], coll=coll))
    for y in (-8.0, -2.5, 2.5, 8.0):
        out.append(bs.lathe(f"R_kolom{y}", [(0, 0), (0.45, 0), (0.45, Z - 1.6), (0.55, Z - 1.55), (0, Z - 1.55)],
                            m["beton"], (0, y, 0), segs=24, coll=coll))
    yg = -top - 0.42                                                          # tags on the wing walls facing the radial
    for k, (xa, xb) in enumerate(((-21.0, -16.0), (16.5, 21.5))):
        out.append(image_card(f"R_graf{k}", [(xa, yg, 0.3), (xb, yg, 0.3), (xb, yg, 2.6), (xa, yg, 2.6)],
                              "../aankleding/graffiti.png", coll, rough=0.6, alpha=True))
    out.append(bs.slab("R_kolombalk", (-0.6, -9.0, Z - 1.85), (0.6, 9.0, Z - 1.55), m["beton"], coll=coll))
    return out


def carriageways(m, coll, rng):
    """Paved deck on top: both carriageways, the middle verge (grass between kerbs), markings, crash barriers."""
    out = []
    for i, (a, b) in enumerate(deck_spans() + [(VX0, VX1)]):
        out.append(bs.slab(f"R_rijbaan{i}", (a, -HW, Z - 0.35), (b, HW, Z), m["asf"], coll=coll))
        out.append(bs.slab(f"R_berm{i}", (a, -1.3, Z), (b, 1.3, Z + 0.03), m["asf"], coll=coll))   # paved middle
        for s in (-1, 1):
            out.append(bs.slab(f"R_buitenberm{i}{s}", (a, HW if s > 0 else -HW - 1.5, Z - 0.35),
                               (b, HW + 1.5 if s > 0 else -HW, Z + 0.02), m["gras"] if i < 2 else m["beton"], coll=coll))
    lines = []
    for s in (-1, 1):
        for y in (1.7, 9.0):                                                   # edge line (left), hard shoulder line
            lines.append((s * y, 0.20, None))
        lines.append((s * 5.5, 0.15, (3.0, 9.0)))                             # lane line, 3 m dash / 9 m gap
        lines.append((s * 11.8, 0.15, None))                                  # outer edge
    for y, w, dash in lines:
        if dash is None:
            out.append(bs.slab(f"R_lijn{y}", (X0, y - w / 2, Z), (X1, y + w / 2, Z + 0.004), m["lijn"], coll=coll))
            continue
        bm = bmesh.new()
        x = X0
        while x < X1:
            v = [bm.verts.new(p) for p in ((x, y - w / 2, Z + 0.004), (x + dash[0], y - w / 2, Z + 0.004),
                                           (x + dash[0], y + w / 2, Z + 0.004), (x, y + w / 2, Z + 0.004))]
            bm.faces.new(v)
            x += dash[0] + dash[1]
        bs.uv_world(bm)
        out.append(bs.mesh_obj(f"R_streep{y}", bm, m["lijn"], coll))
    # crash barriers: a double W-beam in the middle verge, single ones at the outer edges; posts every 2 m
    w = [(0.0, 0.0), (0.06, 0.04), (0.0, 0.08), (0.06, 0.12), (0.0, 0.16), (0.0, 0.31), (0.06, 0.35), (0.0, 0.39),
         (0.06, 0.43), (0.0, 0.47)]
    for yb in (-0.25, 0.25, -HW - 0.6, HW + 0.6):
        face = (1 if yb > 0 else -1) * (1 if abs(yb) < 1 else -1)            # the side the traffic is on
        prof = [(yb + face * dy, 0.38 + dz) for dy, dz in w]
        prof += [(y - face * 0.004, zz) for y, zz in reversed(prof)]
        out.append(prism(f"R_vangrail{yb}", [(y, Z + zz) for y, zz in prof], X0, X1, m["rail"], coll))
        posts, x = [], X0
        while x < X1:
            posts.append([(x, yb - face * 0.12, Z - 0.1, 0.06), (x, yb - face * 0.12, Z + 0.78, 0.06)])
            x += 2.0
        out.append(_curve(f"R_palen{yb}", posts, m["rail"], coll, bevel=0.8, res=0))
    return out


def lighting(m, coll):
    """Double-arm lighting columns (12 m) in the middle verge every 50 m."""
    out = []
    x = X0 + 10
    while x < X1:
        out.append(bs.lathe(f"R_lichtmast{x:.0f}", [(0, 0), (0.12, 0), (0.08, 12.0), (0, 12.02)], m["mast"], (x, 0, Z),
                            segs=16, coll=coll))
        for s in (-1, 1):
            out.append(_curve(f"R_arm{x:.0f}{s}", [[(x, 0, Z + 11.6, 0.04), (x, s * 1.5, Z + 12.1, 0.035),
                                                   (x, s * 2.6, Z + 12.2, 0.03)]], m["mast"], coll))
            out.append(bs.slab(f"R_armatuur{x:.0f}{s}", (x - 0.25, s * 2.5 - 0.35, Z + 12.05),
                               (x + 0.25, s * 2.5 + 0.35, Z + 12.25), m["mast"], bevel=0.03, coll=coll))
        x += 50.0
    return out


def gantry(m, coll, x=-90.0):
    """Overhead sign gantry (portaal) over the eastbound carriageway: two lattice legs, a box truss beam at 7.5 m,
    two blue direction signs 4 x 2 m with a walkway below."""
    out = []
    y0, y1 = -HW - 1.0, -0.9                      # over the eastbound carriageway (right-hand traffic: y < 0)
    zt = Z + 7.5
    for y in (y0, y1):
        out.append(bs.slab(f"R_poot{y}", (x - 0.25, y - 0.25, Z), (x + 0.25, y + 0.25, zt + 1.2), m["rail"], coll=coll))
        out.append(bs.slab(f"R_voet{y}", (x - 0.6, y - 0.6, Z - 0.3), (x + 0.6, y + 0.6, Z + 0.15), m["beton"], coll=coll))
    tr = []
    for dz in (0.0, 1.2):
        for dx in (-0.4, 0.4):
            tr.append([(x + dx, y0, zt + dz, 0.05), (x + dx, y1, zt + dz, 0.05)])
    k = 0
    y = y0
    while y < y1:                                                             # diagonals
        tr.append([(x - 0.4, y, zt, 0.025), (x - 0.4, y + 0.6, zt + 1.2, 0.025)])
        tr.append([(x + 0.4, y, zt + 1.2, 0.025), (x + 0.4, y + 0.6, zt, 0.025)])
        y += 1.2
        k += 1
    out.append(_curve("R_vakwerk", tr, m["rail"], coll, res=1))
    for k, (png, yc) in enumerate((("bord_knooppunt.png", -3.6), ("bord_centrum.png", -8.9))):
        c = [(x - 0.45, yc + 2.0, zt - 0.6), (x - 0.45, yc - 2.0, zt - 0.6), (x - 0.45, yc - 2.0, zt + 1.4),
             (x - 0.45, yc + 2.0, zt + 1.4)]
        out.append(image_card(f"R_bord{k}", c, png, coll, emit=0.15))
        out.append(bs.slab(f"R_bordrug{k}", (x - 0.44, yc - 2.0, zt - 0.6), (x - 0.40, yc + 2.0, zt + 1.4), m["rail"],
                           coll=coll))
    out.append(bs.slab("R_loopbrug", (x - 0.2, y0, zt - 0.75), (x + 0.9, y1, zt - 0.7), m["rail"], coll=coll))
    return out


def noise_wall(m, coll, s=-1):
    """Noise wall on the city side (south, y < 0) along the embankment top: 4.0 m high wooden absorber panels between
    steel HE posts every 5 m, a concrete plinth; ends 40 m before the viaduct (where the radial gets the gap)."""
    out = []
    y = s * (HW + 1.3)
    for a, b in ((X0, VX0 - 40.0), (VX1 + 40.0, X1)):
        out.append(bs.slab(f"R_plint{a:.0f}", (a, y - 0.15, Z - 0.3), (b, y + 0.15, Z + 0.4), m["beton"], coll=coll))
        x = a
        while x < b:
            out.append(bs.slab(f"R_paneel{x:.0f}", (x + 0.1, y - 0.12, Z + 0.4), (min(x + 4.9, b), y + 0.12, Z + 4.0),
                               m["scherm"], grain=2, coll=coll))
            out.append(bs.slab(f"R_post{x:.0f}", (x - 0.1, y - 0.15, Z - 0.3), (x + 0.1, y + 0.15, Z + 4.15), m["staal"],
                               coll=coll))
            x += 5.0
    return out


def hectometre(m, coll):
    out = []
    x, n = X0 + 30.0, 0
    while x < X1:
        for s in (-1, 1):
            y = s * (HW + 1.1)
            out.append(bs.slab(f"R_hm{x:.0f}{s}", (x - 0.04, y - 0.04, Z), (x + 0.04, y + 0.04, Z + 1.2), m["mast"],
                               coll=coll))
            out.append(image_card(f"R_hmbord{x:.0f}{s}", [(x - s * 0.05, y - s * 0.08, Z + 0.75),
                                                          (x - s * 0.05, y + s * 0.08, Z + 0.75),
                                                          (x - s * 0.05, y + s * 0.08, Z + 1.0),
                                                          (x - s * 0.05, y - s * 0.08, Z + 1.0)], f"hm_{n % 10}.png",
                                  coll))
        x += 100.0
        n += 1
    return out


def litter(m, coll, rng):
    """Zwerfafval in the verges and on the slopes: cans, crumpled paper, a plastic bag, a hubcap."""
    cols = ((0.6, 0.6, 0.62), (0.75, 0.1, 0.1), (0.9, 0.9, 0.85), (0.1, 0.3, 0.6))
    out = []
    for k in range(120):
        x = rng.uniform(X0, X1)
        s = rng.choice((-1, 1))
        d = rng.uniform(0, 2 * Z)                                              # down the slope
        y = s * (HW + 1.5 + d)
        z = max(0.0, Z - 0.35 - d / 2) + 0.03
        c = rng.choice(cols)
        mm = mat(f"R_afval{cols.index(c)}", lambda n, c=c: bs.simple(n, c, 0.5, metallic=0.5 if c[0] < 0.7 else 0.0))
        if rng.random() < 0.5:
            o = bs.lathe(f"R_blik{k}", [(0, 0), (0.033, 0), (0.033, 0.12), (0, 0.12)], mm, (x, y, z), segs=10, coll=coll)
            o.rotation_euler = (math.pi / 2, 0, rng.uniform(0, 6.3))
        else:
            o = bs.slab(f"R_papier{k}", (x, y, z - 0.03), (x + rng.uniform(0.1, 0.3), y + rng.uniform(0.1, 0.25), z + 0.02),
                        mm, bevel=0.02, coll=coll)
        out.append(o)
    return out


# ---------------------------------------------------------------------------- the radial road under the viaduct
def radial(m, coll):
    """2 x 1 lane city road along y through the viaduct, red cycle paths, pavements, a kerb, and polder grass around."""
    out = [bs.slab("R_polder", (-600, -600, -0.1), (600, 600, -0.02), m["gras"], coll=coll)]
    L = 120.0
    for name, a, b, mm, z in (("weg", -3.5, 3.5, m["asf_stad"], 0.0), ("fietsL", -6.5, -4.5, m["fiets"], 0.02),
                              ("fietsR", 4.5, 6.5, m["fiets"], 0.02), ("stoepL", -9.0, -6.5, m["tegel"], 0.08),
                              ("stoepR", 6.5, 9.0, m["tegel"], 0.08), ("bermL", -4.5, -3.5, m["gras"], 0.03),
                              ("bermR", 3.5, 4.5, m["gras"], 0.03)):
        out.append(bs.slab(f"R_rad_{name}", (a, -L, -0.3), (b, L, z), mm, coll=coll))
    for x in (-3.4, 3.4):
        out.append(bs.slab(f"R_rad_kant{x}", (x - 0.06, -L, 0.0), (x + 0.06, L, 0.004), m["lijn"], coll=coll))
    bm = bmesh.new()
    yy = -L
    while yy < L:
        v = [bm.verts.new(p) for p in ((-0.06, yy, 0.004), (0.06, yy, 0.004), (0.06, yy + 3.0, 0.004), (-0.06, yy + 3.0, 0.004))]
        bm.faces.new(v)
        yy += 9.0
    bs.uv_world(bm)
    out.append(bs.mesh_obj("R_rad_streep", bm, m["lijn"], coll))
    return out


def build(sc, rng):
    m = M()
    coll = sc.collection
    objs = []
    for f in (embankment, viaduct, lighting, gantry, hectometre, radial):
        objs += f(m, coll)
    objs += carriageways(m, coll, rng)
    objs += noise_wall(m, coll)
    objs += litter(m, coll, rng)
    pm = sp.materials()
    for k, x in enumerate((-30, -18, 18, 30, 42, -42)):                       # young trees along the radial
        for s in (-1, 1):
            if abs(x) > 16:
                sp.tree(f"R_boom{k}{s}", (s * 10.5, x * 1.0 + (0 if s > 0 else 3), 0), rng, pm, coll)
    return objs


VIEWS = dict(
    onder=((-6.5, -45.0, 1.6), (2.0, 0.0, 3.8), 24),        # cyclist on the radial, viaduct and embankment ahead
    weg=((-140.0, -5.0, Z + 1.3), (0.0, -4.0, Z + 2.0), 30),  # driver on the ring, eastbound, gantry ahead
)


def main():
    a = parse()
    out = ROOT / "renders" / "stad" / "ring"
    out.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    build(sc, random.Random(5))
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    for v in a.views.split(","):
        loc, tgt, f = VIEWS[v]
        st.camera(sc, v, loc, tgt, f)
        st.render(sc, v, out, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    main()
