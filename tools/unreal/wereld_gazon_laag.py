"""28-12: the lawns of the new-build blocks (slot NB_gras of SM_tile_<k>) lie at 3 cm and covered the asphalt (2 cm) of the new bends in front of the old town.
In these tiles they go 2 cm down (once: a lawn that is already low stays), the ground of build_grond3 shows on top. Also five trees off those roads (fixed places).
LAB_STAP4=terug puts both back. Old places of the trees: assets/street/stad2/gazon_bomen.json.   LAB_KETEN=wereld_gazon_laag (wereld_keten.py, GeometryScripting)"""
import json
import os
import pathlib

import unreal

BACK = os.environ.get("LAB_STAP4") == "terug"
F = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street" / "stad2" / "gazon_bomen.json"
TREES = {"Stad2_4_4_boom38": (408.63, 401.64), "Stad2_3_-4_boom38": (381.47, -319.97), "Stad2_3_-4_boom27": (374.2, -323.9),      # m, city
         "SM_tree_833": (337.89, -331.84), "SM_tree_836": (333.76, -381.96)}
GS_A, GS_S, tri = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshSelection, unreal.GeometryScriptMeshSelectionType.TRIANGLES

for k in ("4_4", "4_3", "3_-4"):
    sm = unreal.load_asset(f"/Game/Stad2Tegels/Meshes/SM_tile_{k}")
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    dm = unreal.DynamicMesh()
    GS_A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                       unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    b = sm.get_bounding_box()

    def lawn(lo, hi):
        _, box = GS_S.select_mesh_elements_in_box(dm, unreal.Box(unreal.Vector(b.min.x - 1, b.min.y - 1, lo), unreal.Vector(b.max.x + 1, b.max.y + 1, hi)), tri, False, 3)
        _, s = GS_S.select_mesh_elements_by_material_id(dm, slots.index("NB_gras"), tri)
        s = GS_S.combine_mesh_selections(s, box, unreal.GeometryScriptCombineSelectionMode.INTERSECTION)
        return s, GS_S.get_mesh_selection_info(s)[1]
    top = lawn(2.5, 3.5)[1]                 # the upper faces at 3 cm
    s, n = lawn(-4.5, 3.5)
    if (top == 0) != BACK:
        unreal.log_warning(f"[lagen] {k}: lawn already {'high' if BACK else 'low'}")
        continue
    unreal.GeometryScript_MeshTransforms.translate_mesh_selection(dm, s, unreal.Vector(0, 0, 2 if BACK else -2))
    o = unreal.GeometryScriptCopyMeshToAssetOptions()
    for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
        o.set_editor_property(flag, False)
    GS_A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
    assert [str(m.material_slot_name) for m in sm.static_materials] == slots, (k, "material slots changed")
    assert sm.get_editor_property("nanite_settings").enabled, (k, "Nanite went off")
    assert unreal.EditorAssetLibrary.save_loaded_asset(sm, False), k
    unreal.log_warning(f"[lagen] {k}: {n} lawn faces ({top} on top) moved, {lawn(2.5, 3.5)[1]} left at 3 cm")

have = {a.get_actor_label(): a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()}
old = json.loads(F.read_text()) if F.exists() else {}
pk = []
for n, (x, y) in TREES.items():
    a = have[n]
    p = a.get_actor_location()
    old.setdefault(n, [p.x, p.y])
    x, y = old[n] if BACK else (x * 100, -y * 100)
    if abs(p.x - x) + abs(p.y - y) > 0.1:
        assert abs(p.x - x) + abs(p.y - y) < 2500, f"{n} is not where it was"
        a.modify()
        a.set_actor_location(unreal.Vector(x, y, p.z), False, True)
        pk.append(a.get_package())
    unreal.log_warning(f"[lagen] {n}: ({p.x / 100:.1f},{-p.y / 100:.1f}) -> ({x / 100:.1f},{-y / 100:.1f})")
F.write_text(json.dumps(old, indent=1))
if pk:
    assert unreal.EditorLoadingAndSavingUtils.save_packages(pk, False)
