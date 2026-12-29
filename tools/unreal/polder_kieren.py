"""28-12: closes the slits between the Amstel's banks and the polder fields (assets/street/stad2/amstel_kieren.json: per mesh, strips of left/right
points in m) with grass just under the level beside them. LAB_KAART=0 LAB_KETEN=polder_kieren (wereld_keten.py, GeometryScripting).
Run once per fresh mesh: a mesh that already has the asset tag lab_kieren is skipped."""
import json
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
A, E, eal = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshEdits, unreal.EditorAssetLibrary
for name, strips in json.loads((ROOT / "assets/street/stad2/amstel_kieren.json").read_text(encoding="utf-8")).items():
    sm, dm = unreal.load_asset(f"/Game/PolderTegels/Meshes/{name}"), unreal.DynamicMesh()
    if eal.get_metadata_tag(sm, "lab_kieren"):
        unreal.log_warning(f"[kier] {name}: already closed")
        continue
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    slots, n = [str(m.material_slot_name) for m in sm.static_materials], dm.get_triangle_count()
    for s in strips:
        v = [unreal.Vector(x * 100, -y * 100, z * 100) for row in s["rows"] for x, y, z in row]
        t = [q for i in range(0, len(v) - 2, 2) for a, b, c in ((i, i + 1, i + 2), (i + 1, i + 3, i + 2)) for q in ((a, b, c), (a, c, b))]     # both sides
        b = unreal.GeometryScriptSimpleMeshBuffers()
        b.set_editor_property("vertices", v)
        b.set_editor_property("normals", [unreal.Vector(0, 0, 1)] * len(v))
        b.set_editor_property("uv0", [unreal.Vector2D(p.x / 100, p.y / 100) for p in v])
        b.set_editor_property("triangles", [unreal.IntVector(*q) for q in t])
        E.append_buffers_to_mesh(dm, b, slots.index(s["slot"]))
    new = dm.get_triangle_count() - n
    assert new >= sum(2 * (len(s["rows"]) - 1) for s in strips), f"{name}: only {new} faces added"
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
    eal.set_metadata_tag(sm, "lab_kieren", "1")
    eal.save_loaded_asset(sm, False)
    unreal.log_warning(f"[kier] {name}: {len(strips)} slits closed, {new} faces, saved")
