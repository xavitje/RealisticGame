"""M0 diagnosis (Rafi 29-11: a car right in front of the camera showed a broken low-res version): LODs of the life meshes."""
import unreal

ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.EditorStaticMeshLibrary
for folder in ("/Game/Life/CarsLean", "/Game/Life/Boats"):
    for p in unreal.EditorAssetLibrary.list_assets(folder, recursive=True):
        sm = unreal.load_asset(p)
        if not isinstance(sm, unreal.StaticMesh):
            continue
        n = sm.get_num_lods()
        sizes = [round(x, 3) for x in ses.get_lod_screen_sizes(sm)]
        tris = [sm.get_num_triangles(i) for i in range(n)]
        unreal.log_warning(f"[ue] lods {sm.get_name()}: {n} lods, screen {sizes}, tris {tris}, nanite "
                           f"{sm.get_editor_property('nanite_settings').enabled}, lod group {sm.get_editor_property('lod_group')}")
