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
import math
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
if KEYS == ["all"]:                       # every exported polder tile (the whole polder, sector by sector)
    KEYS = sorted(p.stem[5:] for p in EXP.glob("tile_*.json") if not p.stem.startswith("tile_proto"))
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
# rand trees within SWAP_R m of a polder test tile become these scanned protos (in turn)
SWAP = ("zwarte_populier_2", "knotwilg_1", "linde_1", "zwarte_populier_3", "rode_eik_1", "knotwilg_1")
SWAP_R = 450.0
# the baked blades of the test tiles; off: the runtime PCG grass (polder_pcg.py) covers the whole polder (06-12)
BAKED = os.environ.get("LAB_POLDER_BAKED_GRASS") == "1"


def mark(a, label, collide=True):
    a.set_actor_label(label)
    a.tags = list(a.tags) + [TAG]
    a.set_editor_property("is_spatially_loaded", True)
    if not collide:
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return a


def main():
    global reed_lods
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
    centres = []
    for k in KEYS:                        # i_j or i_jxN (polder_export.bounds)
        c, _, n = k.partition("x")
        i, j = (int(v) for v in c.split("_"))
        centres.append(((i + int(n or 1) / 2) * 100, (j + int(n or 1) / 2) * 100))
    n_swap = 0
    for i, tr in enumerate(trees):
        # 06-12: the old pale lab trees near the polder tiles become scanned trees (as in the Blender polder)
        x, y = tr["pos"][0], tr["pos"][1]
        if min(math.hypot(x - cx, y - cy) for cx, cy in centres) < SWAP_R:
            sm = unreal.load_asset(f"{G}/Meshes/SM_tile_proto_{SWAP[i % len(SWAP)]}")
            if sm:
                sink = json.loads((EXP / f"tile_proto_{SWAP[i % len(SWAP)]}.json").read_text(encoding="utf-8")).get("sink", 0.45)
                pos = (x, y, tr["pos"][2] - sink)   # the root flare in the soil, per scan (polder2.SINK)
                a = mark(eas.spawn_actor_from_object(sm, bl.ue(pos), unreal.Rotator(0, 0, tr["yaw"])), f"rand_scan{i}")
                n_swap += 1
                continue
        tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
        if tm:
            bwc.mark(eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"])), f"rand_boom{i}")
    n_t = n_i = n_g = 0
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
            a = mark(eas.spawn_actor_from_object(sm, o, r), f"Polder_{k}{suf}", collide)
            if suf == "":
                a.tags = list(a.tags) + ["lab_polder_grond"]     # polder_pcg.py: the grass rays hit only these
            n_t += suf == ""
        for i, p in enumerate(t["protos"]):
            sm = unreal.load_asset(f"{G}/Meshes/SM_tile_proto_{p['proto']}")
            if sm is None:
                missing.append(p["proto"])
                continue
            a = mark(eas.spawn_actor_from_object(sm, bl.ue(p["pos"]), unreal.Rotator(0, 0, -p["yaw"])), f"Polder_{k}_{i}")
            a.set_actor_scale3d(unreal.Vector(p["scale"], p["scale"], p["scale"]))
            n_i += 1
        for key_, cull in (("grass", (8000, 14000)), ("grass_field", (1500, 3000))) if BAKED else ():
            for proto, pts in t.get(key_, {}).items():       # the Blender meadow blades: one HISM per plant
                sm = unreal.load_asset(f"{G}/Meshes/SM_{proto}")
                if sm is None:
                    missing.append(proto)
                    continue
                reed_lods(sm)
                n_g += hism(sm, pts, f"Polder_{k}_{key_}_{proto[len('tile_proto_'):]}", cull)
    assert n_t == len(KEYS), f"only {n_t} of {len(KEYS)} polder tiles placed, missing {missing}"
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] Wereld polder: Rand re-placed with {len(trees)} trees, {n_t} polder tiles {KEYS}, "
                       f"{n_i} scan instances, {n_g} grass blades, {n_swap} rand trees scanned; missing {sorted(set(missing))}; saved")


def hism(sm, pts, label, cull=(8000, 14000)):
    """A StaticMeshActor carrying one HierarchicalInstancedStaticMeshComponent with pts [[x, y, z, yaw, s]] (plan m):
    no collision, culled from 80 to 140 m (the Blender meadow has blades out to 150 m of the cameras)."""
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0))
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    root = sds.k2_gather_subobject_data_for_instance(a)[0]
    h, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(
        parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent))
    if str(fail):
        raise RuntimeError(f"[ue] HISM for {label}: {fail}")
    c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
    c.set_static_mesh(sm)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("instance_start_cull_distance", cull[0])
    c.set_editor_property("instance_end_cull_distance", cull[1])
    c.set_editor_property("cast_shadow", True)
    xs = [unreal.Transform(bl.ue(p[:3]), unreal.Rotator(0, 0, -p[3]), unreal.Vector(p[4], p[4], p[4])) for p in pts]
    c.add_instances(xs, False, True)
    mark(a, label, collide=False)
    return len(xs)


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
