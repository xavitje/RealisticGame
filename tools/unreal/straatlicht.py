"""Street lights at night for test shots (LAB_SETUP_PY of shoot_wereld.py, nothing saved but the small M_LampGlow material).
Rafi 10-12: the lamp posts give real light at night (warm Dutch street lighting, shadows only where cheap) and the shop
windows a little glow. Runs nacht_setup.py first (moon, dim sky, fixed night exposure; set_tijd.py LAB_TIJD=1 before).

- every lamp post of the stad2 plan (assets/street/stad2/tiles.json, the same list build_tile.py builds the posts from)
  within LAB_LIGHT_R m (default 150) of a shot: a point light in the lantern (4.6 m), 3000 K, 900 lm, no shadows
  (the lantern head is a closed mesh and VSM per light is the cost; lights without shadows are cheap in a deferred
  renderer), and a glowing band where the lantern's glass is
- every shop front (scene.json fronts of type winkel) near a shot: a warm unshadowed light 1.2 m inside at 2.2 m, the
  display lighting most Dutch shops leave on, which also spills onto the pavement and the hanging signs
"""
import json
import math
import os
import pathlib
import runpy
import sys

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

runpy.run_path(str(ROOT / "tools" / "unreal" / "nacht_setup.py"), run_name="lab_setup")

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
R = float(os.environ.get("LAB_LIGHT_R", 150))
LUMEN = float(os.environ.get("LAB_LAMP_LM", 900))     # round 1 (2500 lm) lit the facades like a stage
SHOP_LM = float(os.environ.get("LAB_SHOP_LM", 200))
GLOW = float(os.environ.get("LAB_LAMP_GLOW", 40))
views = json.loads(pathlib.Path(os.environ["LAB_VIEWS_JSON"]).read_text(encoding="utf-8"))
names = [v for v in os.environ.get("LAB_VIEWS", "").split(",") if v] or list(views)
eyes = [views[n][0] for n in names if n in views]


def near(x, y):
    return any(math.hypot(x - e[0], y - e[1]) < R for e in eyes)


def glow_material():
    path = "/Game/Lab/Materials/M_LampGlow"
    m = unreal.load_asset(path)
    if m:
        return m
    mel = unreal.MaterialEditingLibrary
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_LampGlow", "/Game/Lab/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    c = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -400, 0)
    c.set_editor_property("parameter_name", "Kleur")
    c.set_editor_property("default_value", unreal.LinearColor(1.0, 0.72, 0.42, 1))
    g = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -400, 200)
    g.set_editor_property("parameter_name", "Gloed")
    g.set_editor_property("default_value", GLOW)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -150, 100)
    mel.connect_material_expressions(c, "", mul, "A")
    mel.connect_material_expressions(g, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    unreal.EditorAssetLibrary.save_asset(path)
    return m


def light(cls, p, lm, radius, kelvin, label):
    a = eas.spawn_actor_from_class(cls, bl.ue(p))
    a.set_actor_label(label)
    c = a.light_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    c.set_intensity(lm)
    c.set_editor_property("use_temperature", True)
    c.set_editor_property("temperature", kelvin)
    c.set_attenuation_radius(radius * 100)
    c.set_cast_shadows(False)
    c.set_editor_property("source_radius", 8.0)
    c.set_editor_property("volumetric_scattering_intensity", 0.0)
    return a


SAVED = any("Nachtlicht" in [str(t) for t in a.tags] for a in eas.get_all_level_actors())   # wereld_straatlicht.py ran
if SAVED:
    unreal.log_warning("[straatlicht] the Wereld has saved street lights; nacht_setup switched them on, nothing spawned")
tiles = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
scene = json.loads((ROOT / "assets" / "street" / "stad2" / "scene.json").read_text(encoding="utf-8"))
mat = glow_material()
cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
n_lamp = n_shop = 0
seen = set()
for k, t in ({} if SAVED else tiles).items():
    for (x, y) in t["lamps"] + t["added_lamps"]:
        if not near(x, y) or (x, y) in seen:
            continue
        seen.add((x, y))
        light(unreal.PointLight, (x, y, 4.6), LUMEN, 18, 3000, f"Straatlicht_{n_lamp}")
        g = eas.spawn_actor_from_class(unreal.StaticMeshActor, bl.ue((x, y, 4.26 + 0.29)))   # the glass band 4.40-4.70 m
        g.set_actor_label(f"Straatlicht_glas_{n_lamp}")
        sm = g.static_mesh_component
        sm.set_static_mesh(cyl)
        sm.set_material(0, mat)
        sm.set_cast_shadow(False)
        sm.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        g.set_actor_scale3d(unreal.Vector(0.41, 0.41, 0.3))      # the engine cylinder is 100 cm wide and high
        n_lamp += 1
    for i in t["buildings"]:
        b = scene["buildings"][i]
        if (i, k) in seen:
            continue
        seen.add((i, k))
        ring = b["roof"][0] if b.get("roof") else None
        if not ring:
            continue
        cx, cy = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
        for f in b.get("fronts") or []:
            if f.get("type") != "winkel":
                continue
            (ax, ay), (bx, by) = f["a"], f["b"]
            L = math.hypot(bx - ax, by - ay)
            if L < 2 or not near((ax + bx) / 2, (ay + by) / 2):
                continue
            nx, ny = -(by - ay) / L, (bx - ax) / L          # a normal; turn it into the building
            mx, my = (ax + bx) / 2, (ay + by) / 2
            if (cx - mx) * nx + (cy - my) * ny < 0:
                nx, ny = -nx, -ny
            for j in range(max(1, int(L / 5))):             # one light per ~5 m of shop window
                s = (j + 0.5) / max(1, int(L / 5))
                px, py = ax + (bx - ax) * s + nx * 2.0, ay + (by - ay) * s + ny * 2.0     # deeper and lower: at 1.2 m / 2.2 m it lit the awnings
                light(unreal.PointLight, (px, py, 1.5), SHOP_LM, 4.5, 3200, f"Winkellicht_{n_shop}")
                n_shop += 1
unreal.log_warning(f"[straatlicht] {n_lamp} lamp posts lit, {n_shop} shop window lights ({R:.0f} m around {len(eyes)} views; not saved)")
