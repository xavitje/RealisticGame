"""31-12: photos of the barber's haircuts and dyes on the players' own heads, for Rafi to approve. Saves nothing.
  UnrealEditor.exe <project> "-ExecCmds=py <repo>/tools/people/kapsels_foto.py"      (tools/people/kapsels.py first)
Writes Saved/Screenshots/WindowsEditor/kapper_<body>_<cut>_<colour>_<voor|achter>.png in an empty temporary level, then quits.
The hair is set the way ULabPlayerComponent::ShowHair does it. LAB_FOTOS=Anne_Heist:kaal:eigen,...: only those (body:cut:colour). kapsels_blad.py makes the sheets."""
import os
import pathlib
import re

import unreal

SHOP = (pathlib.Path(__file__).resolve().parents[2] / "unreal/RealismLab/Source/RealismLab/LabShop.cpp").read_text(encoding="utf-8")
CUTS = re.findall(r'\{TEXT\("(\w+)"\)', SHOP.split("CutList[]")[1].split("};")[0])
COLOURS = {k: [float(x) for x in v.replace(" ", "").split(",")] for k, v in
           re.findall(r'\{TEXT\("(\w+)"\).*?FVector\(([^)]*)\)', SHOP.split("ColourList[]")[1].split("};")[0])}
assert len(CUTS) == 10 and len(COLOURS) == 5, (CUTS, COLOURS)
NAMES = ("hairMelanin", "hairRedness", "whiteAmount")
SHOTS = [("Pieter_Heist", c, "eigen") for c in CUTS] + [("Pieter_Heist", "eigen", k) for k in COLOURS]
SHOTS += [("Pieter_Missie", "lok", "eigen"), ("Pieter_Undercover", "lok", "eigen")]
SHOTS += [("Anne_Heist", c, "eigen") for c in ("eigen", "bob", "vlechten")]
if os.environ.get("LAB_FOTOS"):
    SHOTS = [tuple(x.split(":")) for x in os.environ["LAB_FOTOS"].split(",")]
SHOTS = [s + (v,) for s in SHOTS for v in ("voor", "achter")]
V, R = unreal.Vector, unreal.Rotator
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
S, PEOPLE = {}, {}


def setup():
    les.new_level(f"/Temp/Kapsels{os.getpid()}")
    sun = S["sun"] = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0))
    sun.light_component.set_editor_property("intensity", 6.0)
    sun.light_component.set_editor_property("atmosphere_sun_light", True)
    eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 0)).light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0))
    f = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(0, 0, 0))
    f.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    f.set_actor_scale3d(V(200, 200, 1))
    for n, who in enumerate(dict.fromkeys(s[0] for s in SHOTS)):
        a = eas.spawn_actor_from_class(unreal.EditorAssetLibrary.load_blueprint_class(f"/Game/MetaHumans/{who}/BP_{who}"), V(1000 * n, 0, 0))
        hair = next(c for c in a.get_components_by_class(unreal.GroomComponent) if c.get_name() == "Hair")
        body = next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Body")     # the face only follows its pose
        face = next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Face")
        mats = [hair.get_material(i) for i in range(hair.get_num_materials())]
        for i, m in enumerate(mats):
            unreal.log(f"[kapper] {who} slot {i}: {m.get_name()} " + str([round(unreal.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(m, k), 2) for k in NAMES]))
        own = [unreal.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mats[0], k) for k in NAMES]
        PEOPLE[who] = dict(actor=a, hair=hair, body=body, face=face, groom=hair.get_editor_property("groom_asset"), binding=hair.get_editor_property("binding_asset"), mats=mats, own=own)
        unreal.log(f"[kapper] {who}: {PEOPLE[who]['groom'].get_name()}, own colour {own}, {len(mats)} materials")
    S["cam"] = eas.spawn_actor_from_class(unreal.CameraActor, V(0, 0, 0))
    S["cam"].camera_component.set_editor_property("field_of_view", 30.0)
    S["cam"].camera_component.set_editor_property("constrain_aspect_ratio", False)


def show(who, cut, colour):
    p, G = PEOPLE[who], PEOPLE[who]["hair"]
    groom, binding = p["groom"], p["binding"]
    if CUTS.index(cut) > 1:
        path = f"/Game/MetaHumans/Kapsels/{cut}_{who.split('_')[0]}"
        binding = unreal.load_asset(path)
        assert binding, f"missing {path}"
        groom = binding.get_editor_property("groom")
    # only component functions here: set_editor_property re-runs the construction script, and G is then a dead component
    for i in range(G.get_num_materials()):
        G.set_material(i, None)
    if G.get_editor_property("groom_asset") != groom:
        G.set_binding_asset(None)
        G.set_groom_asset(groom)
        G.set_binding_asset(binding)
    if groom == p["groom"]:
        for i, m in enumerate(p["mats"]):
            G.set_material(i, m)
    if colour != "eigen" or groom != p["groom"]:
        for i in range(G.get_num_materials()):
            d = G.create_dynamic_material_instance(i)
            for k, v in zip(NAMES, COLOURS.get(colour, p["own"])):
                d.set_scalar_parameter_value(k, v)
    G.set_visibility(cut != "kaal")
    live = next(c for c in p["actor"].get_components_by_class(unreal.GroomComponent) if c.get_name() == "Hair")
    assert live == G and live.get_editor_property("groom_asset") == groom and live.get_editor_property("binding_asset") == binding, f"{cut} is not on the live component"
    unreal.log(f"[kapper] {who} {cut} {colour}: {groom.get_name()}, {[m.get_name() for m in G.get_materials()]}")


state = dict(i=0, f=0, ready=False)


def tick(dt):
    if not state["ready"]:
        if "go" not in S:
            S["go"] = True          # new_level ticks Slate itself: without this, setup runs nested
            setup()
            state["ready"] = True
        return
    if state["i"] >= len(SHOTS):
        unreal.log("[kapper] done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    who, cut, colour, view = SHOTS[state["i"]]
    f, wait = state["f"], 600 if state["i"] == 0 else 200 if view == "voor" else 80      # first the groom's data and the shaders
    if f == 0 and view == "voor":
        show(who, cut, colour)
    elif f == 10:                                # the pose is there only after a few frames
        p, yaw = PEOPLE[who], 90 + (35 if view == "voor" else 145)      # MetaHumans look along +Y
        middle = p["body"].get_socket_location("head") + V(0, 0, 4)
        if middle.z < 120:                       # no pose at all in the editor: from the top of the face mesh
            o, e, _ = unreal.SystemLibrary.get_component_bounds(p["face"])
            middle = V(o.x, o.y, o.z + e.z - 14)
        if view == "voor":
            unreal.log(f"[kapper] {who} {cut} {colour}: head at {middle}")
        rot = R(roll=0, pitch=-6, yaw=yaw + 180)
        pos = middle - unreal.MathLibrary.get_forward_vector(rot) * 85
        S["sun"].set_actor_rotation(R(roll=0, pitch=-40, yaw=yaw + 180 + 25), False)
        S["cam"].set_actor_location_and_rotation(pos, rot, False, True)
        ues.set_level_viewport_camera_info(pos, rot)
    elif f == wait:
        unreal.AutomationLibrary.take_high_res_screenshot(1200, 1200, f"kapper_{who}_{cut}_{colour}_{view}.png", camera=S["cam"])
    elif f >= wait + 25:
        state.update(i=state["i"] + 1, f=-1)
    state["f"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
