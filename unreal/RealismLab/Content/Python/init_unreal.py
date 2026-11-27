"""Realism Lab: runs at editor start. If tools/unreal wrote a task file (Saved/lab_task.txt), do that task once:
'level' = build the Reguliersgracht level and then take screenshots + measure fps (tools/unreal/shoot.py), then quit.
(-ExecutePythonScript quits the editor as soon as the script returns, before any frame is drawn: no screenshots.)"""
import pathlib
import sys

import unreal

task = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "lab_task.txt"
if task.exists():
    what = task.read_text().strip()
    task.unlink()
    root = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parents[1]
    sys.path.insert(0, str(root / "tools" / "unreal"))
    unreal.log(f"[ue] lab task: {what}")
    if what == "district":                      # niveau 7
        sys.argv = ["build_district.py", what]
        import build_district  # noqa: F401  (runs the task on import)
    else:                                       # niveau 6
        sys.argv = ["build_level.py", what]
        import build_level  # noqa: F401  (runs the task on import)
