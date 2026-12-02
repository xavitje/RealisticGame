"""Wereld ronde 3: give the painted sheet metal of the own models M_PaintMetal (import_basis.METAL) without reimporting
their meshes: the mesh slots keep their material instances, which are only re-parented and re-filled here.

  python tools/unreal/run_ue.py paint_metal "Paint metal" "materials" --cmd tools/unreal/paint_metal.py
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_BASIS_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import import_basis as ib  # noqa: E402

ib.bl.G = ib.G
master = ib.bl.master_paint_metal()
done = []
for name in ("autosloop", "tank_stad", "tank_snelweg"):
    info = json.loads((ROOT / "unreal" / "export" / name / f"{name}.json").read_text(encoding="utf-8"))
    for mat, m in info["materials"].items():
        if ib.is_metal(mat, m):
            done.append(ib.metal_instance(name.capitalize() + "_" + ib.safe(mat), mat, m, master).get_name())
assert any("As_clad" in d for d in done) and any("Ts_white" in d for d in done), done
unreal.log_warning(f"[ue] paint metal: {len(done)} instances on M_PaintMetal: {done}")
