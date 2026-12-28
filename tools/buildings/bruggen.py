"""28-12 (Rafi, wereldscan): nine main roads stopped at the water. Bridges for them, from assets/street/stad2/bruggen.json (tools/city/grond3.py).

  blender -b --factory-startup -P tools/buildings/bruggen.py -- [--only 5,7] [--export] [--cams kant,rij] [--samples 64]
--export writes unreal/export/brug_<n>/ (city frame, n from 1); per bridge LAB_BUILDING=brug_<n> import_basis.py, then LAB_OWN=brug_1,...,brug_9 wereld_own.py.

- City roads over the Amstel: low brick bridge with three arches, piers with cutwaters, sandstone rings, iron railing and lamps: the family of the
  Amstelweg's bridge (kade.py), now with the road's own cycle lanes and a pavement on both sides.
- The street over the Prinsengracht (nr. 10): the same family, lower, with the street's own clinkers; the two corners of
  quay that were missing beside it and at the Herengracht ("quay") come with it.
- Ring and parallel road: a plain concrete girder bridge as in Dutch ring roads: flat slab with edge beams, two rows of round piers, steel railing;
  the 2x2 ring also has a guard rail along the edge.
The quays lie askew to the road: everything is built straight and then sheared, so that both ends lie exactly along their quay.
Heights as the ground (grond3_mesh.py): asphalt 0.02, pavement 0.12, so there is no step at the ends.
"""
import argparse
import json
import math
import pathlib
import random
import sys

import bpy  # before bmesh: that is only there once bpy is loaded
import bmesh  # noqa: E402
import numpy as np
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("facade", "room", "lookdev", "materials", "aging", "buildings", "street", "district"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import bridge as br  # noqa: E402
import build_real_street as brs  # noqa: E402
import build_shed as bs  # noqa: E402
import build_street as st  # noqa: E402
import grond3_mesh as gm  # noqa: E402
import street_props  # noqa: E402
from autosloop import cyl  # noqa: E402
from politie import B, F  # noqa: E402

WATER, BED = -1.067, -2.7
HUMP = 1.25
WALK_W, PARAPET = 1.95, 0.30          # beside the carriageway; together a little over the 2.2 m the quay's pavement has
LANE, LINE = 1.7, 0.10                # as tools/city/markering.py


class Brug:
    """One bridge: u along it from its middle, w to the left, both sheared at the ends."""
    def __init__(self, d):
        self.d, self.street = d, d["kind"] == "straat"
        self.brick, self.hump = d["kind"] in ("hoofdweg", "straat"), 0.75 if self.street else HUMP
        (ax, ay), (bx, by) = d["line"]
        self.L = math.dist(*d["line"])
        self.dx, self.dy = (bx - ax) / self.L, (by - ay) / self.L
        self.mid = ((ax + bx) / 2, (ay + by) / 2)
        self.half = d["width"] / 2 + (WALK_W + PARAPET if self.brick else 0.75)
        # along the road, how far each quay runs on per metre to the left, and its place on the axis
        self.ends = []
        for i in (0, 1):
            (r, _), (l, _) = self.local(d["right"][i]), self.local(d["left"][i])
            self.ends.append(((r + l) / 2, (l - r) / 10.0))
        assert all(abs(k) < 0.4 for _, k in self.ends), d

    def local(self, p):
        x, y = p[0] - self.mid[0], p[1] - self.mid[1]
        return x * self.dx + y * self.dy, -x * self.dy + y * self.dx

    def warp(self, u, w):
        t = (u + self.L / 2) / self.L
        (a, ka), (b, kb) = self.ends
        return (a + ka * w) * (1 - t) + (b + kb * w) * t

    def z(self, u):
        """Deck height: the street's at both ends, without a kink there."""
        t = max(0.0, 1.0 - (2 * u / self.L) ** 2)
        return self.hump * t ** 1.35


def lay(b, f, br_, xs, w0, w1, dz, mat, thick=0.06):
    """A ribbon of the deck that follows the hump, texture along the road."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows = [[bm.verts.new(f.p(x, w, br_.z(x) + dz - t)) for w, t in ((w0, 0), (w1, 0), (w1, thick), (w0, thick))] for x in xs]
    for (x0, p), (x1, q) in zip(zip(xs, rows), zip(xs[1:], rows[1:])):
        for i, j in ((0, 1), (1, 2), (2, 3), (3, 0)):
            fc = bm.faces.new((p[i], q[i], q[j], p[j]))
            for lp, (x, w) in zip(fc.loops, ((x0, i), (x1, i), (x1, j), (x0, j))):
                lp[uvl].uv = (x, (w0, w1, w1 + thick, w0 - thick)[w])
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    b.objs.append(bs.mesh_obj(b.name("Brug_dek"), bm, mat, b.coll))


def railing(b, f, br_, xs, w, base, mat, brick):
    """Iron railing: posts every ~2 m, top and bottom rail, balusters. The ring's is lower on ornament: no balls."""
    rl, up = bmesh.new(), f.d
    P = lambda x, zz: f.p(x, w, br_.z(x) + base + zz)        # noqa: E731
    L = br_.L
    for x in np.linspace(-L / 2 + 0.1, L / 2 - 0.1, max(2, round(L / 2)) + 1):
        br.box(rl, P(x, -0.02), P(x, 1.0), 0.075, 0.075, up=up)
        if brick:
            ball = bmesh.ops.create_uvsphere(rl, u_segments=10, v_segments=6, radius=0.055)
            bmesh.ops.translate(rl, vec=P(x, 1.07), verts=ball["verts"])
    for x0, x1 in zip(xs, xs[1:]):
        br.box(rl, P(x0, 0.98), P(x1, 0.98), 0.07, 0.05)
        br.box(rl, P(x0, 0.12), P(x1, 0.12), 0.04, 0.03)
    for x in np.arange(-L / 2 + 0.23, L / 2 - 0.1, 0.13):
        br.box(rl, P(x, 0.12), P(x, 0.96), 0.02, 0.02, up=up)
    bs.uv_world(rl)
    b.objs.append(bs.mesh_obj(b.name("Brug_hek"), rl, mat, b.coll))


def road(b, f, q, xs, m):
    """Carriageway with the same paint as the road on both quays (markering.py)."""
    W, L = q.d["width"] / 2, q.L
    if q.street:                                                 # clinkers, no paint
        lay(b, f, q, xs, -W, W, 0.0, m["brick"])
        return
    if q.brick:
        red = W - LANE - 0.2                                     # the lane plus the strip beside it, as on the quay
        lay(b, f, q, xs, -red, red, 0.02, m["asphalt"])
        for s in (-1, 1):
            lay(b, f, q, xs, *sorted((s * red, s * W)), 0.02, m["red"])
            for u in np.arange(-L / 2 + 0.5, L / 2 - 1.4, 2.0):
                a = s * (red - LINE / 2)
                lay(b, f, q, np.linspace(u, u + 1, 3), a - LINE / 2, a + LINE / 2, 0.026, m["paint"], 0.008)
    else:
        lay(b, f, q, xs, -W, W, 0.02, m["asphalt"])
        for s in (-1, 1):                                        # edge line, 30 cm in
            lay(b, f, q, xs, *sorted((s * (W - 0.40), s * (W - 0.30))), 0.026, m["paint"], 0.008)
    for u in np.arange(-L / 2 + 1.5, L / 2 - 3.5, 6.0):
        lay(b, f, q, np.linspace(u, u + 3, 5), -LINE / 2, LINE / 2, 0.026, m["paint"], 0.008)


def arches(b, f, q, xs, m, rng):
    """Brick body with three arches (kade.py's bridge, for any length)."""
    mm, L, hw = br.materials(), q.L, q.half
    PIER = 1.9
    ARCH = (L - 2 * PIER - 2 * 3.0) / 3                          # 3 m of abutment at both ends
    top = [(float(x), q.z(x) - 0.04) for x in xs]
    spring = WATER - 0.35
    crown = lambda c: min(q.z(c + s * ARCH * 0.18) for s in (-1, 0, 1)) - 0.66      # noqa: E731
    under, faces = [(-L / 2, BED)], []
    for c in (-(ARCH + PIER), 0.0, ARCH + PIER):
        arc = [(c - ARCH / 2 * math.cos(math.pi * i / 32), spring + (crown(c) - spring) * math.sin(math.pi * i / 32)) for i in range(33)]
        faces.append((c, arc))
        under += [(arc[0][0], BED)] + arc + [(arc[-1][0], BED)]
        assert all(zz + 0.3 < q.z(x) for x, zz in arc), "arch through the deck"
    under.append((L / 2, BED))
    b.prism("Brug_body", f, under + top[::-1], -hw, hw, mm["brick"])
    road(b, f, q, xs, m)
    W = q.d["width"] / 2
    for s in (-1, 1):
        lay(b, f, q, xs, *sorted((s * W, s * (W + 0.13))), 0.125, m["kerb"], 0.2)
        lay(b, f, q, xs, *sorted((s * (W + 0.13), s * (hw - PARAPET))), 0.12, m["tiles"], 0.2)
        w = s * hw
        # stone band and coping under the railing
        b_ = [(x, zz + 0.04) for x, zz in top]
        for (x0, z0), (x1, z1) in zip(b_, b_[1:]):
            b.prism("Brug_band", f, [(x0, z0 - 0.26), (x1, z1 - 0.26), (x1, z1 + 0.22), (x0, z0 + 0.22)],
                    *sorted((w - s * 0.31, w + s * 0.07)), mm["stone"])
        a, zf = sorted((w, w + s * 0.07))
        for c, arc in faces:                                     # wedge stones round every arch, a bigger keystone
            h, k = crown(c) - spring, 45
            for i in range(k):
                t0, t1 = math.pi * (i + 0.03) / k, math.pi * (i + 0.97) / k
                dd = 0.50 if i == k // 2 else 0.36 + rng.uniform(-0.02, 0.02)
                p = []
                for t in (t0, t1):
                    o = Vector((c - ARCH / 2 * math.cos(t), spring + h * math.sin(t)))
                    n = Vector((-math.cos(t) * h, math.sin(t) * ARCH / 2)).normalized()
                    p += [o, o + n * dd]
                b.prism("Brug_ring", f, [tuple(p[0]), tuple(p[2]), tuple(p[3]), tuple(p[1])], a, zf, mm["stone"])
        for c in (-(ARCH + PIER) / 2, (ARCH + PIER) / 2):        # cutwaters: a stone-capped pier nose in the water
            for grow, z0, z1, mat in ((0.0, BED, WATER + 0.75, mm["brick"]), (0.08, WATER + 0.75, WATER + 0.93, mm["stone"])):
                bm = bmesh.new()
                tri = [(c - PIER / 2 - grow, w - s * 0.05), (c + PIER / 2 + grow, w - s * 0.05), (c, w + s * (1.1 + grow))]
                lo, hi = ([bm.verts.new(f.p(u, v, zz)) for u, v in tri] for zz in (z0, z1))
                bm.faces.new(lo)
                bm.faces.new(hi[::-1])
                for i in range(3):
                    bm.faces.new((lo[i], lo[(i + 1) % 3], hi[(i + 1) % 3], hi[i]))
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                bs.uv_world(bm)
                b.objs.append(bs.mesh_obj(b.name("Brug_neus"), bm, mat, b.coll))
        railing(b, f, q, xs, w - s * 0.13, 0.22, mm["rail"], True)
    return [(c, s * (W + WALK_W - 0.35)) for c in (-(ARCH + PIER) / 2, (ARCH + PIER) / 2) for s in (-1, 1)]


def girder(b, f, q, xs, m):
    """Concrete slab on two rows of round piers, edge beams, steel railing; guard rail on the ring."""
    L, hw, W = q.L, q.half, q.d["width"] / 2
    con, steel = m["concrete"], m["steel"]
    deep = lambda x: 0.62 + 0.38 * abs(math.sin(math.pi * 1.5 * (x / L + 0.5) + math.pi / 2)) ** 3      # noqa: E731  deeper over the piers
    for x0, x1 in zip(xs, xs[1:]):
        # slab between the edge beams, narrower below (a box with sloping sides)
        z0, z1 = q.z(x0) - 0.05, q.z(x1) - 0.05
        b.prism("Brug_plaat", f, [(x0, z0 - 0.28), (x1, z1 - 0.28), (x1, z1), (x0, z0)], -hw + 0.02, hw - 0.02, con)
        b.prism("Brug_koker", f, [(x0, z0 - deep(x0)), (x1, z1 - deep(x1)), (x1, z1 - 0.28), (x0, z0 - 0.28)], -hw + 1.3, hw - 1.3, con)
        for s in (-1, 1):
            b.prism("Brug_rand", f, [(x0, z0 - 0.42), (x1, z1 - 0.42), (x1, z1 + 0.27), (x0, z0 + 0.27)],
                    *sorted((s * (W + 0.02), s * hw)), con)
    n = 4 if W > 6 else 3
    for u in (-L / 6, L / 6):
        for k in range(n):
            w = (k / (n - 1) - 0.5) * 2 * (hw - 2.0)
            p = f.p(q.warp(u, w), w, 0)
            cyl(b, "Brug_pijler", p.x, p.y, BED, q.z(u) - 0.8, 0.45, con, 24)["straight"] = True
    for s in (-1, 1):                                             # abutments against the quays
        b.prism("Brug_landhoofd", f, [(s * L / 2, BED), (s * (L / 2 - 1.2), BED), (s * (L / 2 - 1.2), q.z(L / 2 - 1.2) - 0.3), (s * L / 2, -0.05)][::s],
                -hw + 0.05, hw - 0.05, con)
        railing(b, f, q, xs, s * (hw - 0.16), 0.22, steel, False)
        if W > 6:
            gr = bmesh.new()
            w = s * (W + 0.18)
            P = lambda x, zz: f.p(x, w, q.z(x) + zz)              # noqa: E731
            for x in np.arange(-L / 2 + 0.6, L / 2 - 0.3, 2.0):
                br.box(gr, P(x, 0.2), P(x, 0.72), 0.10, 0.05, up=f.d)
            for x0, x1 in zip(xs, xs[1:]):
                for zz, h in ((0.50, 0.07), (0.60, 0.05), (0.70, 0.07)):          # the W of the rail as three bands
                    br.box(gr, P(x0, zz) - f.n * (-s) * (0.05 if h > 0.06 else 0.02), P(x1, zz) - f.n * (-s) * (0.05 if h > 0.06 else 0.02), 0.035, h + 0.03)
            bs.uv_world(gr)
            b.objs.append(bs.mesh_obj(b.name("Brug_vangrail"), gr, steel, b.coll))
    road(b, f, q, xs, m)
    return []


def materials():
    m = gm.materials()
    return dict(m, concrete=bs.lib("beton", "Brug_beton", color=(0.86, 0.86, 0.84), dirt=0.25, wear=0.3),
                steel=bs.lib("metaal_geverfd", "Brug_staal", color=(0.36, 0.38, 0.39), wear=0.2, rust=0.15, paint=1.0, dirt=0.3))


def quay_corners(b, d):
    """The missing corners of quay as the quays themselves (build_tile.py); the paving on top is the tile's (grond3.py)."""
    before = set(b.coll.objects)
    for ring in d["quay"]:
        brs.poly_mesh(b.name("Brug_kade"), [[ring]], -0.03, brs.quay_wall(), b.coll, depth=-WATER + 1.5)
    b.objs += [o for o in b.coll.objects if o not in before]


def build(d, coll, m, rng):
    q, b = Brug(d), B(coll)
    f = F(*q.mid, q.dx, q.dy)
    xs = [float(x) for x in np.linspace(-q.L / 2, q.L / 2, 65)]
    lamps = arches(b, f, q, xs, m, rng) if q.brick else girder(b, f, q, xs, m)
    for o in b.objs:                                              # shear: both ends along their quay
        if not o.get("straight"):
            assert o.matrix_world == Matrix.Identity(4), o.name
            for v in o.data.vertices:
                u, w = q.local(v.co)
                v.co.x += (q.warp(u, w) - u) * q.dx
                v.co.y += (q.warp(u, w) - u) * q.dy
    if q.street:
        quay_corners(b, d)
    posts = [f.p(q.warp(u, w), w, q.z(u) + 0.12) for u, w in lamps]
    sp = street_props.materials()
    for k, p in enumerate(posts):
        b.objs += street_props.lamp_post(b.name("Lamp"), tuple(p), sp, coll)
    # keuring: at the quay the surfaces lie as the ground there, and the deck ends on the quay's edge
    for i, s in ((0, -1), (1, 1)):
        for side, w in (("right", -5.0), ("left", 5.0)):
            u, _ = q.local(d[side][i])
            assert abs(q.warp(s * q.L / 2, w) - u) < 0.05 and q.z(s * q.L / 2) < 1e-6, (d["name"], side)
    return q, f, b, posts


def export(k, b, posts):
    import export_ue
    name = f"brug_{k}"
    out = ROOT / "unreal" / "export" / name
    out.mkdir(parents=True, exist_ok=True)
    real = export_ue.realize_all({name: [o for o in b.objs if o.type in ("MESH", "FONT", "CURVE")]})
    used = sorted({mt.name for me, _ in real[name] for mt in me.materials if mt})
    info = dict(yaw_deg=0.0, lamps=[[round(v, 3) for v in (p.x, p.y, p.z + 4.55)] for p in posts], lamp_lm=2500.0, lamp_k=2700.0,
                lamp_label=f"Brug_{k}_Lamp", props=[], triangles={},
                materials={n: export_ue.material_info(bpy.data.materials[n]) for n in used})
    info["triangles"][name] = export_ue.export_group(name, real[name], out, {n: n for n in used})
    (out / f"{name}.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    print(f"[bruggen] {name}: {info['triangles']} triangles, {len(used)} materials", flush=True)


def context(coll, q, f, m, cells):
    """Render only: the new ground on both quays, water, quay walls, houses as blocks."""
    x, y = q.mid
    wall = bs.lib("baksteen_donker", "Ctx_wall", dirt=0.7)
    for i, c in enumerate(cells):
        gm.build(c, coll, seed=i)
    if q.street:                                                  # the real shores: the city's tiles and the old town
        load = lambda *p: json.loads(ROOT.joinpath("assets", "street", *p).read_text(encoding="utf-8"))      # noqa: E731
        tiles, k = load("stad2", "tiles.json"), (math.floor(x / 100), math.floor(y / 100))
        near = [t for n, t in tiles.items() if "bounds" in t and all(abs(int(v) - c) < 2 for v, c in zip(n.split("_"), k))]
        brs.poly_mesh("Ctx_stad", [r for t in near for r in t["land"]], -0.02, m["brick"], coll, depth=1.6, side_mat=brs.quay_wall())
        brs.poly_mesh("Ctx_wijk", load("grachtengordel_oost", "scene.json")["land"], -0.01, m["brick"], coll, depth=1.6, side_mat=brs.quay_wall())
    for s, i in () if q.street else ((-1, 0), (1, 1)):
        bm = bmesh.new()
        e = lambda w: q.warp(s * q.L / 2, w)                       # noqa: E731
        pts = [(e(-70), -70), (e(70), 70), (e(70) + s * 90, 70), (e(-70) + s * 90, -70)]
        lo, hi = ([bm.verts.new(f.p(u, w, z)) for u, w in pts] for z in (BED, -0.02))
        bm.faces.new(hi)
        for a in range(4):
            bm.faces.new((lo[a], lo[(a + 1) % 4], hi[(a + 1) % 4], hi[a]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bs.uv_world(bm)
        bs.mesh_obj(f"Ctx_kade{i}", bm, wall, coll)
    bs.slab("Ctx_water", (x - 150, y - 150, WATER - 0.02), (x + 150, y + 150, WATER), bs.simple("Ctx_water", (0.02, 0.035, 0.03), 0.06), coll=coll)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--cams", default="")
    ap.add_argument("--out", default=str(ROOT / "renders" / "stad" / "bruggen"))
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args(argv)
    st2 = ROOT / "assets" / "street" / "stad2"
    todo = json.loads((st2 / "bruggen.json").read_text(encoding="utf-8"))
    assert len(todo) == 10, len(todo)
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for k, d in enumerate(todo, 1):
        if a.only and str(k) not in a.only.split(","):
            continue
        sc = st.setup(argparse.Namespace(samples=a.samples))
        bpy.app.driver_namespace.pop("_bridge_mats", None)          # setup() emptied the file
        m = materials()
        q, f, b, posts = build(d, sc.collection, m, random.Random(2812 + k))
        print(f"[bruggen] {k} {d['name']}: {q.L:.1f} m, {len(b.objs)} parts, {len(posts)} lamps", flush=True)
        if a.export:
            export(k, b, posts)
        if not a.cams:
            continue
        cells = json.loads((st2 / "grond3.json").read_text(encoding="utf-8"))
        near = {f"{math.floor((q.mid[0] + i) / 100)}_{math.floor((q.mid[1] + j) / 100)}" for i in (-75, 0, 75) for j in (-60, 0, 60)}
        context(sc.collection, q, f, m, [cells[c] for c in sorted(near) if c in cells])
        sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
        L = q.L
        cams = dict(kant=(f.p(-L / 2 - 1, -32, 2.2), f.p(4, 0, -0.2), 26), rij=(f.p(-L / 2 - 14, -2.6, 1.6), f.p(L / 2, 0, 0.6), 26),
                    lucht=(f.p(-L * 0.8, -48, 34), f.p(0, 0, 0), 30), naad=(f.p(-L / 2 - 7, -9.5, 1.7), f.p(-L / 2 + 5, -4, 0.2), 28))
        for name in a.cams.split(","):
            c, t, fl = cams[name]
            st.camera(sc, name, tuple(c), tuple(t), fl)
            st.render(sc, f"brug_{k}_{name}", out, np.random.default_rng(7), "AgX - Medium High Contrast", dict(building="bruggen"))


if __name__ == "__main__":
    main()
