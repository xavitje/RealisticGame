"""M1: does Pieter_Heist's outfit mesh have finger bones (the visible hands stayed open while the body's fingers bent)?"""
import unreal
reg = unreal.AssetRegistryHelpers.get_asset_registry()
for a in reg.get_assets_by_path("/Game/MetaHumans/Pieter_Heist", recursive=True):
    if str(a.asset_class_path.asset_name) == "SkeletalMesh":
        m = a.get_asset()
        names = [str(n) for n in unreal.SkeletalMeshEditorSubsystem.get_bone_names(m)] if hasattr(unreal.SkeletalMeshEditorSubsystem, "get_bone_names") else []
        if not names:
            try:
                names = [str(m.get_editor_property("skeleton").get_reference_pose().get_bone_names())]
            except Exception as e:
                names = [str(e)]
        fing = [n for n in names if "index" in n.lower()]
        unreal.log_warning(f"[outfit] {a.package_name}: {len(names)} bones, index bones {fing[:6]}, mats {len(m.materials)}")
