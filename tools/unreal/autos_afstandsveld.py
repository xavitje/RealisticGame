"""The brand-free cars: no mesh distance field. With one, Lumen drew black triangles on the street under every parked
car (29-12, gone with the field off). Run it again after an import of these cars, in the GUI editor:
  (LAB_CARS="dw_x1 dw_rossa": others than these)
  UnrealEditor.exe <project> /Engine/Maps/Entry -ExecutePythonScript=<this file>
(in a commandlet the build settings do not stick, see fix_car_build.py)"""
import os

import unreal

CARS = (os.environ.get("LAB_CARS") or "sedan gezinsauto suv gezinsbus sportauto sedan_groot taxi pickup politie bezorgbus stadsbus vuilniswagen trekker oplegger").split()
lib = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
EA = unreal.EditorAssetLibrary
done = wrong = 0
try:
    for car in CARS:
        for path in EA.list_assets(f"/Game/Life/CarsLean/{car}", recursive=True):
            sm = EA.load_asset(path)
            if not isinstance(sm, unreal.StaticMesh):
                continue
            tris, mats = sm.get_num_triangles(0), len(sm.static_materials)
            bs = lib.get_lod_build_settings(sm, 0)
            if bs.get_editor_property("distance_field_resolution_scale") != 0.0:
                bs.set_editor_property("distance_field_resolution_scale", 0.0)
                lib.set_lod_build_settings(sm, 0, bs)
                EA.save_loaded_asset(sm)
            now = lib.get_lod_build_settings(sm, 0).get_editor_property("distance_field_resolution_scale")
            ok = now == 0.0 and sm.get_num_triangles(0) == tris and len(sm.static_materials) == mats
            done, wrong = done + ok, wrong + (not ok)
            unreal.log_warning(f"[veld] {sm.get_name()} field {now} triangles {tris} -> {sm.get_num_triangles(0)}{'' if ok else ' WRONG'}")
finally:
    unreal.log_warning(f"[veld] end: {done} good, {wrong} wrong")
    unreal.SystemLibrary.quit_editor()
