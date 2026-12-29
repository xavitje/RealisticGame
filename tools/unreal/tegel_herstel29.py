"""29-12, three spots found on the photos, in the tile meshes themselves (each once: a spot that is already done is skipped):
  SM_tile_3_-4   a new-build lawn over the clinkers of the bend (368,-328): 2 cm down, the new ground above it already has its own grass
  SM_tile_9_-10  a pavement of 12 cm across the motorway at (902,-933): flat, asphalt (it was a hole in the asphalt, so not deleted)
  SM_tile_5_-11  the river banks had lawn grass next to the meadow: meadow grass
  LAB_KAART=0 LAB_KETEN=tegel_herstel29 (GeometryScripting).  Old meshes: D:/RG_backup/wegen_2912."""
import unreal

A, SEL, TR = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshSelection, unreal.GeometryScript_MeshTransforms
M, TRI = unreal.GeometryScript_Materials, unreal.GeometryScriptMeshSelectionType.TRIANGLES


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def fix(path, box, old, down, new):
    """The faces that lie wholly in box (x0, x1, y0, y1, z0, z1; m, city), of slot old (None = every slot but new): down cm lower, material new."""
    sm, dm = unreal.load_asset(path), unreal.DynamicMesh()
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    x0, x1, y0, y1, z0, z1 = (v * 100 for v in box)
    s = pick(SEL.select_mesh_elements_in_box(dm, unreal.Box(unreal.Vector(x0, -y1, z0), unreal.Vector(x1, -y0, z1)), TRI, False, 3), unreal.GeometryScriptMeshSelection)
    of = lambda n: pick(SEL.select_mesh_elements_by_material_id(dm, slots.index(n), TRI), unreal.GeometryScriptMeshSelection)
    mode = unreal.GeometryScriptCombineSelectionMode
    s = SEL.combine_mesh_selections(s, of(old or new), mode.INTERSECTION if old else mode.SUBTRACT)
    ids = pick(SEL.convert_mesh_selection_to_index_array(dm, s), unreal.Array)
    if not len(ids):
        unreal.log_warning(f"[herstel] {path}: nothing there, already done")
        return
    if down:
        TR.translate_mesh_selection(dm, s, unreal.Vector(0, 0, -down))
    if new:
        for t in ids:
            M.set_triangle_material_id(dm, t, slots.index(new), True)
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, (path, "material slots changed")
    assert sm.get_editor_property("nanite_settings").enabled, (path, "Nanite went off")
    assert unreal.EditorAssetLibrary.save_loaded_asset(sm, False), path
    unreal.log_warning(f"[herstel] {path}: {len(ids)} faces, {down} cm down, material {new or 'kept'}")


S2 = "/Game/Stad2Tegels/Meshes/SM_tile_"
fix(S2 + "3_-4", (366.9, 400.1, -326.4, -313.6, 0.005, 0.015), "NB_gras", 2, None)
fix("/Game/StadTegels/Meshes/SM_tile_9_-10", (899.9, 904.1, -941.1, -925.9, -0.03, 0.2), None, 10, "Real_asphalt")
fix(S2 + "5_-11", (499.9, 600.1, -1100.1, -1033.4, -3, 0.005), "Real_grass", 0, "Rand_gras")
