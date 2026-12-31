"""31-12: how far the roots of each city tree reach above the ground (m, scale 1), read only: LAB_KETEN=boomwortels, writes LAB_WORTELS=<json> {mesh: [median, widest over 24 directions]}."""
import json
import math
import os
import pathlib

import unreal

A, Q, L = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries, unreal.GeometryScript_List
out = {}
for path in unreal.EditorAssetLibrary.list_assets("/Game/PolderTegels/Meshes", False):
    sm = unreal.load_asset(path) if "SM_tile_proto_" in path else None
    if not isinstance(sm, unreal.StaticMesh):
        continue
    dm = unreal.DynamicMesh()
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    r = Q.get_all_vertex_positions(dm, False)
    r = next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, unreal.GeometryScriptVectorList))
    far = [0.0] * 24
    for x, y, z in (p.to_tuple() for p in L.convert_vector_list_to_array(r)):
        d = math.hypot(x, y)
        if 15 < z < 90 and d < 500:
            i = int((math.atan2(y, x) + math.pi) / (2 * math.pi) * 23.999)
            far[i] = max(far[i], d)
    out[sm.get_name()] = [round(sorted(far)[12] / 100, 2), round(max(far) / 100, 2)]
    unreal.log_warning(f"[wortels] {sm.get_name()}: {out[sm.get_name()]}")
pathlib.Path(os.environ["LAB_WORTELS"]).write_text(json.dumps(out))
