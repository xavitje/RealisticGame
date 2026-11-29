"""Game M0: frame budget for the life in /Game/Maps/Wijk (Play test 29-11 with everything loaded: 18-34 fps, render
thread 50 ms of which 27 ms visibility, game thread 16 ms animation for 2134 life actors spread over 1.2 km).
Nothing far away needs drawing: every life primitive gets a max draw distance. People out of range are not rendered,
so their pose is not ticked either (ONLY_TICK_POSE_WHEN_RENDERED, set in build_life.person).
Called at the end of build_life.main(); on its own: run_ue.py ... --task life_budget (loads, applies, saves, quits)."""
import unreal

TAG = "leven"
# metres; shortcut: hard cut-off instead of crowd LODs (Mass/impostors), upgrade when people must be seen further away
DIST = dict(person=120, car=180, boat=180, bird=80)
MIN_LOD = 2


def kind(a):
    if a.get_class().get_name().startswith("BP_"):
        return "person"
    if isinstance(a, unreal.SkeletalMeshActor):
        return "bird"
    path = a.get_folder_path() and str(a.get_folder_path()).lower()
    if path and "boot" in path:
        return "boat"
    if path and ("vogel" in path or "bird" in path):
        return "bird"
    return "car"


def apply(actors):
    n = dict.fromkeys(DIST, 0)
    for a in actors:
        if TAG not in [str(t) for t in a.tags]:
            continue
        k = kind(a)
        if k == "person":
            # Play 29-11: 12.6 ms animation on the game thread. The face's leader pose (build_life.person) is runtime-only
            # and is not saved with the map, so in Play every face ran ABP_Face with its RigLogic post-process graph.
            # Passers-by keep a neutral face: no post-process graph; body and face animate at a lower rate far away.
            for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
                c.set_editor_property("enable_update_rate_optimizations", True)
                if c.get_name().lower() == "face":
                    c.set_editor_property("disable_post_process_blueprint", True)
            # Play 29-11 at the internal resolution of 1440p DLSS Quality: 8-14 fps with people, 84 without; with
            # r.SkeletalMeshLODBias 2 39-41 fps (GPU 79 -> 22 ms). Passers-by never use the two finest LODs.
            for c in a.get_components_by_class(unreal.LODSyncComponent):
                c.set_editor_property("min_lod", MIN_LOD)
                # the outfit was not in the LOD sync: at LOD 0 it used bones the body drops at LOD 2, and those
                # parts stretched to the origin (Rafi 29-11: "voorbijganger met uitgerekte zwarte kleding")
                sync = list(c.get_editor_property("components_to_sync"))
                have = {str(x.get_editor_property("name")) for x in sync}
                for part in a.get_components_by_class(unreal.SkeletalMeshComponent):
                    if part.get_name() not in have:
                        sync.append(unreal.ComponentSync(name=part.get_name(), sync_option=unreal.SyncOption.PASSIVE))
                c.set_editor_property("components_to_sync", sync)
        for c in a.get_components_by_class(unreal.PrimitiveComponent):
            c.set_editor_property("ld_max_draw_distance", DIST[k] * 100.0)
        n[k] += 1
    unreal.log_warning(f"[ue] budget: max draw distance set on {n}")
    assert n["person"] and n["car"], f"budget found no people or cars: {n}"   # tags or folders changed
    return n


def nanite_usage():
    """Every master material of the district and the life must carry the Nanite usage flag. Without it the editor
    recompiles it at load and meanwhile draws the meshes wrongly (Rafi 29-11: a car close by in a coarse broken
    version, trees without leaves; the tile re-import of M0 recreated the district masters without the flag)."""
    mel = unreal.MaterialEditingLibrary
    n, bad = 0, []
    for folder in ("/Game/Wijk/Materials", "/Game/Life/Materials", "/Game/Lab/Materials"):
        for p in unreal.EditorAssetLibrary.list_assets(folder, recursive=True):
            m = unreal.load_asset(p)
            if not isinstance(m, unreal.Material):
                continue
            # the editor sets a missing flag in memory when the map loads ("needed to set usage flag Nanite") but never
            # saves it, and set_editor_property("used_with_nanite") was not kept either: set it and always save
            mel.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE)
            if not unreal.EditorAssetLibrary.save_loaded_asset(m, False):
                bad.append(m.get_name())
            n += 1
    assert not bad, f"could not save {bad}"
    unreal.log_warning(f"[ue] budget: Nanite usage flag set and saved on {n} master materials")


def task():
    """Editor task: apply to the saved map. Saves a few frames after start-up (saving a World Partition map during
    start-up asserts, see tools/unreal/wijk_nostream.py)."""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
    n = [0]

    def tick(dt):
        n[0] += 1
        if n[0] == 10:
            wpl = unreal.WorldPartitionBlueprintLibrary
            wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
        if n[0] < 60:
            return
        unreal.unregister_slate_post_tick_callback(h)
        try:
            nanite_usage()
            apply(unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors())
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            unreal.log_warning("[ue] budget: Wijk saved")
        except Exception as e:
            unreal.log_error(f"[ue] budget: {e}")      # the watchdog in run_ue.py stops on this line
        unreal.SystemLibrary.quit_editor()

    h = unreal.register_slate_post_tick_callback(tick)
