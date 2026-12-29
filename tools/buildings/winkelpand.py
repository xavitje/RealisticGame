"""Enterable small shops in their own building (Rafi 25-12: "barber, kledingwinkel, tankstation en nog meer"): kapper, kleding,
snackbar, restaurant. One building per plot of stadsplan v2: a brick house with sash windows above, an open shop front below.

Run: blender -b --factory-startup -P tools/buildings/winkelpand.py -- --shop kapper [--samples 96] [--res 1600x900] [--cams all] [--export]
--export writes unreal/export/<shop>/ like supermarkt.py.
Layout (local m): x along the front (y = 0, the street is -y), y to the back. Ground floor at 0.02.
"""
import argparse
import json
import math
import os
import pathlib
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import ext_props  # noqa: E402
import gevel  # noqa: E402
import politie  # noqa: E402
import supermarkt as sm  # noqa: E402

tube = sm.tube
T, HC, FLOOR = 0.3, 3.45, 0.02        # walls, ceiling of the shop
# front: the two plan corners of the front, seen from the street from left to right; back: a corner behind the left one
SHOPS = dict(
    kapper=dict(W=8.0, D=14.0, H=9.8, IN=9.4, bays=3, door=(5.9, 7.1), name="DE SCHAAR", sub="kapper & barbier", brick=(0.36, 0.17, 0.12), wood=(0.025, 0.075, 0.06), size=0.42),
    kleding=dict(W=14.0, D=18.0, H=12.85, IN=13.6, bays=5, door=(6.1, 7.9), name="NOORDER", sub="kleding", brick=(0.50, 0.43, 0.36), wood=(0.02, 0.021, 0.023), size=0.50),
    snackbar=dict(W=8.0, D=14.0, H=9.8, IN=8.6, bays=3, door=(5.7, 6.9), name="DE HOEK", sub="snackbar", brick=(0.42, 0.24, 0.16), wood=(0.42, 0.035, 0.03), size=0.44),
    restaurant=dict(W=18.0, D=16.0, H=9.8, IN=11.8, bays=6, door=(8.3, 9.7), name="DE KOPEREN PAN", sub="restaurant", brick=(0.30, 0.13, 0.10), wood=(0.03, 0.045, 0.085), size=0.46))


class M:
    def __init__(self, c, mats):
        s = bs.simple
        self.g = mats
        self.clear = mats["shopglass"]
        self.brick = bs.lib("baksteen", "Wp_brick", color=c["brick"], dirt=0.35, wear=0.2)
        self.wood = bs.lib("hout_geverfd", "Wp_front", color=c["wood"], wear=0.15, dirt=0.2, paint=1.0)
        self.window = bs.lib("hout_geverfd", "Wp_window", color=(0.72, 0.70, 0.62), wear=0.3, dirt=0.3, paint=1.0)
        self.oak = bs.lib("hout_geverfd", "Wp_oak", color=(0.40, 0.225, 0.105), wear=0.0, dirt=0.0, paint=1.0)
        self.dark = bs.lib("hout_geverfd", "Wp_dark", color=(0.075, 0.038, 0.02), wear=0.0, dirt=0.0, paint=1.0)
        self.roof = bs.lib("bitumen", "Wp_roof")
        self.pave = bs.lib("beton", "Wp_pave", color=(0.55, 0.55, 0.53), dirt=0.5, wear=0.4)
        self.gold = s("Wp_gold", (0.83, 0.58, 0.22), 0.28, metallic=1.0)
        self.steel = s("Wp_steel", (0.62, 0.63, 0.64), 0.28, metallic=1.0)
        self.black = s("Wp_black", (0.025, 0.026, 0.028), 0.45)
        self.white = s("Wp_white", (0.72, 0.71, 0.68), 0.35)
        self.cream = s("Wp_cream", (0.66, 0.58, 0.44), 0.75)
        self.ceil = s("Wp_ceiling", (0.05, 0.05, 0.052), 0.85)
        self.green = s("Wp_green", (0.028, 0.085, 0.068), 0.55)
        self.navy = s("Wp_navy", (0.025, 0.045, 0.09), 0.6)
        self.red = s("Wp_red", (0.50, 0.03, 0.025), 0.45)
        self.leather = s("Wp_leather", (0.21, 0.07, 0.035), 0.42)
        self.curtain = s("Wp_curtain", (0.30, 0.035, 0.04), 0.9)
        self.linen = s("Wp_linen", (0.58, 0.54, 0.46), 0.95)
        self.chalk = s("Wp_chalk", (0.022, 0.026, 0.025), 0.9)
        self.joint = s("Wp_joint", (0.20, 0.195, 0.19), 0.8)
        self.fl_a = s("Wp_floor_a", (0.56, 0.54, 0.49), 0.22)
        self.fl_b = s("Wp_floor_b", (0.03, 0.031, 0.033), 0.20)
        self.fl_c = s("Wp_floor_c", (0.30, 0.29, 0.27), 0.30)
        self.tile = s("Wp_tile", (0.70, 0.68, 0.62), 0.12)
        self.mirror = s("Wp_mirror", (0.86, 0.87, 0.88), 0.03, metallic=1.0)
        self.lamp = self.glow("Wp_lamp", (1.0, 0.80, 0.55), 28.0, 2500.0)
        self.neon = self.glow("Wp_neon", (1.0, 0.86, 0.66) if c["name"] != "NOORDER" else (0.90, 0.95, 1.0), 14.0, 900.0)
        self.menu = self.glow("Wp_menu", (1.0, 0.90, 0.72), 2.2, 160.0)
        self.cloth = [s(f"Wp_cloth{i}", rgb, 0.92) for i, rgb in enumerate(((0.62, 0.59, 0.52), (0.035, 0.04, 0.06), (0.24, 0.045, 0.04), (0.10, 0.14, 0.09), (0.33, 0.20, 0.10), (0.16, 0.19, 0.24)))]
        self.bottle = [s(f"Wp_bottle{i}", rgb, 0.12) for i, rgb in enumerate(((0.22, 0.07, 0.015), (0.02, 0.09, 0.05), (0.55, 0.52, 0.45), (0.03, 0.05, 0.13)))]

    def glow(self, name, rgb, strength, cd):
        """cd: the brightness in Unreal (cd/m2, export_ue.material_info)."""
        m = bs.simple(name, (0.9, 0.9, 0.9), 0.4)
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = (*rgb, 1.0), strength
        m["ue_glow"] = cd
        return m


def ball(b, mat, p, r, sz=1.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("Ball")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(b.name("Ball"), me)
    o.location, o.scale = p, (1.0, 1.0, sz)
    b.coll.objects.link(o)
    b.objs.append(o)


def flask(b, mat, cap, x, y, z, r=0.03, h=0.16):
    """A bottle: body, shoulder, neck and cap."""
    tube(b, mat, (x, y, z), (x, y, z + h * 0.68), r, 18)
    ball(b, mat, (x, y, z + h * 0.68), r, 0.55)
    tube(b, mat, (x, y, z + h * 0.68), (x, y, z + h * 0.90), r * 0.38, 12)
    tube(b, cap, (x, y, z + h * 0.88), (x, y, z + h), r * 0.45, 12)


def folded(b, m, x, y, z, n, rng, w=0.27, d=0.33):
    """A pile of folded shirts: soft-edged layers, each with its fold and collar side."""
    for k in range(n):
        mt = m.cloth[rng.randrange(6)] if rng.random() < 0.35 else m.cloth[(int(x * 7) + int(y * 5)) % 6]
        dx, dy = rng.uniform(-0.008, 0.008), rng.uniform(-0.008, 0.008)
        for j in range(2):
            o = bs.slab(b.name("Fold"), (x - w / 2 + dx, y - d / 2 + dy + 0.008 * j, z), (x + w / 2 + dx, y + d / 2 + dy, z + 0.015), mt, bevel=0.0065, coll=b.coll)
            b.objs.append(o)
            z += 0.0145
    return z


def pendant(b, m, x, y, z, lamps, coll, r=0.16, shade=None, watt=60.0, zc=HC):
    """A lamp on a cord: an open metal shade with a bulb, or (shade None) a warm glass globe."""
    tube(b, m.black, (x, y, z + r * 0.8), (x, y, zc), 0.004, 6)
    tube(b, m.gold, (x, y, z + r * 0.75), (x, y, z + r * 1.2), 0.022, 12)
    if shade is None:
        ball(b, m.lamp, (x, y, z), r)
    else:
        bm = bmesh.new()
        prof = [(0.03, 0.75), (0.30, 0.62), (0.72, 0.28), (1.0, -0.25), (0.97, -0.25), (0.69, 0.25), (0.28, 0.58), (0.03, 0.71)]
        rings = [[bm.verts.new((x + r * u * math.cos(a), y + r * u * math.sin(a), z + r * v)) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)] for u, v in prof]
        for p, q in zip(rings, rings[1:]):
            for i in range(28):
                bm.faces.new((p[i], p[(i + 1) % 28], q[(i + 1) % 28], q[i])).smooth = True
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        b.objs.append(bs.mesh_obj(b.name("Shade"), bm, shade, coll))
        ball(b, m.lamp, (x, y, z + r * 0.12), r * 0.32)
    d = bpy.data.lights.new("L_pend", "POINT")
    d.energy, d.color, d.shadow_soft_size = watt, (1.0, 0.80, 0.56), 0.08
    o = bpy.data.objects.new("L_pend", d)
    o.location = (x, y, z - r * 1.15)
    coll.objects.link(o)
    lamps.append((float(x), float(y), z - r * 1.3))


def spot(b, m, p, t, coll, watt=90.0, deg=50):
    p = Vector(p)
    v = (Vector(t) - p).normalized()
    tube(b, m.black, p - v * 0.07, p + v * 0.09, 0.04, 18)
    tube(b, m.lamp, p + v * 0.088, p + v * 0.092, 0.032, 18)
    d = bpy.data.lights.new("L_spot", "SPOT")
    d.energy, d.spot_size, d.spot_blend, d.shadow_soft_size, d.color = watt, math.radians(deg), 0.6, 0.03, (1.0, 0.88, 0.72)
    o = bpy.data.objects.new("L_spot", d)
    o.location, o.rotation_euler = p + v * 0.10, v.to_track_quat("-Z", "Y").to_euler()
    coll.objects.link(o)


def stool(b, m, x, y, z=FLOOR, h=0.76, seat=None):
    """A bar stool: round upholstered seat, four splayed legs, a foot ring."""
    tube(b, seat or m.leather, (x, y, z + h - 0.06), (x, y, z + h), 0.17, 28)
    ball(b, seat or m.leather, (x, y, z + h), 0.165, 0.18)
    for a in range(4):
        c, s = math.cos(a * math.pi / 2 + 0.785), math.sin(a * math.pi / 2 + 0.785)
        tube(b, m.black, (x + 0.12 * c, y + 0.12 * s, z + h - 0.05), (x + 0.21 * c, y + 0.21 * s, z), 0.011, 8)
        c2, s2 = math.cos((a + 1) * math.pi / 2 + 0.785), math.sin((a + 1) * math.pi / 2 + 0.785)
        tube(b, m.black, (x + 0.185 * c, y + 0.185 * s, z + 0.24), (x + 0.185 * c2, y + 0.185 * s2, z + 0.24), 0.008, 8)


def board(b, m, f, uc, z0, w, h, rows, title=None, face=0.03, size=0.10):
    """A chalk board on a wall face f with lines (left text, right text)."""
    p, d = f.p(uc, 0.0, 0.0), f.d
    n = Vector((d.y, -d.x, 0.0))
    for a, o, mt in ((0.0, 0.0, m.oak), (0.035, 0.004, m.chalk)):
        q0, q1 = p - d * (w / 2 - a), p + d * (w / 2 - a) + n * (face + o)
        lo, hi = [min(q0[i], q1[i]) for i in range(2)], [max(q0[i], q1[i]) for i in range(2)]
        b.box("Board", (*lo, z0 + a), (*hi, z0 + h - a), mt)
    g = politie.F(*(p + n * (face + 0.004))[:2], d.x, d.y)
    z = z0 + h - 0.09 - size * 1.35
    if title:
        politie.letters(b, m, g, 0.0, z, 0.0, title, size * 1.45, m.gold, 1.1, 0.002)
        z -= size * 1.75
    for lt, rt in rows:
        politie.letters(b, m, g, -w * 0.12, z, 0.0, lt, size, m.cream, 1.0, 0.0015)
        politie.letters(b, m, g, w * 0.36, z, 0.0, rt, size, m.gold, 1.0, 0.0015)
        z -= size * 1.5


def shell(b, m, c, coll, rng):
    """Brick house: the front with sash windows and a cornice, blind side walls with a few windows at the back, a flat roof."""
    W, D, H = c["W"], c["D"], c["H"]
    floors = round((H - 3.9) / 2.95)
    fh = (H - 3.9) / floors
    ww = 1.15
    pier = (W - c["bays"] * ww) / (c["bays"] + 1)
    wins = [(pier + i * (ww + pier), 3.9 + k * fh + 0.72, pier + i * (ww + pier) + ww, 3.9 + (k + 1) * fh - 0.45) for k in range(floors) for i in range(c["bays"])]
    cut = [(0.42, -0.2, W - 0.42, 3.42)] + wins
    b.objs.append(gevel.outline_wall("Wp_facade", [(0, 0), (W, 0), (W, H), (0, H)], m.brick, coll, 0.0, 0.0, T, cut))
    s = dict(bars="2x2" if "2x2" in gevel.BARS else sorted(gevel.BARS)[0])
    for i, w in enumerate(wins):
        b.objs += gevel.sash_window(f"Wp_w{i}", 0.0, *w, s, m.window, m.g, coll, rng, 0)
        b.box("Strek", (w[0] - 0.12, -0.012, w[3]), (w[2] + 0.12, 0.02, w[3] + 0.22), m.cream)
    b.objs += gevel.cornice("Wp_cornice", 0.0, W, H - 0.30, m.window, coll, 0)
    for lo, hi in (((0, T, 0), (T, D, H)), ((W - T, T, 0), (W, D, H)), ((T, D - T, 0), (W - T, D, H))):
        b.box("Wall", lo, hi, m.brick)
    b.box("Roof", (T, T, H - 0.35), (W - T, D - T, H - 0.25), m.roof)
    for lo, hi in (((0, 0.05, H), (T, D, H + 0.06)), ((W - T, 0.05, H), (W, D, H + 0.06)), ((0, D - T, H), (W, D, H + 0.06))):
        b.box("Coping", lo, hi, m.g["stone"])
    b.box("Chimney", (W - 1.3, D - 2.2, H - 0.3), (W - 0.6, D - 1.4, H + 1.1), m.brick)
    b.box("Chimney_cap", (W - 1.36, D - 2.26, H + 1.1), (W - 0.54, D - 1.34, H + 1.2), m.g["stone"])
    b.box("Slab", (0, 0, -0.15), (W, D, 0.0), m.pave)
    b.box("Storey", (T, T, HC + 0.12), (W - T, D - T, 3.88), m.ceil)
    b.box("Partition", (T, c["IN"], 0.0), (W - T, c["IN"] + 0.12, HC + 0.12), m.cream)


def front(b, m, c, coll):
    """The shop front: panelled wood, large panes with top lights, an open door, fascia with lit letters, two lamps."""
    W, (d0, d1) = c["W"], c["door"]
    x0, x1 = 0.42, W - 0.42
    b.box("Pui_top", (x0, 0.02, 3.30), (x1, 0.24, 3.42), m.wood)
    b.box("Pui_trans", (x0, 0.06, 2.58), (x1, 0.22, 2.66), m.wood)
    for u0, u1, door in ((x0, d0, False), (d0, d1, True), (d1, x1, False)):
        n = max(1, round((u1 - u0) / (1.5 if W < 10 else 2.0)))
        for i in range(n + 1):
            x = u0 + (u1 - u0) * i / n
            b.box("Pui_mul", (x - 0.04, 0.04, 0.0), (x + 0.04, 0.24, 3.30), m.wood)
        b.box("Pane_top", (u0, 0.135, 2.66), (u1, 0.145, 3.30), m.clear)
        if door:
            continue
        b.box("Pui_riser", (u0, 0.05, 0.0), (u1, 0.23, 0.50), m.wood)
        for i in range(n):
            a, e = u0 + (u1 - u0) * i / n + 0.12, u0 + (u1 - u0) * (i + 1) / n - 0.12
            if e - a > 0.15:
                b.box("Pui_panel", (a, 0.032, 0.10), (e, 0.05, 0.42), m.wood)
        b.box("Pui_sill", (u0, 0.0, 0.50), (u1, 0.26, 0.55), m.wood)
        b.box("Pane", (u0, 0.135, 0.55), (u1, 0.145, 2.58), m.clear)
    for lo in ((x0 - 0.14), (x1 - 0.06)):
        b.box("Pilaster", (lo, -0.05, 0.0), (lo + 0.20, 0.04, 3.42), m.wood)
        b.box("Pilaster_foot", (lo - 0.02, -0.07, 0.0), (lo + 0.22, 0.04, 0.35), m.wood)
    b.box("Fascia", (0.2, -0.10, 3.42), (W - 0.2, 0.02, 4.10), m.wood)
    b.box("Fascia_lijst", (0.12, -0.20, 4.10), (W - 0.12, 0.02, 4.17), m.wood)
    b.box("Fascia_lijst", (0.16, -0.14, 3.40), (W - 0.16, 0.02, 3.45), m.gold)
    f = politie.F(0.0, 0.0, 1.0, 0.0)
    politie.letters(b, m, f, W / 2, 3.58, -0.10, c["name"], c["size"], m.neon, 1.12, 0.03)
    # the door stands open, inwards
    for lo, hi, mt in (((d0 + 0.05, 0.24, 0.03), (d0 + 0.10, 0.24 + (d1 - d0) * 0.85, 0.42), m.wood), ((d0 + 0.05, 0.24, 2.40), (d0 + 0.10, 0.24 + (d1 - d0) * 0.85, 2.54), m.wood),
                       ((d0 + 0.05, 0.24, 0.42), (d0 + 0.10, 0.36, 2.40), m.wood), ((d0 + 0.05, 0.12 + (d1 - d0) * 0.85, 0.42), (d0 + 0.10, 0.24 + (d1 - d0) * 0.85, 2.40), m.wood),
                       ((d0 + 0.07, 0.36, 0.42), (d0 + 0.08, 0.12 + (d1 - d0) * 0.85, 2.40), m.clear)):
        b.box("Door", lo, hi, mt)
    tube(b, m.gold, (d0 + 0.14, 0.16 + (d1 - d0) * 0.85, 0.85), (d0 + 0.14, 0.16 + (d1 - d0) * 0.85, 1.45), 0.014, 12)
    b.box("Sill", (d0, 0.0, 0.0), (d1, 0.30, 0.025), m.g["blue"])
    b.box("Mat", (d0 + 0.1, 0.45, FLOOR), (d1 - 0.1, 1.35, 0.03), m.black)
    for x in (0.55, W - 0.55):
        tube(b, m.black, (x, 0.0, 3.05), (x, -0.22, 3.05), 0.012, 8)
        ball(b, m.lamp, (x, -0.24, 2.94), 0.075)
        tube(b, m.black, (x, -0.24, 2.99), (x, -0.24, 3.07), 0.05, 16)


def floor(b, m, c, kind):
    W, IN = c["W"], c["IN"]
    base = dict(checker=m.fl_a, tile=m.fl_c, wood=m.oak)[kind]
    b.box("Floor", (T, T, 0.0), (W - T, IN, FLOOR), base)
    if kind == "wood":
        for i, x in enumerate(np.arange(T + 0.14, W - T, 0.14)):
            b.box("Plank", (x - 0.0015, T, FLOOR), (x + 0.0015, IN, FLOOR + 0.0004), m.dark)
        return
    q = 0.40 if kind == "checker" else 0.60
    if kind == "checker":
        for i in range(int((W - 2 * T) / q) + 1):
            for j in range(int((IN - T) / q) + 1):
                if (i + j) % 2:
                    b.box("Tile", (T + i * q, T + j * q, FLOOR), (min(T + (i + 1) * q, W - T), min(T + (j + 1) * q, IN), FLOOR + 0.0004), m.fl_b)
    for x in np.arange(T + q, W - T, q):
        b.box("Joint", (x - 0.0015, T, FLOOR), (x + 0.0015, IN, FLOOR + 0.0006), m.joint)
    for y in np.arange(T + q, IN, q):
        b.box("Joint", (T, y - 0.0015, FLOOR), (W - T, y + 0.0015, FLOOR + 0.0006), m.joint)


def walls(b, m, c, upper, lower, h=1.15, slats=True):
    """Panelling to h with a rail, paint or brick above, a skirting; on the three inner walls."""
    W, IN = c["W"], c["IN"]
    for lo, hi, ax in (((T, T), (T + 0.02, IN), 1), ((W - T - 0.02, T), (W - T, IN), 1), ((T, IN - 0.02), (W - T, IN), 0)):
        b.box("In_low", (*lo, 0.0), (*hi, h), lower)
        b.box("In_up", (*lo, h), (*hi, HC + 0.12), upper)
        s = 1 if lo[0] < 1 and ax == 1 else -1
        a = (hi[0], T) if s > 0 else ((lo[0], T) if ax == 1 else (T, lo[1]))
        n = Vector((s, 0)) if ax == 1 else Vector((0, -1))
        e = Vector((0, 1)) if ax == 1 else Vector((1, 0))
        ln = (IN - T) if ax == 1 else (W - 2 * T)

        def bar(name, u0, u1, z0, z1, d, mt):
            p, q = Vector(a) + e * u0, Vector(a) + e * u1 + n * d
            b.box(name, (min(p.x, q.x), min(p.y, q.y), z0), (max(p.x, q.x), max(p.y, q.y), z1), mt)
        bar("Skirting", 0, ln, 0.0, 0.12, 0.018, m.black)
        bar("Rail", 0, ln, h - 0.03, h + 0.03, 0.035, lower)
        if slats:
            k = max(1, round(ln / 0.62))
            for i in range(k):
                u0, u1 = ln * i / k + 0.07, ln * (i + 1) / k - 0.07
                for z0, z1, q0, q1 in ((0.20, 0.235, u0, u1), (h - 0.135, h - 0.10, u0, u1), (0.20, h - 0.10, u0, u0 + 0.035), (0.20, h - 0.10, u1 - 0.035, u1)):
                    bar("Panel", q0, q1, z0, z1, 0.012, lower)


def ceiling(b, m, c, beams=True):
    W, IN = c["W"], c["IN"]
    b.box("Ceil", (T, T, HC + 0.10), (W - T, IN, HC + 0.12), m.ceil)
    if beams:
        for y in np.arange(1.1, IN - 0.2, 1.15):
            b.box("Beam", (T, y - 0.07, HC - 0.10), (W - T, y + 0.07, HC + 0.10), m.dark)


def desk(b, m, pr, x0, x1, y0, y1, top=None, h=1.05):
    b.box("Desk", (x0, y0, FLOOR), (x1, y1, h - 0.05), m.dark)
    for x in np.arange(x0, x1 - 0.05, 0.085):
        b.box("Desk_slat", (x, y0 - 0.018, 0.12), (x + 0.06, y0, h - 0.07), m.oak)
    b.box("Desk_top", (x0 - 0.05, y0 - 0.06, h - 0.05), (x1 + 0.05, y1 + 0.03, h), top or m.oak)
    pr.put("kassa_pos", x0 + 0.42, (y0 + y1) / 2, h, 0.0, 0.36)


def backdoor(b, m, x, y):
    b.box("Bd", (x - 0.45, y - 0.05, FLOOR), (x + 0.45, y, 2.10), m.dark)
    for lo, hi in (((x - 0.52, y - 0.06, 0.02), (x - 0.45, y, 2.17)), ((x + 0.45, y - 0.06, 0.02), (x + 0.52, y, 2.17)), ((x - 0.52, y - 0.06, 2.10), (x + 0.52, y, 2.17))):
        b.box("Bd_frame", lo, hi, m.oak)
    ball(b, m.gold, (x + 0.36, y - 0.085, 1.02), 0.028)


def coats(b, m, pr, xw, y, s):
    """A wooden rail with brass hooks and three coats on a side wall (s = +1: the left wall)."""
    b.box("Co", (min(xw, xw + s * 0.045), y - 0.75, 1.74), (max(xw, xw + s * 0.045), y + 0.75, 1.86), m.oak)
    for i, (n, h) in enumerate((("jas_wol", 0.98), (None, 0), ("jas_leer", 0.68), ("jas_puffer", 0.72))):
        yy = y - 0.56 + 0.37 * i
        tube(b, m.gold, (xw + s * 0.04, yy, 1.80), (xw + s * 0.12, yy, 1.82), 0.008, 8)
        ball(b, m.gold, (xw + s * 0.125, yy, 1.825), 0.013)
        if n:
            pr.put(n, xw + s * 0.20, yy, 1.78 - h, 90.0 * s, h)


def rug(b, m, x0, y0, x1, y1, mat, edge):
    b.box("Rug", (x0, y0, FLOOR), (x1, y1, FLOOR + 0.010), mat)
    for k in (0.08, 0.16):
        for lo, hi in (((x0 + k, y0 + k), (x1 - k, y0 + k + 0.02)), ((x0 + k, y1 - k - 0.02), (x1 - k, y1 - k)), ((x0 + k, y0 + k), (x0 + k + 0.02, y1 - k)), ((x1 - k - 0.02, y0 + k), (x1 - k, y1 - k))):
            b.box("Rug_edge", (*lo, FLOOR + 0.010), (*hi, FLOOR + 0.0106), edge)


def kapper(b, m, pr, c, coll, rng, lamps):
    W, IN = c["W"], c["IN"]
    floor(b, m, c, "checker")
    walls(b, m, c, m.brick, m.green)
    ceiling(b, m, c)
    for i, y in enumerate((1.75, 3.45, 5.15, 6.85)):              # four places along the left wall
        pr.put("ornate_mirror_01", T + 0.09, y, 1.10, 90.0, 1.25)
        b.box("St_top", (T + 0.02, y - 0.62, 0.86), (T + 0.42, y + 0.62, 0.90), m.oak)
        b.box("St_box", (T + 0.02, y - 0.60, 0.62), (T + 0.38, y + 0.60, 0.86), m.dark)
        for u in (-0.30, 0.30):
            b.box("St_drawer", (T + 0.38, y + u - 0.27, 0.645), (T + 0.395, y + u + 0.27, 0.84), m.oak)
            ball(b, m.gold, (T + 0.405, y + u, 0.745), 0.014)
        for s in (-1, 1):                                          # a glass globe on both sides of the mirror
            yb = y + s * 0.70
            tube(b, m.gold, (T + 0.02, yb, 1.75), (T + 0.13, yb, 1.75), 0.012, 10)
            ball(b, m.lamp, (T + 0.15, yb, 1.80), 0.065)
        for k in range(6):
            yy = y - 0.52 + k * 0.075 + (0.5 if k > 2 else 0.0)
            flask(b, m.bottle[(k + i) % 4], m.black if k % 2 else m.gold, T + 0.13 + 0.05 * (k % 2), yy, 0.90, 0.025 + 0.004 * (k % 3), 0.15 + 0.03 * ((k + i) % 3))
        tube(b, m.bottle[3], (T + 0.30, y + 0.10, 0.90), (T + 0.30, y + 0.10, 1.04), 0.035, 18)      # combs in a jar
        for k in range(4):
            tube(b, m.black, (T + 0.29 + 0.008 * k, y + 0.09 + 0.008 * k, 0.95), (T + 0.27 + 0.02 * k, y + 0.06 + 0.03 * k, 1.14), 0.0035, 6)
        folded(b, m, T + 0.25, y - 0.10, 0.90, 3, rng, 0.16, 0.20)
        pr.put("BarberShopChair_01", 1.62, y, FLOOR, 90.0)
        spot(b, m, (1.1, y, HC - 0.05), (1.5, y, 1.0), coll, 60.0, 60)
    # waiting: a leather bench, armchair, magazines, coats on the rack, pictures
    pr.put("leren_bank", W - T - 0.45, 3.2, FLOOR, -90.0, 0.62)
    pr.put("ArmChair_01", W - T - 0.55, 5.2, FLOOR, -75.0)
    pr.put("modern_coffee_table_01", W - T - 1.45, 3.4, FLOOR, 0.0)
    pr.put("tijdschriften", W - T - 1.55, 3.3, FLOOR + 0.39, 20.0, 0.10)
    coats(b, m, pr, W - T - 0.02, 6.6, -1)
    pr.put("monstera", W - T - 0.5, 1.75, FLOOR, 40.0, 1.55)
    right = politie.F(W - T - 0.02, 0.0, 0.0, -1.0)
    board(b, m, right, -3.3, 1.55, 1.55, 1.45, (("Knippen", "24"), ("Baard", "16"), ("Scheren", "19"), ("Knippen + baard", "36")), "PRIJZEN", size=0.115)
    rug(b, m, 5.0, 2.2, 7.4, 4.6, m.curtain, m.gold)
    board(b, m, right, -5.35, 1.65, 1.15, 1.20, (("ma - vr", "9 - 18"), ("zaterdag", "9 - 17"), ("zondag", "dicht")), "OPEN", size=0.10)
    # counter and shelves with products at the back
    desk(b, m, pr, 4.7, 6.9, 7.55, 8.10)
    pr.put("potted_plant_01", 6.7, 7.85, 1.05, 10.0, 0.34)
    for z in (1.35, 1.72, 2.09):
        b.box("Pr_shelf", (4.4, IN - 0.27, z - 0.03), (W - T - 0.1, IN - 0.02, z), m.oak)
        for k in range(24):
            flask(b, m.bottle[(k // 4 + int(z * 7)) % 4], m.gold if (k // 4) % 2 else m.black, 4.52 + k * 0.128, IN - 0.14, z, 0.030, 0.14 + 0.035 * ((k // 4) % 3))
    back = politie.F(0.0, IN - 0.02, 1.0, 0.0)
    politie.letters(b, m, back, 6.0, 2.55, -0.03, "DE SCHAAR", 0.42, m.neon, 1.1, 0.02)
    backdoor(b, m, 1.6, IN - 0.02)
    pr.put("wall_clock", 2.95, IN - 0.05, 2.0, 0.0)
    for x, y in ((3.9, 1.8), (3.9, 4.2), (3.9, 6.6), (6.2, 7.6)):
        pendant(b, m, x, y, 2.55, lamps, coll, 0.15)
    # the barber pole outside
    x, y = 5.62, -0.16
    tube(b, m.steel, (x, y, 1.35), (x, y, 1.47), 0.085, 24)
    tube(b, m.steel, (x, y, 2.12), (x, y, 2.24), 0.085, 24)
    tube(b, m.white, (x, y, 1.47), (x, y, 2.12), 0.062, 28)
    for k, mt in enumerate((m.red, m.navy)):                      # stripes: twisted bands just off the white cylinder
        bm = bmesh.new()
        prev = None
        for i in range(61):
            a = i / 60 * 2 * math.pi * 1.6 + k * math.pi
            z = 1.47 + 0.65 * i / 60
            row = [bm.verts.new((x + 0.0635 * math.cos(a + da), y + 0.0635 * math.sin(a + da), z)) for da in np.linspace(0, 0.75, 6)]
            if prev:
                for p in range(5):
                    bm.faces.new((prev[p], prev[p + 1], row[p + 1], row[p])).smooth = True
            prev = row
        b.objs.append(bs.mesh_obj(b.name("Stripe"), bm, mt, coll))
    ball(b, m.lamp, (x, y, 2.31), 0.075)
    tube(b, m.steel, (x, y, 1.41), (x, 0.05, 1.41), 0.014, 10)
    tube(b, m.steel, (x, y, 2.18), (x, 0.05, 2.18), 0.014, 10)
    return dict(kassier=(5.6, 8.65), klant=(5.6, 6.95), kassa=(5.1, 7.8, 1.1), naam=["De Schaar barber shop", "kapper De Schaar"], lichaam="Youssef", dienst="hair",
                cams={"straat": ((2.0, -7.0, 1.7), (4.2, 1.0, 2.6), 20), "binnen": ((5.6, 1.55, 1.65), (2.4, 8.0, 1.25), 17),
                      "stoelen": ((4.6, 6.9, 1.5), (0.9, 2.4, 1.15), 22), "wachten": ((2.7, 8.4, 1.65), (7.2, 2.6, 1.2), 20)})


def rail(b, m, pr, x0, y0, x1, y1, z, names, rng, h, step=0.115):
    """A steel clothes rail full of jackets on hangers. Jackets hang side by side, square to the rail."""
    p, q = Vector((x0, y0, z)), Vector((x1, y1, z))
    d = (q - p).normalized()
    tube(b, m.black, p, q, 0.014, 12)
    yaw = math.degrees(math.atan2(d.y, d.x)) + 90.0
    n = int((q - p).length / step)
    for i in range(n):
        c = p + d * step * (i + 0.5)
        nm = names[(i // 5) % len(names)]
        hh = h[nm]
        s = d.cross(Vector((0, 0, 1)))
        tube(b, m.steel, c + Vector((0, 0, 0.014)), c - Vector((0, 0, 0.07)), 0.0025, 6)
        for sg in (-1, 1):
            tube(b, m.oak, c - Vector((0, 0, 0.07)), c + s * sg * 0.20 - Vector((0, 0, 0.125)), 0.007, 8)
        pr.put(nm, c.x, c.y, z - 0.085 - hh, yaw + rng.uniform(-6, 6), hh)


def kleding(b, m, pr, c, coll, rng, lamps):
    W, IN = c["W"], c["IN"]
    h = dict(jas_leer=0.68, jas_puffer=0.72, jas_rood=0.70, jas_suede=0.74, jas_wol=0.98, tshirt=0.70)
    floor(b, m, c, "wood")
    walls(b, m, c, m.green, m.oak, 0.95, False)
    ceiling(b, m, c, False)
    rug(b, m, 5.7, 4.6, 8.3, 7.8, m.navy, m.linen)
    for x in np.arange(1.4, W - 1, 1.6):                          # black steel ceiling rails
        b.box("Track", (x - 0.02, 0.8, HC - 0.02), (x + 0.02, IN - 0.4, HC + 0.03), m.black)
    # wall bays: oak back, black steel frame, shelf with folded piles on top, a full rail below, facing jackets between
    left, right = politie.F(T + 0.05, 0.0, 0.0, 1.0), politie.F(W - T - 0.05, 0.0, 0.0, -1.0)
    sets = (("jas_leer", "jas_suede"), ("jas_puffer", "jas_rood"), ("jas_wol", "jas_suede"), ("jas_rood", "jas_puffer"))
    for side in (0, 1):
        s = 1 if side == 0 else -1
        xw = T + 0.02 if side == 0 else W - T - 0.02
        for k in range(4):
            y0, y1 = 1.5 + k * 2.55, 3.8 + k * 2.55
            for z in np.arange(0.1, 2.75, 0.14):
                b.box("Bay_slat", (min(xw, xw + s * 0.03), y0, z), (max(xw, xw + s * 0.03), y1, z + 0.115), m.oak)
            for y in (y0, y1):
                b.box("Bay_post", (min(xw, xw + s * 0.60), y - 0.02, FLOOR), (max(xw, xw + s * 0.60), y + 0.02, 0.06), m.black)
                b.box("Bay_post", (min(xw + s * 0.56, xw + s * 0.60), y - 0.02, FLOOR), (max(xw + s * 0.56, xw + s * 0.60), y + 0.02, 2.36), m.black)
                b.box("Bay_post", (min(xw, xw + s * 0.60), y - 0.02, 2.32), (max(xw, xw + s * 0.60), y + 0.02, 2.36), m.black)
            for z in (0.30, 2.05):
                b.box("Bay_shelf", (min(xw, xw + s * 0.52), y0, z - 0.03), (max(xw, xw + s * 0.52), y1, z), m.oak)
            for j in range(6):
                folded(b, m, xw + s * 0.27, y0 + 0.22 + j * 0.37, 2.05, 3 + (j + k) % 3, rng)
                if k % 2:
                    folded(b, m, xw + s * 0.27, y0 + 0.22 + j * 0.37, 0.30, 4 + j % 2, rng)
            rail(b, m, pr, xw + s * 0.30, y0 + 0.05, xw + s * 0.30, y1 - 0.05, 1.90, sets[(k + 2 * side) % 4], rng, h)
            b.box("Bay_led", (min(xw + s * 0.40, xw + s * 0.43), y0 + 0.05, 2.005), (max(xw + s * 0.40, xw + s * 0.43), y1 - 0.05, 2.018), m.lamp)
            spot(b, m, (xw + s * 2.0, (y0 + y1) / 2, HC - 0.06), (xw + s * 0.4, (y0 + y1) / 2, 1.3), coll, 130.0, 70)
        f = left if side == 0 else right
        for t, y in ((("HEREN", 4.0), ("DAMES", 9.2)) if side == 0 else (("JASSEN", 4.0), ("BASICS", 9.2))):
            politie.letters(b, m, f, s * y, 2.86, 0.0, t, 0.36, m.neon, 1.1, 0.02)
    # tables with folded shirts, low rails in the middle
    for x, y in ((4.3, 3.2), (9.7, 3.2), (4.3, 9.0), (9.7, 9.0)):
        for z, a, e in ((0.78, 0.80, 0.55), (0.34, 0.74, 0.48)):
            b.box("Tb", (x - a, y - e, z - 0.04), (x + a, y + e, z), m.oak)
        for u in (-0.74, 0.70):
            for v in (-0.50, 0.46):
                b.box("Tb_leg", (x + u, y + v, FLOOR), (x + u + 0.04, y + v + 0.04, 0.74), m.black)
        for i in range(4):
            for j in range(2):
                folded(b, m, x - 0.57 + i * 0.38, y - 0.25 + j * 0.50, 0.78, 3 + (i * 2 + j) % 4, rng)
                folded(b, m, x - 0.52 + i * 0.35, y - 0.22 + j * 0.44, 0.34, 4, rng)
        pendant(b, m, x, y, 2.45, lamps, coll, 0.24, m.black, 90.0)
    for x in (4.3, 9.7):
        for y in (5.5, 6.8):
            for u in (-0.95, 0.95):
                b.box("Rk", (x + u - 0.015, y - 0.015, FLOOR), (x + u + 0.015, y + 0.015, 1.42), m.black)
                b.box("Rk", (x + u - 0.015, y - 0.28, FLOOR), (x + u + 0.015, y + 0.28, 0.05), m.black)
            rail(b, m, pr, x - 0.95, y, x + 0.95, y, 1.42, (("jas_wol", "jas_leer") if y < 6 else ("jas_puffer", "jas_suede", "jas_rood")), rng, h)
    # window display: jackets on torsos of steel wire, bags and plants on oak blocks
    for i, x in enumerate((1.5, 3.1, 4.7, 9.3, 10.9, 12.5)):
        z = 0.30 if i % 2 else 0.14
        b.box("Vd_block", (x - 0.42, 0.45, FLOOR), (x + 0.42, 1.20, z), m.oak)
        tube(b, m.black, (x, 0.82, z), (x, 0.82, z + 1.42), 0.014, 12)
        tube(b, m.black, (x, 0.82, z), (x, 0.82, z + 0.015), 0.16, 28)
        nm = ("jas_leer", "jas_wol", "jas_puffer", "jas_suede", "jas_rood", "jas_wol")[i]
        pr.put(nm, x, 0.82, z + 1.45 - h[nm], 0.0, h[nm])
        spot(b, m, (x, 1.9, HC - 0.06), (x, 0.7, 1.2), coll, 80.0, 45)
        lamps.append((x, 1.6, 2.7)) if i % 2 else None
    pr.put("monstera", 5.75, 1.5, FLOOR, 0.0, 1.5)
    pr.put("monstera", 8.25, 1.5, FLOOR, 140.0, 1.6)
    # counter, fitting rooms with curtains, a mirror and a bench
    desk(b, m, pr, 5.6, 8.4, 10.9, 11.5)
    back = politie.F(0.0, IN - 0.02, 1.0, 0.0)
    for z in np.arange(0.1, 2.45, 0.14):
        b.box("Cb", (5.2, IN - 0.05, z), (8.8, IN - 0.02, z + 0.115), m.oak)
    politie.letters(b, m, back, 7.0, 1.85, -0.03, "NOORDER", 0.52, m.neon, 1.15, 0.03)
    pr.put("tas", 7.9, 11.2, 1.05, 150.0, 0.24)
    for i, x in enumerate((1.05, 2.35, 3.65, 9.35, 10.65, 11.95)):
        b.box("Fit_side", (x, IN - 1.35, FLOOR), (x + 0.05, IN - 0.02, 2.25), m.oak)
        b.box("Fit_side", (x + 1.25, IN - 1.35, FLOOR), (x + 1.30, IN - 0.02, 2.25), m.oak)
        tube(b, m.black, (x, IN - 1.30, 2.20), (x + 1.30, IN - 1.30, 2.20), 0.014, 10)
        w = 0.42 if i % 3 == 1 else 1.12
        bm = bmesh.new()
        prev = None
        for k in range(97):
            t = k / 96
            xx, yy = x + 0.09 + w * t, IN - 1.30 + 0.045 * math.sin(t * w * 52)
            col = [bm.verts.new((xx, yy * 1.0 + 0.006 * math.sin(q * 2 + k * 0.2), zz)) for q, zz in enumerate(np.linspace(0.10, 2.18, 9))]
            if prev:
                for q in range(8):
                    bm.faces.new((prev[q], col[q], col[q + 1], prev[q + 1])).smooth = True
            prev = col
        cu = bs.mesh_obj(b.name("Curtain"), bm, m.linen, coll)
        cu.modifiers.new("Dik", "SOLIDIFY").thickness = 0.006
        b.objs.append(cu)
        b.box("Fit_mirror", (x + 0.35, IN - 0.035, 0.35), (x + 0.95, IN - 0.022, 2.0), m.mirror)
        lamps.append((x + 0.65, IN - 1.0, 2.8)) if i % 3 == 1 else None
    for x in (4.98, 9.0):
        b.box("Pas_mirror_frame", (x - 0.02, IN - 1.40, 0.10), (x + 0.02, IN - 0.60, 2.15), m.black)
        b.box("Pas_mirror", (x - 0.025, IN - 1.36, 0.14), (x + 0.025, IN - 0.64, 2.11), m.mirror)
    pr.put("leren_bank", 7.0, 6.2, FLOOR, 0.0, 0.52)
    return dict(kassier=(7.0, 12.2), klant=(7.0, 10.3), kassa=(6.0, 11.2, 1.1), naam=["Noorder clothing store", "kledingwinkel Noorder"], lichaam="Lotte", dienst="clothes",
                cams={"straat": ((3.0, -9.5, 1.7), (7.4, 1.0, 3.2), 21), "binnen": ((7.0, 1.2, 1.7), (6.6, 11.0, 1.35), 18),
                      "wand": ((5.8, 3.0, 1.6), (0.8, 6.4, 1.35), 22), "kassa": ((9.6, 7.6, 1.65), (4.6, 12.8, 1.3), 21)})


def menu_boards(b, m, f, us, z0, w, h, pages):
    """Lit menu boards on a wall."""
    for uc, (title, rows) in zip(us, pages):
        p, d = f.p(uc, 0.0, 0.0), f.d
        n = Vector((d.y, -d.x, 0.0))
        for a, o, mt in ((0.0, 0.05, m.black), (0.02, 0.055, m.menu)):
            q0, q1 = p - d * (w / 2 - a), p + d * (w / 2 - a) + n * o
            b.box("Menu", (min(q0.x, q1.x), min(q0.y, q1.y), z0 + a), (max(q0.x, q1.x), max(q0.y, q1.y), z0 + h - a), mt)
        g = politie.F(*(p + n * 0.055)[:2], d.x, d.y)
        politie.letters(b, m, g, 0.0, z0 + h - 0.17, 0.0, title, 0.12, m.red, 1.05, 0.002)
        for i, (lt, rt) in enumerate(rows):
            politie.letters(b, m, g, -w * 0.13, z0 + h - 0.28 - i * 0.092, 0.0, lt, 0.068, m.black, 1.0, 0.0015)
            politie.letters(b, m, g, w * 0.37, z0 + h - 0.28 - i * 0.092, 0.0, rt, 0.068, m.red, 1.0, 0.0015)


def wall_tiles(b, m, x0, x1, y, z0, z1, mat, q=(0.20, 0.10), side=None):
    """Glazed tiles in running bond with real joints, on a back wall (or a side wall: side = +1 left, -1 right)."""
    if side is None:
        b.box("Wt", (x0, y - 0.012, z0), (x1, y, z1), mat)
    else:
        b.box("Wt", (min(y, y + side * 0.012), x0, z0), (max(y, y + side * 0.012), x1, z1), mat)
    for j, z in enumerate(np.arange(z0, z1, q[1])):
        for a, e, zz0, zz1 in [(x0, x1, z, z + 0.003)] + [(u, u + 0.003, z, min(z + q[1], z1)) for u in np.arange(x0 + (q[0] / 2 if j % 2 else 0.0), x1, q[0])]:
            if side is None:
                b.box("Wj", (a, y - 0.0126, zz0), (e, y - 0.012, zz1), m.joint)
            else:
                b.box("Wj", (min(y + side * 0.012, y + side * 0.0126), a, zz0), (max(y + side * 0.012, y + side * 0.0126), e, zz1), m.joint)


def card_row(b, m, xs, y, z, foods, texts):
    """Standing menu cards on a counter, one per dish; looking at one orders that dish (LabShop "eten")."""
    for x, t in zip(xs, texts):
        b.box("Card", (x - 0.095, y, z), (x + 0.095, y + 0.006, z + 0.13), m.chalk)
        b.box("Card_foot", (x - 0.095, y - 0.02, z), (x + 0.095, y + 0.03, z + 0.008), m.oak)
        politie.letters(b, m, politie.F(0.0, y, 1.0, 0.0), x, z + 0.055, 0.0, t, 0.030, m.gold, 1.0, 0.001)
    return [((x, y, z + 0.08), n) for x, n in zip(xs, foods)]


def snackbar(b, m, pr, c, coll, rng, lamps):
    W, IN = c["W"], c["IN"]
    floor(b, m, c, "checker")
    walls(b, m, c, m.cream, m.red, 1.0, False)
    ceiling(b, m, c, False)
    wall_tiles(b, m, T, W - T, IN - 0.045, 0.0, 2.35, m.tile)
    wall_tiles(b, m, 4.4, IN - 0.02, T + 0.045, 0.0, 2.35, m.tile, side=1)
    # the counter: steel, tiles in front, a heated glass case with snacks, the till
    y0, y1 = 4.75, 5.45
    b.box("Ct", (T, y0, FLOOR), (6.3, y1, 0.98), m.red)
    wall_tiles(b, m, T, 6.3, y0, 0.12, 0.92, m.tile)
    b.box("Ct_kick", (T, y0 - 0.02, FLOOR), (6.3, y0, 0.12), m.black)
    b.box("Ct_top", (T, y0 - 0.10, 0.98), (6.35, y1 + 0.02, 1.02), m.steel)
    b.box("Vt_base", (0.6, y0 + 0.02, 1.02), (3.9, y1 - 0.05, 1.10), m.steel)
    for z in (1.12, 1.36):
        b.box("Vt_shelf", (0.62, y0 + 0.08, z - 0.02), (3.88, y1 - 0.08, z), m.steel)
    for lo, hi in (((0.6, y0 + 0.02, 1.10), (3.9, y0 + 0.028, 1.62)), ((0.6, y0 + 0.02, 1.10), (0.608, y1 - 0.05, 1.62)), ((3.892, y0 + 0.02, 1.10), (3.9, y1 - 0.05, 1.62))):
        b.box("Vt_glass", lo, hi, m.clear)
    b.box("Vt_top", (0.58, y0, 1.62), (3.92, y1 - 0.05, 1.66), m.steel)
    b.box("Vt_led", (0.7, y0 + 0.05, 1.605), (3.8, y0 + 0.09, 1.618), m.lamp)
    crust, dark = bs.simple("Wp_crust", (0.42, 0.17, 0.035), 0.75, noise=0.5, scale=60.0), bs.simple("Wp_frik", (0.17, 0.05, 0.022), 0.6, noise=0.4, scale=50.0)
    for z in (1.12, 1.36):
        for k in range(8):                                         # trays of kroketten, frikandellen, kaassouffles
            x = 0.82 + k * 0.405
            b.box("Tray", (x - 0.18, y0 + 0.10, z), (x + 0.18, y1 - 0.12, z + 0.012), m.steel)
            for i in range(7 if k % 3 != 2 else 4):
                if k % 3 == 2:
                    b.objs.append(bs.slab(b.name("Souffle"), (x - 0.165 + i * 0.085, y0 + 0.14, z + 0.012), (x - 0.095 + i * 0.085, y0 + 0.30, z + 0.045), crust, bevel=0.012, coll=coll))
                    b.objs.append(bs.slab(b.name("Souffle"), (x - 0.165 + i * 0.085, y0 + 0.32, z + 0.012), (x - 0.095 + i * 0.085, y0 + 0.48, z + 0.045), crust, bevel=0.012, coll=coll))
                else:
                    r, mt = (0.021, crust) if k % 3 == 0 else (0.014, dark)
                    xx = x - 0.15 + i * 0.05
                    for a, e in ((0.14, 0.27), (0.33, 0.46)) if k % 3 == 0 else ((0.15, 0.47),):
                        tube(b, mt, (xx, y0 + a, z + 0.012 + r), (xx, y0 + e, z + 0.012 + r), r, 14)
                        ball(b, mt, (xx, y0 + a, z + 0.012 + r), r)
                        ball(b, mt, (xx, y0 + e, z + 0.012 + r), r)
    pr.put("kassa_pos", 5.55, 5.1, 1.02, 0.0, 0.34)
    for i, (mt, cap) in enumerate(((m.red, m.white), (m.gold, m.red), (m.white, m.navy))):      # sauce bottles
        flask(b, mt, cap, 4.35 + 0.10 * i, 4.90, 1.02, 0.032, 0.20)
    # kitchen: fryers, bain-marie, hood with grease filters, fridge with cans
    yb = IN - 0.03
    for i in range(3):
        x = 0.7 + i * 0.85
        b.box("Fry", (x - 0.40, yb - 0.75, 0.12), (x + 0.40, yb, 0.92), m.steel)
        b.box("Fry_door", (x - 0.36, yb - 0.765, 0.18), (x + 0.36, yb - 0.75, 0.66), m.steel)
        tube(b, m.black, (x - 0.12, yb - 0.79, 0.60), (x + 0.12, yb - 0.79, 0.60), 0.010, 10)
        for s in (-0.19, 0.19):
            b.box("Fry_oil", (x + s - 0.16, yb - 0.66, 0.92), (x + s + 0.16, yb - 0.20, 0.925), m.bottle[0])
            for lo, hi in (((s - 0.15, -0.64), (s + 0.15, -0.63)), ((s - 0.15, -0.30), (s + 0.15, -0.29)), ((s - 0.15, -0.64), (s - 0.14, -0.29)), ((s + 0.14, -0.64), (s + 0.15, -0.29))):
                b.box("Basket", (x + lo[0], yb + lo[1], 0.93), (x + hi[0], yb + hi[1], 1.04), m.steel)
            tube(b, m.black, (x + s, yb - 0.64, 1.03), (x + s, yb - 0.88, 1.10), 0.011, 10)
        b.box("Fry_back", (x - 0.40, yb - 0.12, 0.92), (x + 0.40, yb, 1.18), m.steel)
        for s in (-0.19, 0.19):
            tube(b, m.black, (x + s, yb - 0.76, 0.80), (x + s, yb - 0.79, 0.80), 0.022, 14)
    b.box("Hood", (0.3, yb - 0.95, 2.0), (2.9, yb, 2.12), m.steel)
    b.box("Hood", (0.45, yb - 0.75, 2.12), (2.75, yb, 2.48), m.steel)
    tube(b, m.steel, (1.6, yb - 0.4, 2.48), (1.6, yb - 0.4, HC + 0.1), 0.16, 28)
    b.box("Hood_led", (0.6, yb - 0.90, 1.985), (2.6, yb - 0.85, 1.999), m.lamp)
    b.box("Prep", (3.1, yb - 0.65, 0.86), (5.0, yb, 0.90), m.steel)
    b.box("Prep_low", (3.1, yb - 0.60, 0.25), (5.0, yb, 0.28), m.steel)
    for x in (3.12, 4.94):
        for y in (yb - 0.63, yb - 0.08):
            b.box("Prep_leg", (x, y, FLOOR), (x + 0.04, y + 0.04, 0.86), m.steel)
    pr.put("koffiemachine", 4.4, yb - 0.32, 0.90, 0.0, 0.48)
    pr.put("dozen", 3.6, yb - 0.32, 0.28, 0.0, 0.45)
    pr.put("vintage_microwave", 3.5, yb - 0.32, 0.90, 0.0, 0.30)
    b.box("Fk", (5.5, yb - 0.70, FLOOR), (7.1, yb - 0.02, 0.18), m.black)
    b.box("Fk_back", (5.5, yb - 0.06, 0.18), (7.1, yb - 0.02, 2.05), m.white)
    for x in (5.5, 6.28, 7.06):
        b.box("Fk_side", (x, yb - 0.70, 0.18), (x + 0.04, yb - 0.02, 2.05), m.black)
    b.box("Fk_top", (5.5, yb - 0.70, 2.05), (7.1, yb - 0.02, 2.30), m.red)
    politie.letters(b, m, politie.F(0.0, yb - 0.70, 1.0, 0.0), 6.3, 2.11, 0.0, "IJSKOUD", 0.15, m.cream, 1.1, 0.004)
    for j, z in enumerate((0.22, 0.60, 0.98, 1.36, 1.72)):
        b.box("Fk_shelf", (5.54, yb - 0.64, z - 0.02), (7.06, yb - 0.06, z), m.steel)
        pr.put("vak_" + ("cola", "sinas", "limo", "water", "cola")[j], 6.3, yb - 0.38, z, 0.0) if j < 4 else None
    for x in (5.54, 6.32):
        b.box("Fk_door", (x, yb - 0.71, 0.20), (x + 0.74, yb - 0.70, 2.03), m.clear)
    b.box("Fk_led", (5.58, yb - 0.66, 2.03), (7.02, yb - 0.62, 2.045), m.lamp)
    # menu boards over the counter
    f = politie.F(0.0, y1, 1.0, 0.0)
    b.box("Mb_beam", (T, y1 - 0.02, 2.28), (6.35, y1 + 0.05, 3.16), m.black)
    menu_boards(b, m, politie.F(0.0, y1 - 0.02, 1.0, 0.0), (1.05, 2.45, 3.85, 5.25), 2.32, 1.34, 0.80,
                (("FRIET", (("Friet klein", "2,75"), ("Friet groot", "3,50"), ("Friet speciaal", "4,25"), ("Friet oorlog", "4,75"), ("Mayonaise", "0,80"))),
                 ("SNACKS", (("Frikandel", "2,20"), ("Kroket", "2,40"), ("Kaassouffle", "2,60"), ("Bamischijf", "2,60"), ("Berenklauw", "3,25"))),
                 ("BROODJES", (("Hamburger", "4,50"), ("Cheeseburger", "5,00"), ("Broodje kroket", "3,60"), ("Broodje gezond", "4,75"), ("Tosti", "3,50"))),
                 ("DRINKEN", (("Bruiskola", "2,20"), ("Sinas", "2,20"), ("Water", "1,80"), ("Koffie", "2,50"), ("Milkshake", "3,95")))))
    # guests: a window bar with stools, two tables, the order screen
    b.box("Bar", (0.46, 0.30, 0.98), (5.5, 0.72, 1.03), m.oak)
    for x in (0.9, 1.7, 2.5, 3.3, 4.1, 4.9):
        stool(b, m, x, 1.02, seat=m.red)
    for y in (2.35, 3.55):
        for x in (1.0,):
            b.box("Tb_top", (T + 0.02, y - 0.36, 0.73), (T + 1.22, y + 0.36, 0.77), m.oak)
            tube(b, m.black, (T + 0.75, y, FLOOR), (T + 0.75, y, 0.73), 0.03, 14)
            tube(b, m.black, (T + 0.75, y, FLOOR), (T + 0.75, y, 0.04), 0.22, 28)
            for i, (mt, cap) in enumerate(((m.red, m.white), (m.gold, m.red))):
                flask(b, mt, cap, T + 0.16 + 0.09 * i, y, 0.77, 0.028, 0.18)
    for y in (1.72 + 0.03, 2.95, 4.15):
        b.box("Bench", (T + 0.05, y - 0.19, 0.42), (T + 1.15, y + 0.19, 0.48), m.red)
        b.box("Bench_leg", (T + 0.15, y - 0.14, FLOOR), (T + 0.20, y + 0.14, 0.42), m.black)
        b.box("Bench_leg", (T + 1.00, y - 0.14, FLOOR), (T + 1.05, y + 0.14, 0.42), m.black)
    pr.put("automaat", W - T - 0.55, 3.3, FLOOR, 90.0, 1.65)
    pr.put("metal_trash_can", W - T - 0.35, 4.3, FLOOR, 0.0, 0.75)
    pr.put("potted_plant_02", 5.2, 0.5, 1.03, 0.0, 0.34)
    left, right = politie.F(T + 0.03, 0.0, 0.0, 1.0), politie.F(W - T - 0.03, 0.0, 0.0, -1.0)
    politie.letters(b, m, left, 2.6, 1.95, 0.0, "LEKKER!", 0.62, m.neon, 1.1, 0.03)
    pr.put("wand_drank", W - T - 0.04, 3.6, 2.05, -90.0, 0.9)
    for x, y in ((1.6, 2.6), (4.2, 2.6), (6.6, 2.0), (2.2, 7.0), (5.4, 6.4)):
        pendant(b, m, x, y, 2.85, lamps, coll, 0.20, m.red, 80.0)
    cards = card_row(b, m, (4.75, 4.98, 5.21), 4.84, 1.02, ("friet_groot", "hamburger", "kaassouffle"), ("Friet groot", "Hamburger", "Kaassouffle"))
    return dict(eten=cards + [((x, 4.85, 1.30), n) for x, n in ((1.2, "kroket"), (1.9, "frikandel"), (2.7, "kroket"), (3.4, "frikandel"))], kassier=(5.0, 6.05), klant=(5.2, 4.1), kassa=(5.55, 5.1, 1.1), naam=["De Hoek snack bar", "snackbar De Hoek"], lichaam="Henk",
                cams={"straat": ((1.6, -7.0, 1.7), (4.2, 1.0, 2.6), 20), "binnen": ((6.6, 1.5, 1.65), (2.4, 6.6, 1.35), 18),
                      "toonbank": ((3.6, 2.9, 1.6), (2.7, 6.0, 1.35), 21), "zitten": ((6.3, 4.4, 1.65), (0.9, 1.4, 1.05), 20)})


def table(b, m, pr, x, y, rng, along="x", w=1.15):
    """A laid table for four: cloth-free oak top, four chairs, plates, glasses, cutlery, a candle."""
    b.box("Rt", (x - w / 2, y - 0.38, 0.72), (x + w / 2, y + 0.38, 0.76), m.oak)
    for u in (-w / 2 + 0.06, w / 2 - 0.11):
        for v in (-0.33, 0.28):
            b.box("Rt_leg", (x + u, y + v, FLOOR), (x + u + 0.05, y + v + 0.05, 0.72), m.dark)
    for u in (-0.29, 0.29):
        for s in (-1, 1):
            pr.put("dining_chair_02", x + u, y + s * 0.62, FLOOR, (180.0 if s > 0 else 0.0) + 180.0 + rng.uniform(-7, 7))
            tube(b, m.white, (x + u, y + s * 0.21, 0.76), (x + u, y + s * 0.21, 0.768), 0.085, 28)
            tube(b, m.white, (x + u, y + s * 0.21, 0.768), (x + u, y + s * 0.21, 0.775), 0.125, 32)
            for q in (-0.155, 0.155):
                b.box("Cut", (x + u + q - 0.007, y + s * 0.21 - 0.09, 0.76), (x + u + q + 0.007, y + s * 0.21 + 0.09, 0.763), m.steel)
            gx, gy = x + u + 0.12, y + s * 0.07
            tube(b, m.clear, (gx, gy, 0.76), (gx, gy, 0.765), 0.032, 18)
            tube(b, m.clear, (gx, gy, 0.765), (gx, gy, 0.84), 0.004, 8)
            tube(b, m.clear, (gx, gy, 0.84), (gx, gy, 0.93), 0.034, 18)
    tube(b, m.gold, (x, y, 0.76), (x, y, 0.80), 0.035, 18)
    tube(b, m.linen, (x, y, 0.80), (x, y, 0.90), 0.016, 14)
    ball(b, m.lamp, (x, y, 0.918), 0.008, 2.0)


def restaurant(b, m, pr, c, coll, rng, lamps):
    W, IN = c["W"], c["IN"]
    copper = bs.simple("Wp_copper", (0.72, 0.30, 0.15), 0.25, metallic=1.0)
    floor(b, m, c, "wood")
    walls(b, m, c, m.brick, m.navy, 1.15)
    ceiling(b, m, c)
    # banquettes of leather along both side walls with tables in front, tables in the middle
    for xw, s in ((T + 0.02, 1), (W - T - 0.02, -1)):
        for y0, y1 in ((1.0, 6.9),):
            b.box("Bq", (min(xw, xw + s * 0.58), y0, FLOOR), (max(xw, xw + s * 0.58), y1, 0.36), m.dark)
            n = int((y1 - y0) / 0.62)
            for i in range(n):
                a, e = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
                b.objs.append(bs.slab(b.name("Bq_seat"), (min(xw, xw + s * 0.58), a + 0.004, 0.36), (max(xw, xw + s * 0.58), e - 0.004, 0.48), m.leather, bevel=0.03, coll=coll))
                b.objs.append(bs.slab(b.name("Bq_back"), (min(xw, xw + s * 0.13), a + 0.004, 0.48), (max(xw, xw + s * 0.13), e - 0.004, 1.08), m.leather, bevel=0.035, coll=coll))
        for i in range(4):
            y = 1.55 + i * 1.6
            xt = xw + s * 0.98
            b.box("Bt", (xt - 0.36, y - 0.36, 0.72), (xt + 0.36, y + 0.36, 0.76), m.oak)
            tube(b, m.black, (xt, y, FLOOR), (xt, y, 0.72), 0.032, 14)
            tube(b, m.black, (xt, y, FLOOR), (xt, y, 0.045), 0.23, 28)
            pr.put("dining_chair_02", xt + s * 0.62, y, FLOOR, 90.0 if s < 0 else -90.0)
            for q in (-0.21, 0.21):
                tube(b, m.white, (xt + q, y, 0.76), (xt + q, y, 0.772), 0.12, 32)
                tube(b, m.clear, (xt + q * 0.6, y + 0.18, 0.76), (xt + q * 0.6, y + 0.18, 0.87), 0.032, 18)
            tube(b, m.linen, (xt, y - 0.1, 0.76), (xt, y - 0.1, 0.86), 0.016, 14)
            ball(b, m.lamp, (xt, y - 0.1, 0.878), 0.008, 2.0)
        for i in range(2):
            yy = 2.7 + i * 2.9
            pr.put("ornate_mirror_01", xw + s * 0.07, yy, 1.35, 90.0 * s, 1.25)
        for i in range(3):
            yy = 1.3 + i * 2.75
            tube(b, m.gold, (xw, yy, 2.0), (xw + s * 0.14, yy, 2.0), 0.012, 10)
            ball(b, m.lamp, (xw + s * 0.17, yy, 2.05), 0.065)
    for x in (4.7, 7.1, 10.9, 13.3):
        for y in (2.0, 4.4, 6.5):
            table(b, m, pr, x, y, rng)
        pendant(b, m, x, 2.0, 2.15, lamps, coll, 0.22, copper, 70.0)
        pendant(b, m, x, 4.4, 2.15, lamps, coll, 0.22, copper, 70.0)
        pendant(b, m, x, 6.5, 2.15, lamps, coll, 0.22, copper, 70.0)
    # the bar with stools and a bottle wall
    y0, y1 = 8.6, 9.2
    b.box("Br", (1.2, y0, FLOOR), (8.6, y1, 1.06), m.navy)
    for x in np.arange(1.2, 8.55, 0.62):
        b.box("Br_panel", (x + 0.06, y0 - 0.02, 0.22), (x + 0.56, y0, 0.94), m.navy)
    b.box("Br_top", (1.1, y0 - 0.14, 1.06), (8.7, y1 + 0.05, 1.11), copper)
    tube(b, m.gold, (1.2, y0 - 0.16, 0.24), (8.6, y0 - 0.16, 0.24), 0.022, 14)
    for i in range(8):
        stool(b, m, 1.75 + i * 0.86, 8.15)
    for k, x in enumerate((3.2, 3.42, 3.64, 3.86)):                # beer taps
        tube(b, m.gold, (x, y0 + 0.22, 1.40), (x, y0 + 0.08, 1.36), 0.012, 10)
        tube(b, m.black, (x, y0 + 0.24, 1.44), (x, y0 + 0.20, 1.60), 0.014, 10)
    tube(b, m.gold, (3.1, y0 + 0.24, 1.40), (3.96, y0 + 0.24, 1.40), 0.04, 20)
    for x in (3.2, 3.86):
        tube(b, m.gold, (x, y0 + 0.24, 1.11), (x, y0 + 0.24, 1.40), 0.03, 18)
    pr.put("kassa_pos", 7.9, y0 + 0.30, 1.11, 0.0, 0.34)
    pr.put("koffiemachine", 6.4, IN - 0.42, 0.95, 0.0, 0.55)
    b.box("Bb", (1.2, IN - 0.62, FLOOR), (8.6, IN - 0.02, 0.95), m.dark)
    b.box("Bb_mirror", (1.2, IN - 0.04, 1.0), (8.6, IN - 0.025, 2.75), m.mirror)
    for z in (1.50, 1.95, 2.40):
        b.box("Bb_shelf", (1.2, IN - 0.30, z - 0.03), (8.6, IN - 0.03, z), m.dark)
        b.box("Bb_led", (1.25, IN - 0.30, z - 0.042), (8.55, IN - 0.285, z - 0.031), m.lamp)
        for k in range(48):
            j = (k // 4 + int(z * 9)) % 7
            flask(b, m.bottle[j % 4], m.gold if j % 2 else m.black, 1.32 + k * 0.152, IN - 0.17, z, 0.036, 0.27 + 0.02 * (j % 3))
    # open kitchen: a pass with heat lamps, steel line, copper pans on a rail, hood
    b.box("Kt", (9.4, IN - 0.06, 0.0), (W - T, IN - 0.02, 2.7), m.tile)
    wall_tiles(b, m, 9.4, W - T, IN - 0.06, 0.0, 2.7, m.tile)
    b.box("Ps", (9.6, y0, FLOOR), (15.9, y0 + 0.5, 1.02), m.brick)
    b.box("Ps_top", (9.5, y0 - 0.08, 1.02), (16.0, y0 + 0.58, 1.07), m.steel)
    b.box("Ps_shelf", (9.6, y0 + 0.02, 1.52), (15.9, y0 + 0.42, 1.55), m.steel)
    for x in (9.62, 12.7, 15.84):
        b.box("Ps_post", (x, y0 + 0.20, 1.07), (x + 0.04, y0 + 0.24, 1.52), m.steel)
    for i in range(14):
        for q in range(5):
            tube(b, m.white, (9.95 + i * 0.44, y0 + 0.22, 1.55 + q * 0.014), (9.95 + i * 0.44, y0 + 0.22, 1.562 + q * 0.014), 0.125, 28)
    for x in (10.8, 12.0, 13.4, 14.6):
        pendant(b, m, x, y0 + 0.22, 2.08, lamps, coll, 0.15, copper, 45.0)
    yb = IN - 0.03
    for i in range(4):                                             # the stoves
        x = 10.4 + i * 0.95
        b.box("Kv", (x - 0.45, yb - 0.80, 0.10), (x + 0.45, yb, 0.90), m.steel)
        b.box("Kv_oven", (x - 0.38, yb - 0.82, 0.22), (x + 0.38, yb - 0.80, 0.70), m.black)
        tube(b, m.steel, (x - 0.30, yb - 0.86, 0.68), (x + 0.30, yb - 0.86, 0.68), 0.012, 10)
        for u in (-0.21, 0.21):
            for v in (-0.60, -0.24):
                tube(b, m.black, (x + u, yb + v, 0.90), (x + u, yb + v, 0.915), 0.12, 24)
                for a in range(4):
                    cs, sn = math.cos(a * 0.785), math.sin(a * 0.785)
                    tube(b, m.black, (x + u - 0.15 * cs, yb + v - 0.15 * sn, 0.93), (x + u + 0.15 * cs, yb + v + 0.15 * sn, 0.93), 0.006, 6)
            tube(b, m.black, (x + u, yb - 0.80, 0.82), (x + u, yb - 0.835, 0.82), 0.022, 14)
        r = (0.13, 0.10, 0.14, 0.11)[i]
        tube(b, copper, (x + 0.21 * (-1) ** i, yb - 0.60, 0.94), (x + 0.21 * (-1) ** i, yb - 0.60, 0.94 + r), r, 32)
        tube(b, copper, (x + 0.21 * (-1) ** i, yb - 0.60 - r, 0.92 + r), (x + 0.21 * (-1) ** i, yb - 0.92 - r, 0.96 + r), 0.010, 10)
    b.box("Kw", (14.4, yb - 0.70, 0.86), (W - T - 0.1, yb, 0.90), m.steel)
    b.box("Kw_front", (14.4, yb - 0.66, 0.10), (W - T - 0.1, yb - 0.02, 0.86), m.steel)
    pr.put("dozen", 16.6, yb - 0.35, 0.90, 0.0, 0.40)
    pr.put("electric_stove", 9.0, yb - 0.35, FLOOR, 0.0)
    b.box("Kh", (9.9, yb - 1.0, 2.12), (13.9, yb, 2.24), copper)
    b.box("Kh", (10.1, yb - 0.75, 2.24), (13.7, yb, 2.70), copper)
    tube(b, m.steel, (11.9, yb - 0.4, 2.70), (11.9, yb - 0.4, HC + 0.1), 0.20, 28)
    b.box("Kh_led", (10.2, yb - 0.94, 2.105), (13.6, yb - 0.88, 2.119), m.lamp)
    tube(b, m.steel, (9.7, y0 + 0.62, 2.62), (15.8, y0 + 0.62, 2.62), 0.012, 12)
    for i in range(12):                                            # copper pans on hooks
        x, r = 9.95 + i * 0.50, 0.09 + 0.02 * (i % 4)
        tube(b, m.steel, (x, y0 + 0.62, 2.62), (x, y0 + 0.62, 2.55), 0.004, 6)
        tube(b, copper, (x, y0 + 0.62, 2.55), (x, y0 + 0.62, 2.32), 0.009, 8)
        tube(b, copper, (x, y0 + 0.58, 2.32 - r), (x, y0 + 0.58 + 0.07, 2.32 - r), r, 32)
    back = politie.F(0.0, IN - 0.04, 1.0, 0.0)
    politie.letters(b, m, back, 4.9, 2.92, 0.0, "DE KOPEREN PAN", 0.36, m.neon, 1.1, 0.02)
    board(b, m, politie.F(W - T - 0.02, 0.0, 0.0, -1.0), -8.0, 1.35, 1.3, 1.6, (("Uiensoep", "8"), ("Mosselen", "22"), ("Biefstuk", "26"), ("Zalm", "24"), ("Appeltaart", "7")), "VANDAAG", size=0.115)
    coats(b, m, pr, T + 0.02, 7.75, 1)
    pr.put("monstera", 7.7, 0.85, FLOOR, 20.0, 1.6)
    pr.put("palm", 10.3, 0.85, FLOOR, 0.0, 1.9)
    # terrace
    for x in (3.4, 6.0, 12.0, 14.6):
        pr.put("cafe_meubels", x, -1.5, 0.0, 15.0 * (x - 8), 0.83)
    cards = card_row(b, m, (6.55, 6.80, 7.05, 7.30, 7.55), y0 + 0.02, 1.11, ("uiensoep", "mosselen", "biefstuk", "zalm", "appeltaart"),
                     ("Uiensoep", "Mosselen", "Biefstuk", "Zalm", "Appeltaart"))
    return dict(eten=cards, kassier=(7.6, 9.9), klant=(7.9, 7.5), kassa=(7.9, 8.9, 1.2), naam=["De Koperen Pan restaurant", "restaurant De Koperen Pan"], lichaam="Sanne",
                cams={"straat": ((3.6, -9.5, 1.7), (9.2, 1.0, 2.6), 20), "binnen": ((9.1, 1.7, 1.7), (7.4, 9.0, 1.35), 18),
                      "bar": ((8.6, 6.0, 1.55), (3.4, 10.6, 1.5), 20), "keuken": ((9.2, 6.9, 1.6), (13.2, 11.0, 1.45), 20)})


def tankshop(b, pr, c, mats, coll, rng, lamps):
    """The inside of a petrol station shop (tankstation.shop, own frame, c: W, D, name, sub, wood): coolers, shelves, till, coffee corner."""
    m, s = M(c, mats), sm.M(mats)
    W, D, HT = c["W"], c["D"], 3.55
    yb, xc = D - 0.32, W - 7.6                                     # back wall face; left end of the till counter
    c = dict(c, IN=D - 0.3)
    b.box("Floor", (T, T, 0.0), (W - T, D - T, FLOOR), m.fl_c)
    for x in np.arange(T + 0.6, W - T, 0.6):
        b.box("Joint", (x - 0.0015, T, FLOOR), (x + 0.0015, D - T, FLOOR + 0.0006), m.joint)
    for y in np.arange(T + 0.6, D - T, 0.6):
        b.box("Joint", (T, y - 0.0015, FLOOR), (W - T, y + 0.0015, FLOOR + 0.0006), m.joint)
    b.box("Ceil", (T, T, HT), (W - T, D - T, HT + 0.04), m.ceil)
    for x0, x1, y0, y1 in ((T, T + 0.02, T, D - T), (W - T - 0.02, W - T, T, D - T), (T, W - T, yb, yb + 0.02)):
        b.box("Inner", (x0, y0, 0.0), (x1, y1, HT), m.green)
    for y in np.arange(1.6, D - 1.0, 2.1):                         # long LED lines on the black ceiling
        for x in np.arange(1.2, W - 3.0, 4.4):
            b.box("Led_body", (x, y - 0.05, HT - 0.10), (x + 3.4, y + 0.05, HT - 0.02), m.black)
            b.box("Led", (x + 0.02, y - 0.035, HT - 0.106), (x + 3.38, y + 0.035, HT - 0.10), m.lamp)
            d = bpy.data.lights.new("L_led", "AREA")
            d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", 3.3, 0.1, 75.0, (1.0, 0.92, 0.82)
            o = bpy.data.objects.new("L_led", d)
            o.location = (x + 1.7, y, HT - 0.14)
            coll.objects.link(o)
            lamps.append((float(x + 1.7), float(y), HT - 0.3))
    # coolers along the back, double shelves in front of them, the left wall full of shelves
    xk = int(xc - 1.9)
    sm.cooler(b, s, pr, 0.6, 0.6 + xk, ["cola", "sinas", "water", "limo", "melk", "yoghurt", "cola", "water"], rng, yb=yb)
    back = politie.F(0.0, yb, 1.0, 0.0)
    politie.letters(b, m, back, 0.6 + xk / 2, 2.62, -0.02, "KOELE DRANKJES", 0.44, m.neon, 1.1, 0.02)
    lev = (0.14, 0.48, 0.82, 1.14)
    y0, y1 = 2.0, float(int(D - 4.6) + 2)
    sets = (["chips_a", "chips_b", "chips_c", "chocolade"], ["chocolade_b", "chocolade", "broodjes", "croissants"], ["granen_a", "koffie", "thee", "jam"],
            ["blik", "bonen", "pasta", "sardines"], ["allesreiniger", "wasmiddel", "schoonmaak", "wc_papier"], ["chips_c", "chips_a", "chocolade_b", "taart"])
    for i, x in enumerate(np.arange(2.7, W / 2 - 1.9, 2.55)):
        b.box("Spine", (x - 0.02, y0, 0.02), (x + 0.02, y1, 1.48), s.back)
        for side in (-1, 1):
            sm.shelf_unit(b, s, pr, float(x), y0, y1, side, sets[(2 * i + (side > 0)) % 6], lev, rng, h=1.45)
    sm.wall_shelf(b, s, pr, W / 2 + 1.5, W / 2 + 1.5 + int(xc - W / 2 - 1.6), yb, ["wijn_a", "koffie_b", "melk_b", "granen_b"], rng) if xc - W / 2 > 2.6 else None
    # the till: slatted counter, chocolate in front, cigarettes-free back wall with shelves and the lit name
    yc = D - 2.75
    desk(b, m, pr, xc, xc + 3.6, yc, yc + 0.62)
    for i, v in enumerate(("chocolade", "chips_b")):
        b.box("Imp", (xc + 1.25 + i * 1.05, yc - 0.44, FLOOR), (xc + 2.25 + i * 1.05, yc - 0.02, 0.44), s.back)
        pr.put("vak_" + v, xc + 1.75 + i * 1.05, yc - 0.22, 0.44, 0.0)
    for z in np.arange(0.1, 2.5, 0.14):
        b.box("Tb_slat", (xc - 0.2, yb - 0.03, z), (xc + 3.8, yb, z + 0.115), m.oak)
    for z in (1.25, 1.65):
        b.box("Tb_shelf", (xc + 0.2, yb - 0.30, z - 0.03), (xc + 3.4, yb - 0.03, z), m.dark)
        for k in range(22):
            flask(b, m.bottle[(k // 3 + int(z * 9)) % 4], m.gold if (k // 3) % 2 else m.black, xc + 0.32 + k * 0.14, yb - 0.16, z, 0.034, 0.24)
    politie.letters(b, m, back, xc + 1.8, 2.12, -0.05, "PETRA SHOP", 0.40, m.neon, 1.1, 0.03)
    for x in (xc + 0.7, xc + 1.8, xc + 2.9):
        pendant(b, m, x, yc + 0.3, 2.35, lamps, coll, 0.15, m.green, 45.0, HT)
    # coffee corner in the right front, with a window bar
    xr = W - T - 0.02
    b.box("Kf", (xr - 0.66, 2.0, FLOOR), (xr, D - 3.1, 0.90), m.dark)
    for y in np.arange(2.0, D - 3.15, 0.085):
        b.box("Kf_slat", (xr - 0.68, y, 0.10), (xr - 0.66, y + 0.06, 0.88), m.oak)
    b.box("Kf_top", (xr - 0.72, 1.96, 0.90), (xr, D - 3.06, 0.94), m.white)
    wall = politie.F(xr, 0.0, 0.0, -1.0)
    wall_tiles(b, m, 1.9, D - 3.0, xr, 0.94, 1.75, m.tile, side=-1)
    politie.letters(b, m, wall, -(D - 1.1) / 2, 2.35, -0.02, "KOFFIE", 0.50, m.neon, 1.1, 0.03)
    pr.put("koffiemachine", xr - 0.34, 2.55, 0.94, -90.0, 0.52)
    pr.put("vak_croissants", xr - 0.34, 3.75, 0.94, -90.0)
    pr.put("vak_broodjes", xr - 0.34, 4.85, 0.94, -90.0) if D > 8.5 else None
    for i in range(4):                                             # paper cups
        for k in range(5):
            tube(b, m.cloth[0], (xr - 0.18, 3.08 + i * 0.09, 0.94 + k * 0.022), (xr - 0.18, 3.08 + i * 0.09, 1.04 + k * 0.022), 0.036, 18)
    b.box("Bar", (W / 2 + 2.4, 0.36, 1.00), (W - 1.4, 0.76, 1.05), m.oak)
    for x in np.arange(W / 2 + 2.9, W - 1.6, 0.85):
        stool(b, m, float(x), 1.08, seat=m.green)
    rug_x = W / 2
    b.box("Mat_in", (rug_x - 1.1, 0.35, FLOOR), (rug_x + 1.1, 1.65, FLOOR + 0.01), m.black)
    pr.put("monstera", W / 2 - 1.7, 0.85, FLOOR, 30.0, 1.45)
    pr.put("tijdschriften", xc + 3.3, yc + 0.3, 1.05, 20.0, 0.12)
    sm.stack(b, s, pr, W / 2 + 1.9, 3.3, (("water", 0.30), ("cola", 0.33)), 2, None)
    sm.stack(b, s, pr, W / 2 + 4.3, 3.0, (("chips_a", 0.30), ("chips_b", 0.30)), 2, None)
    for i, n in enumerate(("wand_drank", "wand_bakker")):          # posters on the left wall
        pr.put(n, T + 0.05, 3.2 + i * 2.6, 1.9, 90.0, 1.1)
    return dict(kassier=(xc + 1.0, yc + 1.25), klant=(xc + 0.6, yc - 0.75), kassa=(xc + 0.42, yc + 0.3, 1.15), naam=["Petra petrol station", "tankstation Petra"], lichaam="Ineke",
                cams={"shop": ((W / 2 + 1.4, 0.9, 1.65), (W * 0.22, D, 1.2), 17), "kassa": ((W / 2 + 0.2, 2.2, 1.6), (W - 3.0, D - 1.0, 1.35), 18)})


def export(name, c, b, pr, lamps, info):
    """The building in the city frame: <name>.fbx, <name>_glas.fbx, props and <name>.json (see supermarkt.export)."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    scene = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))
    fr = next(k for k in scene["buildings"] if k.get("key") == name)["fronts"][0]
    fl, f2 = Vector((*fr["a"], 0.0)), Vector((*fr["b"], 0.0))
    poly = next(k for k in scene["buildings"] if k.get("key") == name)["roof"][0]
    theta = math.atan2(f2.y - fl.y, f2.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    ys = [(to_city.inverted() @ Vector((p[0], p[1], 0.0))).y for p in poly]
    assert abs((f2 - fl).length - c["W"]) < 0.06, f"front {(f2 - fl).length}"
    assert min(ys) > -0.06 and abs(max(ys) - c["D"]) < 0.06, f"the building must lie behind its front: {ys}"
    out = ROOT / "unreal" / "export" / name
    out.mkdir(parents=True, exist_ok=True)
    glass = lambda o: any(mt and mt.name == "Gevel_shopglass" for mt in o.data.materials)      # noqa: E731
    objs = [o for o in b.objs if o.name in bpy.data.objects]
    real = export_ue.realize_all({name: [o for o in objs if not glass(o)], f"{name}_glas": [o for o in objs if glass(o)]})
    real = {g: [(me, to_city @ mw) for me, mw in v] for g, v in real.items()}
    used = sorted({mt.name for v in real.values() for me, _ in v for mt in me.materials if mt})
    assert len(used) <= 60, f"{len(used)} material slots (Nanite: at most 64)"
    at = lambda *p: [round(v, 4) for v in to_city @ Vector(p)]      # noqa: E731
    W, IN = c["W"], c["IN"]
    data = dict(yaw_deg=math.degrees(theta), triangles={}, props=pr.to_json(to_city, theta),
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used},
                lamps=[at(*p) for p in lamps], lamp_lm=dict(kapper=1800.0, kleding=2600.0, snackbar=2000.0, restaurant=2600.0)[name], lamp_k=3000.0, lamp_radius_cm=600.0, lamp_label=f"{name.capitalize()}_Lamp",
                exposure_rooms=[dict(name="binnen", centre=at(W / 2, IN / 2, HC / 2), size=[W - 0.4, IN - 0.2, HC + 0.2], ev100=9.0, ev100_min=7.5, blend=400.0)],
                winkel=dict(naam=info["naam"], lichaam=info["lichaam"], kassier=at(*info["kassier"], FLOOR), kassier_yaw=math.degrees(theta) + 180.0,
                            klant=at(*info["klant"], FLOOR), kassa=at(*info["kassa"]), dienst=info.get("dienst", ""), eten=[(at(*p), n) for p, n in info.get("eten", [])], midden=at(W / 2, IN / 2, 1.0), maat=[W, IN], deur=at(sum(c["door"]) / 2, 0.0, FLOOR)))
    if not os.environ.get("LAB_PROPS_KEEP"):
        pr.for_unreal(out)
    for g, v in real.items():
        data["triangles"][g] = export_ue.export_group(g, v, out, {n: n for n in used})
    (out / f"{name}.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")
    print(f"[{name}] export: {data['triangles']} triangles, {len(used)} materials, {len(data['props'])} props, {len(data['lamps'])} lamps", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--shop", choices=sorted(SHOPS), required=True)
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args(argv)
    c = SHOPS[a.shop]
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = ROOT / "renders" / "stad" / a.shop
    out.mkdir(parents=True, exist_ok=True)
    rng, coll, lamps = random.Random(26), sc.collection, []
    m, b, pr = M(c, gevel.materials()), politie.B(coll), ext_props.Props(coll)
    shell(b, m, c, coll, rng)
    front(b, m, c, coll)
    info = globals()[a.shop](b, m, pr, c, coll, rng, lamps)
    print(f"[{a.shop}] {len(b.objs)} parts, {len(pr.spots)} props of {len({s[0] for s in pr.spots})} kinds", flush=True)
    if a.export:
        export(a.shop, c, b, pr, lamps, info)
    bs.slab("Ctx_pave", (-30, -3.0, -0.12), (c["W"] + 30, 0.0, 0.0), bs.lib("stoeptegels", "Ctx_pave", dirt=0.4, wear=0.3), coll=coll)
    bs.slab("Ctx_road", (-30, -40, -0.2), (c["W"] + 30, -3.0, -0.10), bs.lib("asfalt", "Ctx_road", dirt=0.3, wear=0.3), coll=coll)
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    nrng = np.random.default_rng(7)
    for n in info["cams"] if a.cams == "all" else [k for k in a.cams.split(",") if k != "none"]:
        st.camera(sc, n, *info["cams"][n])
        st.render(sc, n, out, nrng, a.look, dict(building=a.shop, size=[c["W"], c["D"]]))


if __name__ == "__main__":
    main()
