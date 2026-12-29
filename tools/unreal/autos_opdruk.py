"""29-12: write the textures with lettering of the City Sample vehicles as png, one file per UDIM tile (nothing is saved in the project).
  UnrealEditor-Cmd.exe D:/RG_voertuigen/RG_voertuigen.uproject -run=pythonscript -script=<repo>/tools/unreal/autos_opdruk.py
Writes Saved/opdruk/<texture>[_udim].png"""
import os

import unreal

ROOT = "/Game/CitySampleVehicles"
OUT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "opdruk"
os.makedirs(OUT, exist_ok=True)
for p in unreal.EditorAssetLibrary.list_assets(ROOT, recursive=True):
    n = p.split(".")[-1]
    colour = n.endswith("_C") and any(f"/{v}" in p for v in ("vehicle08", "vehicle09", "vehicle10", "vehicle12", "vehicle13"))
    if not (n.startswith("T_") and ("Graphic" in n or colour or "LicensePlate" in n or n.endswith("_Emissive") and "vehicle10" in p)):
        continue
    o = unreal.load_asset(p)
    if not isinstance(o, unreal.Texture2D):
        continue
    t = unreal.AssetExportTask()
    for a, b in dict(object=o, filename=f"{OUT}/{n}.png", automated=True, prompt=False, replace_identical=True, exporter=unreal.TextureExporterPNG()).items():
        t.set_editor_property(a, b)
    ok = unreal.Exporter.run_asset_export_task(t)
    unreal.log(f"[mat] {'ok' if ok else 'FAILED'} {n} {o.blueprint_get_size_x()}x{o.blueprint_get_size_y()} vt {o.get_editor_property('virtual_texture_streaming')} {list(t.get_editor_property('errors'))}")
