"""The faces MetaHuman Creator starts from, with who already uses which: to cast new people.
Run: python tools/unreal/run_ue.py presets "presets" "lijst" --cmd tools/people/presets.py"""
import pathlib
import re

import unreal

ROOT = "/MetaHumanCharacter/Optional/Presets"
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([ROOT], True)
used = (pathlib.Path(__file__).parent / "make_people.py").read_text(encoding="utf-8")
names = sorted({p.split(".")[-1] for p in unreal.EditorAssetLibrary.list_assets(ROOT, recursive=False)})
for n in names:
    unreal.log(f"[ue] preset {n}: {'in use' if re.search(chr(34) + re.escape(n) + chr(34), used) else 'free'}")
unreal.log(f"[ue] {len(names)} presets")
