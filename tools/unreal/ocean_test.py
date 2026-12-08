"""Water-plugin ocean test around the harbour (08-12, Rafi: "echt golven ... eb en vloed ... erover heen varen"):
a WaterZone + WaterBodyOcean with Gerstner waves over the Voorhaven, the piers and ~2 km of coast, spawned unsaved
after the Wereld is loaded (shoot_wereld.py LAB_SETUP_PY). The static sea (zee_water) is hidden with LAB_HIDE.
LAB_TIDE = tide in m relative to mean sea level (e.g. 1.0 high water, -1.0 low water; the Dutch coast: ~+-0.9 m).
The Water plugin is on in Rafi's editor (a dependency of another plugin); -EnablePlugins=Water for the command line.
"""
import json
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
L = unreal.log_warning
SEA = -1.07 + 0.06                    # m, the static sea's level (zee_export.py)
TIDE = float(os.environ.get("LAB_TIDE", "0"))
HALF = float(os.environ.get("LAB_OCEAN_X", "2600"))   # plan m: ocean from -HALF to +HALF along the coast (the Wereld: 12000,
X0, X1, INLAND = -HALF, HALF, 4500.0                   # as far as the static sea zee_water); how far inland the land loop goes
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
# the North Sea: grey-green. In the plugin's water material the highest Absorption channel shows most (default
# 10,150,350 is blue; 115,70,150 went purple, test 9)
COLOUR = (("Absorption", (55.0, 100.0, 80.0)), ("Scattering", (0.3, 0.42, 0.32)))


def ue(x, y, z):
    return unreal.Vector(x * 100.0, -y * 100.0, z * 100.0)    # plan (x east, y north) -> Unreal cm (y flipped)


def prop(o, name, value):
    try:
        o.set_editor_property(name, value)
        L(f"[ocean] {o.get_class().get_name()}.{name} = {value}")
        return True
    except Exception as e:      # the plugin is experimental: names move between versions, log and carry on
        L(f"[ocean] {o.get_class().get_name()}.{name}: {e}")
        return False


plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
coast = sorted((float(x), float(y)) for x, y in plan["coast"]["line"]) if isinstance(plan["coast"], dict) else \
    sorted((float(x), float(y)) for x, y in plan["coast"])
z = SEA + TIDE

zone = eas.spawn_actor_from_class(unreal.WaterZone, ue(0.0, 2500.0, z), unreal.Rotator(0, 0, 0))
zone.set_actor_label("ocean_test_zone")
prop(zone, "zone_extent", unreal.Vector2D((X1 - X0) * 100, 7000.0 * 100))   # x: only the test stretch gets the ocean
# water-info texels ~3 m along the coast and 3.4 m across (2048 over 7 km): the soft edge stays well under Q below
RES_X = min(4096, max(2048, int((X1 - X0) / 3.0 / 256 + 0.5) * 256))   # 7936 left the sea flat blue in game (08-12)
prop(zone, "render_target_resolution", unreal.IntPoint(RES_X, 2048))

# the actor centres the collision box (buoyancy, the plugin's own swim volume): over the sea, from the basins (y 700)
# out to 6.3 km; not over the city, where cellars under -1 m would count as sea
OCY, OCH = 3500.0, 2800.0
oc = eas.spawn_actor_from_class(unreal.WaterBodyOcean, ue(0.0, OCY, z), unreal.Rotator(0, 0, 0))
oc.set_actor_label("ocean_test")
sp = oc.get_component_by_class(unreal.WaterSplineComponent)
# the ocean's spline encloses the LAND (the ocean fills the zone outside it; diag 08-12: a loop round the sea left the
# sea dry): along the coast (beach toe, 40 m seaward of the coast line), round the Voorhaven and the three basins
# (stadsplan_v2 water, so the outer harbour is tidal sea), then far inland. The canals behind the locks stay inside.
Q = 25.0     # m: the loop runs this far under the quays: the water info's soft edge (a few texels) would else bend the
#              surface down in front of the quay walls into a visible curtain (test 7)
HARB = [(-800.0, 1000.0 - Q), (-640.0 - Q, 1000.0 - Q), (-640.0 - Q, 790.0 - Q), (-420.0 + Q, 790.0 - Q),
        (-420.0 + Q, 1000.0 - Q), (180.0 - Q, 1000.0 - Q), (180.0 - Q, 770.0 - Q), (420.0 + Q, 770.0 - Q),
        (420.0 + Q, 1000.0 - Q), (560.0 - Q, 1000.0 - Q), (560.0 - Q, 890.0 - Q), (760.0 + Q, 890.0 - Q)]
pts = [(X0, coast[0][1] + 40.0)] if X0 < coast[0][0] else []      # past the plan's coast data: flat, as zee_export
pts += [(x, y + 40.0) for x, y in coast if X0 <= x < HARB[0][0]] + HARB
pts += [(x, y + 40.0) for x, y in coast if HARB[-1][0] < x <= X1]
pts += [(X1, coast[-1][1] + 40.0)] if X1 > coast[-1][0] else []
pts += [(X1, -INLAND), (X0, -INLAND)]
sp.clear_spline_points(False)
for x, y in pts:
    sp.add_spline_point(ue(x, y, z), unreal.SplineCoordinateSpace.WORLD, False)
sp.set_closed_loop(True, False)
sp.update_spline()
L(f"[ocean] spline {len(pts)} points, z {z:.2f} m (tide {TIDE:+.2f})")

waves = unreal.load_asset("/Water/Waves/GerstnerWaves_Ocean")
L(f"[ocean] waves asset {waves}")
if waves:
    gw = None
    for n in ("water_waves", "WaterWaves"):     # private in some versions: then the asset's own ocean waves stay
        try:
            gw = waves.get_editor_property(n)
            break
        except Exception as e:
            L(f"[ocean] waves.{n}: {e}")
    L(f"[ocean] waves inner {gw}")
    gen = None
    try:
        gen = gw.get_editor_property("gerstner_wave_generator") if gw else None
    except Exception as e:
        L(f"[ocean] generator: {e}")
    if gen:   # North Sea near the coast: short, steep wind waves, 0.3-1 m (unsaved: the engine asset is not touched)
        for k, v in dict(num_waves=16, min_wavelength=300.0, max_wavelength=4000.0, min_amplitude=8.0, max_amplitude=60.0,
                         direction_angular_spread_deg=70.0, small_wave_steepness=0.5, large_wave_steepness=0.2).items():
            prop(gen, k, v)
        try:
            gw.call_method("RecomputeWaves") if hasattr(gw, "call_method") else None
        except Exception as e:
            L(f"[ocean] recompute: {e}")
    # a fresh waves object, so the generator's values are used (editing the asset's generator did not recompute)
    gen2 = unreal.new_object(unreal.GerstnerWaterWaveGeneratorSimple, outer=oc)
    # steepness 0.45 folded the short crests over into dark crease lines (test 8): lower, and more waves instead
    for k, v in dict(num_waves=24, min_wavelength=250.0, max_wavelength=3500.0, min_amplitude=2.0, max_amplitude=22.0,
                     direction_angular_spread_deg=60.0, small_wave_steepness=0.18, large_wave_steepness=0.1,
                     wind_angle_deg=-90.0).items():
        prop(gen2, k, v)
    gw2 = unreal.new_object(unreal.GerstnerWaterWaves, outer=oc)
    prop(gw2, "gerstner_wave_generator", gen2)
    prop(oc, "water_waves", gw2) or (gw and prop(oc, "water_waves", gw))
    try:
        L(f"[ocean] max wave height {oc.get_component_by_class(unreal.WaterBodyOceanComponent).get_max_wave_height()}")
    except Exception as e:
        L(f"[ocean] max wave height: {e}")

# a sea bed: the plugin colours and calms the water by its depth (waves fade where it is shallower than
# target_wave_mask_depth), and there is no ground under the sea or harbour. Harbour and basins 6 m deep (calm), then
# a slope from the quay line out to sea, 25 m deeper per km: small waves inside the piers, full ones offshore.
# mud, not light sand: thin cracks between the water mesh's tiles showed the bright bed as light lines (08-12)
SAND = unreal.load_asset("/Game/PolderTegels/Materials/Instances/MI_P_slib")
SLOPE, Y0, Y1 = 0.025, 1000.0, 6000.0


def plane(label, x0, x1, y0, y1, z, roll=0.0):
    a = eas.spawn_actor_from_object(unreal.load_asset("/Engine/BasicShapes/Plane"),
                                    ue((x0 + x1) / 2, (y0 + y1) / 2, z), unreal.Rotator(roll, 0, 0))
    a.set_actor_label(label)
    a.set_actor_scale3d(unreal.Vector(x1 - x0, y1 - y0, 1.0))     # the 1 m plane -> m
    a.static_mesh_component.set_material(0, SAND)
    return a


bed = plane("ocean_test_bed_haven", X0, X1, 700.0, Y0 + 1.0, -6.0)
roll = __import__("math").degrees(__import__("math").atan(SLOPE))
slope = plane("ocean_test_bed", X0, X1, Y0, Y1, -6.0 - SLOPE * (Y1 - Y0) / 2, roll)
far = slope.get_actor_transform().transform_location(unreal.Vector(0, -50.0, 0)).z    # local -Y = plan north
if far > slope.get_actor_location().z:          # tilted the wrong way: north must be deeper
    slope.set_actor_rotation(unreal.Rotator(-roll, 0, 0), False)
    far = slope.get_actor_transform().transform_location(unreal.Vector(0, -50.0, 0)).z
L(f"[ocean] bed slope: centre {slope.get_actor_location().z / 100:.1f} m, far edge {far / 100:.1f} m")
comp = oc.get_component_by_class(unreal.WaterBodyOceanComponent)
try:
    L(f"[ocean] target_wave_mask_depth was {comp.get_editor_property('target_wave_mask_depth')}")
except Exception as e:
    L(f"[ocean] target_wave_mask_depth: {e}")
prop(comp, "collision_extents", unreal.Vector(HALF * 100.0, OCH * 100.0, 10000.0))   # half sizes, cm (default 500 m)
prop(comp, "target_wave_mask_depth", 3000.0)    # cm: waves full only where the sea is 30 m deep (1 km out), the harbour (6 m) calm
for getter in ("get_water_material_instance", "get_water_material"):
    try:
        mi = getattr(comp, getter)()
        L(f"[ocean] {getter}: {mi}")
        if mi:      # North Sea: grey-green, murky (more absorption, sediment scatter) instead of the Caribbean default
            for n, v in COLOUR:
                try:
                    old = mi.get_vector_parameter_value(n)
                    L(f"[ocean] {n} was {old}")
                    mi.set_vector_parameter_value(n, unreal.LinearColor(*v, old.a))    # alpha is a scale: keep it
                except Exception as e:
                    L(f"[ocean] {n}: {e}")
            break
    except Exception as e:
        L(f"[ocean] {getter}: {e}")
for n in dir(oc.get_component_by_class(unreal.WaterBodyOceanComponent)):
    if any(w in n for w in ("extent", "wave", "attenu", "depth", "material", "shore", "collision_ext")):
        L(f"[ocean] comp attr {n}")
oc.get_component_by_class(unreal.WaterBodyOceanComponent).on_water_body_changed(True) if hasattr(
    unreal.WaterBodyOceanComponent, "on_water_body_changed") else None
if os.environ.get("LAB_OCEAN_DIAG"):    # diagnosis: the zone's and the water mesh's settings, the bed as a grid
    bed.static_mesh_component.set_material(0, unreal.load_asset("/Engine/EngineMaterials/WorldGridMaterial"))
    for o in [zone] + list(zone.get_components_by_class(unreal.ActorComponent)):
        for n in sorted(dir(o)):
            try:
                if n.startswith("_") or callable(getattr(o, n, None)):
                    continue
                L(f"[ocean] diag {o.get_class().get_name()}.{n} = {o.get_editor_property(n)}")
            except Exception:
                pass
L("[ocean] spawned")
