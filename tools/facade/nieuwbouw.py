"""Stad v2 (Rafi 02-12-2026): the post-war and modern Dutch house types next to gevel.py's old ones.

Import from a Blender script:  sys.path.insert(0, "tools/facade"); import nieuwbouw as nb
  objs, length = nb.BUILD[type](x0, rng, mats, coll)      # one row/block, fronts in y = 0 facing -y, x from x0
Types (sizes from Dutch building practice of the period):
  rijtjes_70          terraced houses 1970-80: 5.4 m wide, 2 storeys of 2.8 m, 40 deg roof parallel to the street,
                      wide living-room window, wooden panel under the upstairs window band, concrete door canopy,
                      front garden; frames per house hardwood or replaced by white plastic, a box dormer here and there
  tweekap             semi-detached pair: 6.6 m wide each, garage with up-and-over door on the outer side, 45 deg red
                      pantile roof with gable ends
  vinex_rij           1995-2010: 5.1 m wide, 3 storeys, flat roof with parapet, brick changing per pair, tall windows
                      with a glass French balcony, vertical wooden slats beside the door
  galerijflat_60      1960s gallery flat: storage plinth + 4 storeys of 2.8 m, 1.6 m concrete galleries with coloured
                      balustrade panels, a dwelling every 7.2 m, glazed stair tower at the end, yellow-grey brick
  appartement_modern  after 2010: 4.2 m shop plinth with dark aluminium glazing, 5 storeys of 3.0 m with tall windows,
                      balconies with glass balustrades on alternate bays, set-back top floor, pale brick
  invul_modern        modern infill between canal houses: 7 m wide, 5 storeys, dark brick, big deep-set windows
                      shifted left/right per floor, set-back top floor
Same helpers and materials as gevel.py (frames, glass, dark rooms behind the windows), so both read alike in one street.
"""
import math
import pathlib
import random
import sys

import zlib

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gevel  # noqa: E402
import street_props  # noqa: E402
from gevel import WALL, ROOM, bs, frame_ring, outline_wall, pane, room_box  # noqa: E402

BACK = WALL + ROOM + 0.02           # the body starts behind the dark rooms (a solid box there would hide them)


# ---------------------------------------------------------------- materials (cached by name)
def mat(name, make):
    return bpy.data.materials.get(name) or make(name)


def brick(name, tint, kind="baksteen", dirt=0.35):
    return mat(name, lambda n: bs.lib(kind, n, color=tint, dirt=dirt, wear=0.15))


def painted_wood(name, rgb):
    return mat(name, lambda n: bs.lib("hout_geverfd", n, color=rgb, wear=0.25, dirt=0.3, paint=1.0))


def alu(name, rgb):
    return mat(name, lambda n: bs.lib("metaal_geverfd", n, color=rgb, wear=0.05, dirt=0.25, paint=1.0, rust=0.0))


def concrete(name="NB_beton", rgb=(0.60, 0.58, 0.54)):
    return mat(name, lambda n: bs.lib("beton", n, color=rgb, dirt=0.55, wear=0.25))


def roof_tiles(name, rgb):
    return mat(name, lambda n: bs.lib("dakpannen", n, color=rgb, dirt=0.5, wear=0.2))


def bitumen():
    return mat("NB_bitumen", lambda n: bs.lib("bitumen", n, dirt=0.3))


def wood_slats(name="NB_lariks"):
    return mat(name, lambda n: bs.lib("hout_kaal", n, dirt=0.25, wear=0.3))


def hedge():
    return mat("NB_haag", lambda n: bs.simple(n, (0.02, 0.045, 0.015), 0.9, noise=0.6, scale=9.0))


# ---------------------------------------------------------------- parts
def window(nm, ox, x0, z0, x1, z1, frame_m, mats, coll, rng, cols=1, transom=None, setback=0.09, fw=0.07, sill=None,
           curtains=True):
    """Modern kozijn: frame in the reveal, mullions (cols) and an optional transom (height above z0), one pane per
    field, a sill and the dark room behind."""
    out = frame_ring(nm + "_k", ox, x0, z0, x1, z1, setback, setback + 0.08, fw, frame_m, coll)
    xs = [x0 + fw + (x1 - x0 - 2 * fw) * i / cols for i in range(cols + 1)]
    for x in xs[1:-1]:
        out.append(bs.slab(nm + f"_m{x:.2f}", (ox + x - 0.03, setback, z0 + fw), (ox + x + 0.03, setback + 0.08, z1 - fw),
                           frame_m, coll=coll))
    zt = z0 + transom if transom else None
    if zt:
        out.append(bs.slab(nm + "_t", (ox + x0 + fw, setback, zt - 0.03), (ox + x1 - fw, setback + 0.08, zt + 0.03),
                           frame_m, coll=coll))
    # 10-12: house windows get one interior-mapped room over the whole opening; shop plinths (no curtains) stay glass
    win = gevel.window_uv(x0 + fw, z0 + fw, x1 - fw, z1 - fw, nm) if curtains else None
    for a, b in zip(xs, xs[1:]):
        for c, d in (((z0 + fw, zt - 0.03), (zt + 0.03, z1 - fw)) if zt else ((z0 + fw, z1 - fw),)):
            out.append(pane(nm + f"_g{a:.2f}{c:.2f}", ox, a + (0.03 if a > xs[0] else 0), c, b - (0.03 if b < xs[-1] else 0),
                            d, setback + 0.04, mats["winglass"] if win else mats["glass"], coll, win))
    out.append(bs.slab(nm + "_sill", (ox + x0 - 0.04, -0.06, z0 - 0.05), (ox + x1 + 0.04, setback + 0.01, z0),
                       sill or frame_m, coll=coll))
    room = room_box(nm + "_room", ox, x0, z0, x1, z1, mats, coll, rng, 0)
    if not curtains:                                   # shop windows: no net curtains across a whole plinth
        keep = [o for o in room if not o.name.endswith("_curtain")]
        for o in room:
            if o not in keep:
                bpy.data.objects.remove(o)
        room = keep
    return out + room


def door(nm, ox, x0, z0, x1, z1, frame_m, leaf_m, mats, coll, glass_strip=True):
    out = frame_ring(nm + "_k", ox, x0, z0, x1, z1, 0.09, 0.19, 0.07, frame_m, coll)
    out.append(bs.slab(nm + "_leaf", (ox + x0 + 0.07, 0.13, z0 + 0.01), (ox + x1 - 0.07, 0.18, z1 - 0.07), leaf_m,
                       grain=2, bevel=0.003, coll=coll))
    if glass_strip:
        w = (x1 - x0) * 0.18
        out.append(pane(nm + "_glas", ox, x0 + (x1 - x0) * 0.62, z0 + 0.9, x0 + (x1 - x0) * 0.62 + w, z1 - 0.35, 0.125,
                        mats["glass"], coll))
    out.append(bs.slab(nm + "_knob", (ox + x0 + 0.14, 0.10, z0 + 1.0), (ox + x0 + 0.19, 0.13, z0 + 1.05),
                       mats["iron"], coll=coll))
    return out


def body(nm, ox, W, H, D, wall_m, coll, ends=(True, True)):
    """The house behind the facade: a box from BACK to D, plus end walls (kopgevels) from the facade back."""
    out = [bs.slab(nm + "_body", (ox, BACK, 0), (ox + W, D, H), wall_m, coll=coll)]
    if ends[0]:
        out.append(bs.slab(nm + "_kopL", (ox, 0, 0), (ox + 0.3, D, H), wall_m, coll=coll))
    if ends[1]:
        out.append(bs.slab(nm + "_kopR", (ox + W - 0.3, 0, 0), (ox + W, D, H), wall_m, coll=coll))
    return out


def pitched(nm, ox, W, z, D, pitch, roof_m, wall_m, coll, over=0.35, ends=(True, True), fascia=None):
    """Saddle roof with the ridge parallel to the street, eaves over front and back, gable triangles at the ends."""
    rise = D / 2 * math.tan(math.radians(pitch))
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    ext = over * math.tan(math.radians(pitch))
    for ya, za, yb in ((-over, z - ext, D / 2), (D + over, z - ext, D / 2)):
        v = [bm.verts.new((ox - 0.05, ya, za)), bm.verts.new((ox - 0.05, yb, z + rise)),
             bm.verts.new((ox + W + 0.05, yb, z + rise)), bm.verts.new((ox + W + 0.05, ya, za))]
        f = bm.faces.new(v)
        sl = math.hypot(yb - ya, z + rise - za)
        for lp, uv in zip(f.loops, ((0, 0), (0, sl), (W, sl), (W, 0))):
            lp[uvl].uv = (uv[1], uv[0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    roof = bs.mesh_obj(nm + "_dak", bm, roof_m, coll)
    sol = roof.modifiers.new("Dik", "SOLIDIFY")
    sol.thickness, sol.offset = 0.06, -1
    out = [roof]
    for side, x in ((0, ox), (1, ox + W - 0.3)):
        if ends[side]:
            out.append(gable_end(nm + f"_gevel{side}", x, D, z, rise, wall_m, coll))
    fm = fascia or painted_wood("NB_boeideel", (0.92, 0.92, 0.90))
    out.append(bs.slab(nm + "_goot", (ox - 0.05, -over - 0.14, z - ext - 0.16), (ox + W + 0.05, -over + 0.02, z - ext),
                       fm, coll=coll))
    return out, rise


def gable_end(nm, x, D, z, rise, wall_m, coll, t=0.3):
    """Triangular end wall of a saddle roof, x .. x + t thick, under the roof from y = 0 to D."""
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, zz)) for y, zz in ((0, z), (D, z), (D / 2, z + rise))]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(t, 0, 0), verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    return bs.mesh_obj(nm, bm, wall_m, coll)


def flat_roof(nm, ox, W, H, D, coll, cap_m, parapet=0.45):
    return [bs.slab(nm + "_dak", (ox + 0.3, 0.3, H - 0.05), (ox + W - 0.3, D - 0.3, H + 0.05), bitumen(), coll=coll),
            bs.slab(nm + "_trim", (ox - 0.02, -0.04, H + parapet), (ox + W + 0.02, 0.34, H + parapet + 0.06), cap_m, coll=coll)]


def hedge_leaf(i):
    """The twig material made matt and a little darker: hedge leaves facing the sky otherwise shine almost white."""
    nm = f"NB_haagblad_{i}"
    if nm in bpy.data.materials:
        return bpy.data.materials[nm]
    m = bpy.data.materials[f"Prop_leaf_{i}"].copy()
    m.name = nm
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.8
    b.inputs["Specular IOR Level"].default_value = 0.25
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.inputs["Value"].default_value = 0.75
    nt.links.new(tex.outputs["Color"], hs.inputs["Color"])
    nt.links.new(hs.outputs[0], b.inputs["Base Color"])
    return m


def shrub(nm, lo, hi, coll, rng=None):
    """A clipped hedge (liguster/beuk): a dark leafy core and, over its sides and top, a dense layer of small leaf
    cards (the street trees' twig textures at ~0.25 m, so a leaf is 3-4 cm), each turned a little out of the surface,
    poking out or sunk in, so the hedge has real depth, holes and loose sprigs instead of a smooth green blob."""
    rng = rng or random.Random(zlib.crc32(nm.encode()))   # own stream: the street layout stays as approved
    core = bs.slab(nm + "_kern", tuple(v + 0.07 for v in lo[:2]) + (lo[2],),
                   (hi[0] - 0.07, hi[1] - 0.07, hi[2] - 0.07), hedge(), coll=coll)
    street_props.leaf_cards(street_props.materials(), coll)
    leaf_m = [hedge_leaf(i) for i in range(4)]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    # faces of the box: (normal, origin, u-axis, v-axis) -- not the bottom
    sides = [((0, -1, 0), (x0, y0, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0)),
             ((0, 1, 0), (x0, y1, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0)),
             ((-1, 0, 0), (x0, y0, z0), (0, y1 - y0, 0), (0, 0, z1 - z0)),
             ((1, 0, 0), (x1, y0, z0), (0, y1 - y0, 0), (0, 0, z1 - z0)),
             ((0, 0, 1), (x0, y0, z1), (x1 - x0, 0, 0), (0, y1 - y0, 0))]
    for n, o, u, v in sides:
        n, o, u, v = (Vector(t) for t in (n, o, u, v))
        area = u.length * v.length
        for _ in range(int(area * 140)):
            s_, t_ = rng.random(), rng.random()
            if n.z == 0 and t_ < 0.08:      # bare stems at the foot, not a leaf wall down to the soil
                continue
            p = o + u * s_ + v * t_ + n * rng.uniform(-0.05, 0.04)
            if rng.random() < 0.04:          # a loose sprig that escaped the last clipping
                p += n * rng.uniform(0.05, 0.14)
            nn = (n + Vector((rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(-0.4, 0.7)))).normalized()
            a1 = nn.orthogonal().normalized()
            a1 = Matrix.Rotation(rng.uniform(0, 2 * math.pi), 3, nn) @ a1
            a2 = nn.cross(a1)
            h = rng.uniform(0.10, 0.15)
            vs = [bm.verts.new(p + a1 * (sx * h) + a2 * (sy * h)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            f = bm.faces.new(vs)
            f.material_index = rng.randrange(4)
            for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uvl].uv = uv
    me = bpy.data.meshes.new(nm)
    bm.to_mesh(me)
    bm.free()
    for m in leaf_m:
        me.materials.append(m)
    ob = bpy.data.objects.new(nm, me)
    coll.objects.link(ob)
    return [core, ob]


def front_garden(nm, ox, W, depth, coll, rng, kind="haag"):
    """Voortuin: tiles to the door, the rest grass or tiles, a low hedge (or a fence) on the street side."""
    out = [bs.slab(nm + "_tuin", (ox, -depth, -0.02), (ox + W, 0, 0.02),
                   mat("NB_gras", lambda n: bs.lib("gras", n)) if rng.random() < 0.6 else
                   mat("NB_tegels", lambda n: bs.lib("stoeptegels", n, dirt=0.5)), coll=coll)]
    if kind == "haag" and rng.random() < 0.8:
        h = rng.uniform(0.55, 1.1)
        out += shrub(nm + "_haag", (ox + 0.05, -depth + 0.05, 0), (ox + W - 1.25, -depth + 0.55, h), coll)
    return out


# ---------------------------------------------------------------- the types
def rijtjes_70(x0, rng, mats, coll, n=6):
    W, D, F = 5.4, 9.5, (2.8, 2.7)
    H = sum(F)
    wall = brick("NB70_steen", rng.choice(((0.60, 0.40, 0.30), (0.52, 0.36, 0.28), (0.66, 0.48, 0.34))), "baksteen_donker")
    panel = painted_wood("NB70_paneel", rng.choice(((0.16, 0.09, 0.05), (0.10, 0.14, 0.18), (0.20, 0.17, 0.12))))
    roof = roof_tiles("NB70_dak", (0.28, 0.27, 0.27))
    out = []
    for i in range(n):
        ox = x0 + i * W
        mirror = i % 2 == 1                                   # doors of a pair side by side
        frame = (painted_wood("NB70_kozijn_hout", (0.20, 0.11, 0.06)) if rng.random() < 0.55 else
                 painted_wood("NB70_kozijn_wit", (0.92, 0.92, 0.90)))   # half of them got white plastic frames
        dl, dr = (W - 1.45, W - 0.35) if mirror else (0.35, 1.45)
        wl, wr = (0.35, W - 1.75) if mirror else (1.75, W - 0.35)
        ops = [("door", dl, 0.0, dr, 2.35), ("win", wl, 0.75, wr, 2.40), ("win", 0.35, F[0] + 0.95, W - 0.35, F[0] + 2.2)]
        out.append(outline_wall(f"R70_{i}_gevel", [(0, 0), (W, 0), (W, H), (0, H)], wall, coll, ox,
                                cutters=[(a, b, c, d) for _, a, b, c, d in ops] + [(0.35, F[0] + 0.25, W - 0.35, F[0] + 0.93)]))
        out += door(f"R70_{i}_deur", ox, dl, 0.0, dr, 2.35, frame, painted_wood(f"NB70_deur{i}", rng.choice(
            ((0.20, 0.11, 0.06), (0.75, 0.62, 0.20), (0.15, 0.25, 0.18), (0.55, 0.12, 0.08)))), mats, coll)
        out += window(f"R70_{i}_kamer", ox, wl, 0.75, wr, 2.40, frame, mats, coll, rng, cols=3, transom=1.15)
        out += window(f"R70_{i}_boven", ox, 0.35, F[0] + 0.95, W - 0.35, F[0] + 2.2, frame, mats, coll, rng, cols=3)
        out.append(bs.slab(f"R70_{i}_paneel", (ox + 0.37, 0.05, F[0] + 0.27), (ox + W - 0.37, 0.15, F[0] + 0.91), panel,
                           grain=0, coll=coll))
        out.append(bs.slab(f"R70_{i}_luifel", (ox + dl - 0.25, -0.95, 2.45), (ox + dr + 0.25, 0.0, 2.57), concrete(), coll=coll))
        out += body(f"R70_{i}", ox, W, H, D, wall, coll, ends=(i == 0, i == n - 1))
        out += front_garden(f"R70_{i}", ox, W, 4.0, coll, rng)
        if rng.random() < 0.35:                               # box dormer (dakkapel) added later by the owner
            out.append(bs.slab(f"R70_{i}_dakkapel", (ox + 0.8, 1.6, H + 0.6), (ox + W - 0.8, 4.6, H + 2.3),
                               painted_wood("NB70_dakkapel", (0.88, 0.88, 0.85)), coll=coll))
            out.append(pane(f"R70_{i}_dkglas", ox, 1.0, H + 0.85, W - 1.0, H + 2.05, 1.58, mats["glass"], coll))
    r, _ = pitched("R70", x0, n * W, H, D, 40, roof, wall, coll)
    return out + r, n * W


def tweekap(x0, rng, mats, coll):
    W, G, D, F = 6.6, 3.2, 10.0, (2.8, 2.8)
    H = sum(F)
    wall = brick("NBtk_steen", (0.72, 0.42, 0.30))
    roof = roof_tiles("NBtk_dak", (0.80, 0.45, 0.30))
    out = []
    for k in range(2):
        ox = x0 + G + k * W
        mirror = k == 1
        frame = painted_wood("NBtk_kozijn", (0.93, 0.93, 0.91))
        dl, dr = (W - 1.55, W - 0.45) if mirror else (0.45, 1.55)
        wl, wr = (0.5, W - 2.0) if mirror else (2.0, W - 0.5)
        ups = [(0.6, F[0] + 0.85, 2.8, F[0] + 2.25), (3.8, F[0] + 0.85, 6.0, F[0] + 2.25)]
        cut = [(dl, 0.0, dr, 2.4), (wl, 0.6, wr, 2.4)] + ups
        out.append(outline_wall(f"TK_{k}_gevel", [(0, 0), (W, 0), (W, H), (0, H)], wall, coll, ox, cutters=cut))
        out += door(f"TK_{k}_deur", ox, dl, 0.0, dr, 2.4, frame, painted_wood(f"NBtk_deur{k}", ((0.10, 0.18, 0.12),
                    (0.55, 0.10, 0.07))[k]), mats, coll)
        out += window(f"TK_{k}_kamer", ox, wl, 0.6, wr, 2.4, frame, mats, coll, rng, cols=2, transom=1.3)
        for j, (a, b, c, d) in enumerate(ups):
            out += window(f"TK_{k}_boven{j}", ox, a, b, c, d, frame, mats, coll, rng, cols=2)
        out += body(f"TK_{k}", ox, W, H, D, wall, coll, ends=(k == 0, k == 1))
        out += front_garden(f"TK_{k}", ox, W, 5.0, coll, rng)
        # garage on the outer side, flat roof, up-and-over door with horizontal ribs
        gx = x0 if k == 0 else ox + W
        out.append(outline_wall(f"TK_{k}_garage", [(0, 0), (G, 0), (G, 2.9), (0, 2.9)], wall, coll, gx,
                                cutters=[(0.35, 0.0, G - 0.35, 2.2)]))
        gd = painted_wood("NBtk_garagedeur", (0.90, 0.90, 0.88))
        for r in range(8):
            out.append(bs.slab(f"TK_{k}_gd{r}", (gx + 0.35, 0.12, r * 0.275), (gx + G - 0.35, 0.17 - (r % 2) * 0.01,
                                                                                  r * 0.275 + 0.27), gd, coll=coll))
        out.append(bs.slab(f"TK_{k}_gbody", (gx, 0.3, 0), (gx + G, D - 1.0, 2.9), wall, coll=coll))
        out += flat_roof(f"TK_{k}_g", gx, G, 2.9, D - 1.0, coll, alu("NB_daktrim", (0.15, 0.15, 0.15)), parapet=0.1)
        out.append(bs.slab(f"TK_{k}_oprit", (gx, -5.0, -0.02), (gx + G, 0, 0.03),
                           mat("NB_klinkers", lambda n: bs.lib("klinkers", n, dirt=0.5)), coll=coll))
    r, _ = pitched("TK", x0 + G, 2 * W, H, D, 45, roof, wall, coll, over=0.45)
    return out + r, 2 * W + 2 * G


def vinex_rij(x0, rng, mats, coll, n=6):
    W, D, F = 5.1, 10.0, (2.9, 2.8, 2.8)
    H = sum(F)
    bricks = [brick("NBvx_steen_a", (0.40, 0.26, 0.22), "baksteen_donker"), brick("NBvx_steen_b", (0.78, 0.52, 0.36)),
              brick("NBvx_steen_c", (0.55, 0.52, 0.48), "baksteen_donker")]
    frame = alu("NBvx_kozijn", (0.08, 0.08, 0.09))
    cap = alu("NB_daktrim", (0.15, 0.15, 0.15))
    slat = wood_slats()
    out = []
    for i in range(n):
        ox = x0 + i * W
        wall = bricks[(i // 2) % len(bricks)]                 # the brick changes per pair of houses
        mirror = i % 2 == 1
        dl, dr = (W - 1.35, W - 0.35) if mirror else (0.35, 1.35)
        sl0, sl1 = (W - 2.05, W - 1.45) if mirror else (1.45, 2.05)
        wl, wr = (0.4, W - 2.35) if mirror else (2.35, W - 0.4)
        ups = []
        for f in (1, 2):
            z = sum(F[:f])
            ups.append((0.9, z + 0.25, 2.3, z + 2.45))           # tall window with French balcony
            ups.append((3.0, z + 0.9, 4.3, z + 2.45))
        cut = [(dl, 0.0, dr, 2.45), (wl, 0.45, wr, 2.6), (sl0, 0.0, sl1, 2.6)] + ups
        out.append(outline_wall(f"VX_{i}_gevel", [(0, 0), (W, 0), (W, H + 0.45), (0, H + 0.45)], wall, coll, ox, cutters=cut))
        out += door(f"VX_{i}_deur", ox, dl, 0.0, dr, 2.45, frame, painted_wood(f"NBvx_deur{i}", rng.choice(
            ((0.08, 0.08, 0.09), (0.35, 0.30, 0.22), (0.55, 0.15, 0.10)))), mats, coll)
        for s in range(5):                                    # vertical larch slats in the recess beside the door
            xa = sl0 + 0.03 + s * 0.11
            out.append(bs.slab(f"VX_{i}_lat{s}", (ox + xa, 0.05, 0.05), (ox + xa + 0.07, 0.12, 2.55), slat, grain=2, coll=coll))
        out.append(bs.slab(f"VX_{i}_latrug", (ox + sl0, 0.12, 0.0), (ox + sl1, 0.30, 2.6), mats["room"], coll=coll))
        out += window(f"VX_{i}_kamer", ox, wl, 0.45, wr, 2.6, frame, mats, coll, rng, cols=2)
        for j, (a, b, c, d) in enumerate(ups):
            out += window(f"VX_{i}_boven{j}", ox, a, b, c, d, frame, mats, coll, rng, cols=1 if j % 2 == 0 else 2,
                          transom=1.6 if j % 2 == 1 else None)
            if j % 2 == 0:                                    # glass French balcony in front of the tall window
                out.append(pane(f"VX_{i}_frb{j}", ox, a + 0.05, b + 0.05, c - 0.05, b + 1.0, -0.06, mats["glass"], coll))
                out.append(bs.slab(f"VX_{i}_frbr{j}", (ox + a, -0.10, b + 1.0), (ox + c, -0.03, b + 1.05), frame, coll=coll))
        out.append(bs.slab(f"VX_{i}_luifel", (ox + dl - 0.15, -0.7, 2.55), (ox + dr + 0.15, 0.0, 2.70), cap, coll=coll))
        out += body(f"VX_{i}", ox, W, H, D, wall, coll, ends=(i == 0, i == n - 1))
        out += flat_roof(f"VX_{i}", ox, W, H, D, coll, cap)
        out += front_garden(f"VX_{i}", ox, W, 2.5, coll, rng)
    return out, n * W


def galerijflat_60(x0, rng, mats, coll, units=7):
    B, D, F0, F = 7.2, 10.5, 2.6, 2.8
    L, n = units * B, 4
    H = F0 + n * F
    wall = brick("NBgf_steen", (0.95, 0.90, 0.80), "baksteen_geel")
    con = concrete("NBgf_beton", (0.66, 0.64, 0.60))
    frame = painted_wood("NBgf_kozijn", (0.90, 0.90, 0.88))
    panel_cols = [(0.20, 0.35, 0.55), (0.80, 0.62, 0.18)]
    rail = alu("NBgf_hek", (0.12, 0.12, 0.12))
    out = []
    cut, parts = [], []
    for u in range(units):
        ox = u * B
        cut.append((ox + 0.6, 0.0, ox + 1.6, 2.1))                         # storage doors in the plinth
        cut.append((ox + 2.4, 1.3, ox + 4.4, 2.2))
        for f in range(n):
            z = F0 + f * F
            parts.append((u, f, z))
            cut += [(ox + 0.6, z, ox + 1.6, z + 2.3), (ox + 2.1, z + 1.0, ox + 3.8, z + 2.2), (ox + 4.4, z + 1.0, ox + 6.6, z + 2.2)]
    out.append(outline_wall("GF_gevel", [(0, 0), (L, 0), (L, H + 0.5), (0, H + 0.5)], wall, coll, x0, cutters=cut))
    for u in range(units):
        ox = u * B
        out += door(f"GF_berg{u}", x0, ox + 0.6, 0.0, ox + 1.6, 2.1, frame, painted_wood("NBgf_bergdeur", (0.30, 0.32, 0.30)),
                    mats, coll, glass_strip=False)
        out += window(f"GF_bergraam{u}", x0, ox + 2.4, 1.3, ox + 4.4, 2.2, frame, mats, coll, rng, cols=3)
    for u, f, z in parts:
        ox = u * B
        out += door(f"GF_voordeur{u}_{f}", x0, ox + 0.6, z, ox + 1.6, z + 2.3, frame, painted_wood(
            f"NBgf_deur{(u + f) % 3}", ((0.20, 0.30, 0.50), (0.60, 0.15, 0.10), (0.15, 0.25, 0.15))[(u + f) % 3]), mats, coll)
        out += window(f"GF_keuken{u}_{f}", x0, ox + 2.1, z + 1.0, ox + 3.8, z + 2.2, frame, mats, coll, rng, cols=2)
        out += window(f"GF_slaap{u}_{f}", x0, ox + 4.4, z + 1.0, ox + 6.6, z + 2.2, frame, mats, coll, rng, cols=2,
                      transom=0.75)
    for f in range(n):                                       # the galleries: slab, edge beam, rail with coloured panels
        z = F0 + f * F
        out.append(bs.slab(f"GF_galerij{f}", (x0, -1.6, z - 0.2), (x0 + L, 0.0, z), con, coll=coll))
        out.append(bs.slab(f"GF_rand{f}", (x0, -1.6, z), (x0 + L, -1.45, z + 0.25), con, coll=coll))
        pc = painted_wood(f"NBgf_paneel{f % 2}", panel_cols[f % 2])
        for k in range(int(L / 1.8)):
            xa = x0 + k * 1.8
            out.append(bs.slab(f"GF_p{f}_{k}", (xa + 0.06, -1.58, z + 0.30), (xa + 1.74, -1.54, z + 0.95), pc, coll=coll))
            out.append(bs.slab(f"GF_post{f}_{k}", (xa, -1.6, z + 0.25), (xa + 0.06, -1.5, z + 1.05), rail, coll=coll))
        out.append(bs.slab(f"GF_leuning{f}", (x0, -1.62, z + 1.0), (x0 + L, -1.48, z + 1.06), rail, coll=coll))
    # glazed stair tower at the east end
    tx = x0 + L
    out.append(bs.slab("GF_trap", (tx, -1.8, 0), (tx + 3.6, D * 0.5, H + 1.2), wall, coll=coll))
    out.append(pane("GF_trapglas", tx, 1.0, 0.3, 2.6, H + 0.7, -1.81, mats["glass"], coll))
    out += body("GF", x0, L, H, D, wall, coll, ends=(True, False))
    out += flat_roof("GF", x0, L, H, D, coll, alu("NB_daktrim", (0.15, 0.15, 0.15)), parapet=0.5)
    out.append(bs.slab("GF_plint", (x0, -0.06, 0), (x0 + L, 0.0, 0.45), con, coll=coll))
    return out, L + 3.6


def appartement_modern(x0, rng, mats, coll, bays=8):
    B, D, F0, F, n = 3.6, 14.0, 4.2, 3.0, 5
    L = bays * B
    H = F0 + n * F
    wall = brick("NBap_steen", (0.98, 0.97, 0.95), "baksteen_geel", dirt=0.2)
    frame = alu("NBap_kozijn", (0.07, 0.07, 0.08))
    cap = alu("NBap_trim", (0.10, 0.10, 0.11))
    out = []
    cut = [(0.3, 0.2, L - 0.3, F0 - 0.4)]
    wins = []
    for b in range(bays):
        for f in range(n):
            z = F0 + f * F
            xa = b * B + (0.6 if (b + f) % 2 == 0 else 1.0)
            wins.append((b, f, xa, z + 0.15, xa + 1.9, z + 2.6))
            cut.append((xa, z + 0.15, xa + 1.9, z + 2.6))
    out.append(outline_wall("AP_gevel", [(0, 0), (L, 0), (L, H), (0, H)], wall, coll, x0, cutters=cut))
    # shop plinth: one long glazed front, mullions every 3.6 m, an entrance with a canopy
    out += window("AP_plint", x0, 0.3, 0.2, L - 0.3, F0 - 0.4, frame, mats, coll, rng, cols=bays, transom=2.7, setback=0.25,
                  curtains=False)
    out.append(bs.slab("AP_luifel", (x0 + 0.5, -1.2, F0 - 0.35), (x0 + 2 * B, 0.0, F0 - 0.2), cap, coll=coll))
    for b, f, a, z0, c, z1 in wins:
        out += window(f"AP_r{b}_{f}", x0, a, z0, c, z1, frame, mats, coll, rng, cols=1, transom=2.0, setback=0.18)
        if b % 2 == 1 and f < n:                               # balcony on alternate bays, glass balustrade
            out.append(bs.slab(f"AP_balkon{b}_{f}", (x0 + b * B + 0.2, -1.7, z0 - 0.35), (x0 + (b + 1) * B - 0.2, 0.0, z0 - 0.15),
                               concrete("NBap_balkon", (0.80, 0.79, 0.76)), coll=coll))
            out.append(pane(f"AP_balglas{b}_{f}", x0, b * B + 0.25, z0 - 0.15, (b + 1) * B - 0.25, z0 + 0.95, -1.65,
                            mats["glass"], coll))
            out.append(bs.slab(f"AP_balrail{b}_{f}", (x0 + b * B + 0.2, -1.72, z0 + 0.95), (x0 + (b + 1) * B - 0.2, -1.62,
                                                                                      z0 + 1.0), cap, coll=coll))
    out += body("AP", x0, L, H, D, wall, coll)
    out += flat_roof("AP", x0, L, H, D, coll, cap, parapet=0.3)
    # set-back top floor: glass all round, 2.5 m behind the facade
    top = H + 0.35
    out.append(bs.slab("AP_top", (x0 + 1.0, 3.0, top), (x0 + L - 1.0, D - 1.0, top + 3.0), wall, coll=coll))
    out.append(pane("AP_topglas", x0, 1.2, top + 0.1, L - 1.2, top + 2.7, 2.98, mats["glass"], coll))
    out.append(bs.slab("AP_topdak", (x0 + 0.8, 2.8, top + 3.0), (x0 + L - 0.8, D - 0.8, top + 3.2), cap, coll=coll))
    return out, L


def invul_modern(x0, rng, mats, coll):
    W, D, F0, F, n = 7.0, 13.0, 3.6, 3.0, 4
    H = F0 + n * F
    wall = brick("NBin_steen", (0.30, 0.27, 0.25), "baksteen_donker")
    frame = painted_wood("NBin_kozijn", (0.09, 0.065, 0.045))   # dark bronze powder coat            # bronze-coloured aluminium
    out = []
    ops = [(0.4, 0.0, 1.6, 2.7), (2.2, 0.4, W - 0.4, 3.2)]
    for f in range(n):
        z = F0 + f * F
        a = 0.6 if f % 2 == 0 else 2.6
        ops.append((a, z + 0.2, a + 3.8, z + 2.6))
    out.append(outline_wall("IN_gevel", [(0, 0), (W, 0), (W, H + 0.3), (0, H + 0.3)], wall, coll, x0, cutters=ops))
    out += door("IN_deur", x0, 0.4, 0.0, 1.6, 2.7, frame, alu("NBin_deur", (0.30, 0.27, 0.22)), mats, coll)
    out += window("IN_pui", x0, 2.2, 0.4, W - 0.4, 3.2, frame, mats, coll, rng, cols=2, setback=0.25)
    for k, (a, b, c, d) in enumerate(ops[2:]):
        out += window(f"IN_r{k}", x0, a, b, c, d, frame, mats, coll, rng, cols=2, setback=0.28)
        # deep bronze reveal (kader) standing 15 cm proud round the window
        out += frame_ring(f"IN_kader{k}", x0, a - 0.12, b - 0.12, c + 0.12, d + 0.12, -0.15, 0.02, 0.12, frame, coll)
    out += body("IN", x0, W, H, D, wall, coll, ends=(False, False))
    out += flat_roof("IN", x0, W, H, D, coll, frame, parapet=0.3)
    out.append(bs.slab("IN_top", (x0 + 0.3, 2.5, H + 0.3), (x0 + W - 0.3, D - 0.5, H + 3.0), wall, coll=coll))
    out.append(pane("IN_topglas", x0, 0.5, H + 0.4, W - 0.5, H + 2.8, 2.48, mats["glass"], coll))
    return out, W


BUILD = dict(rijtjes_70=rijtjes_70, tweekap=tweekap, vinex_rij=vinex_rij, galerijflat_60=galerijflat_60,
             appartement_modern=appartement_modern, invul_modern=invul_modern)
NL = dict(rijtjes_70="Rijtjeshuizen jaren 70", tweekap="Twee-onder-een-kap", vinex_rij="Vinex-rijtjes 1995-2010",
          galerijflat_60="Galerijflat jaren 60", appartement_modern="Modern appartementengebouw (na 2010)",
          invul_modern="Moderne invulling tussen grachtenpanden")
