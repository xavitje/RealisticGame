"""Stad stap 4b: de twee tankstations (eigen merk "Petra", verzonnen): tank_stad aan de Ringweg (40 x 30 m) en
tank_snelweg bij de oprit (60 x 45 m, met een hoge vrachtwagenpomp opzij).

Run: blender -b --factory-startup -P tools/buildings/tankstation.py -- --id stad|snelweg [--samples 128]
         [--res 1920x1080] [--cams all] [--out renders/stad/tank_<id>] [--save] [--export]
--export writes unreal/export/tank_<id>/ (one Nanite mesh in the city frame, like politie.py).

Layout (local m): x along the front (the road, y = 0, facing -y), y to the back.
- Forecourt of concrete slabs with drains and painted lanes; an exit and an entry crossing over the kerb.
- A flat canopy on four steel columns over the pump islands (white fascia with the green Petra band, lights
  underneath); every island has a kerb, two pumps (screens, nozzles on hoses), a bin, a squeegee bucket, a column guard.
- The shop at the back: glass front with sliding doors, flat roof with a fascia, an ice chest and gas bottle cage
  outside, the air / water column at the side, a price pylon at the road.
- snelweg: a second, higher canopy over a truck island on the east side, AdBlue pump, a wider forecourt.
"""
import argparse
import json
import math
import os
import pathlib
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402
import winkelpand  # noqa: E402
import build_street as st  # noqa: E402
import ext_props  # noqa: E402
import gevel  # noqa: E402
from politie import B  # noqa: E402

SITES = {   # plot (front, depth), islands, canopy (x0, x1, y0, y1, height), shop (x0, x1, y0, y1), truck canopy or None
    "stad": dict(L=40.0, DP=30.0, islands=3, canopy=(6.0, 30.0, 4.5, 15.5, 4.8), shop=(4.0, 26.0, 20.0, 29.0), truck=None),
    "snelweg": dict(L=60.0, DP=45.0, islands=4, canopy=(6.0, 38.0, 6.0, 19.0, 5.0), shop=(6.0, 34.0, 32.0, 43.0),
                    truck=(44.0, 56.0, 6.0, 30.0, 6.4)),
}


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", choices=list(SITES), default="stad")
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cams", default="all")
    ap.add_argument("--out", default=None)
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--save", action="store_true")
    ap.add_argument("--export", action="store_true")
    return ap.parse_args(argv)


class M:
    def __init__(self, mats):
        self.slab = bs.lib("beton", "Ts_slab", color=(0.58, 0.58, 0.56), dirt=0.6, wear=0.5)
        self.kerb = bs.lib("beton", "Ts_kerb", color=(0.70, 0.70, 0.68), dirt=0.5, wear=0.4)
        self.white = bs.simple("Ts_white", (0.86, 0.86, 0.84), 0.4)
        self.green = bs.simple("Ts_green", (0.02, 0.38, 0.16), 0.35)
        self.yellow = bs.simple("Ts_yellow", (0.92, 0.70, 0.05), 0.4)
        self.steel = bs.lib("metaal_geverfd", "Ts_steel", color=(0.80, 0.80, 0.78), wear=0.25, dirt=0.35, rust=0.05)
        self.dark = bs.simple("Ts_dark", (0.05, 0.05, 0.06), 0.4, metallic=0.4)
        self.screen = bs.simple("Ts_screen", (0.02, 0.03, 0.05), 0.1)
        self.hose = bs.simple("Ts_hose", (0.02, 0.02, 0.02), 0.6)
        self.red = bs.simple("Ts_red", (0.70, 0.05, 0.04), 0.5)
        self.blue = bs.simple("Ts_blue", (0.04, 0.20, 0.55), 0.4)
        self.lamp = bs.simple("Ts_lamp", (0.95, 0.95, 0.92), 0.3)
        self.brick = bs.lib("baksteen_donker", "Ts_brick", color=(0.34, 0.30, 0.27), dirt=0.4, wear=0.2)
        self.roof = bs.lib("beton", "Ts_roof", color=(0.35, 0.35, 0.34), dirt=0.6, wear=0.4)
        self.line = bs.simple("Ts_line", (0.80, 0.80, 0.76), 0.6, noise=0.4, scale=30.0)
        self.grate = bs.lib("metaal_roestig", "Ts_grate")
        self.glass = mats["glass"]
        self.clear = mats["shopglass"]
        self.room = mats["room"]
        self.shop = bpy.data.materials.get("Gevel_shop") or mats["room"]


def canopy(b, m, x0, x1, y0, y1, h, cols=2):
    """Flat canopy: steel columns, a deck with a deep white fascia and the green band, recessed lights."""
    xs = np.linspace(x0 + 3.0, x1 - 3.0, cols)
    yc = (y0 + y1) / 2
    for x in xs:
        b.box("Can_col", (x - 0.2, yc - 0.2, 0.15), (x + 0.2, yc + 0.2, h), m.steel)
        b.box("Can_foot", (x - 0.4, yc - 0.4, 0.0), (x + 0.4, yc + 0.4, 0.3), m.kerb)
    b.box("Can_deck", (x0, y0, h), (x1, y1, h + 0.9), m.white)
    b.box("Can_band", (x0 - 0.02, y0 - 0.02, h + 0.25), (x1 + 0.02, y1 + 0.02, h + 0.55), m.green)
    b.box("Can_soffit", (x0 + 0.05, y0 + 0.05, h - 0.02), (x1 - 0.05, y1 - 0.05, h), m.white)
    for x in np.arange(x0 + 2.0, x1 - 1.0, 3.0):
        for y in np.arange(y0 + 2.0, y1 - 1.0, 3.0):
            b.box("Can_light", (x - 0.4, y - 0.4, h - 0.04), (x + 0.4, y + 0.4, h - 0.02), m.lamp)
    # the brand on the fascia: a yellow drop and PETRA in white blocks on the green band
    for y, s in ((y0 - 0.04, -1), (y1 + 0.02, 1)):
        xc = (x0 + x1) / 2
        b.box("Can_logo", (xc - 0.4, y, h + 0.15), (xc + 0.4, y + 0.02 * s, h + 0.85), m.yellow)


def pump(b, m, x, y, rng, truck=False):
    """A dispenser: housing with a screen and a keypad on both sides, nozzles in holsters, hoses."""
    w, d, h = (1.3, 0.55, 2.2) if not truck else (1.0, 0.6, 2.4)
    b.box("Pump", (x - w / 2, y - d / 2, 0.3), (x + w / 2, y + d / 2, 0.3 + h), m.white)
    b.box("Pump_top", (x - w / 2 - 0.03, y - d / 2 - 0.03, 0.3 + h - 0.35), (x + w / 2 + 0.03, y + d / 2 + 0.03, 0.3 + h),
          m.green)
    for s in (-1, 1):
        yf = y + s * d / 2
        b.box("Screen", (x - 0.25, yf, 1.5), (x + 0.25, yf + s * 0.02, 1.85), m.screen)
        b.box("Keypad", (x - 0.15, yf, 1.2), (x + 0.15, yf + s * 0.02, 1.4), m.dark)
        for k, xo in enumerate((-0.45, 0.0, 0.45) if not truck else (-0.25, 0.25)):
            col = (m.green, m.yellow, m.dark)[k % 3] if not truck else (m.dark, m.blue)[k]
            b.box("Holster", (x + xo - 0.08, yf, 0.95), (x + xo + 0.08, yf + s * 0.12, 1.15), col)
            b.box("Nozzle", (x + xo - 0.04, yf + s * 0.08, 0.75), (x + xo + 0.04, yf + s * 0.14, 1.12), m.dark)
            b.box("Hose", (x + xo - 0.02, yf + s * 0.02, 0.45), (x + xo + 0.02, yf + s * 0.06, 0.95), m.hose)


PUMPS = ("pomp_a", "pomp_b")      # downloaded dispensers (assets/props_ext); without them the modelled pump() is used


def island(b, m, pr, xc, y0, y1, rng, truck=False):
    """A pump island: kerb with yellow-black noses, two pumps, steel collision posts, bin and squeegee."""
    b.box("Island", (xc - 0.7, y0, 0.0), (xc + 0.7, y1, 0.3), m.kerb)
    n = 2
    real = [p for p in PUMPS if ext_props.have(p)]
    for i in range(n):
        y = y0 + (y1 - y0) * (i + 1) / (n + 1)
        if real:
            pr.put(real[i % len(real)], xc, y, 0.3, 0.0, height=1.9 if not truck else 2.1)   # Rafi 02-12: pomp_a (1.22 m) scaled up
        else:
            pump(b, m, xc, y, rng, truck)
    for y in (y0 + 0.8, y1 - 0.8):
        if ext_props.have("paal_a"):
            pr.put("paal_a", xc, y, 0.3, 0.0, height=1.0)
        else:
            b.box("Guard", (xc - 0.08, y - 0.08, 0.3), (xc + 0.08, y + 0.08, 1.3), m.yellow)
    yb = (y0 + y1) / 2
    b.box("Bin", (xc - 0.25, yb - 0.25, 0.3), (xc + 0.25, yb + 0.25, 1.2), m.dark)
    b.box("Bucket", (xc - 0.2, yb + 0.35, 0.3), (xc + 0.2, yb + 0.7, 0.8), m.blue)


class At:
    """Props and lamps of the shop's own frame, moved to its place on the plot."""
    def __init__(self, pr, x0, y0):
        self.pr, self.x0, self.y0 = pr, x0, y0

    def put(self, name, x, y, z, *a, **k):
        return self.pr.put(name, x + self.x0, y + self.y0, z, *a, **k)


def shop(b, m, x0, x1, y0, y1, rng, pr, mats):
    """The shop: brick sides and back, a glass front with open sliding doors, a flat roof with a green fascia; you can walk in
    (Rafi 25-12, winkelpand.tankshop). Returns (cashier etc. on the plot, lamps)."""
    H = 4.2
    b.box("Shop_back", (x0, y1 - 0.3, 0.0), (x1, y1, H), m.brick)
    for x in (x0, x1 - 0.3):
        b.box("Shop_side", (x, y0, 0.0), (x + 0.3, y1, H), m.brick)
    b.box("Shop_roof", (x0 - 0.5, y0 - 1.5, H), (x1 + 0.5, y1 + 0.3, H + 0.3), m.roof)
    b.box("Shop_fascia", (x0 - 0.55, y0 - 1.55, H - 0.6), (x1 + 0.55, y0 - 1.45, H + 0.6), m.white)
    b.box("Shop_band", (x0 - 0.57, y0 - 1.57, H - 0.2), (x1 + 0.57, y0 - 1.55, H + 0.2), m.green)
    xd = (x0 + x1) / 2
    for a, e in ((x0 + 0.3, xd - 1.2), (xd + 1.2, x1 - 0.3)):
        b.box("Shop_plinth", (a, y0, 0.0), (e, y0 + 0.3, 0.4), m.brick)
        b.box("Shop_glass", (a, y0 + 0.1, 0.4), (e, y0 + 0.12, H - 0.1), m.clear)
    b.box("Shop_glass", (xd - 1.2, y0 + 0.1, 2.4), (xd + 1.2, y0 + 0.12, H - 0.1), m.clear)
    n = int((x1 - x0 - 0.6) / 1.8)
    for i in range(n + 1):
        x = x0 + 0.3 + (x1 - x0 - 0.6) * i / n
        b.box("Shop_mull", (x - 0.05, y0 + 0.05, 2.4 if abs(x - xd) < 1.2 else 0.4), (x + 0.05, y0 + 0.2, H), m.dark)
    for lo, hi in (((xd - 1.25, 0.0), (xd - 1.15, 2.4)), ((xd + 1.15, 0.0), (xd + 1.25, 2.4)), ((xd - 1.25, 2.3), (xd + 1.25, 2.42))):
        b.box("Door_frame", (lo[0], y0, lo[1]), (hi[0], y0 + 0.25, hi[1]), m.dark)
    for a in (xd - 2.25, xd + 1.2):                  # both doors slid open, in front of the fixed panes
        for lo, hi, mt in (((a, 0.05), (a + 0.05, 2.3), m.dark), ((a + 1.0, 0.05), (a + 1.05, 2.3), m.dark), ((a, 0.02), (a + 1.05, 0.08), m.dark),
                           ((a, 2.24), (a + 1.05, 2.3), m.dark), ((a + 0.05, 0.08), (a + 1.0, 2.24), m.clear)):
            b.box("Door", (lo[0], y0 - 0.06, lo[1]), (hi[0], y0 - 0.03, hi[1]), mt)
    n0, lights, lamps = len(b.objs), set(bpy.data.objects), []
    c = dict(W=x1 - x0, D=y1 - y0, name="PETRA", brick=(0.34, 0.30, 0.27), wood=(0.02, 0.38, 0.16))
    info = winkelpand.tankshop(b, At(pr, x0, y0), c, mats, b.coll, rng, lamps)
    for o in b.objs[n0:] + [o for o in bpy.data.objects if o.type == "LIGHT" and o not in lights]:
        o.location += Vector((x0, y0, 0.0))
    b.box("Mat", (xd - 1.0, y0 - 1.2, 0.0), (xd + 1.0, y0, 0.02), m.dark)
    # outside: ice chest, gas bottle cage, newspaper stand, a bench
    b.box("Ice", (x0 + 1.0, y0 - 1.0, 0.0), (x0 + 2.4, y0 - 0.2, 1.1), m.blue)
    b.box("Cage", (x1 - 2.6, y0 - 1.0, 0.0), (x1 - 1.0, y0 - 0.2, 1.4), m.steel)
    for k in range(4):
        b.box("Bottle", (x1 - 2.45 + k * 0.38, y0 - 0.8, 0.05), (x1 - 2.15 + k * 0.38, y0 - 0.5, 0.95), m.red)
    b.box("Bench", (xd + 2.0, y0 - 1.0, 0.45), (xd + 3.8, y0 - 0.5, 0.5), m.dark)
    # the air and water column at the side of the shop
    b.box("Air", (x1 + 1.0, y0 + 1.0, 0.0), (x1 + 1.4, y0 + 1.4, 1.6), m.red)
    for k in ("kassier", "klant", "kassa"):
        info[k] = (info[k][0] + x0, info[k][1] + y0, *info[k][2:])
    info["cams"] = {k: ((p[0] + x0, p[1] + y0, p[2]), (t[0] + x0, t[1] + y0, t[2]), f) for k, (p, t, f) in info["cams"].items()}
    return info, [(p[0] + x0, p[1] + y0, p[2]) for p in lamps]


def pylon(b, m, x, y):
    """Price pylon at the road: a tall slab with the logo and three price rows."""
    b.box("Pylon_foot", (x - 0.8, y - 0.4, 0.0), (x + 0.8, y + 0.4, 0.5), m.kerb)
    b.box("Pylon", (x - 0.7, y - 0.25, 0.5), (x + 0.7, y + 0.25, 7.0), m.white)
    b.box("Pylon_logo", (x - 0.7, y - 0.27, 5.4), (x + 0.7, y + 0.27, 6.8), m.green)
    b.box("Pylon_drop", (x - 0.3, y - 0.29, 5.6), (x + 0.3, y + 0.29, 6.6), m.yellow)
    for i in range(3):
        z = 4.6 - i * 0.9
        b.box("Price", (x - 0.6, y - 0.27, z), (x + 0.6, y + 0.27, z + 0.7), m.dark)
        b.box("Digits", (x - 0.05, y - 0.28, z + 0.15), (x + 0.55, y + 0.28, z + 0.55), m.yellow)


def forecourt(b, m, L, DP, truck):
    b.box("Forecourt", (0.0, 0.0, -0.05), (L, DP, 0.0), m.slab)
    for x in np.arange(0.0, L, 5.0):                    # slab joints
        b.box("Joint", (x - 0.01, 0.0, 0.0), (x + 0.01, DP, 0.003), m.dark)
    for y in np.arange(0.0, DP, 5.0):
        b.box("Joint", (0.0, y - 0.01, 0.0), (L, y + 0.01, 0.003), m.dark)
    b.box("Drain", (2.0, 2.0, 0.0), (L - 2.0, 2.3, 0.004), m.grate)
    for x0, x1 in ((1.0, 7.0), (L - 7.0, L - 1.0)):     # entry / exit arrows painted on the slabs
        xc = (x0 + x1) / 2
        b.box("Arrow", (xc - 0.1, 3.0, 0.0), (xc + 0.1, 6.0, 0.006), m.line)
    if truck:
        b.box("Truck_lane", (truck[0] - 1.0, 0.0, 0.0), (truck[0] - 0.85, DP, 0.006), m.yellow)


def build(coll, mats, site, rng):
    m = M(mats)
    b = B(coll)
    pr = ext_props.Props(coll)
    s = SITES[site]
    x0, x1, y0, y1, h = s["canopy"]
    forecourt(b, m, s["L"], s["DP"], s["truck"])
    canopy(b, m, x0, x1, y0, y1, h, cols=3 if x1 - x0 > 28 else 2)
    for i in range(s["islands"]):
        xc = x0 + (x1 - x0) * (i + 0.5) / s["islands"]
        island(b, m, pr, xc, y0 + 1.5, y1 - 1.5, rng)
    if s["truck"]:
        tx0, tx1, ty0, ty1, th = s["truck"]
        canopy(b, m, tx0, tx1, ty0, ty1, th)
        for xc in (tx0 + 3.0, tx1 - 3.0):
            island(b, m, pr, xc, ty0 + 2.0, ty1 - 2.0, rng, truck=True)
    b.shop = shop(b, m, *s["shop"], rng, pr, mats)
    sx0, sx1, sy0, sy1 = s["shop"][:4]
    if ext_props.have("compressor"):                    # air compressor column at the side of the shop (true size)
        pr.put("compressor", sx1 + 1.5, sy0 + 1.0, 0.0, 0.0)
    pylon(b, m, s["L"] - 3.0, 1.2)
    return b, m, pr


def context(coll, L, DP):
    asf = bs.lib("asfalt", "Ctx_asfalt", dirt=0.3, wear=0.3)
    grass = bs.lib("gras", "Ctx_gras")
    out = [bs.slab("Ctx_road", (-200, -14, -0.15), (L + 200, -0.01, -0.05), asf, coll=coll),
           bs.slab("Ctx_grass", (-200, -200, -0.2), (L + 200, 200, -0.15), grass, coll=coll)]
    return out


def export(b, pr, site):
    """One Nanite mesh in the CITY frame of assets/city/stadsplan_v2.json -> unreal/export/tank_<site>/."""
    sys.path.insert(0, str(ROOT / "tools" / "street"))
    import export_ue
    name = f"tank_{site}"
    s = SITES[site]
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == name)
    fl, fr = Vector((*poly[1], 0.0)), Vector((*poly[2], 0.0))
    theta = math.atan2(fr.y - fl.y, fr.x - fl.x)
    to_city = Matrix.Translation(fl) @ Matrix.Rotation(theta, 4, "Z")
    assert abs((fr - fl).length - s["L"]) < 0.1, "plan front differs from the model"
    assert abs((Vector((*poly[0], 0.0)) - fl).length - s["DP"]) < 0.1, "plan depth differs from the model"
    objs = [o for o in b.objs if o.type == "MESH" and o.name in bpy.data.objects]
    out = ROOT / "unreal" / "export" / name
    out.mkdir(parents=True, exist_ok=True)
    clear = lambda o: any(mt and mt.name == "Gevel_shopglass" for mt in o.data.materials)      # noqa: E731
    real = export_ue.realize_all({name: [o for o in objs if not clear(o)], f"{name}_glas": [o for o in objs if clear(o)]})
    real = {g: [(me, to_city @ mw) for me, mw in v] for g, v in real.items()}
    used = sorted({mt.name for v in real.values() for me, _ in v for mt in me.materials if mt})
    at = lambda *p: [round(v, 4) for v in to_city @ Vector(p)]      # noqa: E731
    w, lamps = b.shop
    x0, x1, y0, y1 = s["shop"]
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    info = dict(yaw_deg=math.degrees(theta), triangles={}, lamps=[at(*p) for p in lamps], lamp_lm=1800.0, lamp_k=4000.0, lamp_radius_cm=700.0,
                lamp_label=f"{name.capitalize()}_Lamp",
                exposure_rooms=[dict(name="winkel", centre=at(xm, ym, 1.8), size=[x1 - x0 - 0.7, y1 - y0 - 0.7, 3.6], ev100=9.0, ev100_min=7.5, blend=400.0)],
                winkel=dict(naam=w["naam"], lichaam=w["lichaam"], kassier=at(*w["kassier"], 0.02), kassier_yaw=math.degrees(theta) + 180.0, klant=at(*w["klant"], 0.02),
                            kassa=at(*w["kassa"]), midden=at(xm, ym, 1.0), maat=[x1 - x0, y1 - y0], deur=at(xm, y0, 0.02)),
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used},
                props=pr.to_json(to_city, theta))
    if not os.environ.get("LAB_PROPS_KEEP"):
        pr.for_unreal(out)
    assert len(used) <= 60, f"{len(used)} material slots (Nanite: at most 64)"
    for g, v in real.items():
        info["triangles"][g] = export_ue.export_group(g, v, out, {n: n for n in used})
    (out / f"{name}.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[{name}] export: {info['triangles']} triangles, {len(used)} materials", flush=True)


def main():
    a = parse()
    s = SITES[a.id]
    sc = st.setup(argparse.Namespace(samples=a.samples))
    out = pathlib.Path(a.out or ROOT / "renders" / "stad" / f"tank_{a.id}")
    out.mkdir(parents=True, exist_ok=True)
    mats = gevel.materials()
    b, m, pr = build(sc.collection, mats, a.id, random.Random(7))
    print(f"[tank_{a.id}] {len(b.objs)} parts", flush=True)
    if a.export:
        export(b, pr, a.id)
    context(sc.collection, s["L"], s["DP"])
    nrng = np.random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    L, DP = s["L"], s["DP"]
    cams = {
        "weg": ((L * 0.5, -25.0, 1.7), (L * 0.5, DP * 0.5, 3.0), 22),
        "pomp": ((s["canopy"][0] + 2.0, s["canopy"][2] - 3.0, 1.6), (s["canopy"][1], s["canopy"][3], 2.0), 20),
        "winkel": ((L * 0.4, s["shop"][2] - 9.0, 1.7), (L * 0.4, s["shop"][2], 2.5), 22),
        "lucht": ((-30.0, -40.0, 35.0), (L * 0.5, DP * 0.5, 2.0), 30),
    }
    cams.update(b.shop[0]["cams"])
    want = list(cams) if a.cams == "all" else [c for c in a.cams.split(",") if c != "none"]
    for name in want:
        loc, tgt, f = cams[name]
        st.camera(sc, name, loc, tgt, f)
        st.render(sc, name, out, nrng, a.look, dict(building=f"tank_{a.id}", size=[L, DP]))
    if a.save:
        p = ROOT / "assets" / "buildings" / f"tank_{a.id}.blend"
        p.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(p))


if __name__ == "__main__":
    main()
