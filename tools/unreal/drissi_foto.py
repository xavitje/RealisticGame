"""Photos of the nine imported Drissi Works cars in an empty level by day, inside, and at dusk with the lamps on. Saves nothing, then quits.
  UnrealEditor.exe <project> "-ExecCmds=py <repo>/tools/unreal/drissi_foto.py"      LAB_CARS=x1,rossa: only those
Writes Saved/Screenshots/WindowsEditor/dw_<car>_<voor|achter|dash|avond|avond_achter>.png."""
import json
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
CARS = (os.environ.get("LAB_CARS") or "x1,x1r,ottocento,orizzonte,ala,anima,terra,ritmo,rossa").split(",")
# eye and target of the approved interior renders (in_dash in tools/drissi/<car>.py), metres, x forward, y left
DASH = {**{c: ((-.50, -.02, 1.00), (.45, .08, .66)) for c in CARS}, "x1": ((-.40, -.02, .86), (.47, .06, .60)), "x1r": ((-.40, -.02, .86), (.47, .06, .60)),
        "orizzonte": ((-.55, -.02, 1.13), (.42, .10, .77)), "ritmo": ((-.62, -.02, 1.10), (.35, .10, .74)), "terra": ((-.62, -.02, 1.52), (.33, .10, 1.14))}
V, R = unreal.Vector, unreal.Rotator
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
S = {}


def put(car, part, at, lit):
    c = eas.spawn_actor_from_class(unreal.StaticMeshActor, at).static_mesh_component
    c.set_static_mesh(unreal.load_asset(f"/Game/Life/CarsLean/dw_{car}/SM_dw_{car}_{part}"))
    for i, m in enumerate(c.get_materials() if lit else []):
        if "lamp_" in m.get_name():
            c.create_dynamic_material_instance(i).set_scalar_parameter_value("Emit", 12.0 if "voor" in m.get_name() else 5.0)


def setup():
    les.new_level(f"/Temp/DrissiFoto{os.getpid()}")
    sun = S["sun"] = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0))
    sun.light_component.set_editor_property("intensity", 8.0)
    sun.light_component.set_editor_property("atmosphere_sun_light", True)
    eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 0)).light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0))
    f = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 2000, 0))
    f.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    f.set_actor_scale3d(V(300, 200, 1))
    shots = []
    for n, car in enumerate(CARS):
        z = json.loads((ROOT / "assets/life/cars" / f"dw_{car}" / "car.json").read_text())
        for lit in (False, True):
            at = V(2000 * (n - len(CARS) / 2), 4000 * lit, 0)
            for part in ("body", "glass"):
                put(car, part, at, lit)
            for x in z["hubs"]:
                for w, side in (("wheel_l", -1), ("wheel_r", 1)):
                    put(car, w, at + V(100 * x, side * 100 * z["half_track"], 100 * z["wheel_radius"]), False)
            mid = 50 * z["size"][2]
            views = dict(avond=((750, -420, 120), (0, 0, mid), 35), avond_achter=((-750, -420, 120), (0, 0, mid), 35)) if lit else \
                dict(voor=((750, -420, 150), (0, 0, mid), 35), achter=((-750, -420, 150), (0, 0, mid), 35))
            if not lit:
                e, t = DASH[car]
                views["dash"] = ([100 * e[0], -100 * e[1], 100 * e[2]], [100 * t[0], -100 * t[1], 100 * t[2]], 85)
            for k, (e, t, fov) in views.items():
                shots.append((f"dw_{car}_{k}", at + V(*e), at + V(*t), fov, -2 if lit else -38))
    S["cam"] = eas.spawn_actor_from_class(unreal.CameraActor, V(0, 0, 0))
    return sorted(shots, key=lambda s: s[4])      # by day first


state = dict(i=0, f=0, shots=None)


def tick(dt):
    if state["shots"] is None:
        state["shots"] = []          # new_level ticks Slate itself: without this, setup runs nested
        state["shots"] = setup()
        return
    if not state["shots"]:
        return
    if state["i"] >= len(state["shots"]):
        unreal.log_warning("[drissi] photos done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    name, pos, aim, fov, sun = state["shots"][state["i"]]
    f, wait = state["f"], 1500 if state["i"] == 0 else 110
    if f == 0:
        rot = unreal.MathLibrary.find_look_at_rotation(pos, aim)
        S["sun"].set_actor_rotation(R(roll=0, pitch=sun, yaw=-150), False)
        S["cam"].camera_component.set_editor_property("field_of_view", fov)
        S["cam"].set_actor_location_and_rotation(pos, rot, False, True)
        ues.set_level_viewport_camera_info(pos, rot)
    elif f == wait:
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 1000, f"{name}.png", camera=S["cam"])
    elif f >= wait + 40:
        state.update(i=state["i"] + 1, f=-1)
    state["f"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
