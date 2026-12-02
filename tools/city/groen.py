"""Real vegetation for the whole world (stad v2, Rafi 02-12: "al het gras in de wereld moet echter").

Scanned CC0 plants from Poly Haven (grass clumps, dandelion, nettle, sorrel, celandine, weeds, shrubs) are scattered with
geometry nodes over a ground mesh, dense near the camera and thinning out with distance, so the ground texture only
carries the far field. Plus procedural reeds for the ditches and vegetables for the allotments (no scans of those).

Fetch the scans once (not in git, 250 MB):
  python tools/fetch_assets.py --model grass_medium_01 grass_medium_02 grass_bermuda_01 dandelion_01 nettle_plant \
      celandine_01 shrub_sorrel_01 weed_plant_02 shrub_01 shrub_02 shrub_03 shrub_04 periwinkle_plant moss_01 Barrel_01 \
      compost_bags watering_can_metal_01 garden_gnome plastic_crate_01 wooden_crate_01 planter_box_01 wooden_ladder
"""
import math
import random

import bpy  # noqa: I001
import bmesh
from mathutils import Vector

from ring_models import ROOT, bs

MODELS = ROOT / "assets" / "models"
# The scans were shot in dry, southern light (olive, straw tips); Dutch grass in a wet climate is a deeper, fuller green.
LOOK = {"grass_medium_01": {"Hue": 0.51, "Saturation": 1.15, "Value": 1.15, "Dead Amount": 0.0},
        "grass_medium_02": {"Hue": 0.51, "Saturation": 1.2, "Value": 0.8, "Dead Amount": 0.0}}


# ---------------------------------------------------------------------------- scanned plants
def variants(asset, keep=None, lod="LOD1", key=None):
    """The variants of a Poly Haven plant (one LOD each) in a collection that is not in the scene, for instancing.
    keep: a substring filter on the object name (e.g. 'tall' or 'mid')."""
    cname = f"G_{key or asset}"
    if cname in bpy.data.collections:
        return bpy.data.collections[cname]
    blend = next((MODELS / asset).glob("*.blend"))
    with bpy.data.libraries.load(str(blend)) as (src, dst):
        names = [n for n in src.objects if "geometry_nodes" not in n and "geonodes" not in n]
        has_lod = any("_LOD" in n for n in names)
        names = [n for n in names if (lod in n if has_lod else True)]
        if asset == "grass_medium_02":
            names = [n for n in names if n.endswith("_geo")]
        if keep:
            names = [n for n in names if any(k in n for k in keep)]
        dst.objects = names
    coll = bpy.data.collections.new(cname)
    look = LOOK.get(asset)
    for o in dst.objects:
        if o.type != "MESH":
            continue
        for ms in o.material_slots if look else ():
            for n in ms.material.node_tree.nodes:
                if n.type == "GROUP":
                    for k, v in look.items():
                        if k in n.inputs:
                            n.inputs[k].default_value = v
        o.parent = None
        o.location = (0, 0, 0)
        coll.objects.link(o)
    return coll


def asset(asset_id, coll, loc, yaw=0.0, scale=1.0, pick=None):
    """Place a whole scanned prop (a rain barrel, a watering can) as linked copies of its meshes."""
    src = variants(asset_id, keep=pick, key=f"{asset_id}_{pick}" if pick else None)
    root = bs.link(bpy.data.objects.new(f"A_{asset_id}", None), coll)
    for o in src.objects:
        c = o.copy()
        c.parent = root
        coll.objects.link(c)
    root.location, root.rotation_euler, root.scale = loc, (0, 0, yaw), (scale,) * 3
    return root


# ---------------------------------------------------------------------------- ground + scatter
def strip(name, profile, x0, x1, dx, mat, coll):
    """A ground surface: a (y, z) profile extruded along x and cut every dx m, so a scatter can vary along x too."""
    bm = bmesh.new()
    nx = max(1, int(math.ceil((x1 - x0) / dx)))
    rows = []
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        rows.append([bm.verts.new((x, y, z)) for y, z in profile])
    for i in range(nx):
        for j in range(len(profile) - 1):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    bm.normal_update()
    bs.uv_world(bm)
    return bs.mesh_obj(name, bm, mat, coll)


def grid(y0, y1, z, dy):
    n = max(1, int(math.ceil((y1 - y0) / dy)))
    return [(y0 + (y1 - y0) * j / n, z) for j in range(n + 1)]


def _group(name, coll, seed, smin, smax, tilt):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dens = N.new("GeometryNodeInputNamedAttribute")
    dens.data_type = "FLOAT"
    dens.inputs["Name"].default_value = "dens"
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    dist.inputs["Seed"].default_value = seed
    L.new(gi.outputs[0], dist.inputs["Mesh"])
    L.new(dens.outputs["Attribute"], dist.inputs["Density"])
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = coll
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ip = N.new("GeometryNodeInstanceOnPoints")
    ip.inputs["Pick Instance"].default_value = True
    L.new(dist.outputs["Points"], ip.inputs["Points"])
    L.new(ci.outputs[0], ip.inputs["Instance"])
    ri = N.new("FunctionNodeRandomValue")
    ri.data_type = "INT"
    ri.inputs["Min"].default_value, ri.inputs["Max"].default_value = 0, len(coll.objects) - 1
    ri.inputs["Seed"].default_value = seed + 1
    L.new(ri.outputs["Value"], ip.inputs["Instance Index"])
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value, rr.inputs["Max"].default_value = (-tilt, -tilt, 0.0), (tilt, tilt, 2 * math.pi)
    rr.inputs["Seed"].default_value = seed + 2
    L.new(rr.outputs["Value"], ip.inputs["Rotation"])
    rs = N.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT"
    rs.inputs["Min"].default_value, rs.inputs["Max"].default_value = smin, smax
    rs.inputs["Seed"].default_value = seed + 3
    L.new(rs.outputs["Value"], ip.inputs["Scale"])
    L.new(ip.outputs[0], go.inputs[0])
    return ng


def scatter(name, ground, plants, dens, coll, seed=1, scale=(0.8, 1.25), tilt=0.12):
    """Scatter the plants collection over the ground mesh: dens(x, y, z) = instances per m2 (evaluated per vertex,
    interpolated over the faces). The ground stays as it is; a copy carries the scatter."""
    me = ground.data.copy()
    me.materials.clear()
    a = me.attributes.new("dens", "FLOAT", "POINT")
    mw = ground.matrix_world
    for v, d in zip(me.vertices, a.data):
        p = mw @ v.co
        d.value = max(0.0, dens(p.x, p.y, p.z))
    o = bs.link(bpy.data.objects.new(name, me), coll)
    o.matrix_world = mw
    mod = o.modifiers.new("scatter", "NODES")
    mod.node_group = _group(name + "_gn", plants, seed, *scale, tilt)
    return o


def near(cams, r_full, r_end, floor=0.0):
    """Density factor 1 within r_full of any camera, falling smoothly to `floor` at r_end."""
    def f(x, y):
        d = min(math.hypot(x - cx, y - cy) for cx, cy in cams)
        t = min(1.0, max(0.0, (d - r_full) / (r_end - r_full)))
        return floor + (1.0 - floor) * (1.0 - t * t * (3 - 2 * t))
    return f


def patches(x, y, scale, seed):
    """0..1 soft clumping noise (sum of a few sines): plants grow in patches, not evenly."""
    r = random.Random(seed)
    s = 0.0
    for _ in range(4):
        a, ph = r.uniform(0, math.pi), r.uniform(0, 6.3)
        k = r.uniform(0.6, 1.6) / scale
        s += math.sin((x * math.cos(a) + y * math.sin(a)) * k + ph)
    return min(1.0, max(0.0, 0.5 + s / 4.0))


def meadow(name, ground, coll, cams, kind="weiland", seed=3, r_full=25.0, r_end=110.0, mask=None):
    """Grass on a ground mesh, the way it grows here. kind: 'weiland' (grazed pasture, 10-20 cm, a few dandelions and
    sorrel), 'ruig' (unmown verge or ditch bank, 30-60 cm, nettles, sorrel, celandine), 'gazon' (mown, 5-8 cm)."""
    fn = near(cams, r_full, r_end)

    def f(x, y):
        return fn(x, y) * (mask(x, y) if mask else 1.0)
    out = []
    if kind == "gazon":
        g = variants("grass_medium_01", keep=("tiny",), key="gras_kort")
        g2 = variants("grass_medium_01", keep=("small", "mid"), key="gras_kort2")
        out.append(scatter(name + "_gras", ground, g, lambda x, y, z: 160 * f(x, y), coll, seed, (0.9, 1.3)))
        out.append(scatter(name + "_gras2", ground, g2, lambda x, y, z: 45 * f(x, y), coll, seed + 5, (0.5, 0.75)))
        out.append(scatter(name + "_paardebl", ground, variants("dandelion_01"),
                           lambda x, y, z: 0.4 * f(x, y) * patches(x, y, 5, seed), coll, seed + 20, (0.7, 1.0), 0.05))
        return out
    tall = kind == "ruig"
    g1 = variants("grass_medium_01", keep=("mid", "large", "tall") if tall else ("mid", "large", "small"),
                  key="gras_ruig" if tall else "gras_wei")
    g2 = variants("grass_medium_02") if tall else variants("grass_medium_01", keep=("tiny",), key="gras_kort")
    out.append(scatter(name + "_gras1", ground, g1, lambda x, y, z: (30 if tall else 55) * f(x, y), coll, seed,
                       (1.3, 2.0) if tall else (0.8, 1.2)))
    out.append(scatter(name + "_gras2", ground, g2, lambda x, y, z: (6 if tall else 70) * f(x, y), coll, seed + 10,  # sward
                       (1.2, 1.8) if tall else (0.7, 1.0)))
    out.append(scatter(name + "_paardebl", ground, variants("dandelion_01"),
                       lambda x, y, z: 0.5 * f(x, y) * patches(x, y, 6, seed), coll, seed + 20, (0.8, 1.2), 0.05))
    out.append(scatter(name + "_zuring", ground, variants("shrub_sorrel_01"),
                       lambda x, y, z: (1.5 if tall else 0.4) * f(x, y) * patches(x, y, 4, seed + 1), coll, seed + 30,
                       (1.5, 2.5)))
    if tall:
        out.append(scatter(name + "_netel", ground, variants("nettle_plant"),
                           lambda x, y, z: 2.5 * f(x, y) * patches(x, y, 5, seed + 2) ** 2, coll, seed + 40, (2.0, 3.2)))
        out.append(scatter(name + "_speenkruid", ground, variants("celandine_01"),
                           lambda x, y, z: 1.0 * f(x, y) * patches(x, y, 3, seed + 3), coll, seed + 50, (0.9, 1.3)))
    return out


# ---------------------------------------------------------------------------- procedural plants
def plant_mat():
    """One material for the procedural plants: colour from the 'tint' attribute, darker toward the base (self-shade),
    leaf-vein noise, light shining through (translucency), satin sheen."""
    if "G_plant" in bpy.data.materials:
        return bpy.data.materials["G_plant"]
    m = bpy.data.materials.new("G_plant")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    at = N.new("ShaderNodeAttribute")
    at.attribute_name = "tint"
    uv = N.new("ShaderNodeUVMap")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(uv.outputs[0], sep.inputs[0])
    shade = N.new("ShaderNodeMapRange")                       # v = 0 at the base of a leaf/blade, 1 at the tip
    shade.inputs["To Min"].default_value, shade.inputs["To Max"].default_value = 0.55, 1.0
    L.new(sep.outputs[1], shade.inputs["Value"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 60.0, 4.0
    L.new(uv.outputs[0], nz.inputs["Vector"])
    vein = N.new("ShaderNodeMapRange")
    vein.inputs["To Min"].default_value, vein.inputs["To Max"].default_value = 0.85, 1.1
    L.new(nz.outputs["Fac"], vein.inputs["Value"])
    mul = N.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    L.new(shade.outputs[0], mul.inputs[0])
    L.new(vein.outputs[0], mul.inputs[1])
    col = N.new("ShaderNodeVectorMath")
    col.operation = "SCALE"
    L.new(at.outputs["Color"], col.inputs[0])
    L.new(mul.outputs[0], col.inputs["Scale"])
    L.new(col.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55
    b.inputs["Specular IOR Level"].default_value = 0.35
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    L.new(nz.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs[0], b.inputs["Normal"])
    tr = N.new("ShaderNodeBsdfTranslucent")
    hs = N.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value = 1.25, 0.9
    L.new(col.outputs[0], hs.inputs["Color"])
    L.new(hs.outputs[0], tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.25
    L.new(b.outputs[0], mx.inputs[1])
    L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m


class Mesh:
    """bmesh with a per-corner 'tint' colour and UVs (u across, v along a leaf), built leaf by leaf."""
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.tint = self.bm.loops.layers.float_color.new("tint")

    def leaf(self, base, d, side, length, width, shape, bend=0.0, cup=0.0, ruffle=0.0, col=(0.1, 0.3, 0.1),
             nu=4, nv=6, rng=None):
        """A leaf as a curved grid. d = direction it grows (unit), side = across. shape(t) = half-width 0..1 along it.
        bend: droop over the length (m, along -z), cup: the edges lift (m), ruffle: wavy edge (m)."""
        rng = rng or random
        up = d.cross(side).normalized()
        if up.z < 0:
            up = -up
        rows = []
        ph = rng.uniform(0, 6.3)
        for j in range(nv + 1):
            t = j / nv
            c = base + d * (length * t) - Vector((0, 0, bend * t * t))
            hw = width * shape(t)
            row = []
            for i in range(nu + 1):
                s = i / nu * 2 - 1
                p = c + side * (s * hw) + up * (cup * s * s + ruffle * math.sin(ph + 11 * t + 3 * s) * abs(s))
                row.append(self.bm.verts.new(p))
            rows.append(row)
        for j in range(nv):
            for i in range(nu):
                f = self.bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    lp[self.uv].uv = (a / nu, b / nv)
                    lp[self.tint] = (*col, 1.0)

    def stem(self, pts, r, col, n=5):
        """A round stem through pts with radius r (tapering to 40 %)."""
        rings = []
        for k, p in enumerate(pts):
            d = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
            a = d.orthogonal().normalized()
            b = d.cross(a)
            rr = r * (1 - 0.6 * k / (len(pts) - 1))
            rings.append([self.bm.verts.new(p + (a * math.cos(2 * math.pi * i / n) + b * math.sin(2 * math.pi * i / n)) * rr)
                          for i in range(n)])
        for k in range(len(rings) - 1):
            for i in range(n):
                f = self.bm.faces.new((rings[k][i], rings[k][(i + 1) % n], rings[k + 1][(i + 1) % n], rings[k + 1][i]))
                for lp, (a, b) in zip(f.loops, ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))):
                    lp[self.uv].uv = (a / n, b / (len(rings) - 1))
                    lp[self.tint] = (*col, 1.0)

    def obj(self, name, coll=None):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        me.materials.append(plant_mat())
        o = bpy.data.objects.new(name, me)
        if coll:
            coll.objects.link(o)
        return o


def _jit(c, rng, k=0.15):
    return tuple(max(0.0, v * rng.uniform(1 - k, 1 + k)) for v in c)


def _dir(az, el):
    return Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))


def _side(d):
    s = d.cross(Vector((0, 0, 1)))
    return s.normalized() if s.length > 1e-4 else Vector((1, 0, 0))


def oval(t):
    return math.sin(math.pi * min(1.0, t * 0.95 + 0.03)) ** 0.8


def blade(t):
    return (1 - t) ** 0.6 * min(1.0, t * 8 + 0.3)


def kool(rng, red=False):
    """A cabbage: a tight round head of cupped leaves (0.18 m) in a rosette of big, blue-green outer leaves."""
    m = Mesh()
    base = (0.16, 0.24, 0.17) if not red else (0.16, 0.06, 0.14)
    head = (0.24, 0.36, 0.20) if not red else (0.18, 0.05, 0.16)
    for k in range(rng.randint(9, 13)):                                      # outer leaves
        az = k * 2.4 + rng.uniform(-0.2, 0.2)
        d = _dir(az, rng.uniform(0.15, 0.55))
        m.leaf(Vector((0, 0, 0.04)), d, _side(d), rng.uniform(0.22, 0.32), rng.uniform(0.11, 0.16), oval,
               bend=rng.uniform(0.04, 0.10), cup=0.03, ruffle=0.008, col=_jit(base, rng), rng=rng)
    for k in range(16):                                                      # head: leaves wrapped round a ball
        az = k * 2.4
        el = rng.uniform(0.2, 1.3)
        d = _dir(az, el)
        c = Vector((0, 0, 0.14)) - d * 0.06
        sd = _side(d)
        m.leaf(c, (d + Vector((0, 0, 0.6))).normalized(), sd, 0.16, 0.10, oval, bend=0.05, cup=0.05,
               col=_jit(head, rng, 0.08), rng=rng)
    m.stem([Vector((0, 0, 0)), Vector((0, 0, 0.06))], 0.02, base)
    return m


def sla(rng):
    """Lettuce: a loose rosette of ruffled, light green leaves (0.25 m across)."""
    m = Mesh()
    for k in range(rng.randint(14, 20)):
        az = k * 2.4 + rng.uniform(-0.3, 0.3)
        inner = k / 20
        d = _dir(az, 0.3 + inner * 0.9)
        m.leaf(Vector((0, 0, 0.01)), d, _side(d), 0.14 - inner * 0.05, 0.07, oval, bend=0.03 * (1 - inner),
               cup=0.02, ruffle=0.012, col=_jit((0.30, 0.55, 0.12), rng, 0.12), rng=rng)
    return m


def prei(rng):
    """Leek: a white shaft half earthed up, a fan of folded blue-green leaves arching out to two sides."""
    m = Mesh()
    m.stem([Vector((0, 0, 0)), Vector((0, 0, 0.12)), Vector((0, 0, 0.22))], 0.016, (0.55, 0.60, 0.45))
    for k in range(rng.randint(5, 8)):
        s = 1 if k % 2 else -1
        d = _dir(math.pi / 2 * (1 - s) + rng.uniform(-0.15, 0.15), rng.uniform(0.9, 1.3))
        m.leaf(Vector((0, 0, 0.18 + 0.02 * k)), d, _side(d), rng.uniform(0.3, 0.45), 0.022, blade,
               bend=rng.uniform(0.12, 0.22), cup=0.012, col=_jit((0.12, 0.20, 0.13), rng), nu=2, nv=7, rng=rng)
    return m


def aardappel(rng):
    """A potato plant: 6-9 stems 40-60 cm with compound leaves of oval leaflets, a few white flowers."""
    m = Mesh()
    for k in range(rng.randint(6, 9)):
        az = rng.uniform(0, 6.3)
        top = Vector((math.cos(az) * 0.25, math.sin(az) * 0.25, rng.uniform(0.35, 0.55)))
        pts = [Vector((0, 0, 0)), top * 0.5 + Vector((0, 0, 0.05)), top]
        m.stem(pts, 0.006, (0.12, 0.22, 0.08))
        for j in range(4):                                                   # compound leaves along the stem
            t = 0.4 + j * 0.18
            p = pts[0].lerp(top, t)
            d = _dir(az + rng.uniform(-1.2, 1.2), rng.uniform(-0.1, 0.4))
            for f in range(5):                                                # leaflets along a rachis
                q = p + d * (0.03 + f * 0.035)
                for s in (-1, 1) if f < 4 else (0,):
                    dd = (d + _side(d) * s * 0.9).normalized() if s else d
                    m.leaf(q, dd, _side(dd), 0.05, 0.025, oval, bend=0.006, cup=0.004,
                           col=_jit((0.10, 0.22, 0.06), rng), nu=2, nv=3, rng=rng)
    return m


def boon(rng, h=2.1):
    """A runner bean up a pole in midsummer: a twining stem to the top, trifoliate leaves (10-14 cm leaflets) all the
    way up, denser toward the top, red flower spikes and hanging green pods."""
    m = Mesh()
    pts = [Vector((0.025 * math.cos(t * 1.6), 0.025 * math.sin(t * 1.6), t * h / 16)) for t in range(17)]
    m.stem(pts, 0.004, (0.12, 0.22, 0.08))
    for k in range(rng.randint(30, 40)):
        p = pts[min(16, int(2 + 14 * rng.random() ** 0.7))]
        d = _dir(rng.uniform(0, 6.3), rng.uniform(-0.5, 0.2))
        p = p + d * rng.uniform(0.04, 0.1)
        for s in (-1, 0, 1):
            dd = (d + _side(d) * s * 0.8).normalized()
            m.leaf(p, dd, _side(dd), rng.uniform(0.10, 0.14), rng.uniform(0.06, 0.08), oval, bend=0.03, cup=0.012,
                   ruffle=0.004, col=_jit((0.10, 0.24, 0.06), rng), nu=2, nv=4, rng=rng)
    for k in range(rng.randint(4, 8)):                                         # flowers and pods
        p = pts[rng.randrange(6, 16)] + _dir(rng.uniform(0, 6.3), 0) * 0.08
        if rng.random() < 0.5:
            for f in range(4):
                d = _dir(rng.uniform(0, 6.3), 0.4)
                m.leaf(p + Vector((0, 0, 0.02 * f)), d, _side(d), 0.016, 0.012, oval, cup=0.006,
                       col=(0.50, 0.04, 0.02), nu=2, nv=2, rng=rng)
        else:
            d = Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), -1)).normalized()
            m.leaf(p, d, _side(d), rng.uniform(0.15, 0.25), 0.011, blade, bend=-0.02, cup=0.006,
                   col=(0.16, 0.30, 0.08), nu=2, nv=4, rng=rng)
    return m


def riet(rng):
    """A clump of common reed (Phragmites): 12-25 stalks 1.6-2.4 m, grey-green blade leaves standing out and drooping,
    a purple-brown plume on top."""
    m = Mesh()
    for k in range(rng.randint(12, 25)):
        az = rng.uniform(0, 6.3)
        r0 = rng.uniform(0, 0.35)
        x0, y0 = r0 * math.cos(az), r0 * math.sin(az)
        h = rng.uniform(1.6, 2.4)
        lean = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0))
        pts = [Vector((x0, y0, 0)) + lean * (t / 5) ** 2 * h + Vector((0, 0, h * t / 5)) for t in range(6)]
        m.stem(pts, 0.006, (0.30, 0.34, 0.18), n=4)
        for j in range(rng.randint(5, 8)):                                    # leaves along the stalk, alternating
            t = 0.2 + j * 0.1
            p = pts[0].lerp(pts[-1], t)
            d = _dir(az + j * math.pi + rng.uniform(-0.4, 0.4), rng.uniform(0.3, 0.7))
            m.leaf(p, d, _side(d), rng.uniform(0.25, 0.45), 0.014, blade, bend=rng.uniform(0.08, 0.2),
                   cup=0.004, col=_jit((0.17, 0.25, 0.12), rng), nu=2, nv=6, rng=rng)
        top = pts[-1]
        for j in range(14):                                                   # plume: drooping silky branchlets
            d = _dir(rng.uniform(0, 6.3), rng.uniform(0.6, 1.3))
            m.leaf(top - Vector((0, 0, rng.uniform(0, 0.2))), d, _side(d), rng.uniform(0.12, 0.22), 0.012, blade,
                   bend=0.06, col=_jit((0.22, 0.14, 0.12), rng, 0.2), nu=1, nv=3, rng=rng)
    return m


def lisdodde(rng):
    """Bulrush (Typha): tall flat leaves and a few brown cigars on stalks."""
    m = Mesh()
    for k in range(rng.randint(10, 16)):
        d = _dir(rng.uniform(0, 6.3), rng.uniform(1.2, 1.45))
        m.leaf(Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0)), d, _side(d), rng.uniform(1.2, 1.8), 0.012,
               blade, bend=rng.uniform(0.05, 0.3), cup=0.004, col=_jit((0.18, 0.26, 0.10), rng), nu=2, nv=8, rng=rng)
    for k in range(rng.randint(2, 4)):
        x, y = rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1)
        h = rng.uniform(1.3, 1.7)
        m.stem([Vector((x, y, 0)), Vector((x, y, h))], 0.005, (0.2, 0.25, 0.1), n=4)
        m.stem([Vector((x, y, h)), Vector((x, y, h + 0.1)), Vector((x, y, h + 0.2))], 0.016, (0.12, 0.06, 0.03), n=6)
    return m


def library(kind, n, rng):
    """n variants of a procedural plant in a hidden collection (for scatter or for placing by hand)."""
    cname = f"G_{kind}"
    if cname in bpy.data.collections:
        return bpy.data.collections[cname]
    coll = bpy.data.collections.new(cname)
    make = dict(kool=kool, rodekool=lambda r: kool(r, True), sla=sla, prei=prei, aardappel=aardappel, boon=boon,
                riet=riet, lisdodde=lisdodde, tomaat=tomaat)[kind]
    for i in range(n):
        make(rng).obj(f"{cname}_{i}", coll)
    return coll


def place(kind, coll, loc, yaw, rng, n=4):
    """One procedural plant as a linked copy of one of n variants."""
    src = library(kind, n, rng).objects
    o = bpy.data.objects.new(f"P_{kind}", rng.choice(src).data)
    coll.objects.link(o)
    o.location, o.rotation_euler = loc, (0, 0, yaw)
    s = rng.uniform(0.85, 1.15)
    o.scale = (s, s, s)
    return o


# ---------------------------------------------------------------------------- ditch water
def ditch_water(name):
    """Polder ditch water: dark, peaty and still, with fine wind ripples and a film of duckweed (kroos) that gathers
    along the banks (y distance from the centre line, in object space) and in drifts."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.012, 0.016, 0.010, 1)
    b.inputs["Roughness"].default_value = 0.03
    b.inputs["IOR"].default_value = 1.33
    tc = N.new("ShaderNodeTexCoord")
    rip = N.new("ShaderNodeTexNoise")
    rip.inputs["Scale"].default_value, rip.inputs["Detail"].default_value = 3.0, 6.0
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 3.0, 1.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    L.new(mp.outputs[0], rip.inputs["Vector"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    L.new(rip.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs[0], b.inputs["Normal"])
    kroos = N.new("ShaderNodeBsdfPrincipled")
    kroos.inputs["Base Color"].default_value = (0.045, 0.11, 0.015, 1)
    kroos.inputs["Roughness"].default_value = 0.6
    grain = N.new("ShaderNodeTexVoronoi")
    grain.inputs["Scale"].default_value = 180.0
    L.new(tc.outputs["Object"], grain.inputs["Vector"])
    kb = N.new("ShaderNodeBump")
    kb.inputs["Strength"].default_value = 0.4
    L.new(grain.outputs["Distance"], kb.inputs["Height"])
    L.new(kb.outputs[0], kroos.inputs["Normal"])
    drift = N.new("ShaderNodeTexNoise")
    drift.inputs["Scale"].default_value, drift.inputs["Detail"].default_value = 0.25, 3.0
    L.new(tc.outputs["Object"], drift.inputs["Vector"])
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    edge = N.new("ShaderNodeMath")
    edge.operation = "ABSOLUTE"
    L.new(sep.outputs[1], edge.inputs[0])                 # |y| from the ditch centre: 0 in the middle, ~1.3 at the bank
    tot = N.new("ShaderNodeMath")
    tot.operation = "MULTIPLY_ADD"
    L.new(edge.outputs[0], tot.inputs[0])
    tot.inputs[1].default_value = 0.6
    L.new(drift.outputs["Fac"], tot.inputs[2])
    ramp = N.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 1.2, 1.45
    L.new(tot.outputs[0], ramp.inputs["Value"])
    speck = N.new("ShaderNodeMath")                       # ragged edge of the duckweed film: single fronds
    speck.operation = "SUBTRACT"
    L.new(ramp.outputs[0], speck.inputs[0])
    nz = N.new("ShaderNodeTexWhiteNoise")
    L.new(grain.outputs["Position"], nz.inputs["Vector"])
    sc = N.new("ShaderNodeMath")
    sc.operation = "MULTIPLY"
    L.new(nz.outputs["Value"], sc.inputs[0])
    sc.inputs[1].default_value = 0.6
    L.new(sc.outputs[0], speck.inputs[1])
    mask = N.new("ShaderNodeMath")
    mask.operation = "GREATER_THAN"
    L.new(speck.outputs[0], mask.inputs[0])
    mask.inputs[1].default_value = 0.2
    mx = N.new("ShaderNodeMixShader")
    L.new(mask.outputs[0], mx.inputs[0])
    L.new(b.outputs[0], mx.inputs[1])
    L.new(kroos.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m


def one(asset_id, coll, loc, yaw, rng, scale=1.0, keep=None):
    """One random variant of a scanned plant or prop, as a linked copy (keeps its own material)."""
    src = variants(asset_id, keep=keep, key=f"{asset_id}_{'_'.join(keep)}" if keep else None)
    s = rng.choice(list(src.objects))
    o = bpy.data.objects.new(f"A_{asset_id}", s.data)
    for md in s.modifiers:                                                    # the dandelion's displace etc.
        n = o.modifiers.new(md.name, md.type)
        for k in ("texture", "strength", "mid_level", "direction", "texture_coords"):
            if hasattr(md, k):
                setattr(n, k, getattr(md, k))
    coll.objects.link(o)
    o.location, o.rotation_euler, o.scale = loc, (0, 0, yaw), (scale,) * 3
    return o


def tomaat(rng):
    """A glasshouse tomato on high wire: a 3 m stem from the substrate gutter (lower leaves stripped, as growers do),
    a head of compound leaves on top, trusses of fruit ripening from red low down to green higher up."""
    m = Mesh()
    lean = Vector((rng.uniform(-0.15, 0.15), 0.0, 0))
    pts = [Vector((0, 0, 0)) + lean * (k / 8) + Vector((0.02 * math.sin(k * 1.7), 0.02 * math.cos(k * 1.3), 2.9 * k / 8))
           for k in range(9)]
    m.stem(pts, 0.009, (0.16, 0.24, 0.08), n=5)
    for j in range(rng.randint(7, 10)):                                       # head leaves, 1.7 - 2.9 m
        t = 0.58 + j * 0.045
        p = pts[0].lerp(pts[-1], t)
        d = _dir(j * 2.4 + rng.uniform(-0.3, 0.3), rng.uniform(-0.2, 0.3))
        for f in range(4):
            q = p + d * (0.06 + f * 0.1) - Vector((0, 0, 0.03 * f * f))
            for s in (-1, 1):
                dd = (d + _side(d) * s * 1.1).normalized()
                m.leaf(q, dd, _side(dd), rng.uniform(0.09, 0.13), 0.04, oval, bend=0.02, cup=0.008, ruffle=0.004,
                       col=_jit((0.07, 0.17, 0.05), rng), nu=2, nv=3, rng=rng)
        m.leaf(p + d * 0.45, d, _side(d), 0.1, 0.04, oval, bend=0.02, col=_jit((0.07, 0.17, 0.05), rng), nu=2, nv=3,
               rng=rng)
    for j in range(3):                                                         # trusses: red low, green high
        p = pts[0].lerp(pts[-1], 0.38 + j * 0.09)
        d = _dir(j * 2.1 + 0.5, -0.3)
        col = ((0.45, 0.03, 0.01), (0.40, 0.12, 0.02), (0.13, 0.25, 0.05))[j]
        for f in range(rng.randint(4, 6)):
            c = p + d * (0.05 + f * 0.035) - Vector((0, 0, 0.03 + 0.01 * f))
            r = rng.uniform(0.025, 0.032)
            ico = bmesh.ops.create_icosphere(m.bm, subdivisions=1, radius=r)
            bmesh.ops.translate(m.bm, vec=c, verts=ico["verts"])
            faces = {f_ for v in ico["verts"] for f_ in v.link_faces}
            for f_ in faces:
                for lp in f_.loops:
                    lp[m.uv].uv = (0.5, 1.0)
                    lp[m.tint] = (*_jit(col, rng, 0.08), 1.0)
    return m


def instance_points(name, pts, plants, coll, seed=1, scale=(0.9, 1.1)):
    """Instance a plants collection (random pick, random turn) on given points: rows in a glasshouse, an orchard."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [])
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    ng = bpy.data.node_groups.new(name + "_gn", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = plants
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ip = N.new("GeometryNodeInstanceOnPoints")
    ip.inputs["Pick Instance"].default_value = True
    L.new(gi.outputs[0], ip.inputs["Points"])
    L.new(ci.outputs[0], ip.inputs["Instance"])
    for inp, typ, lo, hi, sd in (("Instance Index", "INT", 0, len(plants.objects) - 1, 1),
                                  ("Rotation", "FLOAT_VECTOR", (0, 0, 0), (0, 0, 2 * math.pi), 2),
                                  ("Scale", "FLOAT", scale[0], scale[1], 3)):
        r = N.new("FunctionNodeRandomValue")
        r.data_type = typ
        r.inputs["Min"].default_value, r.inputs["Max"].default_value = lo, hi
        r.inputs["Seed"].default_value = seed + sd
        L.new(r.outputs["Value"], ip.inputs[inp])
    L.new(ip.outputs[0], go.inputs[0])
    o.modifiers.new("inst", "NODES").node_group = ng
    return o
