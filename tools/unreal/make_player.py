"""Game M1: BP_LabPlayer = the Game Animation Sample's SandboxCharacter_CMC (motion matching, crouch, sprint, traversal,
replication) + our ULabPlayerComponent (Pieter as body, gear, first person). ALabGameMode spawns it.
  python tools/unreal/run_ue.py make_player "Speler" "BP_LabPlayer" --cmd tools/unreal/make_player.py"""
import unreal

eal = unreal.EditorAssetLibrary
PATH, NAME = "/Game/Lab/Player", "BP_LabPlayer"
if eal.does_asset_exist(f"{PATH}/{NAME}"):
    eal.delete_asset(f"{PATH}/{NAME}")
parent = unreal.load_asset("/Game/Blueprints/SandboxCharacter_CMC").generated_class()
f = unreal.BlueprintFactory()
f.set_editor_property("parent_class", parent)
bp = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, PATH, unreal.Blueprint, f)
assert bp, "could not create BP_LabPlayer"
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
root = sds.k2_gather_subobject_data_for_blueprint(bp)[0]
params = unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.LabPlayerComponent, blueprint_context=bp)
handle, fail = sds.add_new_subobject(params)
assert not fail.is_empty() is False or str(fail) == "", f"add component failed: {fail}"
unreal.BlueprintEditorLibrary.compile_blueprint(bp)
eal.save_loaded_asset(bp)
names = [unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h)).get_class().get_name()
         for h in sds.k2_gather_subobject_data_for_blueprint(bp)]
assert "LabPlayerComponent" in names, names
unreal.log_warning(f"[player] {PATH}/{NAME}: {len(names)} components, LabPlayerComponent added")
