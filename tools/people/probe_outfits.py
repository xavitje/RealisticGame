"""Niveau 8 (mensen): list the colour/texture parameters each Fab outfit exposes (GUI task, no cloud, no build).

Run: python tools/people/run_ue.py probe_outfits
Every wardrobe item is put on a throw-away copy of a preset and assembled for preview; the instance parameter names
and types go to Saved/outfit_params.json, so make_people.py can colour the heist/mission/undercover sets by name.
"""
import json

import unreal

unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game", "/MetaHumanCharacter/Optional"], True)
reg = unreal.AssetRegistryHelpers.get_asset_registry()
items = [a for a in reg.get_assets_by_path("/Game", recursive=True) if str(a.asset_name).startswith("WI_")]
mhs = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
# a rigged character: on an unrigged copy every item reported zero parameters. Pieter is not saved here, and
# make_people.py sets his outfit again anyway.
ch = unreal.load_asset("/Game/Mensen/Pieter")
out = {}
for a in items:
    wi = a.get_asset()
    coll = ch.internal_collection
    keys = coll.get_item_keys_for_wardrobe_item(wi)
    key = keys[0] if keys else coll.try_add_item_from_wardrobe_item("Outfits", wi)
    coll.default_instance.set_single_slot_selection("Outfits", key)
    try:
        assert mhs.try_add_object_to_edit(ch)
        mhs.assemble_for_preview(character=ch)
        params = coll.default_instance.get_instance_parameters(item_path=unreal.MetaHumanPaletteItemPath(item_key=key))
        out[str(a.package_name)] = {str(p.name): str(p) for p in params}
    except Exception as e:
        out[str(a.package_name)] = f"FAILED: {e}"
    finally:
        if mhs.is_object_added_for_editing(ch):
            mhs.remove_object_to_edit(ch)
    unreal.log(f"[mensen] {a.package_name}: {out[str(a.package_name)]}")
path = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "outfit_params.json"
with open(path, "w") as f:
    json.dump(out, f, indent=1)
unreal.SystemLibrary.quit_editor()
