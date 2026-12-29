"""MI_HL_alu (the halls' copings, sills, downpipes) to coated anthracite in place, as tools/facade/hallen.py now
exports it: bare metallic alu glowed as a white outline on the low office roof's coping (09-12). No mesh rebuild.

  python tools/unreal/run_ue.py fix_alu "HL_alu" "roughness" --cmd tools/unreal/fix_alu.py
"""
import unreal

mel = unreal.MaterialEditingLibrary
for g in ("/Game/Stad2Tegels", "/Game/StadTegels"):
    p = f"{g}/Materials/Instances/MI_HL_alu"
    if not unreal.EditorAssetLibrary.does_asset_exist(p):
        continue
    m = unreal.load_asset(p)
    was = mel.get_material_instance_scalar_parameter_value(m, "Roughness")
    mel.set_material_instance_scalar_parameter_value(m, "Roughness", 0.55)
    mel.set_material_instance_scalar_parameter_value(m, "Metallic", 0.0)
    mel.set_material_instance_vector_parameter_value(m, "Color", unreal.LinearColor(0.10, 0.10, 0.11, 1.0))
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    unreal.log_warning(f"[alu] {p}: roughness {was:.2f} -> 0.55, metallic 0, anthracite 0.10, emissive params {[n for n in mel.get_scalar_parameter_names(m) if 'mis' in str(n).lower()]}")
