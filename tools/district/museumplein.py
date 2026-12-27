"""The Museumplein as a real Dutch city square (Rafi 26-12: "lelijk en leeg"). A proposal: renders first
(museumplein_review.py), it goes into the tiles only after his yes.

After the big squares: trees with seats under them along one side and the middle left open (Grote Markt Groningen), a long
pond with green in the axis (Spuiplein Den Haag, Museumplein Amsterdam), clinker paving with natural stone bands.
The three streets the traffic drives (LabRoads.inl) stay free: x = -760 and the two quay links; they are the LANES.
  south block   long pond with low jets, limes in two rows, lawns, flower beds, benches to the water
  middle block  round fountain in front of the canal head, a railing with flower boxes along the water
  north block   museum forecourt: a statue, banners, a terrace along the houses
  west strip    terraces along the houses, limes, bike racks, a flower stall
build(coll, rng) works in plan coordinates (m east, m north)."""
import math
import pathlib
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "district"))
import plein as pl  # noqa: E402
from plein import ak, bs, p2, sp, _curve  # noqa: E402

Z = pl.Z
SQUARE = [(-713.74, 27.02), (-697.04, 145.85), (-776.26, 156.98), (-792.96, 38.15)]
WATER = (-711.0, 86.0, 115.5)                       # the canal head: nothing east of x between these y
LANES = [((-760.0, 34.0), (-760.0, 154.8)), ((-760.0, 90.0), (-704.8, 82.9)), ((-760.0, 125.0), (-700.0, 116.8)),
         ((-787.0, 66.9), (-760.0, 60.0)), ((-783.5, 108.3), (-760.0, 101.0))]
LANE_W = 6.4
RAMP = 1.8                                          # m, from the square down to the street
TILES = ("-8_0", "-8_1", "-7_0", "-7_1")            # the city tiles under it: build_tile.py clears the square there
TILT = math.radians(-8.0)                           # the square's own direction
POND = (-737.0, -731.0, 38.0, 74.0)                 # x0, x1, y0, y1
FOUNTAIN = (-734.0, 105.0)
STATUE = (-722.0, 137.0)
LIMES = [(x, y) for x in (-744.0, -724.0) for y in (40.0, 48.5, 57.0, 65.5, 74.0)] + \
        [(-767.5, y) for y in (45.0, 53.0, 76.0, 84.0, 92.0, 116.0, 124.0, 132.0, 140.0)] + \
        [(-747.0, 99.0), (-747.0, 111.0), (-721.0, 98.0), (-721.0, 112.0)]


def near_lane(x, y, extra=0.0):
    p = Vector((x, y))
    for a, b in LANES:
        a, b = Vector(a), Vector(b)
        t = max(0.0, min(1.0, (p - a).dot(b - a) / (b - a).length_squared))
        if (a + t * (b - a) - p).length < LANE_W / 2 + extra:
            return True
    return False


def materials():
    m = pl.M()
    m["rijloper"] = ak.mat("MP_rijloper", lambda n: tinted(n, (0.50, 0.47, 0.46)))
    m["hardsteen"] = ak.mat("MP_hardsteen", lambda n: bs.simple(n, (0.085, 0.097, 0.11), 0.6, noise=0.12, scale=60.0))
    m["gras"] = ak.mat("MP_gras", lambda n: bs.simple(n, (0.045, 0.075, 0.02), 0.9, noise=0.5, scale=4.0))
    m["spriet"] = ak.mat("MP_spriet", lambda n: bs.simple(n, (0.055, 0.105, 0.022), 0.6, noise=0.5, scale=3.0))
    m["blad"] = ak.mat("MP_blad", lambda n: bs.simple(n, (0.07, 0.17, 0.05), 0.5, noise=0.3, scale=9.0))
    m["aarde"] = ak.mat("AK_aarde", lambda n: bs.simple(n, (0.05, 0.035, 0.025), 0.9, noise=0.4, scale=30))
    m["schuim"] = ak.mat("MP_schuim", lambda n: bs.simple(n, (0.85, 0.90, 0.92), 0.15, noise=0.1, scale=40.0))
    m["groen"] = ak.paint("MP_kioskgroen", (0.03, 0.11, 0.07), wear=0.15, rust=0.0, dirt=0.25)
    m["rood"] = ak.mat("MP_banier", lambda n: bs.simple(n, (0.33, 0.025, 0.03), 0.8, noise=0.1, scale=10.0))
    m["creme"] = ak.mat("MP_creme", lambda n: bs.simple(n, (0.82, 0.77, 0.64), 0.8, noise=0.1, scale=10.0))
    for k, rgb in enumerate(((0.62, 0.03, 0.03), (0.85, 0.55, 0.04), (0.80, 0.74, 0.66), (0.42, 0.06, 0.24))):
        m[f"bloem{k}"] = ak.mat(f"MP_bloem{k}", lambda n, c=rgb: bs.simple(n, c, 0.45, noise=0.2, scale=30.0))
    return m


def tinted(name, rgb):
    """The square's own clinkers, darker and laid square to the street: the lanes cars may use."""
    m = pl.keper_mat(name)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    src = b.inputs["Base Color"].links[0].from_socket
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    nt.links.new(src, mix.inputs[6])
    mix.inputs[7].default_value = (*rgb, 1.0)
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    next(n for n in nt.nodes if n.type == "MAPPING").inputs["Rotation"].default_value[2] = 0.0
    return m


def turned(objs_before, pivot, ang):
    """What was built axis-aligned since objs_before, turned round pivot (plein.terras only knows straight rects)."""
    R = Matrix.Translation((*pivot, 0)) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((-pivot[0], -pivot[1], 0))
    for o in set(bpy.data.objects) - objs_before:
        if o.parent is None:
            o.matrix_basis = R @ o.matrix_basis        # not matrix_world: the collection is not in the scene yet


def terras(name, cx, cy, w, d, look, rgb, m, coll, rng):
    """A terrace of w along the houses and d deep round (cx, cy); look: plan angle the guests face."""
    old = set(bpy.data.objects)
    along_y = abs(math.cos(look)) > 0.5
    hx, hy = (d / 2, w / 2) if along_y else (w / 2, d / 2)
    pl.terras(name, cx - hx, cx + hx, cy - hy, cy + hy, look, rgb, m, coll, rng, [])
    turned(old, (cx, cy), TILT)


# ---------------------------------------------------------------------------- ground
def ground(coll, m):
    pl.poly_face("MP_plein", SQUARE, Z, m["keper"], coll)
    slope = bmesh.new()
    for (a, b), n in zip([lane_on_square(L, slope) for L in LANES], range(9)):
        bm = bmesh.new()
        pl.strip(bm, a, b, LANE_W, Z + 0.002 + n * 0.0004)
        bs.uv_world(bm)
        bs.mesh_obj(f"MP_rijloper{n}", bm, m["rijloper"], coll)
    bm = bmesh.new()
    bs.uv_world(slope)
    bs.mesh_obj("MP_rijloper_helling", slope, m["rijloper"], coll)
    for a, b in [lane_on_square(L) for L in LANES]:  # a bluestone band along both sides of every lane
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        nrm = Vector((-d.y, d.x)) * (LANE_W / 2 + 0.2)
        for s in (-1, 1):
            n_ = max(1, int((b - a).length / 0.8))
            for i in range(n_):                      # in stones, left out where another lane crosses
                p, q = a + (b - a) * i / n_ + s * nrm, a + (b - a) * (i + 1) / n_ + s * nrm
                if not any(near_lane_one((p + q) / 2, L) for L in LANES if L != (tuple(a), tuple(b))):
                    pl.strip(bm, p, q, 0.4, Z + 0.006)
    for y in (46.0, 60.0, 74.0):                     # cross bands over the south block
        pl.strip(bm, (-756.4, y), (-740.5, y), 0.3, Z + 0.003)
        pl.strip(bm, (-727.5, y), (-714.0, y), 0.3, Z + 0.003)
    for x0, x1, ys in ((-795.0, -763.6, range(40, 156, 9)), (-756.4, -697.0, range(131, 156, 8))):   # a grid of bands elsewhere
        for y in ys:
            q = [Vector((x0 + (x1 - x0) * i / 40, y - (x0 + (x1 - x0) * i / 40 + 760) * math.tan(-TILT))) for i in range(41)]
            for a, b in zip(q, q[1:]):
                c = (a + b) / 2
                if pl.inside(c, SQUARE) and not near_lane(c.x, c.y, 0.3):
                    pl.strip(bm, a, b, 0.3, Z + 0.003)
    for k in range(64):                              # ring round the fountain
        a0, a1 = 2 * math.pi * k / 64, 2 * math.pi * (k + 1) / 64
        for r0, r1 in ((3.4, 3.8), (6.6, 6.9)):
            f = bm.faces.new([bm.verts.new((FOUNTAIN[0] + r * math.cos(t), FOUNTAIN[1] + r * math.sin(t), Z + 0.004))
                              for r, t in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))])
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
    bs.uv_world(bm)
    bs.mesh_obj("MP_hardsteen", bm, m["hardsteen"], coll)
    # the edge slopes down 0.13 m over 0.8 m to the streets outside: no step for a car
    bm = bmesh.new()
    c = sum((Vector(p) for p in SQUARE), Vector((0, 0))) / 4
    out = [Vector(p) + (Vector(p) - c).normalized() * 1.1 for p in SQUARE]
    for i in range(4):
        j = (i + 1) % 4
        f = bm.faces.new([bm.verts.new((*SQUARE[i], Z)), bm.verts.new((*SQUARE[j], Z)), bm.verts.new((*out[j], 0.0)),
                          bm.verts.new((*out[i], 0.0))])
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    bs.uv_world(bm)
    bs.mesh_obj("MP_rand", bm, m["graniet"], coll)


def lane_on_square(lane, slope=None):
    """The lane cut off on the square's edge; into slope: a ramp from there to the street, which lies 13 cm lower (Rafi 27-12:
    the lanes ended in a step, with their bands sticking out over the road)."""
    ends = [Vector(p) for p in lane]
    for i in (0, 1):
        p, away = ends[i], (ends[i] - ends[1 - i]).normalized()
        for a, b in zip(SQUARE, SQUARE[1:] + SQUARE[:1]):
            a, b = Vector(a), Vector(b)
            e = (b - a).normalized()
            out = Vector((e.y, -e.x))
            if out.dot(a - Vector((sum(q[0] for q in SQUARE) / 4, sum(q[1] for q in SQUARE) / 4))) < 0:
                out = -out
            if abs((p - a).dot(out)) > 3.0 or away.dot(out) < 0.5 or not 0 < (p - a).dot(e) < (b - a).length:
                continue
            ends[i] = p + away * ((a - p).dot(out) / away.dot(out))
            if slope:
                w = (LANE_W / 2 + 0.4) / abs(away.dot(out))
                top = [ends[i] - e * w, ends[i] + e * w]
                low = [top[0] + out * RAMP - e * 0.5, top[1] + out * RAMP + e * 0.5]
                v = [slope.verts.new((*q, z)) for q, z in ((top[0], Z + 0.004), (top[1], Z + 0.004), (low[1], 0.004), (low[0], 0.004),
                                                           (top[0] - e * 0.5, 0.004), (top[1] + e * 0.5, 0.004))]
                for f in ((v[0], v[1], v[2], v[3]), (v[0], v[3], v[4]), (v[1], v[5], v[2])):
                    f = slope.faces.new(f)
                    f.normal_update()
                    if f.normal.z < 0:
                        f.normal_flip()
    return tuple(ends[0]), tuple(ends[1])


def near_lane_one(p, lane):
    a, b = Vector(lane[0]), Vector(lane[1])
    t = max(0.0, min(1.0, (p - a).dot(b - a) / (b - a).length_squared))
    return (a + t * (b - a) - p).length < LANE_W / 2


# ---------------------------------------------------------------------------- green
def lawn(name, x0, x1, y0, y1, m, coll, rng):
    """A lawn 5 cm above the paving behind a bluestone kerb, with real blades (one 1 x 1 m patch, turned and repeated)."""
    k = 0.18
    for i, (a, b) in enumerate((((x0, y0), (x1, y0 + k)), ((x0, y1 - k), (x1, y1)), ((x0, y0 + k), (x0 + k, y1 - k)),
                                ((x1 - k, y0 + k), (x1, y1 - k)))):
        bs.slab(f"{name}_band{i}", (*a, Z - 0.1), (*b, Z + 0.12), m["hardsteen"], coll=coll, bevel=0.012)
    pl.poly_face(f"{name}_gras", [(x0 + k, y0 + k), (x1 - k, y0 + k), (x1 - k, y1 - k), (x0 + k, y1 - k)], Z + 0.08,
                 m["gras"], coll)
    me = bpy.data.meshes.get("MP_zode") or blades(m)
    nx, ny = max(1, round(x1 - x0 - 2 * k)), max(1, round(y1 - y0 - 2 * k))
    sx, sy = (x1 - x0 - 2 * k) / nx, (y1 - y0 - 2 * k) / ny
    for i in range(nx):
        for j in range(ny):
            o = bs.link(bpy.data.objects.new(f"{name}_z{i}_{j}", me), coll)
            o.location = (x0 + k + (i + 0.5) * sx, y0 + k + (j + 0.5) * sy, Z + 0.08)
            o.rotation_euler.z = rng.randrange(4) * math.pi / 2
            o.scale = (0.98, 0.98, rng.uniform(0.85, 1.15))


def blades(m):
    import random
    r = random.Random(3)
    vs, fs = [], []
    for _ in range(4200):
        x, y, a = r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.uniform(0, 6.28)
        h, w, lean = r.uniform(0.03, 0.06), 0.0022, r.uniform(0.0, 0.03)
        n = len(vs)
        vs += [(x - w * math.cos(a), y - w * math.sin(a), 0), (x + w * math.cos(a), y + w * math.sin(a), 0),
               (x - lean * math.sin(a), y + lean * math.cos(a), h)]
        fs.append((n, n + 1, n + 2))
    me = bpy.data.meshes.new("MP_zode")
    me.from_pydata(vs, [], fs)
    me.materials.append(m["spriet"])
    return me


def tulips(k, m):
    """1 x 1 m of tulips in one colour: stem, two leaves, a cup."""
    import random
    r = random.Random(20 + k)
    bm = bmesh.new()
    for _ in range(46):
        x, y, h = r.uniform(-0.48, 0.48), r.uniform(-0.48, 0.48), r.uniform(0.24, 0.34)
        lx, ly = r.uniform(-0.03, 0.03), r.uniform(-0.03, 0.03)
        ring = [bm.verts.new((x + 0.004 * math.cos(t), y + 0.004 * math.sin(t), 0)) for t in (0, 2.1, 4.2)]
        top = [bm.verts.new((x + lx + 0.004 * math.cos(t), y + ly + 0.004 * math.sin(t), h)) for t in (0, 2.1, 4.2)]
        for i in range(3):
            bm.faces.new((ring[i], ring[(i + 1) % 3], top[(i + 1) % 3], top[i])).material_index = 1
        for _l in range(3):
            a, hl = r.uniform(0, 6.28), h * r.uniform(0.6, 0.9)
            c, s = math.cos(a), math.sin(a)
            p = [bm.verts.new(v) for v in ((x - 0.012 * s, y + 0.012 * c, 0), (x + 0.012 * s, y - 0.012 * c, 0),
                                           (x + 0.05 * c + 0.016 * s, y + 0.05 * s - 0.016 * c, hl * 0.6),
                                           (x + 0.10 * c, y + 0.10 * s, hl),
                                           (x + 0.05 * c - 0.016 * s, y + 0.05 * s + 0.016 * c, hl * 0.6))]
            bm.faces.new(p).material_index = 1
        prof = ((0.006, 0.0), (0.024, 0.012), (0.028, 0.034), (0.020, 0.058))
        rows = [[bm.verts.new((x + lx + q * math.cos(t * math.pi / 3), y + ly + q * math.sin(t * math.pi / 3), h + z))
                 for t in range(6)] for q, z in prof]
        for u, v in zip(rows, rows[1:]):
            for i in range(6):
                bm.faces.new((u[i], u[(i + 1) % 6], v[(i + 1) % 6], v[i])).material_index = 0
    me = bpy.data.meshes.new(f"MP_tulp{k}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m[f"bloem{k}"])
    me.materials.append(m["blad"])
    return me


def bed(name, x0, x1, y0, y1, m, coll, rng, order=(0, 1, 2, 3)):
    """A raised flower bed: bluestone kerb, soil, tulips in blocks of one colour."""
    k = 0.14
    for i, (a, b) in enumerate((((x0, y0), (x1, y0 + k)), ((x0, y1 - k), (x1, y1)), ((x0, y0 + k), (x0 + k, y1 - k)),
                                ((x1 - k, y0 + k), (x1, y1 - k)))):
        bs.slab(f"{name}_band{i}", (*a, Z - 0.1), (*b, Z + 0.30), m["hardsteen"], coll=coll, bevel=0.012)
    bs.slab(f"{name}_aarde", (x0 + k, y0 + k, Z), (x1 - k, y1 - k, Z + 0.24), m["aarde"], coll=coll)
    w, h = x1 - x0 - 2 * k, y1 - y0 - 2 * k
    nx, ny = max(1, round(w)), max(1, round(h))
    for i in range(nx):
        for j in range(ny):
            c = order[(max(i, j) // 2) % len(order)]
            o = bs.link(bpy.data.objects.new(f"{name}_t{i}_{j}", bpy.data.meshes.get(f"MP_tulp{c}") or tulips(c, m)), coll)
            o.location = (x0 + k + (i + 0.5) * w / nx, y0 + k + (j + 0.5) * h / ny, Z + 0.24)
            o.scale = (w / nx, h / ny, rng.uniform(0.92, 1.08))


# ---------------------------------------------------------------------------- water
def jet(name, x, y, z, h, spread, m, coll, rng, n=60):
    """A bubbling jet: arcs of drops falling back round the nozzle."""
    arcs = []
    for _ in range(n):
        a, r, hh = rng.uniform(0, 6.28), spread * rng.uniform(0.35, 1.0), h * rng.uniform(0.75, 1.05)
        arcs.append([(x + r * t * math.cos(a), y + r * t * math.sin(a), z + hh * (1 - (2 * t - 1) ** 2) if t > 0.5 else
                      z + hh * (1 - (1 - 2 * t) ** 2), 0.002 + 0.0035 * t) for t in [q / 9 for q in range(10)]])
    _curve(name, arcs, m["schuim"], coll, bevel=1.0, res=1)


def pond(m, coll, rng):
    x0, x1, y0, y1 = POND
    k = 0.5                                          # a rim wide enough to sit on
    for i, (a, b) in enumerate((((x0, y0), (x1, y0 + k)), ((x0, y1 - k), (x1, y1)), ((x0, y0 + k), (x0 + k, y1 - k)),
                                ((x1 - k, y0 + k), (x1, y1 - k)))):
        bs.slab(f"MP_vijver_rand{i}", (*a, Z - 0.1), (*b, Z + 0.42), m["hardsteen"], coll=coll, bevel=0.02)
    bs.slab("MP_vijver_bodem", (x0 + k, y0 + k, Z), (x1 - k, y1 - k, Z + 0.03), m["graniet"], coll=coll)
    pl.poly_face("MP_vijver_water", [(x0 + k, y0 + k), (x1 - k, y0 + k), (x1 - k, y1 - k), (x0 + k, y1 - k)], Z + 0.33,
                 m["water"], coll)
    for i in range(7):
        jet(f"MP_straal{i}", (x0 + x1) / 2, y0 + 4.0 + i * (y1 - y0 - 8.0) / 6, Z + 0.33, 0.95, 0.42, m, coll, rng)


def railing(m, coll, rng):
    """Along the canal head: cast-iron posts, two rails, flower boxes on the top rail."""
    x, y0, y1 = WATER[0] - 0.5, WATER[1] + 1.0, WATER[2] - 1.0
    n = round((y1 - y0) / 2.0)
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        bs.lathe(f"MP_hekpaal{i}", [(0, 0), (0.06, 0), (0.05, 0.1), (0.03, 0.14), (0.028, 0.96), (0.05, 1.0), (0.045, 1.06),
                                    (0, 1.1)], m["gietijzer"], (x, y, Z), segs=16, coll=coll)
    _curve("MP_hekregel", [[(x, y0, Z + h, 0.02), (x, y1, Z + h, 0.02)] for h in (0.45, 0.95)], m["gietijzer"], coll)
    for i in range(0, n, 2):
        y = y0 + (y1 - y0) * (i + 0.5) / n
        bs.slab(f"MP_hekbak{i}", (x - 0.28, y - 0.45, Z + 0.74), (x - 0.04, y + 0.45, Z + 0.94), m["groen"], coll=coll)
        o = bs.link(bpy.data.objects.new(f"MP_hekbloem{i}", bpy.data.meshes.get("MP_tulp0") or tulips(0, m)), coll)
        o.location, o.scale = (x - 0.16, y, Z + 0.92), (0.2, 0.86, 0.75)


# ---------------------------------------------------------------------------- objects
def scan(path, name, loc, yaw, height, coll):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in old]
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    s = height / (hi.z - lo.z)
    M = Matrix.Translation(loc) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(s, 4) @ Matrix.Translation(
        (-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    for o in new:
        if o.parent is None:
            o.matrix_world = M @ o.matrix_world
        o.name = f"{name}_{o.name}"


def statue(m, coll):
    x, y = STATUE
    for k, (r, z0, z1) in enumerate(((2.2, 0.0, 0.18), (1.7, 0.18, 0.36), (0.85, 0.36, 0.55), (0.7, 0.55, 1.75),
                                     (0.82, 1.75, 1.92))):
        bs.slab(f"MP_sokkel{k}", (x - r, y - r, Z + z0), (x + r, y + r, Z + z1), m["hardsteen"], coll=coll, bevel=0.02)
    scan(ROOT / "unreal" / "export" / "museum" / "props" / "apollo.glb", "MP_beeld", (x, y, Z + 1.92), math.radians(200),
         2.6, coll)


def banner(name, x, y, yaw, m, coll):
    parts = [bs.lathe(name + "_mast", [(0, 0), (0.09, 0), (0.085, 0.3), (0.05, 0.35), (0.035, 7.2), (0.06, 7.25), (0, 7.35)],
                      m["creme"], (0, 0, 0), segs=16, coll=coll),
             bs.slab(name + "_doek", (0.08, -0.006, 2.9), (1.08, 0.006, 6.9), m["rood"], coll=coll),
             _curve(name + "_arm", [[(0, 0, 6.95, 0.014), (1.12, 0, 6.95, 0.014)], [(0, 0, 2.86, 0.014), (1.12, 0, 2.86, 0.014)]],
                    m["gietijzer"], coll)]
    for s in (1, -1):
        cu = bpy.data.curves.new(name + "_tekst", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = "MUSEUM", 0.78, "CENTER", "CENTER", 0.002
        o = bs.link(bpy.data.objects.new(name + f"_tekst{s}", cu), coll)
        cu.materials.append(m["creme"])
        o.matrix_world = Matrix.Translation((0.58, -0.012 * s, 4.9)) @ Matrix.Rotation(0 if s > 0 else math.pi, 4, "Z") @ \
            Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(math.pi / 2, 4, "Z")
        parts.append(o)
    ak.group(name, parts, (x, y, Z), yaw, coll)


def stall(name, x, y, yaw, m, coll, rng):
    """The flower stall: a green timber kiosk with a striped awning and rows of buckets full of tulips."""
    g = m["groen"]
    parts = [bs.slab(name + "_vloer", (-1.6, -1.1, 0), (1.6, 1.1, 0.1), g, coll=coll),
             bs.slab(name + "_rug", (-1.6, 1.02, 0.1), (1.6, 1.1, 2.4), g, coll=coll),
             bs.slab(name + "_l", (-1.6, -0.2, 0.1), (-1.52, 1.02, 2.4), g, coll=coll),
             bs.slab(name + "_r", (1.52, -0.2, 0.1), (1.6, 1.02, 2.4), g, coll=coll),
             bs.slab(name + "_toonbank", (-1.52, -0.25, 0.1), (1.52, 0.15, 0.95), g, coll=coll),
             bs.slab(name + "_blad", (-1.6, -0.35, 0.95), (1.6, 0.2, 1.0), m["hout"], coll=coll),
             bs.slab(name + "_dak", (-1.8, -0.4, 2.4), (1.8, 1.3, 2.52), g, coll=coll),
             bs.slab(name + "_dakrand", (-1.7, -0.3, 2.52), (1.7, 1.2, 2.62), m["gietijzer"], coll=coll)]
    for i in range(12):
        a, b = -1.8 + i * 0.3, -1.5 + i * 0.3
        bm = bmesh.new()
        bm.faces.new([bm.verts.new(v) for v in ((a, -0.4, 2.42), (b, -0.4, 2.42), (b, -1.75, 2.02), (a, -1.75, 2.02))])
        bm.faces.new([bm.verts.new(v) for v in ((a, -1.75, 2.02), (b, -1.75, 2.02), (b, -1.75, 1.84), (a, -1.75, 1.84))])
        parts.append(bs.mesh_obj(f"{name}_luifel{i}", bm, m["creme"] if i % 2 else g, coll))
    for row, (yy, zz) in enumerate(((-0.75, 0.32), (-1.2, 0.0))):
        parts.append(bs.slab(f"{name}_trede{row}", (-1.6, yy - 0.2, 0), (1.6, yy + 0.2, max(zz, 0.02)), m["hout"], coll=coll))
        for i in range(8):
            xx = -1.4 + i * 0.4
            parts.append(bs.lathe(f"{name}_emmer{row}{i}", [(0, 0), (0.11, 0), (0.15, 0.28), (0.14, 0.28), (0, 0.24)],
                                  ak.galv(), (xx, yy, max(zz, 0.02)), segs=20, coll=coll))
            c = rng.randrange(4)
            o = bs.link(bpy.data.objects.new(f"{name}_bos{row}{i}", bpy.data.meshes.get(f"MP_tulp{c}") or tulips(c, m)), coll)
            o.location, o.scale = (xx, yy, max(zz, 0.02) + 0.14), (0.26, 0.26, 1.05)
            parts.append(o)
    ak.group(name, parts, (x, y, Z), yaw, coll)


def lamps():
    """Where the lamp posts stand (the review lights them)."""
    return [(-749.5, y) for y in (44.0, 61.0, 77.5)] + [(-719.0, y) for y in (44.0, 61.0, 76.0)] + \
           [(-770.0, y) for y in (49.0, 80.0, 96.5, 120.0, 136.0)] + \
           [(-742.5, 96.0), (-725.0, 95.0), (-742.5, 115.5), (-724.0, 114.0), (-752.0, 131.0), (-735.0, 129.5), (-710.0, 127.0)]


def build(coll, rng, trees=None):
    """trees: a list gets the lime spots for Unreal's tree instances; None places the scans here (review)."""
    m = materials()
    ground(coll, m)
    # south: the green axis
    pond(m, coll, rng)
    for i, (y0, y1) in enumerate(((36.5, 53.0), (56.0, 75.5))):
        lawn(f"MP_gazon_w{i}", -755.0, -748.0 + 0.6, y0, y1, m, coll, rng)
        lawn(f"MP_gazon_o{i}", -721.4, -715.5, y0, y1, m, coll, rng)
    for i, (y0, y1) in enumerate(((42.5, 46.0), (51.0, 54.5), (59.5, 63.0), (68.0, 71.5))):
        bed(f"MP_perk_w{i}", -744.8, -743.2, y0, y1, m, coll, rng, ((0, 2), (1, 3))[i % 2])
        bed(f"MP_perk_o{i}", -724.8, -723.2, y0, y1, m, coll, rng, ((1, 3), (0, 2))[i % 2])
    k = 0
    for y in (44.3, 52.8, 61.3, 69.8):               # benches in front of the beds, to the water
        for x, yaw in ((-742.5, -math.pi / 2), (-725.5, math.pi / 2)):
            ak.group(f"MP_bank{k}", pl.bench(f"MP_b{k}", m, coll), (x, y, Z), yaw, coll)
            k += 1
    # middle: the fountain before the canal
    ak.group("MP_fontein", pl.fontein("MP_f", m, coll), (*FOUNTAIN, Z), 0.6, coll)
    jet("MP_fontein_straal", *FOUNTAIN, Z + 1.38, 0.45, 0.75, m, coll, rng, 40)
    for q in range(8):
        a = math.pi / 8 + q * math.pi / 4
        ak.group(f"MP_ringbank{q}", pl.bench(f"MP_rb{q}", m, coll),
                 (FOUNTAIN[0] + 7.6 * math.cos(a), FOUNTAIN[1] + 7.6 * math.sin(a), Z), a + math.pi / 2, coll)
    for i, (x0, x1) in enumerate(((-745.6, -743.2), (-724.8, -722.4))):
        bed(f"MP_perk_f{i}", x0, x1, 102.4, 107.6, m, coll, rng, ((0, 1), (3, 2))[i])
    railing(m, coll, rng)
    # north: the museum forecourt
    statue(m, coll)
    for i, (x, y) in enumerate(((-742.0, 131.5), (-734.0, 130.4), (-710.0, 131.0), (-703.5, 130.0))):
        banner(f"MP_banier{i}", x, y, TILT, m, coll)
    for i, dx in enumerate((-6.5, 6.5)):
        bed(f"MP_perk_n{i}", STATUE[0] + dx - 2.0, STATUE[0] + dx + 2.0, 135.6, 138.4, m, coll, rng, ((3, 2), (0, 1))[i])
    terras("MP_terras_n", -739.0, 145.4, 20.0, 5.0, -math.pi / 2, (0.80, 0.76, 0.66), m, coll, rng)
    # west: along the houses
    terras("MP_terras_w0", -781.5, 50.0, 15.0, 5.0, 0.0, (0.06, 0.17, 0.10), m, coll, rng)
    terras("MP_terras_w1", -777.5, 85.0, 17.0, 5.0, 0.0, (0.80, 0.76, 0.66), m, coll, rng)
    terras("MP_terras_w2", -771.8 - 1.5, 131.0, 20.0, 4.5, 0.0, (0.30, 0.04, 0.06), m, coll, rng)
    stall("MP_bloemenkraam", -752.0, 104.5, -math.pi / 2, m, coll, rng)
    for i, (x, y, n) in enumerate(((-766.0, 47.0, 5), (-766.0, 78.0, 5), (-766.0, 118.0, 5))):
        ak.fietsenrek(f"MP_rek{i}", (x, y, Z), math.pi / 2, n, coll, rng)
    for i, (x, y) in enumerate(LIMES):
        ak.group(f"MP_rooster{i}", pl.boomrooster(f"MP_br{i}", m, coll), (x, y, Z), 0.0, coll)
        if trees is None:
            p2.tree("linde", f"MP_linde{i}", (x, y, Z - 0.05), rng, coll, rng.uniform(9.0, 11.5))
        else:
            trees.append((x, y))
    for i, (x, y) in enumerate(lamps()):
        sp.lamp_post(f"MP_lamp{i}", (x, y, Z), m["pmats"], coll)
    for i, (x, y) in enumerate(((-741.5, 57.0), (-726.5, 57.0), (-742.0, 101.0), (-726.0, 109.0), (-748.0, 134.0),
                                (-771.0, 60.5), (-771.0, 98.5))):
        ak.group(f"MP_afvalbak{i}", pl.afvalbak(f"MP_ab{i}", m, coll), (x, y, Z), rng.uniform(0, 6.28), coll)
    for a, b in LANES[1:3]:                          # low posts where the quay links pass the fountain square
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        nrm = Vector((-d.y, d.x)) * (LANE_W / 2 + 0.75)
        for i in range(int((b - a).length / 2.4)):
            for s in (-1, 1):
                p = a + d * (5.0 + i * 2.4) + s * nrm
                if p.x < WATER[0] - 2 and not near_lane(p.x, p.y, 0.3):
                    sp.bollard(f"MP_paal{a.y:.0f}_{i}_{s}", (p.x, p.y, Z), m["pmats"], coll)


def clear(objects):
    """A city tile's own lamps, posts, dressing, bikes and weeds on the square go: the square brings its own."""
    bpy.context.view_layer.update()                  # new objects still have matrix_world = identity
    gone = []
    for o in list(objects):
        if o.parent or not (o.get("prop") or o.get("dun") or o.name.split("_")[0] in ("Lamp", "Post", "Dress", "Bike")):
            continue
        p = o.matrix_world.translation
        if o.type == "MESH" and len(o.data.vertices):
            p = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
        if pl.inside(p, SQUARE):
            gone += [o, *o.children_recursive]
    for o in gone:
        bpy.data.objects.remove(o)
    return len(gone)


def check():
    """Nothing solid may stand on a lane or outside the square."""
    bad = [p for p in LIMES + lamps() if near_lane(*p, 0.3) or not pl.inside(p, SQUARE)]
    assert not bad, bad


if __name__ == "__main__":
    check()
