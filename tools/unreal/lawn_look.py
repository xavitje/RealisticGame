"""City lawns (MI_Real_grass, Grass004 scan): matte and less lime. The scan's roughness map averages ~0.26, so every
park lawn and courtyard read as a wet, glossy lime sheet up close (07-12, binnenstad tile 0_5). Material-instance edit only:
Rough -> white (roughness 1), tint a duller green.
  LAB_UEPROJ=... python tools/unreal/run_ue.py lawn_look "Lawn look" "x" --cmd tools/unreal/lawn_look.py
"""
import unreal

TINT = (0.62, 0.72, 0.52)      # was wereld_ground.LAWN (0.85, 0.9, 0.72)
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
white = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
done = []
for root in ("/Game/StadTegels", "/Game/Stad2Tegels", "/Game/Stad"):
    for path in eal.list_assets(root, recursive=True):
        if path.rsplit("/", 1)[-1].split(".")[0] != "MI_Real_grass":
            continue
        mi = unreal.load_asset(path)
        mel.set_material_instance_texture_parameter_value(mi, "Rough", white)
        mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*TINT, 1.0))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
        done.append(path)
unreal.log_warning(f"[ue] lawn look on {len(done)}: {done}")
