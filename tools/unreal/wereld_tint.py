"""Wereld ronde 3: build_district.UE_TINT on the existing tile material instances (Wijk and city tiles), without a
tile re-import: pantiles and the plain 3DBAG walls read salmon pink from a distance.

  python tools/unreal/run_ue.py wereld_tint "Wereld tint" "materials" --cmd tools/unreal/wereld_tint.py
"""
import unreal

UE_TINT = {"Gevel_roof": (0.85, 0.55, 0.45), "Bag_wall": (0.55, 0.40, 0.35)}     # = build_district.UE_TINT
mel = unreal.MaterialEditingLibrary
done = []
for root in ("/Game/Wijk", "/Game/StadTegels"):
    for name, t in UE_TINT.items():
        mi = unreal.load_asset(f"{root}/Materials/Instances/MI_{name}")
        assert isinstance(mi, unreal.MaterialInstanceConstant), f"{root} MI_{name}"
        mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*t, 1.0))
        mel.update_material_instance(mi)
        unreal.EditorAssetLibrary.save_loaded_asset(mi)
        done.append(mi.get_path_name().split(".")[0])
unreal.log_warning(f"[ue] wereld tint: {done}")
