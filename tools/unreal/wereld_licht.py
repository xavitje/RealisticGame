"""10-12: the Wereld's exposure (build_world_city.light: EV100 13-15.5) and M_Glass's tone (build_level.GLASS_*) in place,
without a rebuild: M_Glass is edited, not recreated (every window slot keeps pointing at it).
  python tools/unreal/run_ue.py wereld_licht "Wereld licht" "EV13 + glas" "--args=-ExecutePythonScript=D:/RG_y/tools/unreal/wereld_licht.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_level as bl  # noqa: E402
import build_world_city as bwc  # noqa: E402

mel = unreal.MaterialEditingLibrary
m = unreal.load_asset(f"{bl.G}/Materials/M_Glass")
assert m, "no M_Glass"
c = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
r = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_ROUGHNESS)
c.set_editor_property("constant", unreal.LinearColor(*bl.GLASS_RGB, 1))
r.set_editor_property("r", bl.GLASS_ROUGH)
mel.recompile_material(m)
unreal.EditorAssetLibrary.save_loaded_asset(m)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.light()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[licht] M_Glass {bl.GLASS_RGB} rough {bl.GLASS_ROUGH}; Wereld exposure EV100 13-15.5; saved")
unreal.SystemLibrary.quit_editor()
