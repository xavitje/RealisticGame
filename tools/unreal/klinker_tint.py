"""Stadsaudit 09-12: the old klinkers (floor_klinkers_01, a yellow scan) read ochre/sand in Unreal (gordel strips under the
street trees, stadshart square, snelweg verges). Sets build_district.UE_TINT["Real_klinkers"] on the existing klinker
instances, without a tile re-import (same idea as wereld_tint.py).

  python tools/unreal/run_ue.py klinker_tint "Klinker tint" "materials" --cmd tools/unreal/klinker_tint.py
"""
import unreal

# = build_district.UE_TINT["Real_klinkers"]: scan mean sRGB (150,129,90) -> ~ (112,84,76), the grey red-brown of Dutch klinkers
TINT = (0.50, 0.40, 0.70)
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
done = []
for root in ("/Game/Stad2Tegels", "/Game/Wijk"):
    for path in eal.list_assets(f"{root}/Materials/Instances", recursive=False):
        if not path.split("/")[-1].startswith("MI_Real_klinkers"):
            continue
        mi = unreal.load_asset(path)
        assert isinstance(mi, unreal.MaterialInstanceConstant), path
        old = mel.get_material_instance_vector_parameter_value(mi, "Tint")
        mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*TINT, 1.0))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
        done.append(f"{path.split('.')[0]} was {old.r:.2f},{old.g:.2f},{old.b:.2f}")
assert done, "no MI_Real_klinkers* found"
unreal.log_warning(f"[ue] klinker tint ({len(done)}): {done}")
