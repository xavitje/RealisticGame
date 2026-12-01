"""Gear/part materials whose parent is an Interchange base outside /Game (/InterchangeAssets/gltf/M_Default, M_Sheen)
lack the Nanite usage flag, so a cooked game or -game draws those Nanite meshes with the default material (stad
thread 1-12: rifle, flashlight, duty belt). Copy each such base into /Game/Lab/Materials with the Nanite usage set and
re-parent the instances to the copy.
  python tools/unreal/run_ue.py fix_gear_nanite "Gear" "nanite usage" --cmd tools/unreal/fix_gear_nanite.py"""
import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game/Lab", "/Game/Heist/Props/duty_belt"], True)
DEST = "/Game/Lab/Materials"
copies = {}


def local_base(base):
    """A /Game copy of base (a Material or an instance chain ending in one) with Nanite usage on the root material."""
    src = base.get_path_name().split(".")[0]
    if src not in copies:
        dst = f"{DEST}/Ext_{base.get_name()}"
        if not eal.does_asset_exist(dst):
            assert eal.duplicate_asset(src, dst), f"cannot copy {src}"
        m = unreal.load_asset(dst)
        if isinstance(m, unreal.Material):
            mel.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE)
            mel.recompile_material(m)
        else:   # an instance (M_Default is one): its own parent gets the same treatment
            up = m.get_editor_property("parent")
            if up and not up.get_path_name().startswith("/Game/"):
                mel.set_material_instance_parent(m, local_base(up))
                mel.update_material_instance(m)
        eal.save_loaded_asset(m)
        copies[src] = m
        unreal.log_warning(f"[gear] base {src} -> {dst}")
    return copies[src]


n = 0
for path in ("/Game/Lab/Gear", "/Game/Lab/Parts", "/Game/Heist/Props/duty_belt"):
    for d in reg.get_assets_by_path(path, recursive=True):
        if str(d.asset_class_path.asset_name) == "Material":     # a plain material of our own: the flag itself
            m = d.get_asset()
            if not m.get_editor_property("used_with_nanite"):
                mel.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE)
                mel.recompile_material(m)
                eal.save_loaded_asset(m)
                unreal.log_warning(f"[gear] {d.package_name}: Nanite usage set")
            continue
        if str(d.asset_class_path.asset_name) != "MaterialInstanceConstant":
            continue
        mi = d.get_asset()
        parent = mi.get_editor_property("parent")
        if not parent or parent.get_path_name().startswith("/Game/"):
            continue
        mel.set_material_instance_parent(mi, local_base(parent))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi)
        n += 1
        unreal.log_warning(f"[gear] {d.package_name}: {parent.get_path_name()} -> local copy")
unreal.log_warning(f"[gear] {n} instances re-parented")
