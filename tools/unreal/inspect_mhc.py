"""M0 diagnosis: properties of the MetaHuman component and the face/body anim settings of one walker."""
import unreal

unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
acts = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
p = next(a for a in acts if a.get_class().get_name().startswith("BP_") and "leven" in [str(t) for t in a.tags])
for c in p.get_components_by_class(unreal.ActorComponent):
    if c.get_class().get_name() in ("MetaHumanComponentUE", "LODSyncComponent") or c.get_name() in ("Face", "Body"):
        for name in sorted(dir(c)):
            if name.startswith("_") or callable(getattr(type(c), name, None)):
                continue
            try:
                v = c.get_editor_property(name)
            except Exception:
                continue
            if c.get_name() in ("Face", "Body") and not any(k in name for k in ("anim", "post", "lod", "uro", "update", "leader", "tick", "skin")):
                continue
            unreal.log_warning(f"[ue] prop {c.get_name()}.{name} = {str(v)[:120]}")
unreal.SystemLibrary.quit_editor()
