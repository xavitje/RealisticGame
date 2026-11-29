"""Game M0 (Rafi 29-11): rebuild the non-Nanite fallback of every district tile with a small error (build_level.fallback).
Headless: python tools/unreal/run_ue.py m0_fallback ... --cmd tools/unreal/fix_fallback.py --timeout 5400"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build_level as bl  # noqa: E402

paths = sorted(p for p in unreal.EditorAssetLibrary.list_assets("/Game/Wijk/Meshes", recursive=False) if "SM_tile_" in p)
assert len(paths) == 85, f"expected 85 tiles, found {len(paths)}"
for i, p in enumerate(paths):
    sm = unreal.load_asset(p)
    before = sm.get_num_triangles(0)
    changed = bl.fallback(sm)
    unreal.log_warning(f"[ue] fallback {i + 1}/85 {sm.get_name()}: {before} -> {sm.get_num_triangles(0)} tris"
                       f"{'' if changed else ' (already done)'}")
