"""Bedrijfshallen, ronde 2 (09-12, Rafi: "meer variatie, meer aankleding"; references renders/stad/bedrijven_ref/):
four more hall types and the dressing of a whole plot (kavel) the way Dutch bedrijventerreinen look.

Types (front in the plane y = 0 facing -y, x 0..W, depth +y, like hallen.py):
- kantoorkop:   a two-storey brick office villa on the building line with a glass corner and an entrance canopy, the
                hall behind it in matt trapezoidal sheet (anthracite, dark green or red-brown); docks on the side only.
- oudehal:      a 1970s-80s hall: brick plinth of 1.2 m, beige or grey-green corrugated sheet above, a 17 degree saddle
                roof of corrugated fibre cement, the gable to the street with sliding doors on a top rail; dirt, rust.
- autobedrijf:  a showroom of full-height glass with cars inside, a workshop with three sectional doors, occasions
                on the forecourt under flag poles, a price board.
- bouwbedrijf:  a plain hall with an open steel canopy (HEA columns, purlins, trapezoidal roof) over stacked timber
                and pipes; a yard with big bags, pallets of bricks, scaffolding, a skip with rubble, wheelie bins and
                a site cabin.
kavel() dresses the plot: a dark bar fence (2.2 m) in line with the front, double-rod mesh with a sliding gate, a
low hedge along the street, parking bays with cars in front, at least a third of the front green, an advertising
column with name and number at the 8 m drive, lorries with trailers at the docks, pallets, roll and wheelie bins, a
gas bottle cage, a bicycle rack, light masts, green strips with shrubs between the plots and a ditch at the back.
Everything is built as real geometry at real sizes; cars, pallets, trees are the models in assets/.
"""
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import aankleding as ak  # noqa: E402
import hallen  # noqa: E402
from hallen import bs, clad_wall, wall_box, window_strip, roller_door, dock, pdoor, letters, boxes  # noqa: E402
import nieuwbouw as nb  # noqa: E402
import street_props as sp  # noqa: E402

ROOT = HERE.parents[1]
ASSETS = next((r / "assets" for r in (ROOT, pathlib.Path("D:/RealisticGame"))
               if (r / "assets" / "life" / "cars" / "busje" / "full.fbx").exists()), ROOT / "assets")
CARS = [ASSETS / "life" / "cars" / n / "full.fbx" for n in ("audi_q8", "volvo_s90", "busje", "kever", "vwbus")]
CARS = [c for c in CARS if c.exists()]
CAR_PAINT = ((0.02, 0.02, 0.025), (0.55, 0.56, 0.57), (0.25, 0.27, 0.30), (0.08, 0.12, 0.25), (0.45, 0.05, 0.04),
             (0.75, 0.75, 0.73), (0.10, 0.18, 0.12))
# matt facade colours (RAL-ish): anthracite 7016, white-grey 9002, dark green 6009, red-brown 8012, beige 1015
CLAD = dict(antraciet=(0.055, 0.06, 0.065), witgrijs=(0.62, 0.62, 0.59), donkergroen=(0.035, 0.075, 0.05),
            roodbruin=(0.20, 0.06, 0.04), beige=(0.58, 0.50, 0.36), grijsgroen=(0.30, 0.34, 0.29))
BRAND = dict(blauw=(0.02, 0.12, 0.42), rood=(0.55, 0.04, 0.03), oranje=(0.85, 0.35, 0.02), groen=(0.05, 0.35, 0.12),
             geel=(0.85, 0.62, 0.03))
NAMES = dict(kantoorkop=["VAN DIJK INSTALLATIETECHNIEK", "KOOPMAN VERPAKKINGEN", "BRINKMAN ELEKTRO"],
             oudehal=["FA. J. DE BOER & ZN", "METAALWERK BAKKER", "SMIT KOZIJNEN"],
             autobedrijf=["AUTOBEDRIJF VERHOEF", "AUTO HOEKSTRA", "GARAGE DE POLDER"],
             bouwbedrijf=["BOUWBEDRIJF VISSER", "AANNEMERSBEDRIJF MULDER", "VAN LEEUWEN BOUW"])


def matt(name, rgb, rust=0.03, dirt=0.35, wear=0.06):
    """Matt coated sheet (no shine, no mirror): the painted-metal preset with a high roughness."""
    m = bs.lib("metaal_geverfd", name, color=rgb, wear=wear, dirt=dirt, rust=rust)
    b = m.node_tree.nodes.get("Principled BSDF")
    if b and not b.inputs["Roughness"].is_linked:
        b.inputs["Roughness"].default_value = 0.7
    return m


def solid_wall(name, p0, p1, z0, z1, t, mat, coll, openings=()):
    """A massive wall (brick) t thick, inward of the line p0 -> p1, with rectangular openings (u0, u1, z0, z1) cut
    through it; the reveals are part of the boxes."""
    L = (Vector((*p1, 0)) - Vector((*p0, 0))).length
    us = sorted({0.0, L} | {max(0.0, min(L, v)) for o in openings for v in o[:2]})
    zs = sorted({z0, z1} | {max(z0, min(z1, v)) for o in openings for v in o[2:]})
    rects = []
    for i in range(len(us) - 1):
        for j in range(len(zs) - 1):
            um, zm = (us[i] + us[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            if not any(o[0] <= um <= o[1] and o[2] <= zm <= o[3] for o in openings):
                rects.append((us[i], us[i + 1], zs[j], zs[j + 1]))
    bm = bmesh.new()
    a, b = Vector((*p0, 0)), Vector((*p1, 0))
    d = (b - a).normalized()
    n = Vector((d.y, -d.x, 0))
    for u0, u1, za, zb in rects:
        vs = [bm.verts.new(a + d * u + n * o + Vector((0, 0, z))) for u in (u0, u1) for o in (-t, 0.0) for z in (za, zb)]
        for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            bm.faces.new([vs[k] for k in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat, coll)


def hea(name, x, y, z0, z1, mat, coll, h=0.2, b=0.2, rot=False):
    """A steel HEA column (I-section, h x b, 10 mm web, 15 mm flanges) standing at x, y."""
    tw, tf = 0.01, 0.015
    if rot:
        h, b = b, h
        rects = [((x - h / 2, y - b / 2, z0), (x - h / 2 + tf, y + b / 2, z1)), ((x + h / 2 - tf, y - b / 2, z0), (x + h / 2, y + b / 2, z1)),
                 ((x - h / 2, y - tw / 2, z0), (x + h / 2, y + tw / 2, z1))]
    else:
        rects = [((x - b / 2, y - h / 2, z0), (x + b / 2, y - h / 2 + tf, z1)), ((x - b / 2, y + h / 2 - tf, z0), (x + b / 2, y + h / 2, z1)),
                 ((x - tw / 2, y - h / 2, z0), (x + tw / 2, y + h / 2, z1))]
    return boxes(name, rects, mat, coll)


def gable(name, p0, p1, z0, ze, zr, mat, coll, kind="golf", openings=()):
    """The triangle of a gable over a wall: from the eave height ze at both ends to the ridge zr in the middle, profiled
    sheet like the wall below (openings must stay under ze)."""
    out = [clad_wall(name, p0, p1, z0, ze, mat, coll, kind, openings)]
    prof, knots, pitch, depth = hallen.PROFILES[kind]
    a, b = Vector((*p0, 0)), Vector((*p1, 0))
    L = (b - a).length
    d = (b - a).normalized()
    n = Vector((d.y, -d.x, 0))
    top = lambda u: ze + (zr - ze) * (1.0 - abs(u - L / 2) / (L / 2))
    bm = bmesh.new()
    uk = knots(0.0, L, pitch)
    col = [(bm.verts.new(a + d * u + n * prof(u, pitch, depth) + Vector((0, 0, ze))),
            bm.verts.new(a + d * u + n * prof(u, pitch, depth) + Vector((0, 0, top(u))))) for u in uk]
    for (v0, v1), (w0, w1) in zip(col, col[1:]):
        bm.faces.new((v0, w0, w1, v1))
    bm.normal_update()
    bs.uv_world(bm)
    out.append(bs.mesh_obj(name + "_top", bm, mat, coll))
    return out


def saddle_roof(tag, W, D, ze, zr, mat, trim, coll, ov=0.35):
    """A saddle roof with the ridge along y (gables at y = 0 and y = D): corrugated sheets running down the slope
    (ribs along x), overhanging ov at the eaves and gables, a ridge capping, gutters with downpipes at the corners."""
    prof, knots, pitch, depth = hallen.PROFILES["golf"]
    out = []
    slope = (zr - ze) / (W / 2)
    for side, (xe, xr) in enumerate(((-ov, W / 2), (W + ov, W / 2))):
        bm = bmesh.new()
        ze_ = ze - slope * ov
        nz = Vector((xe - xr, 0, zr - ze_)).cross(Vector((0, 1, 0))).normalized()
        if nz.z < 0:
            nz = -nz
        cols = [(bm.verts.new(Vector((xe, y, ze_)) + nz * (0.06 + prof(y, pitch, depth))),
                 bm.verts.new(Vector((xr, y, zr)) + nz * (0.06 + prof(y, pitch, depth)))) for y in knots(-ov, D + ov, pitch)]
        for (v0, v1), (w0, w1) in zip(cols, cols[1:]):
            bm.faces.new((v0, v1, w1, w0) if side == 0 else (v0, w0, w1, v1))    # normals up: the sheet is one-sided in Unreal
        bm.normal_update()
        bs.uv_world(bm)
        out.append(bs.mesh_obj(f"{tag}_dak{side}", bm, mat, coll))
        # gutter (half round, as a box with a lip) and the downpipes at both ends
        xg = xe + (-0.12 if side == 0 else 0.12)
        out.append(bs.slab(f"{tag}_goot{side}", (xg - 0.08, -ov, ze_ - 0.12), (xg + 0.08, D + ov, ze_ + 0.02), trim, coll=coll))
        for y in (0.3, D - 0.3):
            xp = xe + (0.2 if side == 0 else -0.2)
            out.append(bs.slab(f"{tag}_hwa{side}_{y:.0f}", (xp - 0.05, y - 0.05, 0.1), (xp + 0.05, y + 0.05, ze_), trim, coll=coll))
    out.append(boxes(f"{tag}_nok", [((W / 2 - 0.22, -ov, zr), (W / 2 + 0.22, D + ov, zr + 0.14))], mat, coll))
    return out


def sectional_door(tag, wall, u, w, h, m, coll, glass_row=1):
    """An insulated sectional door: horizontal panels of 0.5-0.6 m with a pencil groove, one row of windows, the steel
    frame; a little set back in its opening."""
    p0, p1 = wall
    out = [wall_box(f"{tag}_fr0", p0, p1, u - 0.12, u, 0.0, h + 0.12, -0.02, 0.06, m["steel"], coll),
           wall_box(f"{tag}_fr1", p0, p1, u + w, u + w + 0.12, 0.0, h + 0.12, -0.02, 0.06, m["steel"], coll),
           wall_box(f"{tag}_fr2", p0, p1, u - 0.12, u + w + 0.12, h, h + 0.12, -0.02, 0.06, m["steel"], coll)]
    n = max(4, round(h / 0.55))
    for j in range(n):
        z0, z1 = j * h / n + 0.008, (j + 1) * h / n
        if j == n - 1 - glass_row:
            for k in range(4):
                a = u + 0.15 + k * (w - 0.3) / 4
                out.append(wall_box(f"{tag}_ru{j}_{k}", p0, p1, a + 0.08, a + (w - 0.3) / 4 - 0.08, z0 + 0.1, z1 - 0.1, -0.10, -0.09,
                                    m["glass"], coll))
            out += [wall_box(f"{tag}_pa{j}_{k}", p0, p1, a, b, z0, z1, -0.11, -0.07, m["door"], coll)
                    for k, (a, b) in enumerate([(u, u + 0.23)] + [(u + 0.15 + k * (w - 0.3) / 4 - 0.08, u + 0.15 + k * (w - 0.3) / 4 + 0.08)
                                                                   for k in range(1, 4)] + [(u + w - 0.23, u + w)])]
            out.append(wall_box(f"{tag}_pb{j}", p0, p1, u, u + w, z0, z0 + 0.1, -0.11, -0.07, m["door"], coll))
            out.append(wall_box(f"{tag}_pt{j}", p0, p1, u, u + w, z1 - 0.1, z1, -0.11, -0.07, m["door"], coll))
        else:
            out.append(wall_box(f"{tag}_pa{j}", p0, p1, u, u + w, z0, z1, -0.11, -0.07, m["door"], coll))
            out.append(wall_box(f"{tag}_gr{j}", p0, p1, u, u + w, (z0 + z1) / 2 - 0.006, (z0 + z1) / 2 + 0.006, -0.075, -0.068, m["steel"], coll))
    out.append(wall_box(f"{tag}_bk", p0, p1, u, u + w, 0.0, h, -0.6, -0.55, m["room"], coll))
    for k, uu in enumerate((u - 0.6, u + w + 0.4)):
        out.append(wall_box(f"{tag}_post{k}", p0, p1, uu, uu + 0.2, 0.0, 1.1, 0.35, 0.55, m["yellow"], coll))
    return out


def sliding_door(tag, wall, u, w, h, open_frac, mat, m, coll):
    """A sliding door on a top rail, slid open_frac of its width to the right: a steel frame filled with the same
    corrugated sheet, the rail with its hood over the opening and past it, a guide on the floor; the opening dark."""
    p0, p1 = wall
    s = w * open_frac
    out = [wall_box(f"{tag}_hood", p0, p1, u - 0.2, u + 2 * w + 0.2, h + 0.05, h + 0.3, 0.0, 0.2, m["steel"], coll),
           wall_box(f"{tag}_room", p0, p1, u, u + w, 0.0, h, -0.5, -0.45, m["room"], coll)]
    out.append(clad_wall(f"{tag}_blad", (p0[0], p0[1]), (p1[0], p1[1]), 0.05, h, mat, coll, "golf",
                         [(0, u + s, -1, 99), (u + s + w, 9e9, -1, 99)]))
    blad = out[-1]
    d = (Vector((*p1, 0)) - Vector((*p0, 0))).normalized()
    n = Vector((d.y, -d.x, 0))
    blad.location += n * 0.16
    for k, (a, b, za, zb) in enumerate(((u + s, u + s + 0.08, 0.05, h), (u + s + w - 0.08, u + s + w, 0.05, h),
                                        (u + s, u + s + w, 0.05, 0.15), (u + s, u + s + w, h - 0.1, h),
                                        (u + s, u + s + w, h / 2 - 0.05, h / 2 + 0.05))):
        out.append(wall_box(f"{tag}_kader{k}", p0, p1, a, b, za, zb, 0.15, 0.24, m["steel"], coll))
    out.append(wall_box(f"{tag}_geleider", p0, p1, u - 0.1, u + 2 * w, 0.0, 0.05, 0.1, 0.3, m["steel"], coll))
    return out


# ---------------------------------------------------------------------------- vehicles and yard things


def wheel(name, loc, r, w, m, coll, rim=None):
    """A lorry wheel: tyre with a rounded shoulder, the steel rim with its hub, axis along y."""
    t = bs.lathe(name, [(0, -w / 2), (r * 0.62, -w / 2), (r * 0.92, -w / 2), (r, -w / 2 + 0.04), (r, w / 2 - 0.04),
                        (r * 0.92, w / 2), (r * 0.62, w / 2), (0, w / 2)], m["rubber"], (0, 0, 0), segs=28, coll=coll)
    t.rotation_euler = (math.pi / 2, 0, 0)
    t.location = loc
    out = [t]
    if rim:
        hb = bs.lathe(name + "_velg", [(0, 0), (r * 0.6, 0), (r * 0.6, 0.012), (r * 0.25, 0.04), (r * 0.12, 0.08), (0, 0.08)],
                      rim, (0, 0, 0), segs=20, coll=coll)
        hb.rotation_euler = (-math.pi / 2, 0, 0)
        hb.location = (loc[0], loc[1] - w / 2 - 0.002 if loc[1] < 0 else loc[1] + w / 2 + 0.002, loc[2])
        if loc[1] > 0:
            hb.rotation_euler = (math.pi / 2, 0, 0)
        out.append(hb)
    return out


def truck(tag, loc, yaw, coll, rng, trailer=True, color=None):
    """A tractor unit with a box semi-trailer (13.6 m, 4.0 m high), local +x forward, the trailer's rear doors at local
    x = 0: cab with windscreen, side windows, sun visor, grille, bumper, lights, mirrors, steps, fuel tank, three axles
    on the trailer, side skirts, rear underrun bar, the doors with their locking bars."""
    col = color or (rng.choice(((0.75, 0.75, 0.73), (0.05, 0.12, 0.35), (0.55, 0.05, 0.03), (0.08, 0.08, 0.09))))
    m = dict(rubber=ak.plastic("TR_rubber", (0.02, 0.02, 0.02)), steel=ak.paint("TR_chassis", (0.03, 0.03, 0.03), wear=0.3, rust=0.3),
             cab=bs.simple(f"{tag}_cabpaint", col, 0.3, metallic=0.3), glass=bpy.data.materials.get("car_glass") or bs.simple("car_glass", (0.02, 0.025, 0.03), 0.05, metallic=0.2),
             rim=ak.galv(), box=ak.paint("TR_box", (0.78, 0.78, 0.76), wear=0.15, rust=0.05, dirt=0.55),
             light=bs.simple("TR_light", (0.8, 0.8, 0.75), 0.15), red=bs.simple("TR_red", (0.5, 0.02, 0.02), 0.2),
             orange=bs.simple("TR_orange", (0.8, 0.35, 0.02), 0.2))
    out = []
    TL = 13.6 if trailer else 0.0
    if trailer:
        out.append(bs.slab(f"{tag}_box", (0.0, -1.275, 1.25), (TL, 1.275, 4.0), m["box"], bevel=0.02, coll=coll))
        out += [bs.slab(f"{tag}_rib{k}", (0.6 + k * 1.25, -1.29, 1.25), (0.68 + k * 1.25, 1.29, 4.0), m["box"], coll=coll) for k in range(11)]
        out.append(bs.slab(f"{tag}_floor", (0.0, -1.27, 1.05), (TL, 1.27, 1.25), m["steel"], coll=coll))
        out.append(bs.slab(f"{tag}_skirtL", (3.0, -1.27, 0.55), (9.5, -1.24, 1.05), m["box"], coll=coll))
        out.append(bs.slab(f"{tag}_skirtR", (3.0, 1.24, 0.55), (9.5, 1.27, 1.05), m["box"], coll=coll))
        out.append(bs.slab(f"{tag}_underrun", (-0.05, -1.1, 0.45), (0.1, 1.1, 0.6), m["steel"], coll=coll))
        for y in (-0.6, 0.6):    # rear doors: gap, hinges, two locking bars each
            out.append(bs.slab(f"{tag}_gap{y}", (-0.01, y - 0.005 if y < 0 else -0.005, 1.3), (0.0, 0.005, 3.95), m["steel"], coll=coll)) if y < 0 else None
            for dy in (-0.25, 0.25):
                out.append(bs.slab(f"{tag}_bar{y}{dy}", (-0.05, y + dy - 0.02, 1.3), (-0.02, y + dy + 0.02, 3.95), m["rim"], coll=coll))
        for y in (-1.1, 1.1):
            out.append(bs.slab(f"{tag}_rl{y}", (-0.03, y - 0.12, 0.62), (0.0, y + 0.12, 0.78), m["red"], coll=coll))
        for k, x in enumerate((1.4, 2.7, 4.0)):
            for s in (-1, 1):
                out += wheel(f"{tag}_tw{k}{s}", (x, s * 1.0, 0.5), 0.5, 0.38, m, coll, rim=m["rim"])
        out.append(bs.slab(f"{tag}_landing", (9.8, -1.0, 0.0), (10.0, 1.0, 1.05), m["steel"], coll=coll))
    # tractor: chassis under the trailer's front, cab in front of it
    x0 = TL - 3.2 if trailer else 0.0
    out.append(bs.slab(f"{tag}_ch", (x0, -0.45, 0.65), (x0 + 6.0, 0.45, 0.95), m["steel"], coll=coll))
    out.append(bs.slab(f"{tag}_5w", (x0 + 0.6, -0.6, 0.95), (x0 + 1.6, 0.6, 1.05), m["steel"], coll=coll))
    cx = x0 + 3.7
    out.append(bs.slab(f"{tag}_cab", (cx, -1.25, 1.0), (cx + 2.3, 1.25, 3.75), m["cab"], bevel=0.08, coll=coll))
    out.append(bs.slab(f"{tag}_ws", (cx + 2.29, -1.12, 2.15), (cx + 2.33, 1.12, 3.2), m["glass"], coll=coll))
    out.append(bs.slab(f"{tag}_visor", (cx + 2.2, -1.2, 3.25), (cx + 2.55, 1.2, 3.33), m["cab"], coll=coll))
    for s in (-1, 1):
        out.append(bs.slab(f"{tag}_sw{s}", (cx + 1.35, s * 1.25 - 0.02, 2.15), (cx + 2.15, s * 1.25 + 0.02, 3.1), m["glass"], coll=coll))
        out.append(bs.slab(f"{tag}_mirarm{s}", (cx + 2.2, s * 1.25, 2.85), (cx + 2.3, s * 1.55, 2.9), m["steel"], coll=coll))
        out.append(bs.slab(f"{tag}_mir{s}", (cx + 2.15, s * 1.5 - 0.08, 2.2), (cx + 2.25, s * 1.5 + 0.08, 2.9), m["steel"], coll=coll))
        out.append(bs.slab(f"{tag}_step{s}", (cx + 1.5, s * 1.2 - 0.15, 0.45), (cx + 2.1, s * 1.2 + 0.15, 0.5), m["rim"], coll=coll))
        out.append(bs.slab(f"{tag}_hl{s}", (cx + 2.3, s * 0.85 - 0.22, 1.05), (cx + 2.4, s * 0.85 + 0.22, 1.25), m["light"], coll=coll))
        out.append(bs.slab(f"{tag}_ind{s}", (cx + 2.3, s * 1.15 - 0.06, 1.05), (cx + 2.4, s * 1.15 + 0.06, 1.25), m["orange"], coll=coll))
        out += wheel(f"{tag}_fw{s}", (cx + 1.0, s * 1.0, 0.52), 0.52, 0.32, m, coll, rim=m["rim"])
        out += wheel(f"{tag}_rw{s}", (x0 + 1.1, s * 0.95, 0.52), 0.52, 0.55, m, coll, rim=m["rim"])
    out.append(bs.slab(f"{tag}_grille", (cx + 2.3, -0.75, 1.35), (cx + 2.36, 0.75, 2.05), m["steel"], coll=coll))
    out += [bs.slab(f"{tag}_gr{k}", (cx + 2.34, -0.72, 1.42 + k * 0.1), (cx + 2.38, 0.72, 1.46 + k * 0.1), m["rim"], coll=coll) for k in range(6)]
    out.append(bs.slab(f"{tag}_bumper", (cx + 2.2, -1.25, 0.6), (cx + 2.45, 1.25, 1.0), m["steel"], bevel=0.03, coll=coll))
    out.append(bs.lathe(f"{tag}_tank", [(0, 0), (0.32, 0), (0.32, 1.3), (0, 1.3)], m["rim"], (0, 0, 0), segs=20, coll=coll))
    out[-1].rotation_euler = (0, math.pi / 2, 0)
    out[-1].location = (x0 + 2.1, -0.85, 0.75)
    return ak.group(tag, out, loc, yaw, coll)


def bigbag(tag, loc, yaw, coll, rng, fill="zand"):
    """A big bag (FIBC, 0.9 x 0.9 x ~0.95 m filled): white woven polypropylene bulging under its load, four lifting
    loops at the corners, the top open with sand or gravel showing."""
    weave = ak.mat("BB_weave", lambda n: bs.simple(n, (0.78, 0.77, 0.72), 0.75, noise=0.5, scale=180.0))
    loop = ak.mat("BB_loop", lambda n: bs.simple(n, (0.7, 0.68, 0.6), 0.8, noise=0.3, scale=60.0))
    stuff = ak.mat(f"BB_{fill}", lambda n: bs.lib("zand" if fill == "zand" else "basalt", n, dirt=0.4))
    h = rng.uniform(0.85, 1.0)
    bag = bs.lathe(f"{tag}_zak", [(0, 0), (0.47, 0.0), (0.53, 0.25), (0.53, h * 0.7), (0.49, h), (0.0, h)], weave, (0, 0, 0), segs=4, coll=coll)
    bag.rotation_euler.z = math.pi / 4
    bag.scale = (1.27, 1.27, 1.0)
    sub = bag.modifiers.new("Rond", "SUBSURF")
    sub.levels = sub.render_levels = 2
    out = [bag, bs.slab(f"{tag}_vul", (-0.4, -0.4, h - 0.05), (0.4, 0.4, h + 0.04), stuff, coll=coll)]
    for k, (x, y) in enumerate(((-0.45, -0.45), (0.45, -0.45), (0.45, 0.45), (-0.45, 0.45))):
        out.append(sp._curve(f"{tag}_lus{k}", [[(x, y, h - 0.05, 0.025), (x * 0.97, y * 0.97, h + 0.25, 0.025),
                                                (x * 0.85, y * 0.85, h + 0.3, 0.025), (x * 0.8, y * 0.8, h - 0.02, 0.025)]], loop, coll))
    return ak.group(tag, out, loc, yaw, coll, tilt=(rng.uniform(-2, 2), rng.uniform(-2, 2)))


def pallet(tag, x, y, z, coll):
    """A Euro pallet (1.2 x 0.8 x 0.144 m): three bottom boards, nine blocks, three stringer boards, five top boards."""
    wood = ak.mat("PL_hout", lambda n: bs.lib("hout_kaal", n, dirt=0.55))
    r = []
    for yy in (0.0, 0.35, 0.7):
        r.append(((x, y + yy, z), (x + 1.2, y + yy + 0.1, z + 0.022)))
        r.append(((x, y + yy, z + 0.1), (x + 1.2, y + yy + 0.1, z + 0.122)))
        for xx in (0.0, 0.525, 1.055):
            r.append(((x + xx, y + yy, z + 0.022), (x + xx + 0.145, y + yy + 0.1, z + 0.1)))
    for k in range(5):
        xx = k * 0.26
        r.append(((x + xx, y, z + 0.122), (x + xx + 0.12, y + 0.8, z + 0.144)))
    return [boxes(f"{tag}_pallet", r, wood, coll)]


def brick_pallet(tag, loc, yaw, coll, rng):
    """A pallet of facing bricks: 500 bricks in a block 1.0 x 0.75 x 0.8 m in the brick texture, two straps around,
    shrink foil on top."""
    out = pallet(tag, -0.6, -0.4, 0.0, coll)
    brick = ak.mat(f"PB_steen{rng.randint(0, 2)}", lambda n: bs.lib(rng.choice(("baksteen", "baksteen_donker", "baksteen_geel")), n, dirt=0.2))
    out.append(bs.slab(f"{tag}_stenen", (-0.55, -0.38, 0.144), (0.55, 0.38, 0.95), brick, coll=coll))
    band = ak.plastic("PB_band", (0.1, 0.1, 0.1))
    out += [bs.slab(f"{tag}_band{x}", (x, -0.39, 0.14), (x + 0.03, 0.39, 0.96), band, coll=coll) for x in (-0.3, 0.27)]
    out.append(bs.slab(f"{tag}_folie", (-0.56, -0.39, 0.95), (0.56, 0.39, 0.97), ak.mat("PB_folie", lambda n: bs.simple(
        n, (0.8, 0.82, 0.85), 0.15)), coll=coll))
    return ak.group(tag, out, loc, yaw, coll)


def skip(tag, loc, yaw, coll, rng, color=(0.75, 0.55, 0.03)):
    """An open skip (puincontainer, 6 m3): sloped ends, ribbed sides, lifting lugs, half full of rubble."""
    m = ak.paint(f"SK_{color}", color, wear=0.6, rust=0.5, dirt=0.7)
    bm = bmesh.new()
    lo = [(-1.5, -0.85, 0.15), (1.5, -0.85, 0.15), (1.5, 0.85, 0.15), (-1.5, 0.85, 0.15)]
    hi = [(-2.0, -0.9, 1.25), (2.0, -0.9, 1.25), (2.0, 0.9, 1.25), (-2.0, 0.9, 1.25)]
    vb = [bm.verts.new(v) for v in lo]
    vt = [bm.verts.new(v) for v in hi]
    bm.faces.new(vb[::-1])
    for i in range(4):
        bm.faces.new((vb[i], vb[(i + 1) % 4], vt[(i + 1) % 4], vt[i]))
    s = bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.05)
    bm.normal_update()
    bs.uv_world(bm)
    out = [bs.mesh_obj(f"{tag}_bak", bm, m, coll)]
    out += [bs.slab(f"{tag}_rib{k}", (-1.3 + k * 0.65, -0.93, 0.3), (-1.22 + k * 0.65, 0.93, 1.2), m, coll=coll) for k in range(5)]
    out += [bs.slab(f"{tag}_ski{y}", (-1.6, y - 0.08, 0.0), (1.6, y + 0.08, 0.15), m, coll=coll) for y in (-0.6, 0.6)]
    rubble = ak.mat("SK_puin", lambda n: bs.lib("beton", n, color=(0.5, 0.45, 0.4), dirt=0.9))
    for k in range(40):
        x, y, z = rng.uniform(-1.4, 1.4), rng.uniform(-0.7, 0.7), rng.uniform(0.2, 0.8)
        sz = rng.uniform(0.12, 0.4)
        o = bs.slab(f"{tag}_puin{k}", (x - sz, y - sz * 0.7, z), (x + sz, y + sz * 0.7, z + sz * 0.6), rubble, coll=coll)
        o.rotation_euler = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.uniform(0, 3))
        out.append(o)
    return ak.group(tag, out, loc, yaw, coll)


def gas_cage(tag, loc, yaw, coll, rng):
    """A gas bottle cage (1.6 x 0.8 x 1.9 m): galvanised frame with mesh, a padlocked door, a warning sign; inside
    propane bottles (orange, grey) on a concrete slab."""
    g = ak.galv()
    out = [bs.slab(f"{tag}_plaat", (-0.85, -0.45, 0), (0.85, 0.45, 0.08), ak.concrete(), coll=coll)]
    posts = [((x - 0.02, y - 0.02, 0.08), (x + 0.02, y + 0.02, 1.95)) for x in (-0.8, 0.8) for y in (-0.4, 0.4)]
    rails = [((-0.8, y - 0.02, z), (0.8, y + 0.02, z + 0.04)) for y in (-0.4, 0.4) for z in (0.1, 1.0, 1.91)]
    rails += [((x - 0.02, -0.4, z), (x + 0.02, 0.4, z + 0.04)) for x in (-0.8, 0.8) for z in (0.1, 1.91)]
    mesh_ = [((-0.8 + k * 0.05, -0.403, 0.1), (-0.8 + k * 0.05 + 0.004, -0.397, 1.93)) for k in range(33)]
    mesh_ += [((-0.8, -0.403, 0.1 + k * 0.1), (0.8, -0.397, 0.1 + k * 0.1 + 0.004)) for k in range(19)]
    mesh_ += [((-0.8 + k * 0.05, 0.397, 0.1), (-0.8 + k * 0.05 + 0.004, 0.403, 1.93)) for k in range(33)]
    mesh_ += [((x - 0.003, -0.4 + k * 0.05, 0.1), (x + 0.003, -0.4 + k * 0.05 + 0.004, 1.93)) for x in (-0.8, 0.8) for k in range(17)]
    out += [boxes(f"{tag}_frame", posts + rails, g, coll), boxes(f"{tag}_gaas", mesh_, g, coll)]
    out.append(bs.slab(f"{tag}_bord", (-0.15, -0.42, 1.3), (0.15, -0.41, 1.6), ak.paint("GC_geel", (0.85, 0.6, 0.02), wear=0.1, rust=0.0), coll=coll))
    for k in range(rng.randint(4, 7)):
        c = rng.choice(((0.8, 0.32, 0.03), (0.45, 0.46, 0.46), (0.8, 0.32, 0.03)))
        bm_ = ak.paint(f"GC_fles{c}", c, wear=0.3, rust=0.2)
        x, y = -0.6 + (k % 4) * 0.4, -0.15 + (k // 4) * 0.32
        out.append(bs.lathe(f"{tag}_fles{k}", [(0, 0), (0.15, 0), (0.15, 0.55), (0.1, 0.66), (0.04, 0.7), (0.04, 0.78), (0, 0.78)],
                            bm_, (x, y, 0.08), segs=18, coll=coll))
    return ak.group(tag, out, loc, yaw, coll)


def roll_container(tag, loc, yaw, coll, rng):
    """A 1100 l wheelie container (rolcontainer, 1.37 x 1.07 x 1.25 m) on four castors, a flat lid, grey or green."""
    col = rng.choice((ak.KLIKO["grijs"], ak.KLIKO["groen"], (0.25, 0.27, 0.27)))
    m = ak.plastic(f"RC_{col}", col)
    out = [ak.tbox(f"{tag}_bak", -0.62, 0.62, -0.47, 0.47, 0.22, 1.2, m, coll, shrink=(-0.04, -0.04), bevel=0.03),
           ak.tbox(f"{tag}_deksel", -0.7, 0.7, -0.53, 0.53, 1.2, 1.27, ak.plastic(f"RC_d{col}", tuple(c * 0.8 for c in col)), coll,
                   shrink=(0.04, 0.02), bevel=0.02)]
    for x in (-0.5, 0.5):
        for y in (-0.35, 0.35):
            out.append(bs.lathe(f"{tag}_wiel{x}{y}", [(0, -0.03), (0.09, -0.03), (0.1, 0), (0.09, 0.03), (0, 0.03)],
                                ak.plastic("RC_wiel", (0.02, 0.02, 0.02)), (0, 0, 0), segs=14, coll=coll))
            out[-1].rotation_euler = (math.pi / 2, 0, 0)
            out[-1].location = (x, y, 0.1)
    return ak.group(tag, out, loc, yaw, coll)


def flagpole(tag, loc, coll, color, rng, h=8.0):
    """An aluminium flag pole with a vertical banner flag (baniervlag 1.0 x 3.5 m) in the company colour, hanging from
    a top arm, slightly waving."""
    out = [bs.lathe(f"{tag}_mast", [(0, 0), (0.05, 0), (0.035, h), (0.05, h + 0.06), (0, h + 0.12)], ak.galv(), (0, 0, 0), segs=12, coll=coll),
           bs.slab(f"{tag}_arm", (0.0, -0.015, h - 0.2), (1.05, 0.015, h - 0.17), ak.galv(), coll=coll)]
    cloth = bs.simple(f"{tag}_doek", color, 0.7, noise=0.15, scale=10.0)
    bm = bmesh.new()
    nx, nz = 6, 14
    vs = [[bm.verts.new((0.05 + i / nx, 0.06 * math.sin(i * 1.3 + j * 0.45 + rng.random()), h - 0.2 - 3.5 * j / nz)) for j in range(nz + 1)]
          for i in range(nx + 1)]
    for i in range(nx):
        for j in range(nz):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    bs.uv_world(bm)
    o = bs.mesh_obj(f"{tag}_vlag", bm, cloth, coll)
    o.data.shade_smooth()
    out.append(o)
    return ak.group(tag, out, loc, rng.uniform(-0.3, 0.3), coll)


def ad_column(tag, loc, yaw, coll, brand, nr, color):
    """An advertising column (reclamezuil, 0.8 x 0.3 x 3.5 m) at the drive: an aluminium frame, the company colour,
    the name in white letters up the column, the house number in a white square at the top."""
    alu = bpy.data.materials.get("HL_alu") or bs.simple("HL_alu", (0.55, 0.56, 0.57), 0.35, metallic=0.9)
    face = hallen.coated(f"ZU_{brand[:6]}", color)
    white = bpy.data.materials.get("HL_white") or bs.simple("HL_white", (0.80, 0.80, 0.78), 0.5)
    out = [bs.slab(f"{tag}_voet", (-0.5, -0.25, 0), (0.5, 0.25, 0.25), ak.concrete(), coll=coll),
           bs.slab(f"{tag}_kast", (-0.4, -0.15, 0.25), (0.4, 0.15, 3.5), face, bevel=0.01, coll=coll),
           bs.slab(f"{tag}_rand", (-0.42, -0.16, 3.45), (0.42, 0.16, 3.55), alu, coll=coll),
           bs.slab(f"{tag}_nrvlak", (-0.3, -0.16, 2.75), (0.3, -0.15, 3.35), white, coll=coll)]
    t = letters(f"{tag}_nr", str(nr), (0.0, -0.17, 2.88), 0.38, face, coll)
    out.append(t)
    words = brand.split()
    for k, w in enumerate(words[:3]):
        o = letters(f"{tag}_w{k}", w, (0.0, -0.17, 2.35 - k * 0.32), min(0.24, 0.72 / max(4, len(w)) * 1.6), white, coll)
        out.append(o)
    return ak.group(tag, out, loc, yaw, coll)


def bar_fence(tag, x0, x1, y, coll, h=2.2, gate=None):
    """A dark bar fence (spijlenhek, RAL 7016): square bars 25 mm every 120 mm between two flat rails, posts every
    2.5 m on small footings; gate = (xa, xb): a swing gate of the same bars there, standing half open."""
    m = ak.paint("BF_antraciet", (0.04, 0.045, 0.05), wear=0.1, rust=0.05, dirt=0.3)
    bars, rails = [], []
    x = x0
    while x < x1 - 0.01:
        b = min(x1, x + 2.5)
        if gate and gate[0] - 0.01 < x < gate[1]:
            x = b
            continue
        rails.append(((x - 0.04, y - 0.04, 0.0), (x + 0.04, y + 0.04, h + 0.05)))
        for z in (0.1, h - 0.15):
            rails.append(((x, y - 0.02, z), (b, y + 0.02, z + 0.04)))
        xx = x + 0.1
        while xx < b - 0.05:
            bars.append(((xx - 0.0125, y - 0.0125, 0.05), (xx + 0.0125, y + 0.0125, h)))
            xx += 0.12
        x = b
    if gate:
        L = gate[1] - gate[0]
        rails.append(((gate[0] - 0.05, y - 0.05, 0.0), (gate[0] + 0.05, y + 0.05, h + 0.1)))
        rails.append(((gate[1] - 0.05, y - 0.05, 0.0), (gate[1] + 0.05, y + 0.05, h + 0.1)))
    out = [boxes(f"{tag}_staven", bars, m, coll), boxes(f"{tag}_regels", rails, m, coll)]
    if gate:            # the gate leaves, swung in 70 degrees
        L = (gate[1] - gate[0]) / 2
        for s, hx in ((0, gate[0]), (1, gate[1])):
            leaf = [((0, -0.02, 0.1), (L, 0.02, 0.14)), ((0, -0.02, h - 0.15), (L, 0.02, h - 0.11))]
            leaf += [((0.08 + k * 0.12, -0.0125, 0.1), (0.105 + k * 0.12, 0.0125, h - 0.11)) for k in range(int(L / 0.12))]
            o = boxes(f"{tag}_poort{s}", leaf, m, coll)
            o.location = (hx, y, 0)
            o.rotation_euler.z = math.radians(70) if s == 0 else math.radians(110)
            out.append(o)
    return out


def mesh_fence(tag, x0, x1, y, coll, h=2.0, gate=None):
    """Double-rod mesh (dubbelstaafmat, 6/5/6 mm, 50 x 200 mm) in anthracite on square posts; gate = (xa, xb): a
    cantilever sliding gate of the same mesh pushed half open behind the fence."""
    m = ak.paint("MF_antraciet", (0.05, 0.055, 0.06), wear=0.1, rust=0.05)
    r = []
    x = x0
    while x < x1 - 0.01:
        b = min(x1, x + 2.5)
        if gate and gate[0] - 0.01 < x < gate[1]:
            x = b
            continue
        r.append(((x - 0.03, y - 0.03, 0), (x + 0.03, y + 0.03, h + 0.05)))
        xx = x + 0.05
        while xx < b - 0.02:
            r.append(((xx - 0.0025, y - 0.0025, 0.05), (xx + 0.0025, y + 0.0025, h)))
            xx += 0.05
        for z in [0.05 + 0.2 * k for k in range(int(h / 0.2) + 1)]:
            r.append(((x, y - 0.008, z), (b, y - 0.003, z + 0.006)))
            r.append(((x, y + 0.003, z), (b, y + 0.008, z + 0.006)))
        x = b
    out = [boxes(f"{tag}_mat", r, m, coll)]
    if gate:
        L = gate[1] - gate[0]
        g = [((gate[0] + L * 0.5, y + 0.25, 0.08), (gate[0] + L * 1.5, y + 0.33, 0.16)), ((gate[0] + L * 0.5, y + 0.25, h - 0.08), (gate[0] + L * 1.5, y + 0.33, h))]
        g += [((gate[0] + L * 0.5 + k * 0.1, y + 0.28, 0.16), (gate[0] + L * 0.5 + k * 0.1 + 0.02, y + 0.30, h - 0.08)) for k in range(int(L * 10))]
        g += [((gate[1] - 0.05, y - 0.05, 0), (gate[1] + 0.05, y + 0.05, h + 0.2)), ((gate[1] + 0.3, y + 0.2, 0), (gate[1] + 0.4, y + 0.4, h + 0.2))]
        out.append(boxes(f"{tag}_schuifpoort", g, m, coll))
    return out


def mast(tag, loc, coll, h=10.0):
    """A yard light mast: 10 m galvanised conical pole, two LED floodlights on a short crossarm."""
    out = [bs.lathe(f"{tag}", [(0, 0), (0.11, 0), (0.1, 0.4), (0.055, h), (0, h + 0.02)], ak.galv(), (0, 0, 0), segs=16, coll=coll),
           bs.slab(f"{tag}_arm", (-0.6, -0.04, h - 0.3), (0.6, 0.04, h - 0.22), ak.galv(), coll=coll)]
    for x in (-0.55, 0.45):
        o = bs.slab(f"{tag}_led{x}", (x, -0.25, h - 0.55), (x + 0.12, 0.2, h - 0.25), ak.paint("MS_led", (0.2, 0.2, 0.21), wear=0.1, rust=0.0), coll=coll)
        o.rotation_euler.x = math.radians(25)
        out.append(o)
    return ak.group(tag, out, loc, 0.0, coll)


_CARS = {}
CAR_TRIS = 0          # > 0: decimate each car model to about this many triangles


def car(path_i, loc, yaw, coll, rng):
    """A parked car (assets/life/cars) in one of the CAR_PAINT colours: each model and colour is imported once, then
    linked copies (shared meshes); the template is in no collection, so it is neither rendered nor exported."""
    if not CARS:
        return []
    path, paint = CARS[path_i % len(CARS)], rng.choice(CAR_PAINT)
    key = (str(path), paint)
    try:
        _CARS.get(key, [bpy.context.scene])[0].name
    except ReferenceError:              # a new scene removed the template: import again
        del _CARS[key]
    if key not in _CARS:
        new = hallen.import_model(path, (0.0, 0.0, 0.0), 0.0, coll, paint=paint)
        if not new:
            return []
        tpl = new[0]
        while tpl.parent:
            tpl = tpl.parent
        if CAR_TRIS:                    # in a district tile: ~110k triangles a car made the tiles 20x heavier
            meshes = [o for o in new if o.type == "MESH"]
            tot = sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)
            if tot > CAR_TRIS:
                for o in meshes:
                    o.modifiers.new("Dec", "DECIMATE").ratio = CAR_TRIS / tot
                bpy.context.view_layer.update()
                dg = bpy.context.evaluated_depsgraph_get()
                for o in meshes:
                    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
                    o.modifiers.clear()
                    o.data = me
        for o in new + [tpl]:
            for c in list(o.users_collection):
                c.objects.unlink(o)
        _CARS[key] = (tpl, tpl.location.z, new)
    tpl, z, objs = _CARS[key]
    piv = bpy.data.objects.new(f"auto_{path.parent.name}", None)
    coll.objects.link(piv)
    cp = {o: o.copy() for o in objs}
    for o, c in cp.items():
        coll.objects.link(c)
        c.parent = piv if o.parent is tpl else cp.get(o.parent)
    piv.location = (loc[0], loc[1], loc[2] + z)
    piv.rotation_euler.z = yaw
    return [piv]


def shrubs(tag, x0, x1, y0, y1, coll, rng, h=(0.8, 1.6)):
    """A planted strip: loose groups of clipped shrubs at different heights on bark mulch (heesters, not a wall)."""
    out = []
    x = x0 + rng.uniform(0.2, 1.0)
    k = 0
    while x < x1 - 0.8:
        w = rng.uniform(0.9, 2.2)
        yy = rng.uniform(y0, max(y0, y1 - 1.6))
        out += nb.shrub(f"{tag}_s{k}", (x, yy, 0.0), (min(x1, x + w), min(y1, yy + rng.uniform(0.9, 1.6)), rng.uniform(*h)), coll, rng)
        x += w + rng.uniform(0.3, 1.8)
        k += 1
    return out


# ---------------------------------------------------------------------------- hall types


def kantoorkop(x0, rng, coll, W=48.0, D=40.0, H=9.5):
    tag = f"KK{x0:.0f}"
    cn = rng.choice(("antraciet", "donkergroen", "roodbruin"))
    acc = rng.choice(list(BRAND.values()))
    m = hallen.mats(rng, CLAD[cn], acc)
    m["clad"] = matt(f"KK_clad_{cn}", CLAD[cn])
    brick = ak.mat("KK_brick", lambda n: bs.lib(rng.choice(("baksteen_donker", "baksteen")), n, dirt=0.25, wear=0.1))
    out = []
    PZ = 0.5
    # the hall: plain front (high window strip, name), docks only on the right side, a roller door at the back
    VW, VD, VH = min(20.0, W * 0.45), 12.0, 7.6
    front = ((x0, 0.0), (x0 + W, 0.0))
    out.append(clad_wall(f"{tag}_front", *front, PZ, H - 0.3, m["clad"], coll, "trap", [(VW + 3.0, W - 3.0, H - 3.2, H - 2.2)]))
    out += window_strip(f"{tag}_fw", front, VW + 3.0, W - 3.0, H - 3.2, H - 2.2, m, coll, mull=2.0)
    right = ((x0 + W, 0.0), (x0 + W, D))
    ndk = max(2, min(5, int((D - 10.0) / 4.6)))
    dk = [6.0 + k * 4.6 for k in range(ndk)]
    out.append(clad_wall(f"{tag}_right", *right, PZ, H - 0.3, m["clad"], coll, "trap", [(u, u + 3.0, 1.2, 4.2) for u in dk]))
    for k, u in enumerate(dk):
        out += dock(f"{tag}_dk{k}", right, u, m, coll)
    back = ((x0 + W, D), (x0, D))
    out.append(clad_wall(f"{tag}_back", *back, PZ, H - 0.3, m["clad"], coll, "trap", [(8.0, 12.5, 0.0, 5.0)]))
    out += roller_door(f"{tag}_brd", back, 8.0, 4.5, 5.0, m, coll)
    left = ((x0, D), (x0, 0.0))
    out.append(clad_wall(f"{tag}_left", *left, PZ, H - 0.3, m["clad"], coll, "trap", [(D - 6.0, D - 5.0, 0.0, 2.21)]))
    out += pdoor(f"{tag}_lpd", left, D - 6.0, m, coll)
    at = hallen.plinth_walls(tag, W, D, PZ, m, coll) + hallen.roof(tag, W, D, H, m, coll, rng) + hallen.corner_trims(tag, W, D, PZ, H, m, coll)
    for o in at:
        o.location.x += x0
    out += at
    out += hallen.downpipes(f"{tag}_r", right, [0.3, D - 0.4], H, m, coll)
    # the office villa on the building line: brick, two storeys, tall slim windows, a glass corner at the entrance
    oy = -VD
    vf = ((x0, oy), (x0 + VW, oy))
    gw = 6.0                                   # glass corner (stairwell + entrance) at the right end
    nwin = int((VW - gw - 1.5) / 1.9)
    wops = [(1.2 + k * 1.9, 1.2 + k * 1.9 + 1.1, z0, z1) for k in range(nwin) for z0, z1 in ((0.6, 2.9), (4.4, 6.7))]
    wops.append((VW - gw, VW, 0.0, VH - 0.4))
    out.append(solid_wall(f"{tag}_vfront", *vf, 0.0, VH, 0.3, brick, coll, wops))
    for k, (a, b, z0, z1) in enumerate(wops[:-1]):
        out += window_strip(f"{tag}_vw{k}", vf, a, b, z0, z1, m, coll, mull=1.2)
    out += window_strip(f"{tag}_vglas", vf, VW - gw, VW, 0.0, VH - 0.4, m, coll, mull=1.5)
    out.append(wall_box(f"{tag}_vvloer", *vf, VW - gw, VW, 3.6, 3.85, -0.5, -0.1, m["alu"], coll))
    vr = ((x0 + VW, oy), (x0 + VW, 0.0))
    rops = [(0.0, 4.5, 0.0, VH - 0.4)] + [(5.5 + k * 1.9, 6.6 + k * 1.9, z0, z1) for k in range(int((VD - 6.5) / 1.9)) for z0, z1 in ((0.6, 2.9), (4.4, 6.7))]
    out.append(solid_wall(f"{tag}_vright", *vr, 0.0, VH, 0.3, brick, coll, rops))
    out += window_strip(f"{tag}_vrglas", vr, 0.0, 4.5, 0.0, VH - 0.4, m, coll, mull=1.5)
    for k, (a, b, z0, z1) in enumerate(rops[1:]):
        out += window_strip(f"{tag}_vrw{k}", vr, a, b, z0, z1, m, coll, mull=1.2)
    vl = ((x0, 0.0), (x0, oy))
    out.append(solid_wall(f"{tag}_vleft", *vl, 0.0, VH, 0.3, brick, coll,
                          [(1.5 + k * 1.9, 2.6 + k * 1.9, z0, z1) for k in range(int((VD - 3) / 1.9)) for z0, z1 in ((0.6, 2.9), (4.4, 6.7))]))
    out.append(bs.slab(f"{tag}_vdak", (x0, oy, VH - 0.25), (x0 + VW, 0.0, VH), m["roof"], coll=coll))
    out.append(boxes(f"{tag}_vdakrand", [((x0 - 0.05, oy - 0.05, VH - 0.1), (x0 + VW + 0.05, oy + 0.3, VH + 0.25)),
                                          ((x0 - 0.05, oy, VH - 0.1), (x0 + 0.3, 0.0, VH + 0.25)),
                                          ((x0 + VW - 0.3, oy, VH - 0.1), (x0 + VW + 0.05, 0.0, VH + 0.25))], m["alu"], coll))
    # entrance: the door in the glass corner, a cantilevered steel canopy with the name on its edge
    out.append(wall_box(f"{tag}_deur", *vf, VW - gw + 1.5, VW - gw + 3.3, 0.0, 2.6, -0.12, -0.1, m["alu"], coll))
    out.append(wall_box(f"{tag}_luifel", *vf, VW - gw - 0.5, VW + 0.6, 3.0, 3.35, 0.0, 2.8, m["accent"], coll))
    brand = rng.choice(NAMES["kantoorkop"])
    out.append(letters(f"{tag}_lname", brand.split()[0], (x0 + VW - gw / 2, oy - 2.82, 3.06), 0.24, m["white"], coll))
    out.append(letters(f"{tag}_name", brand, (x0 + VW + (W - VW) / 2, -0.12, H - 1.4), 1.0, m["letters"], coll))
    out.append(wall_box(f"{tag}_stoep", *vf, VW - gw - 1.0, VW + 0.5, 0.0, 0.12, 0.0, 3.0, ak.concrete(), coll))
    return out, W, H, brand, dict(front=-VD, docks=[("r", u) for u in dk], name=brand, accent=acc)


def oudehal(x0, rng, coll, W=24.0, D=40.0, H=6.0):
    """Gable to the street: the ridge along y (depth)."""
    tag = f"OH{x0:.0f}"
    cn = rng.choice(("beige", "grijsgroen"))
    m = hallen.mats(rng, CLAD[cn], (0.4, 0.4, 0.4))
    m["clad"] = matt(f"OH_clad_{cn}", CLAD[cn], rust=0.28, dirt=0.75, wear=0.3)
    roof_m = ak.mat("OH_eternit", lambda n: bs.lib("beton", n, color=(0.42, 0.43, 0.41), dirt=0.85))
    trim = ak.paint("OH_goot", (0.25, 0.27, 0.27), wear=0.5, rust=0.45, dirt=0.6)
    brick = ak.mat("OH_brick", lambda n: bs.lib("baksteen", n, dirt=0.6, wear=0.3))
    BZ = 1.2
    zr = H + math.tan(math.radians(17)) * W / 2
    out = []
    front = ((x0, 0.0), (x0 + W, 0.0))
    sw = 5.0                       # two sliding doors 5.0 x 4.5, a personnel door, small steel windows
    da, db = 2.5, 2.5 + sw * 2 + 1.5
    fops = [(da, da + sw, 0.0, 4.5), (db, db + sw, 0.0, 4.5), (W - 3.0, W - 2.0, 0.0, 2.2), (W - 6.5, W - 4.0, 2.0, 3.2)]
    out.append(solid_wall(f"{tag}_plint_f", *front, 0.0, BZ, 0.22, brick, coll, fops))
    out += gable(f"{tag}_gevel", *front, BZ, H, zr, m["clad"], coll, "golf", fops)
    out += sliding_door(f"{tag}_sd0", front, da, sw, 4.5, 0.0, m["clad"], m, coll)
    out += sliding_door(f"{tag}_sd1", front, db, sw, 4.5, rng.choice((0.0, 0.45)), m["clad"], m, coll)
    out += pdoor(f"{tag}_pd", front, W - 3.0, m, coll, canopy=False)
    out += window_strip(f"{tag}_raam", front, W - 6.5, W - 4.0, 2.0, 3.2, m, coll, mull=0.6)
    back = ((x0 + W, D), (x0, D))
    out.append(solid_wall(f"{tag}_plint_b", *back, 0.0, BZ, 0.22, brick, coll))
    out += gable(f"{tag}_achter", *back, BZ, H, zr, m["clad"], coll, "golf")
    for k, (a, b) in enumerate((((x0 + W, 0.0), (x0 + W, D)), ((x0, D), (x0, 0.0)))):
        wins = [(4.0 + j * 6.0, 6.0 + j * 6.0, 2.4, 3.4) for j in range(int((D - 6.0) / 6.0))]
        out.append(solid_wall(f"{tag}_plint{k}", a, b, 0.0, BZ, 0.22, brick, coll))
        out.append(clad_wall(f"{tag}_zij{k}", a, b, BZ, H, m["clad"], coll, "golf", wins))
        for j, (u0, u1, z0, z1) in enumerate(wins):
            out += window_strip(f"{tag}_zr{k}{j}", (a, b), u0, u1, z0, z1, m, coll, mull=0.5)
    r = saddle_roof(tag, W, D, H, zr, roof_m, trim, coll)
    for o in r:
        o.location.x += x0
    out += r
    brand = rng.choice(NAMES["oudehal"])
    sign = ak.paint("OH_bord", (0.85, 0.84, 0.8), wear=0.5, rust=0.3, dirt=0.6)
    out.append(wall_box(f"{tag}_bord", *front, W / 2 - 5.0, W / 2 + 5.0, H + 0.2, H + 1.3, 0.25, 0.3, sign, coll))
    out.append(letters(f"{tag}_name", brand, (x0 + W / 2, -0.32, H + 0.5), 0.6, ak.paint("OH_letter", (0.08, 0.12, 0.3), wear=0.4, rust=0.1), coll))
    return out, W, zr, brand, dict(front=0.0, docks=[], name=brand, accent=(0.08, 0.12, 0.3))


def autobedrijf(x0, rng, coll, W=44.0, D=34.0, H=7.0):
    tag = f"AB{x0:.0f}"
    acc = rng.choice((BRAND["blauw"], BRAND["rood"], BRAND["groen"]))
    m = hallen.mats(rng, CLAD["witgrijs"], acc)
    m["clad"] = matt("AB_clad", CLAD["witgrijs"], dirt=0.25)
    out = []
    PZ = 0.4
    SW = min(24.0, W * 0.55)                    # showroom at the left
    front = ((x0, 0.0), (x0 + W, 0.0))
    doors = [SW + 2.0 + k * 5.0 for k in range(3)]
    ops = [(0.6, SW - 0.6, 0.0, 5.6)] + [(u, u + 3.6, 0.0, 4.2) for u in doors]
    out.append(clad_wall(f"{tag}_front", *front, PZ, H - 1.2, m["clad"], coll, "sandwich", ops))
    out.append(clad_wall(f"{tag}_band", *front, H - 1.2, H - 0.25, m["accent"], coll, "sandwich", pitch=0.5))
    out += window_strip(f"{tag}_show", front, 0.6, SW - 0.6, 0.0, 5.6, m, coll, mull=2.4)
    out.append(wall_box(f"{tag}_transom", *front, 0.6, SW - 0.6, 3.0, 3.08, -0.09, -0.02, m["alu"], coll))
    for k, u in enumerate(doors):
        out += sectional_door(f"{tag}_sd{k}", front, u, 3.6, 4.2, m, coll)
    for k, (a, b) in enumerate((((x0 + W, 0.0), (x0 + W, D)), ((x0 + W, D), (x0, D)), ((x0, D), (x0, 0.0)))):
        ops2 = [(D - 8.0, D - 7.0, 0.0, 2.21)] if k == 0 else ([(D - 14.0, D - 0.8, 0.0, 5.6)] if k == 2 else [])
        out.append(clad_wall(f"{tag}_s{k}", a, b, PZ, H - 1.2, m["clad"], coll, "sandwich", ops2))
        out.append(clad_wall(f"{tag}_sb{k}", a, b, H - 1.2, H - 0.25, m["accent"], coll, "sandwich", pitch=0.5))
        if k == 0:
            out += pdoor(f"{tag}_pd", (a, b), D - 8.0, m, coll)
        if k == 2:
            out += window_strip(f"{tag}_lglas", (a, b), D - 14.0, D - 0.8, 0.0, 5.6, m, coll, mull=2.4)
    at = hallen.plinth_walls(tag, W, D, PZ, m, coll) + hallen.roof(tag, W, D, H, m, coll, rng)
    for o in at:
        o.location.x += x0
    out += at
    # showroom floor (light tiles) and cars on display behind the glass; the workshop floor grey
    out.append(bs.slab(f"{tag}_vloer", (x0 + 0.3, 0.3, 0.0), (x0 + SW, 14.0, 0.03), ak.mat("AB_tegel", lambda n: bs.lib(
        "stoeptegels", n, color=(0.75, 0.75, 0.73), dirt=0.1)), coll=coll))
    out.append(bs.slab(f"{tag}_wand", (x0 + 0.3, 14.0, 0.0), (x0 + SW, 14.2, H - 0.5), m["white"], coll=coll))
    for k in range(3):
        out += car(k, (x0 + 4.0 + k * (SW - 6.0) / 2, 6.5, 0.03), math.radians(rng.uniform(60, 120)), coll, rng)
    brand = rng.choice(NAMES["autobedrijf"])
    out.append(letters(f"{tag}_name", brand, (x0 + W / 2, -0.12, H - 0.95), 0.6, m["white"], coll))
    out.append(letters(f"{tag}_wp", "WERKPLAATS", (x0 + doors[1] + 1.8, -0.1, 4.6), 0.35, m["letters"], coll))
    return out, W, H, brand, dict(front=0.0, docks=[], name=brand, accent=acc, showroom=SW)


def bouwbedrijf(x0, rng, coll, W=30.0, D=24.0, H=7.5):
    tag = f"BB{x0:.0f}"
    acc = BRAND["oranje"] if rng.random() < 0.5 else BRAND["geel"]
    cn = rng.choice(("antraciet", "donkergroen"))
    m = hallen.mats(rng, CLAD[cn], acc)
    m["clad"] = matt(f"BB_clad_{cn}", CLAD[cn], dirt=0.55, rust=0.08)
    out = []
    PZ = 0.6
    front = ((x0, 0.0), (x0 + W, 0.0))
    ops = [(3.0, 8.0, 0.0, 5.0), (12.0, 17.0, 0.0, 5.0), (W - 7.0, W - 1.0, 1.0, 2.4), (W - 9.0, W - 8.0, 0.0, 2.21)]
    out.append(clad_wall(f"{tag}_front", *front, PZ, H - 0.3, m["clad"], coll, "trap", ops))
    out += roller_door(f"{tag}_rd0", front, 3.0, 5.0, 5.0, m, coll)
    out += roller_door(f"{tag}_rd1", front, 12.0, 5.0, 5.0, m, coll)
    out += window_strip(f"{tag}_kw", front, W - 7.0, W - 1.0, 1.0, 2.4, m, coll)
    out += pdoor(f"{tag}_pd", front, W - 9.0, m, coll)
    for k, (a, b) in enumerate((((x0 + W, 0.0), (x0 + W, D)), ((x0 + W, D), (x0, D)), ((x0, D), (x0, 0.0)))):
        out.append(clad_wall(f"{tag}_s{k}", a, b, PZ, H - 0.3, m["clad"], coll, "trap"))
    at = hallen.plinth_walls(tag, W, D, PZ, m, coll) + hallen.roof(tag, W, D, H, m, coll, rng, domes=False) + \
        hallen.corner_trims(tag, W, D, PZ, H, m, coll)
    for o in at:
        o.location.x += x0
    out += at
    brand = rng.choice(NAMES["bouwbedrijf"])
    out.append(wall_box(f"{tag}_bord", *front, 2.0, W - 2.0, H - 1.6, H - 0.4, 0.0, 0.08, m["accent"], coll))
    out.append(letters(f"{tag}_name", brand, (x0 + W / 2, -0.1, H - 1.3), 0.75, m["white"], coll))
    # the open canopy (overkapping) next to the hall: HEA columns every 6 m, a beam, purlins, trapezoidal sheet roof
    steel = ak.paint("BB_staal", (0.12, 0.2, 0.32), wear=0.3, rust=0.25)
    cx0, cx1, cy0, cy1, ch = x0 + W + 1.0, x0 + W + 19.0, 2.0, D - 2.0, 6.0
    for k in range(4):
        x = cx0 + k * 6.0
        for y in (cy0, cy1):
            out.append(hea(f"{tag}_kol{k}{y:.0f}", x, y, 0.0, ch, steel, coll))
    out.append(boxes(f"{tag}_ligger", [((cx0 - 0.1, y - 0.1, ch), (cx1 + 0.1, y + 0.1, ch + 0.4)) for y in (cy0, cy1)] +
                     [((cx0 + k * 6.0 - 0.1, cy0, ch + 0.4), (cx0 + k * 6.0 + 0.1, cy1, ch + 0.7)) for k in range(4)], steel, coll))
    out.append(boxes(f"{tag}_gordingen", [((cx0 - 0.3, y - 0.05, ch + 0.7), (cx1 + 0.3, y + 0.05, ch + 0.9))
                                          for y in [cy0 + (cy1 - cy0) * j / 6 for j in range(7)]], steel, coll))
    sheet = clad_wall(f"{tag}_kapdak", (cx0 - 0.4, cy0 - 0.5), (cx1 + 0.4, cy0 - 0.5), 0.0, cy1 - cy0 + 1.0, m["clad"], coll, "trap")
    sheet.rotation_euler.x = math.radians(-90)     # the wall plane y = cy0 - 0.5 laid flat, ribs up
    sheet.location = (0.0, cy0 - 0.5, ch + 0.9 + (cy0 - 0.5))
    out.append(sheet)
    # under it: bundles of timber, steel pipes, pallets of bricks
    wood = ak.mat("BB_hout", lambda n: bs.lib("hout_kaal", n, dirt=0.3))
    for k in range(4):
        x = cx0 + 1.0 + k * 4.2
        bnd = [((x, cy0 + 1.0 + i * 0.105, 0.12 + j * 0.055), (x + 3.9, cy0 + 1.1 + i * 0.105, 0.17 + j * 0.055)) for i in range(10) for j in range(rng.randint(6, 14))]
        out.append(boxes(f"{tag}_hout{k}", bnd, wood, coll))
        out.append(boxes(f"{tag}_klos{k}", [((x + 0.3, cy0 + 1.0, 0.0), (x + 0.45, cy0 + 2.1, 0.12)), ((x + 3.3, cy0 + 1.0, 0.0), (x + 3.45, cy0 + 2.1, 0.12))], wood, coll))
    pipes = [[(cx0 + 1.0, cy0 + 4.0 + (i % 6) * 0.17, 0.1 + (i // 6) * 0.16, 0.08), (cx0 + 13.0, cy0 + 4.0 + (i % 6) * 0.17, 0.1 + (i // 6) * 0.16, 0.08)] for i in range(18)]
    out.append(sp._curve(f"{tag}_buizen", pipes, ak.galv(), coll, res=2))
    for k in range(3):
        out += brick_pallet(f"{tag}_bp{k}", (cx0 + 2.0 + k * 1.4, cy1 - 2.5, 0.0), 0.0, coll, rng)
    return out, W, H, brand, dict(front=0.0, docks=[], name=brand, accent=acc, canopy=(cx0, cx1, cy0, cy1))


TYPES = dict(kantoorkop=kantoorkop, oudehal=oudehal, autobedrijf=autobedrijf, bouwbedrijf=bouwbedrijf)
NL = dict(kantoorkop="Hal met kantoorkop (bedrijfsvilla)", oudehal="Oudere hal (jaren 70-80, golfplaat)",
          autobedrijf="Autobedrijf / garage met showroom", bouwbedrijf="Bouwbedrijf / aannemer met opslagterrein",
          distributiehal="Distributiehal (nieuwe kleuren)", bedrijfsunits="Bedrijfsverzamelgebouw (nieuwe kleuren)",
          groothandel="Groothandel (nieuwe kleuren)")


# ---------------------------------------------------------------------------- the plot around a hall

GROUND = ("KV_erf", "KV_inrit", "KV_parkeer", "KV_stoep", "KV_vakken", "KV_gras", "KV_strook")
# thin things (5-25 mm bars and rods, leaf cards): in a tile they go in tile_<k>_dun without Nanite, which simplified
# 1 cm geometry away (the reeds, 04-12)
DUN = ("KV_spijl", "KV_gaas", "KV_haag", "KV_sh", "KV_heester", "KV_gas", "KV_fietsen", "BB_heras", "AB_vlag", "KK_vlag",
       "BB_steiger")


def recolour(objs, rng, kind):
    """An approved hall type (hallen.py) in another matt colour: its cladding and accent materials swapped."""
    cn = rng.choice(("witgrijs", "antraciet", "donkergroen", "roodbruin", "witgrijs"))
    bn = rng.choice(list(BRAND))
    clad, acc = matt(f"RC_clad_{cn}", CLAD[cn]), hallen.coated(f"RC_acc_{bn}", BRAND[bn])
    for o in objs:
        for sl in getattr(o, "material_slots", []):
            if sl.material and sl.material.name.startswith("HL_clad"):
                sl.material = clad
            elif sl.material and sl.material.name.startswith(("HL_acc", "HL_letters")):
                sl.material = acc
    return BRAND[bn]


def kavel(t, W, D, G, info, coll, rng, nr, X0=-12.0, X1=None, YB=None, tile=False):
    """Dress the plot of a hall of width W, depth D: the front zone G deep (street at y = -G), the plot from x = X0 to
    X1 and back to y = YB (default 12 m sides, 10 m behind). info: from the type (front line, docks, name, accent).
    tile: in a district tile the ground (asphalt yard, ditch) is already there: the green, the drive and the parking go
    on it 2 cm higher, no ditch."""
    out = []
    X1 = W + 12.0 if X1 is None else X1
    YB = D + 10.0 if YB is None else YB
    fy = info.get("front", 0.0)                   # the building line (villa front or hall front)
    sL, sR = min(3.5, -X0 - 0.5), min(3.5, X1 - W - 0.5)     # green strips to the neighbours
    grass = bpy.data.materials.get("HT_gras") or ak.mat("KV_gras", lambda n: bs.lib("gras", n))
    asph = ak.mat("KV_asfalt", lambda n: bs.lib("asfalt", n, dirt=0.45, wear=0.4))
    klink = ak.mat("KV_betontegel", lambda n: bs.lib("stoeptegels", n, dirt=0.4))   # grey concrete (klinkers = the red brick scan)
    paint = ak.mat("KV_verf", lambda n: bs.simple(n, (0.85, 0.85, 0.82), 0.6, noise=0.4, scale=4.0))
    kerb = ak.concrete()
    # the drive (8 m) at the right, parking bays in front of the building, the rest green
    dx0, dx1 = W - 2.0, min(W + 6.0, X1 - sR)
    out.append(bs.slab("KV_inrit", (dx0, -G, -0.03), (dx1, fy, 0.01), asph, coll=coll))
    px0, px1 = (2.0, min(dx0 - 1.0, 2.0 + 2.5 * 10)) if t != "autobedrijf" else (max(-10.0, X0 + sL + 1.0), dx0 - 1.0)
    py0, py1 = fy - 5.5 - 6.0, fy - 0.5           # bays 5.0 m + 6 m aisle
    park = py0 > -G + 1.5                         # room for the bays between the hedge and the building
    if park:
        out.append(bs.slab("KV_parkeer", (px0, py0, -0.03), (px1, py1, 0.01), klink, coll=coll))
    if t != "oudehal":
        out.append(bs.slab("KV_stoep", (-2.0 if t != "kantoorkop" else 0.0, fy - 0.5, -0.02), (dx0, fy + 0.02, 0.1), kerb, coll=coll))
    n_b = int((px1 - px0) / 2.5) if park else 0
    if park:
        out.append(boxes("KV_vakken", [((px0 + k * 2.5, py1 - 5.0, 0.01), (px0 + k * 2.5 + 0.1, py1 - 0.3, 0.014)) for k in range(n_b + 1)], paint, coll))
    # green: between kerb and parking, the left side, the right of the drive, the strips between the plots
    gy = py0 if park else fy
    out.append(bs.slab("KV_gras_voor", (X0, -G, -0.04), (X1, gy, 0.0), grass, coll=coll))
    out.append(bs.slab("KV_gras_l", (X0, gy, -0.04), (px0 if park else 0.0, fy, 0.0), grass, coll=coll))
    out.append(bs.slab("KV_gras_r", (dx1, -G, -0.04), (X1, fy, 0.0), grass, coll=coll))
    hedge_y = -G + 1.0
    for k, (a, b) in enumerate(((X0 + 0.5, dx0 - 0.5), (dx1 + 0.5, X1 - 0.5))):
        if b - a > 1.0:
            out += nb.shrub(f"KV_haag{k}", (a, hedge_y, 0.0), (b, hedge_y + 0.7, rng.uniform(0.55, 0.7)), coll, rng)
    if park:
        out += shrubs("KV_heester_l", X0 + 1.0, px0 - 1.0, py0 + 0.5, fy - 1.0, coll, rng)
    out += shrubs("KV_heester_r", dx1 + 1.0, X1 - 1.0, hedge_y + 2.0, fy - 2.0, coll, rng)
    if True:                  # also in a tile: its land is old brick klinkers, orange from above (Rafi 09-12: grey yards)
        out.append(bs.slab("KV_erf", (X0 + sL, fy, -0.03), (X1 - sR, YB - 2.0, 0.0), asph, coll=coll))
    for k, (a, b) in enumerate(((X0, X0 + sL), (X1 - sR, X1))):
        if b - a < 1.2:
            continue
        out.append(bs.slab(f"KV_strook{k}", (a, fy, -0.04), (b, YB, 0.0), grass, coll=coll))
        y = fy + 3.0
        j = 0
        while y < YB - 3.0:
            hh = rng.uniform(0.9, 1.8)
            out += nb.shrub(f"KV_sh{k}_{j}", (a + rng.uniform(0.2, 0.5), y, 0.0), (b - rng.uniform(0.2, 0.5), y + rng.uniform(1.0, 2.5), hh), coll, rng)
            y += rng.uniform(2.0, 4.5)
            j += 1
    if not tile:              # the ditch at the back: grass banks down to water
        wy0, wy1 = YB, YB + 6.0
        out.append(bs.slab("KV_talud", (X0 - 30.0, YB - 2.0, -0.04), (X1 + 30.0, wy0, 0.0), grass, coll=coll))
        bank = ak.mat("KV_slib", lambda n: bs.lib("slib", n))
        bm = bmesh.new()
        pr = [(wy0, 0.0), (wy0 + 2.0, -1.1), (wy1 - 2.0, -1.1), (wy1, 0.0)]
        vs = [[bm.verts.new((x, y, z)) for y, z in pr] for x in (X0 - 30.0, X1 + 30.0)]
        for i in range(3):
            bm.faces.new((vs[0][i], vs[1][i], vs[1][i + 1], vs[0][i + 1]))
        bs.uv_world(bm)
        out.append(bs.mesh_obj("KV_sloot", bm, bank, coll))
        water = ak.mat("KV_water", lambda n: ak._water_mat(n))
        out.append(bs.slab("KV_water", (X0 - 30.0, wy0 + 0.6, -0.75), (X1 + 30.0, wy1 - 0.6, -0.74), water, coll=coll))
        out.append(bs.slab("KV_overkant", (X0 - 30.0, wy1, -0.04), (X1 + 30.0, wy1 + 80.0, 0.0), grass, coll=coll))
    if tile:                  # on the tile's own yard asphalt: 2 cm up, no z-fight
        for o in out:
            if o.name.startswith(GROUND):
                o.location.z += 0.02
    # fences: the bar fence in line with the building's front, from the building to both side strips, a gate at
    # the drive; the double-rod mesh along the back
    out += bar_fence("KV_spijl_l", X0 + sL, 0.0 if t != "bouwbedrijf" else -0.5, fy - 0.3, coll)
    if X1 - sR > W + 7.5:
        out += bar_fence("KV_spijl_r", W + 0.2, X1 - sR, fy - 0.3, coll, gate=(W + 0.5, W + 7.0) if t != "autobedrijf" else None)
    if YB - 0.6 > D + 1.0:
        out += mesh_fence("KV_gaas_a", X0 + sL, X1 - sR, YB - 0.6, coll)
    # advertising column at the drive
    out += ad_column("KV_zuil", (min(dx1 + 1.5, X1 - 0.6), -G + 3.0, 0.0), 0.0, coll, info["name"], nr, info["accent"])
    # cars parked in front (most bays full), a bicycle rack under the office windows, bins and a gas cage at the side
    for k in range(n_b):
        if rng.random() < (0.65 if t != "autobedrijf" else 0.9):
            out += car(k + nr, (px0 + 1.25 + k * 2.5, py1 - 2.6, 0.0), math.radians(90 + rng.uniform(-3, 3)), coll, rng)
    if t != "autobedrijf":
        out += ak.fietsenrek("KV_fietsen", (max(px0, 1.0) + 0.5, fy - 1.2 if park else fy - 0.9, 0.0), 0.0, 6, coll, rng)
    sx = W + 1.5
    for k in range(3):
        out += ak.kliko(f"KV_kliko{k}", (sx + 0.4 + k * 0.7, fy + 3.0, 0.0), math.pi / 2, rng.choice(("grijs", "groen")), coll, rng)
    for k in range(2):
        out += roll_container(f"KV_rc{k}", (sx + 0.8 + k * 1.5, fy + 5.0, 0.0), math.pi / 2 + rng.uniform(-0.2, 0.2), coll, rng)
    out += gas_cage("KV_gas", (sx + 1.2, fy + 8.5, 0.0), math.pi / 2, coll, rng)
    # yard light masts
    for k, (x, y) in enumerate(((X0 + sL * 0.6, D * 0.5), (X1 - sR * 0.6, D * 0.3), (X1 - sR * 0.6, min(D + 4.0, YB - 1.0)))):
        out += mast(f"KV_mast{k}", (x, y, 0.0), coll)
    # docks: lorries with trailers backed up to them
    for k, (side, u) in enumerate(info.get("docks", [])):
        if side == "r" and k % 2 == 0:
            out += truck(f"KV_truck{k}", (W + 0.9, u + 1.5, 0.0), 0.0, coll, rng)
    pal = ASSETS / "museum_props" / "pallets.glb"
    if pal.exists() and not tile:
        hallen.import_model(pal, (W + 2.0, D - 2.0, 0.0), 0.3, coll)
    return out


def type_extras(t, W, D, G, info, coll, rng, X0=-12.0):
    """What only one type has on its plot."""
    out = []
    xs = X0 + 1.5
    if t == "autobedrijf":                      # occasions in a row on the forecourt, flags, a price board
        white = bpy.data.materials.get("HL_white") or bs.simple("HL_white", (0.8, 0.8, 0.78), 0.5)
        for k in range(7):
            x = xs + 1.2 + k * 2.8
            if x > W - 4.0:
                break
            out += car(k + 2, (x, -G + 5.5, 0.0), math.radians(90), coll, rng)
            out.append(bs.slab(f"AB_prijs{k}", (x - 0.25, -G + 4.15, 1.05), (x + 0.25, -G + 4.2, 1.3), white, coll=coll))
        for k in range(4):
            out += flagpole(f"AB_vlag{k}", (xs + 2.0 + k * 5.0, -G + 2.0, 0.0), coll, info["accent"] if k % 2 == 0 else (0.85, 0.85, 0.85), rng)
        sign = hallen.coated("AB_bordkleur", info["accent"])
        out.append(bs.slab("AB_bord_paal0", (xs, -G + 8.5, 0.0), (xs + 0.15, -G + 8.65, 3.6), ak.galv(), coll=coll))
        out.append(bs.slab("AB_bord_paal1", (xs + 3.85, -G + 8.5, 0.0), (xs + 4.0, -G + 8.65, 3.6), ak.galv(), coll=coll))
        out.append(bs.slab("AB_bord", (xs - 0.1, -G + 8.4, 2.2), (xs + 4.1, -G + 8.5, 3.6), sign, coll=coll))
        out.append(letters("AB_bordtekst", "OCCASIONS", (xs + 2.0, -G + 8.38, 2.95), 0.5, white, coll))
        out.append(letters("AB_bordtekst2", "APK  ONDERHOUD", (xs + 2.0, -G + 8.38, 2.4), 0.3, white, coll))
    if t == "bouwbedrijf":                      # the storage yard behind the canopy
        cx0, cx1, cy0, cy1 = info["canopy"]
        for k in range(6):
            out += bigbag(f"BB_bag{k}", (cx0 + 1.0 + (k % 3) * 1.25, D + 2.0 + (k // 3) * 1.25, 0.0), rng.uniform(0, 0.4), coll, rng,
                          fill=rng.choice(("zand", "grind")))
        for k in range(4):
            out += brick_pallet(f"BB_bpy{k}", (cx0 + 6.0 + k * 1.3, D + 2.5, 0.0), 0.0, coll, rng)
        out += skip("BB_skip", (cx0 + 13.0, D + 3.0, 0.0), 0.0, coll, rng)
        out += ak.bouwkeet("BB_keet", (cx1 - 3.5, D + 5.5, 0.0), 0.0, coll, rng)
        for k in range(3):
            out += roll_container(f"BB_rc{k}", (cx0 + 8.0 + k * 1.5, cy0 - 1.2, 0.0), 0.0, coll, rng)
        out += ak.bouwhek("BB_heras", (cx1 + 0.5, cy0, 0.0), math.pi / 2, 4, coll, rng)
        # scaffolding material: stacked tubes and frames by the fence
        rack = [[(cx0 + 15.0, D + 1.5 + (i % 8) * 0.07, 0.1 + (i // 8) * 0.07, 0.024), (cx0 + 15.0 + 6.0, D + 1.5 + (i % 8) * 0.07, 0.1 + (i // 8) * 0.07, 0.024)] for i in range(40)]
        out.append(sp._curve("BB_steigerbuizen", rack, ak.galv(), coll, res=2))
        frames = []
        for k in range(8):
            x = cx0 + 15.0 + k * 0.08
            frames.append([(x, D + 3.0, 0.05, 0.024), (x, D + 3.0, 2.0, 0.024), (x, D + 3.73, 2.0, 0.024), (x, D + 3.73, 0.05, 0.024)])
        out.append(sp._curve("BB_steigerframes", frames, ak.galv(), coll, res=2))
    if t == "kantoorkop":                       # a flag at the entrance
        out += flagpole("KK_vlag", (W * 0.45 - 1.0, info["front"] - 4.0, 0.0), coll, info["accent"], rng, h=7.0)
    return out
