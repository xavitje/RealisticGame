"""28-12: two parked vehicles and two trees of the old quay stood on the road of bridge 10, and six moored boats where its new quay corners came. Puts them
beside it (fixed places: running it twice changes nothing). LAB_STAP3=terug: back. Old places in assets/street/stad2/brug10_vrij.json.   LAB_KETEN=wereld_brug10_vrij"""
import json
import os
import pathlib

import unreal

F = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street" / "stad2" / "brug10_vrij.json"
NEW = dict(SM_busje_full126=(-460.5, -104.3), SM_volvo_s90_full191=(-483.9, -127.1), SM_tree_377=(-480.0, -127.5), SM_tree_379=(-491.0, -102.5),     # m, city
           SM_iddqd_b164=(-486.5, -109.5), SM_iddqd_a110=(-481.5, -107.5), SM_roeiboot131=(-480.3, -111.2), SM_iddqd_a108=(-479.5, -123.3),
           SM_iddqd_c126=(-493.9, 323.6), SM_roeiboot118=(-484.0, 322.5))
have = {a.get_actor_label(): a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()}
old = json.loads(F.read_text()) if F.exists() else {}
pk = []
for n, (X, Y) in NEW.items():
    a = have[n]
    p = a.get_actor_location()
    old.setdefault(n, [p.x, p.y, p.z])
    x, y = (old[n][0], old[n][1]) if os.environ.get("LAB_STAP3") == "terug" else (X * 100, -Y * 100)
    if abs(p.x - x) + abs(p.y - y) > 0.1:
        assert abs(p.x - x) + abs(p.y - y) < 2500, f"{n} is not where it was"
        a.set_actor_location(unreal.Vector(x, y, p.z), False, True)
        assert abs(a.get_actor_location().x - x) < 1, n
        pk.append(a.get_package())
    unreal.log_warning(f"[lagen] {n}: ({p.x / 100:.1f},{-p.y / 100:.1f}) -> ({x / 100:.1f},{-y / 100:.1f})")
if os.environ.get("LAB_STAP3") != "terug":
    boats = [(n, *a.get_actor_bounds(False)) for n, a in have.items() if n.startswith(("SM_iddqd", "SM_roeiboot"))]
    for n, o, e in boats:
        for m, p, f in boats if n in NEW else []:
            if m != n and abs(o.x - p.x) < e.x + f.x and abs(o.y - p.y) < e.y + f.y:
                unreal.log_warning(f"[lagen] {n} touches the box of {m}")
F.write_text(json.dumps(old, indent=1))
if pk:
    assert unreal.EditorLoadingAndSavingUtils.save_packages(pk, False)
