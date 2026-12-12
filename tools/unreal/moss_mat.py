"""Rebuild M_ScanMoss and point MI_Real_tiles_mos at it with a moss amount (tuning without a tile re-import).
run: python tools/unreal/run_ue.py moss_mat "Mos" "x" --cmd D:/RG_y/tools/unreal/moss_mat.py  (LAB_MOSS=1.6)"""
import os, sys
import unreal
os.environ["LAB_NO_AUTORUN"] = "1"
sys.path.insert(0, os.path.dirname(__file__))
import build_level as bl
bl.G = "/Game/Stad2Tegels"
m = bl.master_scan_moss()
m.set_editor_property("used_with_nanite", True)
unreal.MaterialEditingLibrary.recompile_material(m)
bl.eal.save_loaded_asset(m)
mi = unreal.load_asset(f"{bl.G}/Materials/Instances/MI_Real_tiles_mos")
unreal.MaterialEditingLibrary.set_material_instance_parent(mi, m)
unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "Moss", float(os.environ.get("LAB_MOSS", "1.0")))
bl.eal.save_loaded_asset(mi)
unreal.log_warning(f"[ue] moss material rebuilt, Moss={os.environ.get('LAB_MOSS', '1.0')}")
