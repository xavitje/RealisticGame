import unreal
out = []
for cls in ["IKRetargetBatchOperation", "IKRetargeterController", "IKRigController", "IKRetargetFactory",
            "IKRigDefinitionFactory", "RetargetOpsLibrary", "IKRetargetEditorSubsystem"]:
    c = getattr(unreal, cls, None)
    out.append(f"{cls}: " + (", ".join(m for m in dir(c) if not m.startswith("_")) if c else "MISSING"))
reg = unreal.AssetRegistryHelpers.get_asset_registry()
for path in ["/Game/MetaHumans", "/Game/Mensen"]:
    for a in reg.get_assets_by_path(path, recursive=True):
        out.append(f"ASSET {a.package_name} {a.asset_class_path.asset_name}")
open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "probe.txt", "w").write("\n".join(out))
