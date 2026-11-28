"""MensenLab: runs at editor start. If tools/people wrote Saved/lab_task.txt, run that task once (same pattern as
RealismLab: -ExecutePythonScript quits before the first frame, so GUI work goes through this file).
Tasks: 'open <naam>' = open that MetaHuman in MetaHuman Creator (for the one-time Epic login);
       anything else = tools/people/<task>.py imported with sys.argv = [task, ...args]."""
import pathlib
import sys

import unreal

task = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "lab_task.txt"
if task.exists():
    what = task.read_text().split()
    task.unlink()
    unreal.log(f"[mensen] lab task: {what}")
    if what[0] == "open":
        unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/Mensen"], True)
        ch = unreal.load_asset(f"/Game/Mensen/{what[1]}")
        unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).open_editor_for_assets([ch])
    else:  # wait until the editor is fully up (TextureGraph, renderer) before running the task
        root = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parents[1]
        sys.path.insert(0, str(root / "tools" / "people"))
        sys.argv = what
        frames = [0]

        def _run(dt):
            frames[0] += 1
            if frames[0] == 120:
                unreal.unregister_slate_post_tick_callback(_handle)
                try:
                    __import__(what[0])
                except Exception:  # a failed task must not leave an idle editor open for hours
                    import traceback
                    unreal.log_error("[mensen] task failed: " + traceback.format_exc())
                    unreal.SystemLibrary.quit_editor()

        _handle = unreal.register_slate_post_tick_callback(_run)
