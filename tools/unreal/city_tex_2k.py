"""Stap 18 (14-12, 8 GB VRAM over budget): the 4K textures of the city/district/polder tiles to 2K with LODBias 1
(the source stays 4K; LODBias 0 brings it back). Outfits and characters, also in TEXTUREGROUP_World, stay 4K.
Each .uasset is copied to D:/RG_backup/tex2k_<time>/ first. Env LAB_DRY=1: only list."""
import os, shutil, time
import unreal

FOLDERS = ("/Game/Stad/", "/Game/Stad2Tegels/", "/Game/StadTegels/", "/Game/Wijk/", "/Game/PolderTegels/")
DRY = os.environ.get("LAB_DRY") == "1"
content = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
backup = f"D:/RG_backup/tex2k_{time.strftime('%H%M')}/"
ar = unreal.AssetRegistryHelpers.get_asset_registry()
done = []
for a in ar.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "Texture2D"), False):
    path = str(a.package_name)
    if not path.startswith(FOLDERS):
        continue
    t = a.get_asset()
    if not t or t.blueprint_get_size_x() < 4096 or t.get_editor_property("lod_bias") >= 1:
        continue
    src = content + path[len("/Game/"):] + ".uasset"
    if not DRY:
        os.makedirs(os.path.dirname(backup + path[6:]), exist_ok=True)
        shutil.copy2(src, backup + path[6:] + ".uasset")
        t.set_editor_property("lod_bias", 1)
        assert unreal.EditorAssetLibrary.save_loaded_asset(t, False), path
    done.append(path)
unreal.log_warning(f"[ue] city_tex_2k: {len(done)} textures {'would be' if DRY else 'set to'} LODBias 1, backup {backup}")
