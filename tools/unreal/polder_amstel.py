"""28-12: the Amstel in the polder (polder_full.py build_river) lay at -0.50 m with its bed at -0.95, the city's water is at -1.067: a step of half a
metre where they now meet (tools/city/rivier_rand.py). Lowers the river's water 0.567 m, its bed 0.7 m and the green
under-layer (PF_ondergrond, -1.0: it would lie on the water) 1 m in the /Game/PolderTegels meshes.
Meshes only, no map; a mesh whose river is already low is skipped, so it is safe to run again. LAB_PROEF=1: only list what it would do.
  LAB_UEPROJ=... python tools/unreal/run_ue.py amstel "Amstel" "peil" "--args=-EnablePlugins=GeometryScripting -ExecutePythonScript=<repo>/tools/unreal/polder_amstel.py"
"""
import os

import unreal

A, SEL, Q = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshSelection, unreal.GeometryScript_MeshQueries
TRI, eal = unreal.GeometryScriptMeshSelectionType.TRIANGLES, unreal.EditorAssetLibrary


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def flat(dm, mats, z):
    """The faces of these materials that lie at height z (cm, all corners within 3 cm)."""
    out = []
    for m in mats:
        ids = pick(SEL.convert_mesh_selection_to_index_array(dm, pick(SEL.select_mesh_elements_by_material_id(dm, m, TRI), unreal.GeometryScriptMeshSelection)), unreal.Array)
        out += [i for i in ids if all(abs(v.z - z) < 3 for v in Q.get_triangle_positions(dm, i) if isinstance(v, unreal.Vector))]
    return out


n = 0
for path in eal.list_assets("/Game/PolderTegels/Meshes", recursive=True):
    sm = unreal.load_asset(path)
    if not isinstance(sm, unreal.StaticMesh):
        continue
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    water, mud, ver = ([i for i, s in enumerate(slots) if s.startswith(k)] for k in ("PF_water", "P_slib", "P_ver"))
    if not water:
        continue
    dm = unreal.DynamicMesh()
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    top, bed, under = flat(dm, water, -50), flat(dm, mud, -95), flat(dm, ver, -100)
    unreal.log_warning(f"[amstel] {sm.get_name()}: {len(top)} water faces, {len(bed)} bed faces, {len(under)} under-layer faces at the old level")
    if not (top or under) or os.environ.get("LAB_PROEF"):
        continue
    for faces, dz in ((top, -56.7), (bed, -70.0), (under, -100.0)):
        if faces:
            s = pick(SEL.convert_index_array_to_mesh_selection(dm, faces, TRI), unreal.GeometryScriptMeshSelection)
            unreal.GeometryScript_MeshTransforms.translate_mesh_selection(dm, s, unreal.Vector(0, 0, dz))
    assert not flat(dm, water, -50), sm.get_name()
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
    eal.save_loaded_asset(sm, False)
    n += 1
unreal.log_warning(f"[amstel] {n} meshes lowered, saved")
unreal.SystemLibrary.quit_editor()
