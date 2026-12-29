"""Re-place ONE own building in /Game/Maps/Wereld without touching its district (wereld_stad2.py re-places whole
districts): its mesh, downloaded props, lamps (point lights) and exposure rooms from unreal/export/<name>/<name>.json.

Before (PC): tools/buildings/<name>.py --export; LAB_BUILDING=<name> import_basis.py (mesh + props into /Game/Stad).
Then:  set LAB_OWN=parkeergarage
       python tools/unreal/run_ue.py wereld_own "Wereld eigen gebouw" "parkeergarage" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_own.py"
Removes the old actor (label <Name>), its <Name>_* / <name>_exposure_* actors and everything a previous run of this script placed (tag lab_own_<name>). Saves.
Never run while another thread saves the Wereld.
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
os.environ["LAB_CITY_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_grey_city as bgc  # noqa: E402
import build_world_city as bwc  # noqa: E402
os.environ["LAB_LIGHT_LIB"] = "1"
import wereld_straatlicht as straatlicht  # noqa: E402
del os.environ["LAB_LIGHT_LIB"]

NAMES = os.environ.get("LAB_OWN", "parkeergarage").split(",")      # one or more buildings: the world loads once
NAME, TAG = NAMES[0], f"lab_own_{NAMES[0]}"
REMOVE = [k for k in os.environ.get("LAB_REMOVE", "").split(",") if k]     # labels of other actors that must go
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def shop(w, props, yaw, nr=""):
    """The game's side of a shop (ALabShop, LabShop.h): "winkel" of the building's json plus the shelves with food on them.
    A second checkout is a shop of its own without shelves (ALabShop::SameShop: same middle)."""
    for i, t in enumerate(w.get("meer_kassas", [])):
        shop({**w, **t, "meer_kassas": [], "eten": []}, [], yaw, f"_kassa{i + 2}")
    a = eas.spawn_actor_from_class(unreal.LabShop, bwc.bl.ue(w["midden"]) - unreal.Vector(0, 0, 100), unreal.Rotator(0, 0, -yaw))
    # city y north is Unreal -Y: the building's front (local -y) is the actor's +Y, so turn it: ALabShop's front is its -Y
    a.set_actor_rotation(unreal.Rotator(0, 0, 180.0 - yaw), False)
    a.set_actor_label(f"{NAME.capitalize()}_winkel{nr}")
    a.tags = [TAG]
    a.set_editor_property("is_spatially_loaded", False)
    for k, v in dict(size=unreal.Vector2D(w["maat"][0] * 100, w["maat"][1] * 100), name_en=w["naam"][0], name_nl=w["naam"][1], body=w["lichaam"],
                     clerk_at=bwc.bl.ue(w["kassier"]), customer_at=bwc.bl.ue(w["klant"]), door_at=bwc.bl.ue(w["deur"]), till_at=bwc.bl.ue(w["kassa"])).items():
        a.set_editor_property(k, v)
    food = [p for p in props if p["name"].startswith("vak_")]
    menu = w.get("eten", [])                                  # dishes at the counter: [point, FLabFood name]
    a.set_editor_property("shelf_at", [bwc.bl.ue(p["pos"]) + unreal.Vector(0, 0, 10) for p in food] + [bwc.bl.ue(q) for q, _ in menu])
    a.set_editor_property("shelf_food", [p["name"][4:] for p in food] + [n for _, n in menu])
    a.set_editor_property("service", w.get("dienst", ""))


def main():
    info = json.loads((ROOT / "unreal" / "export" / NAME / f"{NAME}.json").read_text(encoding="utf-8"))
    mesh = info.get("mesh", NAME)                  # a second shop with the same mesh (tools/buildings/winkel_kopie.py)
    x, y, z, yaw = info.get("mesh_at", (0.0, 0.0, 0.0, 0.0))
    spot = bwc.bl.ue((x, y, z)), unreal.Rotator(0, 0, -yaw)
    sm = unreal.load_asset(f"/Game/Stad/Meshes/SM_{mesh}")
    assert sm, f"/Game/Stad/Meshes/SM_{mesh} not imported (import_basis.py with LAB_BUILDING={mesh})"
    gone = 0
    for a in eas.get_all_level_actors():
        lab = a.get_actor_label()
        # also the building's doors, lamps, props and exposure volumes from an earlier district build (tag lab_stad,
        # labels <Name>_* / <name>_exposure_*; 13-12: 7 doors + 188 actors + 2 volumes of the museum)
        if any(str(t).startswith("lab_own_") and str(t) != TAG for t in a.tags):
            continue                               # another own building's (Supermarkt_* is not Supermarkt_nb_*)
        if lab == NAME.capitalize() or lab.startswith(NAME.capitalize() + "_") or lab.startswith(NAME + "_exposure") \
                or a.actor_has_tag(TAG) or lab in REMOVE:
            eas.destroy_actor(a)
            gone += 1
    a = bwc.mark(eas.spawn_actor_from_object(sm, *spot), NAME.capitalize())
    a.tags = list(a.tags) + [TAG]
    glass = unreal.load_asset(f"/Game/Stad/Meshes/SM_{mesh}_glas") if f"{mesh}_glas" in info.get("triangles", {}) else None
    if glass:
        g = bwc.mark(eas.spawn_actor_from_object(glass, *spot), f"{NAME.capitalize()}_glas")
        g.tags = list(g.tags) + [TAG]
    bgc.museum_extras(eas, info, tag=TAG, far=True)            # props + lamps
    if NAME.startswith("brug_") and info.get("lamps"):          # the lantern glass glows at night like the street lamps' (28-12)
        g = eas.spawn_actor_from_class(unreal.StaticMeshActor, bwc.bl.ue(info["lamps"][0]))
        g.set_actor_label(f"{NAME.capitalize()}_gloed")
        g.tags = [TAG]
        g.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        h = straatlicht.add(g, unreal.HierarchicalInstancedStaticMeshComponent)
        h.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cylinder"))
        h.set_material(0, straatlicht.glow_material())
        h.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        h.set_editor_property("cast_shadow", False)
        h.add_instances([unreal.Transform(bwc.bl.ue(q), unreal.Rotator(0, 0, 0), unreal.Vector(0.41, 0.41, 0.3)) for q in info["lamps"]], False, True)
    for k, r in enumerate(info.get("exposure_rooms", [])):
        v = bgc.room_exposure(eas, NAME, info["yaw_deg"], r, priority=1.0 + k)
        v.tags = list(v.tags) + [TAG]
        v.set_editor_property("is_spatially_loaded", True)
    if "winkel" in info:
        shop(info["winkel"], info.get("props", []), info["yaw_deg"])
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] Wereld {NAME}: removed {gone}, placed mesh, {len(info.get('props', []))} props, "
                       f"{len(info.get('lamps', []))} lamps, {len(info.get('exposure_rooms', []))} exposure rooms; saved")


assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
for NAME in NAMES:
    TAG = f"lab_own_{NAME}"
    main()
unreal.SystemLibrary.quit_editor()
