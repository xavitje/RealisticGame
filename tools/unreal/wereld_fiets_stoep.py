"""30-12: moves the bicycles of the plan (tools/city/fiets_plan.py) inside SM_tile_<k>_props onto the pavement; one without a new place goes out of the mesh.
  LAB_KAART=0 LAB_KETEN=wereld_fiets_stoep LAB_PLAN=<json> [LAB_KEYS=]      Not twice with the same plan (a moved bicycle is passed over).
Undo: the props meshes in D:/RG_backup/hoeken_3012/v3/props."""
import json
import math
import os
import pathlib

import unreal

HERE = pathlib.Path(__file__).resolve().parent
exec((HERE / "wereld_palen.py").read_text(encoding="utf-8").rsplit("clear(os.environ", 1)[0])
PAVE = 0.12                                   # height of the new pavement (m)
plan = json.loads(pathlib.Path(os.environ["LAB_PLAN"]).read_text())
keys = [k for k in os.environ.get("LAB_KEYS", "").split(",") if k]
EDIT, copy = unreal.GeometryScript_MeshEdits, unreal.GeometryScriptCopyMeshToAssetOptions()
for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
    copy.set_editor_property(flag, False)
total = [0, 0]
for j, k in enumerate(keys or sorted(plan)):
    path = f"/Game/Stad2Tegels/Meshes/SM_tile_{k}_props"
    sm, dm = load(path)
    slots, before = [str(m.material_slot_name) for m in sm.static_materials], dm.get_triangle_count()
    faces = [f for f in middles(dm, range(len(slots))) if f[3] < 1.4 and not slots[f[4]].startswith("celandine")]
    parts, gone = [], set()
    for x, y, a, *new in plan[k]:
        own = [f for f in faces if f[0] not in gone and abs((f[1] - x) * math.cos(a) + (f[2] - y) * math.sin(a)) < 1.05
               and abs((f[2] - y) * math.cos(a) - (f[1] - x) * math.sin(a)) < 0.45]
        if not 2500 < len(own) < 3600:         # every bicycle is one model of about 3330 faces
            unreal.log_warning(f"[fiets] {k}: {len(own)} faces at {x:.1f},{y:.1f}, passed over")
            continue
        ids = [f[0] for f in own]
        gone |= set(ids)
        if new:
            part = unreal.DynamicMesh()
            sel = pick(SEL.convert_index_array_to_mesh_selection(dm, ids, TRI), unreal.GeometryScriptMeshSelection)
            EDIT.copy_mesh_selection_to_mesh(dm, part, sel, False, False)
            assert part.get_triangle_count() == len(ids)
            low = min(v.z for f in own if slots[f[4]].startswith(("Prop_rubber", "AK_rooster")) for v in Q.get_triangle_positions(dm, f[0]) if isinstance(v, unreal.Vector))
            parts.append((part, new, (x, y, a), low))
    if not gone:
        continue
    sel = pick(SEL.convert_index_array_to_mesh_selection(dm, sorted(gone), TRI), unreal.GeometryScriptMeshSelection)
    EDIT.delete_selected_triangles_from_mesh(dm, sel)
    for part, (x2, y2, a2), (x, y, a), low in parts:
        T = unreal.GeometryScript_MeshTransforms                # Unreal: cm, y the other way round, so the angle too
        T.translate_mesh(part, unreal.Vector(-x * 100, y * 100, 0))
        T.rotate_mesh(part, unreal.Rotator(roll=0, pitch=0, yaw=-math.degrees(a2 - a)), unreal.Vector(0, 0, 0))
        EDIT.append_mesh(dm, part, unreal.Transform(location=[x2 * 100, -y2 * 100, PAVE * 100 - low]))
    left = sum(p[0].get_triangle_count() for p in parts)
    assert dm.get_triangle_count() == before - len(gone) + left, (k, before, dm.get_triangle_count())
    A.copy_mesh_to_static_mesh(dm, sm, copy, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
    assert sm.get_editor_property("nanite_settings").enabled, "Nanite went off"
    assert unreal.EditorAssetLibrary.save_loaded_asset(sm, False), k
    total[0] += len(parts)
    total[1] += len(plan[k]) - len(parts)
    unreal.log_warning(f"[fiets] {k}: {len(parts)} moved, {len(plan[k]) - len(parts)} other, faces {before} -> {dm.get_triangle_count()}")
    if j % 10 == 9:
        unreal.SystemLibrary.collect_garbage()
unreal.log_warning(f"[fiets] {total[0]} bicycles moved, {total[1]} taken out or passed over")
