"""31-12: photos of the clothes shop's outfits, for Rafi to approve: standing (front, back) and in the poses that pull a
shirt out of the trousers. Run in the editor in front: -ExecCmds="py D:/RG_kapper/tools/people/kleding_foto.py". Saves nothing.
Env: WIE (person, default Pieter), KLEREN (outfits), HOUDING (poses). Photos: Saved/Screenshots/WindowsEditor/kleding_*.png."""
import os
import unreal

V, R = unreal.Vector, unreal.Rotator
WHO = os.environ.get("WIE", "Pieter")
ALL = "Leer Zomer Groen Sport Ruit Werk Tshirt Training Oranje Donker"
KEYS = os.environ.get("KLEREN", ALL).split()
U = "/Game/Characters/UEFN_Mannequin/Animations"
A = f"/Game/Anim/{WHO}"
# pose -> animation, moment, needs a retarget from the sample's own animations (the game does that live)
POSES = {"staan": (f"{A}/am_Stand_Idle_03_LookAround_{WHO}", 0.1, False), "lopen": (f"{A}/M_Relaxed_Walk_Loop_F_{WHO}", 0.3, False),
         "rennen": (f"{U}/Sprint/M_Neutral_Sprint_Loop_F", 0.2, True), "hurken": (f"{U}/Crouch/M_Neutral_Crouch_Loop_F", 0.4, True),
         "richten": (f"{A}/Hold/MF_Rifle_Idle_ADS_{WHO}", 0.1, False)}
USE = os.environ.get("HOUDING", " ".join(POSES)).split()
SHOTS = [(k, p, v) for k in KEYS for p in USE for v in ("voor", "achter")]
state = dict(ready=False, i=0, f=0)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
S, PEOPLE, ANIM = {}, {}, {}


def setup():
    les.new_level(f"/Temp/Kleding{os.getpid()}")
    S["sun"] = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0))
    S["sun"].light_component.set_editor_property("intensity", 6.0)
    S["sun"].light_component.set_editor_property("atmosphere_sun_light", True)
    eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 0)).light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0))
    f = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    f.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    f.static_mesh_component.set_material(0, unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
    f.static_mesh_component.create_dynamic_material_instance(0).set_vector_parameter_value("Color", unreal.LinearColor(0.16, 0.16, 0.16, 1))
    f.set_actor_scale3d(V(300, 300, 1))
    for n, key in enumerate(KEYS):
        a = eas.spawn_actor_from_class(unreal.EditorAssetLibrary.load_blueprint_class(f"/Game/MetaHumans/{WHO}_{key}/BP_{WHO}_{key}"), V(1000 * n, 0, 0))
        PEOPLE[key] = dict(actor=a, x=1000 * n)
        parts = a.get_components_by_class(unreal.SkeletalMeshComponent)
        unreal.log(f"[kleding] {key}: " + ", ".join(f"{c.get_name()}={c.get_skeletal_mesh_asset().get_name() if c.get_skeletal_mesh_asset() else None}" for c in parts))
    todo = [POSES[p][0] for p in USE if POSES[p][2]]
    if todo:
        reg = unreal.AssetRegistryHelpers.get_asset_registry()
        res = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
            [reg.get_asset_by_object_path(p + "." + p.rsplit("/", 1)[1]) for p in todo], unreal.load_asset("/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"),
            next(c for c in PEOPLE[KEYS[0]]["actor"].get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Body").get_skeletal_mesh_asset(), unreal.load_asset(f"/Game/Anim/RTG_UEFN_to_{WHO}"), search="", replace="", prefix="", suffix="_proef",
            target_path="/Game/Anim/Proef", include_referenced_assets=False)      # in memory only
        for d in res:
            ANIM[str(d.asset_name)[:-6]] = d.get_asset()
    for p in USE:
        path = POSES[p][0]
        ANIM[p] = ANIM[path.rsplit("/", 1)[1]] if POSES[p][2] else unreal.load_asset(path)
        assert ANIM[p], path
    S["cam"] = eas.spawn_actor_from_class(unreal.CameraActor, V(0, 0, 0))
    S["cam"].camera_component.set_editor_property("field_of_view", 30.0)
    S["cam"].camera_component.set_editor_property("constrain_aspect_ratio", False)


def pose_it(p, pose):
    """Always on the live components: the editor rebuilds a Blueprint's parts, and an old reference then does nothing."""
    parts = p["actor"].get_components_by_class(unreal.SkeletalMeshComponent)
    body = p["body"] = next(c for c in parts if c.get_name() == "Body")
    for c in parts:
        c.set_update_animation_in_editor(True)
        c.set_forced_lod(1)
        if c is not body:           # the face too: its neck and chest must follow the body
            c.set_leader_pose_component(body)
    body.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    body.play_animation(ANIM[pose], False)
    body.set_position(POSES[pose][1], False)
    body.set_play_rate(0.0)


def tick(dt):
    if not state["ready"]:
        if "go" not in S:
            S["go"] = True          # new_level ticks Slate itself: without this, setup runs nested
            setup()
            state["ready"] = True
        return
    if state["i"] >= len(SHOTS):
        unreal.log("[kleding] done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    key, pose, view = SHOTS[state["i"]]
    p, f = PEOPLE[key], state["f"]
    new = view == "voor" and pose == USE[0]
    wait = 700 if state["i"] == 0 else 220 if new else 90
    if f in (0, wait - 60) and view == "voor":
        pose_it(p, pose)
    elif f == 5:
        yaw = 90 + (35 if view == "voor" else 215)        # MetaHumans look along +Y
        rot = R(roll=0, pitch=-4, yaw=yaw + 180)
        pos = V(p["x"], 0, 92) - unreal.MathLibrary.get_forward_vector(rot) * 330
        S["sun"].set_actor_rotation(R(roll=0, pitch=-42, yaw=yaw + 180 + 30), False)
        S["cam"].set_actor_location_and_rotation(pos, rot, False, True)
        ues.set_level_viewport_camera_info(pos, rot)
    elif f == wait:
        if view == "voor":
            unreal.log(f"[kleding] {key} {pose}: head at {p['body'].get_socket_location('head')}")
        unreal.AutomationLibrary.take_high_res_screenshot(900, 1200, f"kleding_{key}_{pose}_{view}.png", camera=S["cam"])
    elif f >= wait + 25:
        state.update(i=state["i"] + 1, f=-1)
    state["f"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
