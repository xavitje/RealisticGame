"""31-12: a portrait of everybody you can play as, for the character choice and the saved worlds. Saves nothing in the project.
  UnrealEditor.exe <project> "-ExecCmds=py <repo>/tools/people/portretten.py"
In MensenLab (first look, for Rafi) or RealismLab (as in the game). Writes Saved/Screenshots/WindowsEditor/portret_<name>.png, 900 x 1200;
after approval they go to unreal/RealismLab/Content/Splash/personages/<name>.png. LAB_PORTRET=Anne,Mei: only those."""
import os
import pathlib
import re

import unreal

CAST = re.findall(r'\{TEXT\("(\w+)"\), TEXT\("\w+"\)\}', (pathlib.Path(__file__).resolve().parents[2] /
                  "unreal/RealismLab/Source/RealismLab/LabSave.cpp").read_text(encoding="utf-8").split("LabCast[]")[1].split("};")[0])
assert len(CAST) == 14, CAST
WHO = os.environ["LAB_PORTRET"].split(",") if os.environ.get("LAB_PORTRET") else CAST
V, R = unreal.Vector, unreal.Rotator
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
state = dict(i=-1, f=0, busy=False, actor=None, cam=None)


def lamp(at, look, candela, colour, size):
    a = eas.spawn_actor_from_class(unreal.RectLight, V(*at), unreal.MathLibrary.find_look_at_rotation(V(*at), look))
    c = a.rect_light_component
    c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
    c.set_editor_property("intensity", candela)
    c.set_editor_property("light_color", unreal.Color(r=colour[0], g=colour[1], b=colour[2], a=255))
    c.set_editor_property("source_width", size)
    c.set_editor_property("source_height", size)


def setup():
    les.new_level(f"/Temp/Portretten{os.getpid()}")
    # a street lamp from the right, the evening sky on the left, a rim light on the hair; MetaHumans look along +Y
    face = V(0, 0, 160)
    lamp((110, 170, 215), face, 11.0, (255, 214, 170), 90)
    lamp((-150, 170, 170), face, 7.0, (150, 185, 255), 160)
    lamp((60, -160, 230), face, 14.0, (255, 176, 96), 50)
    pp = eas.spawn_actor_from_class(unreal.PostProcessVolume, V(0, 0, 0))
    pp.set_editor_property("unbound", True)
    s = pp.get_editor_property("settings")
    for k, v in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=0.0).items():
        s.set_editor_property("override_" + k, True)
        s.set_editor_property(k, v)
    pp.set_editor_property("settings", s)
    cam = state["cam"] = eas.spawn_actor_from_class(unreal.CameraActor, V(0, 0, 0))
    cam.camera_component.set_editor_property("field_of_view", 24.0)
    cam.camera_component.set_editor_property("constrain_aspect_ratio", False)


def tick(dt):
    if state["busy"]:               # new_level ticks Slate itself
        return
    if state["i"] < 0:
        state["busy"] = True
        setup()
        state.update(busy=False, i=0)
        return
    if state["i"] >= len(WHO):
        unreal.log("[portret] done")
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.quit_editor()
        return
    who, f = WHO[state["i"]], state["f"]
    if f == 0:
        path = f"/Game/MetaHumans/{who}_Heist/BP_{who}_Heist"
        if not eal.does_asset_exist(path):
            unreal.log_warning(f"[portret] {who}: not made yet")
            state["i"] += 1
            return
        state["actor"] = eas.spawn_actor_from_class(eal.load_blueprint_class(path), V(0, 0, 0))
    elif f == 10:                   # the pose is there only after a few frames
        parts = {c.get_name(): c for c in state["actor"].get_components_by_class(unreal.SkeletalMeshComponent)}
        o, e, _ = unreal.SystemLibrary.get_component_bounds(parts["Face"])
        head = V(o.x, o.y, o.z + e.z - 14)
        rot = R(roll=0, pitch=-3, yaw=-90 - 18)
        pos = head + V(0, 0, -11) - unreal.MathLibrary.get_forward_vector(rot) * 125
        state["cam"].set_actor_location_and_rotation(pos, rot, False, True)
        ues.set_level_viewport_camera_info(pos, rot)
        unreal.log(f"[portret] {who}: head at {head}")
    elif f == (900 if state["i"] == 0 else 350):
        unreal.AutomationLibrary.take_high_res_screenshot(900, 1200, f"portret_{who}.png", camera=state["cam"])
        state["f"] = 2000
    elif f >= 2030:
        eas.destroy_actor(state["actor"])
        state.update(i=state["i"] + 1, f=-1)
    state["f"] += 1


handle = unreal.register_slate_post_tick_callback(tick)
