"""The clothes shop's outfits (31-12): colours, patterns and a wider waist for BP_<naam>_<Key> in RealismLab.

New shapes are built in MensenLab (make_people.py <naam>_<Key>, SHOP) and their folder is copied to RealismLab first; the
recoloured ones (COPY) are made here from a set the person already has. Every outfit gets its own meshes and materials in
/Game/MetaHumans/<naam>_<Key>/Clothing: the shared Fab materials and the other people's clothes stay as they are.

  python tools/unreal/run_ue.py outfits "Outfits" "kleuren" --cmd tools/people/dress_shop.py -- Pieter [Key ...]
"""
import math
import os
import pathlib
import sys

import unreal

eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
sds, lib = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
MH, OWN = "/Game/MetaHumans", "/Game/Outfits/Winkel"
ROOT = pathlib.Path(__file__).resolve().parents[2]
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game/Outfits", "/Game/MetaOutfits", "/Game/T-Shirt", "/Game/01_New_Cloth", MH], True)

COPY = {"Zomer": "Undercover", "Groen": "Undercover", "Sport": "Heist"}
BLACK, WHITE = (0.012, 0.012, 0.014), (0.55, 0.55, 0.53)
_BOOTS = dict(diffuse_color_1=(0.045, 0.026, 0.014), diffuse_color_2=(0.02, 0.012, 0.007), B_diffuse_color_1=(0.02, 0.013, 0.008))
_JEANS = dict(diffuse_color_1=(0.055, 0.085, 0.15), diffuse_color_2=(0.03, 0.055, 0.12))


def casual(colour):
    """The casual set paints by mask: one colour everywhere also hides the small chest logo."""
    return dict(AlbedoTint=(1, 1, 1), Color_Base=colour, **{f"Color_0{n}": colour for n in range(1, 7)})


def shirt(colour, side=None, buttons=(0.6, 0.6, 0.58), **more):
    side = side or colour
    return dict(TuckPush=0.0, UseCustomColors=colour != (1, 1, 1), Color_Left_side=colour, Color_right_side=side, Color_left_pocket=colour, Color_right_pocket=side, Color_left_side=colour,
                Color_Right_side=side, Color_buttons=buttons, **more)


# outfit -> part of the original material's name -> parameters (a string is a texture, a number a scalar)
LOOK = {
    "Leer": {},
    "Zomer": {"Casual_Shirt": casual(WHITE), "Casual_Pant": casual((0.12, 0.21, 0.42)), "Slippers": casual((0.16, 0.09, 0.045))},
    "Groen": {"Casual_Shirt": casual((0.035, 0.10, 0.035)), "Casual_Pant": casual((0.10, 0.058, 0.03)), "Slippers": casual((0.03, 0.025, 0.02))},
    "Sport": {"Jacket": dict(diffuse_color_1=WHITE, diffuse_color_2=(0.8, 0.42, 0.01), C_color=BLACK, B_diffuse_color_1=(0.8, 0.42, 0.01)),
              "Shoes": dict(diffuse_color_1=(0.8, 0.42, 0.01), diffuse_color_2=BLACK, B_diffuse_color_1=(0.8, 0.42, 0.01))},
    "Ruit": {"Shirt_04": shirt((1, 1, 1), BaseColor="T_Shirt_04_BaseColor_var2"), "jeans": _JEANS, "boots": _BOOTS},
    "Werk": {"Shirt_02": shirt((1, 1, 1), BaseColor="T_Shirt_02_BaseColor_var3"), "Khaos": {"M1 Tint": (0.16, 0.115, 0.07)},
             "sneakers": dict(diffuse_color_1=(0.09, 0.085, 0.08), diffuse_color_2=(0.5, 0.48, 0.44), B_diffuse_color_1=(0.05, 0.05, 0.05))},
    "Tshirt": {"T-Shirt": dict(TShirt_Color=BLACK, Show_Chest_Logo=False, Show_Back_Logo=False), "jeans": _JEANS,
               "Sneakers": dict(Sneakers_Color=WHITE)},
    "Training": {"Sleeveless": dict(Tint=(0.35, 0.02, 0.02), Brightness=4.0),
                 "sneakers": dict(diffuse_color_1=WHITE, diffuse_color_2=(0.35, 0.02, 0.02), B_diffuse_color_1=(0.1, 0.1, 0.1))},
    "Oranje": {"Shirt_04": dict(shirt((0.5, 0.11, 0.012), None, BLACK, BaseColor="WhiteSquareTexture"), Color_left_pocket=BLACK, Color_right_pocket=BLACK), "cargo": dict(diffuse_color_1=(0.03, 0.03, 0.032), diffuse_color_2=BLACK),
               "boots": dict(diffuse_color_1=BLACK, diffuse_color_2=BLACK)},
    "Donker": {"Shirt_04": shirt((0.018, 0.022, 0.04), buttons=(0.03, 0.03, 0.035), BaseColor="WhiteSquareTexture"),
               "jeans": dict(diffuse_color_1=(0.012, 0.012, 0.013), diffuse_color_2=(0.012, 0.012, 0.014)), "Sneakers": dict(Sneakers_Color=BLACK)},
}
WIDER = ("Shirt_0", "T-Shirt", "Sleeveless")     # worn loose over trousers that are not made for them
WAIST, TORSO, CM = (108.0, 116.0), (21.0, 27.0), 3.0       # full below the first height, nothing above the second; the arms hang outside TORSO


def texture(name):
    if name == "WhiteSquareTexture":
        return unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    for d in reg.get_assets_by_path("/Game", True):
        if str(d.asset_name) == name:
            return d.get_asset()
    raise AssertionError(name)


def plain_sweatpants(old):
    """The Fab trousers carry the maker's name on a label: the same material with that label blank."""
    path = f"{OWN}/M_Trainingsbroek"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing = str(ROOT / "assets/people/kleding/T_Trainingsbroek_BaseColor.png"), OWN, True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    m = eal.duplicate_asset(old.get_path_name().split(".")[0], path)
    node = mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_BASE_COLOR)
    todo, done = [node], 0
    while todo:
        n = todo.pop()
        if isinstance(n, unreal.MaterialExpressionTextureBase) and "BaseColor" in n.get_editor_property("texture").get_name():
            n.set_editor_property("texture", unreal.load_asset(f"{OWN}/T_Trainingsbroek_BaseColor"))
            done += 1
        todo += [x for x in mel.get_inputs_for_material_expression(m, n) if x]
    assert done, "no base colour texture found in the sweatpants material"
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def widen(mesh, body):
    """Move the shirt outward around the waist, in our own copy of the mesh. The guard's fix does this in the material, along
    the normals (tuck_guard_shirt.py): the edge of a hem then stays behind and shows through the trousers."""
    if eal.get_metadata_tag(mesh, "Taille"):
        return
    geo = unreal.DynamicMesh()
    G = unreal
    G.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, geo, G.GeometryScriptCopyMeshFromAssetOptions(), G.GeometryScriptMeshReadLOD())
    pts = G.GeometryScript_MeshQueries.get_all_vertex_positions(geo, False)
    pts = next(x for x in (pts if isinstance(pts, tuple) else (pts,)) if isinstance(x, G.GeometryScriptVectorList))
    v = list(G.GeometryScript_List.convert_vector_list_to_array(pts))
    step = lambda lo, hi, x: (lambda t: t * t * (3 - 2 * t))(min(1.0, max(0.0, (x - lo) / (hi - lo))))  # noqa: E731
    moved = 0
    for q in v:
        d = math.hypot(q.x, q.y)
        cm = CM * (1 - step(*WAIST, q.z)) * (1 - step(*TORSO, d))
        if cm > 0.01 and d > 1:
            q.x, q.y, moved = q.x * (1 + cm / d), q.y * (1 + cm / d), moved + 1
    assert moved, mesh.get_name()
    G.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(geo, G.GeometryScript_List.convert_array_to_vector_list(v))
    o = G.GeometryScriptCopyMeshToAssetOptions()
    o.enable_recompute_normals = o.enable_recompute_tangents = o.replace_materials = o.emit_transaction = False
    G.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(geo, mesh, o, G.GeometryScriptMeshWriteLOD())
    sk = G.EditorSkeletalMeshLibrary       # the other LODs again from this one, like outfit_lods.py
    mesh.set_editor_property("lod_settings", body.get_editor_property("lod_settings"))
    ok = sk.regenerate_lod(mesh, sk.get_lod_count(body), True, False)
    eal.set_metadata_tag(mesh, "Taille", str(CM))
    unreal.log(f"[winkel] {mesh.get_name()}: {moved} of {len(v)} vertices wider, LODs {ok} {sk.get_lod_count(mesh)}")


def own_material(old, folder, key, part):
    """This outfit's own copy of the material in a slot, with its look; made anew every run from the original."""
    name = f"MI_{key}_{part}_{old.get_name().replace('MI_WI_OA_', '').replace('MI_WI_', '')}"
    path = f"{folder}/{name}"
    if eal.does_asset_exist(path):
        return unreal.load_asset(path)
    if isinstance(old, unreal.MaterialInstanceConstant):
        m = eal.duplicate_asset(old.get_path_name().split(".")[0], path)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(m, old)
    return m


def paint(m, key):
    name = m.get_name()
    have = {str(n) for f in (mel.get_static_switch_parameter_names, mel.get_vector_parameter_names, mel.get_scalar_parameter_names, mel.get_texture_parameter_names) for n in f(m)}
    for part, params in LOOK[key].items():
        if part.lower() not in name.lower().split("_", 2)[-1]:
            continue
        for k, v in params.items():
            if k not in have:       # the two shirts spell their sides differently
                continue
            if isinstance(v, bool):
                mel.set_material_instance_static_switch_parameter_value(m, k, v)
            elif isinstance(v, str):
                mel.set_material_instance_texture_parameter_value(m, k, texture(v))
            elif isinstance(v, tuple):
                mel.set_material_instance_vector_parameter_value(m, k, unreal.LinearColor(*v, 1))
            else:
                mel.set_material_instance_scalar_parameter_value(m, k, v)
    mel.update_material_instance(m)
    eal.save_loaded_asset(m)


def clothes(bp):
    """The Blueprint's own garment components."""
    seen = {}
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):       # hands out some components twice
        o = lib.get_object(sds.k2_find_subobject_data_from_handle(h))
        m = o.get_skeletal_mesh_asset() if isinstance(o, unreal.SkeletalMeshComponent) else None
        if m and "/Clothing/" in m.get_path_name():
            seen[o.get_name()] = (o, m)
    parts = [seen[k] for k in sorted(seen)]
    # first person takes the sleeves from the component "SkeletalMesh" (LabPlayerComponent, BuildFirstPersonArms): the shirt goes there
    top = next((p for p in parts if any("shirt" in str(s.get_editor_property("material_interface").get_name()).lower() or s.get_editor_property("material_interface").get_name() == "WorldGridMaterial"
                                        for s in p[1].get_editor_property("materials"))), parts[0])
    if len(parts) > 1 and top is not parts[0]:
        first = parts[0]
        first[0].set_editor_property("skeletal_mesh_asset", top[1])
        top[0].set_editor_property("skeletal_mesh_asset", first[1])
        parts = [(first[0], top[1]), (top[0], first[1])] + [p for p in parts if p is not first and p is not top]
    return parts


def dress(person, key):
    folder, bp_path = f"{MH}/{person}_{key}/Clothing", f"{MH}/{person}_{key}/BP_{person}_{key}"
    if key in COPY and not eal.does_asset_exist(bp_path):
        src = f"{person}_{COPY[key]}"
        assert eal.duplicate_asset(f"{MH}/{src}/BP_{src}", bp_path), bp_path
    bp = unreal.load_asset(bp_path)
    assert bp, f"{bp_path} missing: build it with make_people.py and copy its folder"
    for n, (comp, mesh) in enumerate(clothes(bp)):
        if not mesh.get_path_name().startswith(folder):
            path = f"{folder}/{person}_{key}_Outfits_{n + 1}"
            mesh = unreal.load_asset(path) if eal.does_asset_exist(path) else eal.duplicate_asset(mesh.get_path_name().split(".")[0], path)
            comp.set_editor_property("skeletal_mesh_asset", mesh)
        slots = list(mesh.get_editor_property("materials"))
        if any(w in s.get_editor_property("material_interface").get_name() for w in WIDER for s in slots) or slots[0].get_editor_property("material_interface").get_name() == "WorldGridMaterial":
            widen(mesh, unreal.load_asset(f"{MH}/{person}_{key}/Body/SKM_{person}_{key}_BodyMesh"))
        over = list(comp.get_editor_property("override_materials"))
        for i, s in enumerate(slots):
            old = (over[i] if i < len(over) else None) or s.get_editor_property("material_interface")
            if not old:
                continue
            if old.get_name() == "WorldGridMaterial":       # the rolled-sleeves item forgets its material when built
                old = unreal.load_asset("/Game/Outfits/Shirt_02/Shirt_02/Materials/MI_Shirt_02")
            elif old.get_name() == "M_BaseSweatpants":
                old = plain_sweatpants(old)
            m = old if old.get_name().startswith(f"MI_{key}_") else own_material(old, folder, key, n + 1)
            paint(m, key)
            s.set_editor_property("material_interface", m)
            unreal.log(f"[winkel] {person}_{key} part {n + 1} slot {i}: {old.get_name()} -> {m.get_name()} < {m.get_base_material().get_name()}")
        mesh.set_editor_property("materials", slots)
        comp.set_editor_property("override_materials", [])
        eal.save_loaded_asset(mesh)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    eal.save_loaded_asset(bp)


args = [a for a in sys.argv[1:] if not a.startswith("-")] or os.environ.get("OUTFITS", "").split()
assert args, "give a person, and optionally outfits"
for k in args[1:] or LOOK:
    dress(args[0], k)
unreal.log_warning("[winkel] done")
