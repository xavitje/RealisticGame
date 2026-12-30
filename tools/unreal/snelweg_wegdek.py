"""30-12: the motorway in SM_tile_8_-10: the polder's asphalt (no colour seam) and back up to 2 cm, level with the ramp at x = 900 (wereld_grond3.py
had lowered it). All Real_asphalt left in that mesh is motorway. Safe to repeat; run it after wereld_grond3.py LAB_STAP=mesh.
  LAB_KAART=0 LAB_KETEN=snelweg_wegdek   (GeometryScripting)"""
import unreal

A, SEL, TRI = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshSelection, unreal.GeometryScriptMeshSelectionType.TRIANGLES


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def top(dm, ids):
    return max(v.z for i in ids for v in unreal.GeometryScript_MeshQueries.get_triangle_positions(dm, i) if isinstance(v, unreal.Vector))


sm, dm = unreal.load_asset("/Game/Stad2Tegels/Meshes/SM_tile_8_-10"), unreal.DynamicMesh()
slots = [str(m.material_slot_name) for m in sm.static_materials]
slot = slots.index("Real_asphalt")
A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
s = pick(SEL.select_mesh_elements_by_material_id(dm, slot, TRI), unreal.GeometryScriptMeshSelection)
ids = pick(SEL.convert_mesh_selection_to_index_array(dm, s), unreal.Array)
z = top(dm, ids)
assert -8 < z < 2.1, f"asphalt at {z} cm"
if z < 1.95:
    unreal.GeometryScript_MeshTransforms.translate_mesh_selection(dm, s, unreal.Vector(0, 0, 2 - z))
    assert abs(top(dm, ids) - 2) < 0.05
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots and sm.get_editor_property("nanite_settings").enabled
mi = unreal.load_asset("/Game/PolderTegels/Materials/Instances/MI_P_asfalt")
assert mi
sm.set_material(slot, mi)
assert unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
unreal.log_warning(f"[snelweg] {len(ids)} faces of 8_-10 from {z:.2f} to 2 cm, polder asphalt")
