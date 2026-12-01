"""Eén wereld, stap 2 (proef): a copy of the Wijk with World Partition streaming really on, to compare with the
always-loaded Wijk (nulmeting 1-12: 4.3 s load, 71.5 fps, 6.7 GB GPU, cooked). The Wijk itself is not touched.

  python tools/unreal/run_ue.py wijk_stream "Wijk met streaming" "kopie + streaming" --timeout 1800
         --args "-ExecutePythonScript=D:/RealisticGame/tools/unreal/wijk_stream.py"     (editor; no init_unreal task needed)
  then HLODs:  python tools/unreal/run_ue.py wijk_stream_hlod "HLOD Wijk_Stream" "hlod" --timeout 3600
               --args "/Game/Maps/Wijk_Stream -run=WorldPartitionBuilderCommandlet -Builder=WorldPartitionHLODsBuilder -AllowCommandletRendering"
  then:        python tools/unreal/package_game.py --ignore-cook-errors --maps /Game/Maps/Wijk_Stream --out D:/RG_build_stream

Only the static city (tiles Tile_*, trees SM_tree_*, water planes) streams; life, light, PlayerStart and managers
stay always loaded. Loading range LOAD_M so the street you stand in and what you see are real; HLOD only beyond it.
"""
import unreal

SRC, MAP = "/Game/Maps/Wijk", "/Game/Maps/Wijk_Stream"
LOAD_M, CELL_M = 600, 128
eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if not eal.does_asset_exist(MAP):
    assert eal.duplicate_asset(SRC, MAP), f"duplicate {SRC} -> {MAP} failed"
    unreal.log_warning(f"[ue] {SRC} duplicated to {MAP}")
les.load_level(MAP)
n = [0]


def streams(a):
    if a.get_actor_label().startswith("Tile_"):
        return True
    if isinstance(a, unreal.StaticMeshActor):
        sm = a.static_mesh_component.static_mesh
        name = sm.get_name() if sm else ""
        return name.startswith("SM_tree_") or name == "Plane"     # trees and the 100 m water planes
    return False


def set_grid(ws):
    """Main runtime grid: cell size + loading range (cm). Logged, not fatal: the property path differs per version."""
    try:
        wp = ws.get_editor_property("world_partition")
        rh = wp.get_editor_property("runtime_hash")
        grids = rh.get_editor_property("grids")
        for g in grids:
            g.set_editor_property("cell_size", CELL_M * 100)
            g.set_editor_property("loading_range", LOAD_M * 100.0)
        rh.set_editor_property("grids", grids)
        unreal.log_warning(f"[ue] runtime grids: {len(grids)} set to cell {CELL_M} m, loading range {LOAD_M} m")
    except Exception as e:
        unreal.log_warning(f"[ue] runtime grid NOT set ({e}); set it by hand in World Settings > World Partition Setup")


def tick(dt):
    n[0] += 1
    if n[0] == 10:
        wpl = unreal.WorldPartitionBlueprintLibrary
        wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
    if n[0] < 60:
        return
    unreal.unregister_slate_post_tick_callback(h)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    acts = eas.get_all_level_actors()
    k = 0
    for a in acts:
        if isinstance(a, unreal.WorldSettings):
            set_grid(a)
        elif streams(a) and not a.get_editor_property("is_spatially_loaded"):
            a.set_editor_property("is_spatially_loaded", True)
            k += 1
    unreal.log_warning(f"[ue] {len(acts)} actors in {MAP}, {k} set to stream (tiles, trees, water)")
    assert k > 0, "nothing set to stream: labels or mesh names changed?"
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] {MAP} saved")
    unreal.SystemLibrary.quit_editor()


h = unreal.register_slate_post_tick_callback(tick)
