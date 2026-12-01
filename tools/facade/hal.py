"""Stad stap 3: the street side of a business hall (bedrijfshal) on the bedrijventerrein.

The hall body itself (steel cladding walls, flat roof) is the plot's 3DBAG-form volume (build_tile bag_building with the
cladding material); this adds what makes it a hall: roller doors with steel frames and guide rails, a personnel door
with a canopy, a high band of windows with mullions, a gutter and downpipes, bollards in front of the doors.
Built like gevel.build: front in the plane y = 0 facing -y, x 0..W, objects parented to one pivot (place() turns it).
"""
import random
import sys
import pathlib

import bpy
from mathutils import Matrix

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "room"))
import build_shed as bs  # noqa: E402

CLAD = [(0.42, 0.44, 0.46), (0.20, 0.27, 0.36), (0.55, 0.55, 0.52), (0.16, 0.22, 0.18), (0.62, 0.60, 0.55)]


def cladding(rng):
    """Steel sandwich-panel cladding (the hall's own walls)."""
    return bs.lib("metaal_geverfd", f"Hal_clad_{rng.randint(0, 10 ** 6)}", color=rng.choice(CLAD), wear=0.15, dirt=0.45,
                  rust=0.05)


def build(W, H, seed, mats, coll, shop=False):
    """shop: a supermarket / DIY store: one delivery door at the end, a glazed shop front with sliding doors and a
    canopy in the middle instead of the row of roller doors."""
    rng = random.Random(seed)
    tag = f"Hal{seed}"
    steel = bs.lib("metaal_geverfd", f"{tag}_steel", color=(0.08, 0.09, 0.10), wear=0.3, dirt=0.4, rust=0.15)
    door = bs.lib("metaal_geverfd", f"{tag}_door", color=rng.choice(((0.75, 0.75, 0.72), (0.30, 0.33, 0.36),
                                                                   (0.55, 0.12, 0.08), (0.10, 0.20, 0.35))),
                  wear=0.35, dirt=0.5, rust=0.1)
    yellow = bpy.data.materials.get("Hal_yellow") or bs.simple("Hal_yellow", (0.85, 0.62, 0.05), 0.5, noise=0.3, scale=8.0)
    out = []
    n = max(1, min(4, int(W // 13)))
    dw, dh = (4.5, min(5.0, H - 1.4)) if H > 6.0 else (3.5, H - 1.0)
    xs = [W * (i + 1) / (n + 1) - dw / 2 for i in range(n)]
    if shop:
        xs = [W - dw - 2.0]
        g0, g1, gz = W * 0.15, W * 0.15 + min(18.0, W * 0.5), 3.0
        nm = max(3, int((g1 - g0) / 1.5))
        for i in range(nm):
            a = g0 + (g1 - g0) * i / nm
            b = g0 + (g1 - g0) * (i + 1) / nm
            out.append(bs.slab(f"{tag}_shopglass{i}", (a + 0.03, -0.06, 0.05), (b - 0.03, -0.05, gz - 0.05), mats["glass"], coll=coll))
            out.append(bs.slab(f"{tag}_shopin{i}", (a + 0.03, 0.02, 0.05), (b - 0.03, 0.03, gz - 0.05),
                               bpy.data.materials.get("Gevel_shop") or mats["room"], coll=coll))
            out.append(bs.slab(f"{tag}_shopmull{i}", (a - 0.04, -0.10, 0.0), (a + 0.04, 0.0, gz), steel, coll=coll))
        out.append(bs.slab(f"{tag}_shopmull_end", (g1 - 0.04, -0.10, 0.0), (g1 + 0.04, 0.0, gz), steel, coll=coll))
        out.append(bs.slab(f"{tag}_shophead", (g0 - 0.1, -0.12, gz), (g1 + 0.1, 0.0, gz + 0.25), steel, coll=coll))
        out.append(bs.slab(f"{tag}_shopcanopy", (g0 - 1.0, -2.6, gz + 0.35), (g1 + 1.0, 0.0, gz + 0.55), steel, coll=coll))
        sign = bs.simple(f"{tag}_sign", rng.choice(((0.75, 0.05, 0.03), (0.05, 0.20, 0.55), (0.95, 0.55, 0.05))), 0.4)
        out.append(bs.slab(f"{tag}_signboard", (g0, -0.18, gz + 0.9), (g1, -0.05, gz + 2.0), sign, coll=coll))
    for k, x in enumerate(xs):
        # roller door: ribbed panel (horizontal slats), steel frame, guide rails, roller box on top, bump posts
        out.append(bs.slab(f"{tag}_frame{k}", (x - 0.15, -0.06, 0.0), (x + dw + 0.15, 0.0, dh + 0.15), steel, coll=coll))
        slats = int(dh / 0.11)
        for j in range(slats):
            z0 = j * dh / slats
            out.append(bs.slab(f"{tag}_slat{k}_{j}", (x, -0.10 - 0.01 * (j % 2), z0 + 0.004), (x + dw, -0.06, z0 + dh / slats),
                               door, coll=coll))
        out.append(bs.slab(f"{tag}_box{k}", (x - 0.2, -0.48, dh + 0.15), (x + dw + 0.2, -0.06, dh + 0.62), door, coll=coll))
        for side in (x - 0.55, x + dw + 0.35):           # yellow bump posts that keep trucks off the frame
            out.append(bs.slab(f"{tag}_post{k}_{side:.1f}", (side, -0.55, 0.0), (side + 0.2, -0.35, 1.0), yellow, coll=coll))
    # personnel door with a small canopy, between the wall end and the first roller door
    px = max(1.2, xs[0] - 2.6)
    out.append(bs.slab(f"{tag}_pdoorframe", (px - 0.06, -0.05, 0.0), (px + 1.06, 0.0, 2.21), steel, coll=coll))
    out.append(bs.slab(f"{tag}_pdoor", (px, -0.08, 0.0), (px + 1.0, -0.05, 2.15), door, coll=coll))
    out.append(bs.slab(f"{tag}_canopy", (px - 0.4, -1.1, 2.6), (px + 1.4, 0.0, 2.7), steel, coll=coll))
    # high window band (daylight strip) with mullions every ~1.8 m, kept clear of the door frames
    zb0, zb1 = H - 1.7, H - 0.7
    if zb0 > dh + 0.9:
        nm = max(2, int((W - 1.0) / 1.8))
        for i in range(nm):
            a = 0.5 + (W - 1.0) * i / nm
            b = 0.5 + (W - 1.0) * (i + 1) / nm
            out.append(bs.slab(f"{tag}_glass{i}", (a + 0.04, -0.03, zb0 + 0.04), (b - 0.04, -0.02, zb1 - 0.04), mats["glass"], coll=coll))
            out.append(bs.slab(f"{tag}_dark{i}", (a + 0.04, -0.01, zb0 + 0.04), (b - 0.04, -0.005, zb1 - 0.04), mats["room"], coll=coll))
            out.append(bs.slab(f"{tag}_mull{i}", (a - 0.04, -0.07, zb0), (a + 0.04, 0.0, zb1), steel, coll=coll))
        out.append(bs.slab(f"{tag}_sill", (0.46, -0.10, zb0 - 0.06), (W - 0.46, 0.0, zb0), steel, coll=coll))
        out.append(bs.slab(f"{tag}_head", (0.46, -0.07, zb1), (W - 0.46, 0.0, zb1 + 0.06), steel, coll=coll))
    # gutter along the top and two downpipes
    out.append(bs.slab(f"{tag}_gutter", (-0.05, -0.22, H - 0.05), (W + 0.05, 0.0, H + 0.12), steel, coll=coll))
    for x in (0.25, W - 0.35):
        out.append(bs.slab(f"{tag}_pipe{x:.0f}", (x, -0.14, 0.05), (x + 0.10, -0.04, H), steel, coll=coll))
    piv = bpy.data.objects.new(f"Hal_{tag}", None)
    coll.objects.link(piv)
    for o in out:
        o.parent = piv
        o.matrix_parent_inverse = Matrix.Identity(4)
    return out
