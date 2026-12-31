"""31-12 (Rafi: "Ja, stam van 50 cm"): the lime of the game gets the thin trunk of tools/city/linde_dun.py in its own asset, so all placed trees, materials,
leaf cards, reduction settings and screen sizes stay. LAB_KAART=0 LAB_KETEN=linde_dun_ue, no Wereld loaded:
  LAB_STAP=dump LAB_UIT=<a.json>                           then  blender -b --factory-startup -P tools/city/linde_dun.py -- zet <a.json> <b.json>
  LAB_STAP=zet  LAB_IN=<b.json>                             saves. Undo: D:/RG_backup/linde_3112"""
import json
import os
import pathlib

import unreal

A, Q, E, L = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries, unreal.GeometryScript_MeshEdits, unreal.GeometryScript_List
ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
sm = unreal.load_asset("/Game/PolderTegels/Meshes/SM_tile_proto_linde_1")
pick = lambda r, kind: next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))  # noqa: E731


def state(tag):
    agg = sm.get_editor_property("body_setup").get_editor_property("agg_geom")
    n = sm.get_num_lods()
    shapes = {k: len(agg.get_editor_property(k)) for k in ("sphyl_elems", "box_elems", "sphere_elems", "convex_elems")}
    caps = [(c.get_editor_property("center").to_tuple(), c.get_editor_property("radius"), c.get_editor_property("length")) for c in agg.get_editor_property("sphyl_elems")]
    out = dict(tris=[sm.get_num_triangles(i) for i in range(n)], screen=[round(v, 3) for v in ses.get_lod_screen_sizes(sm)],
               slots=[(str(m.material_slot_name), m.material_interface.get_name()) for m in sm.static_materials],
               nanite=sm.get_editor_property("nanite_settings").enabled)
    b = sm.get_bounds()
    unreal.log_warning(f"[linde] {tag}: {out}")
    unreal.log_warning(f"[linde] {tag}: shapes {shapes} capsules {caps} trace {sm.get_editor_property('body_setup').get_editor_property('collision_trace_flag')} "
                       f"bounds {[round(v) for v in b.origin.to_tuple() + b.box_extent.to_tuple()]} percent {[round(ses.get_lod_reduction_settings(sm, i).percent_triangles, 3) for i in range(n)]}")
    return out


dm = unreal.DynamicMesh()
A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
pos = [p.to_tuple() for p in L.convert_vector_list_to_array(pick(Q.get_all_vertex_positions(dm, False), unreal.GeometryScriptVectorList))]
before = state("before")
if os.environ["LAB_STAP"] == "dump":
    tri = [[int(v) for v in t.to_tuple()] for t in L.convert_triangle_list_to_array(pick(Q.get_all_triangle_indices(dm, False), unreal.GeometryScriptTriangleList))]
    mats = [int(v) for v in L.convert_index_list_to_array(pick(unreal.GeometryScript_Materials.get_all_triangle_material_i_ds(dm), unreal.GeometryScriptIndexList))]
    assert len(tri) == len(mats) == dm.get_triangle_count(), (len(tri), len(mats))
    pathlib.Path(os.environ["LAB_UIT"]).write_text(json.dumps(dict(pos=pos, tri=tri, mat=mats, slots=before["slots"])))
    unreal.log_warning(f"[linde] dumped {len(pos)} points, {len(tri)} triangles")
else:
    new = json.loads(pathlib.Path(os.environ["LAB_IN"]).read_text())
    assert len(new["pos"]) == len(pos) and all(abs(a - b) < 0.01 for p, q in zip(new["old"], pos) for a, b in zip(p, q)), "not the mesh of the dump"
    for i, p in enumerate(new["pos"]):
        E.set_vertex_position(dm, i, unreal.Vector(*p), True)
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for k, v in dict(enable_recompute_normals=False, enable_recompute_tangents=True, emit_transaction=False).items():
        o.set_editor_property(k, v)
    A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    body = sm.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    x, y = new["axis"]                         # the lime had no shapes at all (you walked through it): a capsule round the new trunk, 3 m above the pavement and the 1.2 m it is sunk
    cap = unreal.KSphylElem()
    for k, v in dict(center=unreal.Vector(x, y, 210), radius=26.0, length=420.0 - 52).items():
        cap.set_editor_property(k, v)
    agg.set_editor_property("sphyl_elems", [cap])
    body.set_editor_property("agg_geom", agg)
    sm.set_editor_property("body_setup", body)
    after = state("after")
    assert after["slots"] == before["slots"] and after["screen"] == before["screen"] and after["nanite"] == before["nanite"] and len(after["tris"]) == len(before["tris"]), "something else changed"
    assert all(abs(a - b) <= 0.03 * b for a, b in zip(after["tris"], before["tris"])), "LOD sizes changed"
    assert unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
    unreal.log_warning("[linde] saved")
