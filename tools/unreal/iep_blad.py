"""28-12: the leaf cards of the street elms were opaque pale squares: their material is called "foliage", build_district did
not know that word (LEAFY) and gave them the bark master M_LeafBark. Puts them on the lime's leaf master, without a reimport.
  LAB_UEPROJ=... python tools/unreal/run_ue.py iep_blad "Iep blad" "x" --cmd tools/unreal/iep_blad.py
"""
import unreal

eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
MESH = "/Game/PolderTegels/Meshes/SM_tile_proto_"


def slots(scan):
    mesh = unreal.load_asset(MESH + scan)
    assert mesh, scan
    return [(str(s.get_editor_property("material_slot_name")), s.get_editor_property("material_interface")) for s in mesh.get_editor_property("static_materials")]


leaf = next(mi.get_editor_property("parent") for _, mi in slots("linde_1") if mi.get_editor_property("parent").get_name() == "M_Leaf")
done = []
for scan in ("straat_iep_1", "straat_iep_3"):
    for name, mi in slots(scan):
        unreal.log_warning(f"[ue] {scan} {name}: {mi.get_name()} <- {mi.get_editor_property('parent').get_name()}")
        if "foliage" not in (name + mi.get_name()).lower():
            continue
        tex = mel.get_material_instance_texture_parameter_value(mi, "Diff")
        tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        tex.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, 0.33))
        eal.save_loaded_asset(tex)
        mel.set_material_instance_parent(mi, leaf)
        mel.set_material_instance_texture_parameter_value(mi, "Diff", tex)      # its return value is always False: read it back
        assert mel.get_material_instance_texture_parameter_value(mi, "Diff") == tex, mi.get_name()
        mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(0.8, 0.82, 0.78, 1))
        for k, v in dict(Trans=0.25, Rough=0.8, Spec=0.25).items():
            mel.set_material_instance_scalar_parameter_value(mi, k, v)
        mel.update_material_instance(mi)
        assert mi.get_editor_property("parent") == leaf and mi.get_blend_mode() == unreal.BlendMode.BLEND_MASKED, mi.get_name()
        assert not tex.get_editor_property("compression_no_alpha"), tex.get_name()
        eal.save_loaded_asset(mi)
        done.append(mi.get_name())
assert len(done) == 2, done
unreal.log_warning(f"[ue] iep_blad: {done} on M_Leaf")
