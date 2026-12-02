"""Wereld ronde 4: the window grid on the blind 3DBAG walls without a tile re-import: re-parent the existing
MI_Bag_wall instances (Wijk and city tiles) to M_BagWall (build_level.master_bag_wall); their brick textures, tint and
scale parameters carry over by name. build_district.py does the same on a re-import.

  python tools/unreal/run_ue.py bag_wall "Bag wall" "materials" --cmd tools/unreal/bag_wall.py
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

mel = unreal.MaterialEditingLibrary
done = []
for root in ("/Game/Wijk", "/Game/StadTegels"):
    bl.G = root
    master = bl.master_bag_wall()
    mi = unreal.load_asset(f"{root}/Materials/Instances/MI_Bag_wall")
    assert isinstance(mi, unreal.MaterialInstanceConstant), root
    mel.set_material_instance_parent(mi, master)
    mel.update_material_instance(mi)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    names = [str(p.parameter_info.name) for p in mi.get_editor_property("texture_parameter_values")]
    assert {"Diff", "Normal", "Rough"} <= set(names), names
    done.append(mi.get_path_name().split(".")[0])
unreal.log_warning(f"[ue] bag wall: {done} on M_BagWall")
