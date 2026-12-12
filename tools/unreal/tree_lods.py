"""12-12: classic LODs on the scanned tree protos (SM_tile_proto_<scan>, ~21-44k triangles, no Nanite, one LOD).
A park view with ~100 trees drew 45 M primitives (shadow passes included) and ran at GPU 25 ms (parkgazon -8_6).
Run in the editor (StaticMeshEditorSubsystem is not in the commandlet):
  python tools/unreal/run_ue.py tree_lods "Boom LODs" "lods" "--args=-ExecutePythonScript=D:/RG_y/tools/unreal/tree_lods.py"
"""
import unreal

G = "/Game/PolderTegels/Meshes"
# leaf cards fall apart under strong reduction: the far steps keep a quarter / an eighth, only when the tree is small
STEPS = ((1.0, 1.0), (0.5, 0.4), (0.25, 0.18), (0.12, 0.07))
R = getattr(unreal, "StaticMeshReductionSettings", None) or unreal.EditorScriptingMeshReductionSettings
done, undone = [], []
NOT_TREES = ("gras_", "koe", "paard", "schaap")    # the grass tufts and the animals share the proto folder
for p in unreal.EditorAssetLibrary.list_assets(G, recursive=False):
    name = p.rsplit("/", 1)[-1].split(".")[0]
    if not name.startswith("SM_tile_proto_"):
        continue
    sm = unreal.load_asset(p.split(".")[0])
    if name[len("SM_tile_proto_"):].startswith(NOT_TREES):   # small on screen even close by: they would sit on LOD 2-3
        if isinstance(sm, unreal.StaticMesh) and sm.get_num_lods() > 1:
            unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).remove_lods(sm)
            unreal.EditorAssetLibrary.save_loaded_asset(sm)
            undone.append(name)
        continue
    if not isinstance(sm, unreal.StaticMesh) or sm.get_editor_property("nanite_settings").enabled or sm.get_num_lods() >= len(STEPS):
        continue
    opts = (getattr(unreal, "StaticMeshReductionOptions", None) or unreal.EditorScriptingMeshReductionOptions)()
    opts.set_editor_property("auto_compute_lod_screen_size", False)
    opts.set_editor_property("reduction_settings", [R(percent_triangles=t, screen_size=s) for t, s in STEPS])
    n = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_lods(sm, opts)
    assert n >= len(STEPS), f"LODs failed for {name}: {n}"
    unreal.EditorAssetLibrary.save_loaded_asset(sm)
    done.append(name)
unreal.log_warning(f"[ue] tree LODs: {len(done)} protos {done}; LODs removed from {len(undone)} non-trees")
unreal.SystemLibrary.quit_editor()
