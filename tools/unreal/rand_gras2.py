"""28-12: two leftovers of the ring grass in the stad2 tiles. LAB_KAART=0 LAB_KETEN=rand_gras2 (wereld_keten.py, GeometryScripting); safe to run again.
1. MI_Rand_gras (the meadow of the city-edge tiles) was still the plain Grass scan on M_Scan: glaring lime beside the polder. It gets the parent
   and every value of the polder pasture beside it, MI_P_wei.
2. The harbour tiles in HAVEN had a strip of meadow lying in the water (wrong plan data, now gone from tiles.json): LAB_HAVEN=1 cuts its faces. All 14 meshes were
   nothing but that strip, so wereld_havenstrook.py took their actors out instead."""
import os

import unreal

A, SEL, TRI = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshSelection, unreal.GeometryScriptMeshSelectionType.TRIANGLES
mel, eal = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
D = "/Game/Stad2Tegels"
HAVEN = [f"{x}_11" for x in (-8, -7, -6, -5, -4, -3, -2, 0, 1, 2, 3, 4, 5, 6)]


def values(mi):
    out = {str(n): mel.get_material_instance_scalar_parameter_value(mi, n) for n in mel.get_scalar_parameter_names(mi)}
    for n in mel.get_vector_parameter_names(mi):
        c = mel.get_material_instance_vector_parameter_value(mi, n)
        out[str(n)] = (round(c.r, 3), round(c.g, 3), round(c.b, 3))
    for n in mel.get_texture_parameter_names(mi):
        t = mel.get_material_instance_texture_parameter_value(mi, n)
        out[str(n)] = t.get_name() if t else None
    return out


src, mi = unreal.load_asset("/Game/PolderTegels/Materials/Instances/MI_P_wei"), unreal.load_asset(f"{D}/Materials/Instances/MI_Rand_gras")
unreal.log_warning(f"[gras] Rand_gras was {mi.get_editor_property('parent').get_name()} {values(mi)}")
mel.set_material_instance_parent(mi, src.get_editor_property("parent"))
for n in mel.get_scalar_parameter_names(src):
    mel.set_material_instance_scalar_parameter_value(mi, n, mel.get_material_instance_scalar_parameter_value(src, n))
for n in mel.get_vector_parameter_names(src):
    mel.set_material_instance_vector_parameter_value(mi, n, mel.get_material_instance_vector_parameter_value(src, n))
for n in mel.get_texture_parameter_names(src):
    mel.set_material_instance_texture_parameter_value(mi, n, mel.get_material_instance_texture_parameter_value(src, n))
mel.update_material_instance(mi)
eal.save_loaded_asset(mi, False)
assert values(mi) == values(src), "Rand_gras differs from P_wei"
unreal.log_warning(f"[gras] Rand_gras now {mi.get_editor_property('parent').get_name()} {values(mi)}")
roots = {}
for path in eal.list_assets(f"{D}/Materials/Instances", recursive=False):
    p = unreal.load_asset(path).get_editor_property("parent")
    roots.setdefault(p.get_path_name().split(".")[0] if p else "NONE", []).append(path)
for p, v in roots.items():
    unreal.log_warning(f"[gras] parent {p}: {len(v)} instances")


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


for k in HAVEN if os.environ.get("LAB_HAVEN") else []:
    sm, dm = unreal.load_asset(f"{D}/Meshes/SM_tile_{k}"), unreal.DynamicMesh()
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                    unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    slots, n = [str(m.material_slot_name) for m in sm.static_materials], dm.get_triangle_count()
    for i in [i for i, s in enumerate(slots) if s.startswith("Rand_gras")]:
        unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dm, pick(SEL.select_mesh_elements_by_material_id(dm, i, TRI), unreal.GeometryScriptMeshSelection))
    gone, left = n - dm.get_triangle_count(), dm.get_triangle_count()
    unreal.log_warning(f"[haven] {k}: {gone} of {n} faces are strip, slots {slots}")
    if gone and left:                      # a mesh without faces cannot be saved: those are handled by hand
        o = unreal.GeometryScriptCopyMeshToAssetOptions()
        for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
            o.set_editor_property(flag, False)
        A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
        assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
        eal.save_loaded_asset(sm, False)
        unreal.log_warning(f"[haven] {k}: saved")
    elif gone:
        unreal.log_warning(f"[haven] {k}: NOTHING LEFT, not saved")
