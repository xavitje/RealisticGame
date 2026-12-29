"""Read only: the faces of one material of a tile mesh round a spot, in city metres.
  LAB_KAART=0 LAB_KETEN=tegel_vlak LAB_VLAK="/Game/StadTegels/Meshes/SM_tile_9_-10|Real_tiles|900,-935|30;..."   (GeometryScripting; empty material = all)"""
import collections
import math
import os

import unreal

A, Q = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries


def faces(path, mat, x, y, r):
    """[(material, [corner, corner, corner])] of every triangle with a corner within r m."""
    sm, dm = unreal.load_asset(path), unreal.DynamicMesh()
    names = [str(m.material_slot_name) for m in sm.static_materials]
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    out = []
    for i, n in enumerate(names):
        if mat not in n:
            continue
        s = unreal.GeometryScript_MeshSelection.select_mesh_elements_by_material_id(dm, i, unreal.GeometryScriptMeshSelectionType.TRIANGLES)
        s = next(v for v in s if isinstance(v, unreal.GeometryScriptMeshSelection))
        ids = next(v for v in unreal.GeometryScript_MeshSelection.convert_mesh_selection_to_index_array(dm, s) if isinstance(v, unreal.Array))
        for t in ids:
            c = [(round(v.x / 100, 2), round(-v.y / 100, 2), round(v.z / 100, 3)) for v in Q.get_triangle_positions(dm, t) if isinstance(v, unreal.Vector)]
            if min(math.dist(p[:2], (x, y)) for p in c) < r:
                out.append((n, c))
    return out


if os.environ.get("LAB_VLAK"):
    for job in os.environ["LAB_VLAK"].split(";"):
        path, mat, at, r = job.split("|")
        f = faces(path, mat, *map(float, at.split(",")), float(r))
        unreal.log_warning(f"[vlak] {path} {mat}: {len(f)} faces, per material and height {collections.Counter((n, max(p[2] for p in c)) for n, c in f).most_common(12)}")
        for n, c in f[:60]:
            unreal.log_warning(f"[vlak] {n} {c}")
