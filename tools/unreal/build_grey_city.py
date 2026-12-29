"""Stad stap 2: the grey city around the Wijk in its own test map /Game/Maps/StadGrijs (the Wijk map stays untouched).

Stage 1 (headless):  python tools/unreal/run_ue.py stad_grijs_assets "Grijze stad" "import" --cmd tools/unreal/build_grey_city.py
                     -> unreal/export/stad_grijs/*.fbx (tools/city/grey_fbx.py) as Nanite meshes in /Game/StadGrijs,
                        one plain colour per material slot (colours from assets/city/grijs/*.mtl), walkable collision
Stage 2 (editor):    python tools/unreal/run_ue.py stad_grijs "Grijze stad" "map" --task stad_grijs --front
                     -> /Game/Maps/StadGrijs (no World Partition: everything always loaded): grey layers + the 85 Wijk
                        tiles and trees + water + light + PlayerStart at the crew base + cameras; saved, then shoot.py
Sublevel (editor):   python tools/unreal/run_ue.py stad_sub "Stad sublevel" "map" --task stad_sub
                     -> /Game/Maps/Stad_Sub for the one game world (M1 hangs it in the Wijk as a Level Instance): the same
                        city without what the Wijk map already has (tiles, trees, its water, light, PlayerStart, cameras,
                        level PostProcess); the room exposure volumes stay. Same coordinates. StadGrijs is untouched.
Reuses build_level.py (import, materials, light) and the Wijk tiles of build_district.py.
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

EXP = ROOT / "unreal" / "export" / "stad_grijs"
WIJK = ROOT / "unreal" / "export" / "grachtengordel_oost"
SRC = ROOT / "assets" / "city" / "grijs"
G = "/Game/StadGrijs"
SUB = "stad_sub" in sys.argv
MAP = "/Game/Maps/Stad_Sub" if SUB else "/Game/Maps/StadGrijs"
eal = unreal.EditorAssetLibrary
FLAT = ("grond", "wegen", "open")      # the single-sided ground layers (z 0-0.04 m) under the whole city
# cameras (stadsplan frame, m): location, target, focal length
CAMS = {
    "stad_overzicht": ((900.0, -1350.0, 650.0), (-50.0, 50.0, 0.0), 24.0),
    "museum_plein": ((-600.0, 30.0, 45.0), (-650.0, 165.0, 8.0), 24.0),
    "basis_straat": ((-600.0, 74.0, 1.7), (-700.0, 76.0, 4.0), 24.0),
    "stadshart": ((-650.0, 600.0, 70.0), (-850.0, 380.0, 0.0), 24.0),
    "haven": ((-150.0, 520.0, 160.0), (60.0, 820.0, 0.0), 24.0),
    "basis_gevel": ((-629.0, 79.1, 1.7), (-640.0, 68.4, 6.5), 24.0),        # the crew base among its neighbours
    "basis_woonkamer": ((-643.4, 63.6, 2.25), (-637.7, 67.5, 1.8), 18.0),
    "basis_trap": ((-641.8, 58.8, 2.25), (-641.3, 62.9, 4.35), 18.0),
    "tuinstad": ((430.0, -120.0, 40.0), (700.0, 200.0, 0.0), 24.0),
    "politie_straat": ((-875.1, 446.2, 1.7), (-853.5, 451.8, 16.0), 18.0),     # police HQ from the Hofstraat
    "politie_binnenplaats": ((-837.5, 479.1, 1.7), (-852.9, 454.8, 22.0), 18.0),  # courtyard, looking at the tower
    "politie_klok": ((-845.0, 430.0, 20.0), (-853.5, 451.8, 26.6), 50.0),        # close on the clock (material check)
    "politie_ingang": ((-883.4, 448.0, 1.7), (-872.4, 455.8, 2.8), 24.0),       # new glass entrance, blue column
    "politie_slagboom": ((-849.5, 441.8, 1.7), (-853.9, 449.9, 1.2), 24.0),     # barrier before the gate
    "museum_ingang": ((-671.8, 111.5, 1.7), (-658.9, 117.9, 9.0), 20.0),         # museum front from the quay
    "museum_laadperron": ((-634.5, 227.7, 1.7), (-646.0, 217.0, 3.5), 24.0),     # museum loading dock at the back
    "museum_hal": ((-661.2, 135.3, 3.3), (-649.2, 177.1, 6.6), 18.0),           # main hall (beside Apollo): café, pyramid
    "museum_galerij": ((-673.3, 135.4, 9.3), (-647.8, 171.9, 3.6), 18.0),       # from the first-floor gallery
    "museum_cafe": ((-645.8, 156.5, 3.3), (-652.4, 167.5, 4.1), 20.0),
    "museum_dienstdeur": ((-643.1, 223.7, 1.7), (-655.3, 218.3, 1.6), 24.0),    # staff door with keypad
    "museum_winkel": ((-627.3, 124.2, 3.3), (-645.5, 120.2, 2.5), 16.0),       # shop (as winkel2 in museum.py)
    "museum_winkel2": ((-650.2, 118.0, 3.3), (-632.0, 123.0, 2.5), 16.0),      # shop (as winkel3): jewellery, till
}
START = (-639.1, 74.7, 1.0)          # Keizersgracht (west) quay in front of the crew base, facing the museum (north)


def colours():
    col = {}
    for f in SRC.glob("*.mtl"):
        name = None
        for line in f.read_text().splitlines():
            t = line.split()
            if t and t[0] == "newmtl":
                name = t[1]
            elif t and t[0] == "Kd":
                col[name] = tuple(float(x) for x in t[1:4])
    return col


def stage_assets():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    bl.G = G
    master = bl.master_simple()
    col = colours()
    mi = {n: bl.instance(n, master, dict(Color=c, Roughness=0.85, Metallic=0.0)) for n, c in col.items()}
    for f in sorted(EXP.glob("*.fbx")):
        path = f"{G}/Meshes/SM_{f.stem}"
        if eal.does_asset_exist(path):
            eal.delete_asset(path)
        sm = bl.import_fbx(f)
        if sm is None:
            raise RuntimeError(f"import failed {f.name}")            # the watchdog stops on this
        slots = list(sm.get_editor_property("static_materials"))
        for s in slots:
            nm = str(s.material_slot_name)
            key = nm if nm in mi else nm.rsplit(".", 1)[0].rsplit("_0", 1)[0]
            if key not in mi:
                raise RuntimeError(f"{f.stem}: no colour for slot {nm}")
            s.set_editor_property("material_interface", mi[key])
        sm.set_editor_property("static_materials", slots)
        if f.stem in FLAT:      # Rafi 30-11 in -game: no street, walking on the canal water; flat layers need no Nanite
            ns = sm.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", False)
            sm.set_editor_property("nanite_settings", ns)
        bsu = sm.get_editor_property("body_setup")
        if bsu:                                                      # walk and drive on the real triangles
            bsu.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        eal.save_loaded_asset(sm)
        unreal.log_warning(f"[ue] grey {f.stem}: {len(slots)} slots")


def striping():
    """Police car paint: white, with a band of diagonal blue and orange stripes along the body (0.55-0.78 m above the
    ground), drawn from the car's own local position so it needs no UVs. In bl.G/Materials."""
    m = bl.new_material("M_Politie_striping")
    E, C = bl.expr, bl.mel.connect_material_expressions
    lp = E(m, unreal.MaterialExpressionLocalPosition, -1600, 0)
    x = E(m, unreal.MaterialExpressionComponentMask, -1400, -150, r=True, g=False, b=False, a=False)
    z = E(m, unreal.MaterialExpressionComponentMask, -1400, 150, r=False, g=False, b=True, a=False)
    C(lp, "", x, "")
    C(lp, "", z, "")
    lo = E(m, unreal.MaterialExpressionSubtract, -1200, 100, const_b=55.0)          # cm
    hi = E(m, unreal.MaterialExpressionSubtract, -1200, 250, const_a=78.0)
    C(z, "", lo, "A")
    C(z, "", hi, "B")
    band = E(m, unreal.MaterialExpressionMultiply, -800, 150)
    for k, e in enumerate((lo, hi)):
        sh = E(m, unreal.MaterialExpressionMultiply, -1000, 100 + 150 * k, const_b=4.0)
        sat = E(m, unreal.MaterialExpressionSaturate, -900, 100 + 150 * k)
        C(e, "", sh, "A")
        C(sh, "", sat, "")
        C(sat, "", band, "AB"[k])
    s = E(m, unreal.MaterialExpressionAdd, -1200, -150)                               # diagonal: x + z
    C(x, "", s, "A")
    C(z, "", s, "B")
    d = E(m, unreal.MaterialExpressionDivide, -1050, -150, const_b=45.0)              # 45 cm per stripe pair
    fr = E(m, unreal.MaterialExpressionFrac, -900, -150)
    st_ = E(m, unreal.MaterialExpressionSubtract, -800, -150, const_b=0.5)
    sh = E(m, unreal.MaterialExpressionMultiply, -700, -150, const_b=30.0)
    sat = E(m, unreal.MaterialExpressionSaturate, -600, -150)
    for a_, b_ in ((s, d), (d, fr), (fr, st_), (st_, sh), (sh, sat)):
        C(a_, "", b_, "A" if isinstance(b_, (unreal.MaterialExpressionDivide, unreal.MaterialExpressionSubtract,
                                               unreal.MaterialExpressionMultiply)) else "")
    col = {k: E(m, unreal.MaterialExpressionConstant3Vector, -600, y, constant=unreal.LinearColor(*c, 1.0))
           for k, y, c in (("white", -500, (0.80, 0.80, 0.78)), ("blue", -350, (0.01, 0.04, 0.20)),
                           ("orange", -250, (0.85, 0.20, 0.02)))}
    stripes = E(m, unreal.MaterialExpressionLinearInterpolate, -400, -300)
    C(col["blue"], "", stripes, "A")
    C(col["orange"], "", stripes, "B")
    C(sat, "", stripes, "Alpha")
    out = E(m, unreal.MaterialExpressionLinearInterpolate, -200, -300)
    C(col["white"], "", out, "A")
    C(stripes, "", out, "B")
    C(band, "", out, "Alpha")
    r = E(m, unreal.MaterialExpressionConstant, -200, 0, r=0.22)
    bl.mel.connect_material_property(out, "", unreal.MaterialProperty.MP_BASE_COLOR)
    bl.mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    bl.mel.recompile_material(m)
    eal.save_loaded_asset(m)
    unreal.log_warning("[ue] politie striping material made")
    return m


def museum_extras(eas, info, tag=None, far=False):
    """tag: put on every placed actor (build_world_city.py removes its own on a rerun). far (outdoor props in the
    Wereld): no 60 m cull for anything over 2 m (boats, wrecks), small ones (tyres, drums) to 250 m.
    museum.json: the free props (import_basis.py -> /Game/Stad/Props/<name>, 1 m tall, bottom centre on the origin,
    so the scale is the height in m) and the doors (AMuseumDoor: rollers open with the button inside, the staff door
    with a code)."""
    if not (info.get("props") or info.get("doors") or info.get("lamps")):
        return
    n, groups = 0, {}
    for p in info.get("props", []):
        groups.setdefault(p["name"], []).append(p)
    inst_cls = getattr(unreal, "PropInstances", None)   # C++ (PropInstances.h): one instanced-mesh actor per prop mesh
    for name, ps in groups.items():
        sms = [unreal.load_asset(a) for a in eal.list_assets(f"/Game/Stad/Props/{name}", recursive=True)]
        sms = [a for a in sms if isinstance(a, unreal.StaticMesh)]
        for sm in sms:
            # shortcut: glTF->UE axis turn not checked in a shot yet; if props face sideways, add 90 to the yaw here
            tfs = [unreal.Transform(bl.ue(p["pos"]), unreal.Rotator(0, 0, -p["yaw"]),
                                    unreal.Vector(p["height"], p["height"], p["height"])) for p in ps]
            if inst_cls is not None and len(ps) > 1:
                act = eas.spawn_actor_from_class(inst_cls, unreal.Vector(0, 0, 0))
                comp = act.get_editor_property("instances")
                comp.set_static_mesh(sm)
                for t in tfs:
                    comp.add_instance(t, True)
                if far:              # PropInstances culls at 60 m (museum rooms): from the street that hid every boat
                    ext = sm.get_bounding_box().max - sm.get_bounding_box().min
                    big = max(ext.x, ext.y, ext.z) / 100.0 * max(p["height"] for p in ps) > 2.0
                    comp.set_cull_distances(0, 0 if big else 25000)
                act.set_actor_label(f"Props_{name}_x{len(ps)}")
                if tag:
                    act.tags = list(act.tags) + [tag]
                continue
            for k, t in enumerate(tfs):
                act = eas.spawn_actor_from_object(sm, t.translation, t.rotation.rotator())
                act.set_actor_scale3d(t.scale3d)
                act.set_actor_label(f"Prop_{name}_{k}")
                if tag:
                    act.tags = list(act.tags) + [tag]
        n += len(ps) if sms else 0
    for k, p in enumerate(info.get("barriers", [])):          # car park: the arm in two parts, the game lifts it for a car (LabBarrier.h)
        a = eas.spawn_actor_from_class(unreal.LabBarrier, bl.ue(p["pos"]), unreal.Rotator(0, 0, -p["yaw"]))
        a.set_actor_label(f"Slagboom_arm_{k}")
        a.tags = [tag] if tag else []
        for comp, part in (("arm", "slagboom_arm"), ("tip", "slagboom_knik")):
            sm = next(m for m in map(unreal.load_asset, eal.list_assets(f"/Game/Stad/Props/{part}", recursive=True)) if isinstance(m, unreal.StaticMesh))
            c = a.get_editor_property(comp)
            c.set_static_mesh(sm)
            c.set_relative_scale3d(unreal.Vector(p["height"], p["height"], p["height"]))
        a.get_editor_property("tip").set_relative_location(unreal.Vector(0, p["joint"] * 100.0, 0), False, False)
    door_cls = getattr(unreal, "MuseumDoor", None)        # C++ (MuseumDoor.h); without it: closed doors as plain meshes
    for k, d in enumerate(info.get("doors", [])):
        leaf = unreal.load_asset(f"/Game/Stad/Meshes/SM_{d['mesh']}")
        if leaf is None:
            continue
        rot = unreal.Rotator(0, 0, -d["yaw"])
        if door_cls is None:
            eas.spawn_actor_from_object(leaf, bl.ue(d["pos"]), rot).set_actor_label(f"Museum_deur_{k}")
            continue
        a = eas.spawn_actor_from_class(door_cls, bl.ue(d["pos"]), rot)
        a.set_actor_label(f"Museum_deur_{k}_{d['kind']}")
        a.get_editor_property("leaf").set_static_mesh(leaf)
        a.get_editor_property("use_point").set_world_location(bl.ue(d["use"]), False, False)
        if d["kind"] == "roller":
            a.set_editor_property("kind", unreal.MuseumDoorKind.ROLLER)
            a.set_editor_property("open_height", d["height"] * 100.0)
        else:
            a.set_editor_property("kind", unreal.MuseumDoorKind.HINGED)
            a.set_editor_property("open_angle", float(d.get("open_angle", -95.0)))     # inwards
            a.set_editor_property("needs_code", bool(d.get("code", True)))
            if d.get("public"):          # Rafi 13-12: visitors' door, the game clock opens / locks it (ALabHeistState)
                a.set_editor_property("public", True)
        a.set_editor_property("card_required", d.get("card", 0) > 0)
        a.set_editor_property("card_level", int(d.get("card", 0)))
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")             # 1 m; a pass is a plain plastic card
    for k, c in enumerate(info.get("cards", [])):
        a = eas.spawn_actor_from_object(cube, bl.ue((c["pos"][0], c["pos"][1], c["pos"][2] + 0.001)),
                                        unreal.Rotator(0, 0, -c["yaw"]))
        a.set_actor_scale3d(unreal.Vector(0.0856, 0.054, 0.002))      # ISO ID-1 card, 85.6 x 54 mm
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        g0, bl.G = bl.G, "/Game/Stad"
        simple = unreal.load_asset("/Game/Stad/Materials/M_Simple") or bl.master_simple()
        a.static_mesh_component.set_material(0, bl.instance("Museum_pas", simple, dict(Color=(0.85, 0.87, 0.9),
                                                                                        Roughness=0.35, Metallic=0.0)))
        bl.G = g0
        a.tags = [unreal.Name("lab_card"), unreal.Name(f"lab_card_level_{c['level']}")]
        a.set_actor_label(f"Museum_pas_{k}_niveau{c['level']}")
    for k, c in enumerate(info.get("notes", [])):      # a paper note with a pin code (A6), E shows the code
        a = eas.spawn_actor_from_object(cube, bl.ue((c["pos"][0], c["pos"][1], c["pos"][2] + 0.0005)),
                                        unreal.Rotator(0, 0, -c["yaw"]))
        a.set_actor_scale3d(unreal.Vector(0.148, 0.105, 0.001))
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        g0, bl.G = bl.G, "/Game/Stad"
        simple = unreal.load_asset("/Game/Stad/Materials/M_Simple") or bl.master_simple()
        a.static_mesh_component.set_material(0, bl.instance("Museum_briefje", simple, dict(Color=(0.92, 0.9, 0.82),
                                                                                           Roughness=0.8, Metallic=0.0)))
        bl.G = g0
        a.tags = [unreal.Name("lab_note"), unreal.Name(f"lab_note_{k}")]
        a.set_actor_label(f"Museum_briefje_{k}")
        a.set_editor_property("is_spatially_loaded", False)      # the game hides all but one (ALabHeistState.NoteSpot)
    for k, pos in enumerate(info.get("lamps", [])):     # hall lighting: warm, no shadows (many lights, keep fps)
        li = eas.spawn_actor_from_class(unreal.PointLight, bl.ue(pos))
        lc = li.point_light_component
        lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        lc.set_editor_property("intensity", float(info.get("lamp_lm", 6000.0)))    # parkeergarage: tubes, 4000 K
        lc.set_editor_property("use_temperature", True)
        lc.set_editor_property("temperature", float(info.get("lamp_k", 3200.0)))
        lc.set_editor_property("attenuation_radius", float(info.get("lamp_radius_cm", 1400.0)))
        lc.set_editor_property("cast_shadows", False)
        li.set_actor_label(f"{info.get('lamp_label', 'Museum_Lamp')}_{k}")
        if tag:
            li.tags = list(li.tags) + [tag]
    unreal.log_warning(f"[ue] museum: {len(info.get('lamps', []))} lamps, {n} props, {len(info.get('doors', []))} doors (MuseumDoor: {door_cls is not None})")


def stage_level():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if eal.does_asset_exist(MAP):
        les.load_level(MAP)
        for actor in eas.get_all_level_actors():
            if not isinstance(actor, unreal.WorldSettings):
                eas.destroy_actor(actor)
    else:
        les.new_level(MAP, False)          # no World Partition: a test map, everything stays loaded
    place_city(eas)


def place_real(eas, bname):
    """A real building in the city frame (tools/buildings/<name>.py): mesh, glass, exposure rooms, props, police cars.
    Stad v2 (wereld_stad2.py) calls it again for a building that moved to its new plot."""
    pol = ROOT / "unreal" / "export" / bname / f"{bname}.json"
    if not (pol.exists() and eal.does_asset_exist(f"/Game/Stad/Meshes/SM_{bname}")):
        return
    info = json.loads(pol.read_text(encoding="utf-8"))
    eas.spawn_actor_from_object(unreal.load_asset(f"/Game/Stad/Meshes/SM_{bname}"), unreal.Vector(0, 0, 0),
                                unreal.Rotator(0, 0, 0)).set_actor_label(bname.capitalize())
    gl = unreal.load_asset(f"/Game/Stad/Meshes/SM_{bname}_glas")
    if gl:                                          # its glass: see-through, no shadow, so daylight comes in
        ga = eas.spawn_actor_from_object(gl, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        ga.set_actor_label(f"{bname.capitalize()}_glas")
        ga.static_mesh_component.set_editor_property("cast_shadow", False)
    unreal.log(f"[ue] {bname} placed")
    for k, r in enumerate(info.get("exposure_rooms", [])):
        room_exposure(eas, bname, info["yaw_deg"], r, priority=1.0 + k)
    museum_extras(eas, info)
    if not info.get("cars"):
        return
    car = unreal.load_asset("/Game/Life/CarsLean/volvo_s90/SM_volvo_s90_full")       # niveau 8 car, parked
    if car:
        g0, bl.G = bl.G, "/Game/Stad"
        lak = striping()
        # reuse M_Simple: recreating it orphans the building MIs made from it (the checker clock and spire)
        simple = unreal.load_asset("/Game/Stad/Materials/M_Simple") or bl.master_simple()
        bar = bl.instance("Politie_zwaailicht", simple, dict(Color=(0.02, 0.08, 0.9), Roughness=0.2,
                                                                        Metallic=0.0))
        cube = unreal.load_asset("/Engine/BasicShapes/Cube")           # 1 m, pivot in the middle
        for k, (x, y, z, yaw) in enumerate(info.get("cars", [])):
            a = eas.spawn_actor_from_object(car, bl.ue((x, y, z)), unreal.Rotator(0, 0, -yaw))
            for i, sl in enumerate(car.get_editor_property("static_materials")):
                if "paint" in str(sl.material_slot_name).lower():     # white with the blue/orange striping
                    a.static_mesh_component.set_material(i, lak)
            a.set_actor_label(f"Politie_auto_{k}")
            lb = eas.spawn_actor_from_object(cube, bl.ue((x, y, z + 1.47)), unreal.Rotator(0, 0, -yaw))
            lb.set_actor_scale3d(unreal.Vector(0.3, 1.1, 0.1))          # light bar across the roof
            lb.static_mesh_component.set_material(0, bar)
            lb.set_actor_label(f"Politie_zwaailicht_{k}")
        bl.G = g0


def place_city(eas):
    """Everything of the city into the open level; build_world.py calls this (with SUB) on /Game/Maps/Wereld."""
    n = 0
    for f in sorted(EXP.glob("*.fbx")):
        sm = unreal.load_asset(f"{G}/Meshes/SM_{f.stem}")
        if sm:
            eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)).set_actor_label(f"Grijs_{f.stem}")
            n += 1
    basis = ROOT / "unreal" / "export" / "basis" / "basis.json"         # the real crew base (import_basis.py)
    if basis.exists() and eal.does_asset_exist("/Game/Stad/Meshes/SM_basis"):
        info = json.loads(basis.read_text(encoding="utf-8"))
        eas.spawn_actor_from_object(unreal.load_asset("/Game/Stad/Meshes/SM_basis"), unreal.Vector(0, 0, 0),
                                    unreal.Rotator(0, 0, 0)).set_actor_label("Basis")
        # the front door leaf, origin on its hinge, standing open inwards (yaw -85: UE yaw is minus the Blender angle)
        d = eas.spawn_actor_from_object(unreal.load_asset("/Game/Stad/Meshes/SM_basis_deur"), bl.ue(info["hinge"]),
                                        unreal.Rotator(0, 0, -85.0))
        d.set_actor_label("Basis_Deur")
        for k, pos in enumerate(info.get("lamps", [])):     # the room lamps of the Blender model (warm, 800 lm)
            li = eas.spawn_actor_from_class(unreal.PointLight, bl.ue(pos))
            lc = li.point_light_component
            lc.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
            lc.set_editor_property("intensity", 800.0)
            lc.set_editor_property("use_temperature", True)
            lc.set_editor_property("temperature", 2700.0)
            lc.set_editor_property("attenuation_radius", 900.0)
            li.set_actor_label(f"Basis_Lamp_{k}")
        for k, r in enumerate(info.get("exposure_rooms", [])):
            room_exposure(eas, "basis", info["yaw_deg"], r, priority=1.0 + k)
        museum_extras(eas, dict(props=info.get("props", [])))   # only its free models (basis.py PROPS), not its lamps
        unreal.log("[ue] crew base placed")
    for bname in ("politie", "museum"):               # real buildings in the city frame (tools/buildings/<name>.py)
        place_real(eas, bname)
    n_t = n_tree = 0
    for p in [] if SUB else sorted(WIJK.glob("tile_*.json")):              # the Wijk exactly as in /Game/Maps/Wijk
        t = json.loads(p.read_text(encoding="utf-8"))
        sm = unreal.load_asset(f"/Game/Wijk/Meshes/SM_tile_{t['tile']}")
        if sm:
            eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)).set_actor_label(f"Tile_{t['tile']}")
            n_t += 1
        for tr in t["trees"]:
            tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
            if tm:
                eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"]))
                n_tree += 1
    plane = unreal.load_asset("/Engine/BasicShapes/Plane")
    water = unreal.load_asset("/Game/Wijk/Materials/M_Water")
    for ix in range(-10, 10):              # water: 100 m planes under the whole city, seen through the gaps in the ground
        for iy in range(-10, 10):
            if SUB and -6 <= ix < 6 and -6 <= iy < 6:
                continue                   # the Wijk map lays these same planes itself (build_district.py)
            w = eas.spawn_actor_from_object(plane, unreal.Vector(ix * 10000 + 5000, -(iy * 10000 + 5000), -107.0), unreal.Rotator())
            w.set_actor_scale3d(unreal.Vector(100, 100, 1))
            w.static_mesh_component.set_material(0, water)
    if SUB:                                # light, exposure, start and cameras come from the Wijk map
        unreal.log(f"[ue] city sublevel built: {n} grey layers")
        return
    bl.setup_light(eas, 38.0, -125.0)
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, bl.ue(START))
    ps.set_actor_rotation(unreal.Rotator(0, 0, -90), False)          # yaw -90 = north in the stadsplan frame
    for name, (loc, tgt, focal) in CAMS.items():
        cam = eas.spawn_actor_from_class(unreal.CineCameraActor, bl.ue(loc))
        cam.set_actor_rotation(unreal.Vector(tgt[0] - loc[0], -(tgt[1] - loc[1]), tgt[2] - loc[2]).rotator(), False)
        cam.set_actor_label(f"Cam_{name}")
        cc = cam.get_cine_camera_component()
        cc.set_editor_property("current_focal_length", focal)
        fb = cc.filmback
        fb.sensor_width, fb.sensor_height = 36.0, 20.25
        cc.set_editor_property("filmback", fb)
    unreal.log(f"[ue] grey city level built: {n} grey layers, {n_t} Wijk tiles, {n_tree} trees")


_frames = [0]


def room_exposure(eas, bname, yaw_deg, r, priority):
    """A box (museum.py / basis.py exposure_rooms) where the camera exposure is fixed at the room's EV100: the street's
    EV100 13.3 left lamp-lit rooms black in -game (Rafi 01-12). Fixed by itself (histogram with min = max, as luminance
    0.125 * 2^EV like build_life.exposure), not as a bias, so it holds in the Wijk too, whose auto exposure (12.2-17)
    would keep a bias from going darker than 12.2. Bias -1.5: at 0 the museum shop (156/255) and the base (151) were
    washed out in -game (01-12 v3); build_life uses -1 for the same reason."""
    v = eas.spawn_actor_from_class(unreal.PostProcessVolume, bl.ue(r["centre"]), unreal.Rotator(0, 0, -yaw_deg))
    v.set_actor_label(f"{bname}_exposure_{r['name']}")
    v.set_actor_scale3d(unreal.Vector(*[d / 2.0 for d in r["size"]]))     # the default brush is a 200 cm cube
    v.set_editor_property("priority", priority)
    v.set_editor_property("blend_radius", r.get("blend", 100.0))     # a shop open to the street: 400, or its doorway is black
    s = v.settings
    lum = 0.125 * 2.0 ** r["ev100"]
    # ev100_min (Rafi 13-12: the museum too dark in the evening): the exposure may open that far when the room is
    # darker (night: only its lamps), else fixed at ev100
    lum_min = 0.125 * 2.0 ** r.get("ev100_min", r["ev100"])
    for k, val in dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_HISTOGRAM,
                       auto_exposure_apply_physical_camera_exposure=False, auto_exposure_bias=-1.5,
                       auto_exposure_min_brightness=lum_min, auto_exposure_max_brightness=lum).items():
        s.set_editor_property(f"override_{k}", True)
        s.set_editor_property(k, val)
    if "hist_max" in r:         # 16-12: the meter stops at 2^4 by default; a sunlit hall is far brighter and was blown out
        s.set_editor_property("override_histogram_log_max", True)
        s.set_editor_property("histogram_log_max", r["hist_max"])
    v.set_editor_property("settings", s)
    ext = v.get_actor_bounds(False)[1]
    assert ext.x > 100.0, f"exposure volume {r['name']} has no brush (extent {ext})"     # watchdog stops on this
    unreal.log_warning(f"[ue] exposure {r['name']}: EV100 {r['ev100']}, extent {ext}")
    return v


def nanite_usage():
    """Set and save the Nanite usage flag on every master material the level draws. The editor sets a missing flag
    only in memory; -game then draws those meshes with the default material (log: "missing usage flag Nanite")."""
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    mel = unreal.MaterialEditingLibrary
    base, copies, moved = {}, {}, set()
    for a in eas.get_all_level_actors():
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            for m in c.get_materials():
                chain = [m]
                while isinstance(m, unreal.MaterialInstance):
                    m = m.get_editor_property("parent")
                    chain.append(m)
                if not isinstance(m, unreal.Material):
                    continue
                own = [i for i, x in enumerate(chain) if x.get_path_name().startswith("/Game/Stad/")]
                if not m.get_path_name().startswith("/Game/"):
                    # the glTF importer's chain (MI_Default_Opaque_DS -> M_Default in /InterchangeAssets) is plugin
                    # content that cannot carry the flag: give our props /Game copies of it (Rafi 01-12: 153 museum
                    # props drew the default material in -game)
                    if not own:
                        continue
                    k = own[-1]
                    ext = chain[k + 1:]
                    for x in ext:
                        dst = f"/Game/Stad/Materials/Ext_{x.get_name()}"
                        if dst not in copies:
                            copies[dst] = unreal.load_asset(dst) or eal.duplicate_asset(x.get_path_name(), dst)
                    cp = [copies[f"/Game/Stad/Materials/Ext_{x.get_name()}"] for x in ext]
                    for child, parent in zip([chain[k]] + cp[:-1], cp):
                        if child.get_editor_property("parent") != parent:
                            mel.set_material_instance_parent(child, parent)
                            eal.save_loaded_asset(child, False)
                            moved.add(child.get_path_name())
                    m = cp[-1]
                base[m.get_path_name()] = m
    unreal.log_warning(f"[ue] {len(moved)} prop materials moved to the /Game copies {sorted(copies)}")
    bad, done = [], []
    for m in base.values():
        unreal.MaterialEditingLibrary.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE)
        unreal.MaterialEditingLibrary.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    # Package has no is_dirty() in UE 5.8 python; ask the editor which packages are dirty instead
    dirty = {x.get_name() for x in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    for p, m in base.items():
        # our own (/Game/Stad) always; shared Wijk masters (M_Simple, M_Scan, ...) only when changed: re-saving them
        # every run cost the Wijk a shader rebuild at its next start (M1, 01-12). The flag cannot be read to decide:
        # the editor sets it in memory by itself (M_Politie_striping stayed unsaved that way, 01-12 v3)
        own = p.startswith("/Game/Stad/")
        if not own and m.get_outermost().get_name() not in dirty:
            continue
        done.append(p)
        if not eal.save_loaded_asset(m, not own):
            bad.append(p)
    assert not bad, f"could not save {bad}"
    unreal.log_warning(f"[ue] Nanite usage flag set and saved on {len(done)} of {len(base)} master materials: {done}")


def _save_then_shoot(dt):
    _frames[0] += 1
    if _frames[0] < 30:
        return
    unreal.unregister_slate_post_tick_callback(_handle)
    nanite_usage()
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.log(f"[ue] grey city level saved: {MAP}")
    if SUB:
        unreal.SystemLibrary.quit_editor()
        return
    import shoot  # noqa: F401  (screenshots + fps per Cam_*, then quits)


if "stad_grijs" in sys.argv or SUB:
    stage_level()
    _handle = unreal.register_slate_post_tick_callback(_save_then_shoot)
elif not os.environ.get("LAB_CITY_LIB"):     # build_world.py imports this file as a library
    stage_assets()
