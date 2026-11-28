"""Niveau 8 (mensen): the test scene for the MetaHumans (imported by film.py and film3.py, in the MensenLab GUI editor).

Builds a fresh level and offers person(), cine(), walk_speed(); the cast and cameras are in film.py / film3.py. Ground, low autumn sun + sky
(physical units: sun 80 klux, camera ISO 100 1/500 f/8 = EV100 15, like level 4), Pieter standing (MetaHuman mocap
idle), Anne walking (GASP relaxed-walk mocap retargeted, tools/people/retarget.py), cine cameras Cam_*. The walk speed is
measured from the animation (root motion), not guessed, so the feet do not slide.
"""
import math

import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
reg = unreal.AssetRegistryHelpers.get_asset_registry()
reg.scan_paths_synchronous(["/Game", "/MetaHumanCharacter/Optional/Animation"], True)
IDLE = "/MetaHumanCharacter/Optional/Animation/TemplateAnimations/Technical_Loops/Idle/mhc_mh001_fmn_b_idle"
WALK = "/Game/Anim/Anne/M_Relaxed_Walk_Loop_F_Anne"  # GASP mocap (round 1: MF_Unarmed_Walk_Fwd_Anne, brisk and stiff)
FPS, CLIP_S = 30, 3.5  # 3.5 s at the measured 2.5 m/s = the 9 m path in front of the walk camera, no wrap

# Always a fresh, never-saved level: an earlier run saved /Game/Maps/Mensen, and new_level() on an existing map
# silently kept it, so the scene had a second set of everything (two suns, a white plane over the floor, every
# MetaHuman twice). The editor's startup map is a different one now, and this level is not saved.
assert les.new_level(f"/Game/Maps/Tmp/Mensen_{__import__('time').strftime('%H%M%S')}"), "could not make a fresh level"


def spawn(cls, loc=(0, 0, 0), rot=(0, 0, 0)):
    return eas.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(*rot))


# ground: 1 x 1 km, flat asphalt albedo 0.08 (measured asphalt: 0.05-0.10); the people are the subject here
floor = spawn(unreal.StaticMeshActor)
floor.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))  # a plane rendered white whatever its material
floor.set_actor_scale3d(unreal.Vector(1000, 1000, 0.1))  # 1 km: no edge of the world on the horizon
floor.set_actor_location(unreal.Vector(0, 0, -5), False, False)
mel = unreal.MaterialEditingLibrary
grey = unreal.load_asset("/Game/Lab/M_Asphalt08") if unreal.EditorAssetLibrary.does_asset_exist("/Game/Lab/M_Asphalt08") else None
if not grey:  # the engine's BasicShapeMaterial is near white and blinded the camera
    grey = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Asphalt08", "/Game/Lab", unreal.Material, unreal.MaterialFactoryNew())
    col = mel.create_material_expression(grey, unreal.MaterialExpressionConstant3Vector)
    col.set_editor_property("constant", unreal.LinearColor(0.08, 0.08, 0.08, 1))
    rough = mel.create_material_expression(grey, unreal.MaterialExpressionConstant)
    rough.set_editor_property("r", 0.85)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(grey)
    unreal.EditorAssetLibrary.save_loaded_asset(grey)
base = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
names = [str(n) for n in mel.get_vector_parameter_names(base)]
unreal.log(f"[mensen] BasicShapeMaterial vector params: {names}")
if "Color" in names:  # my own material rendered white (not compiled in time?): tint the engine one instead
    grey = unreal.AssetToolsHelpers.get_asset_tools().create_asset("MI_Asphalt08", "/Game/Lab", unreal.MaterialInstanceConstant,
                                                                     unreal.MaterialInstanceConstantFactoryNew())         if not unreal.EditorAssetLibrary.does_asset_exist("/Game/Lab/MI_Asphalt08") else unreal.load_asset("/Game/Lab/MI_Asphalt08")
    mel.set_material_instance_parent(grey, base)
    mel.set_material_instance_vector_parameter_value(grey, "Color", unreal.LinearColor(0.08, 0.08, 0.08, 1))
floor.static_mesh_component.set_material(0, grey)
unreal.log(f"[mensen] floor material: {floor.static_mesh_component.get_material(0)}")

sun = spawn(unreal.DirectionalLight, rot=(0, -28, 150))  # roll, pitch, yaw: low late-November sun (film3 turns it)
sun.light_component.set_intensity(80000.0)              # lux
sun.light_component.set_editor_property("atmosphere_sun_light", True)
spawn(unreal.SkyAtmosphere)
sky = spawn(unreal.SkyLight)
sky.light_component.set_editor_property("real_time_capture", True)
ppv = spawn(unreal.PostProcessVolume)
ppv.set_editor_property("unbound", True)
s = ppv.settings
for k, v in dict(override_auto_exposure_method=True, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,
                 override_auto_exposure_apply_physical_camera_exposure=True, auto_exposure_apply_physical_camera_exposure=True,
                 override_camera_iso=True, camera_iso=100.0, override_camera_shutter_speed=True, camera_shutter_speed=500.0,
                 override_depth_of_field_fstop=True, depth_of_field_fstop=8.0).items():
    s.set_editor_property(k, v)
ppv.set_editor_property("settings", s)


def person(naam, loc, yaw):
    bp = unreal.load_asset(f"/Game/MetaHumans/{naam}/BP_{naam}")
    a = eas.spawn_actor_from_object(bp, unreal.Vector(*loc), unreal.Rotator(0, 0, yaw))
    # LOD0 everywhere: far LODs switched Anne's hair to cards with a missing baked texture (yellow). Set before the
    # components are fetched: editing a component property reruns the construction script (components are rebuilt)
    a.get_components_by_class(unreal.LODSyncComponent)[0].set_editor_property("forced_lod", 1)
    comps = a.get_components_by_class(unreal.SkeletalMeshComponent)
    body = next(c for c in comps if c.get_name().lower() == "body")
    body.set_update_animation_in_editor(True)
    for g in a.get_components_by_class(unreal.GroomComponent):
        # no strand simulation in the editor world (it left Pieter's beard hanging 30 cm behind his head), and
        # strands instead of the cards/helmet LOD (Anne's hair rendered as a yellow cap)
        g.set_enable_simulation(False)
        g.set_bounds_scale(50.0)  # stale bounds culled the hair of the walking actor in the editor world (she walked bald)
    return a, body




def walk_speed(anim, bone="foot_l"):
    """cm/s: root travel per second for a root-motion clip, else how fast the planted foot slides back (in place)."""
    n, length = 120, anim.get_play_length()
    opts = unreal.AnimPoseEvaluationOptions()
    pts = []
    for i in range(n + 1):
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, length * i / n, opts)
        pts.append(unreal.AnimPoseExtensions.get_bone_pose(pose, bone, unreal.AnimPoseSpaces.WORLD).translation)
    root = [unreal.AnimPoseExtensions.get_bone_pose(unreal.AnimPoseExtensions.get_anim_pose_at_time(anim, t, opts), "root",
            unreal.AnimPoseSpaces.WORLD).translation for t in (0.0, length)]
    moved = math.hypot(root[1].x - root[0].x, root[1].y - root[0].y)
    if moved > 10.0:  # root-motion clip: the root carries the travel (UE5 mannequin MF_* walks do)
        return moved / length
    zmin = min(p.z for p in pts)
    v = sorted(math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].y - pts[i].y) / (length / n)
               for i in range(n) if pts[i].z < zmin + 2.0)  # stance: foot within 2 cm of its lowest point
    assert v, "no stance phase found"
    return v[len(v) // 2]




def cine(name, loc, look_at, focal):
    c = spawn(unreal.CineCameraActor, loc)
    d = unreal.Vector(*look_at) - unreal.Vector(*loc)
    c.set_actor_rotation(unreal.MathLibrary.make_rot_from_x(d), False)
    cc = c.get_cine_camera_component()
    fb = cc.filmback  # the lab's rule: full-frame 36 mm sensor (UE's default filmback is smaller: every shot was cropped)
    fb.sensor_width, fb.sensor_height = 36.0, 20.25
    cc.set_editor_property("filmback", fb)
    cc.set_editor_property("current_focal_length", focal)
    fs = cc.focus_settings
    fs.manual_focus_distance = d.length()
    cc.set_editor_property("focus_settings", fs)
    # the cine camera's own lens and post process decide the exposure in the viewport: same ISO 100, 1/500 s, f/8 (EV 15)
    cc.set_editor_property("current_aperture", 8.0)
    pp = cc.post_process_settings
    for k, v in dict(override_camera_iso=True, camera_iso=100.0, override_camera_shutter_speed=True,
                     camera_shutter_speed=500.0, override_auto_exposure_method=True,
                     auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL,
                     override_auto_exposure_apply_physical_camera_exposure=True,
                     auto_exposure_apply_physical_camera_exposure=True).items():
        pp.set_editor_property(k, v)
    cc.set_editor_property("post_process_settings", pp)
    cc.set_editor_property("post_process_blend_weight", 1.0)
    c.set_actor_label("Cam_" + name)
    return c


# ---- Sequencer + Movie Render Queue (used by film.py and film3.py) ----
_keep = []  # the MRQ executor must outlive the task module's import


def new_sequence(name, end, fps=FPS):
    """A fresh LevelSequence /Game/Film/<name> of `end` frames; saves the level first (MRQ renders a saved map)."""
    assert les.save_current_level(), "level not saved (revision-control dialog? see make_project.py)"
    path = f"/Game/Film/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, "/Game/Film", unreal.LevelSequence,
                                                                   unreal.LevelSequenceFactoryNew())
    seq.set_display_rate(unreal.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(end)
    return seq


def anim_track(seq, body, sections):
    """Skeletal animation track on a MetaHuman's Body component; sections = [(anim, start, end)] in frames."""
    b = seq.add_possessable(body)
    tr = b.add_track(unreal.MovieSceneSkeletalAnimationTrack)
    for anim, s, e in sections:
        sec = tr.add_section()
        sec.set_range(s, e)
        p = sec.get_editor_property("params")
        p.set_editor_property("animation", anim)
        sec.set_editor_property("params", p)
    return b


def camera_cuts(seq, shots):
    """shots = [(cine camera actor, start, end)]: one camera cut per shot, MRQ renders each as its own shot."""
    track = seq.add_track(unreal.MovieSceneCameraCutTrack)
    for cam, s, e in shots:
        sec = track.add_section()
        sec.set_range(s, e)
        sec.set_camera_binding_id(seq.get_portable_binding_id(seq, seq.add_possessable(cam)))


def render(seq, out_dir):
    """Movie Render Queue: PNG per frame, 8 temporal samples (AA + motion blur), warm-up for Lumen and hair; quits after."""
    unreal.EditorAssetLibrary.save_loaded_asset(seq)
    mrq = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    queue = mrq.get_queue()
    for j in list(queue.get_jobs()):
        queue.delete_job(j)
    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.sequence = unreal.SoftObjectPath(seq.get_path_name().split(".")[0])
    job.map = unreal.SoftObjectPath(unreal.EditorLevelLibrary.get_editor_world().get_path_name().split(".")[0])
    cfg = job.get_configuration()
    out = cfg.find_or_add_setting_by_class(unreal.MoviePipelineOutputSetting)
    out.output_directory = unreal.DirectoryPath(str(out_dir))
    out.file_name_format = "{camera_name}.{frame_number}"
    out.output_resolution = unreal.IntPoint(1920, 1080)
    out.override_existing_output = True
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineDeferredPassBase)
    cfg.find_or_add_setting_by_class(unreal.MoviePipelineImageSequenceOutput_PNG)
    aa = cfg.find_or_add_setting_by_class(unreal.MoviePipelineAntiAliasingSetting)
    aa.override_anti_aliasing = True
    aa.spatial_sample_count = 1
    aa.temporal_sample_count = 8
    aa.engine_warm_up_count = 90
    aa.render_warm_up_count = 30
    aa.use_camera_cut_for_warm_up = False  # warm up on the first frame instead (no camera-cut data before a shot)
    executor = unreal.MoviePipelinePIEExecutor()
    _keep.append(executor)

    def done(executor_, success):
        unreal.log(f"[mensen] film rendered: success={success} -> {out_dir}")
        unreal.SystemLibrary.quit_editor()

    executor.on_executor_finished_delegate.add_callable_unique(done)
    mrq.render_queue_with_executor_instance(executor)
