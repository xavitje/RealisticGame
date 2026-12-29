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
    if what.startswith("script:"):               # any tools/ script in the GUI editor (editor subsystems), then quit
        import runpy
        try:
            runpy.run_path(str(root / what[len("script:"):]), run_name="__main__")
        finally:
            unreal.SystemLibrary.quit_editor()
    elif what == "district_nostream":             # N7 v2: keep the whole district loaded (no HLOD stand-ins)
        import wijk_nostream  # noqa: F401
    elif what == "district_pie":                  # diagnosis: Play-In-Editor screenshot from the player
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
        import pie_check  # noqa: F401
    elif what == "district_hlodview":             # diagnosis: what the HLODs alone look like (nothing loaded)
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
        import shoot  # noqa: F401
    elif what == "district_shoot":              # niveau 7 v2: only screenshots + fps of the saved district
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
        # World Partition loads nothing in the editor by default (then only the HLODs show): load every actor
        wpl = unreal.WorldPartitionBlueprintLibrary
        descs = wpl.get_actor_descs()
        wpl.load_actors([d.guid for d in descs])
        unreal.log(f"[ue] loaded {len(descs)} actors of the district")
        import shoot  # noqa: F401
    elif what == "life":                        # niveau 8: people, cars and birds in the district
        sys.path.insert(0, str(root / "tools" / "life"))
        import build_life  # noqa: F401  (runs on import)
    elif what == "life_budget":                 # game M0: max draw distance for the life (fps)
        sys.path.insert(0, str(root / "tools" / "life"))
        import budget
        budget.task()
    elif what == "life_pie":                    # niveau 8: Play test of the living district (fps + screenshots)
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
        sys.path.insert(0, str(root / "tools" / "life"))
        import life_pie  # noqa: F401
    elif what == "life_probe":                  # niveau 8 diagnosis
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Maps/Wijk")
        sys.path.insert(0, str(root / "tools" / "life"))
        import probe_trace  # noqa: F401
    elif what == "wereld_shots":                # stad stap 4: screenshots of /Game/Maps/Wereld (no quit before frames)
        import shoot_wereld  # noqa: F401
    elif what == "heist_shots":                 # museumkraak: product screenshots of the heist props
        import shoot_heist_props  # noqa: F401
    elif what in ("stad_grijs", "stad_sub"):    # stad stap 2: the grey city test map / its sublevel for the game
        sys.argv = ["build_grey_city.py", what]
        import build_grey_city  # noqa: F401  (runs the task on import)
    elif what == "district":                    # niveau 7
        sys.argv = ["build_district.py", what]
        import build_district  # noqa: F401  (runs the task on import)
    else:                                       # niveau 6
        sys.argv = ["build_level.py", what]
        import build_level  # noqa: F401  (runs the task on import)
