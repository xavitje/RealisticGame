"""Import the map picture (tools/life/make_map.py) as /Game/Lab/Map/T_WijkMap: UI texture, no mips, sRGB.
  python tools/unreal/run_ue.py map "Kaart" "importeren" --cmd tools/unreal/import_map.py"""
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
t = unreal.AssetImportTask()
# stap 19: LAB_MAP_NAME=wereld_map imports the whole Wereld (tools/life/make_world_map.py) as T_WereldMap
NAME = os.environ.get("LAB_MAP_NAME", "wijk_map")
ASSET = "T_" + "".join(w.capitalize() for w in NAME.split("_"))
t.filename = str(ROOT / "assets" / "props" / "map" / (NAME + ".png"))
t.destination_path, t.destination_name = "/Game/Lab/Map", ASSET
t.automated, t.replace_existing, t.save = True, True, True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
tex = unreal.load_asset("/Game/Lab/Map/" + ASSET)
assert tex, "map import failed"
tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
# the Wereld map (8192 px) is drawn shrunk on M: it needs mips there, or the streets flicker
tex.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS if NAME != "wereld_map"
                        else unreal.TextureMipGenSettings.TMGS_SHARPEN4)
tex.set_editor_property("never_stream", True)
unreal.EditorAssetLibrary.save_loaded_asset(tex)
unreal.log_warning(f"[map] {tex.get_path_name()} {tex.blueprint_get_size_x()} px")
