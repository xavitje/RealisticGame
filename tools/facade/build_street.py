"""Niveau 5: ten random canal houses side by side on a quay, rendered like photos (same light and photo pipeline as
niveau 4), plus the LOD test.

Run:  blender -b --factory-startup -P tools/facade/build_street.py -- [--seed 5] [--n 10] [--lod 0]
          [--cams gevels,straat,detail] [--samples 256] [--res 1920x1080] [--out renders/niveau5]
      --lodtest renders one house in LOD 0/1/2 close and far (writes lod_<l>_<dist>.png + triangle counts)
Writes OUT/<cam>.png (+ .json with exposure, seeds and the specs, so a street can be rebuilt exactly).
Street: houses along x from 0, facades in y = 0 facing -y; quay of klinkers 5 m wide; canal water beyond.
"""
import argparse
import json
import math
import pathlib
import random
import sys
import time

import bpy
import numpy as np
from mathutils import Quaternion, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "tools" / "lookdev"))
sys.path.insert(0, str(ROOT / "tools" / "room"))
import gevel  # noqa: E402
import street_props  # noqa: E402
import build_shed as bs  # noqa: E402
import render_shed as rs  # noqa: E402
from cycles_gpu import use_gpu  # noqa: E402

QUAY = 5.0
CANAL = 25.0           # water width of an Amsterdam main canal (Herengracht ~25 m between the quay walls)
FAR = -QUAY - 0.3 - CANAL
SUN = dict(sun_el=38.0, sun_az=-125.0)     # afternoon sun from the left-front, so facades get raking light


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--lod", type=int, default=0)
    ap.add_argument("--cams", default="gevels,straat,detail,kade,raam")
    ap.add_argument("--samples", type=int, default=256)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--out", default=str(ROOT / "renders" / "niveau5"))
    ap.add_argument("--lodtest", action="store_true")
    ap.add_argument("--look", default="AgX - Medium High Contrast")
    return ap.parse_args(argv)


def street_specs(seed, n):
    """n random houses; neighbours never get the same gable twice in a row or the same brick (looks copied)."""
    rng = random.Random(seed)
    specs = []
    while len(specs) < n:
        s = gevel.random_spec(rng)
        if specs and (s["gable"] == specs[-1]["gable"] or s["brick"] == specs[-1]["brick"]):
            continue
        try:
            gevel.check_spec(s)
        except ValueError:
            continue
        specs.append(s)
    # a canal is never all houses: make sure a few ground floors are shops (winkelpui), as in the CC0 photos
    shops = [s for s in specs if s.get("shop")]
    for s in rng.sample([s for s in specs if not s.get("shop")], max(0, 2 - len(shops))):
        s["shop"] = True
    return specs


def water_surface(mat, coll, length):
    """Canal water ~0.9 m below the quay: Blender's Ocean modifier (FFT waves from a wind spectrum, the same maths as
    open-water simulators) at canal scale: 3 m/s breeze over 25 m of water gives ripples of a few cm, not a flat mirror
    and not noise streaks. 25 m tiles repeated along the canal."""
    o = bpy.data.objects.new("Water", bpy.data.meshes.new("Water"))
    coll.objects.link(o)
    tiles = int((length + 400) / 25.0) + 1
    oc = o.modifiers.new("Ocean", "OCEAN")
    oc.geometry_mode, oc.resolution, oc.spatial_size = "GENERATE", 14, 25
    oc.repeat_x, oc.repeat_y = tiles, 1
    oc.wind_velocity, oc.wave_scale, oc.choppiness, oc.wave_alignment = 2.0, 0.04, 0.6, 0.4   # +-4 cm; wave_scale 0.6 made a rough sea
    oc.wave_direction, oc.random_seed, oc.time = 0.3, 7, 3.0
    o.location = (-200.0 + 12.5, FAR + 12.5, -0.92)   # each 25 m tile is centred on the origin, repeats run +x
    o.data.materials.append(mat)
    o.data.shade_smooth() if hasattr(o.data, "shade_smooth") else None
    return o


def algae_material():
    m = bpy.data.materials.get("Quay_algae")
    if m:
        return m
    m = bs.simple("Quay_algae", (0.018, 0.024, 0.011), 0.5, noise=0.5, scale=3.0)
    return m


def ground(coll, length):
    klinkers = bs.lib("klinkers", "Quay_klinkers", dirt=0.45, wear=0.3)
    edge = bs.lib("baksteen", "Quay_wall", dirt=0.5, color=(0.55, 0.45, 0.42))
    water = bpy.data.materials.new("Canal_water")
    water.use_nodes = True
    nt = water.node_tree
    g = bs.matlib.G(nt)
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.010, 0.013, 0.008, 1.0)   # murky green-brown canal water
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Roughness"].default_value = 0.02     # crisp reflection, broken up by the ripples (bump), not blurred
    pos = g.n("NewGeometry").outputs["Position"]
    # small wind ripples (10-30 cm) on a slow swell: no long mirror streaks
    wav = g.n("VectorMath", {0: pos, 1: (1.0, 2.2, 1.0)}, operation="MULTIPLY").outputs[0]
    # wind ripples are short (5-20 cm) and steep enough to mix sky and houses in the reflection
    h = g.math("ADD", g.math("MULTIPLY", g.noise(wav, 22.0, detail=6.0, rough=0.55), 1.0),
               g.math("MULTIPLY", g.noise(wav, 4.0, detail=4.0), 0.5))
    bump = g.n("Bump", {"Height": h, "Strength": 0.08, "Distance": 0.006})   # fine cat's-paws on top of the ocean waves
    g.feed(b.inputs["Normal"], bump.outputs[0])
    out = [bs.slab("Quay", (-80, -QUAY, -0.30), (length + 80, 0.0, 0.0), klinkers, coll=coll),
           bs.slab("Quay_edge", (-80, -QUAY - 0.3, -2.0), (length + 80, -QUAY, 0.02), edge, coll=coll),
           water_surface(water, coll, length),
           # tide mark on both quay walls: wet, dark and green with algae a hand's width above and below the water
           bs.slab("Algae_near", (-200, -QUAY - 0.302, -1.25), (length + 200, -QUAY - 0.3, -0.72), algae_material(), coll=coll),
           bs.slab("Algae_far", (-200, FAR, -1.25), (length + 200, FAR + 0.002, -0.72), algae_material(), coll=coll),
           bs.slab("Far_wall", (-200, FAR - 0.3, -2.0), (length + 200, FAR, 0.02), edge, coll=coll),
           bs.slab("Far_bank", (-200, FAR - 40, -0.3), (length + 200, FAR - 0.3, 0.0), klinkers, coll=coll)]
    # kerb between quay and the house fronts (stoep): a blue-stone edge 1.6 m out from the facades
    out.append(bs.slab("Kerb", (-80, -1.75, 0.0), (length + 80, -1.60, 0.12), bpy.data.materials["Gevel_bluestone"],
                       coll=coll))
    return out


def _light(sc):
    """Physical sky + sun (same model as niveau 4, without the shed's bulb)."""
    w = bpy.data.worlds.new("Sky")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type, sky.sun_disc = "MULTIPLE_SCATTERING", False
    sky.sun_elevation = math.radians(SUN["sun_el"])
    sky.sun_rotation = math.radians(90.0 - SUN["sun_az"])
    bg = nt.nodes.new("ShaderNodeBackground")
    o = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], o.inputs[0])
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sc.collection.objects.link(sun)
    el, az = math.radians(SUN["sun_el"]), math.radians(SUN["sun_az"])
    to_sun = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()
    sun.data.angle = math.radians(0.53)
    rgb = rs.sun_irradiance(SUN["sun_el"])
    y = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    sun.data.energy, sun.data.color = y, [c / y for c in rgb]


def camera(sc, name, loc, tgt, focal, roll=0.0, ortho=None):
    cd = bpy.data.cameras.new(name)
    cd.sensor_width, cd.lens, cd.clip_start, cd.clip_end = 36.0, focal, 0.1, 2000.0
    if ortho:
        cd.type, cd.ortho_scale = "ORTHO", ortho
    o = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(o)
    o.location = loc
    q = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y")
    o.rotation_euler = (q @ Quaternion((0, 0, 1), math.radians(roll))).to_euler()
    sc.camera = o
    return o


NEAR = 18.0      # m: beyond this a 6 mm joint is under a pixel at 1080p with a 24-35 mm lens, bump looks the same


def relief_lod(sc):
    """Per render: facades within NEAR of the camera get real displacement (adaptive subdivision), the rest bump only.
    Before this, every facade in view was diced to 1.5 px, also the ones 60 m away (N5 round 3: 70-155 s per image)."""
    bpy.context.view_layer.update()      # a camera made a moment ago still has an identity matrix_world (lesson 28)
    cam = sc.camera
    cp = cam.matrix_world.translation
    ortho = cam.data.type == "ORTHO"
    n = 0
    for o in bpy.data.objects:
        mod = o.modifiers.get("Dice")
        if mod is None:
            continue
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        q = Vector([min(max(cp[i], lo[i]), hi[i]) for i in range(3)])
        near = (not ortho) and (q - cp).length < NEAR
        mod.show_render = near
        for sl in o.material_slots:
            if sl.material and sl.material.name.startswith("Brick_"):
                sl.material.displacement_method = "BOTH" if near else "BUMP"
        n += near
    return n


def render(sc, name, out, rng, look, meta, ev_extra=0.0):
    """ev_extra: on top of the automatic exposure, for a frame full of white paper (metered to grey otherwise)."""
    exr = out / f"{name}.exr"
    sc.render.filepath = str(exr)
    near = relief_lod(sc)
    print(f"[street] {name}: real relief on {near} facade parts", flush=True)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    im = bpy.data.images.load(str(exr), check_existing=False)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    rgb = px.reshape(h, w, 4)[::-1, :, :3].copy()
    bpy.data.images.remove(im)
    graded, ev, gain = rs.grade(rgb, rng)
    rs.save_graded(sc, graded * 2.0 ** ev_extra, out / f"{name}.png", look)
    (out / f"{name}.json").write_text(json.dumps(dict(meta, seconds=round(dt, 1), exposure_ev=round(ev, 2)), indent=1))
    print(f"[street] {name}: {dt:.1f} s, exposure {ev:+.2f} EV", flush=True)


def setup(a):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    use_gpu(sc, "street")
    sc.render.engine = "CYCLES"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.cycles.sample_clamp_indirect = 20.0
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_depth = "32"
    sc.view_settings.view_transform = "Standard"
    _light(sc)
    return sc


def main():
    a = parse()
    sc = setup(a)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    mats = gevel.materials()
    coll = sc.collection
    if a.lodtest:
        lodtest(sc, a, out, mats, rng)
        return
    specs = street_specs(a.seed, a.n)
    x, xs = 0.0, []
    tris = 0
    for s in specs:
        objs = gevel.build(s, x0=x, lod=a.lod, mats=mats, coll=coll)
        tris += gevel.tri_count(objs)
        xs.append(x)
        x += s["width"]
    length = x
    # the street goes on: more houses on both sides in LOD 2 (cheap), so no camera sees the end of the row
    frng = random.Random(a.seed + 1000)
    xl, xr = 0.0, length
    for k in range(8):
        for side in (-1, 1):
            s = gevel.random_spec(frng)
            if side < 0:
                xl -= s["width"]
                gevel.build(s, x0=xl, lod=2, mats=mats, coll=coll)
            else:
                gevel.build(s, x0=xr, lod=2, mats=mats, coll=coll)
                xr += s["width"]
    ground(coll, length)
    xo = -60.0
    while xo < length + 60.0:
        s2 = gevel.random_spec(frng)
        piv = gevel.build(s2, x0=0.0, lod=2, mats=mats, coll=coll)[0].parent
        piv.location = (xo + s2["width"], FAR - 5.3, 0.0)   # facade 5 m back from the far quay wall, facing +y
        piv.rotation_euler.z = math.pi
        xo += s2["width"]
    props = street_props.populate(coll, xl + 5.0, xr - 5.0, random.Random(a.seed + 7))
    meta = dict(seed=a.seed, lod=a.lod, triangles=tris, specs=specs, xs=xs)
    print(f"[street] {len(specs)} houses, {length:.1f} m, {tris} triangles (LOD {a.lod})", flush=True)
    cams = a.cams.split(",")
    resx, resy = (int(v) for v in a.res.split("x"))
    hmax = max(sum(s["floors"]) for s in specs) + 6.0
    if "gevels" in cams:          # elevation: the ten facades side by side, straight on (ortho, like a drawing)
        sc.render.resolution_x, sc.render.resolution_y = resx * 2, int(resx * 2 * (hmax + 2) / (length + 2))
        camera(sc, "gevels", (length / 2, -20, hmax / 2), (length / 2, 0, hmax / 2), 50, ortho=length + 2)
        for o in props:
            o.hide_render = True
        render(sc, "gevels", out, rng, a.look, meta)
        for o in props:
            o.hide_render = False
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    if "straat" in cams:          # standing on the far bank of the canal, a little to the side
        # as most canal photos: from a bridge, ~4.5 m above the water, so the canal is in the picture
        camera(sc, "straat", (length * 0.30, FAR + 2.0, 4.6), (length * 0.55, 0, 6.0), 28, roll=-0.4)
        render(sc, "straat", out, rng, a.look, meta)
    if "detail" in cams:          # on the quay, two houses up close
        i = min(3, len(specs) - 1)
        cx = xs[i] + specs[i]["width"] / 2
        camera(sc, "detail", (cx - 4.0, -4.6, 1.65), (cx + 0.5, 0, 5.5), 24, roll=0.5)
        render(sc, "detail", out, rng, a.look, meta)
    if "raam" in cams:            # up close: one ground-floor window, brick relief and old glass in raking light
        i = min(5, len(specs) - 1)
        cx = xs[i] + specs[i]["width"] * 0.62
        camera(sc, "raam", (cx - 1.1, -2.2, 1.75), (cx + 0.3, 0, 2.3), 35, roll=0.8)
        render(sc, "raam", out, rng, a.look, meta)
    if "kade" in cams:            # walking along the quay: trees, bollards, bikes and the facades receding
        camera(sc, "kade", (xs[1], -3.0, 1.65), (xs[1] + 25.0, -0.8, 4.5), 28, roll=-0.6)
        render(sc, "kade", out, rng, a.look, meta)


def lodtest(sc, a, out, mats, rng):
    """One house three times (LOD 0, 1, 2) side by side, seen up close and from 60 m; triangle counts per LOD."""
    spec = street_specs(a.seed, 4)[3]
    W = spec["width"]
    counts = {}
    for lod in range(3):
        objs = gevel.build(spec, x0=lod * (W + 3.0), lod=lod, mats=mats, coll=sc.collection)
        counts[lod] = gevel.tri_count(objs)
    ground(sc.collection, 3 * W + 6)
    resx, resy = (int(v) for v in a.res.split("x"))
    sc.render.resolution_x, sc.render.resolution_y = resx, resy
    meta = dict(seed=a.seed, spec=spec, triangles=counts)
    L = 3 * W + 6
    camera(sc, "lod_dichtbij", (L / 2, -14.0, 3.0), (L / 2, 0, 7.5), 24)
    render(sc, "lod_dichtbij", out, rng, a.look, meta)
    camera(sc, "lod_veraf", (L / 2, -70.0, 2.0), (L / 2, 0, 7.5), 50)
    render(sc, "lod_veraf", out, rng, a.look, meta)
    print("[street] triangles per LOD:", counts, flush=True)


if __name__ == "__main__":
    main()
