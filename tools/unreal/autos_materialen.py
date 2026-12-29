"""29-12: everything about the materials of the City Sample vehicles that the conversion needs (nothing is saved in the project).
Runs without a window in D:/RG_voertuigen:
  UnrealEditor-Cmd.exe <project> -run=pythonscript -script=<repo>/tools/unreal/autos_materialen.py      (LAB_AUTOS=vehicle02: only that one)
Writes Saved/materialen.json (instances: parent chain, own and inherited parameters; masters; bodies: Nanite triangles and loose pieces),
Saved/stukken.json (loose pieces of all slots) and Saved/t3d/*.t3d (the graphs of masters, functions and BP_Vehicle as text)."""
import json
import os

import unreal

ROOT = "/Game/CitySampleVehicles"
ONLY = [x for x in os.environ.get("LAB_AUTOS", "").split(",") if x]
SAVED = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
GS = unreal.GeometryScript_MeshDecomposition


def short(o):
    return o.get_path_name().split(".")[0].replace(ROOT, "") if o else None


def val(v):
    if isinstance(v, unreal.LinearColor):
        return [round(x, 4) for x in (v.r, v.g, v.b, v.a)]
    if isinstance(v, float):
        return round(v, 5)
    return v if isinstance(v, (bool, int, str)) or v is None else short(v)


KINDS = dict(scalar=(mel.get_scalar_parameter_names, mel.get_material_instance_scalar_parameter_value, "scalar_parameter_values"),
             vector=(mel.get_vector_parameter_names, mel.get_material_instance_vector_parameter_value, "vector_parameter_values"),
             texture=(mel.get_texture_parameter_names, mel.get_material_instance_texture_parameter_value, "texture_parameter_values"),
             switch=(mel.get_static_switch_parameter_names, mel.get_material_instance_static_switch_parameter_value, None))
INST, MASTER = {}, {}


def instance(m):
    k = short(m)
    if k in INST or k in MASTER:
        return
    if isinstance(m, unreal.Material):
        d = {}
        for kind, get in dict(scalar=mel.get_material_default_scalar_parameter_value, vector=mel.get_material_default_vector_parameter_value,
                              texture=mel.get_material_default_texture_parameter_value, switch=mel.get_material_default_static_switch_parameter_value).items():
            d[kind] = {str(n): val(get(m, n)) for n in KINDS[kind][0](m)}
        MASTER[k] = dict(blend=str(m.get_editor_property("blend_mode")), two_sided=m.get_editor_property("two_sided"),
                         shading=str(m.get_editor_property("shading_model")), parameters=d, textures=sorted(short(t) for t in mel.get_used_textures(m)))
        return
    chain, p = [], m.get_editor_property("parent")
    if p:
        instance(p)
    while p:
        chain.append(short(p))
        p = p.get_editor_property("parent") if isinstance(p, unreal.MaterialInstance) else None
    r = dict(parents=chain, own={}, inherited={})
    par = m.get_editor_property("parent")
    for kind, (names, get, prop) in KINDS.items():
        own, rest = {}, {}
        if prop:                                  # with the layer number: the same name can exist in more than one material layer
            for e in m.get_editor_property(prop):
                i = e.get_editor_property("parameter_info")
                a = i.get_editor_property("index")
                own[str(i.get_editor_property("name")) + (f"@laag{a}" if a >= 0 else "")] = val(e.get_editor_property("parameter_value"))
        for n in names(m):
            v = val(get(m, n))
            if str(n) in own:
                continue
            if not prop and isinstance(par, unreal.MaterialInstance) and val(get(par, n)) != v:
                own[str(n)] = v                   # switches: own means: differs from the parent
            else:
                rest[str(n)] = v
        r["own"][kind], r["inherited"][kind] = own, rest
    INST[k] = r


def pieces(mesh):
    """Loose pieces per slot of the full mesh: middle, size (cm), triangles."""
    dyn = unreal.DynamicMesh()
    lod = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL, lod_index=0)
    dyn, ok = unreal.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(mesh, dyn, unreal.GeometryScriptCopyMeshFromAssetOptions(), lod, False)      # False: slot numbers, not section numbers
    names = [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")]
    out = {}
    _, subs, ids = GS.split_mesh_by_material_i_ds(dyn, None)
    for sub, i in zip(subs, ids):
        _, comps = GS.split_mesh_by_components(sub, None)
        rows = []
        for c in comps:
            b = unreal.GeometryScript_MeshQueries.get_mesh_bounding_box(c)
            rows.append(dict(mid=[round((getattr(b.min, a) + getattr(b.max, a)) / 2, 1) for a in "xyz"],
                             size=[round(getattr(b.max, a) - getattr(b.min, a), 1) for a in "xyz"], tris=c.get_triangle_count()))
        out.setdefault(names[i] if i < len(names) else str(i), []).extend(sorted(rows, key=lambda r: r["mid"]))
    return dyn.get_triangle_count(), out


bodies, loose = {}, {}
folders = sorted(p.rstrip("/").split("/")[-1] for p in eal.list_assets(ROOT, recursive=False, include_folder=True) if "/vehicle" in p and p.endswith("/"))
for veh in folders:
    if ONLY and not any(veh.startswith(o) for o in ONLY):
        continue
    for p in eal.list_assets(f"{ROOT}/{veh}/Mesh", recursive=True):
        m = unreal.load_asset(p)
        if not isinstance(m, unreal.StaticMesh) or m.get_name().endswith("_LOD"):
            continue
        slots = m.get_editor_property("static_materials")
        for s in slots:
            if s.material_interface:
                instance(s.material_interface)
        n = m.get_name()
        try:
            tri, loose[n] = pieces(m)
        except Exception as e:
            unreal.log_warning(f"[mat] {n}: no pieces: {e}")
            continue
        tags = {t: reg.get_asset_by_object_path(p).get_tag_value(t) for t in ("NaniteTriangles", "NaniteVertices", "Triangles", "SourceTriangles")}
        bodies[n] = dict(voertuig=veh, bron_driehoeken=tri, tags=tags, slots={str(s.material_slot_name): short(s.material_interface) for s in slots})
        if n.endswith("No_Wheel"):
            bodies[n]["stukken"] = {k: loose[n].get(k, []) for k in ("veh_metal_chrome", "veh_licensePlate")}
    unreal.log(f"[mat] {veh}")
    json.dump(dict(bodies=bodies, instances=INST, masters=MASTER), open(SAVED + "materialen.json", "w"), indent=1)
    json.dump(loose, open(SAVED + "stukken.json", "w"))

os.makedirs(SAVED + "t3d", exist_ok=True)
want = [p for p in eal.list_assets(ROOT, recursive=True) if ("/Material/" in p and "/vehicle" not in p.replace(ROOT, "")) or "/Blueprint/" in p]
for p in want + [k for k in (ROOT + x for x in MASTER)]:
    o = unreal.load_asset(p)
    if o is None or isinstance(o, unreal.Texture):
        continue
    t = unreal.AssetExportTask()
    for a, b in dict(object=o, filename=f"{SAVED}t3d/{o.get_name()}.t3d", automated=True, prompt=False, replace_identical=True, exporter=unreal.ObjectExporterT3D()).items():
        t.set_editor_property(a, b)
    if not unreal.Exporter.run_asset_export_task(t):
        unreal.log_warning(f"[mat] no t3d: {p}")
for n, b in bodies.items():      # check of the slot order: a plate of 30-34 x 13-17 cm in the plate slot, front or back
    if n.endswith("No_Wheel") and not any(30 < r["size"][1] < 35 and 13 < r["size"][2] < 18 for r in b["stukken"]["veh_licensePlate"]):
        unreal.log_warning(f"[mat] {n}: no plate in slot veh_licensePlate")
unreal.log(f"[mat] done: {len(bodies)} meshes, {len(INST)} instances, {len(MASTER)} masters")
