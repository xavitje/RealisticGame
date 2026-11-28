"""Niveau 6: one real street - the Reguliersgracht in Amsterdam between Herengracht and Keizersgracht - built in
Blender from open data (3DBAG buildings, OpenStreetMap streets/water/bridges) plus the generators of niveau 1-5.

Run (after tools/street/fetch_street.py and prepare_street.py):
  blender -b --factory-startup -P tools/street/build_real_street.py -- [--name reguliersgracht] [--cams brug,kade,keizersgracht]
          [--samples 256] [--res 1920x1080] [--out renders/niveau6] [--save assets/scenes/reguliersgracht.blend]
What comes from where:
  * building volumes and roofs: 3DBAG LoD2.2 (real shapes, real heights); walls without a generated front get brick
    with a window pattern (background buildings)
  * the fronts on the focus canal: the niveau 5 facade generator, fitted to the real width, eave and roof height
  * land, quay walls, sidewalks, water: OSM polygons (land extruded down to the water: the quay walls)
  * bridges: OSM bridge ways -> brick arch bridges with green iron railings (Amsterdam type)
  * trees: OSM trees + trees ADDED along the quays (OSM has none on this stretch; the photos do), same for lamps/posts
  * floating leaves on the water (Rafi's standing wish)
Light, exposure and grading: the niveau 4/5 pipeline (physical sky + sun, camera metering, AgX).
"""
import argparse
import json
import math
import pathlib
import random
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
for sub in ("street", "facade", "room", "lookdev", "materials", "aging"):
    sys.path.insert(0, str(ROOT / "tools" / sub))
import gevel  # noqa: E402
import street_props as sp  # noqa: E402
import build_street as bst  # noqa: E402
import bridge  # noqa: E402
import build_shed as bs  # noqa: E402
import matlib  # noqa: E402

# camera: (location, target, focal mm, roll) in local meters (origin = middle of the Reguliersgracht, x east, y north)
CAMS = {
    "brug": ((-2.5, 110.0, 2.55), (2.0, 0.0, 0.6), 35.0, -0.5),           # on the Herengracht bridge looking south
    "kade": ((-11.2, 82.0, 1.65), (-6.5, 30.0, 4.0), 24.0, 0.6),          # on the west quay looking south
    "keizersgracht": ((0.5, -6.0, 2.5), (-1.0, 100.0, 3.0), 35.0, 0.4),   # on Brug 39 looking north
    "brugzicht": ((-9.5, 21.0, 1.65), (0.5, -5.0, -0.2), 28.0, -0.5),     # on the west quay, the arch of Brug 39
    "detail": ((-9.8, 62.0, 1.3), (-8.2, 54.0, -0.9), 35.0, 0.8),       # looking down at the quay edge: leaves, water, wall
}


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="reguliersgracht")
    ap.add_argument("--cams", default=",".join(CAMS))
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--out", default=str(ROOT / "renders" / "niveau6"))
    ap.add_argument("--save", default=str(ROOT / "assets" / "scenes" / "reguliersgracht.blend"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    ap.add_argument("--seed", type=int, default=6)
    return ap.parse_args(argv)


# ---------------------------------------------------------------------------- materials


def background_wall():
    """Brick with a window grid (world-space UV: u along the wall, v = height): windows 1.6 m apart, a floor every
    3.1 m, white frames around dark glass. Only for 3DBAG walls that did not get a generated front."""
    m = bs.lib("baksteen", "Bag_wall", color=(0.66, 0.50, 0.44), dirt=0.4)
    nt = m.node_tree
    g = matlib.G(nt)
    uv = g.n("SeparateXYZ", {0: g.n("UVMap", uv_map="UVMap").outputs[0]})
    u, v = uv.outputs[0], uv.outputs[1]
    fu = g.math("FRACT", g.math("DIVIDE", u, 1.6))
    fv = g.math("FRACT", g.math("DIVIDE", g.math("SUBTRACT", v, 0.6), 3.1))
    win = g.math("MULTIPLY", g.math("MULTIPLY", g.math("GREATER_THAN", fu, 0.22), g.math("LESS_THAN", fu, 0.78)),
                 g.math("MULTIPLY", g.math("GREATER_THAN", fv, 0.30), g.math("LESS_THAN", fv, 0.86)))
    win = g.math("MULTIPLY", win, g.math("GREATER_THAN", v, 1.2))
    inner = g.math("MULTIPLY", g.math("MULTIPLY", g.math("GREATER_THAN", fu, 0.27), g.math("LESS_THAN", fu, 0.73)),
                   g.math("MULTIPLY", g.math("GREATER_THAN", fv, 0.34), g.math("LESS_THAN", fv, 0.82)))
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    col_in = b.inputs["Base Color"].links[0].from_socket
    col = g.mix(win, col_in, g.mix(inner, (0.75, 0.74, 0.70), (0.02, 0.025, 0.03)))
    g.feed(b.inputs["Base Color"], col)
    r_in = b.inputs["Roughness"].links[0].from_socket
    g.feed(b.inputs["Roughness"], g.mix(g.math("MULTIPLY", win, inner), r_in, 0.05, "FLOAT"))
    return m


def quay_wall():
    """Quay wall brick: dark and wet near the waterline, a green algae band just above it."""
    m = bpy.data.materials.get("Quay_brick")
    if m:
        return m
    m = bs.lib("baksteen", "Quay_brick", color=(0.50, 0.40, 0.38), dirt=0.7, wear=0.4)
    bs.masonry_layer(m)                       # lime bloom, leak streaks, smeared joints (niveau 4)

    def tide(g, col, rough, nrm):             # wet black-green band where the water level goes up and down
        z = g.n("SeparateXYZ", {0: g.n("NewGeometry").outputs["Position"]}).outputs[2]
        band = g.math("MULTIPLY", g.ramp(z, -0.55, -0.95), g.ramp(g.noise(g.n("NewGeometry").outputs["Position"], 2.0), 0.2, 0.5))
        col = g.mix(band, col, (0.018, 0.022, 0.012))
        return col, g.mix(band, rough, 0.3, "FLOAT"), nrm
    return bs.color_layer(m, tide)


# ---------------------------------------------------------------------------- geometry helpers


def poly_mesh(name, rings, z, mat, coll, depth=None, side_mat=None):
    """Polygon(s) with holes at height z (scanfill); depth > 0 extrudes it down (sides: quay walls / kerbs)."""
    bm = bmesh.new()
    for poly in rings:
        edges = []
        for ring in poly:
            vs = [bm.verts.new((x, y, z)) for x, y in ring[:-1]] if ring[0] == ring[-1] else \
                 [bm.verts.new((x, y, z)) for x, y in ring]
            edges += [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
        bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    if depth:
        top = list(bm.faces)
        ext = bmesh.ops.extrude_face_region(bm, geom=top)
        nv = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=(0, 0, -depth), verts=nv)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    o = bs.mesh_obj(name, bm, mat, coll)
    if side_mat is not None:
        o.data.materials.append(side_mat)
        for p in o.data.polygons:
            p.material_index = 1 if abs(p.normal.z) < 0.5 else 0
    return o


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def ring_list(polys):
    """All rings of [[outer, holes...], ...] with their bounding boxes (for in_rings / keep_off_water)."""
    out = []
    for poly in polys:
        for r in poly:
            r = [tuple(p[:2]) for p in r]
            if r[0] == r[-1]:
                r = r[:-1]
            if len(r) >= 3:
                out.append((r, min(p[0] for p in r), max(p[0] for p in r), min(p[1] for p in r), max(p[1] for p in r)))
    return out


def in_rings(x, y, rings):
    """Even-odd point-in-polygon over rings from ring_list (holes count as outside)."""
    c = False
    for r, x0, x1, y0, y1 in rings:
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        j = len(r) - 1
        for i in range(len(r)):
            (xi, yi), (xj, yj) = r[i], r[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
                c = not c
            j = i
    return c


def keep_off_water(pts, rings, min_d=1.6):
    """Niveau 7 (Rafi: "a tree sticks out of the quay edge"): move every point at least min_d m away from the water's
    edge, onto the land; drop it when that is impossible."""
    out = []
    for x, y in pts:
        best = None
        for r, x0, x1, y0, y1 in rings:
            if not (x0 - min_d <= x <= x1 + min_d and y0 - min_d <= y <= y1 + min_d):
                continue
            for i in range(len(r)):
                (ax, ay), (bx, by) = r[i], r[(i + 1) % len(r)]
                dx, dy = bx - ax, by - ay
                t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-9)))
                qx, qy = ax + t * dx, ay + t * dy
                d = math.hypot(x - qx, y - qy)
                if best is None or d < best[0]:
                    best = (d, qx, qy)
        wet = in_rings(x, y, rings)
        if best is None or (best[0] >= min_d and not wet):
            out.append((x, y))
            continue
        d, qx, qy = best
        if d < 1e-3:
            continue
        sg = -1.0 if wet else 1.0
        nx, ny = qx + sg * (x - qx) / d * min_d, qy + sg * (y - qy) / d * min_d
        if not in_rings(nx, ny, rings):
            out.append((nx, ny))
    return out


def roof_z(b, x, y):
    """Height of the 3DBAG roof of building b above (x, y): the highest roof face over that point, or None."""
    best = None
    for ring in b["roof"]:
        r = ring[:-1] if ring[0] == ring[-1] else ring
        if len(r) < 3:
            continue
        rr = [tuple(p[:2]) for p in r]
        if not in_rings(x, y, [(rr, min(p[0] for p in rr), max(p[0] for p in rr), min(p[1] for p in rr),
                                max(p[1] for p in rr))]):
            continue
        nx = sum((r[i][1] - r[i - 1][1]) * (r[i][2] + r[i - 1][2]) for i in range(len(r)))    # Newell normal
        ny = sum((r[i][2] - r[i - 1][2]) * (r[i][0] + r[i - 1][0]) for i in range(len(r)))
        nz = sum((r[i][0] - r[i - 1][0]) * (r[i][1] + r[i - 1][1]) for i in range(len(r)))
        if abs(nz) < 0.05 * math.sqrt(nx * nx + ny * ny + nz * nz + 1e-12):
            continue                                     # (near) vertical face: not a roof over this point
        cx, cy, cz = (sum(p[k] for p in r) / len(r) for k in range(3))
        z = cz - (nx * (x - cx) + ny * (y - cy)) / nz
        best = z if best is None else max(best, z)
    return best


def front_profile(b, f, inset=0.45, n=9):
    """The real roof just behind a front, sampled at n points along it (absolute local z, street = 0): tells whether
    the roof has its ridge across the front (a gable house) or along it (a cornice house) and how high it is."""
    (ax, ay), (bx, by) = f["a"], f["b"]
    L = math.hypot(bx - ax, by - ay)
    ix, iy = -(by - ay) / L, (bx - ax) / L          # outside is on the right of a -> b: inside is the left
    return [roof_z(b, ax + (bx - ax) * t + ix * inset, ay + (by - ay) * t + iy * inset)
            for t in (0.06 + 0.88 * k / (n - 1) for k in range(n))]


def clip_above(ring, zc):
    """The part of a planar polygon at or above height zc (Sutherland-Hodgman against one plane)."""
    out = []
    for i in range(len(ring)):
        p, q = ring[i], ring[(i + 1) % len(ring)]
        if p[2] >= zc:
            out.append(tuple(p))
        if (p[2] >= zc) != (q[2] >= zc):
            t = (zc - p[2]) / (q[2] - p[2])
            out.append(tuple(p[k] + t * (q[k] - p[k]) for k in range(3)))
    return out


def bag_building(b, wall_m, roof_m, flat_m, coll, skip_fronts, street0=False):
    """3DBAG LoD2.2 building part: roofs (sloped -> tiles, flat -> bitumen) and walls, minus the walls that a
    generated front replaces (every wall within 0.7 m of a front's base line and parallel to it)."""
    bm = bmesh.new()
    mats = {"wall": 0, "roof": 1, "flat": 2}
    for kind, rings in (("roof", b["roof"]), ("wall", b["walls"])):
        for ring in rings:
            ring = ring[:-1] if ring[0] == ring[-1] else ring
            if kind == "wall" and skip_fronts:
                near = [f for f in skip_fronts if any(seg_dist(p[:2], f["a"], f["b"]) < 0.7 for p in ring)]
                if near and all(any(seg_dist(p[:2], f["a"], f["b"]) < 0.7 for f in near) for p in ring):
                    if "top" not in near[0]:
                        continue
                    # niveau 7: keep what rises above the generated front (no hole between front and roof),
                    # moved back behind the front's thickness
                    (ax, ay), (bx, by) = near[0]["a"], near[0]["b"]
                    L = math.hypot(bx - ax, by - ay)
                    ix, iy = -(by - ay) / L * 0.36, (bx - ax) / L * 0.36
                    ring = [(p[0] + ix, p[1] + iy, p[2]) for p in clip_above(ring, max(f["top"] for f in near) - 0.05)]
                    if len(ring) < 3:
                        continue
            if kind == "wall" and street0 and -0.4 < b["ground"] < 2.0:
                # niveau 7: walls start 0.4 m under the street (3DBAG ground heights differ from our flat street)
                ring = [(p[0], p[1], -0.4) if p[2] <= b["ground"] + 0.05 else p for p in ring]
            vs = [bm.verts.new(p) for p in ring]
            if len(vs) < 3:
                continue
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            f.normal_update()
            k = kind
            if kind == "roof" and abs(f.normal.z) > 0.97:
                k = "flat"
            f.material_index = mats[k]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bs.uv_world(bm)
    me = bpy.data.meshes.new(b["id"])
    bm.to_mesh(me)
    bm.free()
    for m in (wall_m, roof_m, flat_m):
        me.materials.append(m)
    o = bpy.data.objects.new(b["id"], me)
    coll.objects.link(o)
    return o


def fit_front(f, rng, prof=None):
    """A niveau 5 spec fitted to a real front: width, storeys that add up to the eave, gable height from the roof.
    Niveau 7 (Rafi: "the roofs don't match the fronts"): with prof (front_profile, absolute z, the front standing on
    the street at z = 0) the front follows the real roof: a gable only where the roof's ridge runs back from the
    street (high in the middle, low at the ends), eave and gable height from that profile, and f["top"] = the front's
    highest point. Returns None where no plausible front fits (lower than 2 or higher than 6 storeys): the 3DBAG wall
    stays there."""
    W = f["width"]
    if prof is not None:
        vals = [v for v in prof if v is not None]
        if len(vals) < 0.6 * len(prof):
            return None
        k = len(prof)
        ev = [v for v in (prof[0], prof[1], prof[-2], prof[-1]) if v is not None] or vals
        ends = min(ev)
        mid = max([v for v in prof[k // 2 - 1:k // 2 + 2] if v is not None] or [min(vals)])
        gabled = mid - ends > 2.2 and mid >= max(vals) - 0.4
        f = dict(f, eave=ends if gabled else min(vals), peak=mid if gabled else min(vals), slanted=gabled)
        if not 2.8 <= f["eave"] <= 34.0:        # v2: 1 storey (shed, shop) up to 10 storeys (19th-century blocks)
            return None
        # a flat-roofed annex or shop extension lower than a storey gets a 3.9 m front: its top is a parapet
        eave = max(f["eave"], 3.9)
        f["eave"] = eave
    else:
        eave = min(max(f["eave"], 9.5), 19.5)          # 3-6 storeys (check_spec)
    n = max(1 if prof is not None else 3, min(10 if prof is not None else 6, round((eave - 3.7) / 3.05) + 1))
    wts = [1.0 - 0.04 * i for i in range(n - 1)]     # upper storeys slightly lower towards the top, summing to the eave
    floors = [round(eave, 2)] if n == 1 else [3.7] + [round((eave - 3.7) * w / sum(wts), 2) for w in wts]
    gh = f["peak"] - eave
    if f.get("slanted") and gh > 2.2:
        g = rng.choice(("trap", "hals", "klok", "tuit") if W < 6.0 else ("trap", "hals", "klok"))
    else:
        g = "lijst"
    s = gevel.random_spec(rng, gable=g)
    bays = 1 if W < 3.6 else (2 if W < 5.4 else (3 if W < 7.4 else 4))
    s.update(width=round(W, 2), floors=floors, bays=bays, body=False,
             win_w=math.floor(min(rng.uniform(1.05, 1.25), (W - (bays + 1) * gevel.PIER_MIN) / bays) * 100) / 100)
    if g != "lijst":
        s["gable_h"] = min(gh, 9.0 if prof is not None else 7.5)
        if prof is not None:
            s["plug"] = 3.0          # a short roof behind the gable, into the 3DBAG volume (gevel.build)
    s["chimney"] = False
    s["top"] = sum(floors) + s.get("gable_h", 0.42)
    return s


def place(objs, f, ground):
    """Turn a facade built at the origin (+x along it, facing -y) onto the real front a -> b (outside on the right)."""
    piv = objs[0].parent
    ax, ay = f["a"]
    bx, by = f["b"]
    piv.location = (ax, ay, ground)
    piv.rotation_euler.z = math.atan2(by - ay, bx - ax)


# ---------------------------------------------------------------------------- bridge


def arch_bridge(name, line, width, water_z, mats, coll):
    """Amsterdam canal bridge: brick barrel arch spanning the canal (profile extruded across the road width),
    blue-stone edges, klinker deck, green iron railings. line = the road over the bridge (OSM)."""
    a, b = Vector((*line[0], 0)), Vector((*line[-1], 0))
    d = (b - a)
    L = d.length
    d.normalize()
    n = Vector((-d.y, d.x, 0))
    span = max(L - 2.2, 4.0)
    hump = 0.9                                     # Amsterdam bridges rise ~1 m over the street
    spring = water_z + 0.15
    rise = min(span * 0.3, 0.35 + hump - 0.55 - spring)   # keep >= 0.55 m of brick and deck above the arch crown
    assert rise > 0.8, f"no room for an arch under {name}: rise {rise:.2f} m"
    prof = [(-L / 2 - 1.0, water_z - 0.6), (L / 2 + 1.0, water_z - 0.6), (L / 2 + 1.0, 0.35)]
    prof += [(L / 2 - L * t, 0.35 + hump * math.sin(math.pi * t)) for t in (0.2, 0.35, 0.5, 0.65, 0.8)]   # humped deck
    prof += [(-L / 2 - 1.0, 0.35)]
    bm = bmesh.new()
    mid = (a + b) / 2
    verts_a, verts_b = [], []
    # outer body (solid) with an arch hole: build as front/back faces from the profile minus the arch via boolean
    body_pts = prof
    for s_off in (-width / 2, width / 2):
        ring = [bm.verts.new(mid + d * x + n * s_off + Vector((0, 0, z))) for x, z in body_pts]
        (verts_a if s_off < 0 else verts_b).append(ring)
    ra, rb = verts_a[0], verts_b[0]
    bm.faces.new(ra[::-1])
    bm.faces.new(rb)
    k = len(ra)
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bs.uv_world(bm)
    o = bs.mesh_obj(name, bm, mats["brick"], coll)
    # arch hole: a half-cylinder-ish cutter along the canal
    cb = bmesh.new()
    seg = 24
    pts = [(-span / 2 + span * i / seg, spring + rise * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
    pts = [(-span / 2, water_z - 1.0)] + pts + [(span / 2, water_z - 1.0)]
    ra = [cb.verts.new(mid + d * x + n * (-width / 2 - 1) + Vector((0, 0, z))) for x, z in pts]
    rb = [cb.verts.new(mid + d * x + n * (width / 2 + 1) + Vector((0, 0, z))) for x, z in pts]
    cb.faces.new(ra[::-1])
    cb.faces.new(rb)
    for i in range(len(ra)):
        j = (i + 1) % len(ra)
        cb.faces.new((ra[i], ra[j], rb[j], rb[i]))
    cme = bpy.data.meshes.new(name + "_cut")
    cb.to_mesh(cme)
    cb.free()
    co = bpy.data.objects.new(name + "_cut", cme)
    coll.objects.link(co)
    mod = o.modifiers.new("Arch", "BOOLEAN")
    mod.operation, mod.object, mod.solver = "DIFFERENCE", co, "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me
    bpy.data.objects.remove(co)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bs.uv_world(bm)
    bm.to_mesh(o.data)
    bm.free()
    out = [o]
    # sandstone ring around the arch on both faces (the light band every Amsterdam bridge has), 30 cm deep
    for s_off in (-width / 2 - 0.03, width / 2 + 0.03):
        rb = bmesh.new()
        inner = [(-span / 2 + span * i / seg, spring + rise * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
        outer = [(x * (span / 2 + 0.55) / (span / 2), spring + (rise + 0.45) * math.sin(math.pi * i / seg))
                 for i, (x, _) in enumerate(inner)]
        thick = 0.12 if s_off > 0 else -0.12
        vi = [rb.verts.new(mid + d * x + n * s_off + Vector((0, 0, z))) for x, z in inner]
        vo = [rb.verts.new(mid + d * x + n * s_off + Vector((0, 0, z))) for x, z in outer]
        for i in range(seg):
            rb.faces.new((vi[i], vi[i + 1], vo[i + 1], vo[i]))
        ext = bmesh.ops.extrude_face_region(rb, geom=list(rb.faces))
        bmesh.ops.translate(rb, vec=n * thick, verts=[e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)])
        bmesh.ops.recalc_face_normals(rb, faces=rb.faces)
        bs.uv_world(rb)
        out.append(bs.mesh_obj(f"{name}_ring{s_off:.0f}", rb, mats["stone"], coll))
    # railings on both sides along the hump: posts every 1.25 m, top rail, middle rail (green cast iron)
    for s_off in (-width / 2 + 0.12, width / 2 - 0.12):
        rail_top, rail_mid = [], []
        steps = int((L + 2) / 1.25)
        for i in range(steps + 1):
            x = -L / 2 - 1.0 + (L + 2.0) * i / steps
            t = (x + L / 2) / L
            zdeck = 0.35 + (0.9 * math.sin(math.pi * min(max(t, 0), 1)) if 0 <= t <= 1 else 0.0)
            p = mid + d * x + n * s_off
            rail_top.append((p.x, p.y, zdeck + 1.0, 0.03))
            rail_mid.append((p.x, p.y, zdeck + 0.45, 0.018))
            out.append(sp._curve(f"{name}_post{i}_{s_off:.0f}", [[(p.x, p.y, zdeck, 0.028), (p.x, p.y, zdeck + 1.0, 0.025)]],
                                 mats["rail"], coll))
        out.append(sp._curve(f"{name}_rail_{s_off:.0f}", [rail_top, rail_mid], mats["rail"], coll, res=3))
        # balusters every 12 cm between the rails (the dense cast-iron fence of the photos)
        bal = []
        nb = int((L + 2.0) / 0.12)
        for i in range(nb + 1):
            x = -L / 2 - 1.0 + (L + 2.0) * i / nb
            t = (x + L / 2) / L
            zdeck = 0.35 + (0.9 * math.sin(math.pi * min(max(t, 0), 1)) if 0 <= t <= 1 else 0.0)
            p = mid + d * x + n * s_off
            bal.append([(p.x, p.y, zdeck + 0.08, 0.009), (p.x, p.y, zdeck + 0.98, 0.009)])
        out.append(sp._curve(f"{name}_balusters_{s_off:.0f}", bal, mats["rail"], coll, res=1))
    return out


# ---------------------------------------------------------------------------- floating leaves


def floating_leaves(water_rings, water_z, coll, rng, n=450, mats=None):
    """Fallen leaves on the canal (Rafi's wish): 7-11 cm leaf quads lying on the water, gathered by the wind along the
    quay walls and behind bridge piers (more near the edge), some half under water (darker, see-through)."""
    mats = mats or []
    for k in range(8 if not mats else 0):
        m = bs.image_material(f"Leaf_fallen_{k}", f"leaf_fallen_{k}.png", 0.35)
        nt = m.node_tree
        tex = next(nd for nd in nt.nodes if nd.type == "TEX_IMAGE")
        bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
        out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(bsdf.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        mats.append(m)
    from mathutils.geometry import intersect_point_tri_2d  # noqa: F401  (kept simple: rejection sampling below)
    polys = [r[0] for r in water_rings]
    xs = [p[0] for r in polys for p in r]
    ys = [p[1] for r in polys for p in r]

    def inside(x, y):
        c = False
        for ring in polys:
            j = len(ring) - 1
            for i in range(len(ring)):
                (xi, yi), (xj, yj) = ring[i], ring[j]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
                    c = not c
                j = i
        return c

    def edge_dist(x, y):
        return min(seg_dist((x, y), r[i], r[(i + 1) % len(r)]) for r in polys for i in range(len(r)))

    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    placed = 0
    tries = 0
    while placed < n and tries < n * 60:
        tries += 1
        x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
        if not inside(x, y):
            continue
        dd = edge_dist(x, y)
        if rng.random() > 0.25 + 0.75 * math.exp(-dd / 1.8):   # spread over the canal, piled up along the walls
            continue
        s = rng.uniform(0.09, 0.15)    # elm and plane-tree leaves, 9-15 cm
        a = rng.uniform(0, 2 * math.pi)
        z = water_z + 0.026 - (0.01 if rng.random() < 0.2 else 0.0)   # above the ripple crests (+-2 cm)
        c, sn = math.cos(a), math.sin(a)
        curled_leaf(bm, uvl, x, y, z, s, a, rng.uniform(0.0, 0.25), rng.randrange(8))
        placed += 1
    me = bpy.data.meshes.new("Leaves_floating")
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new("Leaves_floating", me)
    coll.objects.link(o)
    o.visible_shadow = False
    print(f"[real] {placed} floating leaves")
    return o




def curled_leaf(bm, uvl, x, y, z, s, a, curl, mat):
    """One leaf as a 4x3 grid: the sides curl up (dry leaves roll along the midrib), the tip and stalk lift a little,
    so leaves catch light and cast tiny shadows instead of being flat stickers."""
    c, sn = math.cos(a), math.sin(a)
    nu, nv = 6, 4          # niveau 7: finer and smooth-shaded (Rafi: "fold lines" on the 4x3 flat-shaded leaves)
    grid = []
    for i in range(nu + 1):
        row = []
        for j in range(nv + 1):
            u, v = i / nu - 0.5, j / nv - 0.5
            h = curl * s * (4 * v * v) + 0.15 * curl * s * (4 * u * u)
            row.append(bm.verts.new((x + (u * c - v * sn) * s, y + (u * sn + v * c) * s, z + h)))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = mat
            f.smooth = True
            for lp, (di, dj) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                lp[uvl].uv = ((i + di) / nu, (j + dj) / nv)


def street_leaves(land_rings, trees, coll, rng, per_tree=60, water=None):
    """Fallen leaves on the street: dense under every tree (6 m around it), thinning out, drifted against kerbs and
    walls; brown and yellow (late autumn/winter), lying flat with a little curl."""
    mats = [bpy.data.materials[f"Leaf_fallen_{k}"] for k in range(8)]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    n = 0
    for tx, ty in trees:
        for _ in range(per_tree):
            r = abs(rng.gauss(0, 2.5))
            a = rng.uniform(0, 2 * math.pi)
            x, y = tx + r * math.cos(a), ty + r * math.sin(a)
            if water is not None and in_rings(x, y, water):
                continue           # niveau 7: no leaves hanging at street level over the canal (Rafi's screenshot)
            s = rng.uniform(0.09, 0.15)
            t = rng.uniform(0, 2 * math.pi)
            c, sn = math.cos(t), math.sin(t)
            z = 0.004 + rng.uniform(0, 0.004)
            # dry leaves on the ground curl up more than wet ones on the water; mostly yellow and brown
            curled_leaf(bm, uvl, x, y, z, s, t, rng.uniform(0.05, 0.3), rng.choice((1, 2, 3, 3, 4, 5, 5, 7)))
            n += 1
    me = bpy.data.meshes.new("Leaves_street")
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new("Leaves_street", me)
    coll.objects.link(o)
    print(f"[real] {n} leaves on the street")
    return o


# ---------------------------------------------------------------------------- round 2: nothing is perfect


def roughen_water(m):
    """Canal water is not a clean mirror: wind gusts make matte patches next to glassy calm ones, a thin film of dust and
    pollen dulls it near the walls and in corners, the colour drifts between green-brown and grey-brown."""
    nt = m.node_tree
    g = matlib.G(nt)
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    pos = g.n("NewGeometry").outputs["Position"]
    gust = g.ramp(g.noise(pos, 0.06, detail=3.0), 0.35, 0.75)                     # 10-20 m wind patches
    film = g.ramp(g.noise(pos, 0.6, detail=5.0, rough=0.6), 0.45, 0.75)           # dust/pollen film, metres
    rough = g.math("ADD", g.math("ADD", 0.015, g.math("MULTIPLY", gust, 0.05)), g.math("MULTIPLY", film, 0.18))
    g.feed(b.inputs["Roughness"], rough)
    # N6 r3: murkier - more light comes back out of the water (brown-green suspended silt), bigger dull patches
    tint = g.mix(g.ramp(g.noise(pos, 0.15, detail=2.0), 0.3, 0.7), (0.028, 0.026, 0.014), (0.040, 0.030, 0.016))
    g.feed(b.inputs["Base Color"], g.mix(film, tint, (0.07, 0.065, 0.05)))
    # gusts also make the ripples stronger: scale the existing bump
    bump = next(n for n in nt.nodes if n.type == "BUMP")
    g.feed(bump.inputs["Strength"], g.math("ADD", 0.04, g.math("MULTIPLY", gust, 0.16)))
    return m


def debris(water_rings, water_z, coll, rng, n=160):
    """Floating rubbish that every canal has: twigs, a few plastic bottles and cups, foam/scum strips along the walls."""
    polys = [r[0] for r in water_rings]
    twig = bs.simple("Twig", (0.08, 0.06, 0.04), 0.8, noise=0.3, scale=60)
    plastic = [bs.simple(f"Plastic_{k}", c, 0.25) for k, c in enumerate(((0.7, 0.72, 0.75), (0.05, 0.25, 0.08),
                                                                          (0.6, 0.05, 0.04), (0.85, 0.85, 0.8)))]
    foam = bs.simple("Scum", (0.32, 0.30, 0.25), 0.9)
    nt = foam.node_tree
    g = matlib.G(nt)
    pos = g.n("NewGeometry").outputs["Position"]
    a = g.ramp(g.noise(pos, 6.0, detail=6.0, rough=0.7), 0.55, 0.7)
    b = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    mix = g.n("MixShader", {0: a, 1: g.n("BsdfTransparent").outputs[0], 2: b.outputs[0]})
    out = next(nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL")
    nt.links.new(mix.outputs[0], out.inputs["Surface"])

    def inside(x, y):
        c = False
        for ring in polys:
            j = len(ring) - 1
            for i in range(len(ring)):
                (xi, yi), (xj, yj) = ring[i], ring[j]
                if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
                    c = not c
                j = i
        return c
    xs = [p[0] for r in polys for p in r]
    ys = [p[1] for r in polys for p in r]
    objs, k, tries = [], 0, 0
    while k < n and tries < n * 50:
        tries += 1
        x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
        if not inside(x, y):
            continue
        r = rng.random()
        if r < 0.75:     # twig 15-60 cm
            ln = rng.uniform(0.15, 0.6)
            a = rng.uniform(0, math.pi)
            o = sp._curve(f"Twig_{k}", [[(x, y, water_z + 0.024, 0.006), (x + ln * math.cos(a), y + ln * math.sin(a),
                                                                            water_z + 0.023, 0.004)]], twig, coll, res=1)
        elif r < 0.85:   # bottle lying in the water, half under
            o = bs.lathe(f"Bottle_{k}", [(0, 0), (0.035, 0.0), (0.037, 0.18), (0.015, 0.24), (0.014, 0.27), (0, 0.27)],
                         rng.choice(plastic), (x, y, water_z + 0.03), segs=16, coll=coll)
            o.rotation_euler = (math.radians(90), 0, rng.uniform(0, 6.28))
        else:            # foam/scum patch, 0.5-2 m, irregular (alpha from noise)
            s = rng.uniform(0.5, 2.0)
            bm = bmesh.new()
            vs = [bm.verts.new((x + dx * s, y + dy * s * 0.4, water_z + 0.022)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            bm.faces.new(vs)
            o = bs.mesh_obj(f"Scum_{k}", bm, foam, coll)
            o.visible_shadow = False
        objs.append(o)
        k += 1
    print(f"[real] {k} pieces of floating debris")
    return objs


def roughen_street(m):
    """Klinkers that carried a city for decades: sunken and humped patches (low bump), darker damp/oil patches, chewing
    gum spots, sand bleached joints; lighter wheel tracks."""
    def fn(g, col, rough, nrm):
        pos = g.n("NewGeometry").outputs["Position"]
        sag = g.noise(pos, 0.35, detail=3.0)                       # a few cm over metres: the bump does that
        nrm = g.n("Bump", {"Height": sag, "Strength": 0.35, "Distance": 0.06, "Normal": nrm}).outputs[0]
        damp = g.ramp(g.noise(pos, 0.9, detail=5.0, rough=0.6), 0.6, 0.78)
        col = g.mix(g.math("MULTIPLY", damp, 0.5), col, g.n("VectorMath", {0: col, "Scale": 0.55}, operation="SCALE").outputs[0])
        rough = g.mix(damp, rough, 0.45, "FLOAT")
        gum = g.ramp(g.n("TexVoronoi", {"Vector": pos, "Scale": 9.0}).outputs["Distance"], 0.03, 0.0)
        gum = g.math("MULTIPLY", gum, g.ramp(g.noise(pos, 30.0), 0.62, 0.66))
        col = g.mix(gum, col, (0.12, 0.12, 0.11))
        return col, rough, nrm
    return bs.color_layer(m, fn)


# ---------------------------------------------------------------------------- main


def main():
    a = parse()
    scene = json.loads((ROOT / "assets" / "street" / a.name / "scene.json").read_text(encoding="utf-8"))
    sc = bst.setup(a)
    coll = sc.collection
    rng = random.Random(a.seed)
    gmats = gevel.materials()
    pmats = sp.materials()
    wz = scene["water_z"]

    # buildings: 3DBAG volumes, generated fronts on the focus canal
    wall_m, roof_m = background_wall(), gmats["roof"]
    flat_m = bs.simple("Roof_bitumen", (0.05, 0.05, 0.05), 0.85, noise=0.2, scale=4.0)
    n_front = 0
    for b in scene["buildings"]:
        fronts = []
        for f in b["fronts"]:
            lod = 0 if f["focus"] else 2
            mx, my = (f["a"][0] + f["b"][0]) / 2, (f["a"][1] + f["b"][1]) / 2
            if lod == 2 and math.hypot(mx, my * 0.6) > 110:   # far away: the window-pattern wall is enough
                continue
            k = math.ceil(f["width"] / 8.4)            # very wide fronts: 2-3 houses side by side (max 8.4 m each)
            ax, ay = f["a"]
            bx, by = f["b"]
            for i in range(k):
                sub = dict(f, a=(ax + (bx - ax) * i / k, ay + (by - ay) * i / k),
                           b=(ax + (bx - ax) * (i + 1) / k, ay + (by - ay) * (i + 1) / k), width=f["width"] / k)
                if sub["width"] < 4.4:
                    continue
                s = fit_front(sub, rng)
                s.update(age=rng.uniform(0.6, 1.0), dirt=rng.uniform(0.5, 0.9), wear=rng.uniform(0.3, 0.6))
                try:
                    gevel.check_spec(s)
                except ValueError as e:
                    print("[real] skip front", b["id"], e)
                    continue
                objs = gevel.build(s, x0=0.0, lod=lod, mats=gmats, coll=coll)
                place(objs, sub, b["ground"])
                fronts.append(sub)
                n_front += 1
        bag_building(b, wall_m, roof_m, flat_m, coll, fronts)
    print(f"[real] {len(scene['buildings'])} 3DBAG building parts, {n_front} generated fronts", flush=True)

    # ground: land (extruded down to below the water: the quay walls), sidewalks, water
    klinkers = roughen_street(bs.lib("klinkers_oud", "Real_klinkers", dirt=0.75, wear=0.55))
    tiles = bs.lib("stoeptegels", "Real_tiles", dirt=0.45, wear=0.3)
    poly_mesh("Land", scene["land"], 0.0, klinkers, coll, depth=-wz + 1.5, side_mat=quay_wall())
    poly_mesh("Sidewalks", scene["sidewalks"], 0.12, tiles, coll, depth=0.14)
    water_m = bpy.data.materials.get("Canal_water")
    if water_m is None:
        bst.ground(coll, 10.0)                       # creates the canal water material (and a dummy quay we remove)
        for nm in ("Quay", "Quay_edge", "Water", "Far_wall", "Far_bank", "Kerb", "Algae_near", "Algae_far"):
            o = bpy.data.objects.get(nm)
            if o:
                bpy.data.objects.remove(o)
        water_m = bpy.data.materials["Canal_water"]
    xs = [p[0] for r in scene["water"] for p in r[0]]
    ys = [p[1] for r in scene["water"] for p in r[0]]
    w = bpy.data.objects.new("Water", bpy.data.meshes.new("Water"))
    coll.objects.link(w)
    oc = w.modifiers.new("Ocean", "OCEAN")
    tiles_x, tiles_y = int((max(xs) - min(xs)) / 25) + 1, int((max(ys) - min(ys)) / 25) + 1
    oc.geometry_mode, oc.resolution, oc.spatial_size, oc.repeat_x, oc.repeat_y = "GENERATE", 12, 25, tiles_x, tiles_y
    oc.wind_velocity, oc.wave_scale, oc.choppiness, oc.random_seed, oc.time = 2.0, 0.02, 0.5, 7, 3.0
    w.location = (min(xs) + 12.5, min(ys) + 12.5, wz)
    w.data.materials.append(water_m)
    roughen_water(water_m)
    floating_leaves(scene["focus_water"], wz, coll, rng, n=9000)
    street_leaves(scene["land"], scene["added"]["trees"], coll, rng, per_tree=150)
    debris(scene["focus_water"], wz, coll, rng)

    # bridges
    bmats = dict(brick=quay_wall(), rail=bs.simple("Rail_green", (0.03, 0.08, 0.06), 0.4, noise=0.1, scale=10.0),
                 stone=gmats["stone"])
    for k, r in enumerate(scene["roads"]):
        if r["bridge"] and len(r["line"]) >= 2:
            bridge.build(f"Bridge_{k}", r["line"], r["width"] + 2.0, wz, coll, rng)     # round 4: the bridge generator

    # trees, lamps, posts (OSM + added along the quays), bikes against trees and railings
    trees = list(scene["trees"])
    for x, y in scene["added"]["trees"]:
        if rng.random() < 0.22:                     # gaps: a felled tree, a car park entrance
            continue
        trees.append((x + rng.uniform(-1.2, 1.2), y + rng.uniform(-1.2, 1.2)))
    for k, (x, y) in enumerate(trees):
        sp.tree(f"Elm_{k}", (x, y, 0.0), rng, pmats, coll)
    for k, (x, y) in enumerate(scene["lamps"] + scene["added"]["lamps"]):
        sp.lamp_post(f"Lamp_{k}", (x, y, 0.0), pmats, coll)
    # no posts at the water's edge (this quay has parked cars there, not bollards); bikes against the trees instead
    for k, (x, y) in enumerate(scene["bollards"]):
        sp.bollard(f"Post_{k}", (x, y, 0.0), pmats, coll)
    # bikes lean against a tree: parked 0.55 m from the trunk centre, frame parallel to the trunk side (tangent),
    # never inside another tree, lamp post or another bike (N6 r4: bikes stood in trees - they used the un-jittered
    # tree positions)
    obstacles = [(tx, ty, 0.45) for tx, ty in trees] + [(lx, ly, 0.25) for lx, ly in scene["lamps"] + scene["added"]["lamps"]]
    nb = 0
    for k, (tx, ty) in enumerate(trees):
        if rng.random() > 0.45:
            continue
        for _ in range(12):
            ang = rng.uniform(0, 2 * math.pi)
            bx, by = tx + 0.55 * math.cos(ang), ty + 0.55 * math.sin(ang)
            yaw = ang + math.pi / 2                       # frame tangent to the trunk
            pts = [(bx + d * math.cos(yaw), by + d * math.sin(yaw)) for d in (-0.95, -0.5, 0.0, 0.5, 0.95)]
            clear = all(math.hypot(px - ox, py - oy) > orad + 0.12 for px, py in pts for ox, oy, orad in obstacles
                        if (ox, oy) != (tx, ty)) and all(math.hypot(px - tx, py - ty) > 0.42 for px, py in pts)
            if clear:
                break
        else:
            continue
        col = rng.choice(((0.02, 0.02, 0.02),) * 4 + ((0.25, 0.03, 0.02), (0.05, 0.10, 0.20), (0.55, 0.50, 0.40)))
        lean = rng.uniform(6, 10)
        sp.bike(f"Bike_{k}", (bx, by, 0.0), yaw, lean, col, pmats, coll, rng)
        obstacles += [(px, py, 0.3) for px, py in pts]
        nb += 1
    print(f"[real] {nb} bikes, none inside a tree or post")

    pathlib.Path(a.save).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=a.save)
    print("[real] saved", a.save, flush=True)

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    nrng = __import__("numpy").random.default_rng(7)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    for name in a.cams.split(","):
        loc, tgt, focal, roll = CAMS[name]
        bst.camera(sc, name, loc, tgt, focal, roll=roll)
        bst.render(sc, name, out, nrng, a.look, dict(street=a.name, cam=name))


if __name__ == "__main__":
    main()
