"""Stadsaudit 09-12: Snelweg A as a real Dutch motorway along its plan line (stadsplan_v2 kind "snelweg"), for every
place that builds it: the polder export (polder_full.build_roads) and the city tile at the knooppunt (build_tile).

dress(line, z, coll) adds, on the 22 m paved road that the caller sweeps (cross-section from the centre line, per side):
  median 0 .. 1.2 m with a double-sided steel guardrail, inner edge line 0.15 m solid, lane 1 3.5 m, lane line 0.15 m
  3 m dash / 9 m gap, lane 2 3.5 m, hard-shoulder line 0.20 m solid, vluchtstrook to 11.0 m;
  verge guardrails at 11.25 m both sides: galvanised W-beam (310 mm, two waves) on C/sigma posts every 2 m with spacer
  blocks, reflectors every 50 m, ramped ends sloping into the ground;
  green hectometre plates every 100 m on both verges (km KM0 at the knooppunt, rising outward);
  an ANWB sign portal over both carriageways, a matrix-sign portal (rijstrooksignalering) near the knooppunt, a roadside
  distance board and the round 100 sign with its '6-19 h' plate.
Right-hand traffic: the outbound carriageway (away from the city, increasing s) is right of the line direction (-n).
Textures: tools/district/snelweg_tex.py -> assets/decals/snelweg/.
"""
import bisect
import math
import pathlib
import sys

import bpy  # noqa: I001
import bmesh

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import ring_models as rm  # noqa: E402  (also puts tools/facade, room, ... on sys.path)
from ring_models import bs, _curve  # noqa: E402

KM0 = 31.0
RAIL = 11.25            # verge guardrail beam face, from the centre line
START = 28.0            # the dressing starts this far from the knooppunt (the ring's own asphalt lies before it)
# W-beam: (depth toward traffic, height) from the beam's back plane, 310 mm high
W = [(0.0, 0.0)] + [(0.008 + 0.0375 * (1 - math.cos(4 * math.pi * h / 0.31)), h)
                    for h in [0.31 * k / 28 for k in range(29)]] + [(0.0, 0.31)]
def _thick(line, t):
    """A closed outline around an open polyline [(a, b)], wall thickness t (sheet-steel sections)."""
    nn = []
    for i in range(len(line)):
        p0, p1 = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy)
        nn.append((-dy / L * t / 2, dx / L * t / 2))
    return [(a + n[0], b + n[1]) for (a, b), n in zip(line, nn)] +         [(a - n[0], b - n[1]) for (a, b), n in reversed(list(zip(line, nn)))]


# Sigma post 100 x 115 mm, 5 mm sheet (a across the road, b away from the traffic): the web faces the traffic with a
# V-fold up the middle, flanges run back, lips turn in
SIGMA = _thick([(-0.028, 0.115), (-0.05, 0.115), (-0.05, 0.0), (-0.016, 0.0), (0.0, 0.022), (0.016, 0.0), (0.05, 0.0),
                (0.05, 0.115), (0.028, 0.115)], 0.005)
BEAM_Z = 0.44           # beam bottom above the road


def M():
    mat = rm.mat
    return dict(
        rail=mat("SW_rail", lambda n: bs.simple(n, (0.56, 0.57, 0.56), 0.48, metallic=1.0, noise=0.35, scale=1.2)),
        paal=mat("SW_paal", lambda n: bs.simple(n, (0.52, 0.53, 0.52), 0.45, metallic=1.0, noise=0.35, scale=4.0)),
        staal=mat("SW_staal", lambda n: bs.simple(n, (0.58, 0.59, 0.58), 0.40, metallic=1.0, noise=0.25, scale=3.0)),
        beton=mat("SW_beton", lambda n: bs.lib("beton", n, color=(0.62, 0.61, 0.58), dirt=0.6)),
        lijn=mat("SW_lijn", lambda n: bs.simple(n, (0.82, 0.82, 0.78), 0.55, noise=0.35, scale=20.0)),
        refl=mat("SW_reflector", lambda n: bs.simple(n, (0.95, 0.95, 0.92), 0.15)),
        kast=mat("SW_kast", lambda n: bs.simple(n, (0.05, 0.05, 0.055), 0.5, noise=0.1, scale=5.0)),
        bordrug=mat("SW_bordrug", lambda n: bs.simple(n, (0.62, 0.63, 0.62), 0.5, metallic=0.8, noise=0.2, scale=3.0)),
    )


# ---------------------------------------------------------------------------- frames along the line
class Path:
    def __init__(self, line, step=2.0):
        import polder_full as pf      # its resample/frames: the same miter frames the polder sweeps use
        self.fr = pf.frames(pf.resample(line, step))
        self.s = [f[2] for f in self.fr]
        self.L = self.s[-1]

    def at(self, s):
        """(x, y), left normal n, unit tangent t at arclength s."""
        s = min(max(s, 0.0), self.L)
        i = max(1, min(len(self.s) - 1, bisect.bisect_left(self.s, s)))
        (p0, n0, s0), (p1, n1, s1) = self.fr[i - 1], self.fr[i]
        u = (s - s0) / max(s1 - s0, 1e-9)
        p = (p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u)
        L = math.dist(p0, p1)
        t = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
        return p, (-t[1], t[0]), t

    def stations(self, s0, s1, step):
        n = max(1, math.ceil((s1 - s0) / step))
        return [s0 + (s1 - s0) * k / n for k in range(n + 1)]


def P(path, s, off, z):
    p, n, _ = path.at(s)
    return (p[0] + n[0] * off, p[1] + n[1] * off, z)


def sweep(name, path, s0, s1, prof, mat_, coll, step=2.0, closed=False, smooth=False):
    """prof(s) -> [(offset, z)], same length at every station; quads between stations (closed: loop the profile)."""
    bm = bmesh.new()
    rows = [[bm.verts.new(P(path, s, o, z)) for o, z in prof(s)] for s in path.stations(s0, s1, step)]
    for r0, r1 in zip(rows, rows[1:]):
        n = len(r0)
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            bm.faces.new((r0[j], r1[j], r1[k], r0[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]) if closed else None
    bm.normal_update()
    if not closed:
        for f in bm.faces:
            if f.normal.z < -1e-3:
                f.normal_flip()
    bs.uv_world(bm)
    o = bs.mesh_obj(name, bm, mat_, coll)
    if smooth:
        o.data.shade_smooth()
    return o


def prism(bm, poly, origin, ax_a, ax_b, z0, z1):
    """A vertical prism with cross-section poly [(a, b)] in the plane spanned by ax_a, ax_b (unit 2D vectors)."""
    def v(a, b, z):
        return bm.verts.new((origin[0] + ax_a[0] * a + ax_b[0] * b, origin[1] + ax_a[1] * a + ax_b[1] * b, z))
    lo = [v(a, b, z0) for a, b in poly]
    hi = [v(a, b, z1) for a, b in poly]
    n = len(poly)
    fs = [bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i])) for i in range(n)]
    fs += [bm.faces.new(lo[::-1]), bm.faces.new(hi)]
    bmesh.ops.recalc_face_normals(bm, faces=fs)


def box(bm, c, ax_a, ax_b, da, db, z0, z1):
    prism(bm, [(-da, -db), (da, -db), (da, db), (-da, db)], c, ax_a, ax_b, z0, z1)


def card(name, corners, png, coll, emit=0.0, rough=0.35):
    """An image quad; corners bottom-left, bottom-right, top-right, top-left as seen by the viewer."""
    def make(n):
        m = bs.image_material(n, f"snelweg/{png}", rough, extend=True)
        nt = m.node_tree
        tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
        b = nt.nodes["Principled BSDF"]
        nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
        if emit:
            nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit
        return m
    m = rm.mat("SW_" + pathlib.Path(png).stem, make)
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(c) for c in corners])
    uvl = bm.loops.layers.uv.new("UVMap")
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uvl].uv = uv
    return bs.mesh_obj(name, bm, m, coll)


def facing_card(name, path, s, off, zc, w, h, side, png, coll, lift=0.0, emit=0.0, back=True):
    """A sign facing the traffic of carriageway `side` (-1 outbound, +1 inbound): its normal is side * t.
    back: a plain aluminium plate 6 mm behind it (a single quad would show the print mirrored from behind)."""
    p, n, t = path.at(s)
    N = (side * t[0], side * t[1])
    r = (-N[1], N[0])                      # the viewer's right: forward (-N) x up
    c = (p[0] + n[0] * off + N[0] * lift, p[1] + n[1] * off + N[1] * lift)
    q = [(c[0] - r[0] * w / 2, c[1] - r[1] * w / 2), (c[0] + r[0] * w / 2, c[1] + r[1] * w / 2)]
    corners = [(*q[0], zc - h / 2), (*q[1], zc - h / 2), (*q[1], zc + h / 2), (*q[0], zc + h / 2)]
    if back:
        bm = bmesh.new()
        box(bm, (c[0] - N[0] * 0.004, c[1] - N[1] * 0.004), r, N, w / 2, 0.003, zc - h / 2, zc + h / 2)
        bs.uv_world(bm)
        bs.mesh_obj(name + "_rug", bm, M()["bordrug"], coll)
    return card(name, corners, png, coll, emit=emit)


# ---------------------------------------------------------------------------- parts
def markings(path, s0, s1, z, m, coll, dashes=(12.0, None)):
    """dashes: the lane line's period and its first dash (default s0)."""
    out = []
    zl = z + 0.004
    for side in (-1, 1):
        for o, w in ((1.275, 0.15), (8.6, 0.20)):
            c = side * o
            out.append(sweep(f"SW_lijn{c:+.1f}", path, s0, s1, lambda s, c=c, w=w: [(c - w / 2, zl), (c + w / 2, zl)],
                             m["lijn"], coll, step=4.0))
        bm = bmesh.new()                       # lane line: 3 m dash, 9 m gap
        c, s = side * 4.85, s0 if dashes[1] is None else dashes[1]
        while s + 3.0 < s1:
            vs = [P(path, s, c - 0.075, zl), P(path, s + 3.0, c - 0.075, zl), P(path, s + 3.0, c + 0.075, zl),
                  P(path, s, c + 0.075, zl)]
            f = bm.faces.new([bm.verts.new(v) for v in vs])
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
            s += dashes[0]
        bs.uv_world(bm)
        out.append(bs.mesh_obj(f"SW_streep{side:+d}", bm, m["lijn"], coll))
    return out


def guardrail(name, path, s0, s1, z, off, face, m, coll, ramp=(True, True)):
    """W-beam whose bulges face `face` (+1 = toward +n) with its back plane at `off`; posts, spacers, reflectors.
    ramp: the beam slopes into the ground over the first / last 12 m (aflopend einde)."""
    out = []

    def dz(s):
        d = 0.0
        if ramp[0] and s < s0 + 12.0:
            d = (s0 + 12.0 - s) / 12.0
        if ramp[1] and s > s1 - 12.0:
            d = max(d, (s - (s1 - 12.0)) / 12.0)
        return -d * (BEAM_Z + 0.31 + 0.05)

    def prof(s):
        zb = z + BEAM_Z + dz(s)
        front = [(off + face * d, zb + h) for d, h in W]
        back = [(off + face * (d - 0.004), zb + h) for d, h in reversed(W)]
        return front + back
    out.append(sweep(f"{name}_ligger", path, s0, s1, prof, m["rail"], coll, step=1.0, closed=True, smooth=True))
    bm, br = bmesh.new(), bmesh.new()
    s = s0 + 1.0
    k = 0
    while s < s1 - 1.0:
        p, n, t = path.at(s)
        zb = z + BEAM_Z + dz(s)
        if zb + 0.31 > z + 0.15:                   # posts only where the beam is above the verge
            b_ax = (n[0] * -face, n[1] * -face)    # away from the traffic
            post = (p[0] + n[0] * (off - face * 0.155), p[1] + n[1] * (off - face * 0.155))
            # C (sigma-like) post 100 x 120 mm, 5 mm wall, open away from the road
            prism(bm, SIGMA, post, t, b_ax, z - 0.4, min(zb + 0.26, z + 0.72))
            spacer = (p[0] + n[0] * (off - face * 0.05), p[1] + n[1] * (off - face * 0.05))
            box(bm, spacer, t, b_ax, 0.04, 0.045, zb + 0.06, zb + 0.25)
            if k % 25 == 0:                          # reflector on the bolt every 50 m
                rp = (p[0] + n[0] * (off + face * 0.03), p[1] + n[1] * (off + face * 0.03))
                box(br, rp, t, b_ax, 0.05, 0.008, zb + 0.12, zb + 0.19)
        s += 2.0
        k += 1
    bs.uv_world(bm)
    out.append(bs.mesh_obj(f"{name}_palen", bm, m["paal"], coll))
    if br.verts:
        out.append(bs.mesh_obj(f"{name}_reflectoren", br, m["refl"], coll))
    else:
        br.free()
    return out


def hectometre(path, s0, s1, z, m, coll):
    out = []
    bm = bmesh.new()
    h0 = math.ceil(s0 / 100.0)
    for h in range(h0, int(s1 // 100) + 1):
        s = h * 100.0
        km = KM0 + s / 1000.0
        png = f"hm_{int(km)}_{int(round((km % 1) * 10)) % 10}.png"
        for side in (-1, 1):
            p, n, t = path.at(s)
            off = side * 12.4
            c = (p[0] + n[0] * off, p[1] + n[1] * off)
            box(bm, c, t, n, 0.04, 0.04, z - 0.3, z + 0.85)
            out.append(facing_card(f"SW_hm{h}{side:+d}", path, s, off, z + 0.95, 0.16, 0.25, side, png, coll,
                                   lift=0.045))
    bs.uv_world(bm)
    out.append(bs.mesh_obj("SW_hmpalen", bm, m["paal"], coll))
    return out


def truss(name, a, b, z0, h, w, m, coll):
    """A box truss from a to b (2D points) between z0 and z0 + h, width w: four chords, zig-zag diagonals."""
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (-t[1], t[0])
    def p(u, v, z):
        return (a[0] + t[0] * u + n[0] * v, a[1] + t[1] * u + n[1] * v, z)
    sp = [[(*p(0, v, z0 + zz)[:2], z0 + zz, 0.07), (*p(L, v, z0 + zz)[:2], z0 + zz, 0.07)]
          for v in (-w / 2, w / 2) for zz in (0.0, h)]
    k, u = 0, 0.0
    while u < L - 0.01:
        u1 = min(L, u + h)
        for v in (-w / 2, w / 2):                 # side diagonals
            za, zb_ = (z0, z0 + h) if k % 2 == 0 else (z0 + h, z0)
            sp.append([(*p(u, v, 0)[:2], za, 0.035), (*p(u1, v, 0)[:2], zb_, 0.035)])
        for zz in (0.0, h):                       # top and bottom diagonals
            sp.append([(*p(u, -w / 2, 0)[:2], z0 + zz, 0.03), (*p(u1, w / 2, 0)[:2], z0 + zz, 0.03)])
        for v in (-w / 2, w / 2):
            sp.append([(*p(u, v, 0)[:2], z0, 0.035), (*p(u, v, 0)[:2], z0 + h, 0.035)])   # verticals
        u, k = u1, k + 1
    return _curve(name, sp, m["staal"], coll, bevel=1.0, res=1)


def portal(name, path, s, z, m, coll, signs=(), msi=()):
    """Gantry over both carriageways: on each verge two tube columns with cross bracing on a concrete footing, a box
    truss 1.4 x 1.4 m with its bottom 7.0 m above the road; signs (png, offset, side, w, h) hang in front of it,
    msi (png, offset, side) are black LED housings under it."""
    out = []
    p, n, t = path.at(s)
    zt = z + 7.0
    legs = []
    for side in (-1, 1):
        off = side * 13.4
        for dv in (-0.7, 0.7):
            c = (p[0] + n[0] * off + t[0] * dv, p[1] + n[1] * off + t[1] * dv)
            legs.append([(*c, z - 0.2, 0.17), (*c, zt + 1.4, 0.17)])
            out.append(bs.lathe(f"{name}_kap{side}{dv}", [(0, 0), (0.2, 0), (0.2, 0.02), (0, 0.03)], m["staal"],
                                (*c, zt + 1.4), segs=16, coll=coll))
        c0 = (p[0] + n[0] * off, p[1] + n[1] * off)
        for k in range(4):                         # bracing between the two tubes
            za, zb_ = z + 0.8 + k * 1.9, z + 0.8 + (k + 1) * 1.9
            sg = 1 if k % 2 else -1
            legs.append([(c0[0] + t[0] * 0.7 * sg, c0[1] + t[1] * 0.7 * sg, za, 0.05),
                         (c0[0] - t[0] * 0.7 * sg, c0[1] - t[1] * 0.7 * sg, min(zb_, zt), 0.05)])
        bm = bmesh.new()
        box(bm, c0, t, n, 1.3, 0.7, z - 0.4, z + 0.25)
        bs.uv_world(bm)
        out.append(bs.mesh_obj(f"{name}_voet{side}", bm, m["beton"], coll))
    out.append(_curve(f"{name}_poten", legs, m["staal"], coll, bevel=1.0, res=3))
    a = P(path, s, -13.4, 0)[:2]
    b = P(path, s, 13.4, 0)[:2]
    out.append(truss(f"{name}_vakwerk", a, b, zt, 1.4, 1.4, m, coll))
    for k, (png, off, side, w, h) in enumerate(signs):
        out.append(facing_card(f"{name}_bord{k}", path, s, off, zt + 0.7, w, h, side, png, coll, lift=0.78, emit=0.08,
                               back=False))
        bm = bmesh.new()                           # aluminium back: plate, a folded rim, two Z-rails to the truss
        c = P(path, s, off, 0)[:2]
        cc = (c[0] + side * t[0] * 0.772, c[1] + side * t[1] * 0.772)
        zc = zt + 0.7
        box(bm, cc, n, t, w / 2, 0.004, zc - h / 2, zc + h / 2)
        rim = (c[0] + side * t[0] * 0.75, c[1] + side * t[1] * 0.75)
        for dz in (-h / 2 + 0.02, h / 2 - 0.02):
            box(bm, rim, n, t, w / 2, 0.022, zc + dz - 0.02, zc + dz + 0.02)
        for dv in (-w / 2 + 0.02, w / 2 - 0.02):
            rv = (rim[0] + n[0] * dv, rim[1] + n[1] * dv)
            box(bm, rv, n, t, 0.02, 0.022, zc - h / 2, zc + h / 2)
        for dv in (-w * 0.28, w * 0.28):              # Z-rails up to the truss chords
            rv = (c[0] + n[0] * dv + side * t[0] * 0.73, c[1] + n[1] * dv + side * t[1] * 0.73)
            box(bm, rv, n, t, 0.04, 0.04, zc - h / 2 - 0.05, zt + 1.45)
        bs.uv_world(bm)
        out.append(bs.mesh_obj(f"{name}_bordrug{k}", bm, m["bordrug"], coll))
    for k, (png, off, side) in enumerate(msi):
        bm = bmesh.new()
        c = P(path, s, off, 0)[:2]
        box(bm, c, n, t, 0.7, 0.3, zt - 1.45, zt - 0.05)
        box(bm, c, n, t, 0.06, 0.06, zt - 0.05, zt + 0.02)
        bs.uv_world(bm)
        out.append(bs.mesh_obj(f"{name}_kast{k}", bm, m["kast"], coll))
        out.append(facing_card(f"{name}_msi{k}", path, s, off, zt - 0.75, 1.2, 1.2, side, png, coll, lift=0.305,
                               emit=6.0, back=False))
    return out


def roadside(name, path, s, z, side, off, panels, m, coll, posts=2, height=2.2):
    """Signs on galvanised posts in the verge: panels [(png, w, h, dz)] stacked from the top, facing `side`."""
    out = []
    p, n, t = path.at(s)
    w = max(pp[1] for pp in panels)
    top = z + height + sum(pp[2] + pp[3] for pp in panels)
    zc = top
    for k, (png, pw, ph, gap) in enumerate(panels):
        zc -= ph / 2
        out.append(facing_card(f"{name}_{k}", path, s, off, zc, pw, ph, side, png, coll, lift=0.06))
        zc -= ph / 2 + gap
    bm = bmesh.new()
    for j in range(posts):
        v = (j - (posts - 1) / 2) * w * 0.6
        c = (p[0] + n[0] * (off + v), p[1] + n[1] * (off + v))
        prism(bm, [(0.045 * math.cos(a * math.pi / 6), 0.045 * math.sin(a * math.pi / 6)) for a in range(12)],
              c, t, n, z - 0.5, top - 0.05)
    bs.uv_world(bm)
    out.append(bs.mesh_obj(f"{name}_palen", bm, m["paal"], coll))
    return out


# ---------------------------------------------------------------------------- the whole dressing
def dress(line, z, coll, s_range=None, m=None, start=START):
    """Everything above on the stretch s_range (default: from START to the end of the line); fixed objects (portals,
    boards) only where they fall inside it, so tiles that each build their own stretch never double them.
    start=0: the line itself goes on from a city tile, so no gap and no ramped rail there."""
    m = m or M()
    path = Path(line)
    s0, s1 = s_range or (start, path.L)
    s0, s1 = max(s0, start), min(s1, path.L)
    if s1 - s0 < 2.0:
        return []
    out = markings(path, s0, s1, z, m, coll)
    ends = (0 < start and s0 <= start + 1e-6, s1 >= path.L - 1e-6)     # ramped ends only at the real ends of the road
    out += guardrail("SW_vr_rechts", path, s0, s1, z, -RAIL, 1, m, coll, ramp=ends)
    out += guardrail("SW_vr_links", path, s0, s1, z, RAIL, -1, m, coll, ramp=ends)
    out += guardrail("SW_vr_mid_n", path, s0, s1, z, 0.06, 1, m, coll, ramp=ends)
    out += guardrail("SW_vr_mid_z", path, s0, s1, z, -0.06, -1, m, coll, ramp=ends)
    out += hectometre(path, s0, s1, z, m, coll)
    fixed = [
        (140.0, lambda s: portal("SW_msi", path, s, z, m, coll,
                                 msi=[("msi_80.png", 3.1, 1), ("msi_80.png", 6.75, 1)])),
        (330.0, lambda s: portal("SW_anwb", path, s, z, m, coll,
                                 signs=[("portaal_ring.png", 3.0, 1, 4.5, 2.25), ("portaal_centrum.png", 8.0, 1, 4.5, 2.25),
                                        ("portaal_uit.png", -5.5, -1, 4.5, 2.25)])),
        (260.0, lambda s: roadside("SW_afstand", path, s, z, -1, -14.6, [("afstand.png", 3.2, 1.6, 0.0)], m, coll)),
        (420.0, lambda s: roadside("SW_100uit", path, s, z, -1, -13.4,
                                   [("bord_100.png", 0.9, 0.9, 0.05), ("bord_6_19.png", 0.9, 0.34, 0.0)], m, coll,
                                   posts=1)),
        (470.0, lambda s: roadside("SW_100in", path, s, z, 1, 13.4,
                                   [("bord_100.png", 0.9, 0.9, 0.05), ("bord_6_19.png", 0.9, 0.34, 0.0)], m, coll,
                                   posts=1)),
    ]
    for s, f in fixed:
        if s0 <= s < s1:
            out += f(s)
    return out


def snelweg_line():
    import json
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    return next(r["line"] for r in plan["roads"] if r["kind"] == "snelweg")


def tile_range(line, bounds):
    """The arclength range of the line whose 2 m pieces have their midpoint inside bounds [x0, y0, x1, y1], or None."""
    path = Path(line)
    x0, y0, x1, y1 = bounds
    inside = []
    for a, b in zip(path.fr, path.fr[1:]):
        mx, my = (a[0][0] + b[0][0]) / 2, (a[0][1] + b[0][1]) / 2
        if x0 <= mx < x1 and y0 <= my < y1:
            inside.append((a[2], b[2]))
    return (inside[0][0], inside[-1][1]) if inside else None
