"""29-12: every real-brand car in the Wereld (tag leven) becomes one of our brand-free cars (tools/unreal/autos_ombouwen.py), on the same spot.
The actor stays, so its place, streaming and sequence stay; only its mesh, colour and plate change, and it gets its windows as a second actor.
  LAB_KETEN=wereld_autos python tools/unreal/run_ue.py keten "Keten" "x" ... wereld_keten.py      without LAB_SAVE=1: only the list
Again on a done map: does nothing (no old cars left). Drissi cars (tag drissi) are left alone, but nothing is parked into them.
LAB_TEGELS=1: the cars and lorries that are baked into the tiles of the halls (tools/facade/hallen2.py) are cut out of them and become loose ones too.
  python tools/unreal/wereld_autos.py      self-check of the choosing, without Unreal"""
import collections
import json
import math
import os
import pathlib
import random

OLD = ("kever", "volvo_s90", "busje", "vwbus", "audi_q8")
SIZES = json.loads((pathlib.Path(__file__).resolve().parents[2] / "assets/life/city_sample_maten.json").read_text(encoding="utf-8"))
VEH = dict(gezinsbus="vehicle01_Van", gezinsauto="vehicle02_Car", sedan_groot="vehicle03_Car", pickup="vehicle04_Truck", suv="vehicle05_Car", sportauto="vehicle06_Car",
           sedan="vehicle07_Car", bezorgbus="vehicle09_Van", taxi="vehicle12_Car", trekker="vehicle08_Truck", stadsbus="vehicle10_Bus", vuilniswagen="vehicle11_Truck")
# how often in a Dutch street: small and family cars, now and then the rest. Lorries, bus and dustcart do not fit a parking bay: they get places of their own (still to do)
SHARE = dict(sedan=26, suv=24, gezinsauto=17, gezinsbus=14, sedan_groot=6, bezorgbus=5, pickup=3, sportauto=3, taxi=2)
WAS_VAN = dict(SHARE, bezorgbus=22, gezinsbus=30, pickup=6)
# Dutch streets: mostly grey, black and white (paint = place in Epic's colour strip)
PAINT = [(.64, 27), (.43, 23), (.035, 19), (.2, 13), (.79, 10), (.855, 5), (.95, 2), (.91, 1)]
# the long ones do not fit a parking bay: the city bus at both bus stops (city_scene2.py, shelters), the dustcart along the kerb of a wide road in the
# industrial estate. City metres and radians; each lies on the asphalt of grond3.json over its whole length
PLACES = [("stadsbus", 105.57, -479.3, -1.5408), ("stadsbus", 113.79, 609.05, 1.5333), ("vuilniswagen", 983.9, -332.2, -1.589),
          ("trekker", 650.15, -816.38, .052), ("oplegger", 650.15, -816.38, .052)]      # coupled: they share their origin
FIXED = dict(bezorgbus=.035, taxi=.2)


def outline(model, x, y, yaw, room=0):
    """Corners on the ground in cm; without mirrors (they fold over the kerb), with room to all sides."""
    v = SIZES[VEH[model]] if model in VEH else dict(min=(-250, -95), max=(250, 95))
    half = min(v["max"][1], 100 if model != "bezorgbus" else 115) - 10 + room
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((v["min"][0] - room, -half), (v["max"][0] + room, -half), (v["max"][0] + room, half), (v["min"][0] - room, half))]


def overlap(p, q):
    for box in (p, q):
        for i in range(2):
            ax, ay = box[i + 1][0] - box[i][0], box[i + 1][1] - box[i][1]
            a, b = [x * ax + y * ay for x, y in p], [x * ax + y * ay for x, y in q]
            if max(a) <= min(b) or max(b) <= min(a):
                return False
    return True


def choose(cars, others=(), seed=2912):
    """cars: (old model, x, y, yaw). A new model for each that touches no neighbour; the shortest one where nothing else fits."""
    rnd, got = random.Random(seed), []
    done = [outline("drissi", *o) for o in others]
    near = collections.defaultdict(list)
    for b in done:
        near[round(b[0][0] / 2000), round(b[0][1] / 2000)].append(b)
    # first every place gets the shortest car, so a long one never takes the bay next to it
    base = [outline("sedan", *c[1:]) for c in cars]
    grid = collections.defaultdict(list)
    for i, c in enumerate(cars):
        grid[round(c[1] / 1500), round(c[2] / 1500)].append(i)
    for i, (old, x, y, yaw) in enumerate(cars):
        k = round(x / 1500), round(y / 1500)
        mates = [j for a in (-1, 0, 1) for b in (-1, 0, 1) for j in grid[k[0] + a, k[1] + b] if j != i]
        n = round(x / 2000), round(y / 2000)
        walls = [base[j] for j in mates] + [b for a in (-1, 0, 1) for c in (-1, 0, 1) for b in near[n[0] + a, n[1] + c]]
        # two neighbours of one make look copied: a model that stands next door counts for a quarter
        beside = {got[j] for j in mates if j < i and math.hypot(cars[j][1] - x, cars[j][2] - y) < 800}
        left = {m: w / (4 if m in beside else 1) for m, w in (WAS_VAN if old in ("busje", "vwbus") else SHARE).items()}
        while True:
            m = rnd.choices(list(left), left.values())[0]
            if not any(overlap(outline(m, x, y, yaw, 15), w) for w in walls):
                break
            del left[m]
            if not left:
                m = "sedan"
                break
        got.append(m)
        base[i] = outline(m, x, y, yaw)
    return got


def look(model, rnd):
    return (FIXED.get(model) or rnd.choices([p for p, _ in PAINT], [w for _, w in PAINT])[0]), (28 + rnd.randrange(4) if model == "taxi" else rnd.randrange(28))


def clusters(tri, step=10):
    """tri: n x 3 x 3 in cm. Groups of triangles that touch each other seen from above, as index arrays."""
    import numpy as np
    cell, up = {}, list(range(len(tri)))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for i, t in enumerate(tri[:, :, :2]):
        n = min(200, int(np.ptp(t, axis=0).max() // step) + 1)      # points all over the triangle, a big panel has corners only
        a, b = [v.ravel() for v in np.meshgrid(np.arange(n + 1) / n, np.arange(n + 1) / n)]
        a, b = a[a + b <= 1.0001], b[a + b <= 1.0001]
        for c in {tuple(q) for q in np.floor((t[0] + a[:, None] * (t[1] - t[0]) + b[:, None] * (t[2] - t[0])) / step).astype(int).tolist()}:
            j = cell.setdefault(c, i)
            if j != i:
                up[root(i)] = root(j)
    for (x, y), i in cell.items():
        for c in ((x + 1, y), (x, y + 1), (x + 1, y + 1), (x + 1, y - 1)):
            if c in cell:
                up[root(i)] = root(cell[c])
    out = collections.defaultdict(list)
    for i in range(len(tri)):
        out[root(i)].append(i)
    return [np.array(v) for v in out.values()]


def rectangle(p):
    """The tightest rectangle round points on the ground: middle, yaw of its long side, half length, half width."""
    import numpy as np
    best = None
    for d in np.arange(0, 180, .5):
        c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
        u, v = p[:, 0] * c + p[:, 1] * s, p[:, 1] * c - p[:, 0] * s
        a, b = np.ptp(u) / 2, np.ptp(v) / 2
        if a >= b and (best is None or a * b < best[0]):
            mu, mv = u.min() + a, v.min() + b
            best = a * b, (mu * c - mv * s, mu * s + mv * c), float(d), a, b
    return best[1:]


def whole(tri, groups):
    """Some cars fall apart in a front and a tail (their sills are in another slot): pieces that fit in one car together are one car.
    Two cars never do, not even bumper to bumper."""
    import numpy as np
    turn = np.radians(np.arange(0, 360, 5))
    way = np.stack([np.cos(turn), np.sin(turn)])

    def rim(p):      # the outermost points are enough for a rectangle
        return p[np.unique((p @ way).argmax(0))]
    got = [(g, rim(tri[g].reshape(-1, 3)[:, :2])) for g in groups]
    i = 0
    while i < len(got):
        for j in range(i + 1, len(got)):
            if np.hypot(*(got[i][1].mean(0) - got[j][1].mean(0))) < 450:
                p = rim(np.concatenate([got[i][1], got[j][1]]))
                _, _, a, b = rectangle(p)
                # a long piece spans the car already: what makes it wider is the mirror of its neighbour
                span = [w for h, w in (rectangle(got[i][1])[2:], rectangle(got[j][1])[2:]) if h > 180]
                if a < 260 and b < min([125] + [w + 10 for w in span]):
                    got[i] = np.concatenate([got[i][0], got[j][0]]), p
                    del got[j]
                    i = -1      # it grew: look again from the start
                    break
        i += 1
    return [g for g, _ in got]


def inside(p, box, room=3):
    import numpy as np
    (x, y), yaw, a, b = box
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    dx, dy = p[..., 0] - x, p[..., 1] - y
    return (np.abs(dx * c + dy * s) <= a + room) & (np.abs(dy * c - dx * s) <= b + room)


_ground = {}


def bvh(dm):
    import unreal
    got = unreal.GeometryScript_MeshSpatial.build_bvh_for_mesh(dm)
    return next(o for o in (got if isinstance(got, tuple) else (got,)) if isinstance(o, unreal.GeometryScriptDynamicMeshBVH))


def below(dm, tree, x, y):
    """Height of the first surface under 2 m there, None without one."""
    import unreal
    got = unreal.GeometryScript_MeshSpatial.find_nearest_ray_intersection_with_mesh(
        dm, tree, unreal.Vector(x, y, 200), unreal.Vector(0, 0, -1), unreal.GeometryScriptSpatialQueryOptions())
    hit = next(o for o in got if isinstance(o, unreal.GeometryScriptRayHitResult))
    return 200 - hit.get_editor_property("ray_parameter") if hit.get_editor_property("hit") else None


def paving(dm, tree, mid, yaw, wide):
    """Height of the paving beside a car that is part of the tile."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    z = [below(dm, tree, mid[0] + u * c - v * s, mid[1] + u * s + v * c) for u in (-120, 0, 120) for v in (-wide - 17, wide + 17)]
    return min((v for v in z if v is not None and v > -20), default=None)


def street(x, y):
    """Height of the street there, read from the ground tile itself: right after loading the map a trace falls through the streets (their
    collision is not built yet) down to the water, 107 cm too low."""
    z = [(below(dm, tree, x - a.get_actor_location().x, y - a.get_actor_location().y), a.get_actor_location().z)
         for a, dm, tree in _ground_of(f"{math.floor(x / 10000)}_{math.floor(-y / 10000)}")]
    return max((v + q for v, q in z if v is not None), default=None)


def _ground_of(k):
    import unreal
    if not _ground:
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
            sm = a.static_mesh_component.static_mesh if isinstance(a, unreal.StaticMeshActor) else None
            if sm and sm.get_name().startswith("SM_tile_") and sm.get_name().endswith("_grond"):
                _ground[sm.get_name()[8:-6]] = [a, sm, None]
    g = _ground.get(k)
    if not g:
        return []
    if g[2] is None:
        g[2] = unreal.DynamicMesh()
        unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(g[1], g[2], unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                                                      unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
        g.append(bvh(g[2]))
    return [(g[0], g[2], g[3])]


def check():
    row = [("volvo_s90", 560 * i, 0, 180 * (i % 2)) for i in range(40)] + [("busje", 0, 5000 + 250 * i, 0) for i in range(40)]
    got = choose(row)
    boxes = [outline(m, *r[1:]) for m, r in zip(got, row)]
    assert not any(overlap(boxes[i], boxes[j]) for i in range(80) for j in range(i))
    assert len(set(got[:40])) >= 5, got[:40]
    assert overlap(outline("sedan", 0, 0, 0), outline("sedan", 100, 100, 45)) and not overlap(outline("sedan", 0, 0, 0), outline("sedan", 0, 230, 0))
    try:
        import numpy as np
    except ImportError:
        return collections.Counter(got)
    def slab(x, y, yaw, a, b):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        q = [(x + u * c - v * s, y + u * s + v * c, 50) for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))]
        return [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    want = [(0, 0, 91, 230, 90), (250, 10, 88, 230, 90), (3000, 500, 30, 800, 128)]      # two cars in bays 2.5 m wide, a lorry
    tri = np.array([t for w in want for t in slab(*w)], float)
    found = clusters(tri)
    assert len(found) == 3, len(found)
    for w, g in zip(want, sorted(found, key=lambda g: g[0])):
        (x, y), yaw, a, b = rectangle(tri[g].reshape(-1, 3))
        assert abs(x - w[0]) + abs(y - w[1]) < 1 and abs(yaw - w[2]) < 1 and abs(a - w[3]) < 2 and abs(b - w[4]) < 2, (x, y, yaw, a, b)
    # nose and tail of a car apart, and its neighbour in the next bay
    tri = np.array(slab(0, 0, 0, 185, 110) + slab(248, 0, 0, 40, 100) + slab(0, 250, 0, 195, 80) + slab(60, 140, 0, 15, 5), float)
    size = sorted(tuple(round(v) for v in rectangle(tri[g].reshape(-1, 3))[2:]) for g in whole(tri, clusters(tri)))
    assert size == [(15, 5), (195, 80), (236, 110)], size
    return collections.Counter(got)


def main():
    import unreal
    V, R = unreal.Vector, unreal.Rotator
    save = bool(os.environ.get("LAB_SAVE"))
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    def mesh(model, part, must=True):
        p = f"/Game/Life/CarsLean/{model}/SM_{model}_{part}"
        m = unreal.load_asset(p) if unreal.EditorAssetLibrary.does_asset_exist(p) else None
        assert m or not must, p
        return m

    def dress(a, sm, paint, nr):
        c = a.static_mesh_component
        c.set_editor_property("override_materials", [])      # the old MI_CarPaint per slot
        c.set_static_mesh(sm)
        c.set_default_custom_primitive_data_float(0, paint)
        c.set_default_custom_primitive_data_float(8, nr)

    def windows(a, model, label):
        g = eas.spawn_actor_from_object(mesh(model, "glass"), a.get_actor_location(), a.get_actor_rotation())
        g.tags = ["leven"]
        g.set_actor_scale3d(a.get_actor_scale3d())
        g.set_actor_label(label + "_glas")
        g.set_folder_path(a.get_folder_path())
        c = g.static_mesh_component
        c.set_mobility(a.static_mesh_component.get_editor_property("mobility"))
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("ld_max_draw_distance", 20000.0)      # see-through is dear, and nobody sees a missing pane at 200 m
        g.attach_to_actor(a, "", *[unreal.AttachmentRule.KEEP_WORLD] * 3, False)

    def tiles():
        import re
        import numpy as np
        sel, gq, tri_t = unreal.GeometryScript_MeshSelection, unreal.GeometryScript_MeshQueries, unreal.GeometryScriptMeshSelectionType.TRIANGLES
        au = unreal.GeometryScript_AssetUtils
        car = re.compile(r"car_(paint|glass|light|metal|plastic|rubber)|kenteken")
        lorry = re.compile(r"TR_|KV_truck.*cabpaint")

        def pick(v, kind):
            return next(x for x in (v if isinstance(v, tuple) else (v,)) if isinstance(x, kind))

        def ids(dm, chosen):
            return list(pick(sel.convert_mesh_selection_to_index_array(dm, chosen), unreal.Array))

        def corners(dm, which):
            return np.array([[(v.x, v.y, v.z) for v in gq.get_triangle_positions(dm, i) if isinstance(v, unreal.Vector)] for i in which], float).reshape(-1, 3, 3)

        def read(sm):
            dm = unreal.DynamicMesh()
            au.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                             unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
            return dm
        placed, cars, have = {}, [], set()
        for a in eas.get_all_level_actors():
            sm = a.static_mesh_component.static_mesh if isinstance(a, unreal.StaticMeshActor) else None
            have.add(a.get_actor_label())
            if sm and "/Stad2Tegels/Meshes/SM_tile_" in sm.get_path_name():
                placed.setdefault(sm.get_name(), (sm, a))
            elif sm and sm.get_name().endswith(("_full", "_body")) and {"leven", "drissi"} & {str(t) for t in a.tags}:
                q = a.get_actor_location()
                cars.append((q.x, q.y, a.get_actor_rotation().yaw))
        todo, cuts = [], []
        for n, (sm, a) in sorted(placed.items()):
            slots = [str(m.material_slot_name) for m in sm.static_materials]
            if n.endswith(("_dun", "_grond")) or not any("car_paint" in s or "cabpaint" in s for s in slots):
                continue
            q, dm = a.get_actor_location(), read(sm)
            assert abs(a.get_actor_rotation().yaw) < .01, n
            tree, boxes = bvh(dm), []
            for kind, name in ((lorry, "lorry"), (car, "car")):
                which, cab = [], set()
                for i, s in enumerate(slots):
                    if kind.match(s):
                        got = ids(dm, pick(sel.select_mesh_elements_by_material_id(dm, i, tri_t), unreal.GeometryScriptMeshSelection))
                        which += got
                        cab |= set(got) if "cabpaint" in s else set()
                if not which:
                    continue
                t = corners(dm, which)
                free = np.array([not any(inside(m, b[1]) for b in boxes) for m in t.mean(1)])      # the windows of a lorry are car_glass
                which, t = np.array(which)[free], t[free]
                parts = clusters(t) if len(t) else []
                for g in whole(t, parts) if name == "car" else parts:
                    p = t[g].reshape(-1, 3)
                    mid, yaw, half, wide = rectangle(p)
                    size = f"{n}: {name} {half / 50:.1f} x {wide / 50:.1f} m at {mid[0] + q.x:.0f}, {mid[1] + q.y:.0f}"
                    if not ((170 < half < 300 and 70 < wide < 130) if name == "car" else (700 < half < 950 and 110 < wide < 190)):
                        unreal.log_warning(f"[autos] NOT a whole one, left alone: {size}")
                        continue
                    if name == "lorry":      # nose = where the cab is
                        c = t[[i for i in g if which[i] in cab]].reshape(-1, 3).mean(0)
                        if (c[0] - mid[0]) * math.cos(math.radians(yaw)) + (c[1] - mid[1]) * math.sin(math.radians(yaw)) < 0:
                            yaw += 180
                    low = paving(dm, tree, mid, yaw, wide) if name == "car" else p[:, 2].min()      # its wheels can have another material: the lowest paint hangs up to 30 cm high
                    low = p[:, 2].min() if low is None else low
                    boxes.append((name, (mid, yaw, half, wide), low, p[:, 2].max()))
                    todo.append((name, mid[0] + q.x, mid[1] + q.y, low + q.z, yaw, half))
                    unreal.log_warning(f"[autos] {size}")
            for part in (n, n + "_dun"):
                if boxes and part in placed:
                    m = placed[part][0]
                    d = dm if part == n else read(m)
                    out = set()
                    for _, b, low, top in boxes:
                        r = math.hypot(b[2], b[3]) + 5
                        near = ids(d, pick(sel.select_mesh_elements_in_box(d, unreal.Box(V(b[0][0] - r, b[0][1] - r, low - 5), V(b[0][0] + r, b[0][1] + r, top + 5)), tri_t, False, 3),
                                           unreal.GeometryScriptMeshSelection))
                        if near:
                            c = corners(d, near)
                            hit = inside(c, b).all(1) & (c[:, :, 2].max(1) > low + .5)      # the pavement under it stays
                            out |= {i for i, h in zip(near, hit) if h}
                    unreal.log_warning(f"[autos] {part}: {len(out)} of {d.get_triangle_count()} triangles go")
                    if out:
                        cuts.append((m, d, sorted(out)))
        models = iter(choose([("volvo_s90", x, y, yaw) for k, x, y, _, yaw, _ in todo if k == "car"], cars))
        if not save:
            return
        rnd = random.Random(29)
        for m, d, out in cuts:
            slots = [str(x.material_slot_name) for x in m.static_materials]
            unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(
                d, pick(sel.convert_index_array_to_mesh_selection(d, out, tri_t), unreal.GeometryScriptMeshSelection))
            o = unreal.GeometryScriptCopyMeshToAssetOptions()
            for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
                o.set_editor_property(flag, False)
            nanite = m.get_editor_property("nanite_settings").enabled
            au.copy_mesh_to_static_mesh(d, m, o, unreal.GeometryScriptMeshWriteLOD(), False)
            assert [str(x.material_slot_name) for x in m.static_materials] == slots and m.get_editor_property("nanite_settings").enabled == nanite, m.get_name()

        def park(model, x, y, z, yaw, paint, nr, label):
            a = eas.spawn_actor_from_object(mesh(model, "full"), V(x, y, z), R(0, 0, yaw))
            a.tags = ["leven"]
            a.set_actor_label(label)
            a.set_folder_path("Leven")
            dress(a, mesh(model, "full"), paint, nr)
            windows(a, model, label)
        for i, (kind, x, y, z, yaw, half) in enumerate(todo):
            if kind == "car":
                m = next(models)
                park(m, x, y, z, yaw, *look(m, rnd), f"Auto_hal_{m}_{i}")
            else:      # tractor and trailer share their origin; the doors of the trailer (x = -1174) stay at the dock
                c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                nr = rnd.randrange(28)
                for m in ("trekker", "oplegger"):
                    park(m, x + (1174 - half) * c, y + (1174 - half) * s, z, yaw, .035, nr, f"Auto_hal_{m}_{i}")
        for i, (m, x, y, yaw) in enumerate(PLACES):
            label = f"Auto_plek_{m}_{i}"
            if label in have:
                continue
            x, y = x * 100, -y * 100
            z = street(x, y)
            if z is None:
                unreal.log_warning(f"[autos] no street under {label}, not placed")
                continue
            park(m, x, y, z, -math.degrees(yaw), .035, rnd.randrange(28), label)
        assert unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        unreal.log_warning(f"[autos] tiles saved: {len(todo)} cars and lorries came loose")

    if os.environ.get("LAB_TEGELS"):
        return tiles()
    parked, moving, drissi = [], [], []
    for a in eas.get_all_level_actors():
        sm = a.static_mesh_component.static_mesh if isinstance(a, unreal.StaticMeshActor) else None
        n = sm.get_name() if sm else ""
        q, w = (a.get_actor_location(), a.get_actor_rotation()) if sm else (None, None)
        if "drissi" in [str(t) for t in a.tags] and n.endswith("_body"):
            drissi.append((q.x, q.y, w.yaw))
        elif n in [f"SM_{o}_full" for o in OLD]:
            parked.append((a, (n[3:-5], q.x, q.y, w.yaw)))
        elif n in [f"SM_{o}_body" for o in OLD]:
            moving.append((a, n[3:-5]))
    parked.sort(key=lambda p: (round(p[1][1]), round(p[1][2])))      # the same choice in every run
    models = choose([p[1] for p in parked], drissi)
    rnd = random.Random(12)
    unreal.log_warning(f"[autos] {len(parked)} parked, {len(moving)} driving, {len(drissi)} drissi -> {dict(collections.Counter(models))}")
    if not save:
        return
    for i, ((a, _), m) in enumerate(zip(parked, models)):
        dress(a, mesh(m, "full"), *look(m, rnd))
        a.set_actor_label(f"Auto_{m}_{i}")
        windows(a, m, f"Auto_{m}_{i}")
    seq = unreal.load_asset("/Game/Life/SEQ_Leven") if moving else None
    # by name: the sequence was made in the Wijk and names that map, the game binds the same names in the Wereld (LabTrafficSubsystem)
    bound = {str(b.get_name()): b for b in seq.get_bindings()} if seq else {}
    for i, (a, _) in enumerate(moving):
        m = ("sedan", "suv", "gezinsbus", "gezinsauto")[i % 4]
        paint, nr = look(m, rnd)
        hubs = {k.split("_")[2] + k.split("_")[3]: p["hub"] for k, p in SIZES[VEH[m]]["parts"].items() if p.get("hub")}
        kids = [k for k in a.get_attached_actors() if isinstance(k, unreal.StaticMeshActor)]
        for k in kids:
            at = k.get_editor_property("root_component").get_editor_property("relative_location")
            front, side = at.x > 0, "L" if at.y < 0 else "R"
            old_r = at.z
            hub = hubs[("Front" if front else "Rear") + side]
            dress(k, (not front and mesh(m, "rear_" + side.lower(), False)) or mesh(m, "wheel_" + side.lower()), paint, nr)
            k.set_actor_relative_location(V(*hub), False, False)
            b = bound.get(k.get_actor_label())
            if not b:
                unreal.log_warning(f"[autos] wheel {k.get_actor_label()} is not in SEQ_Leven: it will stand still")
                continue
            for tr in b.get_tracks():      # its place is in the sequence too, and a smaller wheel turns faster
                for sec in tr.get_sections():
                    ch = {str(c.get_editor_property("channel_name")): c for c in sec.get_all_channels()}
                    for axis, v in zip("XYZ", hub):
                        ch[f"Location.{axis}"].set_default(v)
                    keys = ch["Rotation.Y"].get_keys()
                    if len(keys) == 2:
                        f = keys[1].get_time().frame_number.value
                        keys[1].set_time(unreal.FrameNumber(max(1, round(f * hub[2] / old_r))))
        dress(a, mesh(m, "body"), paint, nr)
        a.set_actor_label(f"Auto_rijdend_{m}_{i}")
        windows(a, m, f"Auto_rijdend_{m}_{i}")
        assert len(kids) == 4, f"{a.get_actor_label()}: {len(kids)} wheels"
    if seq:
        unreal.EditorAssetLibrary.save_loaded_asset(seq)
    left = [a.get_actor_label() for a in eas.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
            and any(a.static_mesh_component.static_mesh.get_name().startswith(f"SM_{o}_") for o in OLD)]
    assert not left, f"still old cars: {left[:5]}"
    assert unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning("[autos] saved")


try:
    import unreal  # noqa: F401
except ImportError:
    print(check())
else:
    if not os.environ.get("LAB_AUTOS_LIB"):      # autos_controle.py only needs outline() and overlap()
        check()
        main()
