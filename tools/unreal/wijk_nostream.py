"""Niveau 7 v2 (Rafi 28-11: "in Play no house is right"): the district (1.2 x 0.8 km) is small enough to keep fully
loaded - that is how it was measured (82-107 fps). World Partition streaming swapped half of it for HLOD stand-ins
built from Nanite's coarse fallback meshes (holes in the fronts, trees without leaves). The map's 'Enable Streaming'
switch is not reachable from Python, so every actor is marked not spatially loaded (= always loaded) and saved; the
HLOD actors are deleted afterwards with the builder (-DeleteHLODs).
Runs in the editor (init_unreal task 'district_nostream'); saves a few frames after start-up (lesson: saving a World
Partition map during start-up asserts), then quits."""
import unreal

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Maps/Wijk")
n = [0]


def tick(dt):
    n[0] += 1
    if n[0] == 10:
        wpl = unreal.WorldPartitionBlueprintLibrary
        wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
    if n[0] < 60:
        return
    unreal.unregister_slate_post_tick_callback(h)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    k = 0
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.WorldSettings) or "HLOD" in a.get_class().get_name():
            continue
        try:
            if a.get_editor_property("is_spatially_loaded"):
                a.set_editor_property("is_spatially_loaded", False)
                k += 1
        except Exception:
            pass
    unreal.log_warning(f"[ue] {k} actors set to always loaded")
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning("[ue] Wijk saved: everything always loaded")
    unreal.SystemLibrary.quit_editor()


h = unreal.register_slate_post_tick_callback(tick)
