"""The nine places where a road leaves the city (27-12, "zit gat tussen"): the polder tiles leave a 1 m deep pit around the start of
every road and the asphalt you see there has no floor. Per exit one mesh: a grass deck over the pit, a ramp of asphalt from the city
street (z 0.02) up to the polder road (0.3, motorway 0.5) and its verges. Points measured with tools/unreal/wereld_uitvalswegen.py.

  blender -b --factory-startup -P tools/city/uitritten.py      -> unreal/export/uitritten/uitrit_<k>.fbx + uitritten.json
Then tools/unreal/wereld_uitritten.py.
"""
import json
import math
import pathlib
import sys

import bmesh
import bpy
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "district"), str(ROOT / "tools" / "street")]
import export_ue  # noqa: E402
import snelweg  # noqa: E402
from plein import bs  # noqa: E402

# key: end of the city asphalt, start of the polder asphalt, width there and here, height, verge, white lines, pit
EXITS = {
    "n201": ((-1052.4, -152.2), (-1107.5, -155.0), 12.0, 6.5, 0.3, 3.5, True, True),
    "snelweg": ((914.0, -949.1), (978.1, -1003.6), 22.0, 22.0, 0.5, 6.0, True, True),
    "dijkweg": ((601.7, -1028.6), (613.2, -1101.4), 12.0, 6.5, 0.3, 3.5, True, True),
    "zeedijk": ((-949.2, 1002.3), (-1001.0, 1029.0), 8.0, 4.6, 0.3, 3.0, False, True),
    "kustweg": ((949.4, 1002.4), (1001.0, 1029.0), 8.0, 4.6, 0.3, 3.0, False, True),
    "amstelweg": ((1037.4, -60.0), (1109.1, -60.0), 8.0, 4.6, 0.3, 3.0, False, True),
    "parklaan": ((-560.0, -1014.8), (-560.0, -1106.5), 8.0, 4.6, 0.3, 3.0, False, True),
    "nieuw1": ((-1250.0, -246.0), (-1250.0, -197.3), 12.0, 6.5, 0.3, 3.5, True, False),
    "nieuw2": ((-1550.0, -437.0), (-1550.0, -304.2), 12.0, 6.5, 0.3, 3.5, True, False),
}
IN, OVER, RISE = 4.0, 0.6, 22.0         # m: over the city asphalt, over the polder road, length of the slope
FAR = {"snelweg": 10.0}                 # instead of OVER: the motorway crosses the seam at 40 degrees, its left lanes miss a corner


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def stations(k):
    a, b, wa, wb, z, *_ = EXITS[k]
    n = math.dist(a, b)
    ss = [-IN, 0.0, 2.0] + [2.0 + (n - RISE - 2.0) * i / 6 for i in range(1, 7)] + [n - RISE + RISE * i / 14 for i in range(1, 15)] + [n + FAR.get(k, OVER)]
    out = []
    for s in ss:
        up = smooth((s - (n - RISE)) / RISE)
        low = 0.024 + 0.041 * smooth((s + IN) / (IN + 2.0))       # over the city asphalt (0.02) and the loose strip (0.04)
        out.append((s, wa + (wb - wa) * up, low + (z + 0.004 - low) * up))
    return out


def point(k, s, off, z):
    a, b = EXITS[k][:2]
    n = math.dist(a, b)
    u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    return a[0] + u[0] * s - u[1] * off, a[1] + u[1] * s + u[0] * off, z


def loft(k, name, rows, mat, coll):
    """rows = [(s, [(offset, z)])], every row as long."""
    bm = bmesh.new()
    vs = [[bm.verts.new(point(k, s, o, z)) for o, z in pr] for s, pr in rows]
    for r0, r1 in zip(vs, vs[1:]):
        for j in range(len(r0) - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < -1e-3:
            f.normal_flip()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat, coll)


def build(k, m, coll):
    a, b, _, wb, z, verge, lines, pit = EXITS[k]
    st, n = stations(k), math.dist(a, b)
    out = [loft(k, "weg", [(s, [(-w / 2, h), (w / 2, h)]) for s, w, h in st], m["P_asfalt"], coll)]
    for sd in (-1, 1):
        out.append(loft(k, "berm", [(s, [(sd * w / 2, h), (sd * (w / 2 + 0.5), h - 0.03), (sd * (w / 2 + verge), -0.06)]) for s, w, h in st if s >= 2.0],
                        m["P_berm"], coll))
        if lines and k != "snelweg":
            out.append(loft(k, "lijn", [(s, [(sd * (w / 2 - 0.3) - 0.06, h + 0.005), (sd * (w / 2 - 0.3) + 0.06, h + 0.005)]) for s, w, h in st
                                        if s >= 2.0], m["PF_lijn"], coll))
    if pit:
        half = wb / 2 + verge + 18.0
        out.append(loft(k, "dek", [(s, [(-half, -0.03), (half, -0.03)]) for s in (n - 32.0, n - 8.0, n + 0.5)] + [(n + 2.0, [(-half, -1.3), (half, -1.3)])],
                        m["P_berm"], coll))
    return out


def motorway(m, coll):
    """30-12: the ramp of the motorway (cell 9_-10) had no lane lines and no guard rail, and a brick strip of 30 cm showed round the old
    pavement at (902,-933). Lines and rails go on from city tile 8_-10 and shift to where the 06-12 polder tiles have theirs; the side rails
    end where the polder starts (it has none there). A deck of the polder's asphalt covers the city part up to x = 900."""
    line = snelweg.snelweg_line()
    path = snelweg.Path(line)
    s0, s1, n = 72.5, 188.0, math.dist(*EXITS["snelweg"][:2])      # end of the city's lines; the ramp lies up to 188 over the polder road
    ends = 175.6                                                     # start of the polder's own centre rail and lane line
    dash = (ends - 76.0) / 8                                         # city dashes every 12 m from 28.0, polder from 175.6
    out = snelweg.markings(path, s0, s1, 0.0, m, coll, dashes=(dash, 76.0))
    for nm, off, face, e, ramp in (("rechts", -snelweg.RAIL, 1, s1, True), ("links", snelweg.RAIL, -1, s1, True), ("mid_n", 0.06, 1, ends, False), ("mid_z", -0.06, -1, ends, False)):
        out += [o for o in snelweg.guardrail(f"SW_{nm}", path, s0, e, 0.0, off, face, m, coll, ramp=(False, ramp)) if "reflector" not in o.name]
    (ax, ay), (bx, by) = EXITS["snelweg"][:2]
    st = stations("snelweg")
    for o in out:
        shift = o.name.startswith(("SW_lijn", "SW_streep"))
        if shift:                                 # pieces of 1 m: a longer one dives under the crest of the ramp
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 1], cuts=3)
            bm.to_mesh(o.data)
            bm.free()
        for v in o.data.vertices:
            x, y = v.co.x, v.co.y
            (px, py), nn, s = min(path.fr, key=lambda f: (f[0][0] - x) ** 2 + (f[0][1] - y) ** 2)[:3]
            if shift:
                off = (x - px) * nn[0] + (y - py) * nn[1]
                new = np.interp(abs(off), (0, 1.275, 4.85, 8.6, 11), (0, 0.9, 5.8, 10.7, 11)) * math.copysign(1, off)
                d = (new - off) * smooth((s - s0) / (ends - s0))
                v.co.x, v.co.y = x + nn[0] * d, y + nn[1] * d
            r = ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / n
            v.co.z += np.interp(r, [q[0] for q in st], [q[2] for q in st]) + 0.003 * shift
    deck = loft("snelweg", "stadsdek", [(q, [(-11.0, 0.024), (11.0, 0.024)]) for q in (-34.0, -IN)], m["P_asfalt"], coll)
    bm = bmesh.new()
    bm.from_mesh(deck.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(900, 0, 0), plane_no=(-1, 0, 0), clear_outer=True)
    bm.to_mesh(deck.data)
    bm.free()
    return out + [deck]


def main():
    for k in EXITS:                                       # self-check: no kink a car feels, meets both roads
        st = stations(k)
        assert all(q[0] > p[0] for p, q in zip(st, st[1:])), k
        assert all(abs(q[2] - p[2]) / (q[0] - p[0]) < 0.045 for p, q in zip(st, st[1:])), k
        assert abs(st[0][2] - 0.024) < 1e-6 and abs(st[-1][2] - EXITS[k][4] - 0.004) < 1e-6, k
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.data.collections.new("Uitritten")
    bpy.context.scene.collection.children.link(coll)
    m = {n: bpy.data.materials.new(n) for n in ("P_asfalt", "P_berm", "PF_lijn")}
    m |= {k: bpy.data.materials.new(n) for k, n in (("lijn", "SW_lijn"), ("rail", "SW_rail"), ("paal", "SW_paal"), ("refl", "SW_reflector"))}
    out = ROOT / "unreal" / "export" / "uitritten"
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({f"uitrit_{k}": build(k, m, coll) + (motorway(m, coll) if k == "snelweg" else []) for k in EXITS})
    tris = {g: export_ue.export_group(g, items, out, {n.name: n.name for n in m.values()}) for g, items in real.items()}
    (out / "uitritten.json").write_text(json.dumps(tris, indent=1), encoding="utf-8")
    print("[uitritten]", tris, flush=True)


main()
