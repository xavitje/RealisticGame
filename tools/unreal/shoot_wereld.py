"""Stad stap 4: screenshots of /Game/Maps/Wereld after build_world_city.py, from fixed points in the stadsplan frame.

Run (editor, GUI; the lab task, because -ExecutePythonScript quits before any frame is drawn):
  python tools/unreal/run_ue.py wereld_shots "Wereld shots" "screenshots" --task wereld_shots --timeout 2400
Loads every World Partition actor (as build_world_city.py), then for each view puts the editor viewport there (no camera
actors kept: one temporary CineCamera is moved from view to view and removed, nothing is saved), lets Lumen and streaming settle and takes a 1920x1080 high-res screenshot
-> unreal/RealismLab/Saved/Screenshots/WindowsEditor/wereld_<name>.png, then quits.
With everything loaded the 1 GB Nanite streaming pool overflows and close fronts get coarse clusters (ragged windows):
for close shots add "--args=-dpcvars=r.Nanite.Streaming.StreamingPoolSize=2000" (the GPU allows at most 2048).
"""
import os
import time
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

MAP = "/Game/Maps/Wereld"
VIEWS = {                       # name: (eye, target) in stadsplan metres (x east, y north, z up)
    "lucht": ((900.0, -1350.0, 650.0), (-50.0, 50.0, 0.0)),            # aerial over the whole city
    "stadshart_politie": ((-650.0, 600.0, 70.0), (-850.0, 380.0, 0.0)),
    "haven_jachthaven": ((610.0, 990.0, 18.0), (590.0, 895.0, 0.0)),        # from the IJ, looking at the jetties
    "wijk_rand": ((-720.0, -150.0, 80.0), (-580.0, -50.0, 0.0)),        # where the Wijk meets the city (x = -600)
    "kerk": ((-140.0, -800.0, 45.0), (-200.0, -886.0, 12.0)),
    "parkeergarage": ((-855.0, 60.0, 25.0), (-855.0, -20.0, 8.0)),
    "tank_stad": ((835.0, 235.0, 40.0), (890.0, 294.0, 0.0)),
    "autosloop": ((620.0, -800.0, 30.0), (620.0, -876.0, 0.0)),
    "polder_sloot": ((-990.0, -420.0, 20.0), (-1150.0, -250.0, 0.0)),
    "jachthaven_boten": ((600.0, 945.0, 12.0), (610.0, 904.0, 0.0)),    # the moored boats from about 40 m
    "autosloop_terrein": ((618.0, -853.0, 14.0), (628.0, -876.0, 0.0)),   # the yard from about 25 m
}
# only on request (LAB_VIEWS): the Reguliersgracht in the Wijk from just above the water (floating leaves, zwemmen)
EXTRA = {
    "wijk_gracht": ((-3.0, 30.0, 3.0), (-2.0, 70.0, -1.07)),
    "wijk_gracht_laag": ((-6.0, 95.0, 1.2), (0.0, 60.0, -1.07)),
    # stad v2 step 6, binnenstad (wereld_stad2.py): street level at 1.7 m, plus one from the air
    "v2_lucht_binnenstad": ((-150.0, -1250.0, 380.0), (-500.0, -200.0, 0.0)),
    "v2_invulling": ((-766.0, 286.0, 1.7), (-753.5, 299.0, 7.0)),
    "v2_galerijflat": ((-277.2, -859.7, 1.7), (-261.7, -879.6, 5.0)),
    "v2_stadsplein": ((-820.0, 215.0, 1.7), (-900.0, 300.0, 5.0)),
    "v2_tram_gordel": ((109.5, -520.0, 1.7), (112.5, -620.0, 4.0)),   # on the tram line where it runs on the road
    "v2_kerk": ((-112.2, -849.4, 1.7), (-167.8, -872.2, 14.0)),        # from the street, ~30 m off (v2 plots)
    "v2_politie": ((-874.7, 501.0, 1.7), (-861.7, 442.0, 8.0)),
    "v2_parkeergarage": ((-935.4, -99.6, 1.7), (-887.6, -46.8, 8.0)),
    "v2_warenhuis": ((-166.1, 547.5, 1.7), (-121.2, 594.0, 8.0)),
    # wijk 2 test tiles (04-12): the park lake bank (-9_-6) and a street in the tuinstad (6_3, the street at y 372..386)
    "v2_nieuwbouw_test": ((-1357.0, -389.5, 1.7), (-1395.0, -377.0, 4.0)),   # wijk 3 test tile -14_-4, along the sidewalk
    "v2_meer_oever": ((-872.0, -513.0, 1.7), (-845.0, -570.0, -0.6)),
    "v2_tuinstad_test": ((615.0, 378.0, 1.7), (690.0, 392.0, 6.0)),
    "v2_riet_dichtbij": ((-886.5, -520.5, 1.7), (-890.0, -527.5, -0.4)),
}
# frames, not seconds: a heavy map runs at ~3 fps, so Nanite streaming and the high-res shot need more (LAB_SETTLE/LAB_AFTER)
SETTLE, AFTER = int(os.environ.get("LAB_SETTLE", 300)), int(os.environ.get("LAB_AFTER", 120))
# 04-12: and seconds too: at 3 fps 1500 frames did not stream the leaf/grass textures in (bare trees, wet lawn), at 12+ fps it did
SETTLE_S = float(os.environ.get("LAB_SETTLE_S", 240))
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if os.environ.get("LAB_VIEWS_JSON"):   # polder test tiles (05-12): views written by tools/city/polder_export.py
    import json
    EXTRA.update({k: (tuple(v[0]), tuple(v[1])) for k, v in
                  json.loads(pathlib.Path(os.environ["LAB_VIEWS_JSON"]).read_text(encoding="utf-8")).items()})
names = [n for n in VIEWS if not os.environ.get("LAB_VIEWS")] or [n for n in os.environ["LAB_VIEWS"].split(",") if n in {**VIEWS, **EXTRA}]
VIEWS.update(EXTRA)
state = dict(i=0, frame=-200)          # 200 drawn frames before the first view


PCG_LOCAL = []


def local_pcg(eye):
    """The polder grass round this view, as the player's runtime generation makes it (polder_pcg.py graphs and radii):
    the editor's runtime scheduler only ticks with an active editor viewport, which a scripted run does not have."""
    for a in PCG_LOCAL:
        eas.destroy_actor(a)
    PCG_LOCAL.clear()
    for kind, half in (("berm", 16000.0), ("wei", 4500.0), ("gazon", 3600.0), ("zode", 3600.0)):   # polder_pcg.KINDS radius
        a = eas.spawn_actor_from_class(unreal.PCGVolume, unreal.Vector(eye.x, eye.y, 0))
        a.set_actor_scale3d(unreal.Vector(half / 100, half / 100, 60))   # the brush is 200 cm; z +-60 m
        c = a.get_component_by_class(unreal.PCGComponent)
        c.set_graph(unreal.load_asset(f"/Game/PolderTegels/PCG/PG_Gras_{kind}"))
        c.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
        c.set_editor_property("is_component_partitioned", True)     # every hi-gen cell in the radius, as in game
        c.generate(True)
        PCG_LOCAL.append(a)


def ism_info(isms):
    i = next((i for i in isms if i.get_instance_count()), None)
    if not i:
        return None
    return (f"{i.get_editor_property('static_mesh').get_name()} visible {i.is_visible()} "
            f"cull {i.get_editor_property('instance_end_cull_distance')} "
            f"{[str(i.get_instance_transform(q, True)) for q in range(min(2, i.get_instance_count()))]}")


def tick(dt):
    global cam
    if cam is None:
        cam = False                  # load_level ticks Slate itself: no nested setup
        cam = setup()
        return
    if not cam:
        return
    n = unreal.SystemLibrary.get_frame_count()      # count drawn frames: while loading/compiling Slate ticks without one
    if n == state.get("last"):
        return
    state["last"] = n
    ts = state.setdefault("ts", [])          # drawn-frame times: fps over the last 120 frames before a shot
    ts.append(time.time())
    del ts[:-120]
    if state["i"] >= len(names):
        unreal.log_warning(f"[ue] wereld shots done: {names}")
        unreal.unregister_slate_post_tick_callback(handle)
        eas.destroy_actor(cam)
        unreal.SystemLibrary.quit_editor()
        return
    name = names[state["i"]]
    f = state["frame"]
    if f == 0:
        eye, tgt = VIEWS[name]
        rot = unreal.Vector(tgt[0] - eye[0], -(tgt[1] - eye[1]), tgt[2] - eye[2]).rotator()   # as build_grey_city CAMS
        cam.set_actor_location_and_rotation(bl.ue(eye), rot, False, False)
        ues.set_level_viewport_camera_info(bl.ue(eye), rot)
        if os.environ.get("LAB_PCG_LOCAL"):
            local_pcg(bl.ue(eye))
        if os.environ.get("LAB_PROFILE"):   # test: per-frame CPU/GPU times of this view to Saved/Profiling/CSV
            unreal.SystemLibrary.execute_console_command(None, "csvprofile start")
        state["t0"] = time.time()
    elif f == SETTLE // 2 and PCG_LOCAL and not state.get("regen"):
        state["regen"] = True        # again once the tiles' collision exists: the first view's rays can miss
        for a in PCG_LOCAL:
            a.get_component_by_class(unreal.PCGComponent).generate(True)
    elif f == SETTLE and time.time() - state["t0"] < SETTLE_S:
        return                       # hold at SETTLE (frame not counted on) until the seconds have passed too
    elif f == SETTLE:
        unreal.AutomationLibrary.take_high_res_screenshot(1920, 1080, f"wereld_{name}.png", camera=cam)   # without a camera nothing is written
        unreal.log_warning(f"[ue] shot {name} at frame {n}, {(len(ts) - 1) / max(ts[-1] - ts[0], 1e-3):.1f} fps")
        if os.environ.get("LAB_PROFILE"):
            unreal.SystemLibrary.execute_console_command(None, "csvprofile stop")
            unreal.SystemLibrary.execute_console_command(None, "profilegpu")      # one frame's GPU passes into the log
        for a in PCG_LOCAL:
            isms = a.get_components_by_class(unreal.InstancedStaticMeshComponent)
            unreal.log_warning(f"[ue] pcg local {a.get_component_by_class(unreal.PCGComponent).get_graph().get_name()}: "
                               f"{sum(i.get_instance_count() for i in isms)} instances in {len(isms)} ISMs, "
                               f"first {ism_info(isms)}")
        for a in PCG_LOCAL:
            c = a.get_component_by_class(unreal.PCGComponent)
            unreal.log_warning(f"[ue] pcg local {c.get_graph().get_name()}: in progress "
                               f"{c.get_editor_property('generation_in_progress')}, generated {c.get_editor_property('generated')}")
        if PCG_LOCAL:
            e = bl.ue(VIEWS[name][0])
            for dx in (-800, 0, 800):
                for dy in (-800, 0, 800):
                    s = unreal.Vector(e.x + dx, e.y + dy, 4000)
                    h = unreal.SystemLibrary.line_trace_single(cam, s, unreal.Vector(s.x, s.y, -4000),
                                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [],
                                                               unreal.DrawDebugTrace.NONE, True)
                    t = h.to_tuple() if h else None
                    if t and t[10]:
                        m = t[10].get_material_from_collision_face_index(t[13])
                        unreal.log_warning(f"[ue] probe {dx},{dy}: z {t[4].z:.1f} {t[9].get_actor_label()} tags {list(t[9].tags)}")
                    else:
                        unreal.log_warning(f"[ue] probe {dx},{dy}: no hit")
            hit = unreal.SystemLibrary.line_trace_single(cam, e, unreal.Vector(e.x, e.y, e.z - 5000),
                                                         unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
            unreal.log_warning(f"[ue] ground under {name}: {hit.to_tuple()[4] if hit else None} {hit.to_tuple()[9].get_actor_label() if hit and hit.to_tuple()[9] else None}")
    elif f >= SETTLE + AFTER:
        state["i"] += 1
        state["frame"] = -1
        state["regen"] = False
    state["frame"] += 1


def setup():
    """In the first tick, not at start-up: a level loaded before the editor UI exists gives no screenshots."""
    assert les.load_level(MAP), f"cannot load {MAP}"
    wpl = unreal.WorldPartitionBlueprintLibrary
    wpl.load_actors([d.guid for d in wpl.get_actor_descs()])      # only loaded actors render in the editor
    unreal.SystemLibrary.execute_console_command(None, "t.MaxFPS 0")
    unreal.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")   # shots: full mips, not a mid-stream state
    if os.environ.get("LAB_SETUP_PY"):   # test: a script that adds unsaved actors after the load (e.g. ocean_test.py)
        import runpy
        runpy.run_path(os.environ["LAB_SETUP_PY"], run_name="lab_setup")
    for cmd in filter(None, os.environ.get("LAB_CMDS", "").split(";")):   # test: extra console commands, e.g. r.Nanite 0
        unreal.SystemLibrary.execute_console_command(None, cmd)
    if os.environ.get("LAB_HIDE_V1"):   # test: hide the v1 city tiles (Stad_<k>), not saved; their bounds reach 0,0
        n = 0
        for a in eas.get_all_level_actors():
            if a.get_actor_label().startswith("Stad_") and "lab_stadtegel" in [str(t) for t in a.tags]:
                a.set_is_temporarily_hidden_in_editor(True)
                n += 1
        print(f"[shoot] LAB_HIDE_V1: {n} v1 tiles hidden", flush=True)
    hide = tuple(filter(None, os.environ.get("LAB_HIDE", "").split(",")))   # test: hide actors by label, e.g. rand_sloot
    if hide:
        hit = [a for a in eas.get_all_level_actors() if a.get_actor_label() in hide]
        for a in hit:
            a.set_is_temporarily_hidden_in_editor(True)
        print(f"[shoot] LAB_HIDE: {len(hit)} actors hidden", flush=True)
    radius = float(os.environ.get("LAB_RADIUS", 0)) * 100   # test: hide what is farther than R m from every view (as WP
    if radius:                                                # streaming does in game), so the 2 GB Nanite pool holds the close tiles
        eyes = [bl.ue(VIEWS[n][0]) for n in names]
        n = 0
        for a in eas.get_all_level_actors():
            if not isinstance(a, unreal.StaticMeshActor):
                continue
            o, e = a.get_actor_bounds(False)
            if all(max(abs(p.x - o.x) - e.x, 0) ** 2 + max(abs(p.y - o.y) - e.y, 0) ** 2 > radius ** 2 for p in eyes):
                a.set_is_temporarily_hidden_in_editor(True)
                n += 1
        print(f"[shoot] LAB_RADIUS: {n} far actors hidden", flush=True)
    if os.environ.get("LAB_EXPO"):      # exposure test without touching the map's PPV (EV offset, e.g. -1)
        unreal.SystemLibrary.execute_console_command(None, f"r.ExposureOffset {float(os.environ['LAB_EXPO'])}")
    c = eas.spawn_actor_from_class(unreal.CineCameraActor, unreal.Vector(0, 0, 0))
    cc = c.get_cine_camera_component()
    cc.set_editor_property("current_focal_length", 24.0)
    fb = cc.filmback
    fb.sensor_width, fb.sensor_height = 36.0, 20.25       # 16:9 as the grey city cameras
    cc.set_editor_property("filmback", fb)
    return c


eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cam = None
handle = unreal.register_slate_post_tick_callback(tick)
