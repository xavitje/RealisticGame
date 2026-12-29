"""Screenshots of the polder test tiles in /Game/Maps/Wereld with this worktree's shoot_wereld.py (its views from
unreal/export/polder/views.json). The project's init_unreal.py runs "script:" tasks and quits the editor right after
the script returns - before any frame is drawn - so the first quit call is swallowed here and the real one is left to
shoot_wereld when its last screenshot is taken.

  set LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab & set LAB_SETTLE=1500
  python tools/unreal/run_ue.py polder_shots "Polder shots" "test tiles" --front --timeout 2400
      --task script:D:/RG_x/tools/unreal/shoot_polder.py "--args=-dpcvars=r.Nanite.Streaming.StreamingPoolSize=2000"
"""
import os
import pathlib
import sys

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
os.environ.setdefault("LAB_VIEWS_JSON", str(ROOT / "unreal" / "export" / "polder" / "views.json"))
if not os.environ.get("LAB_VIEWS"):
    import json
    os.environ["LAB_VIEWS"] = ",".join(json.loads(pathlib.Path(os.environ["LAB_VIEWS_JSON"]).read_text(encoding="utf-8")))
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
sys.modules.pop("shoot_wereld", None)
_real = unreal.SystemLibrary


class _Once:
    """unreal.SystemLibrary with the first quit_editor() (init_unreal's, after this script) ignored."""
    def __getattr__(self, k):
        if k == "quit_editor":
            def skip():
                unreal.SystemLibrary = _real
                unreal.log("[ue] shoot_polder: editor kept open for the screenshots")
            return skip
        return getattr(_real, k)


import shoot_wereld  # noqa: E402,F401  (registers its tick: views, settle, screenshot, quit)
unreal.SystemLibrary = _Once()
