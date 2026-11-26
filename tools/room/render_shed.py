"""Niveau 4: light, expose and grade the shed (tools/room/build_shed.py) like a photo.

Run:  blender -b --factory-startup -P tools/room/render_shed.py -- [--state dag|avond|all] [--cam deur,hoek,bank]
          [--samples N] [--res WxH] [--out renders/niveau4]
Writes OUT/<state>_<cam>.png (graded), OUT/<state>_<cam>.exr (raw scene-linear) and OUT/<state>_<cam>.json (meter).

Light, all in physical units (Cycles: 1 W = 683 lm, checked against the sky model):
  * sky: physically based sky texture (multiple scattering), no sun disc; the sun is a Sun light with the direct
    irradiance the sky model gives at that elevation (measured, see SUN_IRR), angle 0.53 deg (real sun)
  * bulb: point light with the real flux (806 lm), 2700 K (set in build_shed.py)
Camera like a phone/compact: the exposure is metered on the raw render (centre-weighted log average, highlights
ignored, like matrix metering), so a bright window clips and the inside is exposed as a camera would.
Grading in scene-linear before the view transform: auto white balance (partial, keeps the bulb warm), lens veiling
glare and bloom, vignetting, lateral chromatic aberration, sensor noise; then AgX.
"""
import argparse
import json
import math
import pathlib
import sys
import time

import bpy
import numpy as np
from mathutils import Quaternion, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
from cycles_gpu import use_gpu  # noqa: E402

# (location, look-at, focal mm, f-number, focus distance m, roll deg: handheld, never perfectly level)
CAMS = {
    "deur": ((0.62, -0.06, 1.58), (2.00, 2.25, 0.95), 22.0, 4.0, 2.4, 0.8),   # standing in the doorway, looking in
    "hoek": ((0.28, 2.12, 1.62), (2.30, 0.20, 1.00), 22.0, 4.0, 2.2, -0.6),   # back-left corner, door and window
    "bank": ((1.55, 0.85, 1.42), (2.70, 1.95, 0.92), 35.0, 2.8, 1.5, 1.2),    # the workbench under the window
}
# sun: elevation (deg), azimuth of the sun seen from the shed (deg from +x, the window wall faces +x)
STATES = {
    "dag": dict(sun_el=24.0, sun_az=-32.0, bulb=True, dust=1.0),       # dust stirred up during the day
    "avond": dict(sun_el=-6.0, sun_az=-60.0, bulb=True, dust=0.25),     # end of civil twilight: the bulb takes over
}
# direct normal irradiance of the sky model's sun (W/m2, linear Rec.709), measured with tools/room probe renders:
# disc on minus disc off on a plane facing the sun (MULTIPLE_SCATTERING, default air/aerosol/ozone)
SUN_IRR = {15: (126.1, 93.3, 52.8), 20: (137.0, 106.8, 67.8), 25: (144.0, 115.8, 78.7), 30: (148.9, 122.2, 86.9)}
KEY = 0.16          # metered log-average maps to this (a camera meters to ~12-18 % grey)


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--blend", default=str(ROOT / "assets" / "scenes" / "schuur.blend"))
    ap.add_argument("--state", default="all")
    ap.add_argument("--cam", default=",".join(CAMS))
    ap.add_argument("--samples", type=int, default=512)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--out", default=str(ROOT / "renders" / "niveau4"))
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def sun_irradiance(el):
    ks = sorted(SUN_IRR)
    el = min(max(el, ks[0]), ks[-1])
    for a, b in zip(ks, ks[1:]):
        if a <= el <= b:
            t = (el - a) / (b - a)
            return [x + (y - x) * t for x, y in zip(SUN_IRR[a], SUN_IRR[b])]


def setup_light(sc, st):
    w = sc.world or bpy.data.worlds.new("Sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(st["sun_el"])
    sky.sun_rotation = math.radians(90.0 - st["sun_az"])   # rotation 0 = sun towards +y, 90 = towards +x (measured)
    bg = nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    sun = bpy.data.objects.get("Sun")
    if sun is None:
        sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        sc.collection.objects.link(sun)
    el, az = math.radians(st["sun_el"]), math.radians(st["sun_az"])
    to_sun = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sun.data.angle = math.radians(0.53)
    if st["sun_el"] > 0:
        rgb = sun_irradiance(st["sun_el"])
        y = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        sun.data.energy = y
        sun.data.color = [c / y for c in rgb]
    else:
        sun.data.energy = 0.0
    sun.hide_render = st["sun_el"] <= 0
    m = bpy.data.materials.get("Dust_air")
    if m:   # settled by the evening: a bare bulb in thick dust would fog the whole frame
        m.node_tree.nodes["dust_amount"].outputs[0].default_value = st["dust"]
    bl = bpy.data.objects["Bulb_light"]
    bl.hide_render = not st["bulb"]
    bpy.data.objects["Bulb"].hide_render = not st["bulb"]


def camera(sc, name):
    loc, tgt, focal, fstop, focus, roll = CAMS[name]
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.sensor_width, cd.lens, cd.clip_start = 36.0, focal, 0.02
    cd.dof.use_dof, cd.dof.aperture_fstop, cd.dof.focus_distance = True, fstop, focus
    o = bpy.data.objects.get(name) or bpy.data.objects.new(name, cd)
    if o.name not in sc.collection.objects:
        sc.collection.objects.link(o)
    o.location = loc
    q = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y")
    o.rotation_euler = (q @ Quaternion((0, 0, 1), math.radians(roll))).to_euler()
    sc.camera = o


# ---------------------------------------------------------------------------- photo pipeline (numpy, scene-linear)


def box_blur(a, r, axis):
    if r < 1:
        return a
    c = np.cumsum(np.pad(a, [(r + 1, r) if i == axis else (0, 0) for i in range(a.ndim)], mode="edge"), axis=axis)
    hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
    lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
    return (hi - lo) / (2 * r + 1)


def blur(a, sigma):
    """Gaussian approximated by three box blurs per axis."""
    r = max(int(round(math.sqrt(12 * sigma * sigma / 3 + 1) / 2)), 1)
    for axis in (0, 1):
        for _ in range(3):
            a = box_blur(a, r, axis)
    return a


def luminance(rgb):
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def meter(rgb):
    """Centre-weighted log average of the luminance, brightest 3 % ignored (windows, the bulb)."""
    h, w = rgb.shape[:2]
    y, x = np.mgrid[0:h, 0:w]
    wgt = np.exp(-(((x - w / 2) / (0.45 * w)) ** 2 + ((y - h / 2) / (0.45 * h)) ** 2))
    lum = np.maximum(luminance(rgb), 1e-6)
    cut = np.quantile(lum, 0.97)
    m = lum < cut
    return float(np.exp(np.sum(np.log(lum[m]) * wgt[m]) / np.sum(wgt[m])))


def grade(rgb, rng):
    h, w = rgb.shape[:2]
    # 1. exposure
    ev = math.log2(KEY / meter(rgb))
    img = rgb * 2.0 ** ev
    # 2. auto white balance, half strength: grey-world over the mid tones (a camera's AWB never fully removes a
    #    tungsten cast; the low sun stays warm too)
    lum = luminance(img)
    mid = (lum > 0.02) & (lum < 0.8)
    avg = img[mid].mean(axis=0)
    gain = np.clip((avg.mean() / avg) ** 0.5, 0.75, 1.5)   # phone AWB limits: never turns twilight into pure blue
    gain /= (gain * (0.2126, 0.7152, 0.0722)).sum()
    img = img * gain
    # 3. lens: veiling glare (a little of everything, very wide) + bloom around highlights
    hi = np.clip(img - 1.0, 0.0, 12.0)   # clamp: a bare bulb is ~1000x key, its glow must not fog the frame
    img = img + 0.010 * blur(np.minimum(img, 4.0), 0.06 * w) + 0.05 * blur(hi, 0.003 * w) + 0.004 * blur(hi, 0.02 * w)
    # 4. lateral chromatic aberration: red 0.06 % larger, blue 0.06 % smaller, around the centre
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for ch, s in ((0, 1.0006), (2, 0.9994)):
        sx = np.clip(((xx - w / 2) / s + w / 2).round().astype(int), 0, w - 1)
        sy = np.clip(((yy - h / 2) / s + h / 2).round().astype(int), 0, h - 1)
        img[..., ch] = img[sy, sx, ch]
    # 5. vignetting (cos^4-like falloff of a wide lens, softened by in-camera correction)
    r2 = ((xx - w / 2) ** 2 + (yy - h / 2) ** 2) / ((w / 2) ** 2 + (h / 2) ** 2)
    img = img * (1.0 - 0.28 * r2 ** 1.3)[..., None]
    # 6. sensor noise: photon (shot) noise grows with sqrt(signal), plus a little read noise; slightly blurred
    #    (demosaicing), luminance-heavy
    n = rng.standard_normal((h, w)).astype(np.float32)
    n = 0.6 * n + 0.4 * blur(n[..., None], 0.7)[..., 0]
    lum = np.maximum(luminance(img), 0.0)
    img = img + (0.012 * np.sqrt(lum) + 0.0015)[..., None] * n[..., None]
    return np.maximum(img, 0.0), ev, gain


def save_graded(sc, graded, png, look):
    """Scene-linear array (top row first) -> PNG through AgX + look (Blender's own view transform)."""
    h, w = graded.shape[:2]
    o = bpy.data.images.new(pathlib.Path(png).stem, w, h, float_buffer=True)
    o.colorspace_settings.name = "Linear Rec.709"
    o.pixels.foreach_set(np.concatenate([graded[::-1], np.ones((h, w, 1), np.float32)], axis=2).ravel())
    vs, im = sc.view_settings, sc.render.image_settings
    vs.view_transform, vs.exposure = "AgX", 0.0
    try:
        vs.look = look
    except TypeError:
        print("[shed] look not found:", look)
    fmt, depth = im.file_format, im.color_depth
    im.file_format, im.color_depth = "PNG", "8"
    o.save_render(str(png), scene=sc)
    im.file_format, im.color_depth = fmt, depth
    vs.view_transform, vs.look = "Standard", "None"
    bpy.data.images.remove(o)


def main():
    a = parse()
    bpy.ops.wm.open_mainfile(filepath=a.blend)
    sc = bpy.context.scene
    use_gpu(sc, "shed")
    sc.render.engine = "CYCLES"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces = 12, 6, 4
    sc.cycles.transmission_bounces, sc.cycles.transparent_max_bounces = 8, 16
    sc.cycles.sample_clamp_indirect = 20.0   # fireflies from the sun patch through glass
    sc.cycles.seed = 0
    sc.render.resolution_x, sc.render.resolution_y = (int(v) for v in a.res.split("x"))
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.view_settings.view_transform = "Standard"
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    states = list(STATES) if a.state == "all" else a.state.split(",")
    rng = np.random.default_rng(7)
    for st in states:
        setup_light(sc, STATES[st])
        for cam in a.cam.split(","):
            camera(sc, cam)
            exr = out / f"{st}_{cam}.exr"
            sc.render.filepath = str(exr)
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            dt = time.time() - t0
            im = bpy.data.images.load(str(exr), check_existing=False)
            w, h = im.size
            px = np.empty(w * h * 4, dtype=np.float32)
            im.pixels.foreach_get(px)
            rgb = px.reshape(h, w, 4)[::-1, :, :3].copy()   # top row first
            bpy.data.images.remove(im)
            graded, ev, gain = grade(rgb, rng)
            png = out / f"{st}_{cam}.png"
            save_graded(sc, graded, png, a.look)
            info = dict(state=st, cam=cam, seconds=round(dt, 1), exposure_ev=round(ev, 2),
                        wb_gain=[round(float(g), 3) for g in gain], metered=round(meter(rgb), 5))
            (out / f"{st}_{cam}.json").write_text(json.dumps(info, indent=1))
            print(f"[shed] {st}/{cam}: {dt:.1f} s, exposure {ev:+.2f} EV -> {png}", flush=True)


if __name__ == "__main__":
    main()
