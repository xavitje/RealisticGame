"""28-12: look at Epic's City Sample Vehicles before anything goes into the game (measurements and daylight photos; nothing is saved).
Runs in the loose project D:/RG_voertuigen, which needs the same renderer settings as RealismLab (no virtual textures, no VSM):
  UnrealEditor.exe <project> "-ExecCmds=py <repo>/tools/unreal/autos_bekijken.py"      (LAB_AUTOS=vehicle02,vehicle10: only those; -ExecutePythonScript quits before the photos)
Writes Saved/autos.json (sizes, triangles, Nanite, slots, wheel centres) and Saved/Screenshots/WindowsEditor/auto_<vehicle>_<view>.png,
then quits. Views: voor, achter (3/4), neus, kont (badges and plate), zij (wheels in the arches)."""
import json
import math
import os
import re

import unreal

ROOT = "/Game/CitySampleVehicles"
ONLY = [x for x in os.environ.get("LAB_AUTOS", "").split(",") if x]
FIRST, SETTLE, AFTER = 900, 90, 40       # frames: shaders and streaming once, then per photo
VIEWS = dict(voor=(35, -12, 1.0), achter=(145, -12, 1.0), neus=(0, -6, .62), kont=(180, -6, .62), zij=(90, -4, 1.0))      # angle from the nose, pitch, distance
V, R = unreal.Vector, unreal.Rotator
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def spawn(cls, loc=V(0, 0, 0), rot=R(0, 0, 0)):
    return eas.spawn_actor_from_class(cls, loc, rot)


def facts(m):
    b = m.get_bounding_box()
    return dict(min=xyz(b.min), max=xyz(b.max), tris=[m.get_num_triangles(i) for i in range(m.get_num_lods())],
                nanite=m.get_editor_property("nanite_settings").enabled, collision=sms.get_simple_collision_count(m),
                slots=[[str(s.material_slot_name), s.material_interface.get_path_name().split(".")[0].replace(ROOT, "") if s.material_interface else None]
                       for s in m.get_editor_property("static_materials")])


def bones(folder):
    """Reference pose of the skeleton: where the wheels sit when a wheel mesh has its pivot in its own middle."""
    out = {}
    for p in eal.list_assets(folder, recursive=False):
        m = unreal.load_asset(p) if "/SKM_" in p else None
        if isinstance(m, unreal.SkeletalMesh):
            a = spawn(unreal.SkeletalMeshActor)
            c = a.skeletal_mesh_component
            c.set_skeletal_mesh_asset(m)
            for i in range(c.get_num_bones()):
                n = c.get_bone_name(i)
                out[str(n)] = xyz(c.get_socket_location(n))
            eas.destroy_actor(a)
    return out


def hub(part, box, bone):
    """Wheel centre in the car: baked into the mesh, else the bone with the same place in its name (front_l ~ Front_L)."""
    mid = [(a + b) / 2 for a, b in zip(box["min"], box["max"])]
    if math.hypot(mid[0], mid[1]) > 40:
        return [0, 0, 0], mid
    axle, side = re.match(r"SM_Wheel_(\w+?)_([LR])_", part).groups()
    words = {"Front": ("front", "fr", "axel1", "axle1"), "Rear": ("rear", "back", "axel2", "axle2"),
             "Axel1": ("axel1", "axle1", "front"), "Axel2": ("axel2", "axle2", "rear"), "Axel3": ("axel3", "axle3", "rear2")}[axle]
    for n, at in bone.items():
        k = n.lower()
        if "wheel" in k and any(w in k for w in words) and re.search(rf"(_|\b){side.lower()}(_|\b|$)", k):
            return at, at
    return None, None


def setup():
    les.new_level("/Temp/AutosBekijken")
    sun = spawn(unreal.DirectionalLight, rot=R(roll=0, pitch=-38, yaw=-150))
    sun.light_component.set_editor_property("intensity", 8.0)
    sun.light_component.set_editor_property("atmosphere_sun_light", True)
    spawn(unreal.SkyLight).light_component.set_editor_property("real_time_capture", True)
    spawn(unreal.SkyAtmosphere)
    names = sorted(p.rstrip("/").split("/")[-1] for p in eal.list_assets(ROOT, recursive=False, include_folder=True) if "/vehicle" in p and p.endswith("/"))
    names = [n for n in names if not ONLY or any(n.startswith(o) for o in ONLY)]
    floor = spawn(unreal.StaticMeshActor, V(1000 * len(names), 0, 1))       # 1 cm up: the start map has its own floor at 0
    floor.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    floor.set_actor_scale3d(V(30 * len(names) + 60, 100, 1))
    data, shots = {}, []
    for n, veh in enumerate(names):
        folder = f"{ROOT}/{veh}/Mesh"
        parts, at = {}, V(2000 * n, 0, 0)
        bone = bones(folder)
        lo, hi = [1e9] * 3, [-1e9] * 3
        for p in eal.list_assets(folder, recursive=True):
            m = unreal.load_asset(p)
            if not isinstance(m, unreal.StaticMesh):
                continue
            part = m.get_name()
            f = parts[part] = facts(m)
            if part.endswith("_LOD") or "Brake_Pad" in part:
                continue
            off = [0, 0, 0]
            if part.startswith("SM_Wheel"):
                off, f["hub"] = hub(part, f, bone)
                if off is None:
                    unreal.log_warning(f"[auto] {veh}: no place found for {part}")
                    continue
            a = spawn(unreal.StaticMeshActor, at + V(*off))
            a.static_mesh_component.set_static_mesh(m)
            a.static_mesh_component.set_editor_property("forced_lod_model", 1)
            for i in range(3):
                lo[i], hi[i] = min(lo[i], f["min"][i] + off[i]), max(hi[i], f["max"][i] + off[i])
        data[veh] = dict(parts=parts, bones=bone, min=lo, max=hi)
        if lo[0] > hi[0]:
            unreal.log_warning(f"[auto] {veh}: no meshes")
            continue
        fronts = [f["hub"][0] for k, f in parts.items() if k.startswith(("SM_Wheel_Front", "SM_Wheel_Axel1")) and f.get("hub")]
        rears = [f["hub"][0] for k, f in parts.items() if k.startswith(("SM_Wheel_Rear", "SM_Wheel_Axel2")) and f.get("hub")]
        nose = 180 if fronts and rears and fronts[0] < rears[0] else 0       # assumes the length along X; the photos show it if not
        data[veh]["nose_yaw"] = nose
        mid = at + V(*[(a + b) / 2 for a, b in zip(lo, hi)])
        size = math.dist(lo, hi)
        for view, (turn, pitch, far) in VIEWS.items():
            rot = R(roll=0, pitch=pitch, yaw=nose + turn + 180)
            cam = spawn(unreal.CameraActor, mid - unreal.MathLibrary.get_forward_vector(rot) * (size * 1.5 * far), rot)
            cam.camera_component.set_editor_property("field_of_view", 40.0)
            shots.append((f"auto_{veh}_{view}", cam))
        unreal.log(f"[auto] {veh}: {[round(b - a) for a, b in zip(lo, hi)]} cm, {len(parts)} meshes")
    path = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "autos.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=1)
    unreal.log(f"[auto] {len(data)} vehicles -> {path}")
    return shots


state = dict(i=0, frame=0, shots=None, wait=FIRST)


def tick(dt):
    if state["shots"] is None:
        state["shots"] = []          # new_level ticks Slate itself: without this, setup runs nested
        state["shots"] = setup() or [None]
        return
    shots = state["shots"]
    if not shots:
        return
    if state["i"] >= len(shots) or shots[0] is None:
        unreal.log("[auto] done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    name, cam = shots[state["i"]]
    f = state["frame"]
    if f == 0:
        ues.set_level_viewport_camera_info(cam.get_actor_location(), cam.get_actor_rotation())
    elif f == state["wait"]:
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 1000, f"{name}.png", camera=cam)
    elif f >= state["wait"] + AFTER:
        state.update(i=state["i"] + 1, frame=-1, wait=SETTLE)
    state["frame"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
