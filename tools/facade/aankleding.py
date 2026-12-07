"""Stad v2 step 3: street dressing (aankleding) - what makes a Dutch street look lived in, without people or animals.
All procedural, real sizes, no brands or logos. Each prop is built around its own origin and placed by an empty
(loc, yaw), like street_props.bike.

Import: sys.path.insert(0, "tools/facade"); import aankleding as ak; ak.kliko("k1", (x, y, 0), yaw, "groen", coll, rng)
Sizes: kliko 240 l (0.58 x 0.73 x 1.07 m); underground container column 0.75 x 0.75 x 1.15 m; electricity cabinet
1.20 x 0.45 x 1.25 m; sign pole 60 mm, 2.6 m to the sign's bottom, round sign 0.60 m; street name sign 0.80 x 0.20 m;
bicycle hoop ('nietje') 0.75 x 0.85 m; Heras fence panel 3.5 x 2.0 m; planter 0.9 m cube; bench 1.6 m.
"""
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import street_props as sp  # noqa: E402
from street_props import bs, _curve  # noqa: E402

ROOT = HERE.parents[1]


# ---------------------------------------------------------------------------- helpers
def group(name, parts, loc, yaw, coll, tilt=(0.0, 0.0)):
    """Parent parts (built at the origin) to an empty at loc, turned yaw (rad) and tilted (deg) a little."""
    root = bs.link(bpy.data.objects.new(name, None), coll)
    for o in parts:
        o.parent = root
    root.location = loc
    root.rotation_euler = (math.radians(tilt[0]), math.radians(tilt[1]), yaw)
    return parts


def mat(name, make):
    return bpy.data.materials.get(name) or make(name)


def paint(name, rgb, wear=0.35, rust=0.2, dirt=0.4):
    return mat(name, lambda n: bs.lib("metaal_geverfd", n, color=rgb, wear=wear, rust=rust, paint=1.0, dirt=dirt))


def plastic(name, rgb):
    return mat(name, lambda n: bs.simple(n, rgb, 0.55, noise=0.12, scale=6.0))


def galv():
    return mat("AK_verzinkt", lambda n: bs.simple(n, (0.52, 0.53, 0.52), 0.45, metallic=1.0, noise=0.25, scale=3.0))


def concrete():
    return mat("AK_beton", lambda n: bs.lib("beton", n, color=(0.55, 0.54, 0.51), dirt=0.6))


def tbox(name, x0, x1, y0, y1, z0, z1, m, coll, shrink=(0.0, 0.0), bevel=0.0):
    """Box whose top is narrower than its bottom by shrink (x, y) on each side: a tapered bin, a cabinet roof."""
    bm = bmesh.new()
    sx, sy = shrink
    bot = [bm.verts.new(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))]
    top = [bm.verts.new(v) for v in ((x0 + sx, y0 + sy, z1), (x1 - sx, y0 + sy, z1), (x1 - sx, y1 - sy, z1),
                                     (x0 + sx, y1 - sy, z1))]
    bm.faces.new(bot[::-1])
    bm.faces.new(top)
    for i in range(4):
        bm.faces.new((bot[i], bot[(i + 1) % 4], top[(i + 1) % 4], top[i]))
    bm.normal_update()
    bs.uv_world(bm)
    o = bs.mesh_obj(name, bm, m, coll)
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
        o.data.shade_smooth()
        o.data.set_sharp_from_angle(angle=math.radians(40))
    return o


def card(name, corners, m, coll):
    """One quad with 0..1 UVs (a sign face, a sticker, a puddle): corners in order lower-left, lower-right,
    upper-right, upper-left."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(c) for c in corners])
    uvl = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uvl].uv = uv
    return bs.mesh_obj(name, bm, m, coll)


def decal_mat(name, png, rough=0.5, metallic=0.0, alpha=True):
    """Image on a card: alpha-cut (stickers, graffiti, signs with round outlines)."""
    def make(n):
        m = bs.image_material(n, f"aankleding/{png}", rough, extend=True)
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Metallic"].default_value = metallic
        if alpha:
            tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
            nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
        return m
    return mat(name, make)


# ---------------------------------------------------------------------------- props
KLIKO = dict(groen=(0.025, 0.10, 0.035), grijs=(0.06, 0.065, 0.065), blauw=(0.02, 0.05, 0.15), oranje=(0.4, 0.12, 0.02))


def kliko(name, loc, yaw, kind, coll, rng, number=None):
    """240 l wheelie bin (minicontainer), 0.58 x 0.73 x 1.07 m: a body that widens to the top with a stiff rim, three
    vertical ribs on the front, a lid with a front lip, a handle bar and two wheels at the back; the house number
    painted on the side in white. Plastic sun-faded and grimy. Local -x = front, +x = handle and wheels."""
    body_m = plastic(f"AK_kliko_{kind}", KLIKO[kind])
    lid_m = plastic(f"AK_kliko_{kind}_deksel", tuple(c * 0.75 for c in KLIKO[kind]))
    rub = sp.materials()["rubber"]
    W, D, H = 0.58, 0.73, 0.98
    out = [tbox(name + "_bak", -D / 2 + 0.04, D / 2 - 0.02, -W / 2 + 0.03, W / 2 - 0.03, 0.04, H - 0.06, body_m, coll,
                shrink=(-0.03, -0.03), bevel=0.03),
           tbox(name + "_rand", -D / 2 - 0.005, D / 2 + 0.01, -W / 2 - 0.005, W / 2 + 0.005, H - 0.07, H, body_m, coll,
                bevel=0.012)]
    for k in (-1, 0, 1):                                                      # ribs on the front panel
        out.append(tbox(name + f"_rib{k}", -D / 2 + 0.01, -D / 2 + 0.05, k * 0.15 - 0.015, k * 0.15 + 0.015, 0.25, H - 0.08,
                        body_m, coll, bevel=0.008))
    out.append(tbox(name + "_deksel", -D / 2 - 0.04, D / 2 + 0.02, -W / 2 - 0.02, W / 2 + 0.02, H, H + 0.045, lid_m, coll,
                    shrink=(0.015, 0.015), bevel=0.012))
    out.append(bs.slab(name + "_lip", (-D / 2 - 0.05, -0.12, H - 0.06), (-D / 2 - 0.02, 0.12, H + 0.04), lid_m, bevel=0.008,
                       coll=coll))
    out.append(_curve(name + "_greep", [[(D / 2 + 0.06, -W / 2 + 0.04, H - 0.04, 0.016), (D / 2 + 0.06, W / 2 - 0.04,
                                                                                         H - 0.04, 0.016)]], lid_m, coll))
    out.append(_curve(name + "_as", [[(D / 2 - 0.02, -W / 2 - 0.05, 0.11, 0.011), (D / 2 - 0.02, W / 2 + 0.05, 0.11, 0.011)]],
                      galv(), coll))
    for s in (-1, 1):
        w = bs.lathe(name + f"_wiel{s}", [(0, -0.028), (0.085, -0.028), (0.105, -0.02), (0.11, 0.0), (0.105, 0.02),
                                         (0.085, 0.028), (0, 0.028)], rub, (0, 0, 0), segs=24, coll=coll)
        w.rotation_euler = (math.pi / 2, 0, 0)
        w.location = (D / 2 - 0.02, s * (W / 2 + 0.035), 0.11)
        out.append(w)
    if number:
        out.append(card(name + "_nr", [(-0.15, -W / 2 + 0.003, 0.62), (0.15, -W / 2 + 0.003, 0.62),
                                       (0.15, -W / 2 + 0.003, 0.80), (-0.15, -W / 2 + 0.003, 0.80)],
                        decal_mat(f"AK_nr{number}", f"nr{number}.png", 0.6), coll))
    return group(name, out, loc, yaw, coll, tilt=(rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5)))


def afvalcontainer(name, loc, yaw, kind, coll, rng):
    """Underground container: a steel column on a square concrete deck flush with the pavement, a round drum flap
    (inworptrommel) on the front and a coloured band for the waste type (rest grey, paper blue, glass green, plastic
    orange). Graffiti or stickers on the side; a bag dumped next to it now and then."""
    band = dict(rest=(0.15, 0.15, 0.15), papier=(0.03, 0.12, 0.35), glas=(0.04, 0.25, 0.08), plastic=(0.6, 0.25, 0.03))
    steel = paint("AK_zuil", (0.11, 0.115, 0.12), wear=0.4, rust=0.3, dirt=0.55)
    out = [bs.slab(name + "_vloer", (-0.7, -0.7, -0.02), (0.7, 0.7, 0.006), mat("AK_dek", lambda n: bs.lib(
               "stoeptegels", n, dirt=0.7)), coll=coll),
           bs.slab(name + "_naad", (-0.73, -0.73, -0.03), (0.73, 0.73, 0.005), galv(), coll=coll),
           tbox(name + "_zuil", -0.37, 0.37, -0.37, 0.37, 0.0, 1.10, steel, coll, shrink=(0.03, 0.03), bevel=0.03),
           bs.slab(name + "_kap", (-0.36, -0.36, 1.10), (0.36, 0.36, 1.16), steel, bevel=0.02, coll=coll),
           bs.slab(name + "_band", (-0.355, -0.36, 0.90), (0.355, 0.36, 0.98), paint(f"AK_band_{kind}", band[kind],
                                                                                     wear=0.2, rust=0.05), coll=coll)]
    drum = bs.lathe(name + "_trommel", [(0, -0.20), (0.22, -0.20), (0.22, 0.20), (0, 0.20)],
                    paint("AK_trommel", (0.05, 0.05, 0.055), wear=0.6, rust=0.2, dirt=0.6), (0, 0, 0), segs=32,
                    coll=coll)
    drum.rotation_euler = (math.pi / 2, 0, 0)
    drum.location = (-0.30, 0, 0.62)
    out.append(drum)
    out.append(bs.slab(name + "_greep", (-0.47, -0.10, 0.72), (-0.43, 0.10, 0.75), galv(), bevel=0.01, coll=coll))
    if rng.random() < 0.7:
        out.append(card(name + "_graf", [(0.38, -0.30, 0.15), (0.38, 0.30, 0.15), (0.38, 0.30, 0.45), (0.38, -0.30, 0.45)],
                        decal_mat("AK_graffiti", "graffiti.png", 0.6), coll))
    if rng.random() < 0.5:                                                    # a dumped bin bag
        bag = bs.lathe(name + "_zak", [(0, 0), (0.16, 0.01), (0.22, 0.12), (0.20, 0.30), (0.08, 0.40), (0.03, 0.47),
                                      (0, 0.48)], mat("AK_vuilniszak", lambda n: bs.simple(n, (0.015, 0.015, 0.017), 0.35)),
                       (0.45, rng.uniform(-0.3, 0.3), 0), segs=12, coll=coll)
        bag.scale = (1.0, 0.8, rng.uniform(0.8, 1.1))
        d = bag.modifiers.new("Plooi", "DISPLACE")
        d.texture = bpy.data.textures.get("AK_plooi") or bpy.data.textures.new("AK_plooi", "CLOUDS")
        d.texture.noise_scale, d.strength = 0.08, 0.05
        out.append(bag)
    return group(name, out, loc, yaw, coll)


def stroomkast(name, loc, yaw, coll, rng):
    """Street electricity cabinet: grey-green steel (RAL 7032-ish), two doors with a lock, louvres low on the sides, a
    sloped lid; tagged and stickered, the paint chipped and the plinth dirty."""
    steel = paint("AK_kast", (0.17, 0.19, 0.16), wear=0.45, rust=0.15, dirt=0.65)
    out = [tbox(name + "_kast", -0.60, 0.60, -0.22, 0.22, 0.0, 1.20, steel, coll, bevel=0.01),
           tbox(name + "_dak", -0.63, 0.63, -0.25, 0.25, 1.20, 1.26, steel, coll, shrink=(0.0, 0.03), bevel=0.008),
           bs.slab(name + "_naad", (-0.005, -0.225, 0.05), (0.005, -0.215, 1.15), mat("AK_spleet", lambda n: bs.simple(
               n, (0.02, 0.02, 0.02), 0.7)), coll=coll)]
    for s in (-1, 1):
        out.append(bs.slab(name + f"_slot{s}", (s * 0.12 - 0.015, -0.235, 0.62), (s * 0.12 + 0.015, -0.22, 0.68), galv(),
                           bevel=0.004, coll=coll))
        for k in range(6):                                                    # louvres on the short sides
            z = 0.12 + k * 0.035
            out.append(bs.slab(name + f"_lv{s}{k}", (s * 0.60 - 0.006, -0.12, z), (s * 0.60 + 0.006, 0.12, z + 0.015),
                               steel, coll=coll))
    out.append(card(name + "_graf", [(-0.58, -0.222, 0.30), (0.58, -0.222, 0.30), (0.58, -0.222, 0.95),
                                     (-0.58, -0.222, 0.95)], decal_mat("AK_graffiti", "graffiti.png", 0.6), coll))
    out.append(card(name + "_stick", [(0.15, -0.224, 0.55), (0.55, -0.224, 0.55), (0.55, -0.224, 1.12),
                                      (0.15, -0.224, 1.12)], decal_mat("AK_stickers", "stickers.png", 0.35), coll))
    return group(name, out, loc, yaw, coll)


def verkeersbord(name, loc, yaw, signs, coll, rng):
    """Galvanised pole (60 mm) with round signs stacked from 2.3 m, each on two clamps, the back bare aluminium.
    signs: list of png names (bord_e1.png, bord_a1_30.png, bord_c2.png). Poles lean a degree or two (cars, frost)."""
    top = 2.3 + 0.66 * len(signs)
    out = [bs.lathe(name + "_paal", [(0, 0), (0.03, 0), (0.03, top), (0.032, top + 0.01), (0, top + 0.03)], galv(),
                    (0, 0, 0), segs=16, coll=coll)]
    back = mat("AK_alu", lambda n: bs.simple(n, (0.6, 0.61, 0.6), 0.5, metallic=1.0, noise=0.15))
    for k, png in enumerate(signs):
        z = 2.3 + k * 0.66
        out.append(card(name + f"_bord{k}", [(-0.30, -0.045, z), (0.30, -0.045, z), (0.30, -0.045, z + 0.6),
                                             (-0.30, -0.045, z + 0.6)], decal_mat(f"AK_{png[:-4]}", png, 0.4), coll))
        disc = bs.lathe(name + f"_rug{k}", [(0, -0.004), (0.297, -0.004), (0.30, 0.0), (0.297, 0.004), (0, 0.004)], back,
                        (0, -0.04, z + 0.3), segs=40, coll=coll)
        disc.rotation_euler = (math.pi / 2, 0, 0)
        out.append(disc)
        for dz in (0.12, 0.48):
            out.append(bs.slab(name + f"_beugel{k}{dz}", (-0.05, -0.036, z + dz), (0.05, 0.035, z + dz + 0.04), galv(),
                               coll=coll))
    return group(name, out, loc, yaw, coll, tilt=(rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5)))


def straatnaambord(name, loc, yaw, coll):
    """Street name sign on two low galvanised posts (the corner-of-the-pavement kind, 0.8 x 0.2 m at 1.1-1.3 m)."""
    out = [card(name + "_bord", [(-0.40, -0.03, 1.10), (0.40, -0.03, 1.10), (0.40, -0.03, 1.30), (-0.40, -0.03, 1.30)],
                decal_mat("AK_straatnaam", "straatnaam.png", 0.35, alpha=False), coll),
           bs.slab(name + "_plaat", (-0.41, -0.028, 1.09), (0.41, -0.005, 1.31), mat("AK_alu", lambda n: bs.simple(
               n, (0.6, 0.61, 0.6), 0.5, metallic=1.0)), bevel=0.004, coll=coll)]
    for s in (-1, 1):
        out.append(bs.lathe(name + f"_paal{s}", [(0, 0), (0.024, 0), (0.024, 1.32), (0, 1.33)], galv(), (s * 0.33, 0, 0),
                            segs=12, coll=coll))
    return group(name, out, loc, yaw, coll)


def fietsenrek(name, loc, yaw, n, coll, rng, bikes=True):
    """A row of 'nietjes' (bent galvanised tube hoops, 0.75 m deep, 0.85 m high, 1.0 m apart) along local x, each hoop
    across it, set in the pavement; most with a bike locked to them across the row, one a stripped wreck (front wheel
    gone, saddle missing, fallen against its hoop)."""
    out = []
    for i in range(n):
        x = i * 1.0
        pts = [(x, -0.375, -0.05, 0.024)] + [(x, 0.375 * -math.cos(math.pi * t / 10), 0.68 + 0.17 * math.sin(
            math.pi * t / 10), 0.024) for t in range(11)] + [(x, 0.375, -0.05, 0.024)]
        out.append(_curve(name + f"_n{i}", [pts], galv(), coll, res=3))
    group(name, out, loc, yaw, coll)
    if not bikes:
        return out
    m = sp.materials()
    c, s_ = math.cos(yaw), math.sin(yaw)
    for i in range(n):
        if rng.random() < 0.2:
            continue
        along = i * 1.0 + rng.choice((-1, 1)) * 0.16
        bx, by = loc[0] + c * along, loc[1] + s_ * along
        col = rng.choice(((0.02, 0.02, 0.02), (0.02, 0.02, 0.02), (0.25, 0.03, 0.02), (0.05, 0.1, 0.2), (0.4, 0.4, 0.38)))
        nm = name + f"_fiets{i}"
        parts = sp.bike(nm, (bx, by, 0), yaw + math.pi / 2 + rng.uniform(-0.08, 0.08), rng.uniform(-3, 3), col, m, coll,
                        rng)
        if i == n // 2:                                                         # the wreck
            gone = [o for o in parts if any(k in o.name for k in ("tiref", "spokesf", "saddle", "seatpost"))]
            parts = [o for o in parts if o not in gone]
            for o in gone:
                bpy.data.objects.remove(o)
            bpy.data.objects[nm].rotation_euler.x = math.radians(rng.choice((-12, 12)))
        out += parts
    return out


def plantenbak(name, loc, yaw, coll, rng, size=0.9):
    """Concrete planter (washed gravel finish) with a clipped shrub in it, a few weeds and cigarette ends."""
    import nieuwbouw as nb
    s = size / 2
    out = [bs.slab(name + "_bak", (-s, -s, 0), (s, s, 0.55), mat("AK_grind", lambda n: bs.lib(
               "beton", n, color=(0.50, 0.46, 0.40), dirt=0.7)), bevel=0.02, coll=coll),
           bs.slab(name + "_aarde", (-s + 0.06, -s + 0.06, 0.48), (s - 0.06, s - 0.06, 0.52), mat(
               "AK_aarde", lambda n: bs.simple(n, (0.05, 0.035, 0.025), 0.9, noise=0.4, scale=30)), coll=coll)]
    out += nb.shrub(name + "_struik", (-s + 0.1, -s + 0.1, 0.5), (s - 0.1, s - 0.1, 0.5 + rng.uniform(0.35, 0.6)), coll)
    return group(name, out, loc, yaw, coll)


def bankje(name, loc, yaw, coll, rng):
    """Wooden bench for the door: three weathered slats on two steel frames, a tea-light jar and a pot of geraniums."""
    wood = mat("AK_bankhout", lambda n: bs.lib("hout_kaal", n, dirt=0.4))
    frame = paint("AK_bankframe", (0.03, 0.03, 0.03), wear=0.3, rust=0.3)
    out = []
    for k in range(3):
        out.append(bs.slab(name + f"_lat{k}", (-0.8, -0.2 + k * 0.135, 0.43), (0.8, -0.08 + k * 0.135, 0.46), wood,
                           grain=0, bevel=0.004, coll=coll))
    for k in range(2):
        out.append(bs.slab(name + f"_rug{k}", (-0.8, 0.22, 0.58 + k * 0.14), (0.8, 0.25, 0.70 + k * 0.14), wood, grain=0,
                           bevel=0.004, coll=coll))
    for x in (-0.65, 0.65):
        out.append(bs.slab(name + f"_poot{x}", (x - 0.025, -0.2, 0), (x + 0.025, 0.25, 0.43), frame, coll=coll))
        out.append(bs.slab(name + f"_rugpoot{x}", (x - 0.025, 0.22, 0.43), (x + 0.025, 0.26, 0.86), frame, coll=coll))
    pot = mat("AK_terracotta", lambda n: bs.simple(n, (0.45, 0.17, 0.08), 0.8, noise=0.2, scale=20))
    out.append(bs.lathe(name + "_pot", [(0, 0), (0.10, 0), (0.14, 0.18), (0.15, 0.2), (0, 0.2)], pot, (1.05, 0.0, 0),
                        segs=24, coll=coll))
    import nieuwbouw as nb
    out += nb.shrub(name + "_plant", (0.93, -0.12, 0.17), (1.17, 0.12, 0.45), coll)
    return group(name, out, loc, yaw, coll)


def bouwhek(name, loc, yaw, n, coll, rng):
    """A run of Heras fence panels (3.5 x 2.0 m welded mesh, 50 x 200 mm, in a tube frame) standing in grey concrete-
    filled feet, coupled with clamps; panels lean a little against each other."""
    frame = galv()
    mesh_m = mat("AK_gaas", lambda n: bs.simple(n, (0.45, 0.46, 0.45), 0.5, metallic=1.0, noise=0.2))
    foot = plastic("AK_hekvoet", (0.12, 0.12, 0.12))
    out = []
    for i in range(n):
        x0 = i * 3.52
        pts = [[(x0, 0, 0.12, 0.02), (x0, 0, 2.0, 0.02), (x0 + 3.45, 0, 2.0, 0.02), (x0 + 3.45, 0, 0.12, 0.02),
                (x0, 0, 0.12, 0.02)]]
        wires = [[(x0 + 0.05 + k * 0.2, 0, 0.14, 0.002), (x0 + 0.05 + k * 0.2, 0, 1.98, 0.002)] for k in range(17)]
        wires += [[(x0, 0, 0.14 + k * 0.05, 0.002), (x0 + 3.45, 0, 0.14 + k * 0.05, 0.002)] for k in range(37)]
        p = [_curve(name + f"_frame{i}", pts, frame, coll), _curve(name + f"_gaas{i}", wires, mesh_m, coll, res=1)]
        tilt = math.radians(rng.uniform(-2.5, 2.5))
        for o in p:
            o.rotation_euler.x = tilt
        out += p
        for x in (x0 - 0.05, x0 + 3.5):
            out.append(tbox(name + f"_voet{i}{x}", x - 0.32, x + 0.32, -0.10, 0.10, 0.0, 0.14, foot, coll,
                            shrink=(0.04, 0.02), bevel=0.015))
    return group(name, out, loc, yaw, coll)


# ---------------------------------------------------------------------------- imperfections
def plas(name, loc, rx, ry, coll, rng):
    """A rain puddle in a dip of the asphalt or a sunken tile: a flat irregular disc, dark and mirror smooth, its edge
    damp (darker, glossier) - the sky shows in it."""
    m = mat("AK_plas", lambda n: _water_mat(n))
    bm = bmesh.new()
    k = 48
    c = bm.verts.new((0, 0, 0))
    ring = []
    ph = (rng.uniform(0, 6.3), rng.uniform(0, 6.3))   # one smooth wobbly outline, not a star
    for i in range(k):
        a = 2 * math.pi * i / k
        r = 1.0 + 0.18 * math.sin(2 * a + ph[0]) + 0.07 * math.sin(5 * a + ph[1])
        ring.append(bm.verts.new((rx * r * math.cos(a), ry * r * math.sin(a), 0)))
    for i in range(k):
        bm.faces.new((c, ring[i], ring[(i + 1) % k]))
    bs.uv_world(bm)
    o = bs.mesh_obj(name, bm, m, coll)
    o.location = loc
    return [o]


def _water_mat(n):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.02, 0.022, 1)
    b.inputs["Roughness"].default_value = 0.03
    return m


def lap(name, lo, hi, coll, kind="asfalt"):
    """A repair patch: a newer, darker rectangle of asphalt cut into the old (or a block of mismatched tiles), with a
    bitumen seam around it, a few mm proud of the road."""
    m = mat(f"AK_lap_{kind}", lambda n: bs.lib("asfalt", n, dirt=0.05, wear=0.0) if kind == "asfalt"
            else bs.lib("stoeptegels", n, color=(0.62, 0.60, 0.56), dirt=0.25))
    seam = mat("AK_naad", lambda n: bs.simple(n, (0.01, 0.01, 0.01), 0.25))
    return [bs.slab(name + "_naad", (lo[0] - 0.04, lo[1] - 0.04, lo[2]), (hi[0] + 0.04, hi[1] + 0.04, hi[2] - 0.002), seam,
                    coll=coll),
            bs.slab(name, lo, hi, m, coll=coll)]


def scheve_tegels(name, x0, y0, nx, ny, z, coll, rng, tile=0.30):
    """A patch of pavement tiles pushed up by a tree root or sunk over a soft spot: each tile its own slab, tilted a
    few degrees, a few mm up or down, the joints opened up and weedy."""
    m = mat("AK_tegel", lambda n: bs.lib("stoeptegels", n, dirt=0.55))
    out = []
    cx, cy = x0 + nx * tile / 2, y0 + ny * tile / 2
    for i in range(nx):
        for j in range(ny):
            x, y = x0 + i * tile, y0 + j * tile
            d = math.hypot(x + tile / 2 - cx, y + tile / 2 - cy) / (max(nx, ny) * tile / 2)
            lift = 0.006 + max(0.0, 1 - d) * rng.uniform(0.01, 0.04)
            rot = Matrix.Rotation(math.radians(rng.uniform(-3, 3) * (1 - d)), 3, Vector((rng.uniform(-1, 1),
                                                                                        rng.uniform(-1, 1), 0)).normalized())
            out.append(bs.slab(name + f"_{i}_{j}", (x + 0.004, y + 0.004, z - 0.03 + lift), (x + tile - 0.004,
                                                                                            y + tile - 0.004, z + lift),
                               m, coll=coll, rot=rot))
    return out


# ---------------------------------------------------------------------------- round 2: main streets and facades
def glass():
    import gevel
    return gevel.materials()["glass"]


def emissive_poster(name, png, strength=3.0):
    """A backlit advert/poster panel: the image as emission (no brands: a soft colour field)."""
    def make(n):
        m = bs.image_material(n, f"aankleding/{png}", 0.2, extend=True)
        nt = m.node_tree
        tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
        b = nt.nodes["Principled BSDF"]
        nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = strength
        return m
    return mat(name, make)


def bushokje(name, loc, yaw, coll, rng):
    """Glass bus shelter (4.0 x 1.5 x 2.5 m): grey steel posts, a back wall and one side of toughened glass with a
    frosted band, a flat roof with a fascia, a perch bench, a backlit poster at the open end; a haltepaal beside it with
    the blue bus flag and a timetable box. Glass grimy; the poster without any brand."""
    steel = paint("AK_abri", (0.10, 0.11, 0.11), wear=0.25, rust=0.1, dirt=0.4)
    out = []
    for x in (-2.0, 0.0, 2.0):
        for y in (0.0, 1.45):
            out.append(bs.slab(name + f"_post{x}{y}", (x - 0.04, y - 0.04, 0), (x + 0.04, y + 0.04, 2.45), steel, coll=coll))
    out.append(bs.slab(name + "_dak", (-2.15, -0.25, 2.45), (2.15, 1.6, 2.53), steel, bevel=0.01, coll=coll))
    out.append(bs.slab(name + "_dakglas", (-2.05, -0.15, 2.53), (2.05, 1.5, 2.55), glass(), coll=coll))
    g = glass()
    for k, (x0, x1) in enumerate(((-1.96, -0.04), (0.04, 1.96))):           # back wall
        out.append(bs.slab(name + f"_achter{k}", (x0, 1.43, 0.12), (x1, 1.45, 2.35), g, coll=coll))
        out.append(bs.slab(name + f"_band{k}", (x0, 1.425, 1.3), (x1, 1.428, 1.45), mat(
            "AK_mat", lambda n: bs.simple(n, (0.8, 0.8, 0.8), 0.6)), coll=coll))
    out.append(bs.slab(name + "_zij", (-2.01, 0.04, 0.12), (-1.99, 1.41, 2.35), g, coll=coll))
    out.append(bs.slab(name + "_poster_kast", (1.96, 0.0, 0.25), (2.06, 1.3, 2.2), steel, coll=coll))
    out.append(card(name + "_poster", [(1.955, 0.08, 0.35), (1.955, 1.22, 0.35), (1.955, 1.22, 2.1), (1.955, 0.08, 2.1)],
                    emissive_poster("AK_poster", "poster.png"), coll))
    wood = mat("AK_bankhout", lambda n: bs.lib("hout_kaal", n, dirt=0.4))
    out.append(bs.slab(name + "_bank", (-1.6, 1.12, 0.62), (0.9, 1.38, 0.66), wood, grain=0, bevel=0.005, coll=coll))
    for x in (-1.3, 0.6):
        out.append(bs.slab(name + f"_bankpoot{x}", (x - 0.02, 1.3, 0), (x + 0.02, 1.42, 0.62), steel, coll=coll))
    out.append(card(name + "_graf", [(-1.9, 1.448, 0.2), (-0.6, 1.448, 0.2), (-0.6, 1.448, 0.85), (-1.9, 1.448, 0.85)],
                    decal_mat("AK_stickers", "stickers.png", 0.35), coll))
    # haltepaal 0.8 m in front of the open end
    hx, hy = 2.9, 0.1
    out.append(bs.lathe(name + "_paal", [(0, 0), (0.04, 0), (0.04, 3.0), (0, 3.01)], galv(), (hx, hy, 0), segs=16, coll=coll))
    out.append(card(name + "_vlag", [(hx + 0.05, hy - 0.025, 2.4), (hx + 0.55, hy - 0.025, 2.4), (hx + 0.55, hy - 0.025, 2.9),
                                     (hx + 0.05, hy - 0.025, 2.9)], decal_mat("AK_bushalte", "bushalte.png", 0.4, alpha=False),
                    coll))
    out.append(bs.slab(name + "_vlagrug", (hx + 0.04, hy - 0.022, 2.39), (hx + 0.56, hy, 2.91), galv(), coll=coll))
    out.append(bs.slab(name + "_kastje", (hx - 0.22, hy - 0.09, 1.1), (hx + 0.22, hy - 0.04, 1.7), steel, bevel=0.01,
                       coll=coll))
    out.append(card(name + "_rooster", [(hx - 0.19, hy - 0.092, 1.13), (hx + 0.19, hy - 0.092, 1.13),
                                        (hx + 0.19, hy - 0.092, 1.67), (hx - 0.19, hy - 0.092, 1.67)],
                    decal_mat("AK_dienst", "dienstregeling.png", 0.3, alpha=False), coll))
    return group(name, out, loc, yaw, coll)


def led_lamp(name, loc, yaw, coll):
    """Modern street light: a 6 m tapered grey steel pole, a short arm and a flat LED head (the 2010s generation,
    next to the older green ones)."""
    pole = paint("AK_ledpaal", (0.20, 0.21, 0.21), wear=0.1, rust=0.05, dirt=0.3)
    out = [bs.lathe(name, [(0, 0), (0.09, 0), (0.085, 0.5), (0.05, 6.0), (0, 6.02)], pole, (0, 0, 0), segs=20, coll=coll),
           _curve(name + "_arm", [[(0, 0, 5.95, 0.03), (0.3, 0, 6.05, 0.03), (0.8, 0, 6.08, 0.028)]], pole, coll),
           tbox(name + "_kop", 0.7, 1.35, -0.14, 0.14, 5.98, 6.1, pole, coll, shrink=(0.05, 0.02), bevel=0.02),
           bs.slab(name + "_led", (0.76, -0.11, 5.975), (1.3, 0.11, 5.985), mat("AK_led", lambda n: bs.simple(
               n, (0.9, 0.9, 0.9), 0.2)), coll=coll)]
    return group(name, out, loc, yaw, coll)


def steiger(name, x0, x1, H, coll, rng, y0=-0.3):
    """Tube-and-clamp scaffolding against a facade (y = 0, facing -y): two rows of standards (0.3 and 1.3 m out) every
    2.5 m, ledgers and steel decks every 2 m, a toe board and guard rails on the outside, diagonal braces every other
    bay, base plates on timber sole boards; green debris net on the top lifts. Galvanised, splashed with paint."""
    t = galv()
    deck = mat("AK_steigerplank", lambda n: bs.lib("hout_kaal", n, dirt=0.6))
    net = mat("AK_net", lambda n: _net_mat(n))
    out, sp_ = [], []
    nb = max(1, int(round((x1 - x0) / 2.5)))
    xs = [x0 + (x1 - x0) * i / nb for i in range(nb + 1)]
    ys = (y0, y0 - 1.0)
    lifts = [2.0 * k for k in range(1, int(H / 2.0) + 1)]
    for x in xs:
        for y in ys:
            sp_.append([(x, y, 0.05, 0.024), (x, y, H + 1.0, 0.024)])
            out.append(bs.slab(name + f"_zool{x:.1f}{y}", (x - 0.12, y - 0.18, 0), (x + 0.12, y + 0.18, 0.04), deck, coll=coll))
    for z in [0.15] + lifts:
        for y in ys:
            sp_.append([(x0 - 0.2, y, z, 0.024), (x1 + 0.2, y, z, 0.024)])
        for x in xs:
            sp_.append([(x, ys[0] + 0.1, z, 0.024), (x, ys[1] - 0.1, z, 0.024)])
    for z in lifts:
        out.append(bs.slab(name + f"_vloer{z}", (x0, ys[1] + 0.05, z + 0.03), (x1, ys[0] - 0.05, z + 0.08), deck, coll=coll))
        out.append(bs.slab(name + f"_kant{z}", (x0, ys[1] - 0.04, z + 0.08), (x1, ys[1] - 0.01, z + 0.23), deck, coll=coll))
        for dz in (0.5, 1.0):
            sp_.append([(x0 - 0.2, ys[1] - 0.05, z + dz, 0.024), (x1 + 0.2, ys[1] - 0.05, z + dz, 0.024)])
    for i in range(0, nb, 2):                                                  # diagonal braces on the outside face
        sp_.append([(xs[i], ys[1] - 0.06, 0.2, 0.024), (xs[min(i + 2, nb)], ys[1] - 0.06, min(H, 2 * 2.5) + 0.2, 0.024)])
    out.append(_curve(name + "_buizen", sp_, t, coll, res=2))
    zn = lifts[-2] if len(lifts) > 1 else 0.0                                 # net over the top lifts
    out.append(card(name + "_net", [(x0, ys[1] - 0.09, zn), (x1, ys[1] - 0.09, zn), (x1, ys[1] - 0.09, H + 1.0),
                                    (x0, ys[1] - 0.09, H + 1.0)], net, coll))
    return out


def _net_mat(n):
    """Debris netting: a green fine mesh you half see through (alpha from a fine grid)."""
    import matlib
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.05, 0.22, 0.08, 1)
    b.inputs["Roughness"].default_value = 0.8
    g = matlib.G(nt)
    w = nt.nodes.new("ShaderNodeTexWave")
    w.inputs["Scale"].default_value = 400.0
    nt.links.new(g.n("TexCoord").outputs["UV"], w.inputs["Vector"])
    nt.links.new(w.outputs["Fac"], b.inputs["Alpha"])
    return m


def bouwkeet(name, loc, yaw, coll, rng):
    """Site cabin (bouwkeet): a 6.0 x 2.4 x 2.6 m steel container, white corrugated walls, a door with steps, two small
    barred windows, on timber beams; dirty along the bottom, a site sign on the end (no company name)."""
    wall = paint("AK_keet", (0.75, 0.74, 0.70), wear=0.3, rust=0.25, dirt=0.75)
    frame = paint("AK_keetframe", (0.10, 0.12, 0.12), wear=0.3, rust=0.4)
    out = [bs.slab(name + f"_balk{x}", (x - 0.12, -0.2, 0), (x + 0.12, 2.6, 0.15), mat(
               "AK_balk", lambda n: bs.lib("hout_kaal", n, dirt=0.7)), coll=coll) for x in (0.5, 3.0, 5.5)]
    out.append(bs.slab(name + "_bak", (0, 0, 0.15), (6.0, 2.4, 2.75), wall, coll=coll))
    out.append(bs.slab(name + "_bodem", (-0.03, -0.03, 0.15), (6.03, 2.43, 0.35), frame, coll=coll))
    out.append(bs.slab(name + "_dakrand", (-0.03, -0.03, 2.62), (6.03, 2.43, 2.78), frame, coll=coll))
    for k in range(40):                                                       # corrugation ribs on the long side
        x = 0.1 + k * 0.148
        out.append(bs.slab(name + f"_rib{k}", (x, -0.025, 0.36), (x + 0.05, 0.0, 2.6), wall, coll=coll))
    out.append(bs.slab(name + "_deur", (0.6, -0.04, 0.36), (1.5, -0.02, 2.4), frame, bevel=0.005, coll=coll))
    out.append(bs.slab(name + "_trap", (0.5, -0.65, 0), (1.6, -0.05, 0.3), galv(), coll=coll))
    for x in (2.6, 4.4):
        out.append(bs.slab(name + f"_raam{x}", (x, -0.045, 1.3), (x + 1.0, -0.035, 2.1), glass(), coll=coll))
        for k in range(5):
            out.append(bs.slab(name + f"_tralie{x}{k}", (x + 0.1 + k * 0.2, -0.07, 1.3), (x + 0.12 + k * 0.2, -0.05, 2.1),
                               frame, coll=coll))
    return group(name, out, loc, yaw, coll)


def schotel(name, loc, yaw, coll):
    """Satellite dish (80 cm) on a wall/rail bracket: dish, feed arm and LNB, the bracket and a cable dangling down."""
    white = mat("AK_schotel", lambda n: bs.simple(n, (0.75, 0.75, 0.72), 0.45, noise=0.1))
    rs = (0.0, 0.1, 0.2, 0.3, 0.4)                     # a thin shell 6 cm deep, rolled rim, not a solid lens
    prof = [(r, 0.06 * (r / 0.4) ** 2) for r in rs] + [(0.41, 0.064), (0.40, 0.07)] + \
        [(r, 0.008 + 0.06 * (r / 0.4) ** 2) for r in reversed(rs)]
    dish = bs.lathe(name + "_schotel", prof, white, (0, 0, 0), segs=40, coll=coll)
    dish.rotation_euler = (math.radians(60), 0, 0)       # facing out (-y) and up at the satellite
    dish.location = (0, -0.25, 0.0)
    out = [dish,
           _curve(name + "_arm", [[(0, -0.25, -0.35, 0.012), (0, -0.62, 0.05, 0.012)]], galv(), coll),
           bs.slab(name + "_lnb", (-0.03, -0.67, 0.02), (0.03, -0.57, 0.10), white, bevel=0.01, coll=coll),
           _curve(name + "_beugel", [[(0, 0.0, -0.1, 0.02), (0, -0.25, -0.1, 0.02)]], galv(), coll),
           _curve(name + "_kabel", [[(0, -0.6, 0.0, 0.004), (0.05, -0.3, -0.4, 0.004), (0.03, -0.05, -1.2, 0.004)]],
                  sp.materials()["rubber"], coll)]
    return group(name, out, loc, yaw, coll)


def airco(name, loc, yaw, coll):
    """Split-airco outdoor unit (0.80 x 0.30 x 0.55 m) on wall brackets: white casing, a round fan grille, side fins,
    pipes in white trunking running into the wall, a rust-streaked drip below."""
    white = mat("AK_airco", lambda n: bs.simple(n, (0.72, 0.72, 0.70), 0.5, noise=0.15, scale=8))
    dark = mat("AK_rooster", lambda n: bs.simple(n, (0.03, 0.03, 0.03), 0.6))
    out = [bs.slab(name + "_kast", (-0.4, -0.38, 0.0), (0.4, -0.08, 0.55), white, bevel=0.01, coll=coll),
           bs.slab(name + "_goot", (0.3, -0.06, -0.8), (0.38, 0.0, 0.25), white, coll=coll)]
    g = bs.lathe(name + "_fan", [(0, 0), (0.2, 0), (0.2, 0.01), (0, 0.01)], dark, (0, 0, 0), segs=32, coll=coll)
    g.rotation_euler = (math.pi / 2, 0, 0)
    g.location = (-0.1, -0.381, 0.275)
    out.append(g)
    for k in range(5):
        out.append(bs.slab(name + f"_spaak{k}", (-0.3, -0.39, 0.1 + k * 0.08), (0.1, -0.385, 0.11 + k * 0.08), white,
                           coll=coll))
    for x in (-0.3, 0.3):
        out.append(bs.slab(name + f"_steun{x}", (x - 0.02, -0.42, -0.04), (x + 0.02, 0.0, 0.0), galv(), coll=coll))
    return group(name, out, loc, yaw, coll)


def wasrek(name, loc, yaw, coll, rng):
    """Folding clothes rack with washing: thin rails on an A-frame, towels, shirts and socks hanging as cloth
    (slightly bent slabs), mixed faded colours."""
    out = []
    for s in (-1, 1):
        out.append(_curve(name + f"_poot{s}", [[(-0.5, s * 0.35, 0, 0.008), (-0.5, 0, 0.9, 0.008), (-0.5, -s * 0.35, 0,
                                                                                                    0.008)],
                                               [(0.5, s * 0.35, 0, 0.008), (0.5, 0, 0.9, 0.008), (0.5, -s * 0.35, 0, 0.008)]],
                          galv(), coll))
    rails = [[(-0.55, y, z, 0.004), (0.55, y, z, 0.004)] for y, z in ((-0.2, 0.65), (-0.1, 0.78), (0.1, 0.78), (0.2, 0.65),
                                                                      (0, 0.9))]
    out.append(_curve(name + "_stangen", rails, galv(), coll))
    cols = ((0.6, 0.1, 0.1), (0.1, 0.2, 0.5), (0.8, 0.8, 0.75), (0.2, 0.4, 0.3), (0.7, 0.55, 0.2), (0.1, 0.1, 0.1))
    for k, (y, z) in enumerate(((-0.2, 0.65), (-0.1, 0.78), (0.1, 0.78), (0.2, 0.65))):
        x = -0.5
        while x < 0.45:
            w = rng.uniform(0.15, 0.45)
            h = rng.uniform(0.2, 0.55)
            c = rng.choice(cols)
            cl = mat(f"AK_was{cols.index(c)}", lambda n, c=c: bs.simple(n, c, 0.9, noise=0.2, scale=30))
            out.append(bs.slab(name + f"_doek{k}{x:.2f}", (x, y - 0.006, z - h), (x + w, y + 0.006, z), cl, coll=coll))
            x += w + rng.uniform(0.02, 0.1)
    return group(name, out, loc, yaw, coll)


def dichtgetimmerd(name, x0, z0, x1, z1, coll, y=-0.02):
    """A window boarded up with weathered plywood (facade at y = 0 facing -y), screwed at the corners, tagged."""
    ply = mat("AK_multiplex", lambda n: bs.lib("hout_kaal", n, dirt=0.6))
    return [bs.slab(name, (x0 - 0.05, y - 0.018, z0 - 0.05), (x1 + 0.05, y, z1 + 0.05), ply, coll=coll),
            card(name + "_graf", [(x0, y - 0.02, z0 + 0.1), (x1, y - 0.02, z0 + 0.1), (x1, y - 0.02, z1 - 0.1),
                                  (x0, y - 0.02, z1 - 0.1)], decal_mat("AK_graffiti", "graffiti.png", 0.6), coll)]


def bovenleiding(name, x0, x1, yl, yr, coll, step=30.0):
    """Tram overhead line along x: green-grey steel masts on both pavements every ~30 m, span wires between them and
    the contact wire with its messenger above the middle of the road at 6.0 / 6.6 m."""
    pole = paint("AK_mast", (0.12, 0.16, 0.14), wear=0.3, rust=0.3)
    out, wires = [], []
    x = x0
    ym = (yl + yr) / 2
    while x <= x1:
        for y in (yl, yr):
            out.append(bs.lathe(name + f"_mast{x:.0f}{y:.0f}", [(0, 0), (0.12, 0), (0.1, 1.0), (0.08, 7.5), (0.1, 7.55),
                                                                (0, 7.6)], pole, (x, y, 0), segs=16, coll=coll))
        wires.append([(x, yl, 7.2, 0.006), (x, ym, 6.75, 0.006), (x, yr, 7.2, 0.006)])
        x += step
    wires.append([(x0, ym, 6.0, 0.007), (x - step, ym, 6.0, 0.007)])
    wires.append([(x0, ym, 6.6, 0.006), (x - step, ym, 6.6, 0.006)])
    xx = x0
    while xx < x - step:                                                      # droppers
        wires.append([(xx, ym, 6.0, 0.003), (xx, ym, 6.6, 0.003)])
        xx += 6.0
    out.append(_curve(name + "_draden", wires, mat("AK_koper", lambda n: bs.simple(n, (0.15, 0.12, 0.08), 0.4,
                                                                                  metallic=1.0)), coll, res=1))
    return out
