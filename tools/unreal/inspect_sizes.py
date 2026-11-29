"""M0 check (Rafi 29-11: the van was smaller than a person): real size of every car mesh and the player's body in Unreal."""
import unreal

for p in unreal.EditorAssetLibrary.list_assets("/Game/Life/CarsLean", recursive=True):
    a = unreal.load_asset(p)
    if isinstance(a, unreal.StaticMesh) and a.get_name().endswith("_full"):
        e = a.get_bounds().box_extent
        unreal.log_warning(f"[size] {a.get_name()}: {2 * e.x / 100:.2f} x {2 * e.y / 100:.2f} x {2 * e.z / 100:.2f} m")
for p in ("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple", "/Game/MetaHumans/Pieter_Heist/Body/SKM_Pieter_Heist_BodyMesh"):
    a = unreal.load_asset(p)
    if a:
        e = a.get_bounds().box_extent
        unreal.log_warning(f"[size] {a.get_name()}: height {2 * e.z / 100:.2f} m")
