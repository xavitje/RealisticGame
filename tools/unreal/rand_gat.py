"""28-12: the old ring ground SM_rand still has grass at z=0 over the Amstel of stad2 tile 5_-11 (that tile has its own banks and meadow).
Deletes the SM_rand faces that lie inside the tile, and the old road under bridge 1; lists the ones that stick out (they stay). LAB_PROEF=1: only list.
LAB_KAART=0 LAB_KETEN=rand_gat (wereld_keten.py, GeometryScripting)"""
import os

import unreal

A, Q, SEL = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries, unreal.GeometryScript_MeshSelection
X0, X1, Y0, Y1 = 500, 600, -1100, -1000


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


sm, dm = unreal.load_asset("/Game/Stad/Meshes/SM_rand"), unreal.DynamicMesh()
A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
inside, out = [], []
for i in range(Q.get_num_triangle_i_ds(dm)):
    v = [(q.x / 100, -q.y / 100, q.z / 100) for q in Q.get_triangle_positions(dm, i) if isinstance(q, unreal.Vector)]
    if len(v) != 3 or max(p[0] for p in v) <= X0 + .1 or min(p[0] for p in v) >= X1 - .1 or max(p[1] for p in v) <= Y0 + .1 or min(p[1] for p in v) >= Y1 - .1:
        continue
    whole = all(X0 - .1 < p[0] < X1 + .1 and Y0 - .1 < p[1] < Y1 + .1 for p in v) or all(512 < p[0] < 578 and -1040 < p[1] < -990 for p in v)     # or the old road over the water, under bridge 1
    (inside if whole else out).append(i)
    unreal.log_warning(f"[rand] {'in' if whole else 'OUT'} " + " ".join(f"({x:.0f},{y:.0f},{z:.2f})" for x, y, z in v))
unreal.log_warning(f"[rand] {len(inside)} faces inside the tile, {len(out)} stick out")
if inside and not os.environ.get("LAB_PROEF"):
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    ids = pick(SEL.convert_index_array_to_mesh_selection(dm, inside, unreal.GeometryScriptMeshSelectionType.TRIANGLES), unreal.GeometryScriptMeshSelection)
    unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, ids)
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
    unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
    unreal.log_warning(f"[rand] {len(inside)} faces deleted, saved")
