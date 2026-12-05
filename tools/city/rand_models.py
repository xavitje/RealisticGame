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
from mathutils import Matrix, Vector

import ring_models as rm  # noqa: E402  (also puts tools/facade etc. on sys.path)

sys.path.insert(0, str(rm.ROOT / "tools" / "facade"))
import gevel  # noqa: E402
import nieuwbouw as nb  # noqa: E402
import groen  # noqa: E402
from ring_models import bs, sp, st, _curve, prism, mat  # noqa: E402


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--views", default="boerderij,volkstuin,tuin,kassen")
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
    out.append(bs.slab("RB_huis_body", (nb.BACK, nb.BACK, 0), (W - nb.BACK, D, Hh), wall, coll=coll))  # rooms free on 3 sides
    for side, turn, at in (("L", -math.pi / 2, (0.0, D, 0.0)), ("R", math.pi / 2, (W, 0.0, 0.0))):
        # side walls built as a front facade (u along the wall, outside at -v) and turned onto the gable
        gw = [(1.5, 1.0, 2.5, 2.4), (D - 2.5, 1.0, D - 1.5, 2.4)]
        part = [gevel.outline_wall(f"RB_kop{side}", [(0, 0), (D, 0), (D, Hh), (0, Hh)], wall, coll, 0.0, cutters=gw)]
        for k, (u0, z0, u1, z1) in enumerate(gw):
            part += nb.window(f"RB_kopraam{side}{k}", 0.0, u0, z0, u1, z1, frame, mats, coll, rng, cols=2)
        for o in part:
            o.rotation_euler.z, o.location = turn, at
        out += part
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
def box(name, c, size, m, coll, ry=0.0, rz=0.0):
    """A box of size (sx, sy, sz) centred on c, turned ry about y then rz about z (a diagonal brace, a leaning plank)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(ry, 3, "Y"), verts=bm.verts)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(rz, 3, "Z"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=c, verts=bm.verts)
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, m, coll)


PLANKS = ("planken_bruin", "planken_groen", "planken_blauw", "planken_wit")
TRIM = ((0.80, 0.80, 0.76), (0.05, 0.12, 0.07), (0.03, 0.03, 0.03), (0.55, 0.12, 0.08))


def tuinhuisje(name, x, y, coll, rng):
    """Allotment shed, 3.0 x 2.4 m, door facing -y: weatherboard walls (scanned planks: brown stain, green, blue or
    white paint) on a concrete footing, painted corner boards, a ledged door with casing, hasp and padlock, a window
    with frame, sill, glass and a net curtain behind it, a felt roof with barge boards, a PVC gutter and a downpipe
    into a rain barrel. In front a terrace of old pavement tiles with the clutter of a used plot."""
    W, D, E = 3.0, 2.4, 2.1
    k = rng.randrange(len(PLANKS))
    wall = mat(f"RV_{PLANKS[k]}", lambda n: bs.lib(PLANKS[k], n))
    trim = nb.painted_wood(f"RV_lijst{k}", TRIM[k])
    door_c = nb.painted_wood(f"RV_deur{k}", rng.choice(((0.05, 0.16, 0.09), (0.06, 0.10, 0.22), (0.62, 0.60, 0.52),
                                                         (0.02, 0.02, 0.02))))
    beton = mat("RV_beton", lambda n: bs.lib("beton", n, dirt=0.6))
    tegel = mat("RV_tegel", lambda n: bs.lib("stoeptegels", n, dirt=0.7, wear=0.5))
    pvc = mat("RV_pvc", lambda n: bs.simple(n, (0.25, 0.25, 0.24), 0.45))
    zink = mat("RV_hang", lambda n: bs.simple(n, (0.45, 0.45, 0.43), 0.35, metallic=1.0))
    vitrage = mat("RV_vitrage", lambda n: bs.simple(n, (0.75, 0.74, 0.70), 0.9))
    donker = mat("RV_binnen", lambda n: bs.simple(n, (0.02, 0.018, 0.015), 0.9))
    out = [bs.slab(name + "_voet", (x - 0.05, y - 0.05, 0), (x + W + 0.05, y + D + 0.05, 0.12), beton, coll=coll),
           bs.slab(name + "_kast", (x, y, 0.12), (x + W, y + D, E), wall, coll=coll)]
    out.append(prism(name + "_dak", [(-0.3, E - 0.1), (D / 2, E + 0.7), (D + 0.3, E - 0.1), (D + 0.3, E - 0.06),
                                     (D / 2, E + 0.74), (-0.3, E - 0.06)], x - 0.22, x + W + 0.22, nb.bitumen(), coll))
    out[-1].location.y = y
    for s, xx in (("L", x), ("R", x + W - 0.03)):
        out.append(nb.gable_end(name + "_gevel" + s, xx, D, E, 0.7, wall, coll, t=0.03))
        out[-1].location.y = y
    for s, xx in (("L", x - 0.24), ("R", x + W + 0.2)):                        # barge boards
        out.append(prism(name + "_windveer" + s, [(-0.3, E - 0.1), (D / 2, E + 0.7), (D + 0.3, E - 0.1),
                                                   (D + 0.3, E - 0.26), (D / 2, E + 0.54), (-0.3, E - 0.26)],
                         xx, xx + 0.025, trim, coll))
        out[-1].location.y = y
    for cx in (x, x + W):                                                      # corner boards
        for cy in (y, y + D):
            out.append(bs.slab(f"{name}_hoek{cx:.1f}{cy:.1f}", (cx - 0.05, cy - 0.05, 0.12), (cx + 0.05, cy + 0.05, E),
                               trim, coll=coll))
    dx0, dx1 = x + 0.35, x + 1.15                                              # door
    out.append(bs.slab(name + "_deur", (dx0, y - 0.035, 0.14), (dx1, y - 0.005, 1.95), door_c, coll=coll))
    for z in (0.35, 1.0, 1.7):                                                 # ledges show as shadow lines
        out.append(bs.slab(f"{name}_klamp{z}", (dx0 + 0.04, y - 0.045, z), (dx1 - 0.04, y - 0.035, z + 0.02), door_c,
                           coll=coll))
    out += [bs.slab(name + "_kozL", (dx0 - 0.07, y - 0.04, 0.12), (dx0, y, 2.0), trim, coll=coll),
            bs.slab(name + "_kozR", (dx1, y - 0.04, 0.12), (dx1 + 0.07, y, 2.0), trim, coll=coll),
            bs.slab(name + "_kozB", (dx0 - 0.07, y - 0.04, 1.95), (dx1 + 0.07, y, 2.03), trim, coll=coll),
            bs.slab(name + "_beslag", (dx1 - 0.12, y - 0.05, 1.0), (dx1 + 0.03, y - 0.035, 1.05), zink, coll=coll),
            box(name + "_slot", (dx1 + 0.0, y - 0.065, 0.97), (0.04, 0.02, 0.05), zink, coll)]
    wx0, wx1, wz0, wz1 = x + 1.6, x + 2.6, 1.0, 1.7                            # window
    out += [bs.slab(name + "_donker", (wx0, y + 0.06, wz0), (wx1, y + 0.08, wz1), donker, coll=coll),
            bs.slab(name + "_vitrage", (wx0, y + 0.03, wz0), (wx1, y + 0.035, wz0 + 0.45), vitrage, coll=coll),
            bs.slab(name + "_glas", (wx0, y - 0.012, wz0), (wx1, y - 0.008, wz1), gevel.materials()["glass"], coll=coll),
            bs.slab(name + "_rL", (wx0 - 0.06, y - 0.045, wz0), (wx0, y, wz1), trim, coll=coll),
            bs.slab(name + "_rR", (wx1, y - 0.045, wz0), (wx1 + 0.06, y, wz1), trim, coll=coll),
            bs.slab(name + "_rB", (wx0 - 0.06, y - 0.045, wz1), (wx1 + 0.06, y, wz1 + 0.06), trim, coll=coll),
            bs.slab(name + "_rM", ((wx0 + wx1) / 2 - 0.02, y - 0.03, wz0), ((wx0 + wx1) / 2 + 0.02, y, wz1), trim,
                    coll=coll),
            bs.slab(name + "_bank", (wx0 - 0.09, y - 0.09, wz0 - 0.05), (wx1 + 0.09, y, wz0), trim, coll=coll)]
    gy, gz = y - 0.36, E - 0.16                                                # gutter along the front eave + downpipe
    out.append(_curve(name + "_goot", [[(x - 0.2, gy, gz, 0.055), (x + W + 0.2, gy, gz, 0.055)]], pvc, coll, res=2))
    px = x + W + 0.1
    out.append(_curve(name + "_pijp", [[(px, gy, gz, 0.035), (px, gy, gz - 0.25, 0.035), (px + 0.25, gy, 0.95, 0.035)]],
                      pvc, coll, res=1))
    ton = mat("RV_ton", lambda n: bs.simple(n, (0.015, 0.035, 0.02), 0.35, noise=0.15, scale=6))
    tx, ty = px + 0.3, gy + 0.08                                               # green plastic rain barrel, ribbed, lid
    prof = [(0, 0), (0.27, 0)] + [(0.30 + 0.012 * (k % 2), 0.08 + k * 0.1) for k in range(8)] + [(0.31, 0.9), (0, 0.9)]
    out.append(bs.lathe(name + "_ton", prof, ton, (tx, ty, 0.05), segs=24, coll=coll))
    out.append(bs.lathe(name + "_deksel", [(0, 0), (0.33, 0), (0.33, 0.04), (0, 0.05)], ton, (tx, ty, 0.94), segs=24,
                        coll=coll))
    out.append(bs.slab(name + "_tegelsok", (tx - 0.35, ty - 0.35, 0.0), (tx + 0.35, ty + 0.35, 0.05), tegel, coll=coll))
    out.append(bs.slab(name + "_terras", (x - 0.2, y - 1.8, 0.0), (x + W + 0.2, y - 0.05, 0.05), tegel, coll=coll))
    props = [("watering_can_metal_01", (x + rng.uniform(1.4, 2.6), y - rng.uniform(0.4, 1.2), 0.05), 1.0),
             ("plastic_crate_01", (x + rng.uniform(1.6, 2.7), y - 0.4, 0.05), 1.0),
             ("wooden_crate_01", (x - 0.6, y + rng.uniform(0.3, 1.6), 0.0), 1.0),
             ("planter_box_01", (x + rng.uniform(0.2, 2.0), y - 1.5, 0.05), 1.0),
             ("garden_gnome", (x + rng.uniform(0.0, 2.8), y - 1.95, 0.0), 0.7)]
    for aid, loc, sc in props:
        if rng.random() < (0.15 if aid == "garden_gnome" else 0.55):
            groen.one(aid, coll, loc, rng.uniform(0, 6.3), rng, sc)
    if rng.random() < 0.4:
        groen.one("compost_bags", coll, (x + W + 0.45, y + rng.uniform(0.5, 1.8), 0.0), 1.57, rng,
                  keep=("leaning", "standing"))
    if rng.random() < 0.35:                                                    # ladder against the side wall
        lad = groen.one("wooden_ladder", coll, (x - 0.35, y + 1.2, 0.0), 1.57, rng)
        lad.rotation_euler = (0.0, -0.22, 1.57)
    return out


def volkstuin(name, x0, y0, nx, ny, coll, rng):
    """A complex of allotments: plots 10 x 18 m along tiled paths, each with a shed at the back, vegetable beds of
    real soil (cabbage, red cabbage, lettuce, leeks, earthed-up potatoes, runner beans on wigwams), mown grass paths,
    a low green wire fence. Returns the ground strip and the rects that the grass must leave free."""
    soil = mat("RV_aarde", lambda n: bs.lib("akker", n))
    zode = mat("RV_zode", lambda n: matte(bs.lib("graszode", n)))
    tegel = mat("RV_tegel", lambda n: bs.lib("stoeptegels", n, dirt=0.7, wear=0.5))
    hek = mat("RV_hek", lambda n: bs.lib("metaal_geverfd", n, color=(0.04, 0.12, 0.06), wear=0.4, rust=0.4))
    hout = mat("RV_stok", lambda n: bs.lib("hout_kaal", n, dirt=0.5))
    out, holes = [], []
    X1, Y1 = x0 + nx * 11.0, y0 + ny * 20.0
    ground = groen.strip(name + "_grond", groen.grid(y0 - 1.5, Y1, 0.01, 0.5), x0 - 1.0, X1, 0.5, zode, coll)
    for i in range(nx):
        for j in range(ny):
            px, py = x0 + i * 11.0, y0 + j * 20.0
            out.append(bs.slab(f"{name}_pad{i}{j}", (px - 1.0, py - 1.5, 0.0), (px + 10.0, py, 0.04), tegel, coll=coll))
            holes.append((px - 1.0, py - 1.5, px + 10.0, py))
            out += tuinhuisje(f"{name}_huis{i}{j}", px + 6.5, py + 15.0, coll, rng)
            holes.append((px + 6.0, py + 12.9, px + 10.0, py + 17.7))
            for b in range(rng.randint(3, 5)):                                 # beds across the plot
                by = py + 1.2 + b * 2.4
                bx0, bx1 = px + 0.8, px + rng.uniform(7.5, 9.2) if by < py + 12.5 else px + 5.6
                out.append(bs.slab(f"{name}_bed{i}{j}{b}", (bx0, by, 0.0), (bx1, by + 1.4, 0.07), soil, coll=coll))
                holes.append((bx0, by, bx1, by + 1.4))
                kind = rng.choice(("kool", "rodekool", "sla", "prei", "aardappel", "aardappel", "boon", "leeg"))
                if kind == "aardappel":                                        # earthed-up ridges
                    for r in (0.4, 1.0):
                        out.append(prism(f"{name}_rug{i}{j}{b}{r}", [(by + r - 0.25, 0.07), (by + r, 0.22),
                                                                      (by + r + 0.25, 0.07)], bx0, bx1, soil, coll))
                        xx = bx0 + 0.3
                        while xx < bx1 - 0.2:
                            groen.place("aardappel", coll, (xx, by + r, 0.2), rng.uniform(0, 6.3), rng)
                            xx += rng.uniform(0.35, 0.45)
                elif kind == "boon":                                           # wigwams of hazel sticks, a bean on each
                    xx = bx0 + 0.6
                    while xx < bx1 - 0.4:
                        cx, cy = xx, by + 0.7
                        tips = []
                        for a in (0.4, 1.95, 3.5, 5.05):
                            bx_, by_ = cx + 0.45 * math.cos(a), cy + 0.45 * math.sin(a)
                            tips.append([(bx_, by_, 0.0, 0.012), (cx, cy, 2.25, 0.009)])
                            o = groen.place("boon", coll, (bx_, by_, 0.07), 0.0, rng)
                            d = Vector((cx - bx_, cy - by_, 2.2)).normalized()
                            o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
                        out.append(_curve(f"{name}_stok{i}{j}{b}{xx:.1f}", tips, hout, coll, res=0))
                        xx += rng.uniform(1.6, 2.0)
                elif kind != "leeg":
                    step = dict(kool=0.5, rodekool=0.5, sla=0.32, prei=0.16)[kind]
                    for r in (0.38, 1.02):
                        xx = bx0 + 0.3
                        while xx < bx1 - 0.2:
                            if rng.random() > 0.06:                            # a gap where one failed or was picked
                                groen.place(kind, coll, (xx + rng.uniform(-0.03, 0.03), by + r, 0.07),
                                            rng.uniform(0, 6.3), rng)
                            xx += step * rng.uniform(0.9, 1.1)
                for _ in range(rng.randint(0, 5)):                             # weeds in the soil
                    groen.one("weed_plant_02", coll, (rng.uniform(bx0, bx1), rng.uniform(by, by + 1.4), 0.07),
                              rng.uniform(0, 6.3), rng, rng.uniform(0.8, 1.5))
            posts = [[(px, py + k * 2.0, 0, 0.022), (px, py + k * 2.0, 1.0, 0.022)] for k in range(10)]
            wires = [[(px, py, z, 0.0025), (px, py + 18, z, 0.0025)] for z in (0.1, 0.3, 0.5, 0.7, 0.95)]
            out.append(_curve(f"{name}_hek{i}{j}", posts + wires, hek, coll, res=1))
    return ground, holes


# ---------------------------------------------------------------------------- glasshouses, turbines
def kassen(name, x0, y0, nx, ny, coll, rng):
    """A Venlo glasshouse block (nx bays of 4.0 m, ny m deep): two glass roof facets per bay at 22 degrees, aluminium
    glazing bars every 1.25 m, a ridge cap, roof vents (luchtramen) half of them open, steel gutters on columns with
    lattice girders, walls of 1 m glass panels on a concrete plinth. Summer chalk (krijt) on the roof, washed off in
    streaks. Inside: white floor foil, heating pipe rails along every path, hanging substrate gutters and rows of
    tomatoes on high wire. In front a concrete yard."""
    glass = mat("RK_glas", lambda n: bs.lib("glas", n, dirt=0.15))
    krijt = mat("RK_krijt", lambda n: _glass(n, chalk=True))
    alu = mat("RK_alu", lambda n: bs.simple(n, (0.55, 0.56, 0.56), 0.4, metallic=1.0))
    steel = mat("RK_staal", lambda n: bs.lib("metaal_geverfd", n, color=(0.55, 0.56, 0.55), wear=0.2, rust=0.1))
    beton = mat("RK_beton", lambda n: bs.lib("beton", n, dirt=0.6))
    foil = mat("RK_folie", lambda n: bs.simple(n, (0.70, 0.71, 0.69), 0.55, noise=0.1, scale=2))
    pijp = mat("RK_pijp", lambda n: bs.simple(n, (0.75, 0.75, 0.72), 0.35, metallic=0.6))
    goot_m = mat("RK_teeltgoot", lambda n: bs.simple(n, (0.02, 0.02, 0.02), 0.5))
    G, R, L = 6.0, 6.42, ny
    W = nx * 4.0
    Y1 = y0 + L
    out = []
    roof, vents = bmesh.new(), []
    bars, girders, cols = [], [], []
    for i in range(nx):
        x = x0 + i * 4.0
        for k in range(2):                                                    # two ridges per bay, along y
            xa = x + k * 2.0
            a = [roof.verts.new((xa + dx, y, z)) for dx, z in ((0, G), (1.0, R), (2.0, G)) for y in (y0, Y1)]
            roof.faces.new((a[0], a[1], a[3], a[2]))
            roof.faces.new((a[2], a[3], a[5], a[4]))
            yy = y0
            while yy <= Y1 + 0.01:                                             # glazing bars down both facets
                bars.append([(xa, yy, G + 0.03, 0.02), (xa + 1.0, yy, R + 0.03, 0.02), (xa + 2.0, yy, G + 0.03, 0.02)])
                yy += 1.25
            bars.append([(xa + 1.0, y0, R + 0.04, 0.035), (xa + 1.0, Y1, R + 0.04, 0.035)])  # ridge cap
            for v in range(int(L / 3.0) - 1):                                  # roof vents, alternating sides
                if (v + k + i) % 2:
                    continue
                vy = y0 + 1.5 + v * 3.0
                side = 1 if (v // 2 + i) % 2 else -1
                ang = math.atan2(R - G, 1.0) + (math.radians(rng.choice((0, 0, 12, 20))))
                cx = xa + 1.0 + side * 0.5 * math.cos(ang)
                vents.append((cx, vy, R - 0.5 * math.sin(ang) + 0.06, side * ang))
        out.append(prism(f"{name}_goot{i}", [(-0.13, G - 0.12), (0.13, G - 0.12), (0.13, G + 0.02), (-0.13, G + 0.02)],
                         y0, Y1, steel, coll))
        o = out[-1]                                                            # prism runs along x: turn it along y
        o.rotation_euler.z = math.pi / 2
        o.location = (x, 0, 0)
        yy = y0
        while yy <= Y1 + 0.01:
            cols.append([(x, yy, 0.0, 0.05), (x, yy, G - 0.12, 0.05)])
            yy += 4.5
    for gy in [y0 + 4.5 * k for k in range(int(L / 4.5) + 1)]:                   # lattice girders across the bays
        girders.append([(x0, gy, G - 0.15, 0.03), (x0 + W, gy, G - 0.15, 0.03)])
        girders.append([(x0, gy, G - 0.75, 0.03), (x0 + W, gy, G - 0.75, 0.03)])
        zig = [(x0 + t * 0.5, gy, G - 0.15 if t % 2 else G - 0.75, 0.015) for t in range(int(W / 0.5) + 1)]
        girders.append(zig)
    bs.uv_world(roof)
    out.append(bs.mesh_obj(name + "_dak", roof, krijt, coll))
    out.append(_curve(name + "_roeden", bars, alu, coll, res=0))
    out.append(_curve(name + "_kolommen", cols, steel, coll, res=0))
    out.append(_curve(name + "_liggers", girders, steel, coll, res=0))
    for k, (cx, vy, cz, ang) in enumerate(vents):
        out.append(box(f"{name}_raam{k}", (cx, vy, cz), (1.0, 2.6, 0.012), glass, coll, ry=-ang))
    for y in (y0, Y1):                                                        # walls: plinth, 1 m panels, bars
        out.append(bs.slab(f"{name}_plint{y}", (x0, y - 0.05, 0), (x0 + W, y + 0.05, 0.45), beton, coll=coll))
        out.append(bs.slab(f"{name}_wand{y}", (x0, y - 0.004, 0.45), (x0 + W, y + 0.004, G), glass, coll=coll))
        out.append(_curve(f"{name}_wroede{y}", [[(x0 + k * 1.0, y - 0.03, 0.45, 0.022), (x0 + k * 1.0, y - 0.03, G, 0.022)]
                                                for k in range(int(W) + 1)] +
                          [[(x0, y - 0.03, z, 0.022), (x0 + W, y - 0.03, z, 0.022)] for z in (0.47, 3.0, G - 0.05)],
                          alu, coll, res=0))
        for k in range(nx):                                                    # gable triangles above the gutters
            for kk in range(2):
                xa = x0 + k * 4.0 + kk * 2.0
                bm = bmesh.new()
                vv = [bm.verts.new(p) for p in ((xa, y, G), (xa + 2.0, y, G), (xa + 1.0, y, R))]
                bm.faces.new(vv)
                bs.uv_world(bm)
                out.append(bs.mesh_obj(f"{name}_top{y}{k}{kk}", bm, glass, coll))
    for x in (x0, x0 + W):
        out.append(bs.slab(f"{name}_zplint{x}", (x - 0.05, y0, 0), (x + 0.05, Y1, 0.45), beton, coll=coll))
        out.append(bs.slab(f"{name}_zij{x}", (x - 0.004, y0, 0.45), (x + 0.004, Y1, G), glass, coll=coll))
        out.append(_curve(f"{name}_zroede{x}", [[(x + 0.03, y0 + k * 1.0, 0.45, 0.022), (x + 0.03, y0 + k * 1.0, G, 0.022)]
                                                for k in range(int(L) + 1)], alu, coll, res=0))
    dx = x0 + W / 2                                                            # sliding door in the front wall
    out.append(bs.slab(name + "_deur", (dx - 2.0, y0 - 0.12, 0.0), (dx + 2.0, y0 - 0.06, 3.2), glass, coll=coll))
    out.append(_curve(name + "_deurkozijn", [[(dx - 2.0, y0 - 0.09, 0, 0.04), (dx - 2.0, y0 - 0.09, 3.2, 0.04),
                                              (dx + 2.0, y0 - 0.09, 3.2, 0.04), (dx + 2.0, y0 - 0.09, 0, 0.04)],
                                             [(dx - 2.3, y0 - 0.15, 3.3, 0.05), (dx + 4.3, y0 - 0.15, 3.3, 0.05)]],
                      steel, coll, res=0))
    out.append(bs.slab(name + "_erf", (x0 - 6.0, y0 - 14.0, -0.01), (x0 + W + 6.0, y0 - 0.05, 0.03), beton, coll=coll))
    out.append(bs.slab(name + "_folie", (x0, y0, 0.0), (x0 + W, Y1, 0.02), foil, coll=coll))
    out.append(bs.slab(name + "_pad", (x0, y0 + 0.3, 0.0), (x0 + W, y0 + 2.8, 0.06), beton, coll=coll))
    pipes, pts = [], []
    for k in range(int(W / 1.6)):                                              # double rows of tomatoes, 1.6 m apart
        xr = x0 + 0.8 + k * 1.6
        for s in (-0.25, 0.25):
            out.append(bs.slab(f"{name}_tgoot{k}{s}", (xr + s - 0.12, y0 + 3.2, 0.42), (xr + s + 0.12, Y1 - 0.8, 0.5),
                               goot_m, coll=coll))
            yy = y0 + 3.4
            while yy < Y1 - 1.0:
                pts.append((xr + s + rng.uniform(-0.03, 0.03), yy, 0.5))
                yy += 0.5
        for px in (xr - 0.8 + 0.25, xr - 0.8 + 0.55):                         # heating pipe rail in the path
            pipes.append([(px, y0 + 3.0, 0.12, 0.026), (px, Y1 - 0.8, 0.12, 0.026)])
    out.append(_curve(name + "_buisrail", pipes, pijp, coll, res=2))
    plants = groen.library("tomaat", 5, rng)
    out.append(groen.instance_points(name + "_tomaten", pts, plants, coll, seed=3))
    return out


def _glass(n, chalk=False):
    """Clear glass, or with chalk: the summer whitewash (krijt) on a glasshouse roof, milky and rain-washed into
    streaks down the facets (along x)."""
    m = bpy.data.materials.new(n)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.95, 0.97, 0.96, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["Transmission Weight"].default_value = 1.0
    if not chalk:
        return m
    N, L = nt.nodes, nt.links
    c = N.new("ShaderNodeBsdfPrincipled")
    c.inputs["Base Color"].default_value = (0.82, 0.84, 0.83, 1)
    c.inputs["Roughness"].default_value = 0.65
    c.inputs["Transmission Weight"].default_value = 0.55
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.4, 9.0, 0.4)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 1.5, 6.0
    L.new(mp.outputs[0], nz.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange")
    rr.inputs["From Min"].default_value, rr.inputs["From Max"].default_value = 0.35, 0.6
    L.new(nz.outputs["Fac"], rr.inputs["Value"])
    mx = N.new("ShaderNodeMixShader")
    L.new(rr.outputs[0], mx.inputs[0])
    L.new(b.outputs[0], mx.inputs[1])
    L.new(c.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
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
    weiland = mat("RR_weiland", lambda n: matte(bs.lib("weiland", n, color=(0.40, 0.60, 0.28))))
    zode = mat("RR_zode", lambda n: matte(bs.lib("graszode", n)))
    slib = mat("RR_slib", lambda n: bs.lib("slib", n))
    for nm, y0, y1 in (("Z", -3000, 33.0), ("N", 38.9, 3000)):                 # far field (texture only), open for the ditch
        bs.slab(f"RR_polder{nm}", (-3000, y0, -0.12), (3000, y1, -0.02), weiland, coll=coll)
    for nm, x0, x1 in (("W", -3000, -600), ("O", 600, 3000)):
        bs.slab(f"RR_polder{nm}", (x0, 33.0, -0.12), (x1, 38.9, -0.02), weiland, coll=coll)
    bs.slab("RR_weg", (-3000, 27.0, 0.0), (3000, 33.0, 0.04), m["asf_stad"], coll=coll)
    for y in (27.3, 32.7):
        bs.slab(f"RR_kant{y}", (-3000, y - 0.05, 0.04), (3000, y + 0.05, 0.044), m["lijn"], coll=coll)
    # the ditch: grass banks at 1:2.5 down to the water at -0.45 m, a soft mud bed at -0.9 m, duckweed at the edges
    kz = groen.strip("RR_kant_z", [(33.0, 0.0), (33.6, 0.0), (34.2, -0.02), (34.7, -0.15), (35.1, -0.33)], -600, 600,
                     2.0, zode, coll)
    kn = groen.strip("RR_kant_n", [(38.0, -0.33), (38.4, -0.16), (38.9, 0.0)], -600, 600, 2.0, zode, coll)
    groen.strip("RR_slib", [(35.1, -0.33), (35.3, -0.45), (35.6, -0.85), (36.5, -0.92), (37.4, -0.85), (37.8, -0.45),
                            (38.0, -0.33)], -600, 600, 4.0, slib, coll)
    wat = groen.strip("RR_water", [(-1.35, -0.44), (1.35, -0.44)], -600, 600, 50.0, groen.ditch_water("RR_water"), coll)
    wat.location.y = 36.55
    # the field north of the ditch, gridded so the grass can thin out away from the cameras
    veld = groen.strip("RR_veld", groen.grid(38.9, 260.0, 0.0, 4.0), -420, 230, 4.0, weiland, coll)
    return dict(kz=kz, kn=kn, veld=veld)


def vegetation(coll, ground, rng, cams, holes):
    """Scanned grass and weeds over the ground pieces, reeds along the ditch; nothing in the holes (buildings, yards,
    allotments, glasshouses): rects (x0, y0, x1, y1)."""
    def free(x, y):
        return 0.0 if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in holes) else 1.0
    groen.meadow("RG_kz", ground["kz"], coll, cams, "ruig", seed=21, r_full=30.0, r_end=140.0)
    groen.meadow("RG_kn", ground["kn"], coll, cams, "ruig", seed=31, r_full=30.0, r_end=140.0)
    groen.meadow("RG_veld", ground["veld"], coll, cams, "weiland", seed=11, mask=free)
    vh = ground["vt_holes"]
    groen.meadow("RG_vt", ground["vt"], coll, cams, "gazon", seed=41,
                 mask=lambda x, y: 0.0 if any(a <= x <= c and b <= y <= d for a, b, c, d in vh) else 1.0)
    for y in (35.25, 37.85):                                                   # reed and bulrush along the waterline
        x = -200.0
        while x < 160.0:
            if groen.patches(x, y, 9, 5) > (0.72 if y < 36 else 0.5):          # the road side is mown more often
                kind = "lisdodde" if rng.random() < 0.15 else "riet"
                groen.place(kind, coll, (x, y + rng.uniform(-0.15, 0.15), -0.45), rng.uniform(0, 6.3), rng)
                x += rng.uniform(0.5, 1.0)
            else:
                x += rng.uniform(2.0, 4.0)


def holes_of(prefixes, pad=0.5):
    """World xy bounding rects of the objects whose names start with each prefix."""
    bpy.context.view_layer.update()                                            # fresh matrix_world after parenting
    out = []
    for pre in prefixes:
        xs, ys = [], []
        for o in bpy.data.objects:
            if o.name.startswith(pre) and o.type in ("MESH", "CURVE"):
                for c in o.bound_box:
                    w = o.matrix_world @ Vector(c)
                    xs.append(w.x)
                    ys.append(w.y)
        if xs:
            out.append((min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad))
    return out


def build_rest(sc, rng, ground):
    coll = sc.collection
    x = -150.0
    while x < 160:                                                           # poplar row along the ditch
        populier(f"RR_pop{x:.0f}", (x, 40.0), rng, coll)
        x += rng.uniform(6.0, 8.0)
    boerderij("RR_boerderij", (-20.0, 60.0, 0), 0.0, coll, rng)
    ground["vt"], ground["vt_holes"] = volkstuin("RR_vt", 60.0, 45.0, 6, 3, coll, rng)
    kassen("RR_kas", -330.0, 120.0, 30, 80, coll, rng)
    for k, (x, y) in enumerate(((-900, 1400), (-300, 1600), (400, 1500), (1100, 1700))):
        windmolen(f"RR_molen{k}", (x, y), 0.0, coll, rng)


VIEWS = dict(
    boerderij=((-58.0, 31.5, 1.7), (-12.0, 64.0, 4.5), 24),     # cyclist on the polder road, the farm behind poplars
    volkstuin=((55.0, 40.0, 1.7), (95.0, 80.0, 1.5), 24),       # at the gate of the allotments
    kassen=((-238.0, 72.0, 1.7), (-285.0, 135.0, 3.5), 24),     # the glasshouse block seen from the polder road
    tuin=((63.2, 48.6, 1.65), (68.5, 60.5, 1.0), 28),           # on the tiled path, looking into one plot at its shed
)


def main():
    a = parse()
    out = rm.ROOT / "renders" / "stad" / "rand"
    out.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    rng = random.Random(8)
    ground = build(sc, rng)
    build_rest(sc, rng, ground)
    cams = []
    for v in a.views.split(","):                                               # grass is densest 15 m ahead of each camera
        (cx, cy, _), (tx, ty, _), _ = VIEWS[v]
        d = math.hypot(tx - cx, ty - cy)
        cams.append((cx + (tx - cx) / d * 15, cy + (ty - cy) / d * 15))
    vegetation(sc.collection, ground, random.Random(9), cams,
               holes_of(("RB_", "RV_", "RR_vt", "RK_", "RR_kas")))
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    for v in a.views.split(","):
        loc, tgt, f = VIEWS[v]
        st.camera(sc, v, loc, tgt, f)
        st.render(sc, v, out, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    main()
