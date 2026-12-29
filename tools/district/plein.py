"""Stadsaudit 09-12: the Stadshart square in tile 1_5 (with the quay strip of 0_5): the plain klinker street between the
shop rows and the lawn by the water become one pedestrian square, Grote Markt style but on the scale of the place
(13 m winkelstraat opening onto a 24 m square at the water).

- paving: fired clay pavers in 90 degree herringbone laid at 45 degrees (plein_tex.py), bluestone (hardsteen) bands
  and gutters, a bluestone quay coping, a granite kerb where the square meets the road to the north;
- cafe terraces in front of the shop rows: bistro tables with marble tops, woven chairs, 3 x 3 m market parasols
  (one colour per cafe), planters at the ends;
- a bluestone fountain on the square, limes in cast-iron tree grates, the city's lamp posts, benches facing the water
  and the fountain, bins, Amsterdammertjes along the road, bike racks full of bikes along the west row.
build(coll, rng) works in plan coordinates; SQUARE is the area the tile ground under it is covered by.
"""
import math
import pathlib
import sys

import bpy  # noqa: I001
import bmesh
from mathutils import Matrix

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import polder2 as p2  # noqa: E402  (scanned trees; puts tools/facade etc. on sys.path)
from polder2 import bs, sp, _curve  # noqa: E402
import aankleding as ak  # noqa: E402

TILE = ("stad2", "1_5")           # Rafi 09-12: car-free square + shop street, built with this tile (the quay strip reaches into 0_5)
Z = 0.13                          # square level: flush over the old street, pavements and verges
SQUARE = [(102.1, 531.0), (114.8, 531.0), (116.2, 579.8), (92.2, 580.0), (100.0, 560.0), (61.0, 560.0),
          (61.0, 554.3), (102.1, 554.3)]
QUAY = [((61.0, 560.0), (100.0, 560.0)), ((100.0, 560.0), (92.2, 580.0))]
FOUNTAIN = (105.5, 569.0)


TREES = ((104.1, 535.0), (104.1, 547.0), (112.2, 575.2), (98.5, 573.5), (68.0, 557.6), (79.0, 557.6))   # limes in grates


def inside(p, poly=SQUARE):
    x, y = p[0], p[1]
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


# ---------------------------------------------------------------------------- materials
def M():
    mat = ak.mat
    return dict(
        keper=mat("PL_keper", keper_mat),
        hardsteen=mat("PL_hardsteen", lambda n: bs.lib("beton", n, color=(0.24, 0.25, 0.26), dirt=0.5, wear=0.4)),
        graniet=mat("PL_graniet", lambda n: bs.simple(n, (0.46, 0.45, 0.43), 0.55, noise=0.5, scale=60.0)),
        gietijzer=ak.paint("PL_gietijzer", (0.035, 0.04, 0.038), wear=0.3, rust=0.35),
        frame=ak.paint("PL_stoelframe", (0.03, 0.03, 0.03), wear=0.15, rust=0.0, dirt=0.2),
        riet=mat("PL_riet", lambda n: bs.simple(n, (0.33, 0.21, 0.10), 0.7, noise=0.6, scale=180.0)),
        riet2=mat("PL_riet2", lambda n: bs.simple(n, (0.62, 0.55, 0.42), 0.7, noise=0.6, scale=180.0)),
        marmer=mat("PL_marmer", lambda n: bs.simple(n, (0.84, 0.83, 0.79), 0.22, noise=0.15, scale=8.0)),
        hout=mat("PL_bankhout", lambda n: bs.lib("hout_kaal", n, dirt=0.35)),
        bak=ak.paint("PL_afvalbak", (0.05, 0.13, 0.08), wear=0.25, rust=0.1),
        water=mat("PL_water", water_mat),
        brons=mat("PL_brons", lambda n: bs.simple(n, (0.20, 0.25, 0.18), 0.45, metallic=0.9, noise=0.4, scale=6.0)),
        pmats=sp.materials(),
    )


def keper_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value[2] = math.radians(45.0)       # laid at 45 degrees to the street
    mp.inputs["Scale"].default_value = (0.5, 0.5, 1.0)                # the texture covers 2.0 m
    nt.links.new(uv.outputs[0], mp.inputs[0])

    def img(f, cs):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(ROOT / "assets" / "decals" / "plein" / f), check_existing=True)
        t.image.colorspace_settings.name = cs
        nt.links.new(mp.outputs[0], t.inputs[0])
        return t
    d, n, r = img("keper_diff.png", "sRGB"), img("keper_nor.png", "Non-Color"), img("keper_rough.png", "Non-Color")
    nt.links.new(d.outputs[0], b.inputs["Base Color"])
    nt.links.new(r.outputs[0], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 1.0
    nt.links.new(n.outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    return m


def water_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.012, 0.018, 0.014, 1)
    b.inputs["Roughness"].default_value = 0.03
    b.inputs["IOR"].default_value = 1.33
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.2
    nz.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.08
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


# ---------------------------------------------------------------------------- ground
def poly_face(name, poly, z, mat_, coll):
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, y in poly]
    edges = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat_, coll)


def strip(bm, a, b, w, z):
    """A flat band of width w from a to b at height z (a bluestone band or gutter)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in ((a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny),
                                                          (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny))])
    f.normal_update()
    if f.normal.z < 0:
        f.normal_flip()


def ground(coll, m):
    out = [poly_face("PL_plein", SQUARE, Z, m["keper"], coll)]
    bm = bmesh.new()
    zb = Z + 0.002
    for y in (538.0, 545.5, 553.0):                                   # cross bands over the winkelstraat
        strip(bm, (102.1, y), (114.8 + (y - 531.0) * 0.027, y), 0.3, zb)
    strip(bm, (113.0, 531.0), (114.5, 579.6), 0.45, zb)              # gutter in front of the east row's terraces
    strip(bm, (102.6, 531.0), (102.6, 554.0), 0.3, zb)               # along the west row
    strip(bm, (61.0, 554.6), (102.1, 554.6), 0.3, zb)                # along the north face of the west block
    for a, b in QUAY:                                                # quay coping, 0.45 m, flush with the paving
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        ix, iy = dy / L * 0.22, -dx / L * 0.22                        # inward (the water lies left of a -> b)
        strip(bm, (a[0] + ix, a[1] + iy), (b[0] + ix, b[1] + iy), 0.45, zb)
    n = 64                                                           # ring round the fountain
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        r0, r1 = 3.3, 3.6
        f = bm.faces.new([bm.verts.new((FOUNTAIN[0] + r * math.cos(a), FOUNTAIN[1] + r * math.sin(a), zb))
                          for r, a in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    bs.uv_world(bm)
    out.append(bs.mesh_obj("PL_hardsteen", bm, m["hardsteen"], coll))
    # granite kerb where the square meets the road (the road lies 0.11 m lower)
    out.append(bs.slab("PL_band", (92.6, 579.75, -0.1), (116.2, 580.05, Z), m["graniet"], coll=coll))
    for k in range(int((116.0 - 93.5) / 1.6) + 1):                    # Amsterdammertjes along it
        out.append(sp.bollard(f"PL_paal{k}", (93.5 + k * 1.6, 579.35, Z), m["pmats"], coll))
    return out


# ---------------------------------------------------------------------------- furniture
def chair(name, m, coll, rng):
    """Woven bistro chair: black aluminium tube frame, seat and back in two-tone weave; facing +y."""
    weave = m["riet"] if rng.random() < 0.6 else m["riet2"]
    parts = [bs.slab(name + "_zit", (-0.21, -0.2, 0.44), (0.21, 0.2, 0.47), weave, coll=coll, bevel=0.01)]
    parts.append(bs.slab(name + "_rug", (-0.2, -0.24, 0.52), (0.2, -0.215, 0.86), weave, coll=coll,
                         rot=Matrix.Rotation(-0.18, 3, "X"), pivot=(0, -0.22, 0.47)))
    tubes = []
    for sx in (-1, 1):
        tubes.append([(sx * 0.2, 0.19, 0.0, 0.012), (sx * 0.2, 0.18, 0.44, 0.012)])
        tubes.append([(sx * 0.22, -0.24, 0.0, 0.012), (sx * 0.2, -0.21, 0.44, 0.012), (sx * 0.2, -0.27, 0.88, 0.012)])
        tubes.append([(sx * 0.21, 0.2, 0.62, 0.01), (sx * 0.21, -0.05, 0.64, 0.01), (sx * 0.2, -0.24, 0.66, 0.01)])
    tubes.append([(-0.2, -0.27, 0.88, 0.012), (0.2, -0.27, 0.88, 0.012)])
    parts.append(_curve(name + "_frame", tubes, m["frame"], coll, bevel=1.0, res=2))
    return parts


def table(name, m, coll):
    return [bs.lathe(name + "_blad", [(0, 0.72), (0.30, 0.72), (0.30, 0.745), (0, 0.745)], m["marmer"], (0, 0, 0),
                     segs=32, coll=coll),
            bs.lathe(name + "_voet", [(0, 0), (0.24, 0), (0.22, 0.02), (0.05, 0.06), (0.03, 0.12), (0.025, 0.68),
                                      (0.08, 0.72), (0, 0.72)], m["gietijzer"], (0, 0, 0), segs=20, coll=coll)]


def parasol(name, rgb, m, coll, size=3.0, h=2.75):
    canvas = ak.mat(f"PL_doek{rgb}", lambda n: bs.simple(n, rgb, 0.85, noise=0.15, scale=12.0))
    s, zc = size / 2, h - 0.5
    bm = bmesh.new()
    apex = bm.verts.new((0, 0, h))
    cs = [bm.verts.new((x, y, zc)) for x, y in ((-s, -s), (s, -s), (s, s), (-s, s))]
    for i in range(4):
        bm.faces.new((cs[i], cs[(i + 1) % 4], apex))
    for i in range(4):                                         # valance
        a, b = cs[i].co, cs[(i + 1) % 4].co
        vs = [bm.verts.new(p) for p in ((a.x, a.y, zc), (b.x, b.y, zc), (b.x, b.y, zc - 0.22), (a.x, a.y, zc - 0.22))]
        bm.faces.new(vs)
    bm.normal_update()
    bs.uv_world(bm)
    parts = [bs.mesh_obj(name + "_doek", bm, canvas, coll)]
    ribs = [[(0, 0, h - 0.6, 0.012), (x * 0.98, y * 0.98, zc + 0.02, 0.01)] for x, y in ((-s, -s), (s, -s), (s, s), (-s, s))]
    parts.append(_curve(name + "_baleinen", ribs, m["frame"], coll))
    parts.append(bs.lathe(name + "_stok", [(0, 0), (0.025, 0), (0.025, h + 0.08), (0, h + 0.1)], m["hout"], (0, 0, 0),
                          segs=12, coll=coll))
    parts.append(bs.slab(name + "_voet", (-0.3, -0.3, 0), (0.3, 0.3, 0.09), m["gietijzer"], coll=coll, bevel=0.01))
    return parts


def terras(name, x0, x1, y0, y1, yaw, rgb, m, coll, rng, out):
    """Tables in rows across the terrace rect (plan, axis aligned), two chairs each facing the square direction
    `yaw` (the way the guests look), parasols over pairs of rows, planters at the two ends."""
    k = 0
    ux, uy = math.cos(yaw), math.sin(yaw)
    rows = []
    long_x = (x1 - x0) > (y1 - y0)
    n_along = int(((x1 - x0) if long_x else (y1 - y0)) / 1.7)
    n_deep = max(1, int(((y1 - y0) if long_x else (x1 - x0)) / 1.5))
    for i in range(n_along):
        for j in range(n_deep):
            t_a = (i + 0.5) / n_along
            t_d = (j + 0.5) / n_deep
            x = x0 + (t_a if long_x else t_d) * (x1 - x0)
            y = y0 + (t_d if long_x else t_a) * (y1 - y0)
            if rng.random() < 0.1:
                continue
            ak.group(f"{name}_tafel{k}", table(f"{name}_t{k}", m, coll), (x, y, Z), rng.uniform(0, 6.28), coll)
            px, py = -uy, ux                                    # chairs side by side, across the view
            for c in (-1, 1):
                if rng.random() < 0.08:
                    continue
                cx = x + c * px * 0.42 - ux * 0.28
                cy = y + c * py * 0.42 - uy * 0.28
                ak.group(f"{name}_stoel{k}{c}", chair(f"{name}_s{k}{c}", m, coll, rng), (cx, cy, Z),
                         yaw - math.pi / 2 + rng.uniform(-0.3, 0.3), coll)
            rows.append((x, y))
            k += 1
    ps = max(1, int(((x1 - x0) if long_x else (y1 - y0)) / 3.3))
    for i in range(ps):
        t = (i + 0.5) / ps
        x = x0 + t * (x1 - x0) if long_x else (x0 + x1) / 2
        y = (y0 + y1) / 2 if long_x else y0 + t * (y1 - y0)
        ak.group(f"{name}_parasol{i}", parasol(f"{name}_p{i}", rgb, m, coll), (x, y, Z), yaw, coll)
    for e, (x, y) in enumerate(((x0, y0), (x1, y1)) if long_x else ((x0, y0), (x1, y1))):
        ak.plantenbak(f"{name}_bak{e}", (x, y, Z), yaw, coll, rng, size=0.8)
    out.append(name)


def bench(name, m, coll):
    """City bench 1.8 m: five hardwood slats on two cast-iron frames, facing +y."""
    parts = []
    for k, (y, z) in enumerate(((0.18, 0.44), (0.06, 0.44), (-0.06, 0.44))):
        parts.append(bs.slab(f"{name}_zit{k}", (-0.9, y - 0.05, z), (0.9, y + 0.05, z + 0.035), m["hout"], coll=coll,
                             bevel=0.006))
    for k, z in enumerate((0.58, 0.72)):
        parts.append(bs.slab(f"{name}_rug{k}", (-0.9, -0.16, z), (0.9, -0.12, z + 0.09), m["hout"], coll=coll,
                             bevel=0.006, rot=Matrix.Rotation(-0.2, 3, "X"), pivot=(0, -0.14, 0.44)))
    fr = []
    for x in (-0.72, 0.72):
        fr += [[(x, 0.22, 0.0, 0.02), (x, 0.2, 0.43, 0.02)], [(x, -0.14, 0.0, 0.02), (x, -0.13, 0.43, 0.02),
                                                               (x, -0.2, 0.85, 0.02)],
               [(x, 0.24, 0.43, 0.02), (x, -0.13, 0.43, 0.02)], [(x, 0.22, 0.62, 0.018), (x, 0.24, 0.62, 0.018),
                                                                 (x, 0.22, 0.43, 0.018)]]
    parts.append(_curve(name + "_frame", fr, m["gietijzer"], coll, bevel=1.0, res=2))
    return parts


def afvalbak(name, m, coll):
    return [bs.lathe(name, [(0, 0.05), (0.2, 0.05), (0.23, 0.12), (0.23, 0.78), (0.25, 0.80), (0.25, 0.84),
                            (0.12, 0.92), (0.0, 0.93)], m["bak"], (0, 0, 0), segs=24, coll=coll),
            bs.slab(name + "_klep", (-0.12, -0.26, 0.62), (0.12, -0.23, 0.76), m["gietijzer"], coll=coll),
            bs.lathe(name + "_voet", [(0, 0), (0.16, 0), (0.16, 0.05), (0, 0.05)], m["gietijzer"], (0, 0, 0), segs=16,
                     coll=coll)]


def boomrooster(name, m, coll):
    """Cast-iron tree grate 1.5 x 1.5 m: a frame and concentric slotted rings round the trunk."""
    parts = [bs.slab(f"{name}_r{k}", lo, hi, m["gietijzer"], coll=coll) for k, (lo, hi) in enumerate((
        ((-0.75, -0.75, -0.02), (0.75, -0.69, 0.004)), ((-0.75, 0.69, -0.02), (0.75, 0.75, 0.004)),
        ((-0.75, -0.69, -0.02), (-0.69, 0.69, 0.004)), ((0.69, -0.69, -0.02), (0.75, 0.69, 0.004))))]
    rings = []
    for r in (0.28, 0.38, 0.48, 0.58, 0.66):
        rings.append([(r * math.cos(a), r * math.sin(a), -0.005, 0.016)
                      for a in [2 * math.pi * k / 48 for k in range(49)]])
    for k in range(12):
        a = 2 * math.pi * k / 12
        rings.append([(0.26 * math.cos(a), 0.26 * math.sin(a), -0.005, 0.014),
                      (0.72 * math.cos(a), 0.72 * math.sin(a), -0.005, 0.014)])
    parts.append(_curve(name + "_ringen", rings, m["gietijzer"], coll, bevel=1.0, res=1))
    dirt = ak.mat("PL_boomgrond", lambda n: bs.lib("akker", n))
    parts.append(bs.slab(name + "_grond", (-0.7, -0.7, -0.06), (0.7, 0.7, -0.03), dirt, coll=coll))
    return parts


def fontein(name, m, coll):
    hs = m["hardsteen"]
    parts = [bs.lathe(name + "_bak", [(0, 0.0), (2.4, 0.0), (2.4, 0.42), (2.55, 0.45), (2.55, 0.55), (2.1, 0.55),
                                      (2.1, 0.12), (0, 0.12)], hs, (0, 0, 0), segs=96, coll=coll)]
    parts.append(bs.lathe(name + "_water", [(0, 0.40), (2.1, 0.40)], m["water"], (0, 0, 0), segs=96, coll=coll))
    parts.append(bs.lathe(name + "_zuil", [(0, 0.12), (0.45, 0.12), (0.45, 0.3), (0.28, 0.36), (0.22, 1.1),
                                           (0.3, 1.16), (0.9, 1.28), (0.95, 1.4), (0.85, 1.42), (0.3, 1.36),
                                           (0.16, 1.45), (0.14, 2.2), (0.22, 2.28), (0.1, 2.4), (0.0, 2.42)],
                          hs, (0, 0, 0), segs=64, coll=coll))
    parts.append(bs.lathe(name + "_schaalwater", [(0, 1.38), (0.86, 1.38)], m["water"], (0, 0, 0), segs=48, coll=coll))
    # a bronze heron on the top (just its shape: body, neck, beak, legs) -- the city's water bird
    b = m["brons"]
    parts.append(_curve(name + "_reiger", [
        [(0, -0.12, 2.6, 0.09), (0, 0.0, 2.68, 0.11), (0, 0.14, 2.72, 0.07)],                 # body
        [(0, 0.14, 2.72, 0.04), (0, 0.2, 2.9, 0.03), (0, 0.16, 3.02, 0.03), (0, 0.22, 3.1, 0.035)],   # neck, head
        [(0, 0.22, 3.1, 0.02), (0, 0.38, 3.08, 0.004)],                                       # beak
        [(0, -0.2, 2.62, 0.04), (0, -0.34, 2.55, 0.01)],                                      # tail
        [(-0.04, 0.0, 2.6, 0.012), (-0.05, 0.02, 2.42, 0.01)], [(0.04, 0.0, 2.6, 0.012), (0.05, -0.02, 2.42, 0.01)],
    ], b, coll, bevel=1.0, res=4))
    return parts


# ---------------------------------------------------------------------------- the square
def build(coll, rng, trees=None):
    """trees: a list (build_tile) gets the lime spots for Unreal's tree instances; None places the scans here (review)."""
    m = M()
    out = ground(coll, m)
    ak.group("PL_fontein", fontein("PL_f", m, coll), (FOUNTAIN[0], FOUNTAIN[1], Z), 0.6, coll)
    for k, (x, y) in enumerate(TREES):
        ak.group(f"PL_rooster{k}", boomrooster(f"PL_br{k}", m, coll), (x, y, Z), 0.0, coll)
        if trees is None:
            p2.tree("linde", f"PL_linde{k}", (x, y, Z - 0.05), rng, coll, rng.uniform(10.0, 13.0))
        else:
            trees.append((x, y))
    for k, (x, y) in enumerate(((103.3, 541.0), (103.3, 552.0), (96.0, 566.0), (110.6, 578.8), (73.9, 559.1),
                                (90.5, 559.1))):
        sp.lamp_post(f"PL_lamp{k}", (x, y, Z), m["pmats"], coll)
    terras("PL_terras_a", 112.3, 114.9, 557.0, 572.5, math.pi, (0.80, 0.76, 0.66), m, coll, rng, out)
    terras("PL_terras_b", 112.0, 114.7, 538.5, 552.0, math.pi, (0.06, 0.17, 0.10), m, coll, rng, out)
    terras("PL_terras_c", 84.5, 101.0, 555.2, 558.3, math.pi / 2, (0.30, 0.04, 0.06), m, coll, rng, out)
    for k, (x, y, yaw) in enumerate(((71.4, 558.6, math.pi / 2), (76.4, 558.6, math.pi / 2),
                                     (101.4, 569.0, 0.0), (105.5, 574.4, -math.pi / 2), (95.8, 562.4, math.pi * 0.62))):
        ak.group(f"PL_bank{k}", bench(f"PL_b{k}", m, coll), (x, y, Z), yaw - math.pi / 2, coll)
    for k, (x, y) in enumerate(((103.4, 533.2), (99.2, 562.0), (111.6, 555.0), (65.6, 559.0))):
        ak.group(f"PL_afvalbak{k}", afvalbak(f"PL_ab{k}", m, coll), (x, y, Z), rng.uniform(0, 6.28), coll)
    for k, (y0, n) in enumerate(((537.0, 4), (548.6, 4))):
        ak.fietsenrek(f"PL_rek{k}", (104.2, y0, Z), math.pi / 2, n, coll, rng)
    ak.fietsenrek("PL_rek_kade", (61.9, 558.9, Z), 0.0, 3, coll, rng)
    return out


def clear(coll_objects):
    """The tile's own lamps, bollards, front dressing and bikes on the square go: the square brings its own."""
    import mathutils
    gone = []
    for o in list(coll_objects):
        if o.parent or o.name.split("_")[0] not in ("Lamp", "Post", "Dress", "Bike"):
            continue
        p = o.matrix_world.translation
        if o.type == "MESH" and len(o.data.vertices):
            bb = [o.matrix_world @ mathutils.Vector(c) for c in o.bound_box]
            p = sum(bb, mathutils.Vector()) / 8
        if inside((p.x, p.y)):
            gone += [o] + list(o.children_recursive)
    for o in gone:
        bpy.data.objects.remove(o)
    return len(gone)
