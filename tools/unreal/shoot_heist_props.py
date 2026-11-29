"""Museumkraak: product screenshots of the heist props in RealismLab (GUI, real rendering, nothing saved).
  python tools/unreal/run_ue.py heist_shots "Kraakspullen screenshots" "..." --front --timeout 900
      --args "-ExecutePythonScript=D:/RealisticGame/tools/unreal/shoot_heist_props.py"
New unsaved level with sun + sky + grey floor; each prop group stands on the floor 3 m apart and gets its own camera.
Screenshots: unreal/RealismLab/Saved/Screenshots/WindowsEditor/heist_<name>.png, then the editor quits.
"""
import math

import unreal

P = "/Game/Heist/Props/"
GROUPS = [("dome_camera", P + "dome_camera/dome_camera/StaticMeshes", None),
          ("duty_belt", P + "duty_belt/duty_belt/StaticMeshes", None),
          ("duty_rig", P + "duty_rig/duty_rig/StaticMeshes", None),
          ("flashlight_holder", P + "flashlight_holder/flashlight_holder/StaticMeshes", None),
          ("lootbag_vol", P + "loot_bag/loot_bag/SkeletalMeshes/loot_bag", 0.0),
          ("lootbag_leeg", P + "loot_bag/loot_bag/SkeletalMeshes/loot_bag", 1.0)]
SETTLE, AFTER = 150, 60
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
V, R = unreal.Vector, unreal.Rotator


def spawn(cls, loc=V(0, 0, 0), rot=R(0, 0, 0)):
    return eas.spawn_actor_from_class(cls, loc, rot)


def bounds(actors):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for a in actors:
        o, e = a.get_actor_bounds(False)
        for i, k in enumerate("xyz"):
            lo[i] = min(lo[i], getattr(o, k) - getattr(e, k))
            hi[i] = max(hi[i], getattr(o, k) + getattr(e, k))
    return lo, hi


def setup():
    unreal.log(f"[ue] new level: {les.new_level('/Temp/HeistShots')}")
    sun = spawn(unreal.DirectionalLight, rot=R(roll=0, pitch=-35, yaw=-130))
    sun.light_component.set_editor_property("intensity", 8.0)
    sun.light_component.set_editor_property("atmosphere_sun_light", True)
    sky = spawn(unreal.SkyLight)
    sky.light_component.set_editor_property("real_time_capture", True)
    spawn(unreal.SkyAtmosphere)
    floor = spawn(unreal.StaticMeshActor, V(800, 0, 0))
    floor.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    floor.set_actor_scale3d(V(40, 20, 1))
    shots = []
    for n, (name, path, morph) in enumerate(GROUPS):
        if morph is None:
            meshes = [unreal.load_asset(p) for p in unreal.EditorAssetLibrary.list_assets(path, recursive=False)]
            actors = []
            for m in meshes:
                if isinstance(m, unreal.StaticMesh):
                    a = spawn(unreal.StaticMeshActor)
                    a.static_mesh_component.set_static_mesh(m)
                    actors.append(a)
        else:
            a = spawn(unreal.SkeletalMeshActor)
            c = a.skeletal_mesh_component
            c.set_skeletal_mesh_asset(unreal.load_asset(path))
            c.set_morph_target("Empty", morph)
            actors = [a]
        lo, hi = bounds(actors)
        # stand the group on the floor at x = 300 n
        d = V(300 * n - (lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, 0.5 - lo[2])
        for a in actors:
            a.add_actor_world_offset(d, False, False)
        size = V(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
        c = V(300 * n, 0, 0.5 + size.z / 2)
        r = 0.5 * math.sqrt(size.x ** 2 + size.y ** 2 + size.z ** 2)
        rot = R(roll=0, pitch=-22, yaw=-35)
        cam = spawn(unreal.CameraActor, c - unreal.MathLibrary.get_forward_vector(rot) * (r * 3.0 + 5), rot)
        cam.camera_component.set_editor_property("field_of_view", 40.0)
        unreal.log(f"[ue] {name}: {len(actors)} parts, {size.x:.1f} x {size.y:.1f} x {size.z:.1f} cm")
        shots.append((name, cam))
    return shots


state = dict(i=0, frame=0, shots=None)


def tick(dt):
    if state["shots"] is None:
        state["shots"] = []          # new_level ticks Slate itself: without this, setup ran 3x nested and crashed
        state["shots"] = setup()
        state["frame"] = 0
        return
    shots = state["shots"]
    if not shots:
        return
    if state["i"] >= len(shots):
        unreal.log("[ue] heist shots done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    name, cam = shots[state["i"]]
    f = state["frame"]
    if f == 0:
        ues.set_level_viewport_camera_info(cam.get_actor_location(), cam.get_actor_rotation())
    elif f == SETTLE:
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 1200, f"heist_{name}.png", camera=cam)
    elif f >= SETTLE + AFTER:
        state["i"] += 1
        state["frame"] = -1
    state["frame"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
