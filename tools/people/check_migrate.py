"""Niveau 8 (leven): check that the people copied from MensenLab load in RealismLab (no missing references).

Run: python tools/unreal/run_ue.py n8_check "mensen controleren" "..." --cmd tools/people/check_migrate.py
"""
import unreal

reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game/MetaHumans", "/Game/Anim", "/Game/Outfits", "/Game/MetaOutfits"], True)
opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False, include_hard_package_references=True)

roots = [a.package_name for a in reg.get_assets_by_path("/Game/MetaHumans", recursive=True)
         if str(a.asset_name).startswith("BP_")]
missing, seen, todo = set(), set(), list(roots)
while todo:
    p = str(todo.pop())
    if p in seen:
        continue
    seen.add(p)
    if not p.startswith("/Game/"):
        continue
    if not unreal.EditorAssetLibrary.does_asset_exist(p):
        missing.add(p)
        continue
    for d in reg.get_dependencies(p, opts) or []:
        todo.append(d)

for r in roots:
    ok = unreal.EditorAssetLibrary.load_asset(str(r)) is not None
    unreal.log(f"N8CHECK load {r} {'ok' if ok else 'FAILED'}")
unreal.log(f"N8CHECK roots={len(roots)} packages={len(seen)} missing={len(missing)}")
for m in sorted(missing):
    unreal.log_warning(f"N8CHECK missing {m}")
