"""Rafi's nine Drissi Works cars parked in the Wereld, as extras: each in an empty place between two parked cars of one row,
spread over the city. Body, windows and wheels are StaticMeshActors, the last five attached to the body (ALabCar::Take
makes the real car of it when somebody gets in). Run again = the old nine go first.

  python tools/unreal/run_ue.py drissi_stad "Drissi Works" "parkeren" --cmd tools/unreal/wereld_drissi.py
LAB_SAVE=1 saves the map (without: only the list); LAB_NIET=3,8 skips those numbers of the candidate list (a tree or a drive in the way).
Views for shoot_wereld.py (LAB_VIEWS_JSON): Saved/drissi_views.json."""
import json
import math
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
CARS = ["x1", "ottocento", "terra", "rossa", "ala", "orizzonte", "anima", "ritmo", "x1r"]
TAG = "drissi"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def bays(cars):
    """cars: (x, y, z, yaw, half length) in cm. Middles of the gaps between neighbours in a row where one more car fits, with the row's height and direction."""
    out = []
    for i, a in enumerate(cars):
        c, s = math.cos(math.radians(a[3])), math.sin(math.radians(a[3]))
        best = None
        for j, b in enumerate(cars):
            if i == j:
                continue
            dx, dy = b[0] - a[0], b[1] - a[1]
            along, across = dx * c + dy * s, abs(dy * c - dx * s)
            turned = abs((b[3] - a[3] + 90) % 180 - 90)
            if along > 0 and across < 60 and turned < 6 and (best is None or along < best[0]):
                best = (along, b)
        if best and 620 <= best[0] - a[4] - best[1][4] <= 1420 and abs(best[1][2] - a[2]) < 25:
            b = best[1]
            m = (best[0] + a[4] - b[4]) / 2
            p = (a[0] + m * c, a[1] + m * s, (a[2] + b[2]) / 2, a[3])
            if all(math.hypot(p[0] - q[0], p[1] - q[1]) > 270 + q[4] for q in cars) and all(math.hypot(p[0] - q[0], p[1] - q[1]) > 300 for q in out):
                out.append(p)
    return out


def spread(places, n):
    """The n places farthest from each other, starting with the one nearest the middle of all."""
    mx, my = (sum(p[k] for p in places) / len(places) for k in (0, 1))
    got = [min(places, key=lambda p: math.hypot(p[0] - mx, p[1] - my))]
    while len(got) < n:
        got.append(max(places, key=lambda p: min(math.hypot(p[0] - q[0], p[1] - q[1]) for q in got)))
    return got


def check():
    row = [(0, 0, 0, 0, 240), (600, 0, 0, 0, 240), (1900, 5, 0, 180, 240), (2500, 0, 0, 0, 240), (0, 5000, 0, 90, 600), (0, 6600, 0, 90, 240), (0, 9900, 0, 90, 240)]
    assert [tuple(map(round, p)) for p in bays(row)] == [(1250, 0, 0, 0), (0, 5980, 0, 90)], bays(row)
    assert len(set(spread([(0, 0), (1, 0), (100, 0), (0, 100)], 3))) == 3


def place(car, p):
    d = f"/Game/Life/CarsLean/dw_{car}/SM_dw_{car}_"
    info = json.loads((ROOT / "assets" / "life" / "cars" / f"dw_{car}" / "car.json").read_text())
    h, r = 100 * info["half_track"], 100 * info["wheel_radius"]
    parts = [("body", (0, 0, 0)), ("glass", (0, 0, 0))] + [(w, (100 * x, y, r)) for x in info["hubs"] for w, y in (("wheel_l", -h), ("wheel_r", h))]
    top = None
    for i, (part, at) in enumerate(parts):
        sm = unreal.load_asset(d + part)
        assert sm, d + part
        a = eas.spawn_actor_from_object(sm, unreal.Vector(*p[:3]), unreal.Rotator(0, 0, p[3]))
        a.tags = [TAG]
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


check()
assert les.load_level("/Game/Maps/Wereld")
wpl = unreal.WorldPartitionBlueprintLibrary
wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
cars = []
for a in eas.get_all_level_actors():
    if TAG in [str(t) for t in a.tags]:
        if os.environ.get("LAB_SAVE"):
            eas.destroy_actor(a)
        continue
    sm = a.static_mesh_component.static_mesh if isinstance(a, unreal.StaticMeshActor) else None
    if sm and "leven" in [str(t) for t in a.tags] and sm.get_name().endswith(("_full", "_body")) and not a.get_attach_parent_actor():
        q, w = a.get_actor_location(), a.get_actor_rotation()
        cars.append((q.x, q.y, q.z, w.yaw, sm.get_bounding_box().max.x))
found = bays(cars)
skip = {int(i) for i in os.environ.get("LAB_NIET", "").split(",") if i}
free = [p for i, p in enumerate(found) if i not in skip]
unreal.log_warning(f"[drissi] {len(cars)} parked cars, {len(found)} free places")
assert len(free) >= len(CARS), "not enough free places"
views, chosen = {}, {}
for car, p in zip(CARS, spread(free, len(CARS))):
    x, y, z = p[0] / 100, -p[1] / 100, p[2] / 100          # stadsplan metres
    f = math.radians(-p[3] - 35)
    views[f"dw_{car}"] = ((x + 6.5 * math.cos(f), y + 6.5 * math.sin(f), z + 1.6), (x, y, z + .5))
    unreal.log_warning(f"[drissi] {car}: place {found.index(p)} at {x:.1f},{y:.1f},{z:.2f} yaw {p[3]:.0f}")
    chosen[car] = p
    if os.environ.get("LAB_SAVE"):
        place(car, p)
(pathlib.Path(unreal.Paths.project_saved_dir()) / "drissi_views.json").write_text(json.dumps(views))
(pathlib.Path(unreal.Paths.project_saved_dir()) / "drissi_plekken.json").write_text(json.dumps(dict(auto=chosen, alle=found)))      # Unreal cm, for drissi_rit.py
if os.environ.get("LAB_SAVE"):
    assert unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning("[drissi] done")
