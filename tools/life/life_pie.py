"""Niveau 8 (leven): Play-test of the living district (Rafi: always a Play test, not only editor shots).

Starts Play-In-Editor on /Game/Maps/Wijk, puts the player at fixed street-level spots (eye height 1.70 m), lets the
sequence run, measures fps per spot (average and 1 % low from the frame times) and takes a 1920x1080 game screenshot.
Writes Saved/life_fps.json; screenshots in Saved/Screenshots/. Run: tools/unreal/run_ue.py ... --task life_pie
"""
import json
import math
import os

import unreal

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
# (name, eye position m, look-at m): scene metres as in build_district.CAMS
SPOTS = [
    ("regulier_kade", (-19.1, 81.8, 1.70), (-6.5, 30.0, 1.5)),
    ("herengracht", (-61.2, 119.4, 1.70), (-160.0, 150.0, 1.5)),
    ("keizersgracht", (40.0, 10.0, 1.70), (140.0, 40.0, 1.5)),
    ("prinsengracht", (19.2, -119.6, 1.70), (-90.0, -100.0, 1.5)),
]
# then the first spot again with the people hidden, and with all life hidden: where do the milliseconds go?
RUNS = [(s, "alles") for s in SPOTS] + [(("mensen", None, None), "alles"), (SPOTS[1], "zonder_mensen"), (SPOTS[1], "zonder_leven")]
state = dict(f=0, i=-1, t=0, dts=[], out={})


def set_mode(world, mode):
    for a in unreal.GameplayStatics.get_all_actors_with_tag(world, "leven"):
        person = a.get_class().get_name().startswith("BP_")
        hide = mode == "zonder_leven" or (mode == "zonder_mensen" and person)
        a.set_actor_hidden_in_game(hide)
        if hide:
            a.set_actor_tick_enabled(False)
            for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
                c.set_component_tick_enabled(False)
        elif person and os.environ.get("LAB_PIE_EXP"):   # M0 experiments: which part of a person costs the frame time
            exp = os.environ["LAB_PIE_EXP"]
            body = next((c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Body"), None)
            for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
                if c.get_name() == "Face" and exp == "face_leader":
                    c.set_leader_pose_component(body)
                if c.get_name() == "Face" and exp == "face_off":
                    c.set_component_tick_enabled(False)
            if exp == "groom_off":
                for g in a.get_components_by_class(unreal.GroomComponent):
                    g.set_component_tick_enabled(False)
                    g.set_visibility(False)


def ue(p):
    return unreal.Vector(p[0] * 100.0, -p[1] * 100.0, p[2] * 100.0)


def place(world, spot):
    _, eye, at = spot
    if eye is None:   # "mensen": stand 18 m ahead of the walker (about 7 m away at the screenshot) nearest to the start, looking at the people
        start = ue((-11.0, 70.0, 0.0))
        ppl = [a for a in unreal.GameplayStatics.get_all_actors_with_tag(world, "leven")
               if a.get_class().get_name().startswith("BP_")]
        a = min(ppl, key=lambda x: (x.get_actor_location() - start).length())
        body = [c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().lower() == "body"][0]
        f = body.get_right_vector()
        p = a.get_actor_location()
        e = unreal.Vector(p.x + f.x * 1800 + f.y * 150, p.y + f.y * 1800 - f.x * 150, p.z)
        eye = (e.x / 100, -e.y / 100, p.z / 100 + 1.7)
        at = (p.x / 100, -p.y / 100, p.z / 100 + 1.2)
    pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
    ctrl = unreal.GameplayStatics.get_player_controller(world, 0)
    e, a = ue(eye), ue(at)
    yaw = math.degrees(math.atan2(a.y - e.y, a.x - e.x))
    pitch = math.degrees(math.atan2(a.z - e.z, math.hypot(a.x - e.x, a.y - e.y)))
    if pawn:
        pawn.set_actor_location(unreal.Vector(e.x, e.y, e.z - 70.0), False, True)   # capsule centre below the eyes
    if ctrl:
        ctrl.set_control_rotation(unreal.Rotator(0, pitch, yaw))


def facing_check(world, phase):
    """Rafi (28-11): walkers moved sideways. Every moving person must look where it goes: the toes (foot_l -> ball_l)
    within 40 degrees of the direction of travel; every driving car's nose (+X) within 20 degrees."""
    acts = unreal.GameplayStatics.get_all_actors_with_tag(world, "leven")
    if phase == 0:
        state["pos"] = {a.get_path_name(): a.get_actor_location() for a in acts}
        return
    bad, n = [], 0
    for a in acts:
        p0 = state["pos"].get(a.get_path_name())
        if p0 is None:
            continue
        p1 = a.get_actor_location()
        mv = unreal.Vector(p1.x - p0.x, p1.y - p0.y, 0)
        if mv.length() < 15:          # standing still (or parked): nothing to compare
            continue
        mv = mv.normal()
        if a.get_class().get_name().startswith("BP_"):
            body = [c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().lower() == "body"]
            if not body:
                continue
            # the body mesh faces its component's +Y (MetaHuman); the toe bones were tried first, but people off screen
            # keep a stale pose and gave a random 130-degree error in some runs
            f = body[0].get_right_vector()
            limit = 30.0
        elif isinstance(a, unreal.StaticMeshActor) and "_body" in a.static_mesh_component.static_mesh.get_name():
            f = a.get_actor_forward_vector()
            limit = 20.0
        else:
            continue
        f = unreal.Vector(f.x, f.y, 0).normal()
        ang = math.degrees(math.acos(max(-1.0, min(1.0, f.x * mv.x + f.y * mv.y))))
        n += 1
        if ang > limit:
            bad.append((a.get_actor_label(), round(ang)))
    state["out"]["facing"] = dict(checked=n, wrong=len(bad), examples=bad[:8])
    log = unreal.log_warning if bad else unreal.log
    log(f"[ue] leven play facing: {n} moving checked, {len(bad)} wrong {bad[:5]}")


def tick(dt):
    state["f"] += 1
    f = state["f"]
    if f == 30:
        les.editor_request_begin_play()
        return
    if f < 400:          # let shaders, streaming and the sequence settle
        return
    w = unreal.EditorLevelLibrary.get_game_world()
    if not w:
        return
    if state["i"] == -1 or state["t"] >= 330:
        if state["i"] == -1:   # M0 experiments: LAB_PIE_CMDS="r.SkeletalMeshLODBias 2;r.ScreenPercentage 66.7"
            for cmd in filter(None, os.environ.get("LAB_PIE_CMDS", "").split(";")):
                unreal.SystemLibrary.execute_console_command(w, cmd)
                unreal.log(f"[ue] leven play cmd: {cmd}")
            state["out"]["viewport"] = list(unreal.WidgetLayoutLibrary.get_viewport_size(w).to_tuple())
            state["out"]["cmds"] = os.environ.get("LAB_PIE_CMDS", "")
        if state["i"] >= 0:
            dts = sorted(state["dts"][60:])           # skip the frames right after the jump
            spot, mode = RUNS[state["i"]]
            name = f"{spot[0]}_{mode}"
            pawn = unreal.GameplayStatics.get_player_pawn(w, 0)
            pz = pawn.get_actor_location().z / 100.0 if pawn else None
            if dts:
                avg = len(dts) / sum(dts)
                low = 1.0 / dts[int(len(dts) * 0.99) - 1]
                state["out"][name] = dict(fps=round(avg, 1), low1=round(low, 1), frames=len(dts), pawn_z=pz)
                unreal.log(f"[ue] leven play {name}: {avg:.0f} fps, 1% low {low:.0f}, pawn z {pz}")
        state["i"] += 1
        state["t"], state["dts"] = 0, []
        if state["i"] >= len(RUNS):
            path = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()) + "life_fps.json"
            with open(path, "w") as fh:
                json.dump(state["out"], fh, indent=1)
            acts = unreal.GameplayStatics.get_all_actors_with_tag(w, "leven")
            unreal.log(f"[ue] leven play: {len(acts)} life actors in the game world -> {path}")
            les.editor_request_end_play()
            unreal.unregister_slate_post_tick_callback(h)
            unreal.SystemLibrary.quit_editor()
            return
        set_mode(w, RUNS[state["i"]][1])
        place(w, RUNS[state["i"]][0])
        return
    state["t"] += 1
    state["dts"].append(dt)
    if state["i"] == 0 and state["t"] in (100, 108):   # 0.27 s: short enough that nobody turns a corner meanwhile
        facing_check(w, 0 if state["t"] == 100 else 1)
    if state["t"] == 200 and state["i"] == 0:      # where does the video memory go? (Saved/Profiling/MemReports)
        for cmd in ("memreport -full", "rhi.DumpResourceMemory 40", "r.Nanite.ShowStats 1"):
            unreal.SystemLibrary.execute_console_command(w, cmd)
    if state["i"] == 1 and state["t"] in (60, 260):   # game thread / render thread / GPU times (Saved/Profiling/CSV)
        unreal.SystemLibrary.execute_console_command(w, "csvprofile start" if state["t"] == 60 else "csvprofile stop")
    if state["t"] == 300:
        unreal.SystemLibrary.execute_console_command(w, "HighResShot 1920x1080")


h = unreal.register_slate_post_tick_callback(tick)
