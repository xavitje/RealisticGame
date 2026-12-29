"""29-12: vehicle 02 with other paint, lamps on and brake lamps on, by day and at dusk: shows how colour and light work (nothing is saved).
  UnrealEditor.exe D:/RG_voertuigen/RG_voertuigen.uproject "-ExecCmds=py <repo>/tools/unreal/autos_lak_licht.py"
Paint: custom primitive data 0 on the body (Paint Var Lookup, a place in CarPaint_Gradient). Lamps: scalar parameters '... Amt LE' on every slot with material M_veh_light, which
only work after wire_lamps().
Writes Saved/Screenshots/WindowsEditor/lak_<name>.png, then quits."""
import os
import unreal

M = "/Game/CitySampleVehicles/vehicle02_Car/Mesh/"
V, R = unreal.Vector, unreal.Rotator
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
BLUE, RED = .79, .855
RUN, HEAD, BRAKE = {"Run Amt LE": 1}, {"Headlight Amt LE": 1}, {"Brake Amt LE": 1}
# name, paint, lamps, camera angle from the nose, sun height
JOBS = [("rood", RED, {}, 35, -38), ("blauw", BLUE, {}, 35, -38), ("lampen_dag", RED, {**RUN, **HEAD}, 20, -38), ("rem_dag", RED, {**RUN, **BRAKE}, 160, -38),
        ("lampen_schemer", BLUE, {**RUN, **HEAD}, 20, -1), ("alleen_stadslicht_achter", BLUE, RUN, 160, -1), ("rem_schemer", BLUE, {**RUN, **BRAKE}, 160, -1),
        ("knipper_links_achteruit", BLUE, {"Turn Amt Left LE": 1, "Reverse Amt LE": 1}, 160, -1)]
JOBS = [j for j in JOBS if j[0] in os.environ.get("JOB", j[0]).split(",")]
S = {}


def spawn(cls, loc=V(0, 0, 0), rot=R(0, 0, 0)):
    return eas.spawn_actor_from_class(cls, loc, rot)


def wire_lamps():
    """As delivered, the output of M_Veh_Opaque skips print, lamps and dirt (function calls 1, 8, 5): connect the end of that chain, in memory only."""
    m = unreal.load_asset("/Game/CitySampleVehicles/Material/M_Veh_Opaque")
    e = unreal.find_object(None, m.get_path_name() + ":MaterialExpressionMaterialFunctionCall_" + os.environ.get("NODE", "5"))
    mel = unreal.MaterialEditingLibrary
    fn = "/Game/CitySampleVehicles/Material/MaterialFunction/"
    unpack = unreal.load_asset("/Game/CitySampleVehicles/Material/MF_UnpackTrafficVehicleInstanceCustomData")
    f = "VehicleEmissive"      # its call 9 lost its function in the pack: without it nothing with lamps compiles
    c = unreal.find_object(None, unreal.load_asset(fn + f).get_path_name() + ":MaterialExpressionMaterialFunctionCall_9")
    c.set_editor_property("material_function", unpack)
    mel.update_material_function(unreal.load_asset(fn + f), None)
    ok = mel.connect_material_property(e, "", unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES) if e else None
    mel.recompile_material(m)
    for p in ("Material/MI/MI_Veh_Light", "vehicle02_Car/Material/M_veh_light", "vehicle02_Car/Material/MI/MI_vehCar_vehicle02_18"):
        mel.update_material_instance(unreal.load_asset("/Game/CitySampleVehicles/" + p))
    unreal.log(f"[auto] output now comes from {mel.get_material_property_input_node(m, unreal.MaterialProperty.MP_MATERIAL_ATTRIBUTES)}")
    unreal.log(f"[auto] lamps connected: {ok}")


def setup():
    ok = les.new_level(f"/Temp/AutosLak{os.getpid()}")
    unreal.log(f"[auto] empty level: {ok}")
    wire_lamps()
    S["sun"] = spawn(unreal.DirectionalLight)
    S["sun"].light_component.set_editor_property("intensity", 8.0)
    S["sun"].light_component.set_editor_property("atmosphere_sun_light", True)
    spawn(unreal.SkyLight).light_component.set_editor_property("real_time_capture", True)
    spawn(unreal.SkyAtmosphere)
    f = spawn(unreal.StaticMeshActor, V(0, 0, 1))
    f.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    f.set_actor_scale3d(V(100, 100, 1))
    S["comps"], S["mids"] = [], []
    for n in ["SM_vehCar_vehicle02_No_Wheel", "SM_All_Trans_vehCar_vehicle02"] + [f"SM_Wheel_{a}_{s}_vehCar_vehicle02" for a in ("Front", "Rear") for s in "LR"]:
        c = spawn(unreal.StaticMeshActor).static_mesh_component
        c.set_static_mesh(unreal.load_asset(M + n))
        S["comps"].append(c)
        for i, mat in enumerate(c.get_materials()):      # by material: the slot names mislead (car 02 has its lamps in slot veh_windshield)
            if mat and mat.get_editor_property("parent") and mat.get_editor_property("parent").get_name().lower() == "m_veh_light":
                S["mids"].append(c.create_dynamic_material_instance(i))
    S["cam"] = spawn(unreal.CameraActor)
    S["cam"].camera_component.set_editor_property("field_of_view", 40.0)
    unreal.log(f"[auto] lamp materials: {len(S['mids'])}")


def pose(job):
    name, paint, lamps, turn, sun = job
    S["sun"].set_actor_rotation(R(roll=0, pitch=sun, yaw=-150), False)
    for c in S["comps"]:
        c.set_custom_primitive_data_float(0, paint)
    for m in S["mids"]:
        for p in ("Run", "Headlight", "Brake", "Turn Amt Left", "Reverse"):
            p = p + (" LE" if "Amt" in p else " Amt LE")
            m.set_scalar_parameter_value(p, lamps.get(p, 0))
    unreal.log(f"[auto] {name}: " + str([(str(m.get_editor_property('parent').get_name()), m.get_scalar_parameter_value('Brake Amt LE'), m.get_scalar_parameter_value('Brake Brightness LE'), str(m.get_texture_parameter_value('Emissive Tex').get_name())) for m in S['mids']]))
    rot = R(roll=0, pitch=-8, yaw=turn + 180)
    S["cam"].set_actor_location_and_rotation(V(0, 0, 80) - unreal.MathLibrary.get_forward_vector(rot) * 820, rot, False, True)
    ues.set_level_viewport_camera_info(S["cam"].get_actor_location(), rot)


state = dict(i=0, f=0, on=0)


def tick(dt):
    if state["on"] == 0:
        state["on"] = 1
        setup()
        state["on"] = 2
        return
    if state["on"] == 1:
        return
    if state["i"] >= len(JOBS):
        unreal.log("[auto] done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    f, wait = state["f"], 1500 if state["i"] == 0 else 150
    if f == 0:
        pose(JOBS[state["i"]])
    elif f == wait:
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, f"lak_{JOBS[state['i']][0]}.png", camera=S["cam"])
    elif f >= wait + 40:
        state.update(i=state["i"] + 1, f=-1)
    state["f"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
