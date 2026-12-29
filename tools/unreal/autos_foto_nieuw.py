"""29-12: photos of our own converted cars (tools/unreal/autos_ombouwen.py), before they go into the city. Saves nothing.
  UnrealEditor.exe <project> "-ExecCmds=py <repo>/tools/unreal/autos_foto_nieuw.py"      LAB_AUTOS=sedan,taxi: only those
Writes Saved/Screenshots/WindowsEditor/nieuw_<car>_<voor|achter|neus|kont|zij|avond>.png. voor/achter/zij show the _full mesh (parked), avond the loose
body, wheels and glass (the drivable car) with its lamps on at dusk. Then quits."""
import json
import math
import os
import pathlib
import time

import unreal

SIZES = json.loads((pathlib.Path(__file__).resolve().parents[2] / "assets/life/city_sample_maten.json").read_text(encoding="utf-8"))
OUT = "/Game/Life/CarsLean"
WHITE, SILVER, BLACK, GREY, BLUE, RED, GREEN = .035, .2, .43, .64, .79, .855, .95
# car: Epic's folder, paint, plate number (28-31: blue taxi plates)
CARS = dict(gezinsbus=("vehicle01_Van", GREY, 1), gezinsauto=("vehicle02_Car", BLUE, 2), sedan_groot=("vehicle03_Car", BLACK, 3), pickup=("vehicle04_Truck", GREY, 4),
            suv=("vehicle05_Car", SILVER, 5), sportauto=("vehicle06_Car", RED, 6), sedan=("vehicle07_Car", SILVER, 7), politie=("vehicle07_Car", WHITE, 8),
            taxi=("vehicle12_Car", SILVER, 28), bezorgbus=("vehicle09_Van", WHITE, 9), trekker=("vehicle08_Truck", WHITE, 10), oplegger=("vehicle08_Trailer", WHITE, 11),
            stadsbus=("vehicle10_Bus", WHITE, 12), vuilniswagen=("vehicle11_Truck", WHITE, 13))
ONLY = [x for x in os.environ.get("LAB_AUTOS", "").split(",") if x]
CARS = {k: v for k, v in CARS.items() if not ONLY or k in ONLY}
VIEWS = dict(voor=(35, -10, 1.0), achter=(145, -10, 1.0), neus=(0, -5, .6), kont=(180, -5, .6), zij=(90, -4, 1.0), avond=(25, -6, .9))
PRINTED = ("taxi", "trekker", "oplegger", "bezorgbus", "stadsbus")      # their prints are virtual textures, slow to come in sharp from a hard disk
V, R = unreal.Vector, unreal.Rotator
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
S = {}


def put(car, part, at, paint, nr, lit=False):
    p = f"{OUT}/{car}/SM_{car}_{part}"
    if not unreal.EditorAssetLibrary.does_asset_exist(p):
        return
    c = eas.spawn_actor_from_class(unreal.StaticMeshActor, at).static_mesh_component
    c.set_static_mesh(unreal.load_asset(p))
    c.set_custom_primitive_data_float(0, paint)
    c.set_custom_primitive_data_float(8, nr)
    for i, m in enumerate(c.get_materials() if lit else []):
        base = m
        while isinstance(base, unreal.MaterialInstance) and "light" not in base.get_name().lower():
            base = base.get_editor_property("parent")
        if isinstance(base, unreal.MaterialInstance):
            d = c.create_dynamic_material_instance(i)
            for k in ("Run Amt LE", "Headlight Amt LE", "Brake Amt LE") + (("PoliceLight Amt",) if car == "politie" else ()):
                d.set_scalar_parameter_value(k, 1)


def setup():
    les.new_level(f"/Temp/AutosNieuw{os.getpid()}")
    sun = S["sun"] = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0))
    sun.light_component.set_editor_property("intensity", 8.0)
    sun.light_component.set_editor_property("atmosphere_sun_light", True)
    eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 0)).light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0))
    f = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 2000, 1))
    f.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    f.set_actor_scale3d(V(30 * len(CARS) + 100, 200, 1))
    shots = []
    for n, (car, (veh, paint, nr)) in enumerate(CARS.items()):
        z = SIZES[veh]
        at, dusk = V(3000 * (n - len(CARS) / 2), 0, 0), V(3000 * (n - len(CARS) / 2), 4000, 0)
        put(car, "full", at, paint, nr)
        put(car, "glass", at, paint, nr)
        for part in ("body", "glass"):
            put(car, part, dusk, paint, nr, True)
        for k, p in z["parts"].items():
            if p.get("hub"):
                a, s = k.split("_")[2:4]
                rear = unreal.EditorAssetLibrary.does_asset_exist(f"{OUT}/{car}/SM_{car}_rear_{s.lower()}")
                put(car, ("rear_" if a != "Front" and rear else "wheel_") + s.lower(), dusk + V(*p["hub"]), paint, nr)
        mid = V(*[(a + b) / 2 for a, b in zip(z["min"], z["max"])])
        more = dict(links=(-90, -4, 1.0), avond2=VIEWS["avond"], avond3=VIEWS["avond"], avond4=VIEWS["avond"]) if car == "politie" else dict(links=(-90, -4, 1.0)) if car in PRINTED else {}      # the light bar flashes: one photo can fall in between
        for view, (turn, pitch, far) in {**VIEWS, **more}.items():
            if view.startswith("avond") and car == "oplegger":
                continue
            rot = R(roll=0, pitch=pitch, yaw=turn + 180)
            pos = (dusk if view.startswith("avond") else at) + mid - unreal.MathLibrary.get_forward_vector(rot) * (math.dist(z["min"], z["max"]) * 1.5 * far)
            shots.append((f"nieuw_{car}_{view}", pos, rot, -2 if view.startswith("avond") else -38))
    S["cam"] = eas.spawn_actor_from_class(unreal.CameraActor, V(0, 0, 0))
    S["cam"].camera_component.set_editor_property("field_of_view", 40.0)
    return sorted(shots, key=lambda s: s[3])      # by day first


state = dict(i=0, f=0, shots=None)


def tick(dt):
    if state["shots"] is None:
        state["shots"] = []          # new_level ticks Slate itself: without this, setup runs nested
        state["shots"] = setup()
        return
    if not state["shots"]:
        return
    if state["i"] >= len(state["shots"]):
        unreal.log("[auto] done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    name, pos, rot, sun = state["shots"][state["i"]]
    f, wait = state["f"], 1500 if state["i"] == 0 else 110
    if f == 0:
        state["t"] = time.time()
        S["sun"].set_actor_rotation(R(roll=0, pitch=sun, yaw=-150), False)
        S["cam"].set_actor_location_and_rotation(pos, rot, False, True)
        ues.set_level_viewport_camera_info(pos, rot)
    elif f == wait and any(f"_{c}_" in name for c in PRINTED) and time.time() - state["t"] < 25:
        return
    elif f == wait:
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 1000, f"{name}.png", camera=S["cam"])
    elif f >= wait + 40:
        state.update(i=state["i"] + 1, f=-1)
    state["f"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
