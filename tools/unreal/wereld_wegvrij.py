"""Rafi 27-12: lamp posts and trees off the roads of /Game/Maps/Wereld (tools/city/wegvrij.py). The posts are baked into the tile
meshes: their triangles are moved (or deleted) in the asset itself, so 250 tiles need no new Blender build. The trees are actors.
NOT twice on the same tile mesh: a post that moved less than 0.6 m (104 of 442) is still in the box of its old spot and moves again, in part.
  python tools/unreal/run_ue.py wegvrij "Wereld weg vrij" "palen en bomen" --timeout 7200
      "--args=-EnablePlugins=GeometryScripting -ExecutePythonScript=<repo>/tools/unreal/wereld_wegvrij.py"
LAB_KEYS=<k,k>: only these tiles. LAB_TREES=0: only the posts, LAB_LAMPS=0: only the trees. Then wereld_straatlicht.py (the lights)."""
import json
import os
import pathlib
import re
import sys
import time

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "city")]
os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"
import build_world_city as bwc  # noqa: E402
import wegvrij  # noqa: E402

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
GS_A = unreal.GeometryScript_AssetUtils
GS_S = unreal.GeometryScript_MeshSelection
GS_T = unreal.GeometryScript_MeshTransforms
GS_E = unreal.GeometryScript_MeshEdits
ONLY = set(filter(None, os.environ.get("LAB_KEYS", "").split(",")))


def lamps(key, moves):
    sm = unreal.load_asset(f"/Game/Stad2Tegels/Meshes/SM_tile_{key}")
    if not sm:
        return None
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    pole = [i for i, m in enumerate(sm.static_materials)
            if "Prop_pole" in slots[i] or (m.material_interface and "Prop_pole" in m.material_interface.get_name())]
    if not pole:
        unreal.log_warning(f"[wegvrij] {key}: no pole material, everything inside the post's box counts; slots {slots}")
        pole = list(range(len(slots)))
    dm = unreal.DynamicMesh()
    GS_A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                       unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    before, done = dm.get_triangle_count(), 0
    tri = unreal.GeometryScriptMeshSelectionType.TRIANGLES
    _, metal = GS_S.select_mesh_elements_by_material_id(dm, pole[0], tri)
    for i in pole[1:]:
        _, more = GS_S.select_mesh_elements_by_material_id(dm, i, tri)
        metal = GS_S.combine_mesh_selections(metal, more, unreal.GeometryScriptCombineSelectionMode.ADD)
    gone = None
    for (x, y), to in moves:
        c = unreal.Vector(x * 100, -y * 100, 0)
        box = unreal.Box(c - unreal.Vector(32, 32, 10), c + unreal.Vector(32, 32, 520))
        _, near = GS_S.select_mesh_elements_in_box(dm, box, tri, False, 3)
        post = GS_S.combine_mesh_selections(metal, near, unreal.GeometryScriptCombineSelectionMode.INTERSECTION)
        n = GS_S.get_mesh_selection_info(post)[1]
        if ONLY:
            unreal.log_warning(f"[wegvrij] {key} ({x}, {y}) -> {to}: {n} triangles")
        if n < 100:
            continue
        done += 1
        if to:
            GS_T.translate_mesh_selection(dm, post, unreal.Vector((to[0] - x) * 100, -(to[1] - y) * 100, 0))
        else:       # delete at the end: the ids in the other selections stay valid
            gone = post if gone is None else GS_S.combine_mesh_selections(gone, post, unreal.GeometryScriptCombineSelectionMode.ADD)
    if not done:
        return 0
    if gone is not None:
        GS_E.delete_selected_triangles_from_mesh(dm, gone)
    assert before - 400 * sum(not to for _, to in moves) <= dm.get_triangle_count() <= before, (key, before, dm.get_triangle_count())
    if os.environ.get("LAB_STAP") in ("mesh", "snij") and "wereld_wegvrij,wereld_grond3" in os.environ.get("LAB_KETEN", ""):
        bwc.HELD = getattr(bwc, "HELD", {})          # wereld_grond3.py cuts the same mesh next: one rebuild (~20 s) instead of two
        bwc.HELD[sm.get_name()] = dm
        return done
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    o.set_editor_property("enable_recompute_normals", False)
    o.set_editor_property("enable_recompute_tangents", False)
    o.set_editor_property("emit_transaction", False)
    GS_A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    after = [str(m.material_slot_name) for m in sm.static_materials]
    assert after == slots, (key, "material slots changed", slots, after)
    assert sm.get_editor_property("nanite_settings").enabled, (key, "Nanite went off")
    unreal.EditorAssetLibrary.save_loaded_asset(sm)
    return done


def main():
    moves = {k: v for k, v in json.loads((wegvrij.OUT / "lamp_moves.json").read_text(encoding="utf-8")).items() 
             if (not ONLY or k in ONLY) and os.environ.get("LAB_LAMPS") != "0"}
    i, n = map(int, os.environ.get("LAB_DEEL", "0/1").split("/"))        # several editors side by side, only with LAB_TREES=0
    moves = {k: moves[k] for k in sorted(moves)[i::n]}
    t0, n, missing = time.time(), 0, []
    for i, (k, m) in enumerate(moves.items()):
        r = lamps(k, m)
        if r is None:
            missing.append(k)
            continue
        n += r
        unreal.log_warning(f"[wegvrij] {i + 1}/{len(moves)} {k}: {r} of {len(m)} posts, {time.time() - t0:.0f} s")
        if i % 10 == 9:
            unreal.SystemLibrary.collect_garbage()
    unreal.log_warning(f"[wegvrij] posts: {n} of {sum(map(len, moves.values()))}; tiles without a mesh or pole: {missing}")
    if os.environ.get("LAB_TREES") == "0":
        return
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    pat, moved, stuck, wet, dirty = re.compile(r"^Stad2?_(-?\d+_-?\d+)_boom\d+$"), 0, 0, 0, []
    trees = [(a, a.get_actor_location()) for a in eas.get_all_level_actors() for g in [pat.match(a.get_actor_label())]
             if g and (not ONLY or g.group(1) in ONLY)]
    total, bad, spots = len(trees), [], []
    for a, p in trees:
        x, y = p.x / 100, -p.y / 100
        land = wegvrij.dry(x, y, 0.0)       # 27-12: the nearest road-free spot of a quay tree was in the canal
        wet += not land
        if land and wegvrij.depth(x, y, wegvrij.TREE - 0.25)[0] < 0.01:
            spots.append((x, y))
        else:
            bad.append((a, p, x, y))
    for a, p, x, y in bad:
        q = wegvrij.free(x, y, wegvrij.TREE, lambda u, v: wegvrij.dry(u, v) and all((u - s) ** 2 + (v - t) ** 2 > 9 for s, t in spots), 20)
        if not q:
            stuck += 1          # no room beside the road: this tree goes
            dirty.append(a.get_package())
            eas.destroy_actor(a)
            continue
        spots.append(q)
        unreal.log_warning(f"[wegvrij] {a.get_actor_label()} ({x:.1f}, {y:.1f}) -> {q}")
        a.modify()                 # 26-12: without it a moved actor is not saved
        a.set_actor_location(unreal.Vector(q[0] * 100, -q[1] * 100, p.z), False, False)
        moved += 1
    if dirty:
        unreal.EditorLoadingAndSavingUtils.save_packages(dirty, False)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[wegvrij] trees: {moved} of {total} moved off the road, {wet} of them stood in water or a house, {stuck} without a free spot removed; saved")


main()
unreal.SystemLibrary.quit_editor()
