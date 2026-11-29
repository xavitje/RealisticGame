"""Import the heist props (built in tools/props/) into RealismLab under /Game/Heist. Headless:
  python tools/unreal/run_ue.py heist_props "Kraakspullen" "props importeren" --cmd tools/unreal/import_heist_props.py --timeout 900
glTF keeps the Blender materials where they map 1:1 (image textures); the uniform decal textures go in as plain textures.
"""
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROPS = ROOT / "assets" / "props"
MESHES = ["dome_camera.glb", "loot_bag.glb", "duty_rig.glb", "flashlight_holder.glb", "duty_belt.glb"]
UNIFORM = PROPS / "textures" / "uniform"


def task(src, dest):
    t = unreal.AssetImportTask()
    t.filename = str(src)
    t.destination_path = dest
    t.automated = True
    t.replace_existing = True
    t.save = True
    return t


tasks = [task(PROPS / m, "/Game/Heist/Props/" + pathlib.Path(m).stem) for m in MESHES if (PROPS / m).exists()]
tasks += [task(p, "/Game/Heist/Uniform/Textures") for p in sorted(UNIFORM.glob("*.png"))]
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for t in tasks:
    unreal.log(f"[heist] {pathlib.Path(t.filename).name}: {len(t.imported_object_paths)} assets")

# Normal maps: mark as normal maps and flip green (made OpenGL-style, Unreal is DirectX).
for path in unreal.EditorAssetLibrary.list_assets("/Game/Heist/Uniform/Textures", recursive=False):
    if "_Normal" in path:
        tex = unreal.EditorAssetLibrary.load_asset(path)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", True)
        tex.set_editor_property("srgb", False)
        unreal.EditorAssetLibrary.save_loaded_asset(tex)
    elif "_Roughness" in path or "_Opacity" in path:
        tex = unreal.EditorAssetLibrary.load_asset(path)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
        unreal.EditorAssetLibrary.save_loaded_asset(tex)
unreal.log("[heist] done")
