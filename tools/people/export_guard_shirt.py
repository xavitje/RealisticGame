"""Museumkraak: export the guard shirt mesh (with its UVs) to FBX, so the patches can be placed on its UV layout in Blender.

Run (MensenLab commandlet): UnrealEditor-Cmd <MensenLab.uproject> -run=pythonscript -script=tools/people/export_guard_shirt.py
Out: assets/people/guard/shirt.fbx (read by tools/people/bake_shirt_maps.py). The worn shirt is the skeletal
SK_Shape_tall_mid_man (SM_Shirt_04_man is a 1k-vertex proxy with only a lightmap UV). Exporting a skeletal mesh to
FBX asserts in 5.8 (commandlet and GUI alike), so it is copied into a temporary static mesh first (Geometry Script).
"""
import pathlib

import unreal

OUT = pathlib.Path(r"D:/RealisticGame") / "assets" / "people" / "guard"
OUT.mkdir(parents=True, exist_ok=True)
TMP = "/Game/Lab/SM_GuardShirt_Export"
skel = unreal.load_asset("/Game/Outfits/Shirt_04/Shirt_04/Meshes/SK_Shape_tall_mid_man")
assert skel
gs = unreal.GeometryScript_AssetUtils
dm = unreal.DynamicMesh()
opts = unreal.GeometryScriptCopyMeshFromAssetOptions()
lod = unreal.GeometryScriptMeshReadLOD()
dm, outcome = gs.copy_mesh_from_skeletal_mesh(skel, dm, opts, lod)
unreal.log(f"GUARDEXPORT copy {outcome} tris {unreal.GeometryScript_MeshQueries.get_num_triangle_i_ds(dm)}")
if unreal.EditorAssetLibrary.does_asset_exist(TMP):
    unreal.EditorAssetLibrary.delete_asset(TMP)
try:
    res = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, TMP, unreal.GeometryScriptCreateNewStaticMeshAssetOptions())
except Exception as e:
    unreal.log(f"GUARDEXPORT create failed: {e!r} | {unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh.__doc__}")
    raise
sm, outcome = res if isinstance(res, tuple) else (res, "?")
unreal.log(f"GUARDEXPORT static {outcome}")
t = unreal.AssetExportTask()
t.object, t.filename, t.automated, t.prompt, t.replace_identical = sm, str(OUT / "shirt.fbx"), True, False, True
t.exporter = unreal.StaticMeshExporterFBX()
unreal.log(f"GUARDEXPORT {unreal.Exporter.run_asset_export_task(t)} -> {t.filename}")
unreal.EditorAssetLibrary.delete_asset(TMP)
