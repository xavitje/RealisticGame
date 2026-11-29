"""M0 diagnosis: what life is in /Game/Maps/Wijk and is the sequence wired up (headless, read-only)."""
import collections
import unreal

unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
wpl = unreal.WorldPartitionBlueprintLibrary
wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
acts = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
life = [a for a in acts if "leven" in [str(t) for t in a.tags]]
c = collections.Counter(a.get_class().get_name() for a in life)
unreal.log_warning(f"[ue] inspect: {len(acts)} actors, {len(life)} life: {c.most_common(12)}")
for a in acts:
    if isinstance(a, unreal.LevelSequenceActor):
        s = a.get_sequence()
        ps = a.get_editor_property("playback_settings")
        n = len(s.get_bindings()) if s else -1
        bound = 0
        if s:
            for b in s.get_bindings():
                bound += len(unreal.LevelSequenceEditorBlueprintLibrary.get_bound_objects(b.get_id())) if False else 0
        unreal.log_warning(f"[ue] inspect seq {a.get_actor_label()}: {s.get_path_name() if s else None}, bindings {n}, "
                           f"autoplay {ps.get_editor_property('auto_play')}, tags {[str(t) for t in a.tags]}, "
                           f"spatially {a.get_editor_property('is_spatially_loaded') if hasattr(a,'is_spatially_loaded') else '?'}")
        if s:
            for b in s.get_bindings()[:3]:
                unreal.log_warning(f"[ue] inspect binding {b.get_display_name()} tracks {len(b.get_tracks())}")
unreal.SystemLibrary.quit_editor()
