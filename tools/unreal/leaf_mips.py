"""City tree leaves (MI_Prop_leaf_*) keep their coverage in the far mips, as the polder scan leaves (build_district):
plain alpha mips fall under the clip far away and only bare grey branches stay (Rafi 07-12, the park by midden).
  LAB_UEPROJ=... python tools/unreal/run_ue.py leaf_mips "Leaf mips" "x" --cmd tools/unreal/leaf_mips.py
"""
import unreal

eal = unreal.EditorAssetLibrary
done = []
for path in eal.list_assets("/Game/Lab/Materials/Instances", recursive=False):
    if "MI_Prop_leaf_" not in path:
        continue
    mi = unreal.load_asset(path)
    for tp in mi.get_editor_property("texture_parameter_values"):
        t = tp.get_editor_property("parameter_value")
        if not t or t.get_editor_property("do_scale_mips_for_alpha_coverage"):
            continue
        t.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        t.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, 0.33))
        eal.save_loaded_asset(t)
        done.append(t.get_name())
unreal.log_warning(f"[ue] leaf mips: {done}")
