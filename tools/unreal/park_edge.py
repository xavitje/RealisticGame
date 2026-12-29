"""26-12: the parked cars of the Wijk to the quay's edge and into the new car park (plan: tools/life/park_edge.py), trees in the car
park's strips, and the quay trees and lamps that stand where the bridge lands out of the way. Works on /Game/Maps/Wereld and saves.

  python tools/unreal/run_ue.py park_edge "Auto's" "naar de rand" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/park_edge.py"
Run it after wereld_own.py with LAB_OWN=kade; a second run finds the cars already in place and only refreshes the car park."""
import json
import math
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = os.environ["LAB_CITY_LIB"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

TAG = "lab_kade_leven"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
plan = json.loads((ROOT / "assets/life/grachtengordel_oost/park_edge.json").read_text(encoding="utf-8"))
kade = json.loads((ROOT / "unreal/export/kade/kade.json").read_text(encoding="utf-8"))


def ue(x, y, z):
    return unreal.Vector(x * 100, -y * 100, z * 100)


def main():
    old = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG)]
    for a in old:
        eas.destroy_actor(a)
    cars = [a for a in eas.get_all_level_actors() if "Auto_geparkeerd" in str(a.get_folder_path())]
    left = list(plan["cars"])
    looks, n = {}, dict(moved=0, gone=0, there=0, unknown=0)
    for a in cars:
        smc = a.get_component_by_class(unreal.StaticMeshComponent)
        name = smc.static_mesh.get_name()[3:].replace("_full", "")
        looks.setdefault(name, []).append((smc.static_mesh, [smc.get_material(i) for i in range(smc.get_num_materials())]))
        p = a.get_actor_location()
        x, y = p.x / 100, -p.y / 100
        c = next((c for c in left if math.dist((c["x"], c["y"]), (x, y)) < 0.3), None)
        if not c:
            n["there" if any(c["to"] and math.dist(c["to"][:2], (x, y)) < 0.3 for c in left) else "unknown"] += 1
        elif c["to"]:
            a.modify()                           # a move alone does not mark its file as changed: 387 cars stood back in their old spots
            a.set_actor_location_and_rotation(unreal.Vector(c["to"][0] * 100, -c["to"][1] * 100, p.z), unreal.Rotator(0, 0, -c["to"][2]), False, True)
            n["moved"] += 1
        else:
            eas.destroy_actor(a)
            n["gone"] += 1
    unreal.log_warning(f"[ue] parked cars: {n}, models { {k: len(v) for k, v in looks.items()} }")
    assert n["moved"] + n["there"] > 300, "the plan does not fit the parked cars in the map"
    for b in plan["bays"]:
        mesh, mats = looks[b["car"]][b["paint"] % len(looks[b["car"]])]
        a = eas.spawn_actor_from_object(mesh, ue(b["x"], b["y"], b["z"]), unreal.Rotator(0, 0, -b["yaw"]))
        for i, m in enumerate(mats):
            a.static_mesh_component.set_material(i, m)
        a.tags = ["leven", TAG]
        a.set_folder_path("Leven/Auto_geparkeerd_kade")
    unreal.log_warning(f"[ue] car park: {len(plan['bays'])} cars")
    # trees in the strips: street elms, planted ones of 12 years old
    protos = [unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{i}") for i in (0, 3)]      # the canal trees: the scans' far leaves were pale and coarse
    for i, p in enumerate(kade["trees"]):
        a = eas.spawn_actor_from_object(protos[i % 2], ue(p[0], p[1], p[2] - 0.05), unreal.Rotator(0, 0, 137.0 * i))
        k = 0.62 + 0.06 * (i % 3)
        a.set_actor_scale3d(unreal.Vector(k, k, k))
        a.set_actor_label(f"Kade_leven_boom{i}")
        a.tags = [TAG]
        a.set_editor_property("is_spatially_loaded", True)
    # what stands or floats where the bridge lands (the Amstelweg, y -66.5 .. -53.5): quay trees, a lamp post with its light, boats
    way = lambda x, y, m: 398 < x < 458 and -66.2 - m < y < -53.8 + m   # noqa: E731
    gone = []
    for a in eas.get_all_level_actors():
        lab, p = a.get_actor_label(), a.get_actor_location()
        x, y = p.x / 100, -p.y / 100
        boat = "/Boats/" in (a.static_mesh_component.static_mesh.get_path_name() if isinstance(a, unreal.StaticMeshActor) and a.static_mesh_component.static_mesh else "")
        if (lab.startswith("SM_tree_") and way(x, y, 1.0) and x < 420) or (boat and way(x, y, 2.5)):
            gone.append(f"{lab} ({x:.0f}, {y:.0f})")
            eas.destroy_actor(a)
        elif lab.startswith(("Wijklicht_4_-1", "Wijklicht_3_-1")):
            for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                for i in reversed(range(c.get_instance_count())):
                    t = c.get_instance_transform(i, True).translation
                    if way(t.x / 100, -t.y / 100, 0.5):
                        a.modify()
                        c.modify()
                        c.remove_instance(i)
                        gone.append(f"{lab} post")
            for c in a.get_components_by_class(unreal.LocalLightComponent):
                t = c.get_world_location()
                if way(t.x / 100, -t.y / 100, 0.5):
                    c.set_editor_property("intensity", 0.0)      # a light of a saved actor cannot be destroyed from Python
                    c.set_editor_property("visible", False)
                    gone.append(f"{lab} light")
    unreal.log_warning(f"[ue] out of the bridge's way: {gone}")
    dirty = len(unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()) + len(unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages())
    unreal.log_warning(f"[ue] {dirty} changed files to save")
    assert dirty >= n["moved"], "the moved cars are not marked as changed"
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning("[ue] park_edge saved")


assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
main()
unreal.SystemLibrary.quit_editor()
