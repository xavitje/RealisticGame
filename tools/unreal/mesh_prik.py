"""Read only, no map: which faces of these meshes lie over or under a point (height and material slot).
LAB_PUNT="x,y[;x,y...]" (m)  LAB_MESH=/Game/a,/Game/b  LAB_KAART=0 LAB_KETEN=mesh_prik (wereld_keten.py)"""
import os

import unreal

A, Q = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries
PTS = [tuple(map(float, s.split(",")[:2])) for s in os.environ["LAB_PUNT"].split(";")]
for path in os.environ["LAB_MESH"].split(","):
    sm, dm = unreal.load_asset(path), unreal.DynamicMesh()
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    slots, seen = [str(m.material_slot_name) for m in sm.static_materials], 0
    for i in range(Q.get_num_triangle_i_ds(dm)):
        v = [q for q in Q.get_triangle_positions(dm, i) if isinstance(q, unreal.Vector)]
        if len(v) != 3:
            continue
        for x, y in PTS:
            X, Y = x * 100, -y * 100
            s = [(v[k - 1].x - X) * (v[k].y - Y) - (v[k].x - X) * (v[k - 1].y - Y) for k in range(3)]
            if (min(s) >= 0 or max(s) <= 0) and any(s):
                m = unreal.GeometryScript_Materials.get_triangle_material_id(dm, i)
                m = next((t for t in (m if isinstance(m, tuple) else (m,)) if type(t) is int), -1)
                seen += 1
                unreal.log_warning(f"[mprik] {sm.get_name()} {x:.0f},{y:.0f} z {sum(q.z for q in v) / 300:.2f} {slots[m] if 0 <= m < len(slots) else m}")
    unreal.log_warning(f"[mprik] {sm.get_name()}: {seen} faces at the points")
