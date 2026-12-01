"""Import the map picture (tools/life/make_map.py) as /Game/Lab/Map/T_WijkMap: UI texture, no mips, sRGB.
  python tools/unreal/run_ue.py map "Kaart" "importeren" --cmd tools/unreal/import_map.py"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
t = unreal.AssetImportTask()
t.filename = str(ROOT / "assets" / "props" / "map" / "wijk_map.png")
t.destination_path, t.destination_name = "/Game/Lab/Map", "T_WijkMap"
t.automated, t.replace_existing, t.save = True, True, True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
tex = unreal.load_asset("/Game/Lab/Map/T_WijkMap")
assert tex, "map import failed"
tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
tex.set_editor_property("never_stream", True)
unreal.EditorAssetLibrary.save_loaded_asset(tex)
unreal.log_warning(f"[map] {tex.get_path_name()} {tex.blueprint_get_size_x()} px")
