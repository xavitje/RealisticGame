"""Street lights as a saved part of /Game/Maps/Wereld (Rafi 10-12, for the full rebuild): every lamp post of the stad2
plan and every shop window gets its light, one actor per plan tile (World Partition streams it with the tile).

- lamp post: an unshadowed point light in the lantern (4.6 m), 3000 K, 900 lm, 18 m (the look Rafi saw in round 2), and the
  glass band as one HISM per tile with M_LampGlowNacht (emissive x MPC_Tijd.Nacht: dark by day)
- shop window: a warm unshadowed light 2 m inside at 1.5 m, 200 lm, 4.5 m reach (at 1.2 m inside / 2.2 m high / 7 m it lit
  the underside of the awnings outside)
- the light components are saved OFF (no cost by day) with a 300 m draw distance; nacht_setup.py switches every
  component of the actors tagged Nachtlicht on for night shots, the game clock will do the same
Idempotent: removes its own actors (tag lab_straatlicht) first. Run after the tiles are placed:
  python tools/unreal/run_ue.py wereld_straatlicht "Wereld straatlicht" "alle lantaarns" --timeout 2400 \
    "--args=-ExecutePythonScript=D:/RG_y/tools/unreal/wereld_straatlicht.py"
"""
import json
import math
import os
import pathlib
import sys

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"     # import build_level/build_world_city as libraries only
import build_level as bl  # noqa: E402
import build_world_city as bwc  # noqa: E402

TAG, NIGHT = "lab_straatlicht", "Nachtlicht"
LAMP = dict(lm=900, r=18, k=3000, z=4.6)
SHOP = dict(lm=200, r=4.5, k=3200, z=1.5, inside=2.0, every=5.0)
DRAW = 30000          # cm: lights beyond 300 m are not drawn
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SDL = unreal.SubobjectDataBlueprintFunctionLibrary


def in_poly(p, poly):
    x, y = p[:2]
    return sum((a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
               for a, b in zip(poly, poly[1:] + poly[:1])) % 2 == 1


def shop_points(scene, tile, done):
    """Light spots behind the shop windows of the tile's buildings (fronts of type winkel), as straatlicht.py."""
    out = []
    for i in tile["buildings"]:
        if i in done:
            continue
        done.add(i)
        b = scene["buildings"][i]
        ring = b["roof"][0] if b.get("roof") else None
        if not ring:
            continue
        cx, cy = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
        for f in b.get("fronts") or []:
            if f.get("type") != "winkel":
                continue
            (ax, ay), (bx, by) = f["a"], f["b"]
            L = math.hypot(bx - ax, by - ay)
            if L < 2:
                continue
            nx, ny = -(by - ay) / L, (bx - ax) / L
            mx, my = (ax + bx) / 2, (ay + by) / 2
            if (cx - mx) * nx + (cy - my) * ny < 0:          # turn the normal into the building
                nx, ny = -nx, -ny
            n = max(1, int(L / SHOP["every"]))
            for j in range(n):
                s = (j + 0.5) / n
                out.append((ax + (bx - ax) * s + nx * SHOP["inside"], ay + (by - ay) * s + ny * SHOP["inside"]))
    return out


def glow_material():
    path = "/Game/Lab/Materials/M_LampGlowNacht"
    m = unreal.load_asset(path)
    if m:
        return m
    mel = unreal.MaterialEditingLibrary
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_LampGlowNacht", "/Game/Lab/Materials", unreal.Material,
                                                                 unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    c = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, 0)
    c.set_editor_property("parameter_name", "Kleur")
    c.set_editor_property("default_value", unreal.LinearColor(1.0, 0.72, 0.42, 1))
    g = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 200)
    g.set_editor_property("parameter_name", "Gloed")
    g.set_editor_property("default_value", 40.0)
    t = mel.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -600, 350)
    t.set_editor_property("collection", unreal.load_asset(f"{bl.G}/Materials/MPC_Tijd"))
    t.set_editor_property("parameter_name", "Nacht")
    day = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -600, 450)
    day.set_editor_property("r", 0.02)                    # by day the glass is just a little lighter than the frame
    mx = mel.create_material_expression(m, unreal.MaterialExpressionMax, -400, 400)
    mel.connect_material_expressions(t, "", mx, "A")
    mel.connect_material_expressions(day, "", mx, "B")
    m1 = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -350, 100)
    mel.connect_material_expressions(c, "", m1, "A")
    mel.connect_material_expressions(g, "", m1, "B")
    m2 = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, 200)
    mel.connect_material_expressions(m1, "", m2, "A")
    mel.connect_material_expressions(mx, "", m2, "B")
    mel.connect_material_property(m2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_asset(path)
    return m


def add(actor, cls):
    root = sds.k2_gather_subobject_data_for_instance(actor)[0]
    h, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=cls))
    if str(fail):
        raise RuntimeError(f"[straatlicht] {cls.__name__}: {fail}")
    return SDL.get_object(SDL.get_data(h))


def point(actor, p, spec):
    c = add(actor, unreal.PointLightComponent)
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_world_location(bl.ue(p), False, True)
    c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    c.set_intensity(spec["lm"])
    c.set_editor_property("use_temperature", True)
    c.set_editor_property("temperature", spec["k"])
    c.set_attenuation_radius(spec["r"] * 100)
    c.set_cast_shadows(False)
    c.set_editor_property("source_radius", 8.0)
    c.set_editor_property("volumetric_scattering_intensity", 0.0)
    c.set_editor_property("max_draw_distance", DRAW)
    c.set_editor_property("max_distance_fade_range", 5000)
    c.set_visibility(False)                                  # off by day: nacht_setup.py / the game clock switch it on


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    gone = 0
    only = set(filter(None, os.environ.get("LAB_KEYS", "").split(",")))      # just these tiles (27-12)
    for a in eas.get_all_level_actors():
        if TAG in [str(t) for t in a.tags] and (not only or a.get_actor_label()[len("Straatlicht_"):] in only):
            eas.destroy_actor(a)
            gone += 1
    tiles = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    scene = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))
    mpf = ROOT / "unreal" / "export" / "stad2" / "tile_museumplein.json"      # its lamps replace the plan's on the square
    if mpf.exists():
        mp = json.loads(mpf.read_text(encoding="utf-8"))
        for t in tiles.values():
            for key in ("lamps", "added_lamps"):
                t[key] = [p for p in t[key] if not in_poly(p, mp["square"])]
        tiles["museumplein"] = dict(lamps=mp["lamps"], added_lamps=[], buildings=[])
    mat, cyl = glow_material(), unreal.load_asset("/Engine/BasicShapes/Cylinder")
    seen, done = set(), set()
    n_a = n_l = n_s = 0
    for k, t in tiles.items():
        lamps = [tuple(p) for p in t["lamps"] + t["added_lamps"] if tuple(p) not in seen]
        seen.update(lamps)
        shops = shop_points(scene, t, done)
        if (not lamps and not shops) or (only and k not in only):
            continue
        pts = lamps + shops
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, bl.ue((cx, cy, 0)))
        a.set_actor_label(f"Straatlicht_{k}")
        a.tags = [TAG, NIGHT]
        a.set_editor_property("is_spatially_loaded", True)
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        if lamps:
            h = add(a, unreal.HierarchicalInstancedStaticMeshComponent)
            h.set_static_mesh(cyl)
            h.set_material(0, mat)
            h.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            h.set_editor_property("cast_shadow", False)
            h.set_editor_property("instance_end_cull_distance", DRAW)
            h.add_instances([unreal.Transform(bl.ue((x, y, 4.55)), unreal.Rotator(0, 0, 0), unreal.Vector(0.41, 0.41, 0.3))
                             for x, y in lamps], False, True)          # the glass band 4.40-4.70 m (engine cylinder: 100 cm, centred)
        for x, y in lamps:
            point(a, (x, y, LAMP["z"]), LAMP)
        for x, y in shops:
            point(a, (x, y, SHOP["z"]), SHOP)
        n_a, n_l, n_s = n_a + 1, n_l + len(lamps), n_s + len(shops)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[straatlicht] Wereld: removed {gone} old actors, {n_a} tile actors, {n_l} lamp posts, {n_s} shop "
                       f"window lights (off by day; tag {NIGHT}); saved")


if not os.environ.get("LAB_LIGHT_LIB"):     # wereld_wijklicht.py imports this file as a library
    main()
