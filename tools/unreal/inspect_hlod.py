"""M0 diagnosis (Rafi 29-11: in the game every house is the coarse version with holes): HLOD actors in the Wijk."""
import collections
import unreal

unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
wpl = unreal.WorldPartitionBlueprintLibrary
descs = wpl.get_actor_descs()
c = collections.Counter(str(d.native_class.get_name()) if d.native_class else "?" for d in descs)
unreal.log_warning(f"[ue] hlod: {len(descs)} actor descs: {c.most_common(8)}")
unreal.SystemLibrary.quit_editor()
