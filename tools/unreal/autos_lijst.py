"""29-12: what the brand-free cars need in the game: every /Game package that /Game/Life/CarsLean/<car> uses, with sizes. Runs without a window in D:/RG_voertuigen.
  UnrealEditor-Cmd.exe <project> -run=pythonscript -script=<repo>/tools/unreal/autos_lijst.py      -> Saved/autos_lijst.json"""
import json
import pathlib

import unreal

CARS = "gezinsbus gezinsauto sedan_groot pickup suv sportauto sedan politie trekker oplegger bezorgbus stadsbus vuilniswagen taxi".split()
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.search_all_assets(True)
opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False, include_hard_package_references=True, include_searchable_names=False, include_soft_management_references=False, include_hard_management_references=False)
todo = [p.split(".")[0] for c in CARS for p in unreal.EditorAssetLibrary.list_assets(f"/Game/Life/CarsLean/{c}", recursive=True)]
assert len({p.split("/")[4] for p in todo}) == len(CARS), "a car is missing"
seen = set(todo)
while todo:
    for d in reg.get_dependencies(todo.pop(), opt) or []:
        d = str(d)
        if d.startswith("/Game/") and d not in seen:
            seen.add(d)
            todo.append(d)
root = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
rows = {}
for p in sorted(seen):
    files = [f for f in (root / p[6:]).parent.glob(p.rsplit("/", 1)[1] + ".*") if f.suffix in (".uasset", ".ubulk", ".uexp", ".umap")]
    assert files, f"no file for {p}"
    for f in files:
        rows[f.relative_to(root).as_posix()] = f.stat().st_size
out = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "autos_lijst.json"
out.write_text(json.dumps(rows, indent=0))
unreal.log(f"[ombouw] {len(rows)} files, {sum(rows.values()) / 1e9:.2f} GB -> {out}")
