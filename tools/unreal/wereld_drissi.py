"""Rafi's nine Drissi Works cars parked in the Wereld, as extras: at the places of assets/life/drissi_plekken.json
(empty bays, looked at from above in the game: tools/unreal/drissi_rit.py kies). Body, windows and wheels are StaticMeshActors, the last five attached to the body (ALabCar::Take
makes the real car of it when somebody gets in). Run again = the old nine go first.

  python tools/unreal/run_ue.py drissi_stad "Drissi Works" "parkeren" --cmd tools/unreal/wereld_drissi.py
LAB_SAVE=1 places and saves (without: only the check that no other car stands there)."""
import json
import math
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLACES = json.loads((ROOT / "assets/life/drissi_plekken.json").read_text())      # car: x, y, z in cm, yaw, way out
TAG = "drissi"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def place(car, p):
    d = f"/Game/Life/CarsLean/dw_{car}/SM_dw_{car}_"
    info = json.loads((ROOT / "assets" / "life" / "cars" / f"dw_{car}" / "car.json").read_text())
    h, r = 100 * info["half_track"], 100 * info["wheel_radius"]
    parts = [("body", (0, 0, 0)), ("glass", (0, 0, 0))] + [(w, (100 * x, y, r)) for x in info["hubs"] for w, y in (("wheel_l", -h), ("wheel_r", h))]
    top, made = None, []
    for i, (part, at) in enumerate(parts):
        sm = unreal.load_asset(d + part)
        assert sm, d + part
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*p[:3]), unreal.Rotator(0, 0, p[3]))
        a.static_mesh_component.set_static_mesh(sm)
        a.tags = [TAG]
        made.append(a)
        a.set_actor_label(f"Drissi_{car}_{part}_{i}")
        a.set_folder_path("Leven/Drissi")
        if top:
            c = a.static_mesh_component
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            c.set_editor_property("cast_shadow", part != "glass")
            a.attach_to_actor(top, "", *[unreal.AttachmentRule.KEEP_RELATIVE] * 3, False)
            a.set_actor_relative_location(unreal.Vector(*at), False, False)
            a.set_actor_relative_rotation(unreal.Rotator(0, 0, 0), False, False)
        else:
            top = a
            a.static_mesh_component.set_collision_profile_name("BlockAll")
    return made


assert les.load_level("/Game/Maps/Wereld")
wpl = unreal.WorldPartitionBlueprintLibrary
wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
cars, touched = 0, []
for a in eas.get_all_level_actors():
    tags = [str(t) for t in a.tags]
    if TAG in tags:
        if os.environ.get("LAB_SAVE"):
            touched.append(a.get_package())
            eas.destroy_actor(a)
        continue
    if "leven" in tags and isinstance(a, unreal.StaticMeshActor):
        q = a.get_actor_location()
        cars += 1
        for car, p in PLACES.items():
            assert math.hypot(q.x - p[0], q.y - p[1]) > 230, f"{car}: {a.get_actor_label()} stands there"
unreal.log_warning(f"[drissi] {cars} other cars, {len(PLACES)} places free of them")
if os.environ.get("LAB_SAVE"):
    touched += [a.get_package() for car, p in PLACES.items() for a in place(car, p)]
    names = {q.get_name() for q in touched}      # one file per actor: only ours, whatever loading the map may have touched
    assert len(names) == len(touched) and all("__ExternalActors__" in n for n in names), sorted(names)[:5]
    assert unreal.EditorLoadingAndSavingUtils.save_packages(touched, False)
    unreal.log_warning(f"[drissi] {len(PLACES)} cars parked, {len(names)} files")
unreal.log_warning("[drissi] done")
