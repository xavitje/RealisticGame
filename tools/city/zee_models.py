"""Stad v2 step 5: the sea front. A North Sea dike (basalt setting, asphalt revetment, grazed grass, a cycle path on
the crown), a sand beach with timber groynes west of the harbour, two harbour piers of armour rock with a red and a
green harbour light on their heads, a red cast-iron lighthouse on the dike, and the sea itself (FFT ocean, whitecaps).
Review render for Rafi first, Unreal later.

Run: python tools/city/zee_models.py -- [--samples 64] [--res 1600x900] [--views pier,dijk,strand]
Writes renders/stad/zee/<view>.png.

Local frame: the dike crown runs along x at y = 0, the sea is +y, mean sea level z = 0. The harbour mouth sits at
x = 0: the piers leave the coast at x = +-170 and curve towards each other, heads 120 m apart at y = 430.
Lights follow IALA region A: entering from sea, red to port (the east pier), green to starboard (the west pier).
Scans (CC0, not in git): python tools/fetch_assets.py --model boulder_01 rock_07 namaqualand_boulder_02
  namaqualand_boulder_04 namaqualand_boulder_05 ocean_buoy lifebuoy  (+ the groen.py list)
"""
import argparse
import math
import random
import sys

import bpy  # noqa: I001
import bmesh
import numpy as np
from mathutils import Matrix, Vector

import ring_models as rm  # noqa: E402  (puts tools/facade etc. on sys.path)
import groen  # noqa: E402
from ring_models import bs, st, _curve, mat  # noqa: E402

CREST = 8.0                                       # dike crown above mean sea level


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--views", default="pier,dijk,strand")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------- materials
def wet_line(m, z_algae=1.6, z_wet=2.6):
    """Make a scanned rock / timber material tidal: green-black algae below z_algae (world z), dark and glossy up to
    the splash line z_wet. Inserted between the colour texture and the BSDF."""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    N, L = nt.nodes, nt.links
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep.inputs[0])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.5
    L.new(geo.outputs["Position"], nz.inputs["Vector"])
    zz = N.new("ShaderNodeMath")                              # a ragged tide line
    zz.operation = "MULTIPLY_ADD"
    L.new(nz.outputs["Fac"], zz.inputs[0])
    zz.inputs[1].default_value = 0.6
    L.new(sep.outputs[2], zz.inputs[2])
    alg = N.new("ShaderNodeMapRange")
    alg.inputs["From Min"].default_value, alg.inputs["From Max"].default_value = z_algae + 0.3, z_algae - 0.3
    L.new(zz.outputs[0], alg.inputs["Value"])
    wet = N.new("ShaderNodeMapRange")
    wet.inputs["From Min"].default_value, wet.inputs["From Max"].default_value = z_wet + 0.3, z_wet - 0.5
    L.new(zz.outputs[0], wet.inputs["Value"])
    dark = N.new("ShaderNodeMix")
    dark.data_type = "RGBA"
    dark.blend_type = "MULTIPLY"
    L.new(wet.outputs[0], dark.inputs["Factor"])
    if src:
        L.new(src, dark.inputs["A"])
    else:
        dark.inputs["A"].default_value = b.inputs["Base Color"].default_value
    dark.inputs["B"].default_value = (0.45, 0.45, 0.42, 1)
    green = N.new("ShaderNodeMix")
    green.data_type = "RGBA"
    L.new(alg.outputs[0], green.inputs["Factor"])
    L.new(dark.outputs["Result"], green.inputs["A"])
    green.inputs["B"].default_value = (0.018, 0.028, 0.012, 1)
    L.new(green.outputs["Result"], b.inputs["Base Color"])
    rough = N.new("ShaderNodeMapRange")                       # wet = glossy
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.8, 0.25
    L.new(wet.outputs[0], rough.inputs["Value"])
    if not b.inputs["Roughness"].is_linked:
        L.new(rough.outputs[0], b.inputs["Roughness"])
    return m


def rocks():
    """Armour rock for the piers: scanned boulders, made grey-black like Dutch basalt / granite breakwater stone,
    with the tide line on them."""
    cname = "G_breuksteen"
    if cname in bpy.data.collections:
        return bpy.data.collections[cname]
    coll = bpy.data.collections.new(cname)
    for a, s in (("boulder_01", 1.4), ("namaqualand_boulder_02", 1.0), ("namaqualand_boulder_04", 0.9),
                 ("namaqualand_boulder_05", 1.6), ("rock_07", 7.0)):
        for o in groen.variants(a, lod="LOD2").objects:
            if "_tidal_scaled" not in o.data.name:                          # bake the size in: instancing resets transforms
                o.data.transform(Matrix.Scale(s, 4))
                o.data.name += "_tidal_scaled"
            for ms in o.material_slots:
                m = ms.material
                if "_tidal" not in m.name:
                    m.name += "_tidal"
                    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                    if b.inputs["Base Color"].is_linked:                # desaturate the scan towards basalt grey
                        hs = m.node_tree.nodes.new("ShaderNodeHueSaturation")
                        hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value = 0.25, 0.55
                        m.node_tree.links.new(b.inputs["Base Color"].links[0].from_socket, hs.inputs["Color"])
                        m.node_tree.links.new(hs.outputs[0], b.inputs["Base Color"])
                    wet_line(m)
            coll.objects.link(o)
    return coll


def sea_material(name, calm=False):
    """North Sea water: dark grey-green, glossy, fresnel from IOR 1.33, whitecaps from the ocean's foam layer, and a
    fine ripple bump on top of the FFT waves."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.010, 0.022, 0.020, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Subsurface Weight"].default_value = 0.0
    tc = N.new("ShaderNodeTexCoord")
    rip = N.new("ShaderNodeTexNoise")
    rip.inputs["Scale"].default_value, rip.inputs["Detail"].default_value = 2.5 if not calm else 1.5, 10.0
    L.new(tc.outputs["Object"], rip.inputs["Vector"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25 if not calm else 0.06
    bump.inputs["Distance"].default_value = 0.05
    L.new(rip.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs[0], b.inputs["Normal"])
    if calm:
        return m
    foam = N.new("ShaderNodeAttribute")
    foam.attribute_name = "foam"
    fr = N.new("ShaderNodeMapRange")
    fr.inputs["From Min"].default_value, fr.inputs["From Max"].default_value = 0.35, 0.9
    L.new(foam.outputs["Fac"], fr.inputs["Value"])
    streak = N.new("ShaderNodeTexNoise")
    streak.inputs["Scale"].default_value, streak.inputs["Detail"].default_value = 3.0, 10.0
    L.new(tc.outputs["Object"], streak.inputs["Vector"])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    L.new(fr.outputs[0], mul.inputs[0])
    L.new(streak.outputs["Fac"], mul.inputs[1])
    cut = N.new("ShaderNodeMapRange")
    cut.inputs["From Min"].default_value, cut.inputs["From Max"].default_value = 0.2, 0.45
    L.new(mul.outputs[0], cut.inputs["Value"])
    w = N.new("ShaderNodeBsdfPrincipled")
    w.inputs["Base Color"].default_value = (0.75, 0.78, 0.76, 1)
    w.inputs["Roughness"].default_value = 0.7
    mx = N.new("ShaderNodeMixShader")
    L.new(cut.outputs[0], mx.inputs[0])
    L.new(b.outputs[0], mx.inputs[1])
    L.new(w.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m


def M():
    return dict(
        asf=mat("Z_asfalt", lambda n: bs.lib("asfalt", n, dirt=0.3, wear=0.3)),
        fiets=mat("Z_fietspad", lambda n: bs.lib("asfalt", n, color=(0.55, 0.18, 0.14), dirt=0.3)),
        bekleding=mat("Z_bekleding", lambda n: wet_line(bs.lib("asfalt", n, color=(0.55, 0.55, 0.55), dirt=0.6,
                                                                 wear=0.6))),
        basalt=mat("Z_basalt", lambda n: wet_line(bs.lib("basalt", n))),
        beton=mat("Z_beton", lambda n: wet_line(bs.lib("beton", n, dirt=0.6, wear=0.4), 1.4, 3.0)),
        kern=mat("Z_kern", lambda n: wet_line(bs.simple(n, (0.04, 0.04, 0.04), 0.8, noise=0.4, scale=2))),
        zand=mat("Z_zand", lambda n: wet_line(bs.lib("zand", n, color=(1.2, 1.1, 0.92)), -1.0, 0.7)),  # pale North Sea sand
        zode=mat("Z_zode", lambda n: groen_matte(bs.lib("weiland", n, color=(0.30, 0.46, 0.21)))),
        paal=mat("Z_paal", lambda n: wet_line(bs.lib("hout_kaal", n, dirt=0.6, wear=0.6), 1.0, 2.0)),
        lijn=rm.M()["lijn"],
        hek=mat("Z_hek", lambda n: bs.lib("metaal_geverfd", n, color=(0.55, 0.56, 0.55), wear=0.3, rust=0.35)),
        rood=mat("Z_rood", lambda n: bs.lib("metaal_geverfd", n, color=(0.42, 0.025, 0.02), wear=0.25, rust=0.3)),
        groen=mat("Z_groen", lambda n: bs.lib("metaal_geverfd", n, color=(0.02, 0.20, 0.06), wear=0.25, rust=0.3)),
        wit=mat("Z_wit", lambda n: bs.lib("metaal_geverfd", n, color=(0.80, 0.80, 0.77), wear=0.2, rust=0.15)),
        zwart=mat("Z_zwart", lambda n: bs.lib("metaal_geverfd", n, color=(0.03, 0.03, 0.03), wear=0.2, rust=0.2)),
        glas=mat("Z_glas", lambda n: bs.lib("glas", n, dirt=0.3)),
    )


def groen_matte(m):
    for nd in m.node_tree.nodes:
        if nd.type == "BSDF_PRINCIPLED":
            for k, v in (("Roughness", 1.0), ("Specular IOR Level", 0.15)):
                for lk in list(nd.inputs[k].links):
                    m.node_tree.links.remove(lk)
                nd.inputs[k].default_value = v
    return m


def lamp(name, rgb, strength):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Emission Color"].default_value = (*rgb, 1)
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Transmission Weight"].default_value = 0.6
    b.inputs["Roughness"].default_value = 0.1
    return m


# ---------------------------------------------------------------------------- geometry helpers
def sweep(name, path, profile, m, coll, closed=False):
    """Sweep a (n, z) cross-section along an xy path (n = sideways, positive to the left of the direction)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rings = []
    acc = 0.0
    for i, p in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        d = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized()
        left = Vector((-d.y, d.x, 0))
        if i:
            acc += (Vector(p) - Vector(path[i - 1])).length
        rings.append(([bm.verts.new((p[0] + left.x * n, p[1] + left.y * n, z)) for n, z in profile], acc))
    for k in range(len(rings) - 1):
        (r0, s0), (r1, s1) = rings[k], rings[k + 1]
        for j in range(len(profile) - (0 if closed else 1)):
            jj = (j + 1) % len(profile)
            f = bm.faces.new((r0[j], r1[j], r1[jj], r0[jj]))
            for lp, (u, v) in zip(f.loops, ((j, s0), (j, s1), (jj, s1), (jj, s0))):
                lp[uv].uv = (profile[u][0] * 0.25 + profile[u][1] * 0.25, v * 0.25)
    bm.normal_update()
    return bs.mesh_obj(name, bm, m, coll)


def arc(pts, n=60):
    """A smooth path through control points (Catmull-Rom), n samples."""
    P = [Vector((*p, 0)) for p in pts]
    P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(n + 1):
        t = i / n * (len(P) - 3)
        k = min(int(t), len(P) - 4)
        u = t - k
        p0, p1, p2, p3 = P[k:k + 4]
        q = 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)
        out.append((q.x, q.y))
    return out


# ---------------------------------------------------------------------------- dike, beach, groynes
DIKE = [(-34, 0.0), (-6, CREST - 0.0), (-3, CREST), (3, CREST), (15, 5.0), (23, 3.0), (35, -0.6), (42, -2.5)]


def dike(m, coll, x0, x1, beach):
    """Sea dike along x: inner grass slope, crown with a red cycle path, outer grass slope down to an asphalt
    revetment and a basalt setting at the water line. With a beach in front (west) the setting is buried in sand."""
    out = dict()
    out["binnen"] = groen.strip(f"Z_binnen{x0}", [(-34, 0.0), (-20, 4.0), (-6, CREST - 0.05), (-3, CREST), (-1.6, CREST)],
                                x0, x1, 4.0, m["zode"], coll)
    bs.slab(f"Z_fiets{x0}", (x0, -1.6, CREST - 0.05), (x1, 1.6, CREST + 0.04), m["fiets"], coll=coll)
    out["buiten"] = groen.strip(f"Z_buiten{x0}", [(1.6, CREST), (3, CREST), (9, 6.6), (15, 5.0)], x0, x1, 4.0, m["zode"],
                                coll)
    groen.strip(f"Z_asfaltbekleding{x0}", [(15, 5.0), (23, 3.0)], x0, x1, 10.0, m["bekleding"], coll)
    if beach:
        groen.strip(f"Z_strand{x0}", [(23, 3.0), (30, 2.6), (60, 1.6), (100, 0.2), (140, -1.2), (220, -3.0)],
                    x0, x1, 10.0, m["zand"], coll)
    else:
        groen.strip(f"Z_basalt{x0}", [(23, 3.0), (35, -0.6), (42, -2.5)], x0, x1, 10.0, m["basalt"], coll)
    for x in np.arange(x0 + 2, x1, 3.0):                                       # grazing fence on the outer slope
        _curve(f"Z_rasterpaal{x:.0f}", [[(x, 4.2, CREST - 0.5, 0.05), (x, 4.2, CREST + 0.8, 0.045)]], m["paal"], coll,
               res=1)
    _curve(f"Z_raster{x0}", [[(x0, 4.2, CREST - 0.15 + z, 0.003), (x1, 4.2, CREST - 0.15 + z, 0.003)]
                             for z in (0.3, 0.6, 0.9)], m["hek"], coll, res=0)
    return out


def dike_stairs(m, coll, x):
    """Concrete steps down the outer slope with a galvanised handrail, to the beach."""
    for k in range(26):
        y = 3.2 + k * 0.8
        z = CREST - k * (CREST - 3.0) / 25
        bs.slab(f"Z_trede{x}{k}", (x - 1.2, y, z - 0.6), (x + 1.2, y + 0.82, z), m["beton"], coll=coll)
    for s in (-1.3, 1.3):
        pts = [(x + s, 3.2 + k * 0.8, CREST - k * (CREST - 3.0) / 25 + 0.95, 0.025) for k in range(0, 26, 5)]
        posts = [[(px, py, pz - 0.95, 0.03), (px, py, pz, 0.03)] for px, py, pz, _ in pts]
        _curve(f"Z_leuning{x}{s}", [pts] + posts, m["hek"], coll, res=1)


def groyne(m, coll, x, rng):
    """Paalhoofd: two staggered rows of oak piles, weathered and green below the tide line, sticking 0.3-1.6 m out of
    the sand, a few missing or snapped, running from the beach into the sea; rubble round the far end."""
    for row in (-0.2, 0.2):
        y = 45.0
        while y < 250.0:
            yy = y + (0.15 if row > 0 else 0.0)
            zg = sand_z(yy)
            if rng.random() > 0.08:
                top = max(zg, 0.4) + rng.uniform(0.3, 1.6)
                _curve(f"Z_paal{x}{row}{y:.1f}", [[(x + row, yy, zg - 1.0, 0.16), (x + row + rng.uniform(-0.03, 0.03), yy,
                                                                                    top, 0.14)]], m["paal"], coll, res=2)
            y += 0.33


def sand_z(y):
    prof = [(23, 3.0), (30, 2.6), (60, 1.6), (100, 0.2), (140, -1.2), (220, -3.0)]
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]):
        if y0 <= y <= y1:
            return z0 + (z1 - z0) * (y - y0) / (y1 - y0)
    return prof[-1][1]


def beach_dressing(m, coll, x0, x1, rng):
    """The high-water line (vloedlijn): a band of dark weed, shell grit, pebbles and driftwood at y ~ 58-64; red and
    white beach poles (strandpalen) every 250 m at the dike foot."""
    for k in range(int((x1 - x0) / 1.2)):
        x = x0 + k * 1.2 + rng.uniform(-0.6, 0.6)
        y = 61 + 2.5 * math.sin(x * 0.013) + rng.uniform(-1.5, 1.5)
        z = sand_z(y)
        for _ in range(3):                                                     # shell grit and small pebbles
            groen.one("rock_07", coll, (x + rng.uniform(-0.6, 0.6), y + rng.uniform(-0.5, 0.5), z - 0.01),
                      rng.uniform(0, 6.3), rng, rng.uniform(0.06, 0.16))
        if rng.random() < 0.06:
            L = rng.uniform(0.6, 2.2)
            a = rng.uniform(0, 3.14)
            _curve(f"Z_drijfhout{k}", [[(x, y, z + 0.04, 0.05), (x + L * math.cos(a), y + L * math.sin(a), z + 0.03,
                                                                  0.035)]], m["paal"], coll, res=1)
    wier = mat("Z_wier", lambda n: bs.simple(n, (0.02, 0.022, 0.012), 0.5, noise=0.5, scale=4))
    for k in range(int((x1 - x0) / 2.5)):                                      # the weed band: ragged, nearly continuous
        x = x0 + k * 2.5 + rng.uniform(0, 1.5)
        y = 61 + 2.5 * math.sin(x * 0.013) + rng.uniform(-0.4, 0.4)
        w, d = rng.uniform(0.8, 3.0), rng.uniform(0.15, 0.6)
        bs.slab(f"Z_vloedlijn{k}", (x, y - d / 2, sand_z(y) - 0.01), (x + w, y + d / 2, sand_z(y) + 0.012), wier, coll=coll)
    for k, x in enumerate(range(int(x0) + 100, int(x1), 250)):              # strandpalen with their km number
        z = sand_z(30)
        for j in range(5):
            mm = m["rood"] if j % 2 == 0 else m["wit"]
            _curve(f"Z_strandpaal{k}_{j}", [[(x, 30, z + j * 0.5, 0.11), (x, 30, z + j * 0.5 + 0.5, 0.11)]], mm, coll, res=2)


# ---------------------------------------------------------------------------- piers and lights
PIER = [(-4.0, 4.5), (4.0, 4.5)]
SLOPE_L = [(4.0, 4.5), (11.0, 0.0), (19.0, -5.0)]
SLOPE_R = [(-19.0, -5.0), (-11.0, 0.0), (-4.0, 4.5)]


def pier(name, ctrl, m, coll, rng):
    """A harbour pier: a concrete-topped crown 8 m wide at +4.5 m, armour rock slopes 1:1.6 into the sea on both sides,
    a round head of rock with a concrete platform for the light."""
    path = arc(ctrl, 80)
    out = dict(path=path)
    sweep(name + "_kern", path, [(-19.0, -5.0), (-11.0, 0.0), (-4.0, 4.3), (4.0, 4.3), (11.0, 0.0), (19.0, -5.0)],
          m["kern"], coll)
    sweep(name + "_kruin", path, [(-4.2, 4.3), (-4.2, 4.6), (4.2, 4.6), (4.2, 4.3)], m["beton"], coll)
    out["talud"] = [sweep(name + "_taludL", path, SLOPE_L, m["kern"], coll),
                    sweep(name + "_taludR", path, SLOPE_R, m["kern"], coll)]
    hx, hy = path[-1]
    head = bs.lathe(name + "_kop", [(0, -5), (26, -5), (16, 0.0), (9, 4.3), (0, 4.3)], m["kern"], (hx, hy, 0), segs=48,
                    coll=coll)
    out["kop"] = head
    bs.lathe(name + "_kopplat", [(0, 4.3), (9.2, 4.3), (9.2, 4.6), (0, 4.6)], m["beton"], (hx, hy, 0), segs=48,
             coll=coll)
    for k in range(int(len(path) * 0.95)):                                     # bollards and a rail on the crown
        if k % 8 == 4:
            x, y = path[k]
            bs.lathe(f"{name}_bolder{k}", [(0, 4.6), (0.18, 4.6), (0.15, 5.0), (0.22, 5.05), (0.22, 5.12), (0, 5.12)],
                     m["zwart"], (x, y, 0), segs=16, coll=coll)
    return out


def havenlicht(name, loc, colour, m, coll):
    """Pier head light: a round steel tower (9 m) painted red or green with white bands, a gallery with railing, a
    small lantern with the light inside, a ladder up the side, on a concrete plinth."""
    x, y, z = loc
    c = m["rood"] if colour == "rood" else m["groen"]
    bs.lathe(name + "_voet", [(0, 0), (1.6, 0), (1.6, 0.8), (0, 0.8)], m["beton"], (x, y, z), segs=32, coll=coll)
    for k, (z0, z1, mm) in enumerate(((0.8, 4.0, c), (4.0, 5.2, m["wit"]), (5.2, 7.6, c), (7.6, 8.2, m["wit"]))):
        r0, r1 = 1.05 - 0.04 * z0, 1.05 - 0.04 * z1
        bs.lathe(f"{name}_toren{k}", [(0, z0), (r0, z0), (r1, z1), (0, z1)], mm, (x, y, z), segs=32, coll=coll)
    bs.lathe(name + "_omloop", [(0, 8.2), (1.4, 8.2), (1.4, 8.32), (0, 8.32)], c, (x, y, z), segs=32, coll=coll)
    rail = [[(x + 1.35 * math.cos(a), y + 1.35 * math.sin(a), z + 8.32, 0.02),
             (x + 1.35 * math.cos(a), y + 1.35 * math.sin(a), z + 9.3, 0.02)] for a in np.linspace(0, 2 * math.pi, 17)]
    rail += [[(x + 1.35 * math.cos(a), y + 1.35 * math.sin(a), z + h, 0.022) for a in np.linspace(0, 2 * math.pi, 33)]
             for h in (8.8, 9.3)]
    _curve(name + "_reling", rail, m["wit"], coll, res=1)
    bs.lathe(name + "_lantaarn", [(0, 8.32), (0.55, 8.32), (0.55, 9.6), (0, 9.6)], m["glas"], (x, y, z), segs=24,
             coll=coll)
    bs.lathe(name + "_licht", [(0, 8.6), (0.22, 8.6), (0.22, 9.2), (0, 9.2)],
             lamp(f"Z_licht_{colour}", (0.9, 0.05, 0.03) if colour == "rood" else (0.05, 0.9, 0.2), 6.0), (x, y, z),
             segs=16, coll=coll)
    bs.lathe(name + "_kap", [(0, 9.6), (0.7, 9.6), (0.45, 10.0), (0.06, 10.3), (0, 10.4)], c, (x, y, z), segs=24,
             coll=coll)
    lad = [[(x + 1.08 + 0.05 * s, y + s * 0.22, z + 0.8, 0.018), (x + 0.75 + 0.05 * s, y + s * 0.22, z + 8.2, 0.018)]
           for s in (-1, 1)]
    lad += [[(x + 1.08 - 0.33 * t / 7.4, y - 0.22, z + 0.8 + t, 0.012), (x + 1.08 - 0.33 * t / 7.4, y + 0.22, z + 0.8 + t,
                                                                         0.012)] for t in np.arange(0.3, 7.4, 0.3)]
    _curve(name + "_ladder", lad, m["hek"], coll, res=1)
    bs.slab(name + "_deur", (x - 0.4, y - 1.07, z + 0.8), (x + 0.4, y - 0.9, z + 2.8), c, coll=coll)


def vuurtoren(name, loc, m, coll):
    """A cast-iron lighthouse (28 m): a round tapering tower bolted from plates (seam rings every 2 m), painted red,
    small windows up the shaft, a gallery on brackets with a railing, a glazed lantern with diagonal astragals, a
    black dome with a vent ball and lightning rod; a little entrance porch."""
    x, y, z = loc
    H = 28.0
    bs.lathe(name + "_sokkel", [(0, 0), (4.2, 0), (4.2, 1.0), (3.7, 1.2), (0, 1.2)], m["beton"], (x, y, z), segs=48,
             coll=coll)
    bs.lathe(name + "_schacht", [(0, 1.2), (3.5, 1.2), (2.3, H), (0, H)], m["rood"], (x, y, z), segs=48, coll=coll)
    for k in range(1, 14):                                                     # plate seams
        zz = 1.2 + k * 2.0
        r = 3.5 - 1.2 * (zz - 1.2) / (H - 1.2)
        bs.lathe(f"{name}_naad{k}", [(0, zz - 0.04), (r + 0.03, zz - 0.04), (r + 0.03, zz + 0.04), (0, zz + 0.04)],
                 m["rood"], (x, y, z), segs=48, coll=coll)
    for k in range(6):                                                         # windows spiralling up
        zz = 5.0 + k * 3.8
        a = k * 1.9
        r = 3.5 - 1.2 * (zz - 1.2) / (H - 1.2)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = Vector((x, y, z + zz)) + d * (r - 0.02)
        o = bs.slab(f"{name}_raam{k}", (-0.3, -0.06, -0.55), (0.3, 0.06, 0.55), m["zwart"], coll=coll)
        o.location, o.rotation_euler = c, (0, 0, a + math.pi / 2)
        f = bs.slab(f"{name}_raamlijst{k}", (-0.38, -0.03, -0.63), (0.38, 0.03, 0.63), m["wit"], coll=coll)
        f.location, f.rotation_euler = c - d * 0.03, (0, 0, a + math.pi / 2)
    bs.lathe(name + "_omloop", [(0, H), (3.4, H), (3.4, H + 0.25), (0, H + 0.25)], m["zwart"], (x, y, z), segs=48,
             coll=coll)
    br = [[(x + 2.3 * math.cos(a), y + 2.3 * math.sin(a), z + H - 1.5, 0.08), (x + 3.3 * math.cos(a), y + 3.3 * math.sin(a),
                                                                                 z + H - 0.05, 0.06)]
          for a in np.linspace(0, 2 * math.pi, 17)[:-1]]
    _curve(name + "_consoles", br, m["zwart"], coll, res=1)
    rail = [[(x + 3.3 * math.cos(a), y + 3.3 * math.sin(a), z + H + 0.25, 0.025),
             (x + 3.3 * math.cos(a), y + 3.3 * math.sin(a), z + H + 1.35, 0.025)] for a in np.linspace(0, 2 * math.pi, 33)]
    rail += [[(x + 3.3 * math.cos(a), y + 3.3 * math.sin(a), z + H + h, 0.03) for a in np.linspace(0, 2 * math.pi, 65)]
             for h in (0.8, 1.35)]
    _curve(name + "_reling", rail, m["zwart"], coll, res=1)
    bs.lathe(name + "_lantaarnvoet", [(0, H + 0.25), (2.0, H + 0.25), (2.0, H + 1.1), (0, H + 1.1)], m["rood"],
             (x, y, z), segs=32, coll=coll)
    bs.lathe(name + "_lantaarn", [(0, H + 1.1), (1.9, H + 1.1), (1.9, H + 4.0), (0, H + 4.0)], m["glas"], (x, y, z),
             segs=32, coll=coll)
    bs.lathe(name + "_lamp", [(0, H + 1.8), (0.5, H + 1.9), (0.55, H + 2.6), (0.3, H + 3.1), (0, H + 3.2)],
             lamp("Z_lamp_wit", (1.0, 0.92, 0.75), 3.0), (x, y, z), segs=24, coll=coll)
    ast = []
    for k in range(16):                                                        # diagonal astragals (helical bars)
        a0 = k * 2 * math.pi / 16
        ast.append([(x + 1.92 * math.cos(a0 + t * 0.8), y + 1.92 * math.sin(a0 + t * 0.8), z + H + 1.1 + t * 2.9, 0.025)
                    for t in np.linspace(0, 1, 9)])
    _curve(name + "_roeden", ast, m["zwart"], coll, res=1)
    bs.lathe(name + "_koepel", [(0, H + 4.0), (2.2, H + 4.0), (2.0, H + 4.3), (1.2, H + 5.2), (0.3, H + 5.7),
                                (0, H + 5.75)], m["zwart"], (x, y, z), segs=32, coll=coll)
    bs.lathe(name + "_bol", [(0, H + 5.7), (0.25, H + 5.75), (0.3, H + 6.0), (0.25, H + 6.25), (0, H + 6.3)],
             m["zwart"], (x, y, z), segs=16, coll=coll)
    _curve(name + "_bliksem", [[(x, y, z + H + 6.3, 0.02), (x, y, z + H + 7.6, 0.012)]], m["zwart"], coll, res=0)
    p = Vector((x, y, z))                                                      # entrance porch facing the crown road
    bs.slab(name + "_portaal", (x - 1.1, y - 4.4, z + 1.2), (x + 1.1, y - 2.9, z + 3.6), m["rood"], coll=coll)
    bs.slab(name + "_portaaldak", (x - 1.3, y - 4.6, z + 3.6), (x + 1.3, y - 2.8, z + 3.8), m["zwart"], coll=coll)
    bs.slab(name + "_deur", (x - 0.5, y - 4.43, z + 1.2), (x + 0.5, y - 4.38, z + 3.3), m["zwart"], coll=coll)
    del p


# ---------------------------------------------------------------------------- sea
def sea(coll, m_sea, m_calm):
    """FFT ocean (JONSWAP, 5 Bft from the west) as a 1.5 km tile around the harbour mouth, a calm basin between the
    piers, and a flat far sea to the horizon with the same shader."""
    me = bpy.data.meshes.new("Z_zee")
    me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new("Z_zee", me)
    coll.objects.link(o)
    oc = o.modifiers.new("ocean", "OCEAN")
    oc.geometry_mode = "GENERATE"
    oc.spatial_size, oc.repeat_x, oc.repeat_y, oc.resolution = 80, 18, 18, 12
    oc.spectrum, oc.wind_velocity, oc.wave_alignment, oc.wave_direction = "JONSWAP", 11.0, 0.3, math.radians(-100)
    oc.wave_scale, oc.choppiness, oc.random_seed = 0.9, 1.6, 4
    oc.use_foam, oc.foam_layer_name, oc.foam_coverage = True, "foam", 0.15
    o.location = (-750, 30, 0)                                                 # the tile starts at the dike toe
    o.data.materials.append(m_sea)
    far = bs.slab("Z_zee_ver", (-20000, 1660, -0.3), (20000, 30000, -0.25), m_sea, coll=coll)
    for nm, x0, x1 in (("W", -20000, -750), ("O", 750, 20000)):
        bs.slab(f"Z_zee_{nm}", (x0, 30, -0.3), (x1, 1660, -0.25), m_sea, coll=coll)
    bs.slab("Z_bodem", (-20000, 30, -8.0), (20000, 30000, -7.9), mat("Z_bodemzand", lambda n: bs.simple(
        n, (0.05, 0.06, 0.05), 0.9)), coll=coll)
    del far
    bs.slab("Z_haven", (-160, -200, -0.05), (160, 330, 0.0), m_calm, coll=coll)   # under the ocean tile: shows where
    return o                                                                      # the piers shelter it


def surf(coll, x0, x1):
    """Surf on the beach: a lace of foam where the waves run out over the sand, and two breaker lines over the
    sandbanks further out. Thin foam sheets with a noisy cut-out, just over the water."""
    m = bpy.data.materials.get("Z_schuim")
    if not m:
        m = bpy.data.materials.new("Z_schuim")
        nt = m.node_tree
        N, L = nt.nodes, nt.links
        b = N["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.78, 0.80, 0.78, 1)
        b.inputs["Roughness"].default_value = 0.6
        tc = N.new("ShaderNodeTexCoord")
        vo = N.new("ShaderNodeTexVoronoi")                    # lace: bubbles round dark holes
        vo.feature = "DISTANCE_TO_EDGE"
        vo.inputs["Scale"].default_value = 1.2
        L.new(tc.outputs["Object"], vo.inputs["Vector"])
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 0.08, 6.0
        L.new(tc.outputs["Object"], nz.inputs["Vector"])
        uvs = N.new("ShaderNodeUVMap")
        sep = N.new("ShaderNodeSeparateXYZ")
        L.new(uvs.outputs[0], sep.inputs[0])
        band = N.new("ShaderNodeMath")                        # thick at the front edge (v=1), thinning seawards
        band.operation = "MULTIPLY"
        L.new(sep.outputs[1], band.inputs[0])
        L.new(nz.outputs["Fac"], band.inputs[1])
        lace = N.new("ShaderNodeMath")
        lace.operation = "MULTIPLY_ADD"
        L.new(vo.outputs["Distance"], lace.inputs[0])
        lace.inputs[1].default_value = 1.6
        L.new(band.outputs[0], lace.inputs[2])
        cut = N.new("ShaderNodeMath")
        cut.operation = "GREATER_THAN"
        L.new(lace.outputs[0], cut.inputs[0])
        cut.inputs[1].default_value = 0.85
        tr = N.new("ShaderNodeBsdfTransparent")
        mx = N.new("ShaderNodeMixShader")
        L.new(cut.outputs[0], mx.inputs[0])
        L.new(tr.outputs[0], mx.inputs[1])
        L.new(b.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    for nm, y0, y1, z in (("strand", 92.0, 112.0, None), ("bank1", 160.0, 172.0, 0.75), ("bank2", 235.0, 245.0, 0.75)):
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        nx, ny = int((x1 - x0) / 4), 8
        vs = [[bm.verts.new((x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny,
                             (max(sand_z(y0 + (y1 - y0) * j / ny), 0.0) + 0.06) if z is None else z))
               for j in range(ny + 1)] for i in range(nx + 1)]
        for i in range(nx):
            for j in range(ny):
                f = bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
                for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    lp[uv].uv = (a / nx, 1 - b / ny if z is None else 1 - abs(b / ny - 0.5) * 2)
        bs.mesh_obj(f"Z_schuim_{nm}", bm, m, coll)


# ---------------------------------------------------------------------------- scene
def build(sc, rng):
    coll = sc.collection
    m = M()
    ground = []
    ground.append(dike(m, coll, -1600, -175, beach=True))
    ground.append(dike(m, coll, 175, 1600, beach=False))
    for x in (-1100, -900, -700, -500, -300):
        groyne(m, coll, x, rng)
    dike_stairs(m, coll, -760)
    beach_dressing(m, coll, -1600, -230, rng)
    dike_stairs(m, coll, 520)
    bs.slab("Z_achterland", (-3000, -3000, -0.12), (3000, -33.5, -0.02), m["zode"], coll=coll)
    land = groen.strip("Z_polder", groen.grid(-200.0, -33.5, 0.0, 4.0), -1200, 1200, 4.0, m["zode"], coll)
    ground.append(dict(binnen=land, buiten=None))
    for s in (-1, 1):                                                          # harbour quays where the dike stops
        x = s * 175.0
        bs.slab(f"Z_kade{s}", (min(x, x + s * 12) - 0.0, -200, -6), (max(x, x + s * 12), 30, 3.2), m["beton"],
                coll=coll)
    west = pier("Z_pierW", [(-200, 20), (-215, 150), (-170, 300), (-60, 430)], m, coll, rng)
    east = pier("Z_pierO", [(200, 20), (215, 150), (170, 300), (60, 430)], m, coll, rng)
    rk = rocks()
    for p in (west, east):
        for t in p["talud"]:
            groen.scatter(t.name + "_stenen", t, rk, lambda x, y, z: 0.55, coll, seed=7, scale=(0.8, 1.6), tilt=3.14)
        groen.scatter(p["kop"].name + "_stenen", p["kop"], rk,
                      lambda x, y, z, c=p["path"][-1]: 0.55 if math.hypot(x - c[0], y - c[1]) > 9.5 else 0.0,
                      coll, seed=9, scale=(1.0, 1.8), tilt=3.14)
    havenlicht("Z_lichtW", (*west["path"][-1], 4.6), "groen", m, coll)
    havenlicht("Z_lichtO", (*east["path"][-1], 4.6), "rood", m, coll)
    vuurtoren("Z_vuurtoren", (-420.0, -12.0, 4.0), m, coll)
    bs.slab("Z_vuurtorenerf", (-428, -20, 3.6), (-412, -4, 4.0), m["beton"], coll=coll)
    groen.one("ocean_buoy", coll, (-95, 520, -0.4), 0.3, rng, 1.3)
    groen.one("lifebuoy", coll, (west["path"][-12][0] + 3.9, west["path"][-12][1], 5.1), 0.3, rng)
    sea(coll, sea_material("Z_zeewater"), sea_material("Z_havenwater", calm=True))
    surf(coll, -1600, -230)
    global VIEWS                                                               # stand on the west pier crown
    px, py = west["path"][62]
    hx, hy = east["path"][-1]
    VIEWS["pier"] = ((px, py, 6.3), (hx + 30, hy + 40, 4.0), 26)
    return ground


def vegetation(coll, ground, cams):
    for k, g in enumerate(ground):
        groen.meadow(f"ZG_binnen{k}", g["binnen"], coll, cams, "weiland", seed=50 + k, r_full=30, r_end=120)
        if g["buiten"]:
            groen.meadow(f"ZG_buiten{k}", g["buiten"], coll, cams, "weiland", seed=60 + k, r_full=30, r_end=120)


VIEWS = dict(
    pier=((-140.0, 330.0, 6.3), (60.0, 450.0, 5.0), 26),        # on the west pier towards its head and the east light
    dijk=((-760.0, 1.0, 9.7), (-380.0, 60.0, 9.0), 26),         # cycling the dike crown towards the lighthouse
    strand=((-716.0, 38.0, 4.2), (-690.0, 260.0, 0.4), 24),     # at the dike foot beside a groyne, out to sea
)


def main():
    a = parse()
    out = rm.ROOT / "renders" / "stad" / "zee"
    out.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    rng = random.Random(12)
    ground = build(sc, rng)
    cams = []
    for v in a.views.split(","):
        (cx, cy, _), (tx, ty, _), _ = VIEWS[v]
        d = math.hypot(tx - cx, ty - cy)
        cams.append((cx + (tx - cx) / d * 15, cy + (ty - cy) / d * 15))
    vegetation(sc.collection, ground, cams)
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    for v in a.views.split(","):
        loc, tgt, f = VIEWS[v]
        cam = st.camera(sc, v, loc, tgt, f)
        cam.data.clip_end = 40000.0                                            # the sea runs to the horizon
        st.render(sc, v, out, np.random.default_rng(7), a.look, dict(view=v))


if __name__ == "__main__":
    main()
