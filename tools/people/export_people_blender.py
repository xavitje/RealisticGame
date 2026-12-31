"""Export built MetaHumans (body, face, clothes: static copies in the bind pose) and their colour textures from MensenLab,
to try clothes on them in Blender before anything is built in Unreal. Temporary assets go to /Game/Lab and are removed.

Run (env PEOPLE="Bram_Bewaker,..."): python tools/people/run_ue.py export_people "EXPPEOPLE klaar" "Traceback" --cmd <this file>
Out: unreal/export/mensen/<name>/<mesh>.fbx + textures/*.png + people.json (mesh -> material slots -> textures)
"""
import json
import os
import pathlib

import unreal

OUT = pathlib.Path(__file__).resolve().parents[2] / "unreal" / "export" / "mensen"
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
gs, TMP = unreal.GeometryScript_AssetUtils, "/Game/Lab/SM_ExpPeople"
reg = unreal.AssetRegistryHelpers.get_asset_registry()
NAMES = os.environ.get("PEOPLE", "Bram_Bewaker,Daan_Bewaker,Sem_Bewaker,Youssef_Bewaker").split(",")


def export(obj, exporter, path):
    t = unreal.AssetExportTask()
    t.object, t.exporter, t.filename, t.automated, t.prompt, t.replace_identical = obj, exporter, str(path), True, False, True
    return unreal.Exporter.run_asset_export_task(t)


old = OUT / "people.json"
old = json.loads(old.read_text()) if old.exists() else {}
rep, done, spine = old.get("people", {}), old.get("textures", {}), old.get("spine", {})
for n in NAMES:
    rep.pop(n, None)
    (OUT / n / "textures").mkdir(parents=True, exist_ok=True)
    reg.scan_paths_synchronous([f"/Game/MetaHumans/{n}"], True)
    for ad in reg.get_assets_by_path(f"/Game/MetaHumans/{n}", recursive=True):
        if str(ad.asset_class_path.asset_name) != "SkeletalMesh":
            continue
        sk, name = ad.get_asset(), str(ad.asset_name)
        dm, _ = gs.copy_mesh_from_skeletal_mesh(sk, unreal.DynamicMesh(), unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
        if eal.does_asset_exist(TMP):
            eal.delete_asset(TMP)
        sm, _ = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, TMP, unreal.GeometryScriptCreateNewStaticMeshAssetOptions())
        if name.endswith("_BodyMesh"):          # for tasbanden.py; the face mesh has the same bones for everybody
            a = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector())
            a.skeletal_mesh_component.set_skinned_asset_and_update(sk)
            spine[n] = list(a.skeletal_mesh_component.get_socket_location("spine_03").to_tuple())
            a.destroy_actor()
        mats = [m.material_interface for m in sk.materials]
        sm.set_editor_property("static_materials", [unreal.StaticMaterial(material_interface=m, material_slot_name=f"s{i}") for i, m in enumerate(mats)])
        ok = export(sm, unreal.StaticMeshExporterFBX(), OUT / n / f"{name}.fbx")
        slots = []
        for m in mats:
            tx = {}
            if isinstance(m, unreal.MaterialInstanceConstant):
                for p in mel.get_texture_parameter_names(m):
                    v = mel.get_material_instance_texture_parameter_value(m, p)
                    if v:
                        tx[str(p)] = v.get_path_name()
            slots.append(dict(mat=m.get_path_name() if m else None, tex=tx))
            for p, path in tx.items():
                leaf = path.split(".")[-1]
                own = "/MetaHumans/" in path
                if path in done or not any(k in (leaf + p).lower() for k in ("_bc", "basecolor", "diffuse", "albedo", "_n_", "normal")):
                    continue
                f = OUT / (n if own else "gedeeld") / "textures" / f"{leaf}.png"
                f.parent.mkdir(parents=True, exist_ok=True)
                done[path] = str(f) if export(unreal.load_asset(path), unreal.TextureExporterPNG(), f) else None
        rep.setdefault(n, {})[name] = slots
        unreal.log_warning(f"EXPPEOPLE {n} {name} {ok} {[s['mat'].split('.')[-1] if s['mat'] else None for s in slots]}")
eal.delete_asset(TMP)
(OUT / "people.json").write_text(json.dumps(dict(people=rep, textures=done, spine=spine), indent=1))
unreal.log_warning(f"EXPPEOPLE klaar {len(done)} textures, failed {[k for k, v in done.items() if not v][:8]}")
