"""Place the museum heist actors in /Game/Maps/Wereld from tools/buildings/museum_heist.py: step 1 the night guards,
step 2 the security cameras (museum.json "cctv", LAB_MUSEUM_JSON or unreal/export/museum/museum.json of this
checkout, else D:/RealisticGame's) and the recorder desk.
Removes what a previous run placed (tag lab_heist) and saves. Never run while another thread saves the Wereld.

  python tools/unreal/run_ue.py wereld_heist "Wereld kraak" "bewakers" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_heist.py"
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
sys.path.insert(0, str(ROOT / "tools" / "buildings"))
import build_world_city as bwc  # noqa: E402
import museum_heist  # noqa: E402

TAG = "lab_heist"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def ue(p):
    return unreal.Vector(p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)     # city (x east, y north) -> Unreal cm


def heler():
    """Step 4c: the fence's table is the coffee table in the base's living room: tag lab_heler (LabPlayerComponent sells
    the bag there). Run this script again after the base is placed anew (wereld_own.py): that makes new actors."""
    bj = ROOT / "unreal" / "export" / "basis" / "basis.json"
    bj = bj if bj.exists() else pathlib.Path("D:/RealisticGame/unreal/export/basis/basis.json")
    at = [ue(p["pos"]) for p in json.loads(bj.read_text(encoding="utf-8"))["props"] if p["name"] == "modern_coffee_table_01"]
    assert len(at) == 1, f"basis.json: {len(at)} coffee tables"
    near = [(a.get_actor_location().distance(at[0]), a) for a in eas.get_all_level_actors()
            if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
            and "modern_coffee_table_01" in a.static_mesh_component.static_mesh.get_path_name()]
    d, a = min(near, key=lambda x: x[0], default=(1e9, None))
    assert d < 100.0, f"no coffee table in the base (nearest {d:.0f} cm of {len(near)})"
    if not a.actor_has_tag("lab_heler"):
        a.modify()                                       # 15-12: without this the actor is not dirty and nothing is saved
        a.set_editor_property("tags", list(a.tags) + ["lab_heler"])
    unreal.log_warning(f"[ue] heler: {a.get_actor_label()} at {a.get_actor_location()} tagged ({d:.0f} cm off the plan)")


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    heler()
    if os.environ.get("LAB_HEIST_ONLY") == "heler":          # only the tag, guards/cameras/loot stay as they are
        ext = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "__ExternalActors__/Maps/Wereld"
        # only the table: the ocean rebuilds itself on load and would be saved along (15-12)
        dirty = [p for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages() if b"modern_coffee_table_01" in (ext / (p.get_name().split("/Maps/Wereld/")[-1] + ".uasset")).read_bytes()]
        unreal.EditorLoadingAndSavingUtils.save_packages(dirty, False)
        on_disk = [f for f in ext.rglob("*.uasset") if b"lab_heler" in f.read_bytes()]
        assert len(on_disk) == 1, f"tag on disk in {len(on_disk)} files; saved {[p.get_name() for p in dirty]}"
        unreal.log_warning(f"[ue] Wereld heler: saved, on disk in {on_disk[0].name}")
        return
    gone = 0
    for a in eas.get_all_level_actors():
        if a.actor_has_tag(TAG):
            eas.destroy_actor(a)
            gone += 1
    post_cls = unreal.LabGuardPost        # C++ (LabHeist.h): needs the editor built with it
    rs = museum_heist.routes()
    for r in rs:
        pts = [ue(p) for p in r["points"]]
        a = eas.spawn_actor_from_class(post_cls, pts[0])
        a.set_actor_label(f"Kraak_bewaker_{r['name']}")
        a.set_editor_property("route", pts)
        a.set_editor_property("wait", [float(w) for w in r["wait"]])
        a.set_editor_property("body", f"{r['body']}_Bewaker")      # the uniformed set copy (make_people.py UNIFORM, Rafi 13-12)
        a.set_editor_property("watches_monitors", bool(r["monitors"]))
        a.tags = list(a.tags) + [TAG]
        a.set_editor_property("is_spatially_loaded", False)    # always there: the guard must exist before you walk in
    # step 2: cameras where museum.py hung them (the camera props stay; this is the logic + a red LED)
    cams = []
    for mj in (os.environ.get("LAB_MUSEUM_JSON", ""), ROOT / "unreal" / "export" / "museum" / "museum.json",
               pathlib.Path("D:/RealisticGame/unreal/export/museum/museum.json")):
        if mj and pathlib.Path(mj).exists():
            cams = json.loads(pathlib.Path(mj).read_text(encoding="utf-8")).get("cctv", [])
            break
    for k, c in enumerate(cams):
        a = eas.spawn_actor_from_class(unreal.LabSecurityCamera, ue(c["pos"]))
        a.set_actor_label(f"Kraak_camera_{k}")
        a.set_editor_property("target", ue(c["target"]))
        a.tags = list(a.tags) + [TAG]
        a.set_editor_property("is_spatially_loaded", False)
    a = eas.spawn_actor_from_class(unreal.LabCameraRecorder, ue(museum_heist.recorder()))
    a.set_actor_label("Kraak_recorder")
    a.tags = list(a.tags) + [TAG]
    a.set_editor_property("is_spatially_loaded", False)
    # step 3: the loot (museum.json "loot", museum.py LOOT): ALabLoot with the prop mesh, 1 m model scaled to its height
    loot = json.loads(pathlib.Path(mj).read_text(encoding="utf-8")).get("loot", []) if cams else []
    for k, l in enumerate(loot):
        sms = [unreal.load_asset(x) for x in unreal.EditorAssetLibrary.list_assets(f"/Game/Stad/Props/{l['file']}", recursive=True)]
        sm = next((x for x in sms if isinstance(x, unreal.StaticMesh)), None)
        assert sm, f"/Game/Stad/Props/{l['file']} not imported (museum_props.py --unreal, import_basis.py LAB_BUILDING=museum)"
        a = eas.spawn_actor_from_class(unreal.LabLoot, ue(l["pos"]), unreal.Rotator(l.get("roll", 0.0), 0.0, -l["yaw"]))
        a.set_actor_label(f"Kraak_buit_{l['file']}")
        a.get_editor_property("mesh").set_static_mesh(sm)
        a.set_actor_scale3d(unreal.Vector(l["height"], l["height"], l["height"]))
        if l.get("roll"):            # lying down: museum.py gives the centre, the model's origin is its bottom
            o, _ = a.get_actor_bounds(False)
            a.set_actor_location(a.get_actor_location() + ue(l["pos"]) - o, False, False)
        for prop, v in (("name_en", l["name_en"]), ("name_nl", l["name_nl"]), ("value", int(l["value"])), ("take_time", float(l["take"]))):
            a.set_editor_property(prop, v)
        a.tags = list(a.tags) + [TAG]
        a.set_editor_property("is_spatially_loaded", False)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[ue] Wereld heist: removed {gone}, placed {len(rs)} guard posts, {len(cams)} cameras, 1 recorder, {len(loot)} loot; saved")


main()
unreal.SystemLibrary.quit_editor()
