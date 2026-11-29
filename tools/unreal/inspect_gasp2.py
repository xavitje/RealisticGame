"""M1: GASP character variables, components and camera enums (to hook our player onto it)."""
import unreal

for e in ("/Game/Blueprints/Cameras/E_CameraMode", "/Game/Blueprints/Cameras/E_CameraStyle", "/Game/Blueprints/Data/E_Gait", "/Game/Blueprints/Data/E_Stance"):
    en = unreal.load_asset(e)
    if en:
        names = [unreal.EnumLibrary if False else str(x) for x in range(0)]
        try:
            names = [en.get_display_name_text_by_index(i) for i in range(en.num_enums() - 1)]
        except Exception as ex:
            names = [str(ex)]
        unreal.log_warning(f"[g2] enum {e.split('/')[-1]}: {[str(n) for n in names]}")
bp = unreal.load_asset("/Game/Blueprints/SandboxCharacter_CMC")
gc = bp.generated_class()
cdo = unreal.get_default_object(gc)
for c in cdo.get_components_by_class(unreal.ActorComponent):
    unreal.log_warning(f"[g2] comp {c.get_name()} {c.get_class().get_name()}")
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
for h in sds.k2_gather_subobject_data_for_blueprint(bp):
    d = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)
    o = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(d)
    unreal.log_warning(f"[g2] sub {o.get_name() if o else None} {o.get_class().get_name() if o else ''}")
props = [p for p in dir(cdo) if not p.startswith("_")]
unreal.log_warning(f"[g2] parent {gc.get_super_class().get_name() if hasattr(gc, 'get_super_class') else unreal.SystemLibrary.get_class_display_name(gc)}")
