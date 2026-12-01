"""Wijk: the PlayerStart onto the Reguliersgracht quay (-11 m stood over the water, -14.5 on the busje route; -12.6 is between both).
  python tools/unreal/run_ue.py move_start "Wijk" "start" --cmd tools/unreal/move_start.py"""
import unreal

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Maps/Wijk")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
starts = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "PlayerStart"]
assert len(starts) == 1, starts
z = starts[0].get_actor_location().z
starts[0].modify()   # marks its own (World Partition) package dirty, or it is not saved
starts[0].set_actor_location(unreal.Vector(-1260.0, -7000.0, z), False, False)   # same as tools/unreal/build_district.py
les.save_current_level()
unreal.log_warning(f"[start] PlayerStart now at {starts[0].get_actor_location()}")
