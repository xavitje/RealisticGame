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
G = {"stad": "/Game/StadTegels", "stad2": "/Game/Stad2Tegels", "polder": "/Game/PolderTegels"}.get(NAME, "/Game/Wijk")   # stad2: stadsplan v2 (step 6)
MAP = "/Game/Maps/Wijk"
# yard: asphalt_04 is the grey smooth concrete, concrete_floor_02 (grimy, beige) only as dirt patches (06-12)
# polder ground (LAB_TILES=polder): material -> M_Field (scan A, scan B, share of B as in polder2.field_mat, Size m,
# Macro m, Tint), the layers of polder2.M() / polder_full; yard concrete and klinkers projected the same way
FIELD = dict(P_wei=("Grass001", "Grass002", 0.4, 2.0, 28, (0.84, 0.95, 0.74)),       # 06-12: greener, to meet the tufts
             P_wei2=("Grass002", "Grass001", 0.2, 2.0, 22, (0.8, 0.93, 0.72)),
             P_maai=("Grass003", "Grass001", 0.6, 2.0, 30, (1.05, 1.05, 0.85)),
             P_ver=("Grass001", "Grass002", 0.7, 2.5, 120, (1, 1, 1)),
             P_akker=("brown_mud_02", "farm_soil", 0.6, 3.0, 40, (0.86, 0.78, 0.60)),
             P_berm=("Grass001", "Grass003", 0.2, 2.0, 8, (0.66, 0.76, 0.52)),  # 06-12: withered_grass read as gravel; darker, under the tufts
             P_hooi=("withered_grass", "Grass003", -1.5, 1.5, 6, (0.85, 0.90, 0.62)),
             PF_maistop=("Grass002", "Grass001", 0.3, 3.0, 25, (1, 1, 1)),
             PF_zwad=("withered_grass", "Grass003", 0.2, 1.5, 5, (1, 1, 1)),
             P_slib=("brown_mud_02", "brown_mud_02", 0.0, 1.3, 10, (0.8, 0.78, 0.74)),
             P_erfbeton=("asphalt_04", "concrete_floor_02", -0.3, 3.0, 6, (0.88, 0.88, 0.88)),
             PF_erfbeton=("asphalt_04", "concrete_floor_02", -0.3, 3.0, 6, (0.88, 0.88, 0.88)),
             P_beton=("asphalt_04", "concrete_floor_02", -0.6, 3.0, 9, (0.9, 0.9, 0.9)),
             RB_grind=("asphalt_04", "concrete_floor_02", -0.3, 3.0, 6, (0.85, 0.85, 0.85)))
DESAT = 0.35       # grass scans desaturated toward the yellow-green of the Blender meadows
LEAFY = ("leaf", "lf_", "twig", "blad", "needle", "m_branch", "foliage", "cluster")   # scan images that are cards (alpha); the rest is bark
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
# meadow blades: was (1.5, 1.5, 1.15) / 0.6, yellow tufts in the sun up close (Rafi 07-12)
GRASS_TINT, GRASS_TRANS = (1.05, 1.2, 0.8), 0.35
UE_TINT = {"Gevel_roof": (0.85, 0.55, 0.45), "Bag_wall": (0.55, 0.40, 0.35),
           "koe_2": (0.40, 0.36, 0.60),
           "Real_klinkers": (0.50, 0.40, 0.70)}   # yellow klinker scan read ochre/sand in the city (audit 09-12, klinker_tint.py)     # the Tripo cow texture is orange (Rafi 07-12): to a dark red-brown MRIJ


def stage_assets():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    bl.G = G                       # tile meshes and instances go to /Game/Wijk (niveau 6 stays in /Game/Lab)
    infos = [json.loads(p.read_text(encoding="utf-8")) for p in EXP.glob("tile_*.json")]
    mats = {}
    for t in infos:
        mats.update(t["materials"])
    import_tiles(existing() if os.environ.get("LAB_MI") == "blijf" else materials(mats))


def existing():
    """LAB_MI=blijf (28-12): the material instances as they are in the game, nothing rewritten; only the masters' usage flags
    are checked. For LAB_KEYS only."""
    for path in eal.list_assets(f"{G}/Materials", recursive=False):
        m = unreal.load_asset(path)
        if isinstance(m, unreal.Material):
            for use in (unreal.MaterialUsage.MATUSAGE_NANITE, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES):
                unreal.MaterialEditingLibrary.set_material_usage(m, use)
            unreal.MaterialEditingLibrary.recompile_material(m)
            eal.save_loaded_asset(m, False)
            unreal.log_warning(f"[ue] {m.get_name()}: nanite {m.get_editor_property('used_with_nanite')}, "
                               f"ism {m.get_editor_property('used_with_instanced_static_meshes')}")
    keys, old = set(os.environ["LAB_KEYS"].split(",")), {}
    mats = {b for k in keys for b in json.loads((EXP / f"tile_{k}.json").read_text(encoding="utf-8"))["materials"]}
    for k in keys:                 # equal materials share one instance under the first one's name: ask the mesh that is there now
        for layer in ("", "_float", "_props"):
            sm = unreal.load_asset(f"{G}/Meshes/SM_tile_{k}{layer}")
            old.update({str(s.material_slot_name): s.material_interface for s in sm.static_materials} if sm else {})
    mi = {b: old.get(b) or unreal.load_asset(f"{G}/Materials/Instances/MI_{''.join(ch if ch.isalnum() else '_' for ch in b)}") for b in mats}
    gone = [b for b, m in mi.items() if m is None]
    assert not gone, f"no instance in the game for {gone}"
    return mi


def materials(mats):
    masters = dict(M_Scan=bl.master_scan(), M_ScanMoss=bl.master_scan_moss(), M_Paint=bl.master_paint(), M_Simple=bl.master_simple(), M_Plant=bl.master_simple("M_Plant", plant=True),
                   M_Glass=bl.master_glass(), M_Leaf=bl.master_leaf(), M_Water=bl.master_water(bl.ripple_texture()),
                   M_Bark=bl.master_bark(), M_BagWall=bl.master_bag_wall(), M_Field=bl.master_field(),
                   M_LeafBark=bl.master_leaf("M_LeafBark", foliage=False),
                   # shop windows (10-12); kept, not recreated: the museum's glass points at it too
                   M_GlassClear=unreal.load_asset(f"{bl.G}/Materials/M_GlassClear") or bl.master_glass_clear())
    # 10-12: house windows (gevel.window_uv): M_Interior from interior_master.py (M_Glass if it is not built yet)
    masters["M_Interior"] = unreal.load_asset("/Game/Lab/Materials/M_Interior") or masters["M_Glass"]   # interior_master.py: one master for all tile sets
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
        elif NAME == "polder" and bname.split(".")[0] in FIELD:
            a, b, w, size, macro, tint = FIELD[bname.split(".")[0]]
            ta, tb = bl.scan_textures(a), bl.scan_textures(b)
            mi[bname] = bl.instance(safe, masters["M_Field"], dict(
                DiffA=ta["diff"], NormA=ta["nor"], RoughA=ta["rough"], DiffB=tb["diff"], NormB=tb["nor"],
                RoughB=tb["rough"], Size=size, Macro=macro, BLo=0.5 - 0.25 * w, BHi=0.75 - 0.25 * w, Tint=tint,
                Desat=DESAT if "Grass" in a else 0.3 if ("beton" in bname or "grind" in bname) else 0.0))
        elif m == "M_Scan" and bname.split(".")[0] == "Real_grass" and bl.eal.does_asset_exist(f"{bl.G}/Materials/Instances/MI_{safe}"):
            mi[bname] = unreal.load_asset(f"{bl.G}/Materials/Instances/MI_{safe}")   # 12-12: keep polder_rand_field's M_Field lawn; a re-import put it back on the glossy scan
        elif m == "M_ScanMoss":    # 12-12: binnenstad stoeptegels with moss in the joints (Rafi round 3)
            tx = bl.scan_textures(p["tex"])
            mi[bname] = bl.instance(safe, masters[m], dict(Diff=tx["diff"], Normal=tx["nor"], Rough=tx["rough"],
                                                            Tint=p.get("tint", (1, 1, 1)), ScaleU=p["size_u"],
                                                            ScaleV=p["size_v"], Moss=p["moss"] * 1.6))   # finer under the UE sun: 1.6 matched the Blender look (shots mos2)
        elif m == "M_Scan":
            tx = bl.scan_textures(p["tex"])
            mi[bname] = bl.instance(safe, masters[m], dict(Diff=tx["diff"], Normal=tx["nor"], Rough=tx["rough"],
                                                            Tint=UE_TINT.get(bname.split(".")[0], p.get("tint", (1, 1, 1))),
                                                            ScaleU=p["size_u"], ScaleV=p["size_v"]))
        elif m == "M_Paint":
            mi[bname] = bl.instance(safe, masters[m], dict(Tint=p.get("tint", (0.8, 0.8, 0.76)), Normal=wood["nor"]))
        elif m == "M_Leaf" and NAME == "polder" and not p.get("foliage") and not any(k in bname.lower() for k in LEAFY):
            tint = next((v for k, v in UE_TINT.items() if os.path.basename(p["image"]).startswith(k + "_")), (1, 1, 1))
            mi[bname] = bl.instance(safe, masters["M_LeafBark"], dict(Diff=bl.texture(bl.DEC / p["image"]), Tint=tint))
        elif m == "M_Leaf" and NAME == "polder":    # scan leaves: darker, matter, less sun through (white from afar)
            tex = bl.texture(bl.DEC / p["image"])
            # the leaf cards are ~70 % transparent: plain alpha mips fall under the clip far away and only the pale
            # twigs stay (the white willows of 05-12); keep the coverage of every mip
            tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
            tex.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, 0.33))
            bl.eal.save_loaded_asset(tex)
            twig = "twig" in bname.lower()
            if p.get("foliage"):                    # meadow blades (Poly Haven, olive 0.36): lighter, sun through
                look = dict(Tint=GRASS_TINT, Trans=GRASS_TRANS, Rough=0.75, Spec=0.3)
            else:
                look = dict(Tint=(0.55, 0.55, 0.5) if twig else (0.8, 0.82, 0.78), Trans=0.25, Rough=0.8, Spec=0.25)
            mi[bname] = bl.instance(safe, masters[m], dict(Diff=tex, **look))
        elif NAME == "polder" and bname.split(".")[0] == "G_plant":    # reeds: the Blender tint attribute is not in the FBX
            mi[bname] = bl.instance(safe, masters["M_Plant"], dict(Color=(0.30, 0.33, 0.17), Roughness=0.75, Metallic=0.0))
        elif m == "M_Leaf":
            mi[bname] = bl.instance(safe, masters[m], dict(Diff=bl.texture(bl.DEC / (p.get("image") or "leaves_elm.png"))))
        elif m in ("M_Simple", "M_Plant"):
            mi[bname] = bl.instance(safe, masters[m], dict(Color=p["color"], Roughness=p["roughness"], Metallic=p["metallic"]))
        else:
            mi[bname] = masters[m]
    unreal.log_warning(f"[ue] {len(mi)} material instances")
    return mi


def import_tiles(mi):
    safe = {"".join(ch if ch.isalnum() else "_" for ch in k): k for k in mi}
    n = 0
    content = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()))
    empty = 0
    keys = set(filter(None, os.environ.get("LAB_KEYS", "").split(",")))     # only these tiles (and their layers)
    for f in sorted(EXP.glob("tile_*.fbx")):
        if keys and f.stem[5:].replace("_props", "").replace("_float", "").replace("_riet", "").replace("_dun", "").replace("_winkel", "").replace("_waar", "").replace("_etalage", "") not in keys:
            continue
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
                                    if f.stem.endswith(("_float", "_riet")) or "_proto_" in f.stem
                                    else unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        # polder: the decimated scans (tile_proto_<scan>, thinned leaf cards) stay non-Nanite like the reeds
        if not fresh and not f.stem.endswith(("_riet", "_dun", "_etalage")) and "_proto_" not in f.stem:   # reeds: no Nanite (it erased the 1 cm stalks); LODs in wereld_stad2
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
