"""Read only: every brick paving material of the game with Tint x Dagkleur, so one that is still purple stands out (29-12).
  LAB_KETEN=klinker_scan with wereld_keten.py; LAB_KAART=0 is enough. Writes Saved/klinker_scan.json."""
import json
import pathlib
import re

import unreal

mel = unreal.MaterialEditingLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game"], True)
rows = []
for cls in ("MaterialInstanceConstant", "Material"):
    for d in reg.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", cls), True):
        path = str(d.package_name)
        deps = [str(x) for x in reg.get_dependencies(d.package_name, unreal.AssetRegistryDependencyOptions()) or []]
        tex = [t for t in deps if re.search("klinker|brick|paving|cobble", t.rsplit("/", 1)[1], re.I)]
        if not path.startswith("/Game/") or not (tex or re.search("klinker|brick|paving", path, re.I)):
            continue
        m = d.get_asset()
        row = dict(path=path, tex=tex)
        if cls != "Material":
            row["parent"] = m.get_editor_property("parent").get_name() if m.get_editor_property("parent") else None
            for p in map(str, mel.get_vector_parameter_names(m)):
                c = mel.get_material_instance_vector_parameter_value(m, p)
                row[p] = [round(v, 3) for v in (c.r, c.g, c.b)]
            if "Tint" in row and "Dagkleur" in row:
                row["kleur"] = [round(a * b, 3) for a, b in zip(row["Tint"], row["Dagkleur"])]
        rows.append(row)
out = pathlib.Path(unreal.Paths.project_saved_dir()) / "klinker_scan.json"
out.write_text(json.dumps(rows, indent=0), encoding="utf-8")
unreal.log_warning(f"[ue] klinkers: {len(rows)} materials -> {out}")
