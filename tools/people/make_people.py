"""Niveau 8 (mensen): create MetaHuman Character assets from specs, in unreal/MensenLab.

Run as a GUI editor task (the build needs the TextureGraph engine, which a commandlet does not start):
  echo make_people <naam> [<naam>_<Set> ...] > unreal/MensenLab/Saved/lab_task.txt && UnrealEditor.exe unreal/MensenLab/MensenLab.uproject
Per person: create /Game/Mensen/<naam> (MetaHumanCharacter), start from a MetaHuman Creator preset (duplicate), set body to measured Dutch sizes (CBS: men 183 cm, women
169 cm on average, the tallest population on earth), then try the cloud steps (high-res textures, face rig;
they need an Epic login) and build (assemble) the MetaHuman into /Game/MetaHumans/<naam>.
Writes Saved/mensen_report.json: what each step did, so a failed cloud step is visible instead of silent.
"""
import json
import pathlib
import sys

import unreal

# name, MetaHuman Creator preset to start from (face, skin, hair, clothes), height in cm
PEOPLE = [
    dict(naam="Pieter", preset="Dominic", height=183.0, outfit="/Game/Outfits/techwearOutfit/WI_OA_techwearOutfit"),
    dict(naam="Anne", preset="Grace", height=169.0, outfit="/Game/Outfits/SurvivorOutfit/WI_OA_SurvivorOutfit"),
]  # outfits: Fab MetaHuman packages unpacked by install_outfits.py (round 2: the preset's white shirt + boxers only)
# Round 3: three outfit sets per person, for the game (Rafi: heist, mission, undercover as janitor/staff). A set
# character is a copy of the already rigged person (no cloud steps again) with other clothes; its build lands in
# /Game/MetaHumans/<naam>_<Set>. All animations stay valid: same skeleton, same body.
SETS = {
    "Heist": ["/Game/Outfits/techwearOutfit/WI_OA_techwearOutfit"],
    "Missie": ["/Game/Outfits/Soldier_Outfit_v1/WI_Soldier_Outfit_v1", "/Game/Outfits/Helmet_Outfit_v1/WI_Helmet_Outfit_v1"],
    # one complete outfit: a separate T-shirt + jeans always clipped at the waist (whatever the order they were put on)
    "Undercover": ["/Game/MetaOutfits/Casual_M_Outfit/WI_Casual_M_Outfit"],
}
PEOPLE += [dict(naam=f"{p['naam']}_{s}", base=f"/Game/Mensen/{p['naam']}", height=p["height"], outfit=items)
           for p in list(PEOPLE) for s, items in SETS.items()]
# Niveau 8 "leven": passers-by for the district. Without variety you see clones walking side by side. Heights drawn
# around the Dutch means (men 183 +- 7, women 169 +- 6 cm); one-piece outfits (separate shirt + jeans clipped in round 3),
# each person's clothing colour is tinted afterwards on their own built material instances (tools/people/tint_crowd.py).
_CAS, _SURV, _TECH = ("/Game/MetaOutfits/Casual_M_Outfit/WI_Casual_M_Outfit", "/Game/Outfits/SurvivorOutfit/WI_OA_SurvivorOutfit",
                      "/Game/Outfits/techwearOutfit/WI_OA_techwearOutfit")
CROWD = [("Daan", "Lorenzo", 186.0, _CAS), ("Bram", "Mateo", 179.0, _SURV), ("Henk", "Walter", 176.0, _CAS),
         ("Youssef", "Omari", 181.0, _TECH), ("Sem", "Kelvin", 190.0, _SURV), ("Sanne", "Vivian", 172.0, _SURV),
         ("Lotte", "Ada", 165.0, _SURV), ("Fatima", "Sunita", 163.0, _TECH), ("Ineke", "Sook-ja", 166.0, _SURV),
         ("Mila", "Jelena", 175.0, _TECH)]
PEOPLE += [dict(naam=n, preset=pr, height=h, outfit=o) for n, pr, h, o in CROWD]
# The people you can play as, next to Pieter and Anne (31-12; LabCast in LabSave.cpp). Presets nobody on the street uses.
# Only rigged here (no build): what they wear is built per set, run make_people <naam> <naam>_Heist.
PLAYERS = [("Dennis", "Bruce", 185.0), ("Milan", "Victor", 188.0), ("Jayden", "Cameron", 186.0), ("Tarik", "Orlando", 180.0),
           ("Bo", "Bo", 178.0), ("Ravi", "Jorge", 176.0), ("Naomi", "Zuri", 172.0), ("Yara", "Asha", 168.0),
           ("Femke", "Celeste", 174.0), ("Esra", "Etta", 169.0), ("Mei", "Aera", 164.0), ("Dewi", "Tuya", 166.0)]
PEOPLE += [dict(naam=n, preset=pr, height=h, rig_only=True) for n, pr, h in PLAYERS]
# Kraak: the museum guards in uniform (Bewaker_Jan's outfit of 29-11), as set characters <naam>_Bewaker copied from the
# rigged crowd person, so the same five still walk the streets in their own clothes. Colours/patches: dress_guard.py.
UNIFORM = ["/Game/Outfits/Shirt_04/WI_OA_Shirt_04", "/Game/Outfits/Cargopants/WI_OA_Cargopants", "/Game/Outfits/Boots/WI_OA_Boots"]
GUARDS = ["Henk", "Bram", "Daan", "Sem", "Youssef"]
PEOPLE += [dict(naam=f"{n}_Bewaker", base=f"/Game/Mensen/{n}", height=h, outfit=UNIFORM) for n, _, h, _ in CROWD if n in GUARDS]
# The clothes shop (31-12, Rafi: "3 outfits is niet genoeg"): new shapes for the shop, for any rigged
# person: run make_people <naam>_<Key>. The recoloured ones (Sport), all colours and the waist push: dress_shop.py.
_O = "/Game/Outfits/"
SHIRT, ROLLED, JEANS, CARGO, BOOTS = (_O + f"{n}/WI_OA_{n}" for n in ("Shirt_04", "Shirt_02", "Jeans", "Cargopants", "Boots"))
SNEAKERS = "/Game/01_New_Cloth/Custom_Sneakers/WI_Custom_Sneakers"
SHOP = {
    "Leer": [_SURV],
    "Ruit": [SHIRT, JEANS, BOOTS],
    "Werk": [ROLLED, _O + "KhaosMDF503/WI_KhaosMDF503", _O + "CasualSneakers/WI_OA_CasualSneakers"],
    "Tshirt": ["/Game/T-Shirt/WI_T-Shirt", JEANS, SNEAKERS],
    "Training": [_O + "SleevelessShirt/WI_SleevelessShirt", _O + "BaseSweatpants/WI_OA_BaseSweatpants", _O + "CasualSneakers/WI_OA_CasualSneakers"],
    "Oranje": [SHIRT, CARGO, BOOTS],
    "Donker": [SHIRT, JEANS, SNEAKERS],
}

DARK, GREY, NAVY = (0.012, 0.012, 0.014, 1), (0.05, 0.05, 0.055, 1), (0.02, 0.03, 0.07, 1)
# Colours set on the outfits' own material instances (the MetaHuman per-item colour parameters are not reachable from
# Python in 5.8: get_instance_parameters returned nothing). Shared by everyone wearing that item, which is fine here.
TECH = "/Game/Outfits/techwearOutfit/techwearOutfit/Materials/"
MATS = {
    **{TECH + m: dict(C_color=DARK, diffuse_color_1=DARK, diffuse_color_2=GREY, B_diffuse_color_1=DARK,
                      PrintGraphicColorA=GREY, PrintGraphicColorB=DARK)
       for m in ("M_techwear_bodyShapeG_MH_Jacket", "M_techwear_bodyShapeH_MH_Jacket", "M_Tecwear_MH_Pants", "M_Tecwear_MH_Shoes")},
    "/Game/T-Shirt/T-Shirt/Materials/MI_T-Shirt": dict(TShirt_Color=NAVY),
    # undercover: plain navy work shirt, dark grey work trousers, dark shoes
    "/Game/MetaOutfits/Casual_M_Outfit/Casual_M_Outfit/Materials/MI_M_Casual_Shirt": dict(AlbedoTint=NAVY),
    "/Game/MetaOutfits/Casual_M_Outfit/Casual_M_Outfit/Materials/MI_M_Casual_Pant": dict(AlbedoTint=GREY),
    "/Game/MetaOutfits/Casual_M_Outfit/Casual_M_Outfit/Materials/MI_Casual_Slippers_Brown": dict(AlbedoTint=DARK),
}
# undercover: a made-up cleaning company on the shirt (tools/people/make_logo.py), never a real brand
LOGO = dict(mic="/Game/T-Shirt/T-Shirt/Materials/MI_T-Shirt", param="Chest_Logo_Texture",
            png="assets/people/logo_schoonmaak.png")
PRESETS = "/MetaHumanCharacter/Optional/Presets/"
# a commandlet does not scan plugin content by itself: without this the presets "do not exist"
unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/MetaHumanCharacter/Optional", "/Game"], True)

# Without the launcher's "MetaHuman Creator Core Data" the skin step hits an engine assert (crash, no message).
_opt = unreal.Paths.convert_relative_path_to_full(unreal.Paths.engine_plugins_dir()) + "MetaHuman/MetaHumanCharacter/Content/Optional"
if not unreal.Paths.directory_exists(_opt):
    raise SystemExit(f"[mensen] {_opt} missing: install 'MetaHuman Creator Core Data' (Epic Launcher > UE 5.8 > Options)")

mhs = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
report = {}


def step(rep, name, fn):
    try:
        rep[name] = fn() or "ok"
    except Exception as e:  # keep going: one failed (cloud) step must not hide the others
        rep[name] = f"FAILED: {e}"
    unreal.log(f"[mensen] {name}: {rep[name]}")


def make(p):
    rep = report.setdefault(p["naam"], {})
    path = f"/Game/Mensen/{p['naam']}"
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.duplicate_asset(p.get("base") or PRESETS + p["preset"], path)
    ch = unreal.load_asset(path)
    assert ch, "create failed"
    if p.get("outfit"):
        def outfit():
            coll = ch.internal_collection
            inst = coll.default_instance
            items = p["outfit"] if isinstance(p["outfit"], list) else [p["outfit"]]
            for i, path_ in enumerate(items):
                wi = unreal.load_asset(path_)
                assert wi, f"missing wardrobe item {path_} (tools/people/install_outfits.py)"
                keys = coll.get_item_keys_for_wardrobe_item(wi)
                key = keys[0] if keys else coll.try_add_item_from_wardrobe_item("Outfits", wi)
                if i == 0:  # replaces whatever was selected (the preset's white DefaultGarment poked through otherwise)
                    inst.set_single_slot_selection("Outfits", key)
                else:       # the other pieces of a set are worn together with the first
                    inst.try_add_slot_selection(unreal.MetaHumanPipelineSlotSelection(slot_name="Outfits", selected_item=key))
            return f"ok, {len(items)} item(s)"
        step(rep, "outfit", outfit)
    if not mhs.try_add_object_to_edit(ch):
        raise RuntimeError("cannot edit " + path)
    try:
        def body():
            cons = {str(c.name).lower().replace(" ", "_"): c for c in mhs.get_body_constraints(ch)}
            rep["body_constraints"] = sorted(cons)
            cons["height"].is_active = True
            cons["height"].target_measurement = p["height"]
            mhs.set_body_constraints(ch, list(cons.values()))
            mhs.commit_body_state(ch)
        if not p.get("base"):  # a copy has the body already (half a minute per outfit, 31-12)
            step(rep, "body", body)

        def textures():
            r = unreal.MetaHumanCharacterTextureRequestParams()
            r.blocking, r.report_progress = True, False
            mhs.request_texture_sources(ch, r)
        if not p.get("base"):  # a copy of a rigged person keeps its rig and textures
            step(rep, "cloud_textures", textures)

        def rig():
            r = unreal.MetaHumanCharacterAutoRiggingRequestParams()
            r.blocking, r.report_progress = True, False
            # full face rig (joints + blend shapes); the example's name for it differs per version, so look it up
            r.rig_type = next(getattr(unreal.MetaHumanRigType, n) for n in dir(unreal.MetaHumanRigType) if "BLEND" in n)
            mhs.request_auto_rigging(ch, r)
        if not p.get("base"):
            step(rep, "cloud_rig", rig)

        def build():
            b = unreal.MetaHumanCharacterEditorBuildParameters()
            b.pipeline_type = unreal.MetaHumanDefaultPipelineType.OPTIMIZED
            b.pipeline_quality = unreal.MetaHumanQualityLevel.HIGH
            b.absolute_build_path = "/Game/MetaHumans"
            b.common_folder_path = "/Game/MetaHumans/Common"
            b.enable_wardrobe_item_validation = False
            mhs.build_meta_human(character=ch, params=b)
        if p.get("rig_only"):
            return unreal.EditorAssetLibrary.save_loaded_asset(ch)
        step(rep, "build", build)
        if rep["build"] != "ok":  # first build of a project also writes /Game/MetaHumans/Common and can fail on it once
            step(rep, "build_retry", build)
    finally:
        if mhs.is_object_added_for_editing(ch):
            mhs.remove_object_to_edit(ch)
    unreal.EditorAssetLibrary.save_loaded_asset(ch)


def colours():
    mel = unreal.MaterialEditingLibrary
    for path, params in MATS.items():
        mic = unreal.load_asset(path)
        for name, rgba in params.items():
            mel.set_material_instance_vector_parameter_value(mic, name, unreal.LinearColor(*rgba))
        unreal.EditorAssetLibrary.save_loaded_asset(mic)
    root = pathlib.Path(__file__).resolve().parents[2]
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.automated, t.save, t.replace_existing = str(root / LOGO["png"]), "/Game/Lab", True, True, True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = unreal.load_asset("/Game/Lab/" + pathlib.Path(LOGO["png"]).stem)
    mic = unreal.load_asset(LOGO["mic"])
    mel.set_material_instance_texture_parameter_value(mic, LOGO["param"], tex)
    unreal.EditorAssetLibrary.save_loaded_asset(mic)


WEAR = {**SETS, **SHOP}
# init_unreal.py keeps the names in sys.lab_argv, the editor empties sys.argv; without names everybody was made again (29-11, 31-12)
only = getattr(sys, "lab_argv", sys.argv)[1:]
assert only, "make_people <naam> [<naam>_<Set> ...], or make_people all"
only = [] if only == ["all"] else only
for naam, _, key in (n.partition("_") for n in only):
    if key in WEAR and f"{naam}_{key}" not in {p["naam"] for p in PEOPLE}:
        height = next(p["height"] for p in PEOPLE if p["naam"] == naam)
        PEOPLE.append(dict(naam=f"{naam}_{key}", base=f"/Game/Mensen/{naam}", height=height, outfit=WEAR[key]))
if not only:  # the shared materials keep the colours they have when only some people are built
    step(report.setdefault("_sets", {}), "colours", colours)
for person in [p for p in PEOPLE if not only or p["naam"] in only]:
    try:
        make(person)
    except Exception as e:
        report.setdefault(person["naam"], {})["error"] = str(e)
        unreal.log_error(f"[mensen] {person['naam']}: {e}")
    try:  # save_directory raised on an Epic Common asset (ARKit mapping skeleton warning) and stopped the task: save softly
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    except Exception as e:
        unreal.log_warning(f"[mensen] save: {e}")
    unreal.SystemLibrary.collect_garbage()  # unsaved: seven outfits took 44 GB and the PC stood still (31-12)
out = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "mensen_report.json"
with open(out, "w") as f:
    json.dump(report, f, indent=1)
unreal.log(f"[mensen] report -> {out}")
if __name__ != "__main__":  # imported by init_unreal.py as a GUI task (a commandlet runs it as __main__)
    unreal.SystemLibrary.quit_editor()  # GUI task (init_unreal.py): done
