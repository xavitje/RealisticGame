"""Niveau 6: check that the Unreal project opens headless and Python runs (prints the engine version)."""
import unreal

print("[ue] engine", unreal.SystemLibrary.get_engine_version())
print("[ue] project", unreal.Paths.project_dir())
