"""M0 diagnosis: what one walker in /Game/Maps/Wijk is made of (components, leader pose, anim mode, LOD)."""
import unreal

unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
acts = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
p = next(a for a in acts if a.get_class().get_name().startswith("BP_") and "leven" in [str(t) for t in a.tags])
unreal.log_warning(f"[ue] person {p.get_actor_label()} {p.get_class().get_name()}")
for c in p.get_components_by_class(unreal.ActorComponent):
    info = c.get_class().get_name()
    if isinstance(c, unreal.SkeletalMeshComponent):
        sm = c.get_editor_property("skeletal_asset") if hasattr(c, "skeletal_asset") else None
        lp = c.get_editor_property("leader_pose_component")
        info += (f" mesh={sm.get_name() if sm else None} leader={lp.get_name() if lp else None}"
                 f" mode={c.get_editor_property('animation_mode')} uro={c.get_editor_property('enable_update_rate_optimizations')}"
                 f" tick={c.get_editor_property('visibility_based_anim_tick_option')} forcedlod={c.get_editor_property('forced_lod_model')}")
    unreal.log_warning(f"[ue] comp {c.get_name()}: {info}")
unreal.SystemLibrary.quit_editor()
