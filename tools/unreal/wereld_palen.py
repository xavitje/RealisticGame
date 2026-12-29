"""27-12: posts measured in the tile meshes themselves, not from tiles.json: which stand on a road, which are not in tiles.json?
  LAB_KAART=0 LAB_KETEN=wereld_palen LAB_UIT=<json> [LAB_DEEL=0/2] [LAB_KLAAR=a.json,b.json]    read only, all Stad2 tiles
      (LAB_KLAAR: earlier results, their tiles are skipped)
  LAB_FIETS=proef or weg [LAB_KEYS=] [LAB_DEEL=]   28-12: parked bicycles with a wheel on the road: count them, or take them out of SM_tile_<k>_props
  LAB_RUIM=/Game/.../SM_tile_9_-10      clears that mesh: every loose thing (post, bicycle) on a road goes, the ground stays
"""
import collections
import json
import math
import os
import pathlib
import sys

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import wegvrij  # noqa: E402

A, SEL, Q = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshSelection, unreal.GeometryScript_MeshQueries
TRI, ADD = unreal.GeometryScriptMeshSelectionType.TRIANGLES, unreal.GeometryScriptCombineSelectionMode.ADD


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def load(path):
    sm = unreal.load_asset(path)
    assert sm, path
    dm = unreal.DynamicMesh()
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    return sm, dm


def middles(dm, mats, step=1):
    """(triangle, x, y, z, material) in metres of the faces with these materials."""
    for m in mats:
        ids = pick(SEL.convert_mesh_selection_to_index_array(dm, pick(SEL.select_mesh_elements_by_material_id(dm, m, TRI), unreal.GeometryScriptMeshSelection)), unreal.Array)
        for i in list(ids)[::step]:
            p = [v for v in Q.get_triangle_positions(dm, i) if isinstance(v, unreal.Vector)]
            yield i, sum(v.x for v in p) / 300, -sum(v.y for v in p) / 300, sum(v.z for v in p) / 300, m


def clusters(points, cell=0.4):
    """Points (.., x, y, ..) whose cells touch, together."""
    grid = collections.defaultdict(list)
    for p in points:
        grid[math.floor(p[1] / cell), math.floor(p[2] / cell)].append(p)
    while grid:
        todo, group = [next(iter(grid))], []
        while todo:
            c = todo.pop()
            if c in grid:
                group += grid.pop(c)
                todo += [(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        yield group


def report():
    tiles = json.loads((wegvrij.OUT / "tiles.json").read_text(encoding="utf-8"))
    i, n = map(int, os.environ.get("LAB_DEEL", "0/1").split("/"))
    done = {k for f in os.environ.get("LAB_KLAAR", "").split(",") if f for k in json.loads(pathlib.Path(f).read_text(encoding="utf-8"))}
    out = {}
    for j, k in enumerate(sorted(set(tiles) - done)[i::n]):
        path = f"/Game/Stad2Tegels/Meshes/SM_tile_{k}"
        if not unreal.EditorAssetLibrary.does_asset_exist(path):
            continue
        sm, dm = load(path)
        pole = [i for i, m in enumerate(sm.static_materials) if "Prop_pole" in str(m.material_slot_name)
                or (m.material_interface and "Prop_pole" in m.material_interface.get_name())]
        known = [q[:2] for t in ("lamps", "added_lamps") for q in tiles[k].get(t, []) if not isinstance(q, dict)]
        res = []
        for g in clusters(list(middles(dm, pole, 6))):
            if max(p[3] for p in g) < 2.5:
                continue
            x, y = (sum(p[a] for p in g) / len(g) for a in (1, 2))
            res.append([round(x, 2), round(y, 2), round(wegvrij.depth(x, y, 0.2)[0], 2),
                        round(min((math.dist((x, y), q) for q in known), default=99), 2)])
        out[k] = res
        pathlib.Path(os.environ["LAB_UIT"]).write_text(json.dumps(out))
        if j % 10 == 9:
            unreal.SystemLibrary.collect_garbage()
    posts = [p for r in out.values() for p in r]
    unreal.log_warning(f"[palen] {len(out)} tiles, {len(posts)} posts, {sum(p[2] > 0 for p in posts)} on a road, {sum(p[3] > 0.5 for p in posts)} not in tiles.json")


def clear(path):
    sm, dm = load(path)
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    faces = list(middles(dm, range(len(slots))))
    high = {f[4] for f in faces if f[3] > 0.6}          # materials of things that stand up; the ground has none of these
    gone = []
    for g in clusters([f for f in faces if f[4] in high]):
        xs, ys = [f[1] for f in g], [f[2] for f in g]
        x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        size, on = max(max(xs) - min(xs), max(ys) - min(ys)), wegvrij.depth(x, y, 0.45)[0] > 0
        unreal.log_warning(f"[palen] thing at {x:.1f},{y:.1f} size {size:.1f} top {max(f[3] for f in g):.1f} on road {on}: {sorted({slots[f[4]] for f in g})}")
        if on and size < 4:
            gone += [f[0] for f in g]
    remove(path, sm, dm, slots, gone)


def fietsen():
    """A bicycle = its rubber (two tyres, 1.15 m apart); everything in the box round it goes with it. Racks (longer) stay."""
    tiles = [k for k in os.environ.get("LAB_KEYS", "").split(",") if k] or sorted(json.loads((wegvrij.OUT / "tiles.json").read_text(encoding="utf-8")))
    i, n = map(int, os.environ.get("LAB_DEEL", "0/1").split("/"))
    seen = bad = 0
    for j, k in enumerate(tiles[i::n]):
        path = f"/Game/Stad2Tegels/Meshes/SM_tile_{k}_props"
        if not unreal.EditorAssetLibrary.does_asset_exist(path):
            continue
        sm, dm = load(path)
        slots, boxes = [str(m.material_slot_name) for m in sm.static_materials], []
        for g in clusters(list(middles(dm, [i for i, m in enumerate(slots) if m.startswith("Prop_rubber")], 3))):
            low = [f for f in g if f[3] < 0.12]
            if not low or not 1.2 < max(math.dist(p[1:3], q[1:3]) for p in low[::4] for q in low[::4]) < 2.2:
                continue
            seen += 1
            if max(wegvrij.depth(f[1], f[2], 0)[0] for f in low[::4]) > 0.1:
                p, q = max(((p, q) for p in low[::4] for q in low[::4]), key=lambda c: math.dist(c[0][1:3], c[1][1:3]))
                boxes.append(((p[1] + q[1]) / 2, (p[2] + q[2]) / 2, math.atan2(q[2] - p[2], q[1] - p[1])))
                unreal.log_warning(f"[fiets] {k}: on the road at {boxes[-1][0]:.1f},{boxes[-1][1]:.1f}")
        bad += len(boxes)
        if boxes and os.environ["LAB_FIETS"] == "weg":
            def on(f):
                return f[3] < 1.3 and any(abs((f[1] - x) * math.cos(a) + (f[2] - y) * math.sin(a)) < 1.05
                                          and abs((f[2] - y) * math.cos(a) - (f[1] - x) * math.sin(a)) < 0.45 for x, y, a in boxes)
            remove(path, sm, dm, slots, [f[0] for f in middles(dm, range(len(slots))) if on(f)])
        if j % 10 == 9:
            unreal.SystemLibrary.collect_garbage()
    unreal.log_warning(f"[fiets] {seen} parked bicycles, {bad} with a wheel on the road")


def remove(path, sm, dm, slots, gone):
    n = dm.get_triangle_count()
    if gone:
        s = pick(SEL.convert_index_array_to_mesh_selection(dm, gone, TRI), unreal.GeometryScriptMeshSelection)
        unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, s)
        assert dm.get_triangle_count() == n - len(gone)
        o = unreal.GeometryScriptCopyMeshToAssetOptions()
        for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
            o.set_editor_property(flag, False)
        A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
        assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
        unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
    unreal.log_warning(f"[palen] {path}: {len(gone)} of {n} faces removed, saved")


clear(os.environ["LAB_RUIM"]) if os.environ.get("LAB_RUIM") else fietsen() if os.environ.get("LAB_FIETS") else report()
unreal.SystemLibrary.quit_editor()
