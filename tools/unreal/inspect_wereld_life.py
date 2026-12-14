"""Stap 19 (14-12, people stand still in the Wereld): what the life sequence in the Wereld binds to, and what the
people there are (label, name, tags). Read-only; writes Saved/wereld_life.json."""
import collections, json
import unreal

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert les.load_level("/Game/Maps/Wereld")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
acts = eas.get_all_level_actors()
res = {"sequences": [], "people": [], "classes": collections.Counter()}
for a in acts:
    tags = [str(t) for t in a.tags]
    if "leven" in tags:
        res["classes"][a.get_class().get_name()] += 1
        if len(res["people"]) < 12:
            res["people"].append({"label": a.get_actor_label(), "name": a.get_name(), "tags": tags,
                                  "class": a.get_class().get_name(), "at": [round(v) for v in a.get_actor_location().to_tuple()]})
    if isinstance(a, unreal.LevelSequenceActor):
        seq = a.get_sequence()
        s = {"actor": a.get_actor_label(), "seq": seq.get_path_name() if seq else None, "tags": tags}
        if seq:
            bs = seq.get_bindings()
            s["bindings"] = len(bs)
            s["names"] = [str(b.get_display_name()) for b in bs[:15]]
            world = unreal.EditorLevelLibrary.get_editor_world()
            bound = 0
            for b in bs:
                if seq.locate_bound_objects(b, world) if hasattr(seq, "locate_bound_objects") else []:
                    bound += 1
            s["bound_in_wereld"] = bound
        res["sequences"].append(s)
res["classes"] = dict(res["classes"])
open(unreal.Paths.project_saved_dir() + "wereld_life.json", "w").write(json.dumps(res, indent=1))
unreal.log_warning(f"[ue] wereld life: {len(res['sequences'])} sequences, {sum(res['classes'].values())} life actors")
unreal.SystemLibrary.quit_editor()
