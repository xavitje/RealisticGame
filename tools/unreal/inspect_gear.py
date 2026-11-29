"""M0 diagnosis: materials/textures of the imported gear and bounds of the heist belt."""
import unreal

for p in ("/Game/Lab/Gear/rifle/rifle/StaticMeshes/rifle", "/Game/Lab/Gear/pistol/pistol/StaticMeshes/pistol",
          "/Game/Lab/Gear/flashlight/flashlight/StaticMeshes/flashlight"):
    sm = unreal.load_asset(p)
    for s in sm.static_materials:
        mi = s.material_interface
        tex = []
        if isinstance(mi, unreal.MaterialInstanceConstant):
            tex = [(str(v.parameter_info.name), v.parameter_value.get_name() if v.parameter_value else None)
                   for v in mi.texture_parameter_values]
        unreal.log_warning(f"[ue] gear {sm.get_name()} slot {s.material_slot_name}: {mi.get_path_name() if mi else None} {tex}")
for p in unreal.EditorAssetLibrary.list_assets("/Game/Heist/Props", recursive=True):
    a = unreal.load_asset(p)
    if isinstance(a, (unreal.StaticMesh, unreal.SkeletalMesh)):
        b = a.get_bounds()
        unreal.log_warning(f"[ue] prop {p} {type(a).__name__} origin {b.origin} extent {b.box_extent}")
for p in unreal.EditorAssetLibrary.list_assets("/Game/Lab/Gear", recursive=True):
    unreal.log_warning(f"[ue] asset {p}")
