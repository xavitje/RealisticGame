"""Stad stap 3 in de Wereld: the real city tiles (tools/city/city_scene.py -> tools/district/build_tile.py --name stad)
replace the grey city layers in /Game/Maps/Wereld; the water gets the swimming contract (tag lab_water, no pawn collision,
blocks Visibility and Camera); the leaves/debris floating on the water (tile_<k>_float) stand in the map without collision.

Before (headless, imports the tile meshes into /Game/StadTegels):
  set LAB_TILES=stad && UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=D:/RealisticGame/tools/unreal/build_district.py -unattended
Then (editor, synchronous under -ExecutePythonScript):
  python tools/unreal/run_ue.py wereld_stad "Wereld stad" "tegels" --timeout 2400 --args "-ExecutePythonScript=D:/RealisticGame/tools/unreal/build_world_city.py"
A rerun first removes what the previous run placed (tag lab_stadtegel), so it can be repeated. Key buildings (Basis,
Politie, Museum) stay; the grey key boxes (Grijs_sleutel) go, the eight own models in OWN are placed when imported.
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

os.environ["LAB_CITY_LIB"] = "1"        # build_grey_city as a library (its museum_extras places downloaded props)
import build_grey_city as bgc  # noqa: E402

MAP, TAG = "/Game/Maps/Wereld", "lab_stadtegel"
STAD = ROOT / "unreal" / "export" / "stad"
WIJK = ROOT / "unreal" / "export" / "grachtengordel_oost"
GREY_GONE = ("Grijs_blokken", "Grijs_grond", "Grijs_wegen", "Grijs_open", "Grijs_sleutel")   # what the tiles replace
# key buildings with their own model (tools/buildings/<name>.py --export, then import_basis.py with LAB_BUILDING=<name>);
# the generator-made ones (shops, hotel, school, ...) are in the tiles since stap 4a
OWN = ("kerk", "parkeergarage", "tank_stad", "tank_snelweg", "autosloop", "theehuis", "veerpont", "jachthaven",
       "rand")                 # rand: the polder round the city (tools/city/rand.py), with its own tree rows
eal = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def load_all():
    wpl = unreal.WorldPartitionBlueprintLibrary
    wpl.load_actors([d.guid for d in wpl.get_actor_descs()])      # only loaded actors can be found (lesson 58)


def mark(a, label, collide=True):
    a.set_actor_label(label)
    a.tags = list(a.tags) + [TAG]
    a.set_editor_property("is_spatially_loaded", True)
    if not collide:
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return a


def swim(a):
    """The swimming contract with M1: tag lab_water, no pawn collision, blocks Visibility and Camera."""
    if "lab_water" not in [str(x) for x in a.tags]:
        a.tags = list(a.tags) + ["lab_water"]
    c = a.static_mesh_component
    c.set_collision_enabled(unreal.CollisionEnabled.QUERY_ONLY)
    c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_VISIBILITY, unreal.CollisionResponseType.ECR_BLOCK)
    c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_BLOCK)


def main():
    assert les.load_level(MAP), f"cannot load {MAP}"
    load_all()
    actors = eas.get_all_level_actors()
    old = [a for a in actors if a.actor_has_tag(TAG) or a.get_actor_label() in GREY_GONE]
    for a in old:
        eas.destroy_actor(a)
    n_t = n_f = n_tree = 0
    for p in sorted(STAD.glob("tile_*.json")):
        t = json.loads(p.read_text(encoding="utf-8"))
        k = t["tile"]
        sm = unreal.load_asset(f"/Game/StadTegels/Meshes/SM_tile_{k}")
        if sm:
            mark(eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), f"Stad_{k}")
            n_t += 1
        elif t.get("buildings") or t.get("trees"):
            unreal.log_warning(f"[ue] stad tile {k} not imported")   # 23 water-only tiles have only a _float mesh
        fl = unreal.load_asset(f"/Game/StadTegels/Meshes/SM_tile_{k}_float")
        if fl:
            mark(eas.spawn_actor_from_object(fl, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), f"Stad_{k}_drijf", False)
            n_f += 1
        for i, tr in enumerate(t["trees"]):
            tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
            if tm:
                mark(eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"])), f"Stad_{k}_boom{i}")
                n_tree += 1
    # the Wijk's own floating leaves (after its tiles were rebuilt with the _float split)
    for p in sorted(WIJK.glob("tile_*_float.fbx")):
        fl = unreal.load_asset(f"/Game/Wijk/Meshes/SM_{p.stem}")
        if fl:
            mark(eas.spawn_actor_from_object(fl, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), f"Wijk_{p.stem[5:]}", False)
            n_f += 1
    n_own, missing = 0, []
    for name in OWN:
        sm = unreal.load_asset(f"/Game/Stad/Meshes/SM_{name}")
        if not sm:
            missing.append(name)
            continue
        mark(eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), name.capitalize())
        n_own += 1
        wm = unreal.load_asset(f"/Game/Stad/Meshes/SM_{name}_water")    # rand: the polder ditches
        if wm:
            swim(mark(eas.spawn_actor_from_object(wm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), f"{name}_sloot"))
        info = ROOT / "unreal" / "export" / name / f"{name}.json"
        data = json.loads(info.read_text(encoding="utf-8")) if info.exists() else {}
        if data.get("props"):        # downloaded models (pumps, boats, wrecks): same placement as the museum props
            bgc.museum_extras(eas, dict(props=data["props"]), tag=TAG, far=True)
        for i, tr in enumerate(data.get("trees", [])):
            tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
            if tm:
                mark(eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"])), f"{name}_boom{i}")
                n_tree += 1
    if missing:
        unreal.log_warning(f"[ue] own models not imported yet (their plot stays empty): {missing}")
    # water: the 100 m planes under the whole map (Wijk + city), the swimming contract with M1
    n_w = 0
    for a in eas.get_all_level_actors():
        if not isinstance(a, unreal.StaticMeshActor):
            continue
        c = a.static_mesh_component
        m = c.get_material(0)
        if c.static_mesh and c.static_mesh.get_name() == "Plane" and m and m.get_name() == "M_Water":
            swim(a)
            n_w += 1
    assert n_t >= 300, f"only {n_t} city tiles placed: import /Game/StadTegels first (LAB_TILES=stad build_district.py)"
    assert n_w >= 100, f"only {n_w} water planes found"
    labels = [a.get_actor_label() for a in eas.get_all_level_actors()]
    for key in ("Basis", "Politie", "Museum"):
        if key not in labels:
            unreal.log_warning(f"[ue] {key} is NOT in {MAP}")
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] {MAP}: removed {len(old)}, placed {n_t} city tiles, {n_f} floating layers, {n_tree} trees; "
                       f"{n_w} water planes tagged lab_water, {n_own} own key buildings; saved")


if not os.environ.get("LAB_WORLD_LIB"):     # wereld_props.py imports this file as a library
    main()
    unreal.SystemLibrary.quit_editor()
