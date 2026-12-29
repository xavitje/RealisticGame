"""Put the maker-free textures of wreck c (tools/life/wrak_merkloos.py) over the ones in the game, same names and settings.

Commandlet: LAB_WRAK=<folder with wrak_c_*.png> UnrealEditor-Cmd <project> -run=pythonscript -script=tools/unreal/wrak_import.py"""
import os
import unreal

DIR = "/Game/Stad/Props/wrak_c/wrak_c/Textures"
KEEP = ("srgb", "compression_settings", "lod_group", "virtual_texture_streaming", "flip_green_channel", "mip_gen_settings", "max_texture_size")
eal, tools = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
for name, file in (("Image_0_002", "kleur"), ("Image_1_002", "ruw"), ("Image_3", "normaal")):
    t = unreal.load_asset(f"{DIR}/{name}")
    was = {k: t.get_editor_property(k) for k in KEEP}
    size = (t.blueprint_get_size_x(), t.blueprint_get_size_y())
    unreal.log(f"[wrak] {name}: {size} {was}")
    assert (name == "Image_3") == (was["compression_settings"] == unreal.TextureCompressionSettings.TC_NORMALMAP), "this is not the texture I expect"
    k = unreal.AssetImportTask()
    k.filename, k.destination_path, k.destination_name = f"{os.environ['LAB_WRAK']}/wrak_c_{file}.png", DIR, name
    k.replace_existing, k.automated, k.save = True, True, False
    tools.import_asset_tasks([k])
    t = unreal.load_asset(f"{DIR}/{name}")
    for p, v in was.items():
        t.set_editor_property(p, v)
    assert (t.blueprint_get_size_x(), t.blueprint_get_size_y()) == size and k.imported_object_paths, name
    assert eal.save_loaded_asset(t, False), name
m = unreal.load_asset("/Game/Stad/Props/wrak_c/wrak_c/Materials/Material_23")
used = {t.get_name() for t in unreal.MaterialEditingLibrary.get_used_textures(m)} if isinstance(m, unreal.Material) else {p.parameter_value.get_name() for p in m.get_editor_property("texture_parameter_values") if p.parameter_value}
assert {"Image_0_002", "Image_1_002", "Image_3"} <= used, used
unreal.log_warning("[wrak] done")
