"""Shop types for the winkelpui (stadsaudit 09-12, Rafi: "shops that look like what they are", outside only).

gevel.shopfront() builds the glazed front, stallriser and fascia board; for a spec with s["shop_type"] it calls dress()
here, which adds the type's lettering on the fascia, an awning or a blade sign (uithangbord) on a bracket, a window
display (props or cards behind the glass, posters on it) and the stuff on the pavement in front. apply(s, kind) sets
the type's pui colours on the spec before gevel.build. Names and signs are invented (winkels_tex.py), never brands.

Front coordinates as in gevel: x along the front (ox + x), y < 0 is the street, z up from the street (pavement +0.12).
"""
import json
import math
import pathlib
import sys

import bmesh
import bpy

import aankleding as ak
import build_shed as bs

ROOT = pathlib.Path(__file__).resolve().parents[2]
PAVE = 0.12
ASPECT = json.loads((ROOT / "assets" / "decals" / "winkels" / "letters.json").read_text(encoding="utf-8"))

# kind: frame (pui), fascia board, awning stripes (a, b) or None, blade sign, lit lettering
TYPES = dict(
    restaurant=dict(frame=(0.05, 0.12, 0.08), fascia=(0.04, 0.10, 0.07), awning=((0.05, 0.13, 0.08),) * 2, lit=False),
    cafe=dict(frame=(0.12, 0.06, 0.03), fascia=(0.10, 0.05, 0.025), awning=None, blade="cafe", lit=True),
    coffeeshop=dict(frame=(0.02, 0.025, 0.02), fascia=(0.015, 0.02, 0.015), awning=None, blade="coffeeshop", lit=True),
    souvenir=dict(frame=(0.55, 0.05, 0.04), fascia=(0.50, 0.04, 0.03), awning=((0.55, 0.05, 0.04), (0.85, 0.85, 0.82)), lit=False),
    super=dict(frame=(0.75, 0.75, 0.72), fascia=(0.04, 0.12, 0.30), awning=None, lit=True),
    kleding=dict(frame=(0.02, 0.02, 0.02), fascia=(0.80, 0.78, 0.72), awning=None, lit=False),
    barbier=dict(frame=(0.015, 0.015, 0.015), fascia=(0.012, 0.012, 0.012), awning=None, blade="barbier", lit=False),
    kapsalon=dict(frame=(0.72, 0.62, 0.58), fascia=(0.80, 0.70, 0.66), awning=None, blade="kapsalon", lit=False),
    bakker=dict(frame=(0.75, 0.72, 0.62), fascia=(0.30, 0.06, 0.04), awning=((0.45, 0.06, 0.05), (0.85, 0.82, 0.75)),
                blade="bakker", lit=False),
    slager=dict(frame=(0.80, 0.80, 0.78), fascia=(0.40, 0.03, 0.04), awning=((0.50, 0.04, 0.05), (0.88, 0.88, 0.86)),
                blade="slager", lit=False),
    bloemist=dict(frame=(0.10, 0.22, 0.14), fascia=(0.08, 0.20, 0.12), awning=((0.10, 0.25, 0.14), (0.85, 0.85, 0.80)), lit=False),
    snack=dict(frame=(0.70, 0.08, 0.05), fascia=(0.80, 0.08, 0.05), awning=None, blade="snack", lit=True),
    shoarma=dict(frame=(0.12, 0.12, 0.12), fascia=(0.45, 0.04, 0.04), awning=None, lit=True),
    tabak=dict(frame=(0.04, 0.10, 0.30), fascia=(0.03, 0.09, 0.28), awning=None, blade="tabak", lit=False),
    apotheek=dict(frame=(0.80, 0.80, 0.80), fascia=(0.05, 0.32, 0.15), awning=None, blade="apotheek", lit=True),
    opticien=dict(frame=(0.70, 0.70, 0.70), fascia=(0.72, 0.72, 0.70), awning=None, blade="opticien", lit=False),
    fiets=dict(frame=(0.15, 0.15, 0.16), fascia=(0.45, 0.05, 0.04), awning=None, blade="fiets", lit=False),
    makelaar=dict(frame=(0.05, 0.10, 0.22), fascia=(0.04, 0.09, 0.20), awning=None, lit=True),
    bank=dict(frame=(0.30, 0.30, 0.32), fascia=(0.04, 0.16, 0.22), awning=None, lit=True),
)


def apply(s, kind):
    """The type's pui: frame colour, fascia (gevel's door_m colours the fascia board), no stoop."""
    t = TYPES[kind]
    s.update(shop=True, shop_type=kind, frame=t["frame"], door=t["fascia"], steps=0)
    return s


# ---------------------------------------------------------------------------- materials
def img(name, png, rough=0.5, alpha=True, emit=0.0):
    def make(n):
        m = bs.image_material(n, f"winkels/{png}", rough, extend=True)
        nt = m.node_tree
        tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
        b = nt.nodes["Principled BSDF"]
        if alpha:
            nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
        if emit:
            nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit
        return m
    return ak.mat(name, make)


def plain(name, rgb, rough=0.6, metallic=0.0, noise=0.2, scale=20.0):
    return ak.mat(name, lambda n: bs.simple(n, rgb, rough, metallic=metallic, noise=noise, scale=scale))


def stripes(name, a, b, width=0.25):
    """Awning canvas: stripes along the fall line, by object x (the awning is built in front coordinates)."""
    def make(n):
        m = bs.simple(n, a, 0.85, noise=0.15, scale=10.0)
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs[0])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation, mul.inputs[1].default_value = "MULTIPLY", 1.0 / width
        nt.links.new(sep.outputs["X"], mul.inputs[0])
        fr = nt.nodes.new("ShaderNodeMath")
        fr.operation = "PINGPONG"
        fr.inputs[1].default_value = 1.0
        nt.links.new(mul.outputs[0], fr.inputs[0])
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation, gt.inputs[1].default_value = "GREATER_THAN", 0.5
        nt.links.new(fr.outputs[0], gt.inputs[0])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*a, 1.0)
        mix.inputs[7].default_value = (*b, 1.0)
        nt.links.new(gt.outputs[0], mix.inputs[0])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        return m
    return ak.mat(name, make)


def card(name, corners, m, coll, both=False):
    """A printed quad; both: a second print back to back, 5 mm apart (coplanar faces flicker), each reading the right
    way round from its own side."""
    if not both:
        return [ak.card(name, corners, m, coll)]
    from mathutils import Vector
    c = [Vector(p) for p in corners]
    n = (c[1] - c[0]).cross(c[3] - c[0]).normalized() * 0.0025
    return [ak.card(name, [tuple(p + n) for p in c], m, coll),
            ak.card(name + "_b", [tuple(p - n) for p in (c[1], c[0], c[3], c[2])], m, coll)]


def ycard(name, x, y0, y1, z0, z1, m, coll, both=True):
    """A card in the y-z plane at x (blade signs stick out of the front)."""
    return card(name, [(x, y1, z0), (x, y0, z0), (x, y0, z1), (x, y1, z1)], m, coll, both)


def xcard(name, x0, x1, y, z0, z1, m, coll, both=False):
    """A card in the x-z plane facing the street (-y)."""
    return card(name, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], m, coll, both)


def box(name, lo, hi, m, coll, bevel=0.0):
    return bs.slab(name, lo, hi, m, coll=coll, bevel=bevel)


def blob(name, loc, r, sz, m, coll, segs=10):
    """A squashed sphere (bread, fruit, a flower head): lathe of an ellipse."""
    prof = [(r * math.sin(a), sz * (1 - math.cos(a))) for a in (math.pi * k / 6 for k in range(7))]
    return bs.lathe(name, prof, m, loc, segs=segs, coll=coll)


# ---------------------------------------------------------------------------- parts
def lettering(name, kind, X0, X1, z1, coll, lit):
    """The shop's name on its fascia board (gevel: board y -0.06, z1 .. z1 + 0.42)."""
    a = ASPECT[kind]
    W = X1 - X0 - 0.3
    h = min(0.36, W / a)
    w = h * a
    xc = (X0 + X1) / 2
    zc = z1 + 0.21
    m = img(f"WK_letters_{kind}", f"letters_{kind}.png", 0.4, emit=2.5 if lit else 0.0)
    return xcard(name + "_naam", xc - w / 2, xc + w / 2, -0.066, zc - h / 2, zc + h / 2, m, coll)


def awning(name, X0, X1, z1, a, b, coll, depth=1.25, drop=0.75):
    """Zonnescherm: sloping striped canvas from above the pui, a straight valance, two folding arms."""
    m = stripes(f"WK_doek_{a}_{b}", a, b)
    iron = plain("WK_ijzer", (0.05, 0.05, 0.05), 0.4, metallic=0.8)
    zt, zb = z1 + 0.02, z1 + 0.02 - drop
    bm = bmesh.new()
    v = [bm.verts.new(p) for p in ((X0, -0.08, zt), (X1, -0.08, zt), (X1, -depth, zb), (X0, -depth, zb))]
    bm.faces.new(v)
    for x in (X0, X1):                                        # closed cheeks
        bm.faces.new([bm.verts.new(p) for p in ((x, -0.08, zt), (x, -depth, zb), (x, -0.08, zb))])
    out = [bs.mesh_obj(name + "_doek", bm, m, coll),
           box(name + "_val", (X0, -depth - 0.01, zb - 0.22), (X1, -depth + 0.005, zb), m, coll),
           box(name + "_kast", (X0 - 0.05, -0.16, zt - 0.02), (X1 + 0.05, -0.02, zt + 0.12), iron, coll, bevel=0.01)]
    for x in (X0 + 0.15, X1 - 0.15):
        out.append(bs.slab(name + f"_arm{x:.1f}", (x - 0.015, -depth + 0.05, zb + 0.02), (x + 0.015, -0.1, zb + 0.06), iron,
                           coll=coll))
    return out


def blade(name, kind, x, z, coll, size=0.62, lit=False):
    """Uithangbord: a wrought bracket from the wall, the sign hanging under it, printed on both faces."""
    iron = plain("WK_ijzer", (0.05, 0.05, 0.05), 0.4, metallic=0.8)
    m = img(f"WK_blade_{kind}", f"blade_{kind}.png", 0.45, emit=1.5 if lit else 0.0)
    y0, y1 = -0.25, -0.25 - size
    out = [box(name + "_arm", (x - 0.015, y1 - 0.12, z + 0.02), (x + 0.015, -0.01, z + 0.06), iron, coll),
           box(name + "_voet", (x - 0.08, -0.02, z - 0.25), (x + 0.08, 0.0, z + 0.12), iron, coll),
           box(name + "_schoor", (x - 0.012, -0.30, z - 0.18), (x + 0.012, -0.02, z - 0.15), iron, coll)]
    for yy in (y0 + 0.05, y1 - 0.05):
        out.append(box(name + f"_ketting{yy:.2f}", (x - 0.006, yy - 0.006, z - 0.10), (x + 0.006, yy + 0.006, z + 0.02),
                       iron, coll))
    out += ycard(name + "_bord", x, y0, y1, z - 0.10 - size, z - 0.10, m, coll)
    out.append(box(name + "_rand", (x - 0.01, y1, z - 0.10 - size), (x + 0.01, y0, z - 0.10 - size + 0.005), iron, coll))
    return out


def lightbox(name, png, x0, x1, z0, z1, coll, y=-0.10, d=0.16):
    """A backlit box flat on the front (menu over a snackbar, the brewery's box over the café door)."""
    shell = plain("WK_lichtbak", (0.08, 0.08, 0.08), 0.4, metallic=0.5)
    m = img(f"WK_lb_{png}", png, 0.3, alpha=False, emit=2.0)
    return [box(name + "_kast", (x0, y, z0), (x1, y + d, z1), shell, coll, bevel=0.005)] + \
        xcard(name + "_vlak", x0 + 0.03, x1 - 0.03, y - 0.002, z0 + 0.03, z1 - 0.03, m, coll)


def aboard(name, png, x, y, yaw_side, coll, h=1.0, w=0.62):
    """Stoepbord: an A-frame on the pavement, the same print on both faces."""
    wood = plain("WK_bordhout", (0.22, 0.14, 0.08), 0.7)
    m = img(f"WK_ab_{png}", png, 0.6, alpha=False)
    t = 0.18                                      # half the spread at the foot
    out = []
    for s_, k in ((-1, "v"), (1, "a")):
        yb, yt = y + s_ * t, y + s_ * 0.02
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new(p) for p in ((x - w / 2, yb, PAVE), (x + w / 2, yb, PAVE),
                                                     (x + w / 2, yt, PAVE + h), (x - w / 2, yt, PAVE + h))])
        uvl = bm.loops.layers.uv.new("UVMap")
        uvs = ((0, 0), (1, 0), (1, 1), (0, 1)) if s_ < 0 else ((1, 0), (0, 0), (0, 1), (1, 1))
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv
        if s_ > 0:
            f.normal_flip()
        out.append(bs.mesh_obj(f"{name}_{k}", bm, m, coll))
        out.append(box(f"{name}_{k}_l", (x - w / 2 - 0.03, min(yb, yt) - 0.01, PAVE), (x - w / 2, max(yb, yt) + 0.01, PAVE + h),
                       wood, coll))
        out.append(box(f"{name}_{k}_r", (x + w / 2, min(yb, yt) - 0.01, PAVE), (x + w / 2 + 0.03, max(yb, yt) + 0.01, PAVE + h),
                       wood, coll))
    return out


def crate(name, x, y, z, fruit_rgb, coll, rng, w=0.5, d=0.35, h=0.22):
    wood = plain("WK_kist", (0.55, 0.42, 0.28), 0.8, noise=0.4)
    out = [box(name + "_b", (x - w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z + 0.02), wood, coll)]
    for sx in (-1, 1):
        out.append(box(name + f"_s{sx}", (x + sx * w / 2 - (0.015 if sx > 0 else 0), y - d / 2, z),
                       (x + sx * w / 2 + (0.0 if sx > 0 else 0.015), y + d / 2, z + h), wood, coll))
    for sy in (-1, 1):
        for zz in (0.02, 0.12):
            out.append(box(name + f"_l{sy}{zz}", (x - w / 2, y + sy * d / 2 - 0.007, z + zz), (x + w / 2, y + sy * d / 2 + 0.007,
                                                                                               z + zz + 0.07), wood, coll))
    m = plain(f"WK_fruit_{fruit_rgb}", fruit_rgb, 0.45, noise=0.3, scale=60.0)
    r = 0.045
    for i in range(int(w / (2 * r))):
        for j in range(int(d / (2 * r))):
            for layer in range(2):
                px = x - w / 2 + r + i * 2 * r + rng.uniform(-0.01, 0.01) + layer * r
                py = y - d / 2 + r + j * 2 * r + rng.uniform(-0.01, 0.01) + layer * r
                if layer and (px > x + w / 2 - r or py > y + d / 2 - r):
                    continue
                out.append(blob(f"{name}_f{i}_{j}_{layer}", (px, py, z + 0.02 + layer * 0.06 + h * 0.35), r, 2 * r * 0.9, m,
                                coll, segs=8))
    return out


def bucket_flowers(name, x, y, rgb, coll, rng, n=9, h=0.55):
    zinc = plain("WK_zink", (0.45, 0.46, 0.47), 0.35, metallic=0.9)
    stem = plain("WK_steel", (0.10, 0.22, 0.06), 0.6)
    head = plain(f"WK_bloem_{rgb}", rgb, 0.55, noise=0.2)
    out = [bs.lathe(name + "_emmer", [(0.0, 0.0), (0.13, 0.0), (0.16, 0.30), (0.155, 0.30), (0.12, 0.02), (0.0, 0.02)], zinc,
                    (x, y, PAVE), segs=20, coll=coll)]
    for k in range(n):
        a, rr = rng.uniform(0, 6.28), rng.uniform(0.0, 0.10)
        bx, by = x + rr * math.cos(a), y + rr * math.sin(a)
        top = PAVE + h + rng.uniform(-0.08, 0.08)
        lean = rng.uniform(0.0, 0.10)
        tx, ty = bx + lean * math.cos(a), by + lean * math.sin(a)
        out.append(bs.slab(f"{name}_st{k}", (tx - 0.005, ty - 0.005, PAVE + 0.1), (tx + 0.005, ty + 0.005, top), stem, coll=coll))
        out.append(blob(f"{name}_kop{k}", (tx, ty, top - 0.02), 0.035, 0.07, head, coll, segs=8))
    return out


def mannequin(name, x, y, z, rgb, coll):
    """Etalagepop: stand, legs in trousers or a skirt, torso in a coloured top, faceless head."""
    white = plain("WK_pop", (0.85, 0.84, 0.82), 0.3)
    cloth = plain(f"WK_kleding_{rgb}", rgb, 0.9, noise=0.2, scale=80.0)
    return [bs.lathe(name + "_voet", [(0, 0), (0.18, 0), (0.18, 0.02), (0.012, 0.03), (0.012, 0.25), (0, 0.25)], white,
                     (x, y, z), segs=20, coll=coll),
            bs.lathe(name + "_benen", [(0, 0.25), (0.10, 0.25), (0.14, 0.75), (0.17, 0.95), (0, 0.95)], cloth, (x, y, z), segs=16,
                     coll=coll),
            bs.lathe(name + "_romp", [(0, 0.95), (0.16, 0.95), (0.14, 1.15), (0.17, 1.35), (0.19, 1.42), (0.07, 1.50), (0, 1.50)],
                     cloth, (x, y, z), segs=16, coll=coll),
            bs.lathe(name + "_hoofd", [(0, 1.50), (0.04, 1.50), (0.04, 1.56), (0.085, 1.62), (0.09, 1.70), (0.06, 1.78),
                                       (0, 1.80)], white, (x, y, z), segs=16, coll=coll)]


# ---------------------------------------------------------------------------- per type
def window_floor(name, X0, X1, z0, coll, m=None):
    """The display floor just behind the glass (y 0.2 .. 1.0), at the sill height."""
    m = m or plain("WK_etalagevloer", (0.35, 0.33, 0.30), 0.6)
    return [box(name + "_vloer", (X0 + 0.1, 0.18, z0 - 0.05), (X1 - 0.1, 1.0, z0), m, coll)]


def dress(kind, name, ox, x0, z0, x1, z1, s, mats, coll, rng, disp=None):
    """disp: the display window's span (local x) beside the shop door; the sign and awning take the whole pui."""
    t = TYPES[kind]
    F0, F1 = ox + x0, ox + x1
    X0, X1 = (ox + disp[0], ox + disp[1]) if disp else (F0, F1)
    W = X1 - X0
    out = lettering(name, kind, F0, F1, z1, coll, t["lit"])
    if t["awning"]:
        out += awning(name + "_scherm", F0 + 0.05, F1 - 0.05, z1, *t["awning"], coll)
    if t.get("blade"):
        out += blade(name + "_uithang", t["blade"], F1 + 0.35, z1 + 1.05, coll, lit=kind in ("apotheek",))
    fn = globals().get("_" + kind)
    if fn:
        out += fn(name, X0, X1, W, z0, z1, coll, rng)
    for o in out:                  # signs and goods keep their own look: gevel's aging layer leaves them alone
        for sl in getattr(o, "material_slots", ()):
            if sl.material:
                sl.material["noage"] = True
    roots, seen = [], set()        # grouped props (ak.group) hang under their empty: gevel parents the empty
    for o in out:
        r = o
        while r.parent:
            r = r.parent
        if r.name not in seen:
            seen.add(r.name)
            roots.append(r)
    for r in roots:                # build_tile exports these in their own mesh (tile_<k>_winkel, own material budget)
        for o in [r] + list(r.children_recursive):
            o["winkel"] = True
    return roots


def _restaurant(name, X0, X1, W, z0, z1, coll, rng):
    sys.path.insert(0, str(ROOT / "tools" / "district"))
    import plein                           # the square's bistro set
    m = plein.M()
    out = aboard(name + "_menu", "menu_restaurant.png", X0 + 0.5, -0.6, 0, coll)
    for k, x in enumerate((X0 + 1.6, X0 + 1.6 + 1.7) if W > 3.6 else (X0 + 1.6,)):
        out += ak.group(f"{name}_tafel{k}", plein.table(f"{name}_t{k}", m, coll), (x, -1.0, PAVE), 0.0, coll)
        for j, (dx, yaw) in enumerate(((-0.55, -math.pi / 2), (0.55, math.pi / 2))):
            out += ak.group(f"{name}_stoel{k}{j}", plein.chair(f"{name}_c{k}{j}", m, coll, rng), (x + dx, -1.0, PAVE), yaw, coll)
    lamp = plain("WK_tafellamp", (0.9, 0.85, 0.7), 0.3)
    out += [blob(f"{name}_kaars{k}", (X0 + 0.6 + k * (W - 1.2) / 3, 0.5, z0), 0.04, 0.10, lamp, coll) for k in range(4)]
    return out + window_floor(name, X0, X1, z0, coll)


def _cafe(name, X0, X1, W, z0, z1, coll, rng):
    out = lightbox(name + "_bier", "lichtbak_cafe.png", X0 + 0.2, X0 + 0.2 + min(1.8, W - 0.4), z1 + 0.5, z1 + 1.15, coll)
    out += xcard(name + "_vitrage", X0 + 0.1, X1 - 0.1, 0.17, z0 + 0.05, z0 + 0.85,
                 plain("WK_vitragewit", (0.50, 0.46, 0.40), 0.9, noise=0.4, scale=200.0), coll)
    bench = plain("WK_bankhout", (0.25, 0.14, 0.07), 0.7)
    out += [box(name + "_bank", (X0 + 0.3, -0.55, PAVE + 0.42), (X0 + 2.0, -0.15, PAVE + 0.47), bench, coll),
            box(name + "_bankl", (X0 + 0.35, -0.5, PAVE), (X0 + 0.42, -0.2, PAVE + 0.42), bench, coll),
            box(name + "_bankr", (X0 + 1.88, -0.5, PAVE), (X0 + 1.95, -0.2, PAVE + 0.42), bench, coll)]
    out += aboard(name + "_bord", "menu_cafe.png", X1 - 0.5, -0.6, 0, coll)
    return out


def _coffeeshop(name, X0, X1, W, z0, z1, coll, rng):
    film = img("WK_folie", "folie_coffeeshop.png", 0.8)
    return xcard(name + "_folie", X0 + 0.1, X1 - 0.1, 0.12, z0 + 0.1, z1 - 0.1, film, coll)


def _souvenir(name, X0, X1, W, z0, z1, coll, rng):
    out = []
    cards = img("WK_kaarten", "ansichtkaarten.png", 0.5, alpha=False)
    iron = plain("WK_rekwit", (0.8, 0.8, 0.8), 0.4, metallic=0.6)
    x, y = X0 + 0.5, -0.55                     # postcard spinner
    out.append(box(name + "_paal", (x - 0.015, y - 0.015, PAVE), (x + 0.015, y + 0.015, PAVE + 1.75), iron, coll))
    for k, (dx, dy, ax) in enumerate(((0, -0.16, "x"), (0, 0.16, "x"), (-0.16, 0, "y"), (0.16, 0, "y"))):
        if ax == "x":
            out += xcard(f"{name}_kaart{k}", x - 0.15, x + 0.15, y + dy, PAVE + 0.7, PAVE + 1.65, cards, coll, both=True)
        else:
            out += ycard(f"{name}_kaart{k}", x + dx, y - 0.15, y + 0.15, PAVE + 0.7, PAVE + 1.65, cards, coll)
    clog = plain("WK_klomp", (0.85, 0.65, 0.10), 0.5, noise=0.2)
    table = plain("WK_tafelhout", (0.45, 0.30, 0.18), 0.7)
    tx = X0 + 1.2
    out += [box(name + "_tafel", (tx, -0.75, PAVE + 0.7), (tx + 1.2, -0.25, PAVE + 0.74), table, coll),
            box(name + "_tpoot", (tx + 0.05, -0.7, PAVE), (tx + 1.15, -0.3, PAVE + 0.7),
                plain("WK_kleed", (0.55, 0.05, 0.04), 0.9), coll)]
    for k in range(6):                         # clogs in pairs on the table
        cx, cy = tx + 0.12 + (k // 2) * 0.38 + (k % 2) * 0.13, -0.5
        o = blob(f"{name}_klomp{k}", (cx, cy, PAVE + 0.74), 0.06, 0.09, clog, coll)
        o.scale.y = 2.4                # a klomp: long, round-toed, a dark opening on top
        out.append(o)
        out.append(blob(f"{name}_klompgat{k}", (cx, cy + 0.04, PAVE + 0.80), 0.035, 0.035, plain("WK_klompgat", (0.08, 0.05,
                                                                                                          0.02), 0.8), coll))
    for k, rgb in enumerate(((0.80, 0.05, 0.10), (0.95, 0.80, 0.10), (0.90, 0.45, 0.60))):   # = the bloemist's colours
        out += bucket_flowers(f"{name}_tulp{k}", X1 - 0.35 - k * 0.38, -0.35, rgb, coll, rng, n=12, h=0.45)
    plate = img("WK_delfts", "delfts.png", 0.15, alpha=False)
    for k in range(int(W / 0.5) - 1):          # Delft-blue plates standing in the window
        cx = X0 + 0.4 + k * 0.5
        out += xcard(f"{name}_bord{k}", cx - 0.17, cx + 0.17, 0.35, z0 + 0.6, z0 + 0.94, plate, coll)
    return out + window_floor(name, X0, X1, z0, coll)


def _super(name, X0, X1, W, z0, z1, coll, rng):
    out = lightbox(name + "_open", "lichtbak_super.png", X1 - 1.4, X1 - 0.2, z0 - 0.42, z0 - 0.12, coll, y=-0.02, d=0.06) \
        if W > 2.0 else []
    for k in range(min(3, int(W / 1.2))):
        m = img(f"WK_poster{k}", f"poster_super_{k}.png", 0.6, alpha=False)
        cx = X0 + 0.6 + k * 1.15
        out += xcard(f"{name}_poster{k}", cx - 0.30, cx + 0.30, 0.16, z0 + 0.6, z0 + 1.44, m, coll)
    stall = plain("WK_kraam", (0.18, 0.18, 0.18), 0.5, metallic=0.6)
    sx0, sx1 = X0 + 0.3, min(X1 - 0.3, X0 + 3.0)
    out += [box(name + "_kraam", (sx0, -0.95, PAVE + 0.55), (sx1, -0.15, PAVE + 0.58), stall, coll),
            box(name + "_kraampoot", (sx0 + 0.05, -0.9, PAVE), (sx0 + 0.1, -0.2, PAVE + 0.55), stall, coll),
            box(name + "_kraampoot2", (sx1 - 0.1, -0.9, PAVE), (sx1 - 0.05, -0.2, PAVE + 0.55), stall, coll)]
    fruit = ((0.55, 0.04, 0.03), (0.85, 0.40, 0.02), (0.45, 0.65, 0.10), (0.90, 0.75, 0.10), (0.25, 0.45, 0.08),
             (0.60, 0.08, 0.10))
    n = int((sx1 - sx0) / 0.52)
    for k in range(n):
        for j, yy in enumerate((-0.73, -0.37)):
            out += crate(f"{name}_kist{k}{j}", sx0 + 0.27 + k * 0.52, yy, PAVE + 0.58, fruit[(k * 2 + j) % len(fruit)], coll, rng)
    return out


def _kleding(name, X0, X1, W, z0, z1, coll, rng):
    out = []
    cols = ((0.05, 0.06, 0.12), (0.55, 0.45, 0.30), (0.45, 0.05, 0.06), (0.75, 0.72, 0.66), (0.10, 0.20, 0.15))
    n = max(1, min(4, int(W / 1.3)))
    for k in range(n):
        out += mannequin(f"{name}_pop{k}", X0 + (k + 0.5) * W / n, 0.6, z0, rng.choice(cols), coll)
    spot = plain("WK_spot", (1.0, 0.95, 0.85), 0.3)
    out += [blob(f"{name}_spot{k}", (X0 + (k + 0.5) * W / n, 0.5, z1 - 0.12), 0.04, 0.06, spot, coll) for k in range(n)]
    return out + window_floor(name, X0, X1, z0, coll, plain("WK_witvloer", (0.82, 0.80, 0.76), 0.3))


def _barbier(name, X0, X1, W, z0, z1, coll, rng):
    pole = img("WK_paal", "barberpaal.png", 0.25, alpha=False)
    chrome = plain("WK_chroom", (0.8, 0.8, 0.8), 0.15, metallic=1.0)
    x, y = X0 - 0.35, -0.16
    return [bs.lathe(name + "_paal", [(0, 0), (0.07, 0), (0.07, 0.75), (0, 0.75)], pole, (x, y, z0 + 0.4), segs=24, coll=coll),
            bs.lathe(name + "_kap", [(0, 0), (0.085, 0), (0.09, 0.06), (0.05, 0.12), (0, 0.13)], chrome, (x, y, z0 + 1.15),
                     segs=24, coll=coll),
            bs.lathe(name + "_voet", [(0, 0), (0.085, 0), (0.085, 0.08), (0, 0.08)], chrome, (x, y, z0 + 0.32), segs=24,
                     coll=coll),
            box(name + "_beugel", (x - 0.02, y, z0 + 0.7), (x + 0.02, 0.0, z0 + 0.74), chrome, coll)] + \
        window_floor(name, X0, X1, z0, coll, plain("WK_zwartvloer", (0.03, 0.03, 0.03), 0.4))


def _kapsalon(name, X0, X1, W, z0, z1, coll, rng):
    m = img("WK_prijs", "menu_kapsalon.png", 0.6, alpha=False)
    pot = plain("WK_pot", (0.75, 0.72, 0.68), 0.5)
    leaf = plain("WK_plant", (0.10, 0.25, 0.08), 0.6, noise=0.4)
    out = xcard(name + "_prijzen", X1 - 0.75, X1 - 0.25, 0.16, z0 + 0.5, z0 + 1.25, m, coll)
    for k, x in enumerate((X0 + 0.3, X1 - 0.3)):
        out.append(bs.lathe(f"{name}_pot{k}", [(0, 0), (0.16, 0), (0.2, 0.45), (0, 0.45)], pot, (x, -0.3, PAVE), segs=20, coll=coll))
        for j in range(5):
            out.append(blob(f"{name}_blad{k}{j}", (x + rng.uniform(-0.08, 0.08), -0.3 + rng.uniform(-0.08, 0.08),
                                                   PAVE + 0.45 + j * 0.09), 0.16 - j * 0.02, 0.18, leaf, coll))
    return out


def _bakker(name, X0, X1, W, z0, z1, coll, rng):
    crust = plain("WK_korst", (0.45, 0.24, 0.08), 0.6, noise=0.5, scale=30.0)
    pale = plain("WK_wit_brood", (0.72, 0.52, 0.28), 0.6, noise=0.5, scale=30.0)
    shelf = plain("WK_plank", (0.55, 0.40, 0.25), 0.6)
    out = window_floor(name, X0, X1, z0, coll, shelf)
    for lvl, zz in enumerate((z0, z0 + 0.55, z0 + 1.1)):
        if lvl:
            out.append(box(f"{name}_plank{lvl}", (X0 + 0.15, 0.35, zz - 0.03), (X1 - 0.15, 0.75, zz), shelf, coll))
        n = int((W - 0.4) / 0.32)
        for k in range(n):
            out.append(blob(f"{name}_brood{lvl}_{k}", (X0 + 0.35 + k * 0.32, 0.55, zz), 0.13, 0.11 + 0.03 * rng.random(),
                            crust if rng.random() < 0.6 else pale, coll))
    return out


def _slager(name, X0, X1, W, z0, z1, coll, rng):
    white = plain("WK_vitrine", (0.85, 0.85, 0.85), 0.3)
    meat = plain("WK_vlees", (0.45, 0.06, 0.05), 0.4, noise=0.5, scale=40.0)
    out = [box(name + "_toonbank", (X0 + 0.2, 0.5, z0 - 0.05), (X1 - 0.2, 1.3, z0 + 0.35), white, coll),
           box(name + "_glas", (X0 + 0.2, 0.48, z0 + 0.35), (X1 - 0.2, 0.5, z0 + 0.75), ak.glass(), coll)]
    for k in range(int((W - 0.5) / 0.28)):
        o = blob(f"{name}_stuk{k}", (X0 + 0.4 + k * 0.28, 0.72, z0 + 0.35), 0.1, 0.06, meat, coll)
        o.scale.y = 1.3                # cuts of meat in the counter: flat rounded pieces
        out.append(o)
    return out


def _bloemist(name, X0, X1, W, z0, z1, coll, rng):
    cols = ((0.80, 0.05, 0.10), (0.95, 0.80, 0.10), (0.90, 0.45, 0.60), (0.95, 0.95, 0.90), (0.55, 0.20, 0.65),
            (0.95, 0.40, 0.05))
    wood = plain("WK_trap", (0.30, 0.22, 0.14), 0.8)
    out = []
    n = int((W - 0.2) / 0.36)
    for row, (yy, zz) in enumerate(((-0.95, 0.0), (-0.6, 0.25), (-0.27, 0.5))):
        if zz:
            out.append(box(f"{name}_trede{row}", (X0 + 0.1, yy - 0.18, PAVE), (X0 + 0.1 + n * 0.36, yy + 0.18, PAVE + zz), wood, coll))
        for k in range(n):
            fl = bucket_flowers(f"{name}_emmer{row}{k}", X0 + 0.28 + k * 0.36, yy, cols[(k + row * 2) % len(cols)], coll, rng,
                                n=8, h=0.45)
            for o in fl:
                o.location.z += zz
            out += fl
    return out


def _snack(name, X0, X1, W, z0, z1, coll, rng):
    out = lightbox(name + "_menu", "lichtbak_snack.png", X0 + 0.15, X1 - 0.15, z1 - 0.62, z1 - 0.10, coll, y=0.18, d=0.08)
    steel = plain("WK_rvs", (0.7, 0.7, 0.7), 0.3, metallic=1.0)
    out += [bs.lathe(name + "_statafel", [(0, 0), (0.22, 0), (0.22, 0.02), (0.03, 0.04), (0.03, 1.08), (0.32, 1.08),
                                          (0.32, 1.11), (0, 1.11)], steel, (X1 - 0.6, -0.8, PAVE), segs=24, coll=coll)]
    return out


def _shoarma(name, X0, X1, W, z0, z1, coll, rng):
    return lightbox(name + "_menu", "lichtbak_shoarma.png", X0 + 0.15, X1 - 0.15, z1 - 0.62, z1 - 0.10, coll, y=0.18, d=0.08)


def _tabak(name, X0, X1, W, z0, z1, coll, rng):
    out = aboard(name + "_krant0", "krant_0.png", X0 + 0.5, -0.6, 0, coll)
    if W > 2.6:
        out += aboard(name + "_krant1", "krant_1.png", X1 - 0.5, -0.6, 0, coll)
    rack = plain("WK_rek", (0.1, 0.1, 0.1), 0.5, metallic=0.5)
    out.append(box(name + "_rek", (X0 + 0.2, 0.4, z0), (X1 - 0.2, 0.45, z0 + 1.4), rack, coll))
    for r in range(3):                 # tijdschriften (printed covers, invented titles) on the rack's three ledges
        out.append(box(f"{name}_richel{r}", (X0 + 0.2, 0.33, z0 + 0.08 + r * 0.45), (X1 - 0.2, 0.40, z0 + 0.1 + r * 0.45), rack,
                       coll))
        for k in range(int((W - 0.4) / 0.25)):
            m = img(f"WK_blad{(k + 3 * r) % 8}", f"tijdschrift_{(k + 3 * r) % 8}.png", 0.35, alpha=False)
            x = X0 + 0.25 + k * 0.25
            out += card(f"{name}_tijdschrift{r}_{k}", [(x, 0.36, z0 + 0.1 + r * 0.45), (x + 0.21, 0.36, z0 + 0.1 + r * 0.45),
                                                       (x + 0.21, 0.40, z0 + 0.38 + r * 0.45), (x, 0.40, z0 + 0.38 + r * 0.45)],
                        m, coll)
    return out


def _apotheek(name, X0, X1, W, z0, z1, coll, rng):
    white = plain("WK_apowit", (0.9, 0.9, 0.9), 0.3)
    boxes = img("WK_doosjes", "doosjes.png", 0.4)
    out = window_floor(name, X0, X1, z0, coll, white)
    for lvl, zz in enumerate((z0, z0 + 0.6)):     # two glass-and-white shelves of medicine boxes (a printed card)
        if lvl:
            out.append(box(f"{name}_plank{lvl}", (X0 + 0.15, 0.35, zz - 0.02), (X1 - 0.15, 0.6, zz), white, coll))
        for k in range(int((W - 0.4) / 1.0)):     # the print is 4:1, one metre of shelf per copy: boxes 7-12 cm wide
            x = X0 + 0.2 + k * 1.0
            out += xcard(f"{name}_doosjes{lvl}_{k}", x, x + 1.0, 0.45 + 0.01 * (k % 2), zz, zz + 0.25, boxes, coll)
    return out


def _opticien(name, X0, X1, W, z0, z1, coll, rng):
    stand = plain("WK_standaard", (0.85, 0.85, 0.85), 0.3)
    rim = plain("WK_montuur", (0.05, 0.05, 0.05), 0.3)
    out = window_floor(name, X0, X1, z0, coll, stand)
    for k in range(int((W - 0.4) / 0.45)):
        x = X0 + 0.4 + k * 0.45
        out.append(box(f"{name}_staander{k}", (x - 0.01, 0.4, z0), (x + 0.01, 0.42, z0 + 0.35 + (k % 3) * 0.12), stand, coll))
        zz = z0 + 0.35 + (k % 3) * 0.12
        for sx in (-1, 1):
            out.append(bs.lathe(f"{name}_glas{k}{sx}", [(0.04, -0.006), (0.05, -0.006), (0.05, 0.006), (0.04, 0.006)], rim,
                                (x + sx * 0.055, 0.39, zz), segs=20, coll=coll))
            o = out[-1]
            o.rotation_euler = (math.pi / 2, 0, 0)
    return out


def _fiets(name, X0, X1, W, z0, z1, coll, rng):
    import street_props as sp
    pm = sp.materials()
    out = []
    cols = ((0.02, 0.02, 0.02), (0.05, 0.10, 0.20), (0.25, 0.03, 0.02), (0.55, 0.50, 0.40))
    for k in range(max(1, min(4, int(W / 0.75)))):
        bike = sp.bike(f"{name}_fiets{k}", (0, 0, 0), 0.0, 0.0, cols[k % 4], pm, coll, rng)
        bike = bike if isinstance(bike, list) else [bike]
        out += ak.group(f"{name}_fg{k}", bike, (X0 + 0.45 + k * 0.7, -0.75, PAVE), math.pi / 2, coll)
    tyre = plain("WK_band", (0.02, 0.02, 0.02), 0.8)
    for k in range(3):
        o = bs.lathe(f"{name}_band{k}", [(0.30, -0.02), (0.35, -0.02), (0.35, 0.02), (0.30, 0.02)], tyre,
                     (X0 + 0.5 + k * 0.8, 0.5, z0 + 0.9), segs=28, coll=coll)
        o.rotation_euler = (math.pi / 2, 0, 0)
        out.append(o)
    return out


def _makelaar(name, X0, X1, W, z0, z1, coll, rng):
    out = []
    n = max(1, int((W - 0.2) / 0.55))
    for r, zz in enumerate((z0 + 0.25, z0 + 1.05)):
        for k in range(n):
            m = img(f"WK_huis{(k + r) % 4}", f"makelaar_{(k + r) % 4}.png", 0.4, alpha=False)
            cx = X0 + 0.15 + (k + 0.5) * (W - 0.3) / n
            out += xcard(f"{name}_kaart{r}_{k}", cx - 0.21, cx + 0.21, 0.2, zz, zz + 0.59, m, coll)
    return out + window_floor(name, X0, X1, z0, coll, plain("WK_grijsvloer", (0.5, 0.5, 0.5), 0.5))


def _bank(name, X0, X1, W, z0, z1, coll, rng):
    stone = plain("WK_natuursteen", (0.30, 0.30, 0.31), 0.35, noise=0.4, scale=8.0)
    atm = img("WK_atm", "geldautomaat.png", 0.3, alpha=False, emit=0.6)
    xa = X1 - 1.0
    out = [box(name + "_paneel", (xa - 0.05, -0.02, PAVE), (X1 - 0.02, 0.3, z1 - 0.05), stone, coll)]
    out += xcard(name + "_atm", xa + 0.1, xa + 0.85, -0.025, z0 - 0.05, z0 + 1.05, atm, coll)
    out.append(box(name + "_kap", (xa + 0.05, -0.2, z0 + 1.05), (xa + 0.9, -0.02, z0 + 1.10), stone, coll))
    return out


# ---------------------------------------------------------------------------- over the city (Rafi 09-12 "ja goed")
# weights per district: the centre has everything, the old town leans to tourists, the ring streets to daily shopping;
# a corner shop in a residential block is a buurtsuper, bakker, kapper, snackbar, café on the corner or the like
MIX = dict(
    stadshart=dict(kleding=6, restaurant=5, cafe=4, souvenir=2, opticien=2, apotheek=2, bank=2, makelaar=1, kapsalon=2,
                   barbier=2, bakker=2, snack=2, shoarma=2, tabak=2, super=2, bloemist=2, coffeeshop=1, slager=1, fiets=1),
    oude_stad=dict(souvenir=5, cafe=5, restaurant=4, coffeeshop=3, snack=2, shoarma=2, kleding=3, tabak=2, barbier=2,
                   bakker=1, bloemist=1, super=1, fiets=1, kapsalon=1, makelaar=1),
    grachten_west=dict(cafe=4, restaurant=4, bakker=2, kapsalon=2, makelaar=2, kleding=2, bloemist=2, opticien=1,
                       fiets=2, super=1, barbier=1, souvenir=1, slager=1),
)
CORNER = dict(super=5, bakker=3, cafe=3, kapsalon=3, snack=3, barbier=2, tabak=2, slager=1, shoarma=2, apotheek=1,
              fiets=1, bloemist=1)
_last = []      # the types given so far in this tile, in build order (fronts along a block come one after another)


def pick(district, corner, rnd):
    """A shop type for a plot: weighted by district, never the same type as the shop just before it."""
    mix = CORNER if corner or district not in MIX else MIX[district]
    kinds = [k for k in mix if not _last or k != _last[-1]]
    k = rnd.choices(kinds, weights=[mix[k] for k in kinds])[0]
    _last.append(k)
    return k
