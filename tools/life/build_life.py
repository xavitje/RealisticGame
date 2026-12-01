"""Niveau 8 (leven): put the planned life (assets/life/<area>/life.json, tools/life/plan_life.py) into /Game/Maps/Wijk.

GUI editor task (Saved/lab_task.txt = "life", via tools/unreal/run_ue.py --task life). Everything that moves is driven by
one Level Sequence (/Game/Life/SEQ_Leven) that plays on its own and loops in Play: every walker walks one lap of its
lane and that lap repeats forever (keys with cycle extrapolation), so there is no logic to run and nothing to drift.
Heights come from line traces on the district itself (bridges, stoops, kerbs). Re-running deletes the previous life
first (actors tagged "leven").
"""
import json
import math
import pathlib
import random

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
AREA = "grachtengordel_oost"
LIFE = json.loads((ROOT / "assets" / "life" / AREA / "life.json").read_text())
LANES = json.loads((ROOT / "assets" / "life" / AREA / "lanes.json").read_text())["lanes"]
FPS = 30
HOUR = 3600 * FPS
TAG = "leven"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary
rng = random.Random(8)

IDLE = "/MetaHumanCharacter/Optional/Animation/TemplateAnimations/Technical_Loops/Idle/mhc_mh001_fmn_b_idle"
FEMALE = {"Anne", "Anne_Heist", "Anne_Undercover", "Anne_Missie", "Sanne", "Lotte", "Fatima", "Ineke", "Mila"}
WALK = {"m": "/Game/Anim/Pieter/M_Relaxed_Walk_Loop_F_Pieter", "f": "/Game/Anim/Anne/M_Relaxed_Walk_Loop_F_Anne"}
MH_YAW = -90.0       # a MetaHuman faces the actor's +Y: without this the walkers moved sideways (Rafi's Play test)
WALK_SPEED = 144.0   # cm/s of the relaxed walk loop (measured in round 2 with scene.walk_speed)
STAND = {"idle": [IDLE], "window": ["am_Stand_Idle_03_LookAround"], "phone": ["am_Stand_Idle_06_ScratchArm",
                                                                         "am_Stand_Conv_Talk_05_Generic"]}
PAINT = [(0.01, 0.01, 0.012), (0.05, 0.05, 0.055), (0.35, 0.36, 0.37), (0.75, 0.75, 0.73), (0.02, 0.04, 0.12),
         (0.18, 0.02, 0.02), (0.12, 0.15, 0.18), (0.40, 0.34, 0.25)]   # black, anthracite, silver, white, navy, ...


def log(msg):
    unreal.log(f"[ue] leven: {msg}")


def ue(x, y, z):
    return unreal.Vector(x * 100.0, -y * 100.0, z * 100.0)


def ue_yaw(deg):
    return -deg   # scene yaw is counter-clockwise from +X with +Y north; Unreal flips Y


# ------------------------------------------------------------------------------------------------------------ ground
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


# Heights come from tools/life/heights.py via plan_life.py (life.json): Unreal traces only hit the water planes.
HZ = {}
for _k, _zs in LIFE["lane_z"].items():
    for (_x, _y), _z in zip(LANES[int(_k)]["pts"], _zs):
        HZ[(round(_x, 2), round(_y, 2))] = _z
for _s in LIFE["standers"] + LIFE["parked"]:
    HZ[(round(_s["x"], 2), round(_s["y"], 2))] = _s["z"]
for _c in LIFE["drivers"]:
    for (_x, _y), _z in zip(_c["loop"], _c["loop_z"]):
        HZ[(round(_x, 2), round(_y, 2))] = _z
for _g in LIFE["birds"]["pigeons"]:
    for _p in _g:
        HZ[(round(_p[0], 2), round(_p[1], 2))] = _p[3]


def ground(x, y):
    """Height (m) of the walkable surface at a planned point; None over water."""
    return HZ.get((round(x, 2), round(y, 2)))


# ------------------------------------------------------------------------------------------------------------ assets
def import_fbx(src, dest, name, skeletal=False, skeleton=None):
    path = f"{dest}/{name}"
    # reuse only while the source file is the one imported last time (29-11: the rescaled Sprinter was skipped and
    # stayed 3.55 m long; the asset's own date is no guide, lean() re-saves it): sources recorded in Saved/life_imports.json
    rec_file = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "life_imports.json"
    rec = json.loads(rec_file.read_text()) if rec_file.exists() else {}
    st = pathlib.Path(src).stat()
    stamp = f"{st.st_size}:{int(st.st_mtime)}"
    if eal.does_asset_exist(path) and rec.get(path) == stamp:
        return unreal.load_asset(path)
    if skeletal and eal.does_directory_exist(dest):
        eal.delete_directory(dest)        # a previous (failed) import left differently named assets
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(src), dest, name
    t.automated, t.save, t.replace_existing = True, True, True
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_materials, o.import_textures = True, True, True
    o.import_as_skeletal = skeletal
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH if skeletal else unreal.FBXImportType.FBXIT_STATIC_MESH
    if skeletal:
        o.import_animations = True
        if skeleton:
            o.skeleton = skeleton
    else:
        o.static_mesh_import_data.combine_meshes = True
        o.static_mesh_import_data.build_nanite = True
        o.static_mesh_import_data.generate_lightmap_u_vs = False
    t.options = o
    tools.import_asset_tasks([t])
    a = unreal.load_asset(path)
    if not a and skeletal:   # Interchange names a skeletal mesh after the FBX object, not destination_name
        reg = unreal.AssetRegistryHelpers.get_asset_registry()
        sk = [x for x in reg.get_assets_by_path(dest, recursive=False) if str(x.asset_class_path.asset_name) == "SkeletalMesh"]
        a = sk[0].get_asset() if sk else None
    assert a, f"import failed: {src}"
    rec[path] = stamp
    rec_file.write_text(json.dumps(rec, indent=1))
    return a


def master(name, build):
    path = f"/Game/Life/Materials/{name}"
    if eal.does_asset_exist(path):
        m = unreal.load_asset(path)
        if mel.get_num_material_expressions(m) > 0:
            return m
        eal.delete_asset(path)          # half-made by a failed run
    m = tools.create_asset(name, "/Game/Life/Materials", unreal.Material, unreal.MaterialFactoryNew())
    build(m)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def const(m, val, x, y):
    n = mel.create_material_expression(m, unreal.MaterialExpressionConstant, x, y)
    n.set_editor_property("r", val)
    return n


def car_paint(m):
    c = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -400, 0)
    c.set_editor_property("parameter_name", "Color")
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(const(m, 0.35, -400, 200), "", unreal.MaterialProperty.MP_METALLIC)
    mel.connect_material_property(const(m, 0.22, -400, 300), "", unreal.MaterialProperty.MP_ROUGHNESS)


def simple(base, metal, rough):
    def build(m):
        c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0)
        c.set_editor_property("constant", unreal.LinearColor(*base, 1))
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(const(m, metal, -400, 200), "", unreal.MaterialProperty.MP_METALLIC)
        mel.connect_material_property(const(m, rough, -400, 300), "", unreal.MaterialProperty.MP_ROUGHNESS)
    return build


def glass(m):
    # opaque, dark and glossy: translucent sections cannot be drawn by Nanite (fallback mesh per car, 15 fps)
    c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0)
    c.set_editor_property("constant", unreal.LinearColor(0.01, 0.012, 0.014, 1))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(const(m, 0.05, -400, 200), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(const(m, 0.5, -400, 400), "", unreal.MaterialProperty.MP_SPECULAR)


MATS = {}


def materials():
    MATS["paint"] = master("M_CarPaint", car_paint)
    MATS["glass"] = master("M_CarGlassOpaque", glass)
    MATS["rubber"] = master("M_Rubber", simple((0.025, 0.025, 0.025), 0.0, 0.85))
    MATS["metal"] = master("M_Chrome", simple((0.75, 0.75, 0.75), 1.0, 0.12))
    MATS["plastic"] = master("M_BlackPlastic", simple((0.02, 0.02, 0.02), 0.0, 0.55))
    MATS["paints"] = []
    for i, col in enumerate(PAINT):
        path = f"/Game/Life/Materials/MI_CarPaint_{i}"
        if eal.does_asset_exist(path):
            mi = unreal.load_asset(path)
        else:
            mi = tools.create_asset(f"MI_CarPaint_{i}", "/Game/Life/Materials", unreal.MaterialInstanceConstant,
                                    unreal.MaterialInstanceConstantFactoryNew())
            mi.set_editor_property("parent", MATS["paint"])
        mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(*col, 1))
        eal.save_loaded_asset(mi)
        MATS["paints"].append(mi)


SLOT_RULES = [("glass|window|windsh|windscreen|vidro", "glass"), ("tire|tyre|pneu|rubber", "rubber"),
              ("chrome|rim|roda|alu|metal", "metal"), ("paint|carroceria|shell|body", "paint"),
              ("trim|plastic|black|under|baixo", "plastic")]
KEEP = "light|lamp|plate|kenteken|signal|reflector|emiss"


def slot_kind(name):
    import re
    n = name.lower()
    if re.search(KEEP, n):
        return None
    for rx, kind in SLOT_RULES:
        if re.search(rx, n):
            return kind
    return None


CAR = {}


def lean(sm):
    """Small moving things need no mesh distance field (Lumen/shadows of the district already have theirs): saves
    video memory, which ran out in the first Play test."""
    ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    try:
        bs = ses.get_lod_build_settings(sm, 0)
        if bs.get_editor_property("distance_field_resolution_scale") == 0.0:
            # already lean: setting the build settings again rebuilt the mesh and left stray stretched triangles in
            # every reused car (M2 30-11: a fresh import measured right, each later life build stretched the cars)
            return
        bs.set_editor_property("distance_field_resolution_scale", 0.0)
        ses.set_lod_build_settings(sm, 0, bs)
        eal.save_loaded_asset(sm)
    except Exception as e:
        log(f"no build settings for {sm.get_name()}: {e}")


def exposure():
    """Rafi (28-11): the shadow side was very dark, then (auto exposure, limits 11.5-14) far too bright: this project
    reads the auto-exposure limits as luminance in cd/m2, not as EV100. A fixed EV100 13.3 (+0.7) left views into the
    shade at a mean of 27-33 of 255 (tools/life/check_exposure.py). Now auto exposure like the eye, limited to
    EV100 12.2-17.0 (shade view 120-140 at 11.8, sunlit 192-215 at 14.0), written as luminance: L = 0.125 * 2^EV (12.5/100 calibration)."""
    lum = lambda ev: 0.125 * 2.0 ** ev   # noqa: E731
    for v in eas.get_all_level_actors():
        # only the district's own (unbound) volume: rooms with their own light keep theirs (museum, base; stad thread 1-12)
        if isinstance(v, unreal.PostProcessVolume) and v.get_editor_property("unbound"):
            s = v.settings
            for k, val in dict(override_auto_exposure_method=True, auto_exposure_method=unreal.AutoExposureMethod.AEM_HISTOGRAM,
                               override_auto_exposure_apply_physical_camera_exposure=True,
                               auto_exposure_apply_physical_camera_exposure=False,
                               override_auto_exposure_bias=True, auto_exposure_bias=-1.0,   # -1 stop: sunlit views were at 182-206 of 255
                               override_auto_exposure_min_brightness=True, auto_exposure_min_brightness=lum(12.2),
                               override_auto_exposure_max_brightness=True, auto_exposure_max_brightness=lum(17.0),
                               override_auto_exposure_speed_up=True, auto_exposure_speed_up=2.0,
                               override_auto_exposure_speed_down=True, auto_exposure_speed_down=1.0).items():
                s.set_editor_property(k, val)
            v.set_editor_property("settings", s)
            log(f"exposure: auto EV100 12.2-17.0 ({lum(12.2):.0f}-{lum(17.0):.0f} cd/m2) on {v.get_actor_label()}")


def cars():
    for name in LIFE["cars"]:
        d = ROOT / "assets" / "life" / "cars" / name
        info = json.loads((d / "car.json").read_text())
        dest = f"/Game/Life/CarsLean/{name}"   # new folder: deleting the old imports could open a blocking dialog
        full = import_fbx(d / "full.fbx", dest, f"SM_{name}_full")   # parked: one actor per car, wheels included
        lean(full)
        fslots = [(i, slot_kind(str(s.material_slot_name))) for i, s in enumerate(full.static_materials)]
        CAR[name] = dict(info=info, full=full, fslots=fslots, slots=fslots)
        if info.get("parked_only"):           # no separate wheels in the model: it can only be parked
            log(f"car {name}: parked only, {len(fslots)} slots")
            continue
        body = import_fbx(d / "body.fbx", dest, f"SM_{name}_body")
        wl = import_fbx(d / "wheel_l.fbx", dest, f"SM_{name}_wheel_l")
        wr = import_fbx(d / "wheel_r.fbx", dest, f"SM_{name}_wheel_r")
        for m in (body, wl, wr):
            lean(m)
        slots = [(i, slot_kind(str(s.material_slot_name))) for i, s in enumerate(body.static_materials)]
        wslots = [(i, slot_kind(str(s.material_slot_name))) for i, s in enumerate(wl.static_materials)]
        CAR[name].update(body=body, wl=wl, wr=wr, slots=slots, wslots=wslots)
        log(f"car {name}: {len(slots)} slots, kinds {sorted({k for _, k in slots if k})}")


def dress(comp, slots, paint):
    for i, kind in slots:
        if kind == "paint":
            comp.set_material(i, MATS["paints"][paint])
        elif kind:
            comp.set_material(i, MATS[kind])


def spawn_car(name, x, y, z, yaw, paint, folder):
    c = CAR[name]
    a = eas.spawn_actor_from_object(c["body"], ue(x, y, z), unreal.Rotator(0, 0, ue_yaw(yaw)))
    dress(a.static_mesh_component, c["slots"], paint)
    a.tags = [TAG]
    a.set_folder_path(folder)
    wheels = []
    for corner, hub in c["info"]["hubs"].items():
        mesh = c["wl"] if corner in ("FL", "RL") else c["wr"]
        w = eas.spawn_actor_from_object(mesh, unreal.Vector(0, 0, 0), unreal.Rotator())
        dress(w.static_mesh_component, c["wslots"], paint)
        w.attach_to_actor(a, "", unreal.AttachmentRule.KEEP_RELATIVE, unreal.AttachmentRule.KEEP_RELATIVE,
                          unreal.AttachmentRule.KEEP_RELATIVE, False)
        w.set_actor_relative_location(unreal.Vector(hub[0] * 100, -hub[1] * 100, hub[2] * 100), False, False)
        w.tags = [TAG]
        w.set_folder_path(folder)
        wheels.append(w)
    return a, wheels


# ------------------------------------------------------------------------------------------------------- sequencer
def new_sequence():
    path = "/Game/Life/SEQ_Leven"
    if eal.does_asset_exist(path):
        # reuse and empty it: the saved level still references it, so deleting fails and creating a new one opened
        # an "Overwrite Existing Object" dialog that blocked the unattended run (Rafi, 28-11)
        seq = unreal.load_asset(path)
        for b in list(seq.get_bindings()):
            b.remove()
    else:
        seq = tools.create_asset("SEQ_Leven", "/Game/Life", unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(FPS, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(HOUR)
    return seq


def transform_keys(seq, actor, keys, scale=1.0, yaw_offset=0.0):
    """keys = [(frame, x, y, z, yaw)] for one lap (first == last position); cycles forever."""
    b = seq.add_possessable(actor)
    tr = b.add_track(unreal.MovieScene3DTransformTrack)
    sec = tr.add_section()
    sec.set_start_frame_bounded(False)
    sec.set_end_frame_bounded(False)
    ch = {str(c.get_editor_property("channel_name")): c for c in sec.get_all_channels()}
    lx, ly, lz, ry = ch["Location.X"], ch["Location.Y"], ch["Location.Z"], ch["Rotation.Z"]
    for n in ("Scale.X", "Scale.Y", "Scale.Z"):
        ch[n].set_default(scale)
    for n in ("Rotation.X", "Rotation.Y"):
        ch[n].set_default(0.0)
    prev = None
    for f, x, y, z, yaw in keys:
        if prev is not None:              # unwrap: never spin the long way round between two keys
            while yaw - prev > 180:
                yaw -= 360
            while yaw - prev < -180:
                yaw += 360
        prev = yaw
        fn = unreal.FrameNumber(int(f))
        lx.add_key(fn, x * 100.0, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
        ly.add_key(fn, -y * 100.0, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
        lz.add_key(fn, z * 100.0, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
        ry.add_key(fn, ue_yaw(yaw) + yaw_offset, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
    turns = round((keys[-1][4] - keys[0][4]) / 360.0) if keys else 0
    for c in (lx, ly, lz):
        c.set_pre_infinity_extrapolation(unreal.RichCurveExtrapolation.RCCE_CYCLE)
        c.set_post_infinity_extrapolation(unreal.RichCurveExtrapolation.RCCE_CYCLE)
    # a closed lap turns 360 degrees in total: cycle with offset keeps the heading continuous across the seam
    mode = unreal.RichCurveExtrapolation.RCCE_CYCLE_WITH_OFFSET if turns else unreal.RichCurveExtrapolation.RCCE_CYCLE
    ry.set_pre_infinity_extrapolation(mode)
    ry.set_post_infinity_extrapolation(mode)
    return b


def spin_keys(seq, actor, period_frames, axis="Rotation.Y", turn=-360.0):
    b = seq.add_possessable(actor)
    tr = b.add_track(unreal.MovieScene3DTransformTrack)
    sec = tr.add_section()
    sec.set_start_frame_bounded(False)
    sec.set_end_frame_bounded(False)
    ch = {str(c.get_editor_property("channel_name")): c for c in sec.get_all_channels()}
    loc = actor.get_editor_property("root_component").get_editor_property("relative_location")
    for n, v in (("Location.X", loc.x), ("Location.Y", loc.y), ("Location.Z", loc.z), ("Scale.X", 1.0),
                 ("Scale.Y", 1.0), ("Scale.Z", 1.0), ("Rotation.X", 0.0), ("Rotation.Z", 0.0)):
        ch[n].set_default(v)
    r = ch[axis]
    r.add_key(unreal.FrameNumber(0), 0.0, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
    r.add_key(unreal.FrameNumber(max(1, int(period_frames))), turn, interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
    r.set_pre_infinity_extrapolation(unreal.RichCurveExtrapolation.RCCE_CYCLE_WITH_OFFSET)
    r.set_post_infinity_extrapolation(unreal.RichCurveExtrapolation.RCCE_CYCLE_WITH_OFFSET)


def anim_section(seq, comp, anim, rate=1.0, offset_s=0.0):
    b = seq.add_possessable(comp)
    tr = b.add_track(unreal.MovieSceneSkeletalAnimationTrack)
    sec = tr.add_section()
    sec.set_range(0, HOUR)
    p = sec.get_editor_property("params")
    p.set_editor_property("animation", anim)
    if abs(rate - 1.0) > 1e-3:
        try:   # 5.8: PlayRate became a MovieSceneTimeWarpVariant; a plain float is refused
            p.set_editor_property("play_rate", rate)
        except TypeError:
            pass
    p.set_editor_property("first_loop_start_frame_offset", unreal.FrameNumber(int(offset_s * FPS)))
    sec.set_editor_property("params", p)


# ------------------------------------------------------------------------------------------------------------ people
def person(naam, loc, yaw, folder):
    bp = unreal.load_asset(f"/Game/MetaHumans/{naam}/BP_{naam}")
    assert bp, f"missing MetaHuman {naam}"
    a = eas.spawn_actor_from_object(bp, loc, unreal.Rotator(0, 0, yaw))
    a.tags = [TAG]
    a.set_folder_path(folder)
    # Hair strands cost 9.9 GB of video memory for 185 people in Play test 3 (memreport: "Hair" 58 % of all GPU
    # memory, the card has 8 GB, fps dropped to 8). Passers-by get hair cards instead of strands (GroomComponent.use_cards)
    # and no peach fuzz / eyelash strands, which are invisible beyond a few metres anyway.
    for g in a.get_components_by_class(unreal.GroomComponent):
        g.set_enable_simulation(False)
        n = g.get_name().lower()
        if "fuzz" in n or "eyelash" in n:
            g.set_editor_property("groom_asset", None)
        else:
            g.set_editor_property("use_cards", True)
    for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
        # people behind you or behind a house do not need their bones updated (update-rate optimisation and switching
        # off the post-process graphs saved nothing and turned 84 of 113 walkers' feet the wrong way: not used)
        c.set_editor_property("visibility_based_anim_tick_option",
                              unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
    body = next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name().lower() == "body")
    # Play test 5 (csvprofile): animation took 11.9 of 31 ms on the game thread, mostly the face rigs. A passer-by's
    # face follows the body's head and neck bones (leader pose) instead of running its own face rig: neutral face.
    for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
        if c.get_name().lower() == "face":
            c.set_leader_pose_component(body)
    return a, body


def lane_keys(lane, start, speed, direction, z_cache):
    pts = lane["pts"] if direction > 0 else lane["pts"][::-1]
    n = len(pts)
    k0 = int((start / lane["length"]) * n) % n
    order = [pts[(k0 + i) % n] for i in range(0, n, 2)] + [pts[k0]]
    keys, d = [], 0.0
    for i, (x, y) in enumerate(order):
        if i:
            px, py = order[i - 1]
            d += math.hypot(x - px, y - py)
        nx, ny = order[min(i + 1, len(order) - 1)] if i < len(order) - 1 else order[1]
        cx, cy = (nx - x, ny - y) if i < len(order) - 1 else (order[1][0] - x, order[1][1] - y)
        yaw = math.degrees(math.atan2(cy, cx))
        key = (round(x, 1), round(y, 1))
        if key not in z_cache:
            z_cache[key] = ground(x, y)
        z = z_cache[key]
        keys.append([d / speed * FPS, x, y, z, yaw])
    # fill unknown heights (no hit) from neighbours; a lap without any hit is dropped
    known = [k[3] for k in keys if k[3] is not None]
    if not known:
        return None
    last = known[0]
    for k in keys:
        if k[3] is None:
            k[3] = last
        last = k[3]
    keys[-1][3] = keys[0][3]
    return keys


def base_person(naam):
    return naam.split("_")[0]     # Pieter_Heist walks like Pieter: same body


def own_anim(naam, clip, fallback):
    """The clip retargeted to this person's own body (tools/people/retarget.py, LAB_PEOPLE=...). Rafi 28-11: with
    Pieter's or Anne's walk on other bodies the arms and torso went crooked ("alien"), the bone lengths did not fit."""
    b = base_person(naam)
    a = unreal.load_asset(f"/Game/Anim/{b}/{clip}_{b}")
    if not a:
        log(f"no own {clip} for {b}, using {fallback.get_name() if fallback else None}")
    return a or fallback


def walk_speed(anim, bone="foot_l"):
    """cm/s of a walk clip: how fast the planted foot slides back (from tools/people/scene.py)."""
    n, length = 120, anim.get_play_length()
    opts = unreal.AnimPoseEvaluationOptions()
    pts = []
    for i in range(n + 1):
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, length * i / n, opts)
        pts.append(unreal.AnimPoseExtensions.get_bone_pose(pose, bone, unreal.AnimPoseSpaces.WORLD).translation)
    root = [unreal.AnimPoseExtensions.get_bone_pose(unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, tt, opts), "root",
            unreal.AnimPoseSpaces.WORLD).translation for tt in (0.0, length)]
    moved = math.hypot(root[1].x - root[0].x, root[1].y - root[0].y)
    if moved > 10.0:   # root-motion clip (the GASP relaxed walk): the root carries the travel
        return moved / length
    zmin = min(p.z for p in pts)
    v = sorted(math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].y - pts[i].y) / (length / n)
               for i in range(n) if pts[i].z < zmin + 2.0)
    return v[len(v) // 2] if v else WALK_SPEED


def walkers(seq):
    z_cache = {}
    walk = {s: unreal.load_asset(p) for s, p in WALK.items()}
    assert all(walk.values()), "walk animations missing (copy from MensenLab)"
    speeds = {}
    made = 0
    for i, w in enumerate(LIFE["walkers"]):
        lane = LANES[w["lane"]]
        # everybody at the walk clip's own speed: 5.8 refuses a float play rate, and a faster lap than the feet would
        # slide (same speed on a lane still means nobody walks through anybody)
        sex = "f" if w["person"] in FEMALE else "m"
        clip = own_anim(w["person"], "M_Relaxed_Walk_Loop_F", walk[sex])
        if clip.get_path_name() not in speeds:
            speeds[clip.get_path_name()] = walk_speed(clip)
            log(f"walk {clip.get_name()}: {speeds[clip.get_path_name()]:.0f} cm/s")
            assert 100 < speeds[clip.get_path_name()] < 180, f"walk speed of {clip.get_name()} not human"
        w["speed"] = speeds[clip.get_path_name()] / 100.0     # the lap at the clip's own pace: no sliding feet
        keys = lane_keys(lane, w["start"], w["speed"], w["dir"], z_cache)
        if not keys:
            continue
        f, x, y, z, yaw = keys[0]
        a, body = person(w["person"], ue(x, y, z), ue_yaw(yaw) + MH_YAW, "Leven/Lopers")
        transform_keys(seq, a, keys, yaw_offset=MH_YAW)
        anim_section(seq, body, clip, offset_s=rng.uniform(0, 1.2))
        made += 1
        if made % 20 == 0:
            log(f"walkers {made}")
    log(f"walkers placed: {made}")


def standers(seq):
    anims = {}
    for kind, names in STAND.items():
        for nm in names:
            for sex, who in (("m", "Pieter"), ("f", "Anne")):
                p = nm if nm.startswith("/") else f"/Game/Anim/{who}/{nm}_{who}"
                anims.setdefault((kind, sex), []).append(unreal.load_asset(p))
    for s in LIFE["standers"]:
        z = ground(s["x"], s["y"])
        if z is None:
            continue
        a, body = person(s["person"], ue(s["x"], s["y"], z), ue_yaw(s["yaw"]) + MH_YAW, "Leven/Staan")
        sex = "f" if s["person"] in FEMALE else "m"
        pool = [x for x in anims[(s["anim"], sex)] if x] or [x for x in anims[("idle", sex)] if x]
        clip = rng.choice(pool)
        if clip.get_path_name().startswith("/Game/Anim/"):      # an MC clip: the person's own retargeted copy
            clip = own_anim(s["person"], clip.get_name().rsplit("_", 1)[0], clip)
        anim_section(seq, body, clip, offset_s=rng.uniform(0, 8))
    log(f"standers placed: {len(LIFE['standers'])}")


# -------------------------------------------------------------------------------------------------------------- cars
def parked():
    n = 0
    for c in LIFE["parked"]:
        if c["car"] not in CAR:
            continue
        z = ground(c["x"], c["y"])
        if z is None:
            continue
        cc = CAR[c["car"]]
        a = eas.spawn_actor_from_object(cc["full"], ue(c["x"], c["y"], z), unreal.Rotator(0, 0, ue_yaw(c["yaw"])))
        dress(a.static_mesh_component, cc["fslots"], c["paint"])
        a.tags = [TAG]
        a.set_folder_path("Leven/Auto_geparkeerd")
        n += 1
    log(f"parked cars: {n}")


def drivers(seq):
    for c in LIFE["drivers"]:
        if c["car"] not in CAR:
            continue
        pts = c["loop"]
        L = c["length"]
        speed = c["speed"]
        # start point on the loop, then one lap of keys every ~4 m
        cum = [0.0]
        for i in range(1, len(pts)):
            cum.append(cum[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
        k0 = min(range(len(pts)), key=lambda i: abs(cum[i] - c["start"]))
        order = pts[k0:] + pts[1:k0 + 1]
        keys, d, last = [], 0.0, None
        for i, (x, y) in enumerate(order):
            if i:
                d += math.hypot(x - order[i - 1][0], y - order[i - 1][1])
            if last is not None and d - last < 4.0 and i < len(order) - 1:
                continue
            last = d
            j = min(i + 3, len(order) - 1)
            jj = max(i - 3, 0)
            yaw = math.degrees(math.atan2(order[j][1] - order[jj][1], order[j][0] - order[jj][0]))
            z = ground(x, y)
            keys.append([d / speed * FPS, x, y, z, yaw])
        zs = [k[3] for k in keys if k[3] is not None]
        if not zs:
            continue
        for k in keys:
            k[3] = k[3] if k[3] is not None else zs[0]
        keys[-1][3] = keys[0][3]
        a, wheels = spawn_car(c["car"], keys[0][1], keys[0][2], keys[0][3], keys[0][4], c["paint"], "Leven/Auto_rijdend")
        transform_keys(seq, a, keys)
        r = CAR[c["car"]]["info"]["wheel_radius"]
        for w in wheels:
            spin_keys(seq, w, 2 * math.pi * r / speed * FPS)
    log(f"driving cars: {len(LIFE['drivers'])}")



# ------------------------------------------------------------------------------------------------------------- birds
BIRD = {}
WATER_Z = -1.067 + 0.02   # scene.json water_z (m) + a little: the bodies float on the surface


def bird_assets():
    info = json.loads((ROOT / "assets" / "life" / "birds" / "birds.json").read_text())
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    for kind, inf in info.items():
        dest = f"/Game/Life/Birds/{kind}"
        mesh = import_fbx(ROOT / "assets" / "life" / "birds" / f"{kind}.fbx", dest, f"SK_{kind}", skeletal=True)
        anims = [a.get_asset() for a in reg.get_assets_by_path(dest, recursive=True)
                 if str(a.asset_class_path.asset_name) == "AnimSequence"]
        BIRD[kind] = dict(mesh=mesh, anim=anims[0] if anims else None, scale=inf["ue_scale"], heading=inf["heading"] if inf["heading"] is not None else -90.0)
        log(f"bird {kind}: anims {len(anims)}")


def bird(kind, x, y, z, yaw, folder):
    b = BIRD[kind]
    a = eas.spawn_actor_from_object(b["mesh"], ue(x, y, z), unreal.Rotator(0, 0, ue_yaw(yaw - b["heading"])))
    a.set_actor_scale3d(unreal.Vector(b["scale"], b["scale"], b["scale"]))   # real size (tools/life/prep_birds.py)
    c = a.skeletal_mesh_component
    c.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
    c.set_editor_property("enable_update_rate_optimizations", True)
    a.tags = [TAG]
    a.set_folder_path(folder)
    return a, a.skeletal_mesh_component


def circle_keys(x, y, z, radius, period_s, direction, heading, bob=0.0):
    keys = []
    n = 36
    for i in range(n + 1):
        ang = direction * 2 * math.pi * i / n
        px, py = x + radius * math.cos(ang), y + radius * math.sin(ang)
        tang = math.degrees(ang) + 90 * direction
        pz = z + bob * math.sin(4 * ang)
        keys.append([period_s * FPS * i / n, px, py, pz, tang - heading])
    return keys


def birds(seq):
    n = 0
    for g in LIFE["birds"]["pigeons"]:
        for x, y, yaw, _z in g:
            z = ground(x, y)
            if z is None:
                continue
            a, comp = bird("pigeon", x, y, z, yaw, "Leven/Vogels")
            if BIRD["pigeon"]["anim"]:
                anim_section(seq, comp, BIRD["pigeon"]["anim"], rate=rng.uniform(0.8, 1.2), offset_s=rng.uniform(0, 6))
            n += 1
    for d in LIFE["birds"]["ducks"]:
        for k in range(d["n"]):
            ang = 2 * math.pi * k / max(1, d["n"])
            a, comp = bird(d["kind"], d["x"], d["y"], WATER_Z, 0, "Leven/Vogels")
            keys = circle_keys(d["x"] + 0.6 * math.cos(ang), d["y"] + 0.6 * math.sin(ang), WATER_Z, d["radius"],
                               d["period"], 1 if k % 2 == 0 else -1, BIRD[d["kind"]]["heading"], bob=0.01)
            transform_keys(seq, a, keys, BIRD[d["kind"]]["scale"])
            if BIRD[d["kind"]]["anim"]:
                anim_section(seq, comp, BIRD[d["kind"]]["anim"], rate=0.6, offset_s=rng.uniform(0, 6))
            n += 1
    for gl in LIFE["birds"]["gulls"]:
        a, comp = bird("gull", gl["x"], gl["y"], gl["z"], 0, "Leven/Vogels")
        transform_keys(seq, a, circle_keys(gl["x"], gl["y"], gl["z"], gl["radius"], gl["period"], gl["dir"],
                                           BIRD["gull"]["heading"], bob=1.5), BIRD["gull"]["scale"])
        if BIRD["gull"]["anim"]:
            anim_section(seq, comp, BIRD["gull"]["anim"], offset_s=rng.uniform(0, 4))
        n += 1
    log(f"birds: {n}")


# -------------------------------------------------------------------------------------------------------------- boats
# Rafi 28-11: some boats were plain white: the textures of his downloads did not come along. The material names in the
# models say what each part is (iroko, black ash, antique white, leather...): painted or varnished wood from M_Paint
# (colour + the weathered-planks normal), the hull in a boat colour. (regex on the slot name, colour, roughness)
BOAT_RULES = [("leather", (0.10, 0.05, 0.025), 0.6), ("rope", (0.45, 0.40, 0.30), 0.9),
              ("oar|paddle|iroko|teak|mahog|varnish", (0.22, 0.10, 0.045), 0.25),
              ("ash black|black", (0.015, 0.015, 0.015), 0.35), ("antracite|anthracite|gray|grey", (0.09, 0.09, 0.09), 0.4),
              ("antique white|seashell|white|cream", (0.70, 0.67, 0.58), 0.35), ("worn", (0.30, 0.26, 0.20), 0.7)]
BOAT_HULLS = [(0.02, 0.09, 0.05), (0.02, 0.04, 0.12), (0.70, 0.68, 0.62), (0.20, 0.03, 0.02), (0.015, 0.015, 0.015),
              (0.12, 0.13, 0.13)]   # canal green, navy, off-white, oxblood, black, grey
_BOAT_MI = {}


def boat_mi(key, color, rough):
    if key in _BOAT_MI:
        return _BOAT_MI[key]
    path = f"/Game/Life/Materials/MI_Boat_{key}"
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else tools.create_asset(
        f"MI_Boat_{key}", "/Game/Life/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mi.set_editor_property("parent", unreal.load_asset("/Game/Wijk/Materials/M_Paint"))
    mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*color, 1))
    mel.set_material_instance_scalar_parameter_value(mi, "Roughness", rough)
    nor = unreal.load_asset("/Game/Wijk/Textures/T_weathered_planks_nor_gl_4k")
    if nor:
        mel.set_material_instance_texture_parameter_value(mi, "Normal", nor)
    eal.save_loaded_asset(mi)
    _BOAT_MI[key] = mi
    return mi


def dress_boat(comp, sm, hull):
    import re
    for i, s in enumerate(sm.static_materials):
        n = str(s.material_slot_name).lower()
        rule = next(((k, c, r) for k, c, r in BOAT_RULES if re.search(k, n)), None)
        if rule:
            comp.set_material(i, boat_mi(re.sub(r"\W", "", rule[0].split("|")[0]), rule[1], rule[2]))
        else:      # unnamed parts and the LAB_paint hull: painted wood in this boat's colour
            comp.set_material(i, boat_mi(f"hull{hull}", BOAT_HULLS[hull], 0.35))


def boats(seq):
    """Moored boats (Rafi's models, tools/life/prep_boats.py). Every model floats by its own bounds: its lowest point
    DRAFT below the water surface, whatever the model's origin (Rafi 28-11: the boats sat half under water)."""
    models = {}
    for b in LIFE["boats"]["moored"]:
        m = b.get("model", "sloep")
        if m not in models:
            sm = import_fbx(ROOT / "assets" / "life" / "boats" / f"{m}.fbx", "/Game/Life/Boats", f"SM_{m}")
            lean(sm)
            org, ext = sm.get_bounds().origin, sm.get_bounds().box_extent
            bottom, height = (org.z - ext.z) / 100.0, 2 * ext.z / 100.0
            draft = min(0.3, 0.3 * height)
            models[m] = (sm, [(i, slot_kind(str(s.material_slot_name))) for i, s in enumerate(sm.static_materials)],
                         LIFE["water_z"] - draft - bottom)
            log(f"boat {m}: bottom {bottom:.2f} m, height {height:.2f} m, draft {draft:.2f} m")
        sm, slots, z = models[m]
        a = eas.spawn_actor_from_object(sm, ue(b["x"], b["y"], z), unreal.Rotator(0, 0, ue_yaw(b["yaw"])))
        dress_boat(a.static_mesh_component, sm, b["paint"] % len(BOAT_HULLS))
        a.tags = [TAG]
        a.set_folder_path("Leven/Boten_aangemeerd")
    log(f"boats: {len(LIFE['boats']['moored'])} moored")


# --------------------------------------------------------------------------------------------------------------- run
def clear():
    # World Partition keeps actors unloaded in the editor: without loading them first the old life stayed in the map
    # and every rebuild added another copy (3706 life actors and 14 GB of hair after four builds)
    wpl = unreal.WorldPartitionBlueprintLibrary
    wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
    gone = [a for a in eas.get_all_level_actors() if TAG in [str(t) for t in a.tags]]
    for a in gone:
        eas.destroy_actor(a)
    log(f"removed {len(gone)} old actors")


def main():
    les.load_level("/Game/Maps/Wijk")
    global world
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    clear()
    import budget
    budget.nanite_usage()
    exposure()
    materials()
    cars()
    bird_assets()
    seq = new_sequence()
    walkers(seq)
    standers(seq)
    parked()
    drivers(seq)
    birds(seq)
    if "boats" in LIFE:
        boats(seq)
    sa = eas.spawn_actor_from_class(unreal.LevelSequenceActor, unreal.Vector(0, 0, 0))
    sa.set_sequence(seq)
    ps = sa.get_editor_property("playback_settings")
    lc = ps.get_editor_property("loop_count")
    lc.set_editor_property("value", -1)
    ps.set_editor_property("loop_count", lc)
    ps.set_editor_property("auto_play", True)
    sa.set_editor_property("playback_settings", ps)
    sa.tags = [TAG]
    sa.set_actor_label("Leven_Sequence")
    # M0: new actors default to World Partition streaming; unloaded people never joined the sequence in Play
    for a in eas.get_all_level_actors():
        if TAG in [str(t) for t in a.tags]:
            a.set_editor_property("is_spatially_loaded", False)
    import budget
    budget.apply(eas.get_all_level_actors())
    eal.save_loaded_asset(seq)
    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log("klaar")


try:
    main()
except Exception as e:
    unreal.log_error(f"[ue] leven: {e}")   # the watchdog in run_ue.py stops on this line
    raise
finally:
    unreal.SystemLibrary.quit_editor()
