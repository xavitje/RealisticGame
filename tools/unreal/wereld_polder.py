"""Polder --full test tiles into /Game/Maps/Wereld (Rafi 05-12: first 1-2 tiles end to end, the rest after approval).

Before (PC):
  blender -b --factory-startup -P tools/city/polder2.py -- --full --tiles auto       -> unreal/export/polder/
  blender -b --factory-startup -P tools/city/rand.py -- --v2 --export --holes=<keys> --cams none   (rand without those cells)
  LAB_TILES=polder  run_ue.py ... --cmd tools/unreal/build_district.py      (-> /Game/PolderTegels, protos non-Nanite)
  LAB_BUILDING=rand run_ue.py ... --cmd tools/unreal/import_basis.py        (SM_rand / SM_rand_water re-imported)
Then (editor):
  LAB_POLDER_KEYS=-23_-2,6_-17 python tools/unreal/run_ue.py wereld_polder "Wereld polder" "test tiles" --timeout 2400
      "--args=-ExecutePythonScript=D:/RG_x/tools/unreal/wereld_polder.py"
Replaces Rand / rand_sloot / rand_boom<i> (wereld_rand.py: the ring now has holes in those cells) and places per tile
Polder_<k> (Nanite, walkable), Polder_<k>_riet (no Nanite, classic LODs, no collision) and the scanned trees, willows
and animals as instances of SM_tile_proto_<scan> (Polder_<k>_<i>), all tagged lab_polder. Saves.
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402
import build_world_city as bwc  # noqa: E402

TAG, G = "lab_polder", "/Game/PolderTegels"
EXP = ROOT / "unreal" / "export" / "polder"
KEYS = [k for k in os.environ.get("LAB_POLDER_KEYS", "-23_-2,6_-17").split(",") if k]
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def mark(a, label, collide=True):
    a.set_actor_label(label)
    a.tags = list(a.tags) + [TAG]
    a.set_editor_property("is_spatially_loaded", True)
    if not collide:
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return a


def main():
    reed_lods = _reed_lods
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    # the ring ground: the re-imported SM_rand (holes in the polder cells), as wereld_rand.py
    old = [a for a in eas.get_all_level_actors() if a.get_actor_label() in ("Rand", "rand_sloot")
           or a.get_actor_label().startswith("rand_boom") or TAG in [str(t) for t in a.tags]]
    for a in old:
        eas.destroy_actor(a)
    o, r = unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)
    bwc.mark(eas.spawn_actor_from_object(unreal.load_asset("/Game/Stad/Meshes/SM_rand"), o, r), "Rand")
    bwc.swim(bwc.mark(eas.spawn_actor_from_object(unreal.load_asset("/Game/Stad/Meshes/SM_rand_water"), o, r), "rand_sloot"))
    trees = json.loads((ROOT / "unreal" / "export" / "rand" / "rand.json").read_text(encoding="utf-8"))["trees"]
    for i, tr in enumerate(trees):
        tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
        if tm:
            bwc.mark(eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"])), f"rand_boom{i}")
    n_t = n_i = 0
    missing = []
    for k in KEYS:
        t = json.loads((EXP / f"tile_{k}.json").read_text(encoding="utf-8"))
        for suf, collide in (("", True), ("_riet", False)):
            sm = unreal.load_asset(f"{G}/Meshes/SM_tile_{k}{suf}")
            if sm is None:
                if suf == "":
                    missing.append(k)
                continue
            if suf == "_riet":
                reed_lods(sm)
            mark(eas.spawn_actor_from_object(sm, o, r), f"Polder_{k}{suf}", collide)
            n_t += suf == ""
        for i, p in enumerate(t["protos"]):
            sm = unreal.load_asset(f"{G}/Meshes/SM_tile_proto_{p['proto']}")
            if sm is None:
                missing.append(p["proto"])
                continue
            a = mark(eas.spawn_actor_from_object(sm, bl.ue(p["pos"]), unreal.Rotator(0, 0, -p["yaw"])), f"Polder_{k}_{i}")
            a.set_actor_scale3d(unreal.Vector(p["scale"], p["scale"], p["scale"]))
            n_i += 1
    assert n_t == len(KEYS), f"only {n_t} of {len(KEYS)} polder tiles placed, missing {missing}"
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] Wereld polder: Rand re-placed with {len(trees)} trees, {n_t} polder tiles {KEYS}, "
                       f"{n_i} scan instances; missing {sorted(set(missing))}; saved")


def _reed_lods(sm):
    """As wereld_stad2.reed_lods (that module runs its main on import): classic LODs for the reeds."""
    if sm.get_num_lods() >= 3:
        return
    R = getattr(unreal, "StaticMeshReductionSettings", None) or unreal.EditorScriptingMeshReductionSettings
    opts = (getattr(unreal, "StaticMeshReductionOptions", None) or unreal.EditorScriptingMeshReductionOptions)()
    opts.set_editor_property("auto_compute_lod_screen_size", False)
    opts.set_editor_property("reduction_settings", [R(percent_triangles=p_, screen_size=s_)
                                                    for p_, s_ in ((1.0, 1.0), (0.35, 0.25), (0.1, 0.08))])
    if unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_lods(sm, opts) < 0:
        raise RuntimeError(f"[ue] LODs failed for {sm.get_name()}")
    unreal.EditorAssetLibrary.save_loaded_asset(sm)


main()
unreal.SystemLibrary.quit_editor()
