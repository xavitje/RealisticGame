"""Polder v4 (--full, Rafi 05-12 via the thread): the whole countryside round the v2 city at the quality of the polder2
review piece, out to 1.5 km beyond the plan bounds, then a cheaper patchwork to the horizon.

- parcels 100 m wide between ditches on the 100 m grid lines (rand.py's orientation: N-S ditches south of the city,
  E-W ditches west and east of it, one E-W ditch on y = -1000 between them), each parcel cut into fields of 100-300 m
  with their own use (mostly pasture; mown with hay windrows, silage bales, maize, ploughed), cambered;
- every plan road outside the city tiles plus the exits and a few polder roads of our own in the empty quarters
  (EXTRA), as polder roads on a 0.3 m dike with verges and a ditch both sides, field entrances (dam + gate) and
  barbed-wire fences; the motorway keeps its own look; the Amstel runs south out of the city along the Dijkweg;
- scanned pollard willows along the country roads, farms every 700-1000 m along them (alternating sides, never within
  150 m of a city tile), herds of cows, sheep and horses in the pastures (all collection instances);
- beyond 1.5 km: field patchwork without relief, far farms with poplar windbreaks, the village with its church.

Run: blender -b --factory-startup -P tools/city/polder2.py -- --full [--views ...] [--samples 64] [--res 1920x1080]
Writes renders/stad/polder_full/<view>.png. Review render only (Unreal comes after Rafi's OK).
"""
import json
import os
import math
import zlib
import random

import bpy  # noqa: I001
import bmesh
import numpy as np
from mathutils import Matrix, Vector

import polder2 as p2
import rand
from polder2 import rm, st, groen, bs, sp, _curve, mat, rmo, HALF, BED, WL

XW, XE, YS, YN = -3900.0, 4900.0, -3800.0, 1100.0     # plan bounds [-2400,-2300,3400,2000] + 1.5 km; north: the sea
FAR = 4000.0                                          # patchwork beyond, then texture slabs to the horizon
BOUND_Y = -1000.0                                     # the E-W ditch between the south polder and the west/east ones
CELL = 100.0

# own polder roads in the quarters the plan leaves empty (a polder has a road every 1-1.5 km); shown to Rafi as a
# proposal, not in the plan yet. name, line, style
EXTRA = [
    ("Amstelweg oost", [(1029.29, -60.0), (XE, -60.0)], "polder"),
    ("Parklaan zuid", [(-560.0, -1006.73), (-560.0, YS)], "polder"),
    ("Westerweg", [(-2700.0, -36.0), (-2700.0, YS)], "polder"),
    ("Middenweg", [(-2697.7, -2400.0), (-563.0, -2400.0)], "polder"),
    ("Oosterweg", [(2600.0, -55.0), (2600.0, 1125.0)], "polder"),
    ("Zuiderweg", [(752.0, -2800.0), (3800.0, -2800.0)], "polder"),
]
TREES = ("Polderweg (N201)", "Dijkweg langs de Amstel", "Amstelweg oost", "Parklaan zuid", "Westerweg", "Middenweg",
         "Oosterweg", "Zuiderweg")


# ---------------------------------------------------------------------------- geometry helpers
def resample(line, step):
    out = [tuple(line[0])]
    for p, q in zip(line, line[1:]):
        L = math.dist(p, q)
        if L < 1e-6:
            continue
        n = max(1, math.ceil(L / step))
        out += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(1, n + 1)]
    return out


def frames(pts):
    """Per point: (point, left miter normal, arclength)."""
    def nrm(u, v):
        dx, dy = v[0] - u[0], v[1] - u[1]
        L = math.hypot(dx, dy)
        return (-dy / L, dx / L)
    res, s = [], 0.0
    for i, p in enumerate(pts):
        if i:
            s += math.dist(pts[i - 1], p)
        n0 = nrm(pts[i - 1], p) if i > 0 else None
        n1 = nrm(p, pts[i + 1]) if i < len(pts) - 1 else None
        if n0 and n1:
            nx, ny = n0[0] + n1[0], n0[1] + n1[1]
            L = math.hypot(nx, ny)
            nx, ny = nx / L, ny / L
            k = 1.0 / max(0.5, nx * n1[0] + ny * n1[1])
            nx, ny = nx * k, ny * k
        else:
            nx, ny = n0 or n1
        res.append((p, (nx, ny), s))
    return res


def sweep(name, line, prof, mat_, coll, step=10.0):
    """A surface swept along a polyline: prof = [(offset to the left, z)] or prof(s) -> that list (same length)."""
    fr = frames(resample(line, step))
    bm = bmesh.new()
    rows = []
    for p, (nx, ny), s in fr:
        pr = prof(s) if callable(prof) else prof
        rows.append([bm.verts.new((p[0] + nx * o, p[1] + ny * o, z)) for o, z in pr])
    for r0, r1 in zip(rows, rows[1:]):
        for j in range(len(r0) - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < -1e-3:
            f.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat_, coll)


def quads(name, rects, mat_, coll, z=0.0):
    """Flat quads [(4 corner (x, y))] in one mesh."""
    bm = bmesh.new()
    for r in rects:
        f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in r])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat_, coll)


def seg_pt(p, a, b):
    bx, by = b[0] - a[0], b[1] - a[1]
    L = bx * bx + by * by
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * bx + (p[1] - a[1]) * by) / L))
    return math.hypot(p[0] - a[0] - t * bx, p[1] - a[1] - t * by)


def inside(p, poly):
    """Point in polygon (any simple polygon, even-odd)."""
    x, y = p
    c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def rect(a, b, h):
    """The quad round segment ab, h to either side."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * h, dx / L * h
    return [(a[0] + nx, a[1] + ny), (a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny)]


def add_corridor(w, line, h, kind, owner):
    """A corridor of half width h along a polyline: a quad per segment and an octagon round every vertex, so bends and
    ends are covered too."""
    for p, q in zip(line, line[1:]):
        w.ob.add(kind, rect(p, q, h), owner, (p, q, h))
    R = h / math.cos(math.pi / 8)
    for p in line:
        w.ob.add(kind, [(p[0] + R * math.cos(math.pi / 8 + k * math.pi / 4), p[1] + R * math.sin(math.pi / 8 + k * math.pi / 4))
                        for k in range(8)], owner, (p, p, h))


class Obstacles:
    """Road and river corridors (segment + half width) and farm yards (polygons), in 100 m buckets."""
    def __init__(self):
        self.items, self.grid = [], {}

    def add(self, kind, poly, owner, seg=None):
        i = len(self.items)
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        bb = (min(xs), min(ys), max(xs), max(ys))
        self.items.append(dict(kind=kind, poly=poly, owner=owner, seg=seg, bb=bb))
        for gx in range(math.floor((bb[0] - 40) / CELL), math.floor((bb[2] + 40) / CELL) + 1):
            for gy in range(math.floor((bb[1] - 40) / CELL), math.floor((bb[3] + 40) / CELL) + 1):
                self.grid.setdefault((gx, gy), []).append(i)

    def near(self, x, y):
        return [self.items[i] for i in self.grid.get((math.floor(x / CELL), math.floor(y / CELL)), ())]

    def dist(self, x, y, skip=None):
        """Distance to the nearest obstacle (negative inside), up to 40 m (further counts as 40)."""
        d = 40.0
        for it in self.near(x, y):
            if skip is not None and it["owner"] == skip:
                continue
            if it["seg"]:
                a, b, h = it["seg"]
                d = min(d, seg_pt((x, y), a, b) - h)
            elif inside((x, y), it["poly"]):
                return -1.0
            else:
                P = it["poly"]
                d = min(d, min(seg_pt((x, y), P[k], P[(k + 1) % len(P)]) for k in range(len(P))))
        return d

    def overlapping(self, bb):
        out = {}
        for gx in range(math.floor(bb[0] / CELL), math.floor(bb[2] / CELL) + 1):
            for gy in range(math.floor(bb[1] / CELL), math.floor(bb[3] / CELL) + 1):
                for i in self.grid.get((gx, gy), ()):
                    it = self.items[i]
                    if it["bb"][0] < bb[2] and it["bb"][2] > bb[0] and it["bb"][1] < bb[3] and it["bb"][3] > bb[1]:
                        out[i] = it
        return list(out.values())


# ---------------------------------------------------------------------------- the world
class World:
    def __init__(self):
        plan, hole, _ = rand.v2_city()
        self.plan, self.hole = plan, hole
        cs = sorted(plan["coast"])
        self.cx, self.cy = np.array([p[0] for p in cs]), np.array([p[1] for p in cs])
        self.ob = Obstacles()
        self.hole_rects = [(i * CELL, j * CELL) for i, j in hole]

    def coast(self, x):
        return float(np.interp(x, self.cx, self.cy))

    def land(self, x, y):
        """Polder ground: not in a city cell, not in the sea, inside the detailed zone."""
        return (XW <= x <= XE and YS <= y <= YN and y < self.coast(x) - 5.0
                and rand.cell(x, y) not in self.hole)

    def hole_dist(self, x, y):
        d = 1e9
        for x0, y0 in self.hole_rects:
            dx = max(x0 - x, 0.0, x - x0 - CELL)
            dy = max(y0 - y, 0.0, y - y0 - CELL)
            d = min(d, math.hypot(dx, dy))
        return d


def runs_outside(w, line):
    """The parts of a polyline outside the city cells, as polylines (pieces of <= 20 m, collinear ones merged)."""
    out, cur = [], []
    for p, q in zip(line, line[1:]):
        n = max(1, int(math.dist(p, q) / 20.0) + 1)
        for i in range(n):
            a = (p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n)
            b = (p[0] + (q[0] - p[0]) * (i + 1) / n, p[1] + (q[1] - p[1]) * (i + 1) / n)
            if rand.cell((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) not in w.hole:
                if not cur:
                    cur = [a]
                cur.append(b)
            elif cur:
                out.append(cur)
                cur = []
    if cur:
        out.append(cur)
    res = []
    for r in out:
        keep = [r[0]]
        for k in range(1, len(r) - 1):
            a, b, c = keep[-1], r[k], r[k + 1]
            cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if abs(cr) > 0.02 * math.dist(a, b) * math.dist(b, c):
                keep.append(b)
        keep.append(r[-1])
        if sum(math.dist(p, q) for p, q in zip(keep, keep[1:])) > 15.0:
            res.append(keep)
    return res


def clip_line(line, x0, y0, x1, y1):
    """Extend the last segment of line to the box edge (exits run on out of the zone)."""
    (ax, ay), (bx, by) = line[-2], line[-1]
    dx, dy = bx - ax, by - ay
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    t = min((x0 - bx) / ux if ux < 0 else (x1 - bx) / ux if ux > 0 else 1e9,
            (y0 - by) / uy if uy < 0 else (y1 - by) / uy if uy > 0 else 1e9)
    return (bx + ux * t, by + uy * t)


def road_list(w):
    """All roads outside the city: dict(name, line, style, a (asphalt width), h (corridor half width), trees)."""
    roads = []
    exits = {"Polderweg (N201)", "Dijkweg langs de Amstel", "Snelweg A (naar de volgende stad)"}
    for r in w.plan["roads"]:
        line = [tuple(p) for p in r["line"]]
        if r["name"] in exits:
            line.append(clip_line(line, XW, YS, XE, YN))
        for k, run in enumerate(runs_outside(w, line)):
            style = "snelweg" if r["kind"] == "snelweg" else "n" if r["kind"] == "hoofdweg" else "polder"
            far = None
            if r["name"] in exits and math.dist(run[-1], line[-1]) < 1.0:
                far = clip_line(line, XW - FAR, YS - FAR, XE + FAR, YN)
            roads.append(dict(name=r["name"], id=f"{r['name']}#{k}", line=run, style=style, far=far))
    for name, line, style in EXTRA:
        for k, run in enumerate(runs_outside(w, line)):
            roads.append(dict(name=name, id=f"{name}#{k}", line=run, style=style, far=None))
    for r in roads:
        r["a"] = {"snelweg": 22.0, "n": 6.5, "polder": 4.6}[r["style"]]
        r["verge"] = {"snelweg": 6.0, "n": 3.5, "polder": 3.0}[r["style"]]
        r["h"] = r["a"] / 2 + r["verge"] + 2 * HALF
        r["trees"] = r["name"] in TREES
    return roads


def amstel(w):
    """The Amstel south of the city: 60 m wide, its centre line from the plan's polygon, on to the far edge."""
    line = [(455.0, -200.0), (515.0, -600.0), (540.0, -1000.0), (570.0, -1400.0), (610.0, -2300.0)]
    far = line + [clip_line(line, XW - FAR, YS - FAR, XE + FAR, YN)]
    line = line + [clip_line(line, XW, YS, XE, YN)]
    return runs_outside(w, line), far


# ---------------------------------------------------------------------------- materials
def materials():
    m = p2.M()
    m["water"] = groen.ditch_water("PF_water")
    m["zee"] = mat("PF_zee", lambda n: bs.simple(n, (0.025, 0.04, 0.045), 0.06))
    m["mais_top"] = p2.field_mat("PF_maistop", [("Grass002", 0), ("Grass001", 0.3)], size=3.0, macro=25.0,
                                 tint=(0.40, 0.62, 0.28), sat=1.15)      # maize from above: deep, even green
    m["zwad"] = p2.field_mat("PF_zwad", [("withered_grass", 0), ("Grass003", 0.2)], size=1.5, macro=5.0,
                             tint=(0.62, 0.70, 0.45), hue_var=0.02)    # a day-old windrow: still half green
    m["stad"] = mat("PF_stad", lambda n: bs.lib("beton", n, dirt=0.6))
    m["lijn"] = mat("PF_lijn", lambda n: bs.simple(n, (0.80, 0.80, 0.76), 0.6, noise=0.4, scale=30.0))
    m["rail"] = mat("PF_rail", lambda n: bs.simple(n, (0.55, 0.56, 0.57), 0.35, metallic=0.9))
    m["erf"] = mat("PF_erfbeton", lambda n: bs.lib("beton", n, dirt=0.9, wear=0.6))
    m["sloot"] = sloot_water("PF_slootwater")
    return m


def sloot_water(name):
    """Ditch water seen from the road: dark, peaty, a little green, with drifting duckweed (kroos) rafts and a
    slightly broken reflection (fine ripples, softened specular) so it never reads as a pale strip of concrete."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m_ = bpy.data.materials.new(name)
    m_.use_nodes = True
    N, L = m_.node_tree.nodes, m_.node_tree.links
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.010, 0.020, 0.011, 1)
    b.inputs["Roughness"].default_value = 0.12
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Specular IOR Level"].default_value = 0.12       # peat-brown water under a hazy sky: muted reflection
    tc = N.new("ShaderNodeNewGeometry")                      # world position: the sweeps carry no useful UV/object frame
    rip = N.new("ShaderNodeTexNoise")
    rip.inputs["Scale"].default_value, rip.inputs["Detail"].default_value = 4.0, 8.0
    L.new(tc.outputs["Position"], rip.inputs["Vector"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    L.new(rip.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs[0], b.inputs["Normal"])
    kroos = N.new("ShaderNodeBsdfPrincipled")
    kroos.inputs["Base Color"].default_value = (0.022, 0.055, 0.008, 1)
    kroos.inputs["Roughness"].default_value = 0.85
    kroos.inputs["Specular IOR Level"].default_value = 0.15   # wet fronds, but matt: no pale sheen at grazing angles
    grain = N.new("ShaderNodeTexVoronoi")
    grain.inputs["Scale"].default_value = 160.0
    L.new(tc.outputs["Position"], grain.inputs["Vector"])
    kb = N.new("ShaderNodeBump")
    kb.inputs["Strength"].default_value = 0.08
    L.new(grain.outputs["Distance"], kb.inputs["Height"])
    L.new(kb.outputs[0], kroos.inputs["Normal"])
    drift = N.new("ShaderNodeTexNoise")                       # rafts of a few m, about half the surface
    drift.inputs["Scale"].default_value, drift.inputs["Detail"].default_value = 0.18, 4.0
    drift.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Position"], drift.inputs["Vector"])
    nz = N.new("ShaderNodeTexWhiteNoise")                     # ragged raft edge: single fronds
    L.new(grain.outputs["Position"], nz.inputs["Vector"])
    mix = N.new("ShaderNodeMath")
    mix.operation = "MULTIPLY_ADD"
    L.new(nz.outputs["Value"], mix.inputs[0])
    mix.inputs[1].default_value = 0.08
    L.new(drift.outputs["Fac"], mix.inputs[2])
    mask = N.new("ShaderNodeMath")
    mask.operation = "GREATER_THAN"
    L.new(mix.outputs[0], mask.inputs[0])
    mask.inputs[1].default_value = 0.57
    mx = N.new("ShaderNodeMixShader")
    L.new(mask.outputs[0], mx.inputs[0])
    L.new(b.outputs[0], mx.inputs[1])
    L.new(kroos.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m_


def ditch_prof(c, d, z0=0.0):
    """Ditch profile centred on offset c, depth factor d (0 = flat), as (offset, z)."""
    return [(c + o, z0 + z * d - 0.01) for o, z in ((-HALF, 0.0), (-1.6, -0.25), (-0.7, BED + 0.05), (0.0, BED),
                                                     (0.7, BED + 0.05), (1.6, -0.25), (HALF, 0.0))]


def taper(states, step, L=6.0):
    """Depth factor per sample: 1 where open (state 2), easing to 0 within L m of a closed sample."""
    n = len(states)
    d = [1e9] * n
    last = -1
    for i in range(n):
        if states[i] != 2:
            last = i
        d[i] = (i - last) * step
    last = n
    for i in range(n - 1, -1, -1):
        if states[i] != 2:
            last = i
        d[i] = min(d[i], (last - i) * step)
    return [0.0 if states[i] != 2 else min(1.0, max(0.0, (d[i] - step) / L)) for i in range(n)]


def ditch_run(name, line, depth, step, coll, m, out):
    """One ditch ribbon along line (samples every step m, depth factors per sample) + its water + its bed."""
    if len(depth) < 2:
        return
    L = (len(depth) - 1) * step
    dz = lambda s: depth[min(len(depth) - 1, int(round(s / step)))]  # noqa: E731
    o = sweep(name, line, lambda s: ditch_prof(0.0, dz(s)), m["berm"], coll, step)
    out["banks"].append(o)
    if max(depth) > 0.6:
        out["water"].append(sweep(name + "_w", line, [(-1.25, WL), (1.25, WL)], m["sloot"], coll, max(step, 20.0)))
    out["ditch_lines"].append((line, depth, step, L))


# ---------------------------------------------------------------------------- roads
def build_roads(w, roads, coll, m, out):
    """Asphalt, verges, lines; the road-side ditches come later (they need the farms and the dams)."""
    for r in roads:
        a, V, line = r["a"], r["verge"], r["line"]
        z = 0.3 if r["style"] != "snelweg" else 0.5
        out["asphalt"].append(sweep(f"PF_weg_{r['id']}", line, [(-a / 2, z), (a / 2, z)], m["asfalt"], coll, 25.0))
        for s in (-1, 1):
            pr = [(s * (a / 2), z), (s * (a / 2 + 0.5), z - 0.03), (s * (a / 2 + V), 0.0)]
            if s < 0:
                pr = pr[::-1]
            out["verges"].append(sweep(f"PF_berm_{r['id']}_{s}", line, pr, m["berm"], coll, 4.0))
        if r["style"] == "snelweg":
            for off in (-10.7, -0.9, 0.9, 10.7):
                sweep(f"PF_lijn_{r['id']}_{off}", line, [(off - 0.08, z + 0.004), (off + 0.08, z + 0.004)], m["lijn"], coll,
                      50.0)
            for off in (-5.8, 5.8):
                dashes(f"PF_streep_{r['id']}_{off}", line, off, z + 0.004, m["lijn"], coll)
            sweep(f"PF_vangrail_{r['id']}", line, [(-0.15, z), (-0.15, z + 0.75), (0.15, z + 0.75), (0.15, z)], m["rail"],
                  coll, 25.0)
        elif r["style"] == "n":
            for off in (-a / 2 + 0.3, a / 2 - 0.3):
                sweep(f"PF_kant_{r['id']}_{off:.1f}", line, [(off - 0.06, z + 0.004), (off + 0.06, z + 0.004)],
                      m["lijn"], coll, 50.0)
        add_corridor(w, line, r["h"], "road", r["id"])
        if r.get("far"):                                   # beyond the zone: just asphalt on a verge
            far = [line[-1], r["far"]]
            sweep(f"PF_wegver_{r['id']}", far, [(-a / 2 - 3, 0.02), (-a / 2, z), (a / 2, z), (a / 2 + 3, 0.02)],
                  m["asfalt"], coll, 200.0)


def dashes(name, line, off, z, m_, coll, dash=3.0, gap=9.0):
    bm = bmesh.new()
    pts = resample(line, 1.0)
    fr = frames(pts)
    for i in range(0, len(fr) - 3, int(dash + gap)):
        (p0, n0, _), (p1, n1, _) = fr[i], fr[i + int(dash)]
        vs = [(p0[0] + n0[0] * (off - 0.08), p0[1] + n0[1] * (off - 0.08)), (p1[0] + n1[0] * (off - 0.08), p1[1] + n1[1] * (off - 0.08)),
              (p1[0] + n1[0] * (off + 0.08), p1[1] + n1[1] * (off + 0.08)), (p0[0] + n0[0] * (off + 0.08), p0[1] + n0[1] * (off + 0.08))]
        f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in vs])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, m_, coll)


def build_river(w, runs, far, coll, m, out):
    h = 36.0
    prof = [(-h, 0.0), (-31.0, -0.3), (-29.0, -0.95), (29.0, -0.95), (31.0, -0.3), (h, 0.0)]
    for k, line in enumerate(runs):
        o = sweep(f"PF_amstel{k}", line, prof, m["berm"], coll, 10.0)
        o.data.materials.append(m["slib"])
        for f in o.data.polygons:                          # the middle band is the river bed
            f.material_index = 1 if f.center.z < -0.9 else 0
        sweep(f"PF_amstel{k}_w", line, [(-30.2, -0.5), (30.2, -0.5)], m["water"], coll, 50.0)
        out["verges"].append(o)
        add_corridor(w, line, h, "river", "amstel")
    tail = [p for p in far if p[1] <= YS + 1] or far[-2:]
    sweep("PF_amstel_ver", [runs[-1][-1]] + tail if runs else far, [(-30, -0.5), (30, -0.5)], m["water"], coll, 200.0)
    sweep("PF_amstel_ver_oever", [runs[-1][-1]] + tail if runs else far, [(-40, 0.0), (-30, -0.45)], m["ver"], coll,
          200.0)
    sweep("PF_amstel_ver_oever2", [runs[-1][-1]] + tail if runs else far, [(30, -0.45), (40, 0.0)], m["ver"], coll,
          200.0)


def road_side(w, roads, farms, coll, m, rng, out):
    """Per road side: the ditch (with dams at the field entrances and none along a farm), the barbed-wire fence along
    the field with a gate at each dam, and the pollard willows on the verge."""
    willow = p2.scan_lib("knotwilg")
    for r in roads:
        a, V, line = r["a"], r["verge"], r["line"]
        c = a / 2 + V + HALF                               # ditch centre offset
        step = 2.0
        fr = frames(resample(line, step))
        for s_ in (-1, 1):
            states, dams = [], []
            nxt = rng.uniform(40, 160)
            for p, (nx, ny), s in fr:
                q = (p[0] + nx * s_ * c, p[1] + ny * s_ * c)
                behind = (p[0] + nx * s_ * (r["h"] + 12), p[1] + ny * s_ * (r["h"] + 12))
                ok = (rand.cell(*q) not in w.hole and XW <= q[0] <= XE and YS <= q[1] <= YN
                      and q[1] < w.coast(q[0]) - 5.0)
                other = w.ob.dist(*q, skip=r["id"]) < HALF + 0.5
                field = w.land(*behind) and w.ob.dist(*behind) > 4.0
                if r["style"] != "snelweg" and s >= nxt and field and not other and ok:
                    dams.append(s)                         # a field entrance: the gate from s to s + 4 m
                    nxt = s + rng.uniform(120, 260)
                st_ = 2 if (ok and not other) else (1 if ok else 0)
                if any(abs(s - d - 2.0) < 3.5 for d in dams):
                    st_ = 1
                states.append(st_)
            depth = taper(states, step, 3.0)
            prof = lambda s, dep=depth, so=s_: [(so * o, z) for o, z in  # noqa: E731
                                                ditch_prof(c, dep[min(len(dep) - 1, int(round(s / step)))])][::so]
            out["banks"].append(sweep(f"PF_wegsloot_{r['id']}_{s_}", line, prof, m["berm"], coll, step))
            sweep(f"PF_wegsloot_{r['id']}_{s_}_w", line, [(s_ * (c - 1.25), WL), (s_ * (c + 1.25), WL)][::s_],
                  m["sloot"], coll, 20.0)
            out["ditch_lines"].append(([(p[0] + n[0] * s_ * c, p[1] + n[1] * s_ * c) for p, n, _ in fr], depth, step,
                                       fr[-1][2]))
            out["dams"] += [(r["id"], s_, d) for d in dams]
            if r["style"] == "snelweg":
                continue
            # fence along the field, gates at the dams
            fo = r["h"] + 0.6
            posts, wires, run, gates, last = [], [], [], [], -9.0
            for p, (nx, ny), s in fr:
                x, y = p[0] + nx * s_ * fo, p[1] + ny * s_ * fo
                behind = (p[0] + nx * s_ * (r["h"] + 12), p[1] + ny * s_ * (r["h"] + 12))
                good = w.land(x, y) and w.ob.dist(x, y) > 0.3 and w.land(*behind)
                gd = next((d for d in dams if -0.3 < s - d < 4.6), None)
                if gd is not None or not good:
                    if len(run) > 1:
                        wires.append(run)
                    run = []
                    if gd is not None and good and gd not in gates:
                        gates.append(gd)
                    continue
                run.append((x, y))
                if s - last >= 3.4:
                    lean = rng.uniform(-0.04, 0.04)
                    posts.append([(x, y, -0.2, 0.05), (x + lean, y + lean, 1.15 + rng.uniform(-0.05, 0.05), 0.045)])
                    last = s
            if len(run) > 1:
                wires.append(run)
            if posts:
                _curve(f"PF_palen_{r['id']}_{s_}", posts, m["paal"], coll, res=1)
                spl = [[(x, y, z_, 0.002) for x, y in rn] for rn in wires for z_ in (0.45, 0.75, 1.05)]
                _curve(f"PF_draad_{r['id']}_{s_}", spl, m["draad"], coll, res=0)
            for k, d in enumerate(gates):
                i = min(len(fr) - 1, int(round(d / step)))
                j = min(len(fr) - 1, i + 2)
                (p, (nx, ny), _), (p2_, (nx2, ny2), _) = fr[i], fr[j]
                gate_obj(f"PF_hek_{r['id']}_{s_}_{k}", (p[0] + nx * s_ * fo, p[1] + ny * s_ * fo),
                         (p2_[0] + nx2 * s_ * fo, p2_[1] + ny2 * s_ * fo), coll, m)
            # pollard willows on the verge: one side per stretch of 400-900 m, with gaps
            if not (r["trees"] and willow):
                continue
            rr = random.Random(zlib.crc32(r["id"].encode()) & 0xffff)   # same side pattern both passes; not hash(): salted per run
            at, side_until, side = rr.uniform(0, 8), 0.0, rr.choice((-1, 1))
            tree_off = a / 2 + 2.0
            gz = 0.27 - (tree_off - a / 2 - 0.5) / (V - 0.5) * 0.25      # verge height there
            for p, (nx, ny), s in fr:
                if s < at:
                    continue
                at = s + rr.uniform(8.0, 10.0)
                if s > side_until:
                    side, side_until = -side, s + rr.uniform(400, 900)
                if side != s_ or rr.random() < 0.12:
                    continue
                x, y = p[0] + nx * s_ * tree_off, p[1] + ny * s_ * tree_off
                if (any(-6 < s - d < 10 for d in dams) or w.ob.dist(x, y, skip=r["id"]) < 2.0
                        or rand.cell(x, y) in w.hole or not (XW < x < XE and YS < y < YN)):
                    continue
                sc_ = rng.uniform(0.85, 1.15)              # open fix: every willow its own size
                o = p2.place_scan(willow, f"PF_wilg{len(out['willows'])}", (x, y, gz - 0.5), rng.uniform(0, 6.28),
                                  coll, rng, 5.5 * sc_)
                o.scale.x *= rng.uniform(0.94, 1.06)
                o.scale.y *= rng.uniform(0.94, 1.06)
                out["willows"].append((x, y, gz, sc_, s_))


def gate_obj(name, g0, g1, coll, m):
    """A 4 m galvanised five-bar field gate (landhek) between two heavy posts, closed, from g0 along g1 - g0."""
    ux, uy = g1[0] - g0[0], g1[1] - g0[1]
    L = math.hypot(ux, uy)
    if L < 1e-6:                                  # a dam at the very end of a resampled line: no direction, no gate
        return
    ux, uy = ux / L, uy / L
    gx, gy = g0[0] + ux * 0.1, g0[1] + uy * 0.1
    _curve(name + "_palen", [[(gx - ux * 0.2, gy - uy * 0.2, -0.3, 0.1), (gx - ux * 0.2, gy - uy * 0.2, 1.35, 0.1)],
                             [(gx + ux * 4.2, gy + uy * 4.2, -0.3, 0.1), (gx + ux * 4.2, gy + uy * 4.2, 1.35, 0.1)]],
           m["paal"], coll, res=2)
    bars = [[(gx, gy, z, 0.022), (gx + ux * 4.0, gy + uy * 4.0, z, 0.022)] for z in (0.25, 0.48, 0.71, 0.94, 1.17)]
    bars += [[(gx + ux * s, gy + uy * s, 0.2, 0.025), (gx + ux * s, gy + uy * s, 1.2, 0.025)] for s in (0.0, 4.0)]
    bars.append([(gx, gy, 0.25, 0.018), (gx + ux * 2.0, gy + uy * 2.0, 1.17, 0.018)])
    bars.append([(gx + ux * 2.0, gy + uy * 2.0, 0.25, 0.018), (gx + ux * 2.0, gy + uy * 2.0, 1.17, 0.018)])
    _curve(name, bars, m["hek"], coll, res=1)


# ---------------------------------------------------------------------------- farms
FARM_X, FARM_Y = 80.0, 120.0                     # half length along the road, depth behind the field edge


def farm_libs(m, n=2):
    """The polder2 farmyard (house + barn, cow shed, silage clamp, yard, trees) as hidden collections, local frame:
    x along the road, y = 0 the field edge of the road corridor, the yard at y < 0."""
    libs = []
    for k in range(n):
        lib = bpy.data.collections.new(f"PF_boerlib{k}")
        p2.erf(lib, m, random.Random(40 + k))
        for o in lib.objects:
            if o.parent is None:
                o.location.x -= 262.0
                o.location.y -= p2.ROAD_Y - 4.0
        rng = random.Random(70 + k)
        # erfbeplanting: a windbreak of poplars behind the yard, alders/limes down the west side, two limes by the
        # house; the yard sits in its own green block as Dutch farms do
        for j, lx in enumerate(np.arange(-72.0, 73.0, 8.0)):
            p2.tree("italiaanse_populier" if k == 0 else "zwarte_populier", f"P_erfwind{k}_{j}",
                    (lx + rng.uniform(-1.2, 1.2), -116.0 + rng.uniform(-1.5, 1.5), 0.0), rng, lib,
                    rng.uniform(22.0, 27.0))
        for j, ly in enumerate(np.arange(-14.0, -106.0, -11.0)):
            p2.tree(("linde", "rode_eik", "kastanje")[j % 3], f"P_erfzij{k}_{j}",
                    (-75.0 + rng.uniform(-1.5, 1.5), ly + rng.uniform(-2, 2), 0.0), rng, lib, rng.uniform(13.0, 18.0))
        for j, (lx, ly) in enumerate(((-28.0, -3.5), (2.0, -3.0), (74.0, -60.0), (74.0, -95.0))):
            p2.tree("linde", f"P_erfvoor{k}_{j}", (lx, ly, 0.0), rng, lib, rng.uniform(10.0, 14.0))
        libs.append(lib)
    return libs


def dirty_yard(name):
    """Farmyard concrete as it is used: tractor-tyre mud, manure and moss stains in broad patches over the slab."""
    mt = bpy.data.materials.get(name)
    if mt is None or not mt.use_nodes or mt.get("pf_dirty"):
        return
    N, L = mt.node_tree.nodes, mt.node_tree.links
    b = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    sock = b.inputs["Base Color"]
    src = sock.links[0].from_socket if sock.links else None
    geo = N.new("ShaderNodeNewGeometry")
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 0.09, 6.0
    nz.inputs["Roughness"].default_value = 0.65
    L.new(geo.outputs["Position"], nz.inputs["Vector"])
    ramp = N.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.40, (0.20, 0.17, 0.12, 1)
    e[1].position, e[1].color = 0.66, (0.68, 0.66, 0.62, 1)
    L.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    mx = N.new("ShaderNodeMixRGB")
    mx.blend_type, mx.inputs["Fac"].default_value = "MULTIPLY", 1.0
    if src is not None:
        L.new(src, mx.inputs["Color1"])
    else:
        mx.inputs["Color1"].default_value = sock.default_value[:]
    L.new(ramp.outputs["Color"], mx.inputs["Color2"])
    L.new(mx.outputs["Color"], sock)
    mt["pf_dirty"] = 1


def farm_frame(p, n, side, h):
    """Origin, local x and local y (towards the road) for a farm on side (+1 left / -1 right) of a road point."""
    sx, sy = n[0] * side, n[1] * side                       # away from the road
    O = (p[0] + sx * h, p[1] + sy * h)
    Y = (-sx, -sy)
    X = (Y[1], -Y[0])
    return O, X, Y


def to_world(O, X, Y, lx, ly):
    return (O[0] + X[0] * lx + Y[0] * ly, O[1] + X[1] * lx + Y[1] * ly)


def place_farms(w, roads, libs, coll, m, rng):
    farms = []
    for r in roads:
        if r["style"] == "snelweg":
            continue
        fr = frames(resample(r["line"], 10.0))
        L = fr[-1][2]
        s = rng.uniform(200, 500)
        side = rng.choice((-1, 1))
        while s < L - 100:
            i = min(len(fr) - 1, int(s / 10.0))
            p, n, _ = fr[i]
            for sd in (side, -side):
                O, X, Y = farm_frame(p, n, sd, r["h"])
                corners = [to_world(O, X, Y, lx, ly) for lx, ly in ((-FARM_X, 6), (FARM_X, 6), (FARM_X, -FARM_Y),
                                                                    (-FARM_X, -FARM_Y))]
                samples = [to_world(O, X, Y, lx, ly) for lx in np.linspace(-FARM_X, FARM_X, 9)
                           for ly in np.linspace(-FARM_Y, -3, 7)]
                if (all(w.land(*c) and c[1] < YN - 60 for c in corners)
                        and min(w.hole_dist(*c) for c in corners + [O]) >= 150.0
                        and all(w.ob.dist(*q) > 2.0 for q in samples)
                        and all(math.dist(O, f["O"]) > 400 for f in farms)):
                    lib = libs[len(farms) % len(libs)]
                    e = bpy.data.objects.new(f"PF_boer{len(farms)}", None)
                    e.instance_type, e.instance_collection = "COLLECTION", lib
                    coll.objects.link(e)
                    e.location = (O[0], O[1], 0.0)
                    e.rotation_euler.z = math.atan2(X[1], X[0])
                    w.ob.add("farm", corners, f"farm{len(farms)}")
                    # the drive from the road over the (dammed) ditch onto the yard
                    a0 = (p[0] + n[0] * sd * r["a"] / 2, p[1] + n[1] * sd * r["a"] / 2)
                    a1 = to_world(O, X, Y, 0.0, -3.0)
                    sweep(f"PF_oprit{len(farms)}", [a0, a1],
                          lambda s_, L_=math.dist(a0, a1): [(-3.0, 0.3 + (0.04 - 0.3) * min(1, s_ / L_)),
                                                            (3.0, 0.3 + (0.04 - 0.3) * min(1, s_ / L_))], m["erf"],
                          coll, 1.0)
                    # the farm's own ground: pasture round the yard, flush with the 4 cm concrete floor
                    cells = [[to_world(O, X, Y, lx, ly) for lx, ly in ((gx, gy), (gx + 5, gy), (gx + 5, gy - 5),
                                                                       (gx, gy - 5))]
                             for gx in np.arange(-FARM_X, FARM_X, 5.0) for gy in np.arange(0.0, -FARM_Y, -5.0)]
                    fill = quads(f"PF_erfgrond{len(farms)}", cells, m["wei"], coll, 0.012)
                    farms.append(dict(O=O, X=X, Y=Y, road=r["id"], s=s, side=sd, obj=e, corners=corners, fill=fill))
                    side = -sd
                    break
            s += rng.uniform(700, 1000)
    return farms


# ---------------------------------------------------------------------------- Unreal tiles of the whole polder
def tile_plan(w, roads, farms, pe):
    """{sector: [tile keys]} for every 100 m cell with polder land: 100 m tiles near roads, farms and the city edge,
    one 400 m tile (key i_jx4, on the 400 m grid) where all 16 cells are far from them. Sectors: west (x < -2000),
    zuid (y < -2000), oost (x >= 2000), midden (the rest, up to the coast)."""
    segs = np.vstack([np.hstack([np.array(r["line"])[:-1, :2], np.array(r["line"])[1:, :2]]) for r in roads
                      if len(r["line"]) > 1])
    def cell_land(i, j):
        return any(w.land((i + u) * CELL, (j + v) * CELL) for u, v in ((0.5, 0.5), (0.1, 0.1), (0.9, 0.1),
                                                                      (0.1, 0.9), (0.9, 0.9)))
    def far(i, j):
        x, y = (i + 0.5) * CELL, (j + 0.5) * CELL
        return (pe.road_dist(x, y, segs) > 120.0 and w.hole_dist(x, y) > 150.0
                and all(math.dist((x, y), f["O"][:2]) > 220.0 for f in farms))
    def sector(x, y):
        return "west" if x < -2000 else "zuid" if y < -2000 else "oost" if x >= 2000 else "midden"
    plan = {s_: [] for s_ in ("west", "zuid", "oost", "midden")}
    i0, i1, j0, j1 = int(XW // CELL), int(XE // CELL), int(YS // CELL), int(YN // CELL)
    for bi in range(i0 - i0 % 4, i1, 4):
        for bj in range(j0 - j0 % 4, j1, 4):
            cells = [(i, j) for i in range(bi, bi + 4) for j in range(bj, bj + 4)
                     if i0 <= i < i1 and j0 <= j < j1 and (i, j) not in w.hole and cell_land(i, j)]
            if not cells:
                continue
            sec = sector((bi + 2) * CELL, (bj + 2) * CELL)
            if len(cells) == 16 and all(far(i, j) for i, j in cells):
                plan[sec].append(f"{bi}_{bj}x4")
            else:
                plan[sec] += [f"{i}_{j}" for i, j in cells]
    return plan


# ---------------------------------------------------------------------------- fields and ditches
def regions():
    """(x0, y0, x1, y1, axis): axis 0 = ditches on x = const lines (parcels run N-S), 1 = on y = const."""
    return [(XW, YS, XE, BOUND_Y, 0), (XW, BOUND_Y, -1000.0, YN, 1), (1000.0, BOUND_Y, XE, YN, 1)]


def ditch_lines():
    """(axis, U, lo, hi): every 100 m grid line inside a region (axis 0: x = U from y lo to hi), plus y = -1000."""
    out = []
    for x0, y0, x1, y1, ax in regions():
        u0, u1, v0, v1 = (x0, x1, y0, y1) if ax == 0 else (y0, y1, x0, x1)
        for U in np.arange(math.ceil(u0 / CELL) * CELL, u1, CELL):
            if u0 < U < u1:
                out.append((ax, float(U), v0, v1 - (HALF if ax == 0 and v1 == BOUND_Y else 0.0)))
    out.append((1, BOUND_Y, XW, XE))
    return out


def P(ax, u, v):
    return (u, v) if ax == 0 else (v, u)


def build_ditches(w, coll, m, out, step=4.0):
    n = 0
    for ax, U, lo, hi in ditch_lines():
        ts = np.arange(lo, hi + 0.01, step)
        states = []
        for t in ts:
            x, y = P(ax, U, t)
            sides = [w.land(*P(ax, U + s * 50.0, t)) for s in (-1, 1)]
            d = w.ob.dist(x, y)
            if not any(sides) or d <= 0.0:
                states.append(0)
            elif all(sides) and d > HALF + 3.0 and w.land(x, y):
                states.append(2)
            else:
                states.append(1)
        i = 0
        while i < len(ts):
            if states[i] == 0:
                i += 1
                continue
            j = i
            while j + 1 < len(ts) and states[j + 1] != 0:
                j += 1
            if j > i:
                dep = taper(states[i:j + 1], step)
                t0, t1 = ts[i], ts[j]
                if i > 0:                                  # run on to the exact edge of what stopped it
                    t0 = edge(w, ax, U, ts[i], ts[i - 1])
                if j + 1 < len(ts):
                    t1 = edge(w, ax, U, ts[j], ts[j + 1])
                line = [P(ax, U, t0), P(ax, U, t1)]
                ditch_run(f"PF_sloot{n}", line, dep, step, coll, m, out)
                n += 1
            i = j + 1
    return n


def edge(w, ax, U, t_in, t_out):
    """Bisect between a band sample and a closed one: the last t where the band may still lie (0.3 m into a corridor
    or yard, so no gap shows)."""
    def ok(t):
        x, y = P(ax, U, t)
        return any(w.land(*P(ax, U + s * 50.0, t)) for s in (-1, 1)) and w.ob.dist(x, y) > -0.3
    for _ in range(8):
        mid = (t_in + t_out) / 2
        t_in, t_out = (mid, t_out) if ok(mid) else (t_in, mid)
    return t_in


USES = (("wei", 0.38), ("wei2", 0.17), ("maai", 0.15), ("balen", 0.06), ("mais", 0.12), ("akker", 0.12))


def field_rects(w, rng):
    """Field rectangles in their region frame: dict(ax, u0, u1, v0, v1, use)."""
    lines = {(ax, U) for ax, U, _, _ in ditch_lines()}
    out = []
    for x0, y0, x1, y1, ax in regions():
        u0, u1, v0, v1 = (x0, x1, y0, y1) if ax == 0 else (y0, y1, x0, x1)
        us = sorted({u0, u1, *[U for a_, U in lines if a_ == ax and u0 < U < u1]})
        for ua, ub in zip(us, us[1:]):
            fa = ua + (HALF if (ax, ua) in lines else 0.0)
            fb = ub - (HALF if (ax, ub) in lines else 0.0)
            um = (ua + ub) / 2
            vs = np.arange(v0, v1 + 0.01, CELL)
            ok = [w.land(*P(ax, um, (a + b) / 2)) for a, b in zip(vs, vs[1:])]
            k = 0
            while k < len(ok):
                if not ok[k]:
                    k += 1
                    continue
                j = k
                while j + 1 < len(ok) and ok[j + 1]:
                    j += 1
                sa, sb = vs[k], vs[j + 1]
                if ax == 0 and abs(sb - BOUND_Y) < 1:
                    sb -= HALF
                if ax == 1 and abs(ua - BOUND_Y) < 1:
                    pass
                cuts = [sa]
                while sb - cuts[-1] > 330:
                    cuts.append(cuts[-1] + rng.uniform(100, 300))
                cuts.append(sb)
                if len(cuts) > 2 and cuts[-1] - cuts[-2] < 80:
                    cuts.pop(-2)
                for va, vb in zip(cuts, cuts[1:]):
                    r_, acc = rng.random(), 0.0
                    use = "wei"
                    for u_, p_ in USES:
                        acc += p_
                        if r_ < acc:
                            use = u_
                            break
                    out.append(dict(ax=ax, u0=fa, u1=fb, v0=va, v1=vb, use=use))
                k = j + 1
    return out


def field_mesh(w, f, name, mat_, coll, furrows=False):
    """The field's ground, cambered across u, clipped by the corridors and yards; None if nothing is left."""
    ax, u0, u1, v0, v1 = f["ax"], f["u0"], f["u1"], f["v0"], f["v1"]
    if furrows:
        prof = []
        uu = u0
        while uu < u1 - 0.4:
            hump = 0.18 * math.sin(math.pi * (uu - u0) / (u1 - u0))
            prof += [(uu, hump - 0.06), (uu + 0.2, hump + 0.08), (uu + 0.35, hump + 0.06)]
            uu += 0.55
    else:
        prof = [(u0 + (u1 - u0) * t, 0.18 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 11)]
    nv = max(1, math.ceil((v1 - v0) / 25.0))
    bm = bmesh.new()
    rows = [[bm.verts.new((*P(ax, u, v0 + (v1 - v0) * i / nv), z)) for u, z in prof] for i in range(nv + 1)]
    for r0, r1 in zip(rows, rows[1:]):
        for j in range(len(prof) - 1):
            bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
    xs = [P(ax, u0, v0), P(ax, u1, v1)]
    bb = (min(p[0] for p in xs), min(p[1] for p in xs), max(p[0] for p in xs), max(p[1] for p in xs))
    obs = w.ob.overlapping(bb)
    for it in obs:
        poly = it["poly"]
        for k in range(len(poly)):
            a, b = poly[k], poly[(k + 1) % len(poly)]
            no = Vector((b[1] - a[1], a[0] - b[0], 0.0))
            if no.length < 1e-6:
                continue
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(a[0], a[1], 0.0), plane_no=no.normalized(), dist=1e-4)
    if obs:
        dead = [fc for fc in bm.faces if any(inside(tuple(fc.calc_center_median())[:2], it["poly"]) for it in obs)]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
    if not bm.faces:
        bm.free()
        return None
    bm.normal_update()
    for fc in bm.faces:
        if fc.normal.z < 0:
            fc.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat_, coll)


def frect_world(f, shrink=0.0):
    a, b = P(f["ax"], f["u0"] + shrink, f["v0"] + shrink), P(f["ax"], f["u1"] - shrink, f["v1"] - shrink)
    return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])


def dist_cams(cams, bb):
    return min(math.hypot(max(bb[0] - x, 0, x - bb[2]), max(bb[1] - y, 0, y - bb[3])) for x, y in cams)


def free(w, x, y, pad=3.0):
    return w.land(x, y) and w.ob.dist(x, y) > pad


# ---------------------------------------------------------------------------- field dressing
def hay_rows(w, f, coll, m, rng, cams, k):
    """Windrows (zwad) along the field every 7 m: wandering, 0.7-1.5 m wide, 0.12-0.35 m high, frayed edges and
    gaps where the rake lifted; cut grass on them near the cameras."""
    near = dist_cams(cams, frect_world(f)) < 400
    step = 1.2 if near else 2.5
    u = f["u0"] + 4.0
    n = 0
    noise = lambda s, ph, sc: (math.sin(s / sc + ph) + 0.5 * math.sin(s / (sc * 0.37) + 2 * ph))  # noqa: E731
    while u < f["u1"] - 3.0:
        ph = rng.uniform(0, 6.3)
        vs = np.arange(f["v0"] + 5, f["v1"] - 5, step)
        cur = []
        segs = []
        gap_until = -1.0
        for v in vs:
            if v < gap_until:
                if len(cur) > 2:
                    segs.append(cur)
                cur = []
                continue
            if rng.random() < step / 45.0:
                gap_until = v + rng.uniform(2, 7)
            uu = u + 0.12 * noise(v, ph, 14.0)
            x, y = P(f["ax"], uu, v)
            if not free(w, x, y, 2.0):
                if len(cur) > 2:
                    segs.append(cur)
                cur = []
                continue
            cur.append((v, uu))
        if len(cur) > 2:
            segs.append(cur)
        for seg in segs:
            bm = bmesh.new()
            rows = []
            for v, uu in seg:
                wd = 0.55 + 0.12 * noise(v, ph + 1, 6.0) + rng.uniform(-0.04, 0.04)
                hh = max(0.08, 0.24 + 0.08 * noise(v, ph + 2, 3.0) + rng.uniform(-0.03, 0.03))
                prof = [(-wd - rng.uniform(0, 0.15), -0.03), (-wd * 0.55, hh * 0.7), (rng.uniform(-0.1, 0.1), hh),
                        (wd * 0.55, hh * 0.75), (wd + rng.uniform(0, 0.15), -0.03)]
                camber = 0.18 * math.sin(math.pi * (uu - f["u0"]) / (f["u1"] - f["u0"]))
                rows.append([bm.verts.new((*P(f["ax"], uu + o, v), camber + z)) for o, z in prof])
            for r0, r1 in zip(rows, rows[1:]):
                for j in range(4):
                    bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
            bm.normal_update()
            for fc in bm.faces:
                if fc.normal.z < 0:
                    fc.normal_flip()
            bs.uv_world(bm)
            o = bs.mesh_obj(f"PF_zwad{k}_{n}", bm, m["zwad"], coll)
            if near:
                groen.scatter(f"PF_zwadhooi{k}_{n}", o, p2.hay_lib(),
                              lambda x, y, z: 260.0 * groen.near(cams, 40.0, 160.0)(x, y), coll, seed=60 + n,
                              scale=(0.7, 1.1), tilt=1.2)
            n += 1
        u += 7.0 + rng.uniform(-0.4, 0.4)
    return n


def bale_mesh(m, film):
    key = "PF_baal_" + film.name
    if key in bpy.data.meshes:
        return bpy.data.meshes[key]
    o = bs.lathe(key, [(0.0, 0.0), (0.58, 0.0), (0.62, 0.04), (0.625, 0.6), (0.62, 1.16), (0.58, 1.2), (0.0, 1.2)],
                 film, (0, 0, 0), segs=28, coll=None)
    me = o.data
    me.name = key
    bpy.data.objects.remove(o)
    return me


def bales(w, f, coll, m, rng, k):
    film = m["folie"] if rng.random() < 0.8 else m["folie_z"]
    me = bale_mesh(m, film)
    n = 0
    spots = [(rng.uniform(f["u0"] + 10, f["u1"] - 10), rng.uniform(f["v0"] + 8, f["v1"] - 8), rng.uniform(0, 6.3))
             for _ in range(rng.randint(15, 30))]
    sv = f["v0"] + 6.0
    spots += [(f["u0"] + 8 + (i % 7) * 1.3, sv + (i // 7) * 1.3, 0.0) for i in range(14)]
    for u, v, yaw in spots:
        x, y = P(f["ax"], u, v)
        if not free(w, x, y, 3.0):
            continue
        o = bpy.data.objects.new(f"PF_baal{k}_{n}", me)
        coll.objects.link(o)
        o.rotation_euler = (math.pi / 2, 0, yaw if f["ax"] == 0 else yaw + math.pi / 2)
        o.location = (x, y, 0.62 + 0.1)
        n += 1
    return n


def maize_lib(rng):
    if "PF_mais_lib" in bpy.data.collections:
        return bpy.data.collections["PF_mais_lib"]
    lib = bpy.data.collections.new("PF_mais_lib")
    leaf = mat("P_maisblad", lambda n: bs.simple(n, (0.09, 0.20, 0.04), 0.6, noise=0.2, scale=8.0))
    for i in range(6):
        p2.maize_plant(rng, f"PF_mais_v{i}", lib, leaf)
    return lib


def maize_plants(w, f, coll, cams, rng, k, r_max=320.0):
    """Real plants (rows 0.75 m, a plant every 0.17 m) on the part of the field within r_max of a ground camera."""
    verts = []
    v = f["v0"] + 1.0
    while v < f["v1"] - 1.0:
        u = f["u0"] + 1.0
        while u < f["u1"] - 1.0:
            x, y = P(f["ax"], u, v)
            if min(math.hypot(x - cx, y - cy) for cx, cy in cams) < r_max:
                verts.append((x + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.04, 0.04), 0.1))
            u += 0.75
        v += 0.17
    verts = [p for p in verts if free(w, p[0], p[1], 0.5)]
    if not verts:
        return 0
    me = bpy.data.meshes.new(f"PF_mais_pts{k}")
    me.from_pydata(verts, [], [])
    o = bs.link(bpy.data.objects.new(f"PF_mais{k}", me), coll)
    ng = bpy.data.node_groups.get("PF_mais_gn") or _maize_gn(maize_lib(rng))
    o.modifiers.new("mais", "NODES").node_group = ng
    return len(verts)


def _maize_gn(lib):
    ng = bpy.data.node_groups.new("PF_mais_gn", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = lib
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ip = N.new("GeometryNodeInstanceOnPoints")
    ip.inputs["Pick Instance"].default_value = True
    ri = N.new("FunctionNodeRandomValue")
    ri.data_type = "INT"
    ri.inputs["Min"].default_value, ri.inputs["Max"].default_value = 0, 5
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value, rr.inputs["Max"].default_value = (-0.05, -0.05, 0), (0.05, 0.05, 6.28)
    rs = N.new("FunctionNodeRandomValue")
    rs.inputs["Min"].default_value, rs.inputs["Max"].default_value = 0.85, 1.1
    L.new(gi.outputs[0], ip.inputs["Points"])
    L.new(ci.outputs[0], ip.inputs["Instance"])
    L.new(ri.outputs["Value"], ip.inputs["Instance Index"])
    L.new(rr.outputs["Value"], ip.inputs["Rotation"])
    L.new(rs.outputs["Value"], ip.inputs["Scale"])
    L.new(ip.outputs[0], go.inputs[0])
    return ng


def maize_lod_lib(rng):
    """Cheap maize plants for the far rows (~40 faces): a 3-sided stalk and 9 leaves of 3 segments, a bit broader so
    the sparser stand still closes up in perspective."""
    if "PF_mais_lod" in bpy.data.collections:
        return bpy.data.collections["PF_mais_lod"]
    lib = bpy.data.collections.new("PF_mais_lod")
    leaf = mat("P_maisblad", lambda n: bs.simple(n, (0.09, 0.20, 0.04), 0.6, noise=0.2, scale=8.0))
    for i in range(6):                                         # 6 like the near lib (the GN picks index 0-5)
        H = rng.uniform(2.2, 2.7)
        bm = bmesh.new()
        st_ = bmesh.ops.create_cone(bm, cap_ends=False, segments=3, radius1=0.02, radius2=0.01, depth=H)
        bmesh.ops.translate(bm, vec=(0, 0, H / 2), verts=st_["verts"])
        for k in range(9):
            z = 0.35 + (H - 0.7) * k / 8
            a_ = k * 2.4 + rng.uniform(-0.3, 0.3)
            Ln = 0.95 * math.sin(math.pi * (0.15 + 0.7 * k / 8)) + 0.3
            d = Vector((math.cos(a_), math.sin(a_), 0))
            sd = Vector((-d.y, d.x, 0))
            prev = None
            for t in (0.0, 0.4, 0.75, 1.0):
                c = d * Ln * t + Vector((0, 0, z + 0.45 * Ln * math.sin(math.pi * 0.6 * t) - 0.3 * Ln * t * t))
                wd = 0.11 * (1 - 0.7 * t) + 0.01
                v = (bm.verts.new(c - sd * wd), bm.verts.new(c + sd * wd))
                if prev:
                    bm.faces.new((prev[0], prev[1], v[1], v[0]))
                prev = v
        me = bpy.data.meshes.new(f"PF_mais_lod{i}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(leaf)
        lib.objects.link(bpy.data.objects.new(f"PF_mais_lod{i}", me))
    return lib


def maize_far(w, f, coll, cams, rng, k, r0=320.0, r1=1800.0):
    """Maize beyond the near plants: the same 0.75 m rows of cheap plants, a plant every 0.45 m out to 700 m and
    every 0.9 m beyond (the rows close up in perspective). Fields that start past 1200 m stay flat with the
    crop-coloured ground: never a raised block."""
    us = np.arange(f["u0"] + 1.0, f["u1"] - 1.0, 0.75)
    vs = np.arange(f["v0"] + 1.0, f["v1"] - 1.0, 0.45)
    U, Vv = np.meshgrid(us, vs, indexing="ij")
    U, Vv = U.ravel(), Vv.ravel()
    X, Y = (U, Vv) if f["ax"] == 0 else (Vv, U)
    C = np.array(cams)
    D = np.sqrt(((X[:, None] - C[None, :, 0]) ** 2 + (Y[:, None] - C[None, :, 1]) ** 2).min(axis=1))
    row = np.round((Vv - vs[0]) / 0.45).astype(int)
    keep = (D >= r0) & (D < r1) & ((D < 700.0) | (row % 2 == 0))
    X, Y = X[keep], Y[keep]
    verts = [(x + rng.uniform(-0.05, 0.05), y + rng.uniform(-0.06, 0.06), 0.1) for x, y in zip(X, Y)
             if free(w, x, y, 0.5)]
    if not verts:
        return 0
    me = bpy.data.meshes.new(f"PF_maisver_pts{k}")
    me.from_pydata(verts, [], [])
    o = bs.link(bpy.data.objects.new(f"PF_maisver{k}", me), coll)
    ng = bpy.data.node_groups.get("PF_mais_gn_lod")
    if ng is None:
        ng = _maize_gn(maize_lod_lib(rng))
        ng.name = "PF_mais_gn_lod"
    o.modifiers.new("mais", "NODES").node_group = ng
    return len(verts)


ANIMAL_H = dict(koe=1.45, schaap=0.85, paard=1.65)


def herd(w, f, kind, cnt, coll, rng, out, centre=None, heading=None):
    libs = p2.scan_lib(kind)
    if not libs:
        return 0
    if centre is None:
        for _ in range(20):
            u, v = rng.uniform(f["u0"] + 15, f["u1"] - 15), rng.uniform(f["v0"] + 15, f["v1"] - 15)
            if free(w, *P(f["ax"], u, v), 10.0):
                break
        else:
            return 0
    else:
        u, v = centre
    heading = rng.uniform(0, 6.28) if heading is None else heading
    n = 0
    for i in range(cnt):
        uu = min(max(u + rng.gauss(0, 10), f["u0"] + 4), f["u1"] - 4)
        vv = min(max(v + rng.gauss(0, 18), f["v0"] + 4), f["v1"] - 4)
        x, y = P(f["ax"], uu, vv)
        if not free(w, x, y, 4.0):
            continue
        camber = 0.18 * math.sin(math.pi * (uu - f["u0"]) / (f["u1"] - f["u0"]))
        p2.place_scan(libs, f"PF_dier{len(out['animals'])}", (x, y, camber), heading + rng.gauss(0, 0.8), coll, rng,
                      ANIMAL_H[kind] * rng.uniform(0.92, 1.06))
        out["animals"].append((x, y, kind))
        n += 1
    return n


# ---------------------------------------------------------------------------- far
def far_zone(w, roads, coll, m, rng):
    """Beyond the detailed zone: a flat patchwork of fields with dark ditch lines, far farms with poplar windbreaks,
    the village; texture slabs to the horizon; the sea north of the coast."""
    uses = [m["wei"], m["wei2"], m["maai"], m["akker"], m["mais_top"], m["wei"]]
    rects = {i: [] for i in range(len(uses))}
    ditches = []
    bands = [(XW - FAR, YS - FAR, XE + FAR, YS, 0), (XW - FAR, YS, XW, YN + 100, 1), (XE, YS, XE + FAR, YN + 100, 1)]
    for x0, y0, x1, y1, ax in bands:
        u0, u1, v0, v1 = (x0, x1, y0, y1) if ax == 0 else (y0, y1, x0, x1)
        for U in np.arange(u0, u1, CELL):
            v = v0
            while v < v1:
                vb = min(v1, v + rng.uniform(150, 450))
                rects[rng.randrange(len(uses))].append([P(ax, U + 1.3, v), P(ax, U + CELL - 1.3, v),
                                                        P(ax, U + CELL - 1.3, vb), P(ax, U + 1.3, vb)])
                v = vb
            ditches.append([P(ax, U - 1.3, v0), P(ax, U + 1.3, v0), P(ax, U + 1.3, v1), P(ax, U - 1.3, v1)])
    for i, rs in rects.items():
        quads(f"PF_ver_velden{i}", rs, uses[i], coll, 0.0)
    quads("PF_ver_sloten", ditches, m["sloot"], coll, -0.05)
    for nm, lo, hi in (("Z", (-30000, -30000), (30000, YS - FAR)), ("W", (-30000, YS - FAR), (XW - FAR, YN + 100)),
                       ("O", (XE + FAR, YS - FAR), (30000, YN + 100))):
        quads(f"PF_horizon{nm}", [[lo, (hi[0], lo[1]), hi, (lo[0], hi[1])]], m["ver"], coll, -0.02)
    # the sea: a dike-foot bank along the coast, water beyond
    coast = [(XW - FAR - 100, w.coast(XW)), *[(x, y) for x, y in zip(w.cx, w.cy)], (XE + FAR + 100, w.coast(XE))]
    sweep("PF_kust", coast, [(-90.0, -0.04), (-10.0, -0.02), (0.0, 0.6), (8.0, -0.4), (30.0, -1.6)], m["berm"], coll,
          50.0)
    sweep("PF_zee_rand", coast, [(6.0, -0.4), (200.0, -0.4)], m["zee"], coll, 50.0)
    quads("PF_zee", [[(-30000, 1300), (30000, 1300), (30000, 30000), (-30000, 30000)]], m["zee"], coll, -0.4)
    # under everything, below the ditch beds: no gap anywhere shows the void
    quads("PF_ondergrond", [[(XW - FAR, YS - FAR), (XE + FAR, YS - FAR), (XE + FAR, YN + 150), (XW - FAR, YN + 150)]],
          m["ver"], coll, -1.0)
    libs = [bpy.data.collections[f"PF_boerlib{k}"] for k in range(2)]
    pop = p2.scan_lib("italiaanse_populier")
    nfar = 0
    for _ in range(400):
        if nfar >= 34:
            break
        x, y = rng.uniform(XW - FAR + 300, XE + FAR - 300), rng.uniform(YS - FAR + 300, YN - 200)
        if XW - 300 < x < XE + 300 and YS - 300 < y:
            continue
        if any(min(seg_pt((x, y), a, b) for a, b in [(r["line"][-1], r["far"])]) < 150 for r in roads if r.get("far")):
            continue
        yaw = rng.choice((0.0, math.pi / 2, math.pi, -math.pi / 2)) + rng.uniform(-0.05, 0.05)
        e = bpy.data.objects.new(f"PF_verboer{nfar}", None)
        e.instance_type, e.instance_collection = "COLLECTION", libs[nfar % 2]
        coll.objects.link(e)
        e.location, e.rotation_euler.z = (x, y, 0.0), yaw
        c, s_ = math.cos(yaw), math.sin(yaw)
        if pop and nfar % 3 != 2:              # Lombardy poplars as a windbreak behind the yard
            for j in range(16):
                lx, ly = -60 + j * 7.5, -135.0
                p2.place_scan(pop, f"PF_verpop{nfar}_{j}", (x + c * lx - s_ * ly, y + s_ * lx + c * ly, -0.45),
                              rng.uniform(0, 6.3), coll, rng, 26.0 * rng.uniform(0.9, 1.1))
        nfar += 1
    p2.village(coll, rng, 6500.0, -1500.0)
    toren = mat("P_toren", lambda n: bs.lib("baksteen", n, dirt=0.4))
    bs.slab("PF_kerk", (6500, -1500, 0), (6508, -1492, 22), toren, coll=coll)
    bs.lathe("PF_spits", [(0, 0), (4.5, 0), (0.2, 18), (0, 18.5)], mat("P_leidak", lambda n: bs.lib("leisteen", n)),
             (6504, -1496, 22), segs=8, coll=coll)
    return nfar


# ---------------------------------------------------------------------------- the city (stand-in)
def rings(poly):
    """A plan polygon as a list of rings of (x, y), duplicate points dropped."""
    rs = poly if poly and isinstance(poly[0][0], (list, tuple)) else [poly]
    out = []
    for r in rs:
        pts = []
        for p in r:
            if not pts or math.dist(pts[-1], p) > 0.05:
                pts.append((p[0], p[1]))
        if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 0.05:
            pts.pop()
        if len(pts) >= 3:
            out.append(pts)
    return out


def flat(name, polys, mat_, coll, z):
    bm = bmesh.new()
    for pts in polys:
        try:
            bm.faces.new([bm.verts.new((x, y, z)) for x, y in pts])
        except ValueError:
            pass
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat_, coll)


def city_massing(w, coll, m):
    """For the overview only: the plan's blocks raised to their storeys, its water, parks and streets, standing in for
    the city tiles (Unreal has the real ones, far too heavy to load here)."""
    plan = w.plan
    bm = bmesh.new()
    for b in plan["blocks"] + plan["buildings"]:
        fl = b.get("floors", [4, 4])
        H = 3.2 * (sum(fl) / len(fl) if isinstance(fl, list) else fl) if "floors" in b else 16.0
        for pts in rings(b["poly"])[:1]:
            try:
                f = bm.faces.new([bm.verts.new((x, y, 0.0)) for x, y in pts])
            except ValueError:
                continue
            ret = bmesh.ops.extrude_face_region(bm, geom=[f])
            top = [v for v in ret["geom"] if isinstance(v, bmesh.types.BMVert)]
            bmesh.ops.translate(bm, vec=(0, 0, H), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    blok = mat("PF_blok", lambda n: bs.simple(n, (0.42, 0.36, 0.31), 0.85, noise=0.3, scale=40.0))
    bs.mesh_obj("PF_stad_blokken", bm, blok, coll)
    flat("PF_stad_water", [r for wt in plan["water"] for r in rings(wt["poly"])], m["zee"], coll, 0.03)
    flat("PF_stad_parken", [r for pk in plan["parks"] for r in rings(pk["poly"])], m["wei"], coll, 0.02)
    for k, r in enumerate(plan["roads"]):
        line = [tuple(p) for p in r["line"]]
        if len(line) > 1 and rand.cell(*line[len(line) // 2]) in w.hole:
            wd = float(r["width"]) / 2
            sweep(f"PF_stad_weg{k}", line, [(-wd, 0.04), (wd, 0.04)], m["asfalt"], coll, 200.0)


# ---------------------------------------------------------------------------- self-check
def check(w, fields, farms, out, roads):
    """No field, farm or animal in the city hole or the sea; no field on a road; no ditch across a road."""
    bad = []
    rd = {r["id"]: r for r in roads}
    for f in fields:
        for pg in f["obj"].data.polygons:
            x, y = pg.center.x, pg.center.y
            if rand.cell(x, y) in w.hole or y >= w.coast(x) - 5.0:
                bad.append(f"field {f['obj'].name} face at {x:.0f},{y:.0f} in the city or the sea")
                break
            if any(it["seg"] and seg_pt((x, y), it["seg"][0], it["seg"][1]) < it["seg"][2] - 0.5 for it in w.ob.near(x, y)):
                bad.append(f"field {f['obj'].name} face at {x:.0f},{y:.0f} on a road or the river")
                break
    for fm in farms:
        for c in fm["corners"] + [fm["O"]]:
            if not w.land(*c) or w.hole_dist(*c) < 150.0:
                bad.append(f"farm at {fm['O']} too close to the city or in the sea")
    for x, y, kind in out["animals"]:
        if not w.land(x, y) or w.ob.dist(x, y) < 1.0:
            bad.append(f"{kind} at {x:.0f},{y:.0f} off the pasture")
    for line, depth, step, L in out["ditch_lines"]:
        for (x, y), d in zip(resample(line, step), depth):
            if d > 0.05 and any(it["kind"] == "road" and seg_pt((x, y), it["seg"][0], it["seg"][1])
                                < rd[it["owner"]]["a"] / 2 + 0.5 * rd[it["owner"]]["verge"] for it in w.ob.near(x, y)):
                bad.append(f"ditch across a road at {x:.0f},{y:.0f}")
                break
    for b in bad[:30]:
        print("[polder_full] CHECK", b, flush=True)
    assert not bad, f"{len(bad)} self-check failures"
    print(f"[polder_full] self-check ok: {len(fields)} fields, {len(farms)} farms, {len(out['animals'])} animals, "
          f"{len(out['ditch_lines'])} ditch runs", flush=True)


# ---------------------------------------------------------------------------- scene
def views(w, roads, farms, fields, out):
    V = dict(
        overzicht=((-3500.0, -2700.0, 800.0), (-1500.0, -600.0, 0.0), 26),
        n201=((-2150.0, -83.3, 2.0), (-2700.0, -36.0, 1.6), 30),
        dijkweg=((678.3, -1650.0, 2.0), (640.0, -2150.0, 1.2), 28),
        oost=((1500.0, -250.0, 35.0), (2700.0, -1450.0, 0.0), 28),
    )
    return V


def main(a):
    out_dir = rm.ROOT / "renders" / "stad" / "polder_full"
    out_dir.mkdir(parents=True, exist_ok=True)
    sc = st.setup(a)
    coll = sc.collection
    rng = random.Random(11)
    m = materials()
    w = World()
    out = {k: [] for k in ("asphalt", "verges", "banks", "water", "ditch_lines", "dams", "willows", "animals")}
    roads = road_list(w)
    print(f"[polder_full] roads: {[(r['id'], r['style'], round(sum(math.dist(p, q) for p, q in zip(r['line'], r['line'][1:])))) for r in roads]}", flush=True)
    build_roads(w, roads, coll, m, out)
    riv, riv_far = amstel(w)
    build_river(w, riv, riv_far, coll, m, out)
    libs = farm_libs(m)
    for nm in ("P_erfbeton", "PF_erfbeton"):
        dirty_yard(nm)
    farms = place_farms(w, roads, libs, coll, m, rng)
    print(f"[polder_full] farms: {len(farms)}", flush=True)
    V = views(w, roads, farms, [], out)
    f0 = next((f for f in farms if f["road"].startswith("Polderweg")), farms[0])
    O, X, Y = f0["O"], f0["X"], f0["Y"]
    hz = next(r for r in roads if r["id"] == f0["road"])["h"]
    cam = to_world(O, X, Y, -48.0, hz - 1.5)
    V["boer"] = ((*cam, 2.0), (*to_world(O, X, Y, -16.0, -22.0), 3.5), 28)
    print(f"[polder_full] boer cam on {f0['road']} at {cam}", flush=True)
    eb = next(o for o in f0["obj"].instance_collection.objects if o.name.startswith("P_erfboom0"))
    tr = to_world(O, X, Y, eb.location.x, eb.location.y)
    V["wortel2"] = ((*to_world(O, X, Y, eb.location.x + 6.5, eb.location.y + 3.0), 1.5), (*tr, 0.4), 30)
    # the pasture by the N201 with the herd for the animal view: a stretch with no farm, fixed before the fields
    n201 = lambda x: -60.0 - 0.1 * (x + 2400.0)  # noqa: E731
    hx = next(x for x in np.arange(-2900.0, -3800.0, -100.0) if all(math.dist((x, n201(x)), f["O"]) > 300 for f in farms))
    top = math.floor((n201(hx) - 12.0) / CELL) * CELL           # the parcel just south of the road
    herd_at = (hx, top - 50.0)
    dh = n201(hx) - 4.5 - herd_at[1]
    V["dieren"] = ((hx + 0.45 * dh, n201(hx) - 4.5, 1.8), (hx - 10.0, herd_at[1], 0.9), 40 if dh < 70 else 55)
    ground = [(v[0][0], v[0][1]) for v in V.values() if v[0][2] < 10]
    road_side(w, roads, farms, coll, m, rng, out)
    # no willow trunk right in front of a ground camera (the root view keeps its own)
    wl = min(out["willows"], key=lambda t: math.hypot(t[0] + 2620, t[1] + 30)) if out["willows"] else None
    for o in [o for o in coll.objects if o.name.startswith("PF_wilg")]:
        if (wl is None or math.dist(o.location[:2], wl[:2]) > 0.5) and min(math.dist(o.location[:2], c) for c in ground) < 9.0:
            bpy.data.objects.remove(o)
    if wl:
        V["wortel"] = ((wl[0] + 4.0, wl[1] + 0.6 * wl[4], 1.25 + wl[2]), (wl[0], wl[1], wl[2] + 0.35), 30)
        ground.append((wl[0], wl[1]))
    print(f"[polder_full] willows: {len(out['willows'])}, dams: {len(out['dams'])}", flush=True)
    nd = build_ditches(w, coll, m, out)
    print(f"[polder_full] grid ditch runs: {nd}", flush=True)
    rects = field_rects(w, rng)
    for f in rects:
        x0, y0, x1, y1 = frect_world(f)
        if x0 <= herd_at[0] <= x1 and y0 <= herd_at[1] <= y1:
            f["use"] = "wei"
            f["show"] = True
    fields = []
    counts = {}
    n_far = 0
    for k, f in enumerate(rects):
        u = f["use"]
        dc = dist_cams(ground, frect_world(f))
        mat_ = m["akker" if u == "akker" else "maai" if u in ("maai", "balen") else "wei2" if u == "wei2"
                 else "mais_top" if u == "mais" and dc >= 1200 else "akker" if u == "mais" else "wei"]
        o = field_mesh(w, f, f"PF_veld{k}", mat_, coll, furrows=(u == "akker" and dc < 300))
        if o is None:
            continue
        f["obj"], f["dc"] = o, dc
        fields.append(f)
        counts[u] = counts.get(u, 0) + 1
        if u == "mais":
            if dc < 320:
                maize_plants(w, f, coll, ground, rng, k)
            if dc < 1200 and n_far < 3_000_000:              # the rest of the field (whole field, so no bare end)
                n_far += maize_far(w, f, coll, ground, rng, k)
        elif u == "maai" and rng.random() < 0.6:
            hay_rows(w, f, coll, m, rng, ground, k)
        elif u == "balen":
            bales(w, f, coll, m, rng, k)
    print(f"[polder_full] fields: {len(fields)} {counts}, far maize plants {n_far}", flush=True)
    # herds: the show herd, then cows / sheep / horses in some of the pastures (instances, ~2500 at most)
    for f in fields:
        if f.get("show"):
            u_, v_ = (herd_at[0], herd_at[1]) if f["ax"] == 0 else (herd_at[1], herd_at[0])
            nh = herd(w, f, "koe", 26, coll, rng, out, centre=(u_, v_), heading=2.0)
            print(f"[polder_full] show herd: {nh} cows at {herd_at}, field {frect_world(f)} {f['use']}", flush=True)
    for f in fields:
        if f["use"] not in ("wei", "wei2") or f.get("show") or len(out["animals"]) > 2500:
            continue
        r_ = rng.random()
        if r_ < 0.26:
            herd(w, f, "koe", rng.randint(12, 35), coll, rng, out)
        elif r_ < 0.34:
            herd(w, f, "schaap", rng.randint(15, 40), coll, rng, out)
        elif r_ < 0.37:
            herd(w, f, "paard", rng.randint(2, 4), coll, rng, out)
    print(f"[polder_full] animals: {len(out['animals'])}", flush=True)
    # the city hole: plain ground (the city tiles go there in Unreal)
    quads("PF_stadsgat", [[(i * CELL, j * CELL), ((i + 1) * CELL, j * CELL), ((i + 1) * CELL, (j + 1) * CELL),
                           (i * CELL, (j + 1) * CELL)] for i, j in w.hole], m["stad"], coll, 0.0)
    print(f"[polder_full] far farms: {far_zone(w, roads, coll, m, rng)}", flush=True)
    city_massing(w, coll, m)
    check(w, fields, farms, out, roads)
    # grass blades, verges and ditch banks: only near the ground cameras
    def near_obj(o, r_end):
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        return dist_cams(ground, (min(v.x for v in bb), min(v.y for v in bb), max(v.x for v in bb),
                                  max(v.y for v in bb))) < r_end
    for f in fields:
        if f["dc"] < 150:
            if f["use"] in ("wei", "wei2"):
                groen.meadow(f"PG_{f['obj'].name}", f["obj"], coll, ground, "weiland", seed=20, r_full=35.0, r_end=150.0)
            elif f["use"] in ("maai", "balen"):
                groen.meadow(f"PG_{f['obj'].name}", f["obj"], coll, ground, "gazon", seed=30, r_full=25.0, r_end=100.0)
    for f in farms:
        if near_obj(f["fill"], 150.0):
            def off_yard(x, y, f=f):
                dx, dy = x - f["O"][0], y - f["O"][1]
                lx, ly = dx * f["X"][0] + dy * f["X"][1], dx * f["Y"][0] + dy * f["Y"][1]
                px, py = lx + 262.0, ly + p2.ROAD_Y - 4.0       # back to polder2's erf frame (farm_libs)
                on = any(x0 - 0.4 < px < x1 + 0.4 and y0 - 0.4 < py < y1 + 0.4 for x0, y0, x1, y1 in p2.ERF_PAVE + p2.ERF_BUILT)
                return 0.0 if on or (abs(lx) < 3.2 and ly > -3.0) else 1.0
            groen.meadow(f"PG_{f['fill'].name}", f["fill"], coll, ground, "weiland", seed=40, r_full=35.0, r_end=150.0,
                         mask=off_yard)
    for k, o in enumerate(out["verges"] + out["banks"]):
        if near_obj(o, 140.0):
            groen.meadow(f"PG_rand{k}", o, coll, ground, "ruig", seed=10 + k % 7, r_full=30.0, r_end=140.0)
    nf = groen.near(ground, 60, 220)
    for line, depth, step, L in out["ditch_lines"]:
        pts = resample(line, step)
        fr = frames(pts)
        for (p, (nx, ny), s), d in zip(fr, depth):
            if d > 0.9 and nf(*p) > 0.2 and groen.patches(p[0], p[1], 9, 5) > 0.45:
                for sd in (-1, 1):
                    off = sd * rng.uniform(0.9, 1.3)
                    groen.place("riet", coll, (p[0] + nx * off, p[1] + ny * off, WL), rng.uniform(0, 6.3), rng)
    if getattr(a, "tiles", ""):
        import polder_export as pe
        fc = (f0["O"][0] - f0["Y"][0] * 50, f0["O"][1] - f0["Y"][1] * 50)      # the boer farm's yard
        # auto: the boer farm's yard cell, the boer camera's foreground (12 m ahead of it: the camera stands on a cell
        # edge, 06-12) and the dijkweg camera's cell
        (cx_, cy_, _), (tx_, ty_, _) = V["boer"][0], V["boer"][1]
        d_ = math.hypot(tx_ - cx_, ty_ - cy_)
        fg = (cx_ + (tx_ - cx_) * 12.0 / d_, cy_ + (ty_ - cy_) * 12.0 / d_)
        keys = list(dict.fromkeys([pe.key_of(*fc), pe.key_of(*fg), pe.key_of(*V["dijkweg"][0][:2])]))
        if a.tiles.startswith(("sector:", "plan")):     # the whole polder (Rafi 06-12): tiles per sector
            plan = tile_plan(w, roads, farms, pe)
            (pe.OUT / "plan.json").write_text(json.dumps(plan, indent=0), encoding="utf-8")
            print(f"[polder_full] tile plan: { {k: len(v) for k, v in plan.items()} }", flush=True)
            want = a.tiles.partition(":")[2].split("+")       # sector:west, sector:west+zuid, sector:west/2 (first 2)
            pe.GRASS = False                              # sector tiles: grass from runtime PCG (polder_pcg.py)
            keys = [k for sec in want if sec for k in plan[sec.split("/")[0]][:int(sec.split("/")[1]) if "/" in sec else None]]
        elif a.tiles != "auto":
            keys = a.tiles.split(",")
            pe.GRASS = not os.environ.get("LAB_NO_GRASS")
        print(f"[polder_full] export tiles {keys}", flush=True)
        pe.ROADS = [np.array(r["line"])[:, :2] for r in roads]            # pasture blades only near these
        pe.run(keys, coll, farms, V)
        return
    rx, ry = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    (out_dir / "views.json").write_text(json.dumps({k: v for k, v in V.items()}, indent=1), encoding="utf-8")
    for v in a.views.split(","):
        if v not in V:
            print(f"[polder_full] no view {v}", flush=True)
            continue
        loc, tgt, f = V[v]
        for o in coll.objects:
            if o.name.startswith("PF_stad_"):
                o.hide_render = loc[2] < 50.0            # stand-in massing only for the aerial views
        st.camera(sc, v, loc, tgt, f).data.clip_end = 30000.0
        st.render(sc, v, out_dir, np.random.default_rng(7), a.look, dict(view=v))
