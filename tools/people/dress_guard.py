"""Museumkraak: dress the museum guard (after make_people Bewaker_Jan): plain light-blue shirt with patches, navy cargo
pants, black boots.

Run: UnrealEditor-Cmd <MensenLab.uproject> -run=pythonscript -script=tools/people/dress_guard.py
     (env GUARD_SHIRT_TEX=<png> swaps the shirt texture, e.g. assets/people/guard/uv_grid.png to find the UV layout)
The Fab shirt's own colour is a plaid texture (BaseColor) with tints per area and a green "dirt" layer on the back, so
the guard shirt gets its own BaseColor (tools/people/make_guard_shirt.py: light blue + patches) and no tint or dirt.
Pants and boots change only on the guard's own built instances; nobody else wears the shirt, so MI_Shirt_04 is his.
"""
import os
import pathlib

import unreal

ROOT = pathlib.Path(r"D:/RealisticGame")
# env GUARD_NAMES="Henk_Bewaker,Bram_Bewaker" dresses those built MetaHumans (default: Jan of 29-11)
GUARDS = [f"/Game/MetaHumans/{n.strip()}" for n in os.environ.get("GUARD_NAMES", "Bewaker_Jan").split(",") if n.strip()]
SHIRT_TEX = pathlib.Path(os.environ.get("GUARD_SHIRT_TEX", ROOT / "assets/people/guard/T_GuardShirt_BaseColor.png"))
NO_TINT = (1, 1, 1, 0)                # alpha = tint amount
NAVY = (0.012, 0.018, 0.045, 1)
STITCH = (0.03, 0.035, 0.06, 1)       # the Fab pants/boots stitch in bright blue
BLACK = (0.012, 0.012, 0.014, 1)
SHIRT = dict(Color_Left_side=NO_TINT, Color_right_side=NO_TINT, Color_left_pocket=NO_TINT, Color_right_pocket=NO_TINT)
PANTS = dict(diffuse_color_1=NAVY, B_diffuse_color_1=NAVY, C_color=NAVY, diffuse_color_2=STITCH)
KHAOS = {"M1 Tint": (0.10, 0.14, 0.34, 1)}   # Clarkston carpenter pants: tint over their own (light) base colour
BOOTS = dict(diffuse_color_1=BLACK, B_diffuse_color_1=BLACK, diffuse_color_2=BLACK)

mel = unreal.MaterialEditingLibrary
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(GUARDS, True)

t = unreal.AssetImportTask()
t.filename, t.destination_path, t.automated, t.save, t.replace_existing = str(SHIRT_TEX), "/Game/Outfits/Shirt_04/Guard", True, True, True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
tex = unreal.load_asset(f"/Game/Outfits/Shirt_04/Guard/{SHIRT_TEX.stem}")
assert tex, SHIRT_TEX

done = 0
SHIRT_MI = unreal.EditorAssetLibrary.find_asset_data("/Game/Outfits/Shirt_04/Shirt_04/Materials/MI_Shirt_04")
for a in [x for g in GUARDS for x in reg.get_assets_by_path(g, recursive=True)] + [SHIRT_MI]:
    mi = a.get_asset()
    if not isinstance(mi, unreal.MaterialInstanceConstant):
        continue
    base = mi.get_base_material().get_path_name()  # each Fab item ships its own copy of the base material
    params = (SHIRT if "/Outfits/Shirt_04/" in base else BOOTS if "/Outfits/Boots/" in base
              else PANTS if "/Outfits/Cargopants/" in base else KHAOS if "/Outfits/KhaosMDF503/" in base else None)
    if not params:
        continue
    have = {str(n) for n in mel.get_vector_parameter_names(mi.get_base_material())}
    for p, rgba in params.items():
        if p in have:
            mel.set_material_instance_vector_parameter_value(mi, p, unreal.LinearColor(*rgba))
    if params is SHIRT:
        mel.set_material_instance_texture_parameter_value(mi, "BaseColor", tex)
        mel.set_material_instance_scalar_parameter_value(mi, "Dirt_mask_multiplier", 0.0)
    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    done += 1
    unreal.log(f"GUARDDRESS {a.package_name}: {sorted(set(params) & have)}")
assert done >= 3, f"expected shirt, pants and boots under {GUARDS}, got {done}: build the guard first"
unreal.log(f"GUARDDRESS done, shirt texture {tex.get_path_name()}")
