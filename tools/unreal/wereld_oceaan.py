"""Save the Water-plugin ocean (ocean_test.py: zone, ocean with waves and tide, sea bed) in /Game/Maps/Wereld for real,
labelled zee_oceaan*, and hide the static sea (zee_water) in game and editor. zee_water keeps its lab_water tag and
collision: the swim fallback until LabSwimComponent reads the ocean's own height. Replaces an earlier copy.
The Water plugin is on in Rafi's editor (a dependency of another enabled plugin), so the actors load without
-EnablePlugins; it is passed anyway for the command-line editor.

  python tools/unreal/run_ue.py wereld_oceaan "Wereld oceaan" "zee" --timeout 2400
      "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop -ExecutePythonScript=D:/RG_x/tools/unreal/wereld_oceaan.py"
"""
import os
import pathlib
import runpy
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402  (LAB_WORLD_LIB: importing does not run it)

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for a in [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith(("zee_oceaan", "ocean_test"))]:
    eas.destroy_actor(a)
os.environ.pop("LAB_TIDE", None)              # saved at mean sea level; the tide moves it in game
g = runpy.run_path(str(ROOT / "tools" / "unreal" / "ocean_test.py"), run_name="lab_setup")
# the colour lives on a transient MID in the test: an instance asset of the ocean's material, so it is saved
comp = g["comp"]
MI = "/Game/Stad/Materials/Instances/MI_Zee_Oceaan"
mi = unreal.load_asset(MI) if unreal.EditorAssetLibrary.does_asset_exist(MI) else     unreal.AssetToolsHelpers.get_asset_tools().create_asset("MI_Zee_Oceaan", MI.rsplit("/", 1)[0],
                                                             unreal.MaterialInstanceConstant,
                                                             unreal.MaterialInstanceConstantFactoryNew())
mel = unreal.MaterialEditingLibrary
mel.set_material_instance_parent(mi, comp.get_water_material())
for n, v in g["COLOUR"]:
    old = mi.get_vector_parameter_value(n)
    mel.set_material_instance_vector_parameter_value(mi, n, unreal.LinearColor(*v, old.a))
mel.update_material_instance(mi)
unreal.EditorAssetLibrary.save_loaded_asset(mi)
comp.set_water_material(mi)
for a in eas.get_all_level_actors():
    lb = a.get_actor_label()
    if lb.startswith("ocean_test"):
        a.set_actor_label(lb.replace("ocean_test", "zee_oceaan"))
        a.tags = list(a.tags) + ["lab_zee_oceaan"]
    elif lb == "zee_water":
        a.set_actor_hidden_in_game(True)
        a.set_is_temporarily_hidden_in_editor(True)
        a.static_mesh_component.set_visibility(False)     # saved hidden; collision (the swim contract) stays
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning("[ue] Wereld oceaan: zee_oceaan zone, ocean and bed saved, zee_water hidden")
unreal.SystemLibrary.quit_editor()
