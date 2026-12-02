"""Stad v2 step 4b: models for the city edges, so the polder round the city is not empty: a farm (brick farmhouse and
a barn, kop-hals-romp style), rows of Italian poplars along a ditch, allotment gardens (volkstuinen) with sheds and
vegetable beds, a block of glasshouses (kassen) and wind turbines on the horizon. Review render for Rafi first.

Run: python tools/city/rand_models.py -- [--samples 64] [--res 1600x900] [--views boerderij,volkstuin]
Writes renders/stad/rand/<view>.png.
"""
import argparse
import math
import random
import sys

import bpy  # noqa: I001  (bpy first: it makes bmesh importable outside Blender)
import bmesh
import numpy as np
from mathutils import Vector

import ring_models as rm  # noqa: E402  (also puts tools/facade etc. on sys.path)

sys.path.insert(0, str(rm.ROOT / "tools" / "facade"))
import gevel  # noqa: E402
import nieuwbouw as nb  # noqa: E402
from ring_models import bs, sp, st, _curve, prism, mat  # noqa: E402


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--views", default="boerderij,volkstuin,kassen")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def group(name, parts, loc, yaw, coll):
    root = bs.link(bpy.data.objects.new(name, None), coll)
    parts = [p for o in parts for p in (o if isinstance(o, list) else [o])]
    for o in parts:
        o.parent = root
    root.location, root.rotation_euler = loc, (0, 0, yaw)
    return parts


def matte(m):
    """Grass seen at a low angle reads as water when its roughness map lets the sky reflect: pin roughness to 1 and
    drop the specular so a field stays a field."""
    for nd in m.node_tree.nodes:
        if nd.type == "BSDF_PRINCIPLED":
            for k, v in (("Roughness", 1.0), ("Specular IOR Level", 0.15)):
                for l in list(nd.inputs[k].links):
                    m.node_tree.links.remove(l)
                nd.inputs[k].default_value = v
    return m


def leaf_cloud(name, centre, rx, ry, z0, z1, n, coll, rng, size=(0.25, 0.4)):
    """Leaf cards (the street trees' twig textures) scattered in and on an ellipsoid-ish volume: a tree crown or a
    vegetable clump; denser at the surface so it reads solid, a few cards inside for depth."""
    sp.leaf_cards(sp.materials(), coll)
    mats = [nb.hedge_leaf(i) for i in range(4)]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    cx, cy = centre
    zc, rz = (z0 + z1) / 2, (z1 - z0) / 2
    for _ in range(n):
        u, v = rng.uniform(0, 2 * math.pi), rng.uniform(-1, 1)
        r = 1.0 if rng.random() < 0.7 else rng.uniform(0.4, 1.0)
        d = Vector((math.sqrt(1 - v * v) * math.cos(u), math.sqrt(1 - v * v) * math.sin(u), v))
        p = Vector((cx + d.x * rx * r, cy + d.y * ry * r, zc + d.z * rz * r))
        nn = (d + Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), rng.uniform(-0.3, 0.8)))).normalized()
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
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    return o


# ---------------------------------------------------------------------------- trees
def populier(name, base, rng, coll, H=None):
    """Italian poplar (Populus nigra 'Italica'): a straight trunk to the top, short upright branches all the way up,
    a narrow column of leaves 2.5-3.5 m wide from 3 m to the top (22-28 m)."""
    H = H or rng.uniform(22, 28)
    x, y = base
    bark = sp.materials()["bark"]
    out = [sp._curve(name + "_stam", [[(x, y, 0, 0.32), (x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), H * 0.5,
                                       0.2), (x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3), H, 0.04)]], bark, coll)]
    tw = []
    for k in range(40):
        z = rng.uniform(3.0, H * 0.95)
        a = rng.uniform(0, 2 * math.pi)
        L = 1.4 * (1 - z / H) + 0.4
        tw.append([(x, y, z, 0.05 * (1 - z / H) + 0.01),
                   (x + L * math.cos(a), y + L * math.sin(a), z + L * 1.6, 0.01)])
    out.append(sp._curve(name + "_takken", tw, bark, coll, res=1))
    r = rng.uniform(1.3, 1.7)
    out.append(leaf_cloud(name + "_blad", (x, y), r, r, 2.8, H + 0.5, int(H * 90), coll, rng, size=(0.5, 0.8)))
    return out


# ---------------------------------------------------------------------------- farm
def boerderij(name, loc, yaw, coll, rng):
    """Farm: a brick farmhouse (12 x 9 m, eaves 3.4 m, 52 degree tiled roof, white window frames with green shutters,
    a front door) and, behind it, a barn (24 x 16 m, eaves 2.8 m, a big roof of dark tiles down low, two barn doors,
    a row of small iron stable windows); a gravel yard, a dung heap under plastic, a tractor tyre."""
    mats = gevel.materials()
    wall = nb.brick("RB_steen", (0.85, 0.62, 0.50), "baksteen", dirt=0.5)
    roof = nb.roof_tiles("RB_pannen", (0.85, 0.55, 0.42))
    roof2 = nb.roof_tiles("RB_pannen_donker", (0.35, 0.32, 0.30))
    frame = nb.painted_wood("RB_kozijn", (0.88, 0.88, 0.84))
    green = nb.painted_wood("RB_luik", (0.05, 0.22, 0.12))
    out = []
    W, D, Hh = 12.0, 9.0, 3.4
    out += nb.body("RB_huis", 0.0, W, Hh, D, wall, coll)
    wins = [(x, 1.0, x + 1.2, 2.6) for x in (1.2, 3.4, 8.0, 10.2)]
    out.append(gevel.outline_wall("RB_gevel", [(0, 0), (W, 0), (W, Hh), (0, Hh)], wall, coll, 0.0,
                                  cutters=wins + [(5.4, 0.0, 6.6, 2.4)]))
    out += nb.pitched("RB_huis", 0.0, W, Hh, D, 52, roof, wall, coll, over=0.45)[0]
    for k, x in enumerate((1.2, 3.4, 8.0, 10.2)):
        out += nb.window(f"RB_raam{k}", 0.0, x, 1.0, x + 1.2, 2.6, frame, mats, coll, rng, cols=2, transom=1.0)
        for s, xs in ((-1, x - 0.55), (1, x + 1.2)):
            out.append(bs.slab(f"RB_luik{k}{s}", (xs, -0.08, 1.0), (xs + 0.55, -0.04, 2.6), green, coll=coll))
    out += nb.door("RB_deur", 0.0, 5.4, 0.0, 6.6, 2.4, frame, green, mats, coll)
    # barn behind, its long side along x, set back
    bx, by, BW, BD, Hb = -6.0, D + 2.0, 24.0, 16.0, 2.8
    out.append(bs.slab("RB_schuur", (bx, by, 0), (bx + BW, by + BD, Hb), wall, coll=coll))
    rise = BD / 2 * math.tan(math.radians(48))
    out.append(prism("RB_schuurdak", [(-0.6 + 0.0, Hb - 0.6), (BD / 2, Hb + rise), (BD + 0.6, Hb - 0.6),
                                      (BD + 0.6, Hb - 0.45), (BD / 2, Hb + rise + 0.2), (-0.6, Hb - 0.45)],
                     bx - 0.4, bx + BW + 0.4, roof2, coll))
    for x in (bx, bx + BW - 0.3):
        out.append(nb.gable_end(f"RB_schuurgevel{x}", x, BD, Hb, rise, wall, coll))
    for o in out[-3:]:
        o.location.y += by if o.name.startswith(("RB_schuurdak", "RB_schuurgevel")) else 0
    for k, x in enumerate((bx + 3, bx + 15)):
        out.append(bs.slab(f"RB_staldeur{k}", (x, by - 0.06, 0), (x + 4.0, by + 0.02, 2.7),
                           nb.painted_wood("RB_staldeur", (0.30, 0.10, 0.07)), coll=coll))
    for k in range(6):
        x = bx + 1.0 + k * 3.8
        out.append(bs.slab(f"RB_stalraam{k}", (x, by - 0.03, 1.6), (x + 0.6, by + 0.02, 2.2), mats["glass"], coll=coll))
    gravel = mat("RB_grind", lambda n: bs.lib("klinkers_oud", n, color=(0.75, 0.70, 0.62), dirt=0.8))
    out.append(bs.slab("RB_erf", (-8, -6, -0.02), (22, by, 0.02), gravel, coll=coll))
    plastic = mat("RB_kuilplastic", lambda n: bs.simple(n, (0.02, 0.02, 0.02), 0.25))
    heap = bs.slab("RB_kuil", (12.0, -4.5, 0), (20.0, 1.0, 1.6), plastic, coll=coll)
    sub = heap.modifiers.new("Rond", "SUBSURF")
    sub.levels = sub.render_levels = 3
    out.append(heap)
    for k in range(8):                                                       # old tyres holding the plastic down
        t = bs.lathe(f"RB_band{k}", [(0.25, -0.12), (0.45, -0.12), (0.45, 0.12), (0.25, 0.12), (0.25, -0.12)],
                     sp.materials()["rubber"], (13.0 + k * 0.9, -2.0 + (k % 2) * 1.5, 1.55), segs=16, coll=coll)
        out.append(t)
    return group(name, out, loc, yaw, coll)


# ---------------------------------------------------------------------------- allotments
def tuinhuisje(name, x, y, coll, rng):
    """Garden shed (2.4 x 3.0 m): stained planks, a felt roof (pitched), a door, a window with a net curtain."""
    wood = nb.painted_wood(f"RV_hout{rng.randrange(3)}", rng.choice(((0.10, 0.18, 0.12), (0.25, 0.14, 0.08),
                                                                     (0.55, 0.52, 0.45))))
    out = [bs.slab(name + "_kast", (x, y, 0), (x + 3.0, y + 2.4, 2.1), wood, grain=2, coll=coll)]
    out.append(prism(name + "_dak", [(-0.25, 2.0), (1.2, 2.75), (2.65, 2.0), (2.65, 2.08), (1.2, 2.83), (-0.25, 2.08)],
                     x - 0.2, x + 3.2, nb.bitumen(), coll))
    out[-1].location.y = y
    out.append(nb.gable_end(name + "_gevelL", x, 2.4, 2.1, 0.7, wood, coll, t=0.05))
    out.append(nb.gable_end(name + "_gevelR", x + 2.95, 2.4, 2.1, 0.7, wood, coll, t=0.05))
    for o in out[-2:]:
        o.location.y = y
    out.append(bs.slab(name + "_deur", (x + 0.3, y - 0.03, 0), (x + 1.1, y, 1.9), nb.painted_wood(
        f"RV_deur{rng.randrange(3)}", rng.choice(((0.05, 0.16, 0.09), (0.06, 0.10, 0.22), (0.62, 0.60, 0.52)))), coll=coll))
    out.append(bs.slab(name + "_raam", (x + 1.6, y - 0.02, 1.0), (x + 2.6, y, 1.7), gevel.materials()["glass"], coll=coll))
    return out


def volkstuin(name, x0, y0, nx, ny, coll, rng):
    """A complex of allotments: plots 10 x 18 m along tiled paths, each with a shed at the back, vegetable beds (soil
    rows with clumps of leaves), bean-pole wigwams, a rain barrel, a compost bin, low green wire fences."""
    soil = mat("RV_aarde", lambda n: bs.simple(n, (0.06, 0.045, 0.03), 0.95, noise=0.5, scale=8))
    gras = mat("RV_gras", lambda n: matte(bs.lib("gras", n)))
    tegel = mat("RV_tegel", lambda n: bs.lib("stoeptegels", n, dirt=0.6))
    hek = mat("RV_hek", lambda n: bs.simple(n, (0.05, 0.15, 0.07), 0.5))
    hout = mat("RV_stok", lambda n: bs.lib("hout_kaal", n, dirt=0.5))
    out = []
    for i in range(nx):
        for j in range(ny):
            px, py = x0 + i * 11.0, y0 + j * 20.0
            out.append(bs.slab(f"{name}_pad{i}{j}", (px - 1.0, py - 1.5, -0.02), (px + 10.0, py, 0.03), tegel, coll=coll))
            out.append(bs.slab(f"{name}_gras{i}{j}", (px, py, -0.02), (px + 10.0, py + 18.0, 0.01), gras, coll=coll))
            out += tuinhuisje(f"{name}_huis{i}{j}", px + 6.5, py + 15.0, coll, rng)
            nbed = rng.randint(3, 6)
            for b in range(nbed):                                            # beds across the plot
                by = py + 1.5 + b * 2.2
                out.append(bs.slab(f"{name}_bed{i}{j}{b}", (px + 0.8, by, -0.02), (px + 9.0, by + 1.2, 0.06), soil, coll=coll))
                kind = rng.random()
                if kind < 0.6:                                               # a row of clumps: cabbage, leeks, potatoes
                    xx = px + 1.2
                    while xx < px + 8.6:
                        h = rng.uniform(0.2, 0.55)
                        out.append(leaf_cloud(f"{name}_plant{i}{j}{b}{xx:.1f}", (xx, by + 0.6), 0.25, 0.25, 0.0, h, 18,
                                              coll, rng, size=(0.15, 0.25)))
                        xx += rng.uniform(0.45, 0.7)
                elif kind < 0.8:                                             # bean poles: wigwams of sticks
                    for xx in (px + 2.0, px + 4.5, px + 7.0):
                        sticks = [[(xx + 0.5 * math.cos(a), by + 0.6 + 0.5 * math.sin(a), 0, 0.012), (xx, by + 0.6, 2.2, 0.01)]
                                  for a in (0, 2.1, 4.2)]
                        out.append(_curve(f"{name}_stok{i}{j}{b}{xx:.0f}", sticks, hout, coll, res=0))
                        out.append(leaf_cloud(f"{name}_bonen{i}{j}{b}{xx:.0f}", (xx, by + 0.6), 0.35, 0.35, 0.2, 1.9, 60,
                                              coll, rng, size=(0.12, 0.2)))
            ton = bs.lathe(f"{name}_ton{i}{j}", [(0, 0), (0.3, 0), (0.33, 0.45), (0.3, 0.9), (0, 0.9)], mat(
                "RV_ton", lambda n: bs.simple(n, (0.03, 0.08, 0.04), 0.5)), (px + 9.5, py + 14.5, 0), segs=20, coll=coll)
            out.append(ton)
            fence = [[(px, py, 0, 0.02), (px, py + 18, 0, 0.02)]]
            posts = [[(px, py + k * 2.0, 0, 0.025), (px, py + k * 2.0, 1.0, 0.025)] for k in range(10)]
            wires = [[(px, py, z, 0.003), (px, py + 18, z, 0.003)] for z in (0.3, 0.6, 0.95)]
            out.append(_curve(f"{name}_hek{i}{j}", fence + posts + wires, hek, coll, res=1))
    return out


# ---------------------------------------------------------------------------- glasshouses, turbines
def kassen(name, x0, y0, nx, ny, coll):
    """A Venlo glasshouse block: bays 4.0 m wide with two ridged glass roofs each, gutters at 6.0 m on steel columns,
    glass walls, 50 m long; whitewashed glass on the roof (krijt) in summer."""
    glass = mat("RK_glas", lambda n: _glass(n))
    steel = mat("RK_staal", lambda n: bs.simple(n, (0.6, 0.61, 0.6), 0.35, metallic=1.0))
    L = ny
    out = []
    bm = bmesh.new()
    for i in range(nx):
        x = x0 + i * 4.0
        for k in range(2):                                                    # two ridges per bay, along y
            xa = x + k * 2.0
            a = [bm.verts.new((xa + dx, y, z)) for dx, z in ((0, 6.0), (1.0, 6.8), (2.0, 6.0)) for y in (y0, y0 + L)]
            bm.faces.new((a[0], a[1], a[3], a[2]))
            bm.faces.new((a[2], a[3], a[5], a[4]))
        out.append(bs.slab(f"{name}_goot{i}", (x - 0.1, y0, 5.9), (x + 0.1, y0 + L, 6.05), steel, coll=coll))
    bs.uv_world(bm)
    out.append(bs.mesh_obj(name + "_dak", bm, glass, coll))
    W = nx * 4.0
    for y in (y0, y0 + L):
        out.append(bs.slab(f"{name}_wand{y}", (x0, y - 0.02, 0), (x0 + W, y + 0.02, 6.0), glass, coll=coll))
    for x in (x0, x0 + W):
        out.append(bs.slab(f"{name}_zij{x}", (x - 0.02, y0, 0), (x + 0.02, y0 + L, 6.0), glass, coll=coll))
    crop = mat("RK_gewas", lambda n: bs.simple(n, (0.05, 0.11, 0.03), 0.8, noise=0.6, scale=3))
    foil = mat("RK_folie", lambda n: bs.simple(n, (0.75, 0.76, 0.74), 0.6))
    out.append(bs.slab(name + "_folie", (x0, y0, 0.0), (x0 + W, y0 + L, 0.02), foil, coll=coll))
    for k in range(int(W / 1.6)):                                              # tomato rows on hanging wires, 3 m tall
        xr = x0 + 0.8 + k * 1.6
        out.append(bs.slab(f"{name}_rij{k}", (xr - 0.3, y0 + 1.5, 0.3), (xr + 0.3, y0 + L - 1.5, 3.0), crop, coll=coll))
    for y in (y0, y0 + L):                                                    # wall mullions every 1.0 m
        out.append(_curve(f"{name}_roede{y}", [[(x0 + k * 1.0, y, 0, 0.025), (x0 + k * 1.0, y, 6.0, 0.025)]
                                                for k in range(int(W) + 1)], steel, coll, res=0))
    posts = [[(x0 + i * 4.0, y, 0, 0.06), (x0 + i * 4.0, y, 6.0, 0.06)] for i in range(nx + 1) for y in (y0, y0 + L)]
    out.append(_curve(f"{name}_kolommen", posts, steel, coll, res=0))
    return out


def _glass(n):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.95, 0.97, 0.96, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["Transmission Weight"].default_value = 1.0
    return m


def windmolen(name, loc, yaw, coll, rng):
    """Wind turbine: a 100 m tapered white tower, nacelle, hub and three 55 m blades, one turned a random angle."""
    white = mat("RW_wit", lambda n: bs.simple(n, (0.85, 0.86, 0.86), 0.4))
    x, y = loc
    out = [bs.lathe(name + "_toren", [(0, 0), (2.2, 0), (1.3, 100.0), (0, 100.1)], white, (x, y, 0), segs=24, coll=coll),
           bs.slab(name + "_gondel", (x - 2.0, y - 1.8, 99.0), (x + 2.0, y + 9.0, 103.0), white, bevel=0.8, coll=coll)]
    hub = Vector((x, y - 2.5, 101.0))
    a0 = rng.uniform(0, 2 * math.pi)
    for k in range(3):
        a = a0 + k * 2 * math.pi / 3
        tip = hub + Vector((55 * math.cos(a), 0, 55 * math.sin(a)))
        out.append(_curve(f"{name}_blad{k}", [[(*hub, 1.6), (*(hub + (tip - hub) * 0.25), 1.4), (*tip, 0.3)]], white,
                          coll, bevel=1.0, res=1))
    return out


# ---------------------------------------------------------------------------- scene
def build(sc, rng):
    coll = sc.collection
    m = rm.M()
    weiland = mat("RR_weiland", lambda n: matte(bs.lib("weiland", n, color=(0.55, 0.70, 0.42))))
    water = mat("RR_water", lambda n: bs.simple(n, (0.02, 0.035, 0.03), 0.05))
    bs.slab("RR_polder", (-3000, -3000, -0.1), (3000, 34.5, 0.0), weiland, coll=coll)        # open for the ditch
    bs.slab("RR_polder2", (-3000, 38.5, -0.1), (3000, 3000, 0.0), weiland, coll=coll)
    for xa, xb in ((-3000, -500), (500, 3000)):
        bs.slab(f"RR_polder_{xa}", (xa, 34.5, -0.1), (xb, 38.5, 0.0), weiland, coll=coll)
    bs.slab("RR_weg", (-500, 27.0, 0.0), (500, 33.0, 0.04), m["asf_stad"], coll=coll)
    for y in (27.3, 32.7):
        bs.slab(f"RR_kant{y}", (-500, y - 0.05, 0.04), (500, y + 0.05, 0.044), m["lijn"], coll=coll)
    bs.slab("RR_sloot", (-500, 35.0, -0.6), (500, 38.0, -0.35), water, coll=coll)
    bs.slab("RR_sloot2", (-500, 34.5, -0.6), (500, 38.5, -0.55), mat("RR_modder", lambda n: bs.simple(
        n, (0.05, 0.04, 0.03), 0.6)), coll=coll)
    x = -150.0
    while x < 160:                                                           # poplar row along the ditch
        populier(f"RR_pop{x:.0f}", (x, 40.0), rng, coll)
        x += rng.uniform(6.0, 8.0)
    boerderij("RR_boerderij", (-20.0, 60.0, 0), 0.0, coll, rng)
    volkstuin("RR_vt", 60.0, 45.0, 6, 3, coll, rng)
    kassen("RR_kas", -330.0, 120.0, 30, 80, coll)
    for k, (x, y) in enumerate(((-900, 1400), (-300, 1600), (400, 1500), (1100, 1700))):
        windmolen(f"RR_molen{k}", (x, y), 0.0, coll, rng)


VIEWS = dict(
    boerderij=((-58.0, 31.5, 1.7), (-12.0, 64.0, 4.5), 24),     # cyclist on the polder road, the farm behind poplars
    volkstuin=((55.0, 40.0, 1.7), (95.0, 80.0, 1.5), 24),       # at the gate of the allotments
    kassen=((-238.0, 72.0, 1.7), (-285.0, 135.0, 3.5), 24),     # the glasshouse block seen from the polder road
)


def main():
    a = parse()
    out = rm.ROOT / "renders" / "stad" / "rand"
    out.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    build(sc, random.Random(8))
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    for v in a.views.split(","):
        loc, tgt, f = VIEWS[v]
        st.camera(sc, v, loc, tgt, f)
        st.render(sc, v, out, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    main()
