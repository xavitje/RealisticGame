"""Game M2: add ULabCombatComponent (health, shooting) to BP_LabPlayer, once; leaves the rest of the blueprint alone.
  python tools/unreal/run_ue.py add_combat "Speler" "gevecht" --cmd tools/unreal/add_combat.py"""
import unreal

PATH = "/Game/Lab/Player/BP_LabPlayer"
bp = unreal.load_asset(PATH)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
lib = unreal.SubobjectDataBlueprintFunctionLibrary


def names():
    return [lib.get_object(lib.get_data(h)).get_class().get_name() for h in sds.k2_gather_subobject_data_for_blueprint(bp)]


if "LabCombatComponent" not in names():
    root = sds.k2_gather_subobject_data_for_blueprint(bp)[0]
    sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.LabCombatComponent, blueprint_context=bp))
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    unreal.EditorAssetLibrary.save_loaded_asset(bp)
assert "LabCombatComponent" in names(), names()
unreal.log_warning(f"[combat] {PATH}: {names()}")
