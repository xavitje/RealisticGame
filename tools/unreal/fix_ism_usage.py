"""Materials drawn on instanced meshes (the Wereld's ISM/HISM tiles and props) need the InstancedStaticMeshes usage
flag on their root material: a cooked game or -game cannot compile that permutation and draws the default grey grid
(13-12 museum toilets; the -game log listed 3074 instances under /Game). For every material/instance under /Game:
our own root materials get the flag; roots outside /Game (/InterchangeAssets/gltf/M_Default, ...) get a /Game copy
with the flags (as fix_gear_nanite.py) and the instance is re-parented to it. Only changed assets are saved.
  python tools/unreal/run_ue.py fix_ism_usage "ISM" "usage flags" --cmd tools/unreal/fix_ism_usage.py
  (LAB_ISM_RESAVE=/Game/Stad2Tegels also resaves the instances under that path)"""
import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game"], True)
DEST = "/Game/Lab/Materials"
U = unreal.MaterialUsage
copies, flagged = {}, set()


def flag(m):
    """Set ISM (and Nanite) usage on a root material once; True if it changed."""
    p = m.get_path_name()
    if p in flagged:
        return False
    flagged.add(p)
    changed = False
    for prop, use in (("used_with_instanced_static_meshes", U.MATUSAGE_INSTANCED_STATIC_MESHES),
                      ("used_with_nanite", U.MATUSAGE_NANITE)):
        if not m.get_editor_property(prop):
            mel.set_material_usage(m, use)
            changed = True
    if changed:
        mel.recompile_material(m)
        eal.save_loaded_asset(m, False)
        unreal.log_warning(f"[ism] {p}: usage set")
    return changed


def local_base(base):
    """A /Game copy of an outside base (material or instance chain), flags on its root."""
    src = base.get_path_name().split(".")[0]
    if src not in copies:
        dst = f"{DEST}/Ext_{base.get_name()}"
        if not eal.does_asset_exist(dst):
            assert eal.duplicate_asset(src, dst), f"cannot copy {src}"
        m = unreal.load_asset(dst)
        if isinstance(m, unreal.Material):
            flag(m)
        else:
            up = m.get_editor_property("parent")
            if up and not up.get_path_name().startswith("/Game/"):
                mel.set_material_instance_parent(m, local_base(up))
                mel.update_material_instance(m)
            else:
                flag(root(m))
        eal.save_loaded_asset(m, False)
        copies[src] = m
        unreal.log_warning(f"[ism] base {src} -> {dst}")
    return copies[src]


def root(m):
    while isinstance(m, unreal.MaterialInstance) and m.get_editor_property("parent"):
        m = m.get_editor_property("parent")
    return m


# 15-12 cooked run: 702 instances under /Game/Stad2Tegels still logged "missing usage flag InstancedStaticMeshes ...
# will recompile every editor launch until resaved" although their root has the flag: an instance with static
# parameters keeps its own usage list, so those get updated and saved again. LAB_ISM_RESAVE=/Game/Stad2Tegels
RESAVE = __import__("os").environ.get("LAB_ISM_RESAVE", "")
moved = resaved = 0
for d in reg.get_assets_by_path("/Game", recursive=True):
    cls = str(d.asset_class_path.asset_name)
    if cls == "Material":
        flag(d.get_asset())
    elif cls == "MaterialInstanceConstant":
        mi = d.get_asset()
        parent = mi.get_editor_property("parent")
        if not parent:
            continue
        if parent.get_path_name().startswith("/Game/"):
            r = root(parent)
            if r.get_path_name().startswith("/Game/"):
                flag(r)
                if RESAVE and mi.get_path_name().startswith(RESAVE):
                    mel.update_material_instance(mi)
                    eal.save_loaded_asset(mi, False)
                    resaved += 1
            continue                       # its /Game parent chain is fixed when that parent comes by
        mel.set_material_instance_parent(mi, local_base(parent))
        mel.update_material_instance(mi)
        eal.save_loaded_asset(mi, False)
        moved += 1
unreal.log_warning(f"[ism] {len(flagged)} root materials checked, {moved} instances re-parented to /Game copies, {resaved} resaved")
