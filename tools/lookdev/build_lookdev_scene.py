"""Niveau 0 lookdev test scene. Builds everything from an empty file, saves it, renders it.

Run:
  blender -b --factory-startup -P tools/lookdev/build_lookdev_scene.py -- \
      [--hdri NAME] [--rot DEG] [--samples N] [--res WxH] [--cam all|NAME] [--subject file.blend|file.glb]

Units: meters. Axes: +Z up, the cameras look roughly along +Y.
Outputs: assets/scenes/lookdev.blend, renders/lookdev/<hdri>_<cam>.png,
         renders/lookdev/<hdri>_probes.json (pixel positions for postprocess.py),
         renders/lookdev/<hdri>_times.json (render seconds per camera).
"""
import argparse
import json
import math
import pathlib
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
HDRI_DIR = ROOT / "assets" / "hdri"
OUT_DIR = ROOT / "renders" / "lookdev"
BLEND_OUT = ROOT / "assets" / "scenes" / "lookdev.blend"

# ---------------------------------------------------------------------------
# FIXED LAYOUT -- do not change between levels, renders must stay comparable.
# Cameras: (location, look-at target, focal length mm or None for ortho, ortho scale)
SENSOR_MM = 36.0
CAMERAS = {
    "hero":  ((0.00, -3.60, 1.60), (0.00, 0.00, 0.45), 50.0, None),
    "close": ((-0.55, -2.70, 0.95), (-0.55, 0.00, 0.42), 85.0, None),
    "wide":  ((0.00, -4.50, 1.60), (0.00, 0.00, 1.05), 24.0, None),
    "top":   ((0.00, 0.00, 10.0), (0.00, 0.00, 0.00), None, 3.2),
}
BALL_RADIUS = 0.11            # ~22 cm lookdev balls
STAND_HEIGHT = 0.30
GREY_BALL_POS = (-0.45, 0.0)
CHROME_BALL_POS = (-0.15, 0.0)
CHART_POS = (-0.85, 0.05)     # chart rests on a block of STAND_HEIGHT
CHART_SIZE = (0.279, 0.216)   # ColorChecker Classic, 11 x 8.5 in
CHART_TILT_DEG = 15.0         # leaning back from vertical, towards the camera
POLE_POS = (1.05, 0.10)
SUBJECT_POS = (0.45, 0.0, 0.0)
GROUND_FADE = (25.0, 120.0)   # ground fades to transparent between these distances (m)
SEED = 0
CALIB_CAM = "close"           # patch 22 is largest in this camera
CALIB_RES = (640, 360)
CALIB_SAMPLES = 32
# ---------------------------------------------------------------------------

# ColorChecker Classic, sRGB (D65) 8-bit reference values, row by row (patch 1..24).
# Source: X-Rite/BabelColor published averages as listed in "ColorChecker" (Wikipedia, sRGB column),
# originally BabelColor "ColorChecker RGB and spectra" (Danny Pascale). Numerical reference data only.
#  #  name            sRGB
COLORCHECKER_SRGB = [
    ("dark skin",     (115, 82, 68)),   # 1
    ("light skin",    (194, 150, 130)), # 2
    ("blue sky",      (98, 122, 157)),  # 3
    ("foliage",       (87, 108, 67)),   # 4
    ("blue flower",   (133, 128, 177)), # 5
    ("bluish green",  (103, 189, 170)), # 6
    ("orange",        (214, 126, 44)),  # 7
    ("purplish blue", (80, 91, 166)),   # 8
    ("moderate red",  (193, 90, 99)),   # 9
    ("purple",        (94, 60, 108)),   # 10
    ("yellow green",  (157, 188, 64)),  # 11
    ("orange yellow", (224, 163, 46)),  # 12
    ("blue",          (56, 61, 150)),   # 13
    ("green",         (70, 148, 73)),   # 14
    ("red",           (175, 54, 60)),   # 15
    ("yellow",        (231, 199, 31)),  # 16
    ("magenta",       (187, 86, 149)),  # 17
    ("cyan",          (8, 133, 161)),   # 18
    ("white 9.5",     (243, 243, 242)), # 19
    ("neutral 8",     (200, 200, 200)), # 20
    ("neutral 6.5",   (160, 160, 160)), # 21
    ("neutral 5",     (122, 122, 121)), # 22  (~18-19% grey)
    ("neutral 3.5",   (85, 85, 85)),    # 23
    ("black 2",       (52, 52, 52)),    # 24
]


def srgb_to_linear(c8):
    c = c8 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


assert abs(srgb_to_linear(255) - 1.0) < 1e-6 and abs(srgb_to_linear(118) - 0.181) < 0.002


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--hdri", default="kloofendal_48d_partly_cloudy_puresky",
                    help="Poly Haven id in assets/hdri/ or a path to an .exr/.hdr")
    ap.add_argument("--rot", type=float, default=0.0, help="HDRI rotation around Z in degrees")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--cam", default="all", help="all or one of: " + ", ".join(CAMERAS))
    ap.add_argument("--subject", default=None, help=".blend (all objects appended) or .glb/.gltf")
    ap.add_argument("--out", default=None,
                    help="render folder (default renders/lookdev); when set, assets/scenes/lookdev.blend is left alone "
                         "and the scene is saved as <out>/scene.blend")
    ap.add_argument("--recalibrate", action="store_true",
                    help="ignore assets/hdri/<name>.calib.json and measure exposure/white balance again")
    ap.add_argument("--no-calib", action="store_true", help="render uncalibrated (exposure 0, no white balance)")
    a = ap.parse_args(argv)
    a.width, a.height = (int(v) for v in a.res.lower().split("x"))
    if a.cam != "all" and a.cam not in CAMERAS:
        ap.error(f"unknown camera {a.cam}")
    return a


def resolve_hdri(name):
    p = pathlib.Path(name)
    if p.suffix.lower() in (".exr", ".hdr"):
        return p.resolve(), p.stem
    for res in ("4k", "2k"):
        f = HDRI_DIR / f"{name}_{res}.exr"
        if f.exists():
            return f, name
    sys.exit(f"HDRI '{name}' not found in {HDRI_DIR}; run tools/fetch_assets.py first")


# ---------------------------------------------------------------- helpers
def material(name, base, rough, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True  # no-op on Blender 5.x, needed on 4.x
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    return m


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def box(name, size, loc, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    assign(o, mat)
    return o


def cylinder(name, radius, depth, loc, mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth, location=loc)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    assign(o, mat)
    return o


def ball(name, xy, mat):
    z = STAND_HEIGHT + BALL_RADIUS
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=BALL_RADIUS, location=(*xy, z))
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.modifiers.new("Subdivision", "SUBSURF").levels = 2
    o.modifiers["Subdivision"].render_levels = 2
    assign(o, mat)
    return o


# ---------------------------------------------------------------- scene parts
def build_world(scene, hdri_path, rot_deg):
    w = bpy.data.worlds.new("LookdevWorld")
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(rot_deg)
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(hdri_path))
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    wb = nt.nodes.new("ShaderNodeVectorMath")  # white balance: per-channel gain on the HDRI
    wb.name = "WB"
    wb.operation = "MULTIPLY"
    wb.inputs[1].default_value = (1.0, 1.0, 1.0)
    nt.links.new(env.outputs["Color"], wb.inputs[0])
    nt.links.new(wb.outputs["Vector"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = w


def build_ground_and_grid():
    grey18 = material("M_Ground_Grey18", (0.18, 0.18, 0.18), 0.9)
    # fade the ground to transparent between GROUND_FADE m so it melts into the HDRI's lower half (no hard horizon)
    nt = grey18.node_tree
    out = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "LENGTH"
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.interpolation_type = "SMOOTHSTEP"
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = GROUND_FADE
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geo.outputs["Position"], dist.inputs[0])
    nt.links.new(dist.outputs["Value"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=2 * GROUND_FADE[1] + 20, location=(0, 0, 0))
    g = bpy.context.active_object
    g.name = "Ground"
    assign(g, grey18)
    # 1 m grid of 6 mm dark lines, lifted 0.5 mm to avoid z-fighting
    line_mat = material("M_GridLine", (0.02, 0.02, 0.02), 0.9)
    for i in range(-4, 5):
        box(f"Grid_X{i:+d}", (8.0, 0.006, 0.001), (0, i, 0.0005), line_mat)
        box(f"Grid_Y{i:+d}", (0.006, 8.0, 0.001), (i, 0, 0.0005), line_mat)


def build_balls_and_stands():
    stand_mat = material("M_Stand", (0.04, 0.04, 0.04), 0.5)
    grey_mat = material("M_GreyBall_18", (0.18, 0.18, 0.18), 0.55)
    chrome_mat = material("M_ChromeBall", (0.95, 0.95, 0.95), 0.0, metallic=1.0)
    for xy, name, mat in ((GREY_BALL_POS, "GreyBall", grey_mat), (CHROME_BALL_POS, "ChromeBall", chrome_mat)):
        cylinder(f"Stand_{name}", 0.02, STAND_HEIGHT - 0.01, (*xy, (STAND_HEIGHT - 0.01) / 2), stand_mat)
        cylinder(f"StandCup_{name}", 0.035, 0.01, (*xy, STAND_HEIGHT - 0.005), stand_mat)
        ball(name, xy, mat)


def build_colorchecker():
    """24-patch chart, 6x4, 40 mm patches on a black board. Returns world position of patch 22 centre."""
    w, h = CHART_SIZE
    thick = 0.004
    tilt = math.radians(CHART_TILT_DEG)
    stand_mat = bpy.data.materials["M_Stand"]
    box("ChartBlock", (0.32, 0.12, STAND_HEIGHT), (CHART_POS[0], CHART_POS[1] + 0.03, STAND_HEIGHT / 2), stand_mat)

    parent = bpy.data.objects.new("ColorChecker", None)
    bpy.context.collection.objects.link(parent)
    # pivot = bottom front edge resting on the block; chart leans back (+Y) by tilt
    parent.location = (CHART_POS[0], CHART_POS[1] - 0.03, STAND_HEIGHT)
    parent.rotation_euler = (math.radians(90) - tilt, 0, 0)
    # local frame after rotation: local X = world X, local Y = up the chart, local +Z = towards camera

    board = box("Chart_Board", (w, h, thick), (0, 0, 0), material("M_ChartBoard", (0.012, 0.012, 0.012), 0.6))
    board.parent = parent
    board.location = (0, h / 2, thick / 2)

    pitch, patch = 0.0465, 0.040
    p22 = None
    for i, (name, rgb) in enumerate(COLORCHECKER_SRGB):
        row, col = divmod(i, 6)
        lin = tuple(srgb_to_linear(c) for c in rgb)
        m = material(f"M_CC{i + 1:02d}_{name.replace(' ', '_')}", lin, 0.7)  # matte-ish print surface
        x = (col - 2.5) * pitch
        y = h / 2 + (1.5 - row) * pitch
        bpy.ops.mesh.primitive_plane_add(size=patch, location=(0, 0, 0))
        p = bpy.context.active_object
        p.name = f"Chart_Patch{i + 1:02d}"
        assign(p, m)
        p.parent = parent
        p.location = (x, y, thick + 0.0003)  # 0.3 mm proud of the board's front face, normal +Z
        if i == 21:
            p22 = p
    bpy.context.view_layer.update()
    return p22.matrix_world.translation.copy()


def build_pole():
    """1.00 m surveyor-style rod, 10 cm alternating black/white segments, 4 x 2 cm section."""
    white = material("M_Rod_White", (0.80, 0.80, 0.80), 0.6)
    black = material("M_Rod_Black", (0.03, 0.03, 0.03), 0.6)
    for i in range(10):
        box(f"Rod_Seg{i:02d}", (0.04, 0.02, 0.1), (POLE_POS[0], POLE_POS[1], 0.05 + 0.1 * i),
            black if i % 2 == 0 else white)
    # small base so it stands visibly upright
    box("Rod_Base", (0.12, 0.12, 0.004), (POLE_POS[0], POLE_POS[1], 0.002), black)


def build_subject(path):
    empty = bpy.data.objects.new("SUBJECT", None)
    empty.empty_display_type = "PLAIN_AXES"
    empty.empty_display_size = 0.25
    empty.location = SUBJECT_POS
    bpy.context.collection.objects.link(empty)
    if not path:
        return
    p = pathlib.Path(path).resolve()
    before = set(bpy.data.objects)
    if p.suffix.lower() == ".blend":
        with bpy.data.libraries.load(str(p), link=False) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            if o is not None and o.type not in ("CAMERA", "LIGHT"):
                bpy.context.collection.objects.link(o)
    elif p.suffix.lower() in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(p))
    else:
        sys.exit(f"unsupported subject type: {p.suffix}")
    for o in set(bpy.data.objects) - before:
        if o.parent is None and o.name in bpy.context.scene.objects:
            o.parent = empty  # no parent inverse: its own location becomes an offset from SUBJECT


def build_cameras(scene):
    cams = {}
    for name, (loc, target, focal, ortho) in CAMERAS.items():
        cd = bpy.data.cameras.new(name)
        cd.sensor_fit = "HORIZONTAL"
        cd.sensor_width = SENSOR_MM
        cd.clip_start, cd.clip_end = 0.05, 500.0
        if ortho:
            cd.type = "ORTHO"
            cd.ortho_scale = ortho
        else:
            cd.lens = focal
        o = bpy.data.objects.new(name, cd)
        scene.collection.objects.link(o)
        o.location = loc
        direction = Vector(target) - Vector(loc)
        up = "Y" if abs(direction.normalized().z) < 0.999 else "X"
        o.rotation_euler = direction.to_track_quat("-Z", up).to_euler()
        if name == "top":
            o.rotation_euler = (0.0, 0.0, 0.0)  # straight down, +Y up in frame
        cams[name] = o
    return cams


def setup_render(scene, a):
    scene.render.engine = "CYCLES"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    c = scene.cycles
    c.samples = a.samples
    c.seed = SEED
    c.use_animated_seed = False
    c.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = a.width, a.height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"

    vs = scene.view_settings
    try:
        vs.view_transform = "AgX"
    except TypeError:
        vs.view_transform = "Filmic"
    vs.look = "None"
    vs.exposure = 0.0
    vs.gamma = 1.0
    try:
        scene.display_settings.display_device = "sRGB"
    except TypeError:
        pass

    device = "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == backend]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == backend
            device = backend
            break
    c.device = "GPU" if device != "CPU" else "CPU"
    if device == "OPTIX":
        c.denoiser = "OPTIX"
    else:
        c.denoiser = "OPENIMAGEDENOISE"
    print(f"[lookdev] Cycles device: {device}, denoiser {c.denoiser}, samples {c.samples}")
    return device


REC709_LUM = (0.2126, 0.7152, 0.0722)  # Blender scene linear = Rec.709 primaries
PATCH22_LINEAR = tuple(srgb_to_linear(c) for c in COLORCHECKER_SRGB[21][1])  # ~0.195 (calibration target)


def probe_patch22_linear(scene, cam, p22_world):
    """Quick low-res EXR render; return mean scene-linear RGB at patch 22 (before view transform)."""
    import numpy as np
    r, c = scene.render, scene.cycles
    saved = (r.resolution_x, r.resolution_y, c.samples, scene.camera, r.filepath,
             r.image_settings.file_format, r.image_settings.color_depth)
    exposure = scene.view_settings.exposure
    scene.view_settings.exposure = 0.0  # measure raw scene-linear values whatever the EXR writer does
    r.resolution_x, r.resolution_y = CALIB_RES
    c.samples = CALIB_SAMPLES
    scene.camera = cam
    probe = ROOT / "renders" / "_tmp" / "calib_probe.exr"
    probe.parent.mkdir(parents=True, exist_ok=True)
    r.image_settings.file_format = "OPEN_EXR"
    r.image_settings.color_depth = "32"
    r.filepath = str(probe)
    bpy.ops.render.render(write_still=True)
    x, y = pixel(scene, cam, p22_world)
    img = bpy.data.images.load(str(probe))
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[::-1]  # Blender stores bottom row first
    k = 3  # 7x7 window, patch is ~20 px wide at CALIB_RES
    rgb = px[int(y) - k:int(y) + k + 1, int(x) - k:int(x) + k + 1, :3].reshape(-1, 3).mean(axis=0)
    bpy.data.images.remove(img)
    (r.resolution_x, r.resolution_y, c.samples, scene.camera, r.filepath,
     r.image_settings.file_format, r.image_settings.color_depth) = saved
    scene.view_settings.exposure = exposure
    return [float(v) for v in rgb]


def apply_calib(scene, gains, stops):
    scene.world.node_tree.nodes["WB"].inputs[1].default_value = gains
    scene.view_settings.exposure = stops


def calibrate(scene, cam, p22_world, calib_path, rot, force):
    """White balance (world RGB gain) + exposure (view exposure, stops) so patch 22 renders at its albedo."""
    if calib_path.exists() and not force:
        cal = json.loads(calib_path.read_text())
        if abs(cal.get("hdri_rotation_deg", 0.0) - rot) < 1e-6:
            apply_calib(scene, tuple(cal["wb_gains"]), cal["exposure_stops"])
            print(f"[lookdev] calibration loaded from {calib_path.name}")
            return cal
        print("[lookdev] calibration was made for another HDRI rotation, recalibrating")
    apply_calib(scene, (1.0, 1.0, 1.0), 0.0)
    m = probe_patch22_linear(scene, cam, p22_world)
    lum = lambda v: sum(w * c for w, c in zip(REC709_LUM, v))
    t = PATCH22_LINEAR
    # gains make the patch's chromaticity match its own albedo, normalised so luminance is unchanged
    gains = [(t[i] / lum(t)) / (m[i] / lum(m)) for i in range(3)]
    norm = lum(m) / lum([g * c for g, c in zip(gains, m)])
    gains = [g * norm for g in gains]
    stops = math.log2(lum(t) / lum(m))
    apply_calib(scene, tuple(gains), stops)
    check = probe_patch22_linear(scene, cam, p22_world)
    check = [v * 2 ** stops for v in check]  # probe is taken at exposure 0; apply the stops here
    cal = {
        "hdri_rotation_deg": rot,
        "target_patch22_linear": [round(v, 4) for v in t],
        "measured_patch22_linear_uncalibrated": [round(v, 4) for v in m],
        "wb_gains": [round(g, 5) for g in gains],
        "exposure_stops": round(stops, 4),
        "check_patch22_linear_calibrated": [round(v, 4) for v in check],
        "method": f"{CALIB_CAM} camera, {CALIB_RES[0]}x{CALIB_RES[1]}, {CALIB_SAMPLES} spp, 7x7 px mean",
        "blender": bpy.app.version_string,
    }
    calib_path.write_text(json.dumps(cal, indent=2))
    print(f"[lookdev] calibrated: exposure {stops:+.3f} stops, wb gains {cal['wb_gains']}, check {cal['check_patch22_linear_calibrated']}")
    return cal


def pixel(scene, cam, world_pt):
    v = world_to_camera_view(scene, cam, Vector(world_pt))
    return [round(v.x * scene.render.resolution_x, 1), round((1 - v.y) * scene.render.resolution_y, 1)]


def main():
    global OUT_DIR, BLEND_OUT
    a = parse_args()
    if a.out:
        OUT_DIR = pathlib.Path(a.out).resolve()
        BLEND_OUT = OUT_DIR / "scene.blend"
    hdri_path, hdri_name = resolve_hdri(a.hdri)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    build_world(scene, hdri_path, a.rot)
    build_ground_and_grid()
    build_balls_and_stands()
    p22 = build_colorchecker()
    build_pole()
    build_subject(a.subject)
    cams = build_cameras(scene)
    device = setup_render(scene, a)
    cal = None
    if not a.no_calib:
        cal = calibrate(scene, cams[CALIB_CAM], p22, HDRI_DIR / f"{hdri_name}.calib.json", a.rot, a.recalibrate)

    BLEND_OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    scene.camera = cams["hero"]
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))

    # pixel probes for postprocess.py (hero camera)
    gb = Vector((*GREY_BALL_POS, STAND_HEIGHT + BALL_RADIUS))
    probes = {
        "res": [a.width, a.height],
        "grey_ball_center": pixel(scene, cams["hero"], gb),
        "grey_ball_radius_px": round(abs(pixel(scene, cams["hero"], gb + Vector((BALL_RADIUS, 0, 0)))[0]
                                         - pixel(scene, cams["hero"], gb)[0]), 1),
        "patch22_center": pixel(scene, cams["hero"], p22),
    }
    (OUT_DIR / f"{hdri_name}_probes.json").write_text(json.dumps(probes, indent=2))

    times = {}
    for name in (CAMERAS if a.cam == "all" else [a.cam]):
        scene.camera = cams[name]
        scene.render.filepath = str(OUT_DIR / f"{hdri_name}_{name}.png")
        t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        times[name] = round(time.perf_counter() - t0, 1)
        print(f"[lookdev] {name}: {times[name]} s -> {scene.render.filepath}")
    (OUT_DIR / f"{hdri_name}_times.json").write_text(json.dumps(
        {"device": device, "samples": a.samples, "res": a.res, "blender": bpy.app.version_string,
         "calibrated": cal is not None, "seconds": times}, indent=2))


main()
