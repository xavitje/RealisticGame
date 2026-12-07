"""Eén wereld (stap 3): /Game/Maps/Wereld = the Wijk (tiles, trees, water, life, light, start) with World Partition
streaming (from Wijk_Stream: grid cell 128 m, loading range 600 m) + the whole grey city with the crew base, the police
HQ and the museum (build_grey_city.place_city in its Stad_Sub mode). Everything static streams; nothing is a Level
Instance (a non-OFPA level instance falls back to one block that loads all at once: the 1-12 freeze).
The Wijk, Wijk_Stream, StadGrijs and Stad_Sub maps are not saved.

Two editor runs (copying a World Partition map and opening it in the same session crashes: "old world not cleaned up"):
  python tools/unreal/run_ue.py wereld_copy "Wereld kopie" "kopie" --timeout 900 --args "-ExecutePythonScript=D:/RealisticGame/tools/unreal/build_world.py"
  python tools/unreal/run_ue.py wereld "Wereld bouwen" "stad erin" --timeout 2400 --args "-ExecutePythonScript=D:/RealisticGame/tools/unreal/build_world.py"
Then HLODs (WorldPartitionBuilderCommandlet -Builder=WorldPartitionHLODsBuilder on /Game/Maps/Wereld) and
  python tools/unreal/package_game.py --ignore-cook-errors --maps /Game/Maps/Wereld --out D:/RG_build_wereld
A rerun of the second step first removes the city actors of the previous run (tag lab_stad), so it can be repeated.
"""
import os
import pathlib
import sys

import unreal

SRC, MAP, TAG = "/Game/Maps/Wijk_Stream", "/Game/Maps/Wereld", "lab_stad"
eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def load_all():
    wpl = unreal.WorldPartitionBlueprintLibrary
    wpl.load_actors([d.guid for d in wpl.get_actor_descs()])      # lesson 58: only loaded actors can be found/copied
    return len(eas.get_all_level_actors())


def copy():
    assert eal.does_asset_exist(SRC), f"{SRC} missing: run wijk_stream.py + set_grid.py first"
    assert les.load_level(SRC), f"cannot load {SRC}"
    n = load_all()     # 01-12: duplicating a WP map copies only its loaded actors (Wereld v1 had no Wijk tiles/trees)
    assert eal.duplicate_asset(SRC, MAP), f"duplicate {SRC} -> {MAP} failed"
    eal.save_asset(MAP)
    unreal.log_warning(f"[ue] {SRC}: {n} actors loaded before the copy")
    unreal.log_warning(f"[ue] {SRC} copied to {MAP}; run build_world.py again to add the city")


def build():
    assert les.load_level(MAP), f"cannot load {MAP}"
    unreal.log_warning(f"[ue] {MAP}: {load_all()} actors before the city")
    tiles = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Tile_")]
    assert len(tiles) >= 80, f"only {len(tiles)} Wijk tiles in {MAP}: delete it and copy again"
    old = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG)]
    for a in old:
        eas.destroy_actor(a)
    before = set(a.get_path_name() for a in eas.get_all_level_actors())
    os.environ["LAB_CITY_LIB"] = "1"
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import build_grey_city as bgc
    bgc.SUB = True                       # no Wijk tiles, no second Wijk water, no light/start/cameras: the Wijk has them
    bgc.place_city(eas)
    new = [a for a in eas.get_all_level_actors() if a.get_path_name() not in before]
    for a in new:
        a.tags = list(a.tags) + [TAG]
        try:
            a.set_editor_property("is_spatially_loaded", True)     # the city streams like the Wijk tiles
        except Exception:
            pass
    assert new, "no city actors placed: are the /Game/StadGrijs meshes imported?"
    labels = [a.get_actor_label() for a in new]
    for key in ("Basis", "Politie", "Museum"):
        if key not in labels:
            unreal.log_warning(f"[ue] {key} NOT placed (export json or /Game/Stad mesh missing)")
    bgc.nanite_usage()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] {MAP}: removed {len(old)} old city actors, placed {len(new)}, saved")


if eal.does_asset_exist(MAP):
    build()
else:
    copy()
unreal.SystemLibrary.quit_editor()
