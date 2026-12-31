"""30-12: moves the bicycles of the plan (tools/city/fiets_plan.py) inside SM_tile_<k>_props onto the pavement; one without a new place goes out of the mesh.
  LAB_KAART=0 LAB_KETEN=wereld_fiets_stoep LAB_PLAN=<json> [LAB_GROEP=<json of rek_plan.py>] [LAB_KEYS=] [LAB_NIET=keys done]      Not twice with the same plan (a moved bicycle is passed over).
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
skip = os.environ.get("LAB_NIET", "").split(",")
group = json.loads(pathlib.Path(os.environ["LAB_GROEP"]).read_text()) if os.environ.get("LAB_GROEP") else {}
FLAT = ("AK_naad", "AK_lap", "AK_plas", "AK_aarde", "celandine")
EDIT, copy = unreal.GeometryScript_MeshEdits, unreal.GeometryScriptCopyMeshToAssetOptions()
for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
    copy.set_editor_property(flag, False)
total = [0, 0]
for j, k in enumerate(keys or sorted((set(plan) | set(group)) - set(skip))):
    path = f"/Game/Stad2Tegels/Meshes/SM_tile_{k}_props"
    sm, dm = load(path)
    slots, before = [str(m.material_slot_name) for m in sm.static_materials], dm.get_triangle_count()
    every = list(middles(dm, range(len(slots))))
    faces = [f for f in every if f[3] < 1.4 and not slots[f[4]].startswith(("celandine", "AK_verzinkt", "AK_bord"))]      # a sign beside it stays
    parts, gone = [], set()
    for kind, x, y, a, hl, hw, dx, dy in group.get(k, []):
        def inside(px, py):
            return abs((px - x) * math.cos(a) + (py - y) * math.sin(a)) < hl and abs((py - y) * math.cos(a) - (px - x) * math.sin(a)) < hw
        own = [f for f in every if inside(f[1], f[2]) and (slots[f[4]].startswith(("AK_mast", "AK_koper")) if kind == "mast" else f[3] < 1.5 and not slots[f[4]].startswith(FLAT))]
        if kind == "stretch":                  # one mast of a pair goes along the street (dx) and outward (dy); its half of the span wire stretches with it
            def out(v):
                return (v.x / 100 - x) * math.cos(a) + (-v.y / 100 - y) * math.sin(a)
            half, T, deg = [], unreal.GeometryScript_MeshTransforms, math.degrees(a)
            for f in every:
                if slots[f[4]].startswith(("AK_mast", "AK_koper")) and f[0] not in gone:
                    v = [v for v in Q.get_triangle_positions(dm, f[0]) if isinstance(v, unreal.Vector)]
                    if sum(map(out, v)) > 0.9 and all(-0.1 < out(q) < hl + 0.6 and abs((-q.y / 100 - y) * math.cos(a) - (q.x / 100 - x) * math.sin(a)) < hw for q in v):
                        half.append(f)
            sizes = []
            for slot, scale, shift in (("AK_mast", 1.0, dy), ("AK_koper", (hl + dy) / hl, 0.0)):
                ids = [f[0] for f in half if slots[f[4]].startswith(slot)]
                sizes.append(len(ids))
                if not ids:
                    continue
                gone |= set(ids)
                part = unreal.DynamicMesh()
                unreal.GeometryScript_MeshDecomposition.copy_mesh_selection_to_mesh(dm, part, pick(SEL.convert_index_array_to_mesh_selection(dm, ids, TRI), unreal.GeometryScriptMeshSelection), False, False)
                if scale != 1.0:
                    mid = unreal.Vector(x * 100, -y * 100, 0)
                    T.rotate_mesh(part, unreal.Rotator(roll=0, pitch=0, yaw=deg), mid)            # along the x axis, longer, and back
                    T.scale_mesh(part, unreal.Vector(scale, 1, 1), mid)
                    T.rotate_mesh(part, unreal.Rotator(roll=0, pitch=0, yaw=-deg), mid)
                parts.append((part, (x + math.cos(a) * shift - math.sin(a) * dx, y + math.sin(a) * shift + math.cos(a) * dx, a), (x, y, a), PAVE * 100))
            unreal.log_warning(f"[fiets] {k}: stretch at {x:.1f},{y:.1f}, along {dx}, out {dy}, {sizes[0]} mast and {sizes[1]} wire faces")
            continue
        if kind == "mast":                     # the contact wire runs on: only faces wholly in the strip of the pair
            own = [f for f in own if all(inside(v.x / 100, -v.y / 100) for v in Q.get_triangle_positions(dm, f[0]) if isinstance(v, unreal.Vector))]
        names = {}
        for f in own:
            names[slots[f[4]]] = names.get(slots[f[4]], 0) + 1
        unreal.log_warning(f"[fiets] {k}: {kind} at {x:.1f},{y:.1f}, {len(own)} faces {names}")
        ids = [f[0] for f in own]
        if ids:
            gone |= set(ids)
        if ids and kind != "gone":
            part = unreal.DynamicMesh()
            unreal.GeometryScript_MeshDecomposition.copy_mesh_selection_to_mesh(dm, part, pick(SEL.convert_index_array_to_mesh_selection(dm, ids, TRI), unreal.GeometryScriptMeshSelection), False, False)
            parts.append((part, (x + dx, y + dy, a), (x, y, a), 0.0 if kind != "mast" else PAVE * 100))      # a mast keeps its height, the wires with it
    for x, y, a, *new in plan.get(k, []):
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
            unreal.GeometryScript_MeshDecomposition.copy_mesh_selection_to_mesh(dm, part, sel, False, False)
            assert part.get_triangle_count() == len(ids)
            low = min(v.z for f in own if slots[f[4]].startswith(("Prop_rubber", "AK_rooster")) for v in Q.get_triangle_positions(dm, f[0]) if isinstance(v, unreal.Vector))
            parts.append((part, new[:3], (x, y, a), low if len(new) < 4 else PAVE * 100))          # a fourth number: it keeps its height (grass)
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
    total[1] += len(plan.get(k, [])) + len(group.get(k, [])) - len(parts)
    unreal.log_warning(f"[fiets] {k}: {len(parts)} moved, {len(plan.get(k, [])) + len(group.get(k, [])) - len(parts)} other, faces {before} -> {dm.get_triangle_count()}")
    if j % 10 == 9:
        unreal.SystemLibrary.collect_garbage()
unreal.log_warning(f"[fiets] {total[0]} bicycles moved, {total[1]} taken out or passed over")
