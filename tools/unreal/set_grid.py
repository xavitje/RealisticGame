"""Eén wereld: set the World Partition runtime grid (cell size, loading range) of a map and save it. Python cannot
reach the grid itself; ULabWorldTools::SetRuntimeGrid (C++, LabWorldTools.cpp) does it by reflection.

  python tools/unreal/run_ue.py set_grid "Grid Wijk_Stream" "cel 128 m, laden 600 m" --timeout 900
         --args "-ExecutePythonScript=D:/RealisticGame/tools/unreal/set_grid.py"   (env LAB_MAP, LAB_CELL_M, LAB_LOAD_M)
Then rebuild the HLODs of that map (they depend on the grid) and package again.
"""
import os

import unreal

MAP = os.environ.get("LAB_MAP", "/Game/Maps/Wijk_Stream")
CELL_M = int(os.environ.get("LAB_CELL_M", "128"))
LOAD_M = float(os.environ.get("LAB_LOAD_M", "600"))

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert les.load_level(MAP), f"cannot load {MAP}"
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
n = unreal.LabWorldTools.set_runtime_grid(world, CELL_M * 100, LOAD_M * 100)
assert n > 0, "no grid values set (see the [ue] lines from SetRuntimeGrid)"
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[ue] {MAP}: {n} grid values set (cell {CELL_M} m, loading range {LOAD_M} m), saved")
unreal.SystemLibrary.quit_editor()
