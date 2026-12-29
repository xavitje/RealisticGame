"""29-12: every real-brand car in the Wereld (tag leven) becomes one of our brand-free cars (tools/unreal/autos_ombouwen.py), on the same spot.
The actor stays, so its place, streaming and sequence stay; only its mesh, colour and plate change, and it gets its windows as a second actor.
  LAB_KETEN=wereld_autos python tools/unreal/run_ue.py keten "Keten" "x" ... wereld_keten.py      without LAB_SAVE=1: only the list
Again on a done map: does nothing (no old cars left). Drissi cars (tag drissi) are left alone, but nothing is parked into them.
  python tools/unreal/wereld_autos.py      self-check of the choosing, without Unreal"""
import collections
import json
import math
import os
import pathlib
import random

OLD = ("kever", "volvo_s90", "busje", "vwbus", "audi_q8")
SIZES = json.loads((pathlib.Path(__file__).resolve().parents[2] / "assets/life/city_sample_maten.json").read_text(encoding="utf-8"))
VEH = dict(gezinsbus="vehicle01_Van", gezinsauto="vehicle02_Car", sedan_groot="vehicle03_Car", pickup="vehicle04_Truck", suv="vehicle05_Car", sportauto="vehicle06_Car",
           sedan="vehicle07_Car", bezorgbus="vehicle09_Van", taxi="vehicle12_Car", trekker="vehicle08_Truck", stadsbus="vehicle10_Bus", vuilniswagen="vehicle11_Truck")
# how often in a Dutch street: small and family cars, now and then the rest. Lorries, bus and dustcart do not fit a parking bay: they get places of their own (still to do)
SHARE = dict(sedan=26, suv=24, gezinsauto=17, gezinsbus=14, sedan_groot=6, bezorgbus=5, pickup=3, sportauto=3, taxi=2)
WAS_VAN = dict(SHARE, bezorgbus=22, gezinsbus=30, pickup=6)
# Dutch streets: mostly grey, black and white (paint = place in Epic's colour strip)
PAINT = [(.64, 27), (.43, 23), (.035, 19), (.2, 13), (.79, 10), (.855, 5), (.95, 2), (.91, 1)]
FIXED = dict(bezorgbus=.035, taxi=.2)


def outline(model, x, y, yaw, room=0):
    """Corners on the ground in cm; without mirrors (they fold over the kerb), with room to all sides."""
    v = SIZES[VEH[model]] if model in VEH else dict(min=(-250, -95), max=(250, 95))
    half = min(v["max"][1], 100 if model != "bezorgbus" else 115) - 10 + room
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((v["min"][0] - room, -half), (v["max"][0] + room, -half), (v["max"][0] + room, half), (v["min"][0] - room, half))]


def overlap(p, q):
    for box in (p, q):
        for i in range(2):
            ax, ay = box[i + 1][0] - box[i][0], box[i + 1][1] - box[i][1]
            a, b = [x * ax + y * ay for x, y in p], [x * ax + y * ay for x, y in q]
            if max(a) <= min(b) or max(b) <= min(a):
                return False
    return True


def choose(cars, others=(), seed=2912):
    """cars: (old model, x, y, yaw). A new model for each that touches no neighbour; the shortest one where nothing else fits."""
    rnd, got = random.Random(seed), []
    done = [outline("drissi", *o) for o in others]
    near = collections.defaultdict(list)
    for b in done:
        near[round(b[0][0] / 2000), round(b[0][1] / 2000)].append(b)
    # first every place gets the shortest car, so a long one never takes the bay next to it
    base = [outline("sedan", *c[1:]) for c in cars]
    grid = collections.defaultdict(list)
    for i, c in enumerate(cars):
        grid[round(c[1] / 1500), round(c[2] / 1500)].append(i)
    for i, (old, x, y, yaw) in enumerate(cars):
        k = round(x / 1500), round(y / 1500)
        mates = [j for a in (-1, 0, 1) for b in (-1, 0, 1) for j in grid[k[0] + a, k[1] + b] if j != i]
        n = round(x / 2000), round(y / 2000)
        walls = [base[j] for j in mates] + [b for a in (-1, 0, 1) for c in (-1, 0, 1) for b in near[n[0] + a, n[1] + c]]
        # two neighbours of one make look copied: a model that stands next door counts for a quarter
        beside = {got[j] for j in mates if j < i and math.hypot(cars[j][1] - x, cars[j][2] - y) < 800}
        left = {m: w / (4 if m in beside else 1) for m, w in (WAS_VAN if old in ("busje", "vwbus") else SHARE).items()}
        while True:
            m = rnd.choices(list(left), left.values())[0]
            if not any(overlap(outline(m, x, y, yaw, 15), w) for w in walls):
                break
            del left[m]
            if not left:
                m = "sedan"
                break
        got.append(m)
        base[i] = outline(m, x, y, yaw)
    return got


def look(model, rnd):
    return (FIXED.get(model) or rnd.choices([p for p, _ in PAINT], [w for _, w in PAINT])[0]), (28 + rnd.randrange(4) if model == "taxi" else rnd.randrange(28))


def check():
    row = [("volvo_s90", 560 * i, 0, 180 * (i % 2)) for i in range(40)] + [("busje", 0, 5000 + 250 * i, 0) for i in range(40)]
    got = choose(row)
    boxes = [outline(m, *r[1:]) for m, r in zip(got, row)]
    assert not any(overlap(boxes[i], boxes[j]) for i in range(80) for j in range(i))
    assert len(set(got[:40])) >= 5, got[:40]
    assert overlap(outline("sedan", 0, 0, 0), outline("sedan", 100, 100, 45)) and not overlap(outline("sedan", 0, 0, 0), outline("sedan", 0, 230, 0))
    return collections.Counter(got)


def main():
    import unreal
    V, R = unreal.Vector, unreal.Rotator
    save = bool(os.environ.get("LAB_SAVE"))
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    def mesh(model, part, must=True):
        p = f"/Game/Life/CarsLean/{model}/SM_{model}_{part}"
        m = unreal.load_asset(p) if unreal.EditorAssetLibrary.does_asset_exist(p) else None
        assert m or not must, p
        return m

    def dress(a, sm, paint, nr):
        c = a.static_mesh_component
        c.set_editor_property("override_materials", [])      # the old MI_CarPaint per slot
        c.set_static_mesh(sm)
        c.set_default_custom_primitive_data_float(0, paint)
        c.set_default_custom_primitive_data_float(8, nr)

    def windows(a, model, label):
        g = eas.spawn_actor_from_object(mesh(model, "glass"), a.get_actor_location(), a.get_actor_rotation())
        g.tags = ["leven"]
        g.set_actor_label(label + "_glas")
        g.set_folder_path(a.get_folder_path())
        c = g.static_mesh_component
        c.set_mobility(a.static_mesh_component.get_editor_property("mobility"))
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("ld_max_draw_distance", 20000.0)      # see-through is dear, and nobody sees a missing pane at 200 m
        g.attach_to_actor(a, "", *[unreal.AttachmentRule.KEEP_WORLD] * 3, False)

    parked, moving, drissi = [], [], []
    for a in eas.get_all_level_actors():
        sm = a.static_mesh_component.static_mesh if isinstance(a, unreal.StaticMeshActor) else None
        n = sm.get_name() if sm else ""
        q, w = (a.get_actor_location(), a.get_actor_rotation()) if sm else (None, None)
        if "drissi" in [str(t) for t in a.tags] and n.endswith("_body"):
            drissi.append((q.x, q.y, w.yaw))
        elif n in [f"SM_{o}_full" for o in OLD]:
            parked.append((a, (n[3:-5], q.x, q.y, w.yaw)))
        elif n in [f"SM_{o}_body" for o in OLD]:
            moving.append((a, n[3:-5]))
    parked.sort(key=lambda p: (round(p[1][1]), round(p[1][2])))      # the same choice in every run
    models = choose([p[1] for p in parked], drissi)
    rnd = random.Random(12)
    unreal.log_warning(f"[autos] {len(parked)} parked, {len(moving)} driving, {len(drissi)} drissi -> {dict(collections.Counter(models))}")
    if not save:
        return
    for i, ((a, _), m) in enumerate(zip(parked, models)):
        dress(a, mesh(m, "full"), *look(m, rnd))
        a.set_actor_label(f"Auto_{m}_{i}")
        windows(a, m, f"Auto_{m}_{i}")
    seq = unreal.load_asset("/Game/Life/SEQ_Leven") if moving else None
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    bound = {o.get_path_name(): b for b in seq.get_bindings() for o in unreal.MovieSceneSequenceExtensions.locate_bound_objects(seq, b, world)} if seq else {}
    for i, (a, _) in enumerate(moving):
        m = ("sedan", "suv", "gezinsbus", "gezinsauto")[i % 4]
        paint, nr = look(m, rnd)
        hubs = {k.split("_")[2] + k.split("_")[3]: p["hub"] for k, p in SIZES[VEH[m]]["parts"].items() if p.get("hub")}
        kids = [k for k in a.get_attached_actors() if isinstance(k, unreal.StaticMeshActor)]
        for k in kids:
            at = k.get_editor_property("root_component").get_editor_property("relative_location")
            front, side = at.x > 0, "L" if at.y < 0 else "R"
            old_r = at.z
            hub = hubs[("Front" if front else "Rear") + side]
            dress(k, (not front and mesh(m, "rear_" + side.lower(), False)) or mesh(m, "wheel_" + side.lower()), paint, nr)
            k.set_actor_relative_location(V(*hub), False, False)
            b = bound.get(k.get_path_name())
            if not b:
                unreal.log_warning(f"[autos] wheel {k.get_actor_label()} is not in SEQ_Leven: it will stand still")
                continue
            for tr in b.get_tracks():      # its place is in the sequence too, and a smaller wheel turns faster
                for sec in tr.get_sections():
                    ch = {str(c.get_editor_property("channel_name")): c for c in sec.get_all_channels()}
                    for axis, v in zip("XYZ", hub):
                        ch[f"Location.{axis}"].set_default(v)
                    keys = ch["Rotation.Y"].get_keys()
                    if len(keys) == 2:
                        f = keys[1].get_time().frame_number.value
                        keys[1].set_time(unreal.FrameNumber(max(1, round(f * hub[2] / old_r))))
        dress(a, mesh(m, "body"), paint, nr)
        a.set_actor_label(f"Auto_rijdend_{m}_{i}")
        windows(a, m, f"Auto_rijdend_{m}_{i}")
        assert len(kids) == 4, f"{a.get_actor_label()}: {len(kids)} wheels"
    if seq:
        unreal.EditorAssetLibrary.save_loaded_asset(seq)
    left = [a.get_actor_label() for a in eas.get_all_level_actors() if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh
            and any(a.static_mesh_component.static_mesh.get_name().startswith(f"SM_{o}_") for o in OLD)]
    assert not left, f"still old cars: {left[:5]}"
    assert unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning("[autos] saved")


try:
    import unreal  # noqa: F401
except ImportError:
    print(check())
else:
    check()
    main()
