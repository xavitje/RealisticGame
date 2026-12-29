"""26-12: only the punch sounds of tools/props/melee_fx.py into /Game/Lab/Fx (import_combat_fx.py redoes the whole folder and its
materials), and what the parked cars' meshes look like in Unreal (Rafi: the bus is an ugly low-poly with gaps).
  python tools/unreal/run_ue.py punch "Slaggeluid" "importeren" --cmd tools/unreal/import_punch.py"""
import pathlib

import unreal

SRC = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props" / "combat_fx"
tasks = []
for n in ("S_Punch1", "S_Punch2", "S_Swish"):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = str(SRC / f"{n}.wav"), "/Game/Lab/Fx"
    t.automated, t.replace_existing, t.save = True, True, True
    tasks.append(t)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for t in tasks:
    s = unreal.load_asset("/Game/Lab/Fx/" + pathlib.Path(t.filename).stem)
    assert t.imported_object_paths and s, t.filename
    unreal.log_warning(f"[punch] {s.get_name()} {s.get_editor_property('duration'):.2f} s")
for car in ("vwbus", "octavia", "audi_q8", "busje", "kever"):
    sm = unreal.load_asset(f"/Game/Life/CarsLean/{car}/SM_{car}_full")
    if not sm:
        continue
    ns = sm.get_editor_property("nanite_settings")
    unreal.log_warning(f"[car] {car}: fallback {sm.get_num_triangles(0)} tris, nanite {ns.get_editor_property('enabled')}, keep {ns.get_editor_property('keep_percent_triangles')}, "
                       f"trim {ns.get_editor_property('trim_relative_error')}, target {ns.get_editor_property('fallback_target')}, "
                       f"slots {[(str(m.material_slot_name), m.material_interface.get_name() if m.material_interface else None) for m in sm.static_materials]}")
