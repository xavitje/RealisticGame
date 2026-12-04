"""Niveau 7: the district in Unreal Engine 5.8 - World Partition level (streaming), tiles as Nanite meshes, trees as
instances, physical light, walkable (fly-through) start position, cameras, then screenshots + fps (shoot.py).

Stage 1 (headless):  UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script=tools/unreal/build_district.py -unattended
                     -> masters + material instances for every tile material, imports every tile FBX (Nanite)
Stage 2 (editor):    write 'district' to Saved/lab_task.txt and start UnrealEditor.exe <uproject>
                     -> /Game/Maps/Wijk as a World Partition map: tile actors, trees, water, light, PlayerStart, cameras;
                        saved, then shoot.py measures fps and takes screenshots per camera and quits
HLOD (stage 3, headless): UnrealEditor-Cmd.exe <uproject> /Game/Maps/Wijk -run=WorldPartitionBuilderCommandlet
                     -Builder=WorldPartitionHLODsBuilder -AllowCommandletRendering
Reuses tools/unreal/build_level.py (niveau 6) for materials, import and light.
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

# LAB_TILES=stad: the city tiles of tools/city/city_scene.py (stad stap 3) into /Game/StadTegels (stage 1 only; the
# city goes into /Game/Maps/Wereld with build_world_city.py, not into a map of its own)
NAME = os.environ.get("LAB_TILES") or "grachtengordel_oost"
EXP = ROOT / "unreal" / "export" / NAME
G = {"stad": "/Game/StadTegels", "stad2": "/Game/Stad2Tegels"}.get(NAME, "/Game/Wijk")   # stad2: stadsplan v2 (step 6)
MAP = "/Game/Maps/Wijk"
eal = unreal.EditorAssetLibrary
# cameras (local m, as in niveau 6): the niveau 6 views of the Reguliersgracht + views of the rest of the district
CAMS = {
    "regulier_brug": ((-2.5, 110.0, 2.55), (2.0, 0.0, 0.6), 35.0),
    "regulier_kade": ((-11.2, 82.0, 1.65), (-6.5, 30.0, 4.0), 24.0),
    "herengracht": ((-60.0, 125.0, 1.7), (-160.0, 150.0, 4.0), 24.0),
    "keizersgracht": ((40.0, 10.0, 1.7), (140.0, 40.0, 4.0), 24.0),
    "prinsengracht": ((10.0, -120.0, 1.7), (-90.0, -100.0, 4.0), 24.0),
    "overzicht": ((-150.0, -250.0, 90.0), (50.0, 100.0, 0.0), 24.0),
}


def tiles():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(EXP.glob("tile_*.json"))]


# Wereld ronde 3: under the Unreal sun and tonemapper the Blender tints read salmon from a distance (pantiles peach,
# the plain 3DBAG walls pink): darker, more saturated here only (the Blender look stays). wereld_tint.py sets the same.
UE_TINT = {"Gevel_roof": (0.85, 0.55, 0.45), "Bag_wall": (0.55, 0.40, 0.35)}


def stage_assets():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    bl.G = G                       # tile meshes and instances go to /Game/Wijk (niveau 6 stays in /Game/Lab)
    infos = [json.loads(p.read_text(encoding="utf-8")) for p in EXP.glob("tile_*.json")]
    mats = {}
    for t in infos:
        mats.update(t["materials"])
    masters = dict(M_Scan=bl.master_scan(), M_Paint=bl.master_paint(), M_Simple=bl.master_simple(), M_Plant=bl.master_simple("M_Plant", plant=True),
                   M_Glass=bl.master_glass(), M_Leaf=bl.master_leaf(), M_Water=bl.master_water(bl.ripple_texture()),
                   M_Bark=bl.master_bark(), M_BagWall=bl.master_bag_wall())
    for m in masters.values():     # recreated masters lose the Nanite usage flag: Map Check then blocks the screenshots
        if not m.get_editor_property("used_with_nanite"):
            m.set_editor_property("used_with_nanite", True)
            unreal.MaterialEditingLibrary.recompile_material(m)
            eal.save_loaded_asset(m)
    for k in range(6):             # the niveau 6 tree prototypes get the world-projected bark (Rafi 27-11: stretched bark)
        tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{k}")
        if tm:
            slots = list(tm.get_editor_property("static_materials"))
            for smat in slots:
                if str(smat.material_slot_name).startswith("Prop_bark"):
                    smat.set_editor_property("material_interface", masters["M_Bark"])
            tm.set_editor_property("static_materials", slots)
            # v2: Nanite trees (890 non-Nanite trees with masked leaf cards overflowed the virtual shadow maps)
            ns = tm.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", True)
            tm.set_editor_property("nanite_settings", ns)
            eal.save_loaded_asset(tm)
    wood = bl.scan_textures("weathered_planks")
    mi, first = {}, {}
    for bname, info in mats.items():
        p = info.get("params", {})
        m = info["master"]
        same = json.dumps(info, sort_keys=True)     # 6905 names but only ~2000 different materials: share instances
        if same in first:
            mi[bname] = mi[first[same]]
            continue
        first[same] = bname
        safe = "".join(ch if ch.isalnum() else "_" for ch in bname)
        if m == "M_Scan" and bname.split(".")[0] == "Bag_wall":     # ronde 4: the window grid of background_wall()
            tx = bl.scan_textures(p["tex"])
            mi[bname] = bl.instance(safe, masters["M_BagWall"], dict(Diff=tx["diff"], Normal=tx["nor"], Rough=tx["rough"],
                                    Tint=UE_TINT["Bag_wall"], ScaleU=p["size_u"], ScaleV=p["size_v"]))
        elif m == "M_Scan":
            tx = bl.scan_textures(p["tex"])
            mi[bname] = bl.instance(safe, masters[m], dict(Diff=tx["diff"], Normal=tx["nor"], Rough=tx["rough"],
                                                            Tint=UE_TINT.get(bname.split(".")[0], p.get("tint", (1, 1, 1))),
                                                            ScaleU=p["size_u"], ScaleV=p["size_v"]))
        elif m == "M_Paint":
            mi[bname] = bl.instance(safe, masters[m], dict(Tint=p.get("tint", (0.8, 0.8, 0.76)), Normal=wood["nor"]))
        elif m == "M_Leaf":
            mi[bname] = bl.instance(safe, masters[m], dict(Diff=bl.texture(bl.DEC / (p.get("image") or "leaves_elm.png"))))
        elif m in ("M_Simple", "M_Plant"):
            mi[bname] = bl.instance(safe, masters[m], dict(Color=p["color"], Roughness=p["roughness"], Metallic=p["metallic"]))
        else:
            mi[bname] = masters[m]
    unreal.log_warning(f"[ue] {len(mi)} material instances")
    safe = {"".join(ch if ch.isalnum() else "_" for ch in k): k for k in mi}
    n = 0
    content = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    empty = 0
    for f in sorted(EXP.glob("tile_*.fbx")):
        path = f"{G}/Meshes/SM_{f.stem}"
        ua = content / G[len("/Game/"):] / "Meshes" / f"SM_{f.stem}.uasset"
        fresh = ua.exists() and ua.stat().st_mtime > f.stat().st_mtime    # v2: only tiles whose FBX changed
        if not fresh and eal.does_asset_exist(path):
            eal.delete_asset(path)      # a reimport keeps the old material slots (index 96 > Nanite's 64)
        sm = unreal.load_asset(path) if fresh else bl.import_fbx(f, nanite=False)   # Nanite once, at the end
        if sm is None:
            unreal.log_warning(f"[ue] import failed {f.name}")
            continue
        # all slots in one go: every set_material rebuilds the whole Nanite mesh (~1 min for a tile, 107 slots)
        slots = list(sm.get_editor_property("static_materials"))   # a list: items of an unreal.Array are copies
        for smat in slots:
            nm = str(smat.material_slot_name)
            base = nm[:-4] if nm[-4:-3] == "_" and nm[-3:].isdigit() else nm
            san = lambda t: "".join(ch if ch.isalnum() else "_" for ch in t)  # noqa: E731  (slot names keep the "-")
            key = safe.get(san(nm)) or safe.get(san(base))
            if key:
                smat.set_editor_property("material_interface", mi[key])
        sm.set_editor_property("static_materials", slots)
        # walkable: the player collides with the real triangles (streets, quays, fronts, bridges)
        bsu = sm.get_editor_property("body_setup")
        if bsu:     # tile_<k>_float (leaves, debris on the water): no simple shapes + simple-as-complex = no collision
            bsu.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX
                                    if f.stem.endswith(("_float", "_riet")) else unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        if not fresh and f.stem.endswith("_riet"):
            reed_lods(sm)       # 04-12: no Nanite (it erased the 1 cm stalks; preserve-area blew them up to sheets)
        elif not fresh:
            bl.enable_nanite(sm)        # v3: one Nanite build per tile instead of three (import, fallback, slots)
        eal.save_loaded_asset(sm)
        bad = [str(x.material_slot_name) for x in sm.get_editor_property("static_materials")
               if x.material_interface is None or x.material_interface.get_name() == "WorldGridMaterial"]
        if bad:
            unreal.log_warning(f"[ue] {f.stem}: no material for {bad[:8]}")
        empty += len(bad)
        n += 1
    unreal.log_warning(f"[ue] {n} tile meshes imported (Nanite), empty material slots: {empty}")
    if empty:
        raise RuntimeError(f"{empty} material slots without a material")      # the watchdog stops on this


def reed_lods(sm):
    """Reeds (~1.5 M triangles a lake tile) without Nanite: classic LODs, full detail only close by."""
    opts = unreal.EditorScriptingMeshReductionOptions()
    opts.set_editor_property("auto_compute_lod_screen_size", False)
    opts.set_editor_property("reduction_settings", [
        unreal.EditorScriptingMeshReductionSettings(percent_triangles=p_, screen_size=s_)
        for p_, s_ in ((1.0, 1.0), (0.35, 0.25), (0.1, 0.08))])
    sms = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    if sms.set_lods(sm, opts) < 0:
        raise RuntimeError(f"[ue] LODs failed for {sm.get_name()}")


def stage_level():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if eal.does_asset_exist(MAP):
        les.load_level(MAP)
        for actor in eas.get_all_level_actors():
            if not isinstance(actor, unreal.WorldSettings):
                eas.destroy_actor(actor)
    else:
        les.new_level(MAP, True)                # True = World Partition: tiles stream in and out around the player
    n_t, n_tree = 0, 0
    for t in tiles():
        sm = unreal.load_asset(f"{G}/Meshes/SM_tile_{t['tile']}")
        if sm:
            a = eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
            a.set_actor_label(f"Tile_{t['tile']}")
            n_t += 1
        for tr in t["trees"]:                    # the 6 elm prototypes of niveau 6 (/Game/Lab/Meshes/SM_tree_<k>)
            tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
            if tm:
                eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"]))
                n_tree += 1
    wz = -1.07
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    for ix in range(-6, 6):                      # water: 100 m planes under the whole district (hidden under the land)
        for iy in range(-6, 6):
            w = eas.spawn_actor_from_object(plane, unreal.Vector(ix * 10000 + 5000, -(iy * 10000 + 5000), wz * 100), unreal.Rotator())
            w.set_actor_scale3d(unreal.Vector(100, 100, 1))
            w.static_mesh_component.set_material(0, unreal.load_asset("/Game/Wijk/Materials/M_Water"))
    bl.setup_light(eas, 38.0, -125.0)
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, bl.ue((-12.6, 70.0, 1.0)))   # Reguliersgracht quay, 1 m from the water (-11 stood over the water, the busje drives at -14.9)
    ps.set_actor_rotation(unreal.Rotator(0, 0, 90), False)
    for name, (loc, tgt, focal) in CAMS.items():
        cam = eas.spawn_actor_from_class(unreal.CineCameraActor, bl.ue(loc))
        d = unreal.Vector(tgt[0] - loc[0], -(tgt[1] - loc[1]), tgt[2] - loc[2])
        cam.set_actor_rotation(d.rotator(), False)
        cam.set_actor_label(f"Cam_{name}")
        cc = cam.get_cine_camera_component()
        cc.set_editor_property("current_focal_length", focal)
        fb = cc.filmback
        fb.sensor_width, fb.sensor_height = 36.0, 20.25
        cc.set_editor_property("filmback", fb)
    # N7 v2: the district stays fully loaded (streaming swapped half of it for coarse HLOD stand-ins, Rafi 28-11)
    for actor in eas.get_all_level_actors():
        if not isinstance(actor, unreal.WorldSettings):
            try:
                actor.set_editor_property("is_spatially_loaded", False)
            except Exception:
                pass
    unreal.log(f"[ue] district level built: {n_t} tiles, {n_tree} trees")


_frames = [0]


def _save_then_shoot(dt):
    """Saving a World Partition map while the editor is still starting up asserts (CanResolveDataLayers, N7):
    save a few frames later, from the editor tick, then start the screenshots/fps (shoot.py)."""
    _frames[0] += 1
    if _frames[0] < 30:
        return
    unreal.unregister_slate_post_tick_callback(_handle)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.log("[ue] district level saved")
    import shoot  # noqa: F401  (screenshots, fps, quit)
    unreal.log(f"[ue] shoot registered, {len(shoot.cams)} cameras")


if os.environ.get("LAB_DISTRICT_LIB"):
    pass                                         # imported by build_world_city.py for tiles()
elif "district" in sys.argv:
    stage_level()
    _handle = unreal.register_slate_post_tick_callback(_save_then_shoot)
else:
    stage_assets()
