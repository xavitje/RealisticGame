"""Read only, no map: triangles of meshes as json (m, city frame) for checks outside Unreal.  LAB_MESH=/Game/a,... LAB_UIT=out.json LAB_KETEN=mesh_dump"""
import json
import os

import unreal

A, Q, SEL, TRI = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries, unreal.GeometryScript_MeshSelection, unreal.GeometryScriptMeshSelectionType.TRIANGLES
out = {}
for path in os.environ["LAB_MESH"].split(","):
    sm, dm = unreal.load_asset(path), unreal.DynamicMesh()
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    rows = out[sm.get_name()] = []
    for m, s in enumerate(sm.static_materials):
        r = SEL.convert_mesh_selection_to_index_array(dm, next(v for v in ((lambda q: q if isinstance(q, tuple) else (q,))(SEL.select_mesh_elements_by_material_id(dm, m, TRI)))
                                                               if isinstance(v, unreal.GeometryScriptMeshSelection)))
        for i in next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, unreal.Array)):
            rows.append([str(s.material_slot_name)] + [[round(v.x / 100, 3), round(-v.y / 100, 3), round(v.z / 100, 3)] for v in Q.get_triangle_positions(dm, i) if isinstance(v, unreal.Vector)])
    unreal.log_warning(f"[dump] {sm.get_name()}: {len(rows)}")
json.dump(out, open(os.environ["LAB_UIT"], "w"))
