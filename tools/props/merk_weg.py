"""31-12 (Rafi: no real brands): the names and logos on the coats of the clothes shop, the barber and the base go out of their
textures. Only the letters: filled with the colour round them, plus the weave of the cloth beside them.
  1. UnrealEditor-Cmd <RealismLab> -run=pythonscript -script=<this file>      with MERK=uit: textures to $MERK_MAP/voor
  2. python tools/props/merk_weg.py clean <map>      voor/*.png -> na/*.png
  3. UnrealEditor <RealismLab> "-ExecCmds=py <this file>"                      with MERK=in: photo, import, photo. The map is not saved"""
import math
import os
import sys

P = "/Game/Stad/Props/"
TEX = dict(rood=P + "jas_rood/jas_rood/Textures/Image_0_003", rood_glans=P + "jas_rood/jas_rood/Textures/Image_1_002",
           wol=P + "jas_wol/jas_wol/Textures/Image_0_081", suede=P + "jas_suede/jas_suede/Textures/Image_0_080", hal=P + "jassen/jassen/Textures/Image_0_080")
# texture: (corners of the spot in the 4096 texture, +1 light letters / -1 dark ones, how much they differ; 0 = the whole spot,
#          then maybe a patch x, y, w, h of the same cloth to fill it with)
SPOT = dict(
    rood=[([(640, 1655), (860, 1655), (860, 1740), (640, 1740)], 1, 22), ([(2270, 3100), (2392, 3100), (2392, 3210), (2270, 3210)], 1, 22),
          ([(1625, 88), (1720, 88), (1720, 180), (1625, 180)], 1, 22), ([(3722, 2246), (3790, 2246), (3790, 2320), (3722, 2320)], 1, 60)],
    wol=[([(185, 290), (335, 290), (335, 425), (185, 425)], 1, 14), ([(3410, 24), (3575, 72), (3530, 208), (3370, 160)], 1, 18),
         ([(95, 2236), (103, 2236), (93, 2283), (87, 2283)], 1, 0)],
    suede=[([(352, 2050), (405, 2050), (405, 2145), (352, 2145)], -1, 10), ([(2775, 3860), (2935, 3860), (2935, 4015), (2775, 4015)], -1, 22)],
    # the scan of coats in the hall of the base: a Superdry label in three pieces, its hem print, the tiny letters round a badge
    hal=[([(3735, 1287), (3752, 1286), (3778, 1296), (3786, 1316), (3786, 1345), (3764, 1346), (3735, 1336)], 1, 0, (3708, 1300, 20, 20)),
         ([(3418, 1846), (3456, 1846), (3466, 1852), (3466, 1871), (3418, 1873)], 1, 0, (3392, 1857, 20, 10)),
         ([(2827, 1739), (2846, 1739), (2868, 1756), (2876, 1766), (2876, 1778), (2827, 1778)], 1, 0, (2803, 1750, 20, 20)),
         ([(2978, 1808), (3070, 1816), (3205, 1822), (3205, 1838), (3100, 1837), (3040, 1830), (2978, 1822)], 1, 0, (3050, 1780, 40, 20)),
         ([(536, 1185), (558, 1185), (558, 1208), (536, 1208)], 1, 0, (3708, 1300, 20, 20)), ([(2870, 1535), (2886, 1535), (2886, 1563), (2870, 1563)], 1, 0, (3708, 1300, 20, 20)),
         ([(1855, 1127), (1887, 1127), (1887, 1143), (1855, 1143)], 1, 0, (3050, 1780, 40, 20)),
         ([(round(2928 + q * math.cos(h * math.pi / 18)), round(1553 + q * math.sin(h * math.pi / 18))) for q, hs in ((19, range(37)), (15, range(36, -1, -1))) for h in hs], 1, 0)])


def clean(src, dst):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    os.makedirs(dst, exist_ok=True)
    for name, spots in SPOT.items():
        im = Image.open(f"{src}/{name}.png").convert("RGB")
        assert im.size[0] == 4096, (name, im.size)
        gloss = np.array(Image.open(f"{src}/{name}_glans.png").convert("RGB")) if name + "_glans" in TEX else None
        a = np.array(im).astype(np.float32)
        for poly, sign, t, *patch in spots:
            x0, y0 = max(0, min(p[0] for p in poly) - 90), max(0, min(p[1] for p in poly) - 90)
            x1, y1 = min(4096, max(p[0] for p in poly) + 90), min(4096, max(p[1] for p in poly) + 90)
            c = a[y0:y1, x0:x1]
            low = Image.fromarray(c.min(2).astype(np.uint8))            # white letters: every channel is high, also on red
            around = np.array(low.filter(ImageFilter.MedianFilter(41))).astype(np.float32)
            area = Image.new("L", low.size)
            ImageDraw.Draw(area).polygon([(p[0] - x0, p[1] - y0) for p in poly], fill=255)
            m = ((np.array(low) - around) * sign > t) & (np.array(area) > 0)
            m = np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0 if t else np.array(area) > 0
            assert m.sum() > 200, (name, poly, "no letters found")
            fill = c.copy()
            fill[m] = np.median(c[~m], axis=0)
            for _ in range(1500):                                       # the colour round the letters flows in
                b = np.pad(fill, ((1, 1), (1, 1), (0, 0)), "edge")
                fill[m] = ((b[:-2, 1:-1] + b[2:, 1:-1] + b[1:-1, :-2] + b[1:-1, 2:]) / 4)[m]
            soft = np.stack([np.array(Image.fromarray(fill[..., k].astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))) for k in range(3)], 2)
            weave = (fill - soft).clip(-6, 6)                           # the grain, not a seam or crease
            best = None
            for dx, dy in ((d * q, e * q) for q in (20, 35, 50, 70) for d in (-1, 0, 1) for e in (-1, 0, 1) if d or e):
                s = np.roll(m, (dy, dx), (0, 1))                        # where the weave comes from: beside the letters, calm cloth
                if not (s & m).any():
                    e2 = np.percentile(np.abs(weave[s]), 99)
                    if best is None or e2 < best[0]:
                        best = (e2, dx, dy)
            if best and best[0] > 1 and t > 14:                         # not on the plastic hanger and the tiny sleeve tag
                fill[m] += np.roll(weave, (-best[2], -best[1]), (0, 1))[m]
            if patch:
                px, py, w, h = patch[0]
                p = a[py:py + h, px:px + w]
                p = np.concatenate([np.concatenate([p, p[:, ::-1]], 1), np.concatenate([p[::-1], p[::-1, ::-1]], 1)], 0)      # mirrored: no hard joins
                yy, xx = np.nonzero(m)
                fill[yy, xx] = p[yy % (2 * h), xx % (2 * w)]
            a[y0:y1, x0:x1] = fill.clip(0, 255)
            if gloss is not None:
                gloss[y0:y1, x0:x1][np.array(area) > 0] = 0             # the letters shone too
            print(name, poly[0], f"{m.sum()} px", "weave from", best and best[1:])
        Image.fromarray(a.round().astype(np.uint8)).save(f"{dst}/{name}.png")
        if gloss is not None:
            Image.fromarray(gloss).save(f"{dst}/{name}_glans.png")


MAP = os.environ.get("MERK_MAP", "")


def export():
    import unreal
    for name, path in TEX.items():
        x = unreal.load_asset(path)
        task = unreal.AssetExportTask()
        task.set_editor_properties(dict(object=x, filename=f"{MAP}/voor/{name}.png", automated=True, prompt=False, replace_identical=True, exporter=unreal.TextureExporterPNG()))
        ok = unreal.Exporter.run_asset_export_task(task)
        unreal.log(f"[merk] {name} {ok} {x.blueprint_get_size_x()} " + str({k: str(x.get_editor_property(k)) for k in KEEP}))


KEEP = ("srgb", "compression_settings", "lod_group", "max_texture_size", "mip_gen_settings", "virtual_texture_streaming", "never_stream", "flip_green_channel")


def put_in():
    import unreal
    for name, path in TEX.items():
        x = unreal.load_asset(path)
        old = {k: x.get_editor_property(k) for k in KEEP}
        d, n = path.rsplit("/", 1)
        f = unreal.TextureFactory()
        f.set_editor_property("create_material", False)
        task = unreal.AssetImportTask()
        task.set_editor_properties(dict(filename=f"{MAP}/na/{name}.png", destination_path=d, destination_name=n, factory=f, automated=True, replace_existing=True, save=False))
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        x = unreal.load_asset(path)
        for k, v in old.items():
            if x.get_editor_property(k) != v:
                x.set_editor_property(k, v)
        ok = unreal.EditorAssetLibrary.save_asset(path, False)
        unreal.log(f"[merk] in {name} saved {ok} " + str({k: str(x.get_editor_property(k)) for k in KEEP} == {k: str(v) for k, v in old.items()}))


# close-up photos: name, mesh, spot in the texture (u, v), mesh turned so that spot looks at the camera
SHOTS = [("rood_borst", "jas_rood", 750, 1697, 38), ("rood_mouw", "jas_rood", 2330, 3155, 38), ("rood_schouder", "jas_rood", 1672, 134, 38),
         ("wol_kraag", "jas_wol", 3472, 116, 45), ("wol_hanger", "jas_wol", 260, 357, 45), ("suede_kraag", "jas_suede", 2855, 3938, 45),
         ("hal_label", "jassen", 3725, 2 * 1315, 25), ("hal_zoom", "jassen", 3080, 2 * 1815, 45), ("hal_embleem", "jassen", 2928, 2 * 1553, 25)]      # half as high: v x 2
S, state = {}, dict(ready=False, i=0, f=0, when="voor")


def setup():
    import unreal
    V, R = unreal.Vector, unreal.Rotator
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level(f"/Temp/Merk{os.getpid()}")
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, V(0, 0, 0))
    sun.light_component.set_editor_property("intensity", 5.0)
    eas.spawn_actor_from_class(unreal.SkyLight, V(0, 0, 0)).light_component.set_editor_property("real_time_capture", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, V(0, 0, 0))
    S.update(sun=sun, cam=eas.spawn_actor_from_class(unreal.CameraActor, V(0, 0, 0)), spots={})
    S["cam"].camera_component.set_editor_property("field_of_view", 30.0)
    S["cam"].camera_component.set_editor_property("constrain_aspect_ratio", False)
    for i, mesh in enumerate(sorted({s[1] for s in SHOTS})):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, V(400 * i, 0, 300))
        a.static_mesh_component.set_static_mesh(unreal.load_asset(f"{P}{mesh}/{mesh}/StaticMeshes/{mesh}"))
        S[mesh] = a
        vert, tri, nrm, uv, _ = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(a.static_mesh_component.static_mesh, 0, 0)
        uvs = [(q.x, q.y) for q in uv]
        for name, m2, u, v, _ in SHOTS:         # where the spot of the texture sits on the coat
            if m2 == mesh:
                n = min(range(0, len(tri), 3), key=lambda f: sum((sum(uvs[tri[f + k]][c] for k in range(3)) / 3 - (u, v)[c] / 4096) ** 2 for c in (0, 1)))
                at = [vert[tri[n + k]] for k in range(3)]
                d = (nrm[tri[n]] + nrm[tri[n + 1]] + nrm[tri[n + 2]]).normal()
                S["spots"][name] = ((at[0] + at[1] + at[2]) / 3.0, d)
                unreal.log(f"[merk] {name} at {S['spots'][name]}")


def tick(dt):
    import unreal
    V, R = unreal.Vector, unreal.Rotator
    if not state["ready"]:
        if "go" not in S:
            S["go"] = True          # new_level ticks Slate itself: without this, setup runs nested
            setup()
            state["ready"] = True
        return
    if state["i"] >= len(SHOTS):
        if state["when"] == "voor":
            state.update(when="na", i=0, f=-99999)       # first: the import ticks Slate itself and would start this again
            put_in()
            state["f"] = 0
            return
        unreal.log("[merk] done")
        unreal.unregister_slate_post_tick_callback(S["handle"])
        unreal.SystemLibrary.quit_editor()
        return
    name, mesh, u, v, dist = SHOTS[state["i"]]
    if state["f"] == 5:
        p, n = S["spots"][name]
        at = S[mesh].get_actor_location() + p
        rot = unreal.MathLibrary.make_rot_from_x(n * -1.0)
        S["sun"].set_actor_rotation(unreal.MathLibrary.make_rot_from_x(n * -1.0 + V(0.3, 0.3, -0.5)), False)
        S["cam"].set_actor_location_and_rotation(at + n * dist * 2.2, rot, False, True)
        unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(at + n * dist * 2.2, rot)
    elif state["f"] == (500 if state["i"] == 0 else 90):
        unreal.AutomationLibrary.take_high_res_screenshot(800, 800, f"merk_{name}_{state['when']}.png", camera=S["cam"])
    elif state["f"] > (525 if state["i"] == 0 else 115):
        state.update(i=state["i"] + 1, f=-1)
    state["f"] += 1


ONLY = os.environ.get("MERK_ALLEEN", "")        # one coat: rood, wol, suede or hal
if ONLY:
    TEX = {k: v for k, v in TEX.items() if k.split("_")[0] == ONLY}
    SPOT = {ONLY: SPOT[ONLY]}
    SHOTS = [s for s in SHOTS if s[0].startswith(ONLY)]

if len(sys.argv) > 1 and sys.argv[1] == "clean":
    clean(sys.argv[2] + "/voor", sys.argv[2] + "/na")
elif os.environ.get("MERK") == "uit":
    export()
elif os.environ.get("MERK") == "in":
    import unreal
    S["handle"] = unreal.register_slate_post_tick_callback(tick)
