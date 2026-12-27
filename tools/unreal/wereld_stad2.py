"""Stad v2 step 6: swap one district of /Game/Maps/Wereld from the v1 city tiles to the stadsplan v2 tiles, wijk voor
wijk (Rafi 03-12). The tile keys per district come from assets/street/stad2/districts.json (tools/city/city_scene2.py);
both versions use the same 100 m tile grid in the same city frame, so a v2 tile replaces the v1 tile with its key.

Before (PC): python tools/city/city_scene2.py; python tools/district/build_all.py --name stad2 --jobs 6 --only <keys>;
             set LAB_TILES=stad2 and run build_district.py headless (imports into /Game/Stad2Tegels);
             the moved own buildings re-exported on their v2 plot and imported (import_basis.py, LAB_BUILDING=<name>)
Then:  set LAB_DISTRICT=binnenstad
       python tools/unreal/run_ue.py wereld_stad2 "Wereld stad v2" "binnenstad" --timeout 2400 "--args=-ExecutePythonScript=D:/RG_x/tools/unreal/wereld_stad2.py"
Removes the v1 actors of those tiles (Stad_<k>, Stad_<k>_drijf, Stad_<k>_boom<i>) and a previous v2 run's (tag
lab_stad2), places the v2 tile, its floating layer (no collision), its props mesh and its trees, and re-places the own
buildings that moved in plan v2. Saves; the Wijk, Wijk_Stream, StadGrijs and Stad_Sub maps are not touched.
"""
import json
import os
import pathlib
import re
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_grey_city as bgc  # noqa: E402
import build_level as bl  # noqa: E402
import build_world_city as bwc  # noqa: E402

MAP, TAG, G = bwc.MAP, "lab_stad2", "/Game/Stad2Tegels"
GROUP = os.environ.get("LAB_DISTRICT", "binnenstad")
# own buildings whose plot moved in plan v2, per district: (own models of build_world_city.OWN, real buildings)
MOVED = dict(binnenstad=(("kerk", "parkeergarage"), ("politie",)), tuinstad=(("tank_stad",), ()),
             nieuwbouw=((), ()), haven=(("jachthaven",), ()), bedrijven=(("autosloop", "tank_snelweg"), ()))
V1 = json.loads((ROOT / "assets" / "city" / "stadsplan.json").read_text(encoding="utf-8"))
PLOT_ID = dict(politie="politie_hoofd")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def mark(a, label, collide=True):
    a.set_actor_label(label)
    a.tags = list(a.tags) + [TAG]
    a.set_editor_property("is_spatially_loaded", True)
    if not collide:
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return a


def reed_lods(sm):
    """Reeds (~1.5 M triangles a lake tile, no Nanite): classic LODs. Here and not in build_district: the
    StaticMeshEditorSubsystem that builds them does not exist in the headless commandlet (04-12)."""
    if sm.get_num_lods() >= 3:
        return
    R = getattr(unreal, "StaticMeshReductionSettings", None) or unreal.EditorScriptingMeshReductionSettings
    opts = (getattr(unreal, "StaticMeshReductionOptions", None) or unreal.EditorScriptingMeshReductionOptions)()
    opts.set_editor_property("auto_compute_lod_screen_size", False)
    opts.set_editor_property("reduction_settings", [R(percent_triangles=p_, screen_size=s_)
                                                    for p_, s_ in ((1.0, 1.0), (0.35, 0.25), (0.1, 0.08))])
    if unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem).set_lods(sm, opts) < 0:
        raise RuntimeError(f"[ue] LODs failed for {sm.get_name()}")
    unreal.EditorAssetLibrary.save_loaded_asset(sm)


def old_plot(name):
    """The building's v1 plot (cm, UE frame: y flipped), grown by 8 m: props and trees in it belong to the old spot."""
    poly = next(b["poly"] for b in V1["buildings"] if b["id"] == PLOT_ID.get(name, name))
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return (min(xs) - 8) * 100, (max(xs) + 8) * 100, -(max(ys) + 8) * 100, -(min(ys) - 8) * 100


def inside(a, box):
    loc = a.get_actor_location()
    return box[0] <= loc.x <= box[1] and box[2] <= loc.y <= box[3]


RAND = dict(nieuwbouw="w")      # district -> rand_items.py sides


def main():
    groups = json.loads((ROOT / "assets" / "street" / "stad2" / "districts.json").read_text(encoding="utf-8"))
    # the district's edge models (tools/city/rand_items.py: a pseudo tile tile_rand_<side>, in the polder)
    keys = groups[GROUP] + [f"rand_{side}" for side in RAND.get(GROUP, "")
                            if (ROOT / "unreal" / "export" / "stad2" / f"tile_rand_{side}.json").exists()]
    if os.environ.get("LAB_KEYS"):      # test tiles first (Rafi 03-12): only these keys, own buildings stay put
        every = {k for g in groups.values() for k in g} | {"museumplein"}     # test tiles of several districts in one run (09-12)
        keys = [k for k in os.environ["LAB_KEYS"].split(",") if k in every]
    exp = ROOT / "unreal" / "export" / "stad2"
    assert bwc.les.load_level(MAP), f"cannot load {MAP}"
    bwc.load_all()
    own, real = ((), ()) if os.environ.get("LAB_KEYS") else MOVED.get(GROUP, ((), ()))   # ring: no own buildings
    alt = "|".join(re.escape(k) for k in keys)
    pat = re.compile(r"^Stad_(" + alt + r")(_drijf|_boom\d+)?$|^Stad2_(" + alt + r")(_props|_float|_riet|_dun|_winkel|_waar|_etalage|_boom\d+)?$")
    boxes = [old_plot(n) for n in own + real]
    gone = 0
    for a in eas.get_all_level_actors():
        lab = a.get_actor_label()
        kill = bool(pat.match(lab))
        kill |= lab in [n.capitalize() for n in own + real] or lab in [f"{n.capitalize()}_glas" for n in real]
        kill |= any(lab.startswith(f"{n}_boom") for n in own)
        kill |= "politie" in real and (lab.startswith(("Politie_auto_", "Politie_zwaailicht_", "politie_exposure_")))
        kill |= lab.startswith(("Prop_", "Props_")) and any(inside(a, b) for b in boxes)
        if kill:
            eas.destroy_actor(a)
            gone += 1
    n_t = n_p = n_f = n_tree = n_any = 0
    missing = []
    for k in keys:
        f = exp / f"tile_{k}.json"
        if not f.exists():
            missing.append(k)
            continue
        t = json.loads(f.read_text(encoding="utf-8"))
        got = False
        for suf, collide in (("", True), ("_props", True), ("_float", False), ("_riet", False), ("_dun", True), ("_winkel", True), ("_waar", True), ("_etalage", False)):
            if suf and (exp / f"tile_{k}.fbx").exists() and not (exp / f"tile_{k}{suf}.fbx").exists():
                continue        # left over from an older build of this tile (26-12: the closed hall's fence and bikes stood in the new supermarket)
            sm = unreal.load_asset(f"{G}/Meshes/SM_tile_{k}{suf}")
            if sm and suf == "_riet":
                reed_lods(sm)
            if sm:
                a = mark(eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), f"Stad2_{k}{suf}", collide)
                if not suf:     # 12-12: polder_pcg.py grows the lawn blades only on lab_polder_grond actors
                    a.tags = list(a.tags) + ["lab_polder_grond"]
                n_t += suf == ""
                n_p += suf == "_props"
                n_f += suf == "_float"
                got = True
        n_any += got     # 11-12: water-only harbour tiles have only a _float layer, no main mesh
        if t.get("props"):       # museumplein: the statue (a museum prop that is already in the project)
            for a in eas.get_all_level_actors():
                if f"lab_props_{k}" in [str(x) for x in a.tags]:
                    eas.destroy_actor(a)
            bgc.museum_extras(eas, dict(props=t["props"]), tag=f"lab_props_{k}", far=True)
        for i, tr in enumerate(t["trees"]):
            tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
            if tm:
                mark(eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"])), f"Stad2_{k}_boom{i}")
                n_tree += 1
    for name in own:                         # own models on their v2 plot (re-exported: the mesh is in the city frame)
        sm = unreal.load_asset(f"/Game/Stad/Meshes/SM_{name}")
        if not sm:
            missing.append(name)
            continue
        mark(eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), name.capitalize())
        data_f = ROOT / "unreal" / "export" / name / f"{name}.json"
        data = json.loads(data_f.read_text(encoding="utf-8")) if data_f.exists() else {}
        if data.get("props"):
            bgc.museum_extras(eas, dict(props=data["props"]), tag=TAG, far=True)
        for i, tr in enumerate(data.get("trees", [])):
            tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
            if tm:
                mark(eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"])), f"{name}_boom{i}")
    for name in real:
        bgc.place_real(eas, name)
    assert n_any >= 0.9 * len(keys), f"only {n_any} of {len(keys)} v2 tiles placed (missing {missing[:10]}): build/import first"
    # 09-12: the 100 m water planes over dry land in this district off (a teleport landed the player on them, swimming
    # until the tiles streamed in); tools/city/dry_water.py lists them
    dry_f = ROOT / "assets" / "street" / "stad2" / "dry_water.json"
    dry = {tuple(c) for c in json.loads(dry_f.read_text(encoding="utf-8")).get(GROUP, [])} if dry_f.exists() else set()
    n_dry = 0
    for a in eas.get_all_level_actors() if dry else []:
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        if not c or not c.static_mesh or c.static_mesh.get_name() != "Plane":
            continue
        loc = a.get_actor_location()
        if (round(loc.x / 100), round(-loc.y / 100)) in dry:
            a.set_actor_hidden_in_game(True)
            a.set_actor_enable_collision(False)
            a.tags = [t for t in a.tags if str(t) != "lab_water"]
            n_dry += 1
    unreal.log_warning(f"[ue] Wereld {GROUP}: {n_dry} dry water planes off")
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] Wereld {GROUP}: removed {gone} v1 actors, placed {n_t} v2 tiles, {n_p} props meshes, "
                       f"{n_f} floating layers, {n_tree} trees, moved {list(own + real)}; missing {missing}; saved")


main()
unreal.SystemLibrary.quit_editor()
