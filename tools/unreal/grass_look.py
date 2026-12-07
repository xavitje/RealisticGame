"""Meadow blades (Poly Haven foliage on M_Leaf, Trans 0.6) to build_district.GRASS_TINT / GRASS_TRANS without a
re-import: up close the sunlit tufts read as yellow dots (Rafi 07-12).
  LAB_UEPROJ=... python tools/unreal/run_ue.py grass_look "Grass look" "x" --cmd tools/unreal/grass_look.py
"""
import unreal

TINT, TRANS = (1.05, 1.2, 0.8), 0.35      # = build_district.GRASS_TINT, GRASS_TRANS
mel, eal = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
done = []
for path in eal.list_assets("/Game/PolderTegels/Materials/Instances", recursive=False):
    mi = unreal.load_asset(path)
    if not isinstance(mi, unreal.MaterialInstanceConstant) or "M_Leaf" != mi.get_editor_property("parent").get_name():
        continue
    if abs(mel.get_material_instance_scalar_parameter_value(mi, "Trans") - 0.6) > 1e-3:
        continue                                  # tree leaves have 0.25
    mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*TINT, 1.0))
    mel.set_material_instance_scalar_parameter_value(mi, "Trans", TRANS)
    eal.save_loaded_asset(mi)
    done.append(mi.get_name())
unreal.log_warning(f"[ue] grass look on {len(done)}: {done}")
