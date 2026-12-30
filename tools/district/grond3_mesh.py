"""The ground of one stad2 tile as meshes, from assets/street/stad2/grond3.json (tools/city/grond3.py, which says what and why).

build(cell, coll) -> objects G3_*: surfaces laid along the street, kerbstones and exit blocks as separate stones with open joints,
gutter courses, edging and flush bands. Heights as the old ground, so houses, props and cars keep standing right:
brick 0, asphalt 0.02, grass 0.03, pavement 0.12 (0.08 on a raised exit).
"""
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("room", "materials", "street"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import build_shed as bs  # noqa: E402

BRICK, ASPH, GRASS, WALK, EXIT, ZEBRA = 0.0, 0.02, 0.03, 0.12, 0.08, 0.035
OLD = ("Land", "Sidewalks", "Grass", "Asphalt", "Strook")


def materials(moss=False):
    import build_real_street as brs
    tiles = bs.lib("stoeptegels", "Real_tiles", dirt=0.45, wear=0.3)
    if moss:
        tiles.node_tree.nodes["knob_moss"].outputs[0].default_value = 1.0
        tiles.name = "Real_tiles_mos"
    return dict(tiles=tiles, brick=brs.roughen_street(bs.lib("klinkers_oud", "Real_klinkers", dirt=0.75, wear=0.55)),
                asphalt=bs.lib("asfalt", "Real_asphalt", dirt=0.5, wear=0.4), grass=bs.lib("gras", "Real_grass", dirt=0.2),
                kerb=bs.lib("beton", "G3_trottoirband", dirt=0.55, wear=0.5), block=bs.lib("beton", "G3_inritblok", dirt=0.45, wear=0.5),
                red=bs.lib("asfalt", "G3_fietsrood", dirt=0.4, wear=0.3, color=(1.0, 0.36, 0.27)),      # red asphalt of the cycle lane
                paint=bs.simple("G3_wegverf", (0.70, 0.70, 0.67), 0.6, noise=0.3, scale=20.0))


def seg_d(p, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / (vx * vx + vy * vy or 1.0)))
    return math.hypot(p[0] - a[0] - t * vx, p[1] - a[1] - t * vy)


def walk_z(zones, dips=()):
    """Height of the pavement: it dips from 0.12 to the raised exits (0.08) and to a zebra (0.035), over 1.2 m."""
    segs = [(s, EXIT) for z in zones for s in zip(z[0], z[0][1:])] + [(s, ZEBRA) for z in dips for s in zip(z, z[1:])]

    def f(p):
        return min((WALK - (WALK - low) * max(0.0, 1.0 - seg_d(p, *s) / 1.2) for s, low in segs), default=WALK)
    return f


def surface(name, items, z, mat, coll, depth=0.0, scale=1.0, fine=None):
    """Polygons [(rings, angle)] as one mesh, texture along the angle; z a height or a function of (x, y); fine: extra points."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    zf = z if callable(z) else (lambda p: z)
    for rings, ang in items:
        vs, edges = [], []
        for r in rings:
            r = r[:-1] if r[0] == r[-1] else r
            i0 = len(vs)
            for p, q in zip(r, r[1:] + r[:1]):
                n = 1
                if fine and min(fine(p), fine(q), fine(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))) < WALK - 0.001:
                    n = max(1, math.ceil(math.dist(p, q) / 0.4))        # a long edge that passes an exit follows the dip
                vs += [Vector((p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n)) for k in range(n)]
            m = len(vs) - i0
            edges += [(i0 + k, i0 + (k + 1) % m) for k in range(m)]
        co, _, faces, *_ = delaunay_2d_cdt(vs, edges, [], 2 if len(rings) == 1 else 4, 1e-4)
        bv = [bm.verts.new((v.x, v.y, zf(v))) for v in co]
        c, s = math.cos(ang), math.sin(ang)
        for f in faces:
            try:
                bf = bm.faces.new([bv[i] for i in f])
            except ValueError:
                continue
            bf.normal_update()
            if bf.normal.z < 0:
                bf.normal_flip()
            for lp in bf.loops:
                x, y = lp.vert.co.x, lp.vert.co.y
                lp[uvl].uv = ((x * c + y * s) * scale, (-x * s + y * c) * scale)
    if depth:
        for e in [e for e in bm.edges if len(e.link_faces) == 1]:
            a, b = e.verts
            va, vb = bm.verts.new(a.co - Vector((0, 0, depth))), bm.verts.new(b.co - Vector((0, 0, depth)))
            f = bm.faces.new((a, b, vb, va))
            f.normal_update()
            L = (a.co - b.co).length
            for lp, uv in zip(f.loops, ((0, depth), (L, depth), (L, 0), (0, 0))):
                lp[uvl].uv = uv
            # the outside is where the top face is not
            t = next(q for q in e.link_faces if q is not f).calc_center_median()
            if f.normal.dot(Vector((t.x, t.y, a.co.z)) - a.co) > 0:
                f.normal_flip()
    return bs.mesh_obj(name, bm, mat, coll)


def stations(pts, step):
    """Points along a polyline every ~step m (corners kept): [(x, y, nx, ny, s)], n = unit normal to the right."""
    out, s = [], 0.0
    keep = [pts[0]]
    for p in pts[1:]:
        if math.dist(p, keep[-1]) > 0.02:
            keep.append(p)
    if len(keep) < 2:
        return []
    # corners of more than 20 degrees, the ends and where a straight (a leg over 1.5 m) meets a bend are fixed; in between the stones run evenly over the bends
    fix = [0]
    for i in range(1, len(keep) - 1):
        a0 = math.atan2(keep[i][1] - keep[i - 1][1], keep[i][0] - keep[i - 1][0])
        a1 = math.atan2(keep[i + 1][1] - keep[i][1], keep[i + 1][0] - keep[i][0])
        if abs((a1 - a0 + math.pi) % (2 * math.pi) - math.pi) > math.radians(20) or \
                max(math.dist(keep[i], keep[i - 1]), math.dist(keep[i], keep[i + 1])) > 1.5:
            fix.append(i)
    fix.append(len(keep) - 1)
    pos = []
    for i, j in zip(fix, fix[1:]):
        part = keep[i:j + 1]
        cum = [0.0]
        for a, b in zip(part, part[1:]):
            cum.append(cum[-1] + math.dist(a, b))
        bend = math.dist(part[0], part[-1]) < cum[-1] * 0.995
        n = max(1, round(cum[-1] / (min(step, 0.5) if bend else step)))
        for k in range(n + (j == fix[-1])):
            t = cum[-1] * k / n
            m = next((q for q in range(1, len(cum)) if cum[q] >= t - 1e-9), len(cum) - 1)
            u = (t - cum[m - 1]) / ((cum[m] - cum[m - 1]) or 1)
            pos.append((part[m - 1][0] + (part[m][0] - part[m - 1][0]) * u, part[m - 1][1] + (part[m][1] - part[m - 1][1]) * u))
    for i, p in enumerate(pos):
        a, b = pos[max(0, i - 1)], pos[min(len(pos) - 1, i + 1)]
        def unit(p, q):
            d = math.dist(p, q) or 1
            return (q[0] - p[0]) / d, (q[1] - p[1]) / d
        t0, t1 = unit(a, p) if i else unit(p, b), unit(p, b) if i < len(pos) - 1 else unit(a, p)
        nx, ny = t0[1] + t1[1], -(t0[0] + t1[0])
        d = math.hypot(nx, ny) or 1
        k = min(1.6, 1 / max(0.3, (nx * t1[1] - ny * t1[0]) / d))      # mitre
        out.append((p[0], p[1], nx / d * k, ny / d * k, s))
        if i < len(pos) - 1:
            s += math.dist(p, pos[i + 1])
    return out


def stones(name, lines, prof, step, mat, coll, z=None, gap=0.004, seed=1):
    """Separate stones along polylines: prof = [(across to the right, height)] from the road side over the top to the back."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rng = random.Random(seed)
    for pts in lines:
        st = stations(pts, step)
        for a, b in zip(st, st[1:]):
            L = math.dist(a[:2], b[:2])
            if L < 0.03:
                continue
            tx, ty = (b[0] - a[0]) / L * gap / 2, (b[1] - a[1]) / L * gap / 2
            dz, off = rng.uniform(-0.0015, 0.0015), rng.uniform(0, 7)
            ends = []
            for q, sg in ((a, 1), (b, -1)):
                base = z((q[0], q[1])) if z else 0.0
                ends.append([bm.verts.new((q[0] + q[2] * u + sg * tx, q[1] + q[3] * u + sg * ty, base + h + dz)) for u, h in prof])
            run = [0.0]
            for (u0, h0), (u1, h1) in zip(prof, prof[1:]):
                run.append(run[-1] + math.hypot(u1 - u0, h1 - h0))
            for i in range(len(prof) - 1):
                f = bm.faces.new((ends[0][i], ends[1][i], ends[1][i + 1], ends[0][i + 1]))
                for lp, (uu, vv) in zip(f.loops, ((0, run[i]), (L, run[i]), (L, run[i + 1]), (0, run[i + 1]))):
                    lp[uvl].uv = (off + uu, off + vv)
            for e, flip in ((ends[0], False), (ends[1], True)):
                f = bm.faces.new(e if flip else e[::-1])
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co.x, lp.vert.co.z)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bs.mesh_obj(name, bm, mat, coll)


def course(name, items, u0, u1, z, mat, coll, scale=1.0, turn=False):
    """A flat strip along polylines from u0 to u1 (+ = right of the line), the texture running along it."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for pts, h in items:
        st = stations(pts, 2.0)
        for a, b in zip(st, st[1:]):
            c = [(a[0] + a[2] * u0, a[1] + a[3] * u0), (b[0] + b[2] * u0, b[1] + b[3] * u0),
                 (b[0] + b[2] * u1, b[1] + b[3] * u1), (a[0] + a[2] * u1, a[1] + a[3] * u1)]
            try:
                f = bm.faces.new([bm.verts.new((*p, z + h)) for p in c])
            except ValueError:
                continue
            for lp, (s, u) in zip(f.loops, ((a[4], u0), (b[4], u0), (b[4], u1), (a[4], u1))):
                lp[uvl].uv = (u * scale, s * scale) if turn else (s * scale, u * scale)
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
    return bs.mesh_obj(name, bm, mat, coll)


PLATE = {"B1": 0.60, "B6": 0.70, "L2": 0.60, "zone30": (0.53, 0.67)}      # m, small town size (type I)


def plate(kind):
    """Outline of a sign in metres from its middle, with rounded corners."""
    w = PLATE[kind]
    if kind == "B6":
        h = w * 0.866
        pts = [(-w / 2, h / 2), (0.0, -h / 2), (w / 2, h / 2)]
    elif kind == "B1":
        r = w / 2 ** 0.5
        pts = [(0, -r), (r, 0), (0, r), (-r, 0)]
    else:
        x, y = (w if isinstance(w, tuple) else (w, w))
        pts = [(-x / 2, -y / 2), (x / 2, -y / 2), (x / 2, y / 2), (-x / 2, y / 2)]
    out = []
    for i, p in enumerate(pts):
        a, b = Vector(pts[i - 1]) - Vector(p), Vector(pts[(i + 1) % len(pts)]) - Vector(p)
        r = 0.05 if kind == "B6" else 0.03
        p0, p1 = Vector(p) + a.normalized() * r, Vector(p) + b.normalized() * r
        out += [p0 * (1 - t) ** 2 + Vector(p) * 2 * t * (1 - t) + p1 * t * t for t in (0, 0.25, 0.5, 0.75, 1)]
    return out


def signs(items, coll):
    """Posts (76 mm tapering to 48 mm) with their signs, underside 2.20 m above the pavement; [(x, y, face angle, kind)]."""
    import borden_tex
    steel = bs.simple("G3_paal", (0.42, 0.43, 0.44), 0.45, metallic=0.8, noise=0.15, scale=30.0)
    front = bs.image_material("G3_borden", "borden/borden.png", 0.4, extend=True)
    st, fr = bmesh.new(), bmesh.new()
    st.loops.layers.uv.new("UVMap")
    uvl = fr.loops.layers.uv.new("UVMap")
    for x, y, ang, kind in items:
        if kind == "paal":                                            # a steel post of 0.95 m that keeps cars out
            prev = None
            for z, r in ((-0.05, 0.057), (0.90, 0.057), (0.93, 0.05), (0.95, 0.03)):
                ring = [st.verts.new((x + r * math.cos(k * math.pi / 8), y + r * math.sin(k * math.pi / 8), z)) for k in range(16)]
                if prev:
                    for k in range(16):
                        st.faces.new((prev[k], prev[(k + 1) % 16], ring[(k + 1) % 16], ring[k])).smooth = True
                prev = ring
            st.faces.new(prev)
            continue
        N, R = Vector((math.cos(ang), math.sin(ang), 0)), Vector((-math.sin(ang), math.cos(ang), 0))      # out of the sign, the reader's right
        out = plate(kind)
        lo, hi = min(p.y for p in out), max(p.y for p in out)
        mid = Vector((x, y, WALK + 2.20 - lo))
        prev = None
        for z, r in ((-0.05, 0.038), (0.9, 0.038), (1.15, 0.024), (mid.z + hi - 0.03, 0.024), (mid.z + hi, 0.018)):
            ring = [st.verts.new((x + r * math.cos(k * math.pi / 6), y + r * math.sin(k * math.pi / 6), z)) for k in range(12)]
            if prev:
                for k in range(12):
                    st.faces.new((prev[k], prev[(k + 1) % 12], ring[(k + 1) % 12], ring[k])).smooth = True
            prev = ring
        st.faces.new(prev)
        for z in (mid.z + lo * 0.5, mid.z + hi * 0.5):               # clamps round the post
            for bx in ((-0.045, 0.045),):
                c = [Vector((x, y, z)) + R * u + N * v for u, v in ((bx[0], -0.034), (bx[1], -0.034), (bx[1], 0.036), (bx[0], 0.036))]
                a, b = [st.verts.new(q - Vector((0, 0, 0.02))) for q in c], [st.verts.new(q + Vector((0, 0, 0.02))) for q in c]
                for k in range(4):
                    st.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
                st.faces.new(b)
                st.faces.new(a[::-1])
        both = [(1, kind)] + ([(-1, "zone30_einde")] if kind == "zone30" else [])
        for sg, img in both:
            off = 0.040 if sg > 0 else -0.040
            col = borden_tex.CELL[img]
            w = max(p.x for p in out) - min(p.x for p in out)
            h = hi - lo
            if kind == "B6":                                          # its cell is square on the side length, the triangle in the middle
                h = w
            q = [mid + N * (off + sg * 0.004) + R * (sg * p.x) + Vector((0, 0, p.y)) for p in out]
            f = fr.faces.new([fr.verts.new(v) for v in q])
            for lp, p in zip(f.loops, out):
                lp[uvl].uv = ((col + 0.5 + p.x / w * 0.99) / 8, 0.5 + p.y / h * 0.99)
            if f.normal.dot(N) * sg < 0:
                f.normal_flip()
            back = [st.verts.new(v - N * (sg * 0.004)) for v in q]
            edge = [st.verts.new(v) for v in q]
            st.faces.new(back)
            for k in range(len(q)):
                st.faces.new((edge[k], edge[k - 1], back[k - 1], back[k]))
    bmesh.ops.recalc_face_normals(st, faces=st.faces)
    fr.normal_update()
    bs.uv_world(st)
    return [bs.mesh_obj("G3_palen", st, steel, coll)] + ([bs.mesh_obj("G3_borden", fr, front, coll)] if fr.faces else [])


def split_motorway(items):
    """30-12: (city asphalt, motorway asphalt). From where its lines start the motorway has the polder's asphalt, no colour seam at the border."""
    import snelweg
    from shapely.geometry import LineString, Polygon
    from shapely.ops import substring
    road = substring(LineString([p[:2] for p in snelweg.snelweg_line()]), snelweg.START, 400).buffer(11.0, cap_style=2)
    if not any(Polygon(r[0], r[1:]).buffer(0).intersection(road).area > 1 for r, _ in items):
        return items, []
    out = ([], [])
    for r, ang in items:
        p = Polygon(r[0], r[1:]).buffer(0)
        for dst, g in zip(out, (p.difference(road), p.intersection(road))):
            dst += [([list(map(list, c.coords)) for c in (q.exterior, *q.interiors)], ang) for q in getattr(g, "geoms", [g]) if q.area > 0.01]
    return out


def build(cell, coll, moss=False, seed=1):
    m = materials(moss)
    zf = walk_z(cell["zones"], cell["dips"])
    out = []
    # leftover land as in build_tile: asphalt yards in the business park, verge grass along the ring
    rest = {"bedrijven": lambda: bs.lib("asfalt", "BT_erf", dirt=0.5, wear=0.4),
            "ring": lambda: bs.lib("weiland", "Rand_gras")}.get(cell.get("district"), lambda: m["brick"])()
    flat = lambda rings: [(r, 0.0) for r in rings]  # noqa: E731
    out.append(surface("G3_klinkers", cell["brick"], BRICK, m["brick"], coll))
    out.append(surface("G3_erf", flat(cell["rest"]), BRICK, rest, coll))
    # 0.65: the cracks of the 3 m scan came back every 3 m along the whole road
    city, motorway = split_motorway(cell["asphalt"])
    out.append(surface("G3_asfalt", city, ASPH, m["asphalt"], coll, depth=0.04, scale=0.65))
    if motorway:
        out.append(surface("G3_snelweg", motorway, ASPH, bs.lib("asfalt", "P_asfalt", dirt=0.5, wear=0.4, color=(0.62, 0.62, 0.60)), coll, depth=0.04))
    out.append(surface("G3_fietsstrook", cell["red"], ASPH, m["red"], coll, depth=0.04, scale=0.65))
    for on, z in ((1, ASPH), (0, BRICK)):                 # paint 5 mm over the road: asphalt, or shark teeth on brick
        out.append(surface(f"G3_verf{on}", flat([[q] for q, h in cell["lines"] if h == on]), z + 0.005, m["paint"], coll))
    if cell["signs"]:
        out += signs(cell["signs"], coll)
    out.append(surface("G3_gras", flat(cell["grass"]), GRASS, m["grass"], coll, depth=0.06))
    out.append(surface("G3_stoep", cell["walk"], zf, m["tiles"], coll, depth=0.14, fine=zf))
    out.append(surface("G3_uitrit", cell["mid"], EXIT, m["tiles"], coll, depth=0.1))
    # kerbstone 13/15 x 25, 1 m long: 1.5 cm rounded edge on the road side; lines have the road on their left
    P = [(0.0, -0.22), (0.0, -0.016), (0.004, -0.006), (0.013, 0.0), (0.13, 0.0), (0.13, -0.10)]
    out.append(stones("G3_band", [ln for ln, _ in cell["kerb"]], P, 1.0, m["kerb"], coll, z=zf, seed=seed))
    E = [(0.0, -0.10), (0.0, -0.008), (0.008, 0.0), (0.10, 0.0), (0.10, -0.10)]
    out.append(stones("G3_opsluit", [ln for ln, _ in cell["edging"]], E, 1.0, m["kerb"], coll, z=lambda p: 0.055, seed=seed))
    # raised exit: sloping blocks 50 x 50 cm at the main road and at the side street
    B = [(0.0, -0.10), (0.0, 0.022), (0.02, 0.03), (0.50, EXIT), (0.50, -0.05)]
    # exit lines have the exit itself on their left: the profile runs to the left
    B = [(-u, h) for u, h in B]
    out.append(stones("G3_inritblok", cell["outer"], B, 0.5, m["block"], coll, seed=seed))
    out.append(stones("G3_inritblok2", cell["inner"], [(u, h - (0.02 if k in (1, 2) else 0)) for k, (u, h) in enumerate(B)], 0.5, m["block"], coll, seed=seed + 1))
    # gutter: concrete 20 cm tiles on asphalt, brick courses along the kerb on brick; the road is on the left (u < 0)
    ga = [(ln, ASPH + 0.001) for ln, a in cell["kerb"] if a]
    gb = [(ln, 0.001) for ln, a in cell["kerb"] if not a]
    if ga:
        out.append(course("G3_goot", ga, -0.20, 0.0, 0.0, m["tiles"], coll, scale=1.5))
    if gb:
        out.append(course("G3_streklaag", gb, -0.31, 0.0, 0.0, m["brick"], coll, turn=True))
    # flush concrete band where brick meets asphalt: from the brick (left) up to the asphalt
    if cell["band"]:
        F = [(0.0, -0.10), (0.0, ASPH), (-0.20, 0.002), (-0.20, -0.10)]
        out.append(stones("G3_vlakband", [ln for ln, _ in cell["band"]], F, 1.0, m["kerb"], coll, seed=seed))
    return [o for o in out if len(o.data.polygons)]


def strip_old(objs):
    """Take the old ground out of a built tile: its pavement, grass and asphalt go, the land sinks 5 cm (the quay walls stay)."""
    for o in list(objs):
        if o.name.split(".")[0] in OLD[1:]:
            bpy.data.objects.remove(o)
        elif o.name.split(".")[0] == "Land":
            bm = bmesh.new()
            bm.from_mesh(o.data)
            top = [f for f in bm.faces if f.normal.z > 0.5]
            bmesh.ops.split(bm, geom=top)
            bmesh.ops.translate(bm, vec=(0, 0, -0.05), verts=list({v for f in bm.faces if f.normal.z > 0.5 for v in f.verts}))
            bm.to_mesh(o.data)
            bm.free()
