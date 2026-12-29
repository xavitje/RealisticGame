"""29-12, read only: every car in the Wereld with its height above the street, cars that stand in each other, bodies without windows in place -> Saved/autos_controle.json
  LAB_KETEN=autos_controle (wereld_keten.py)"""
import collections
import json
import os
import pathlib

import unreal

os.environ["LAB_AUTOS_LIB"] = "1"
import wereld_autos as wv  # noqa: E402
del os.environ["LAB_AUTOS_LIB"]

rows, glass, all_cars = [], {}, []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    sm = a.static_mesh_component.static_mesh if isinstance(a, unreal.StaticMeshActor) else None
    if not sm or "/Life/CarsLean/" not in sm.get_path_name():
        continue
    n = sm.get_name()[3:]
    if n.endswith("_glass"):
        glass[a.get_actor_label()] = a.get_actor_location()
    elif n.endswith(("_full", "_body")):
        all_cars.append((a, n.rsplit("_", 1)))
for a, (model, part) in all_cars:
    q, r, s = a.get_actor_location(), a.get_actor_rotation(), a.get_actor_scale3d()
    ground = wv.street(q.x, q.y)
    gap = q.z - ground if ground is not None else None
    rows.append(dict(label=a.get_actor_label(), model=model, part=part, x=q.x, y=q.y, z=q.z, yaw=r.yaw, tilt=max(abs(r.pitch), abs(r.roll)), scale=[s.x, s.y, s.z],
                     gap=gap, glass=a.get_actor_label() + "_glas" in glass and (glass[a.get_actor_label() + "_glas"] - q).length() < .1))
clash = []
box = [wv.outline(r["model"], r["x"], r["y"], r["yaw"]) for r in rows]
near = collections.defaultdict(list)
for i, r in enumerate(rows):
    k = round(r["x"] / 2000), round(r["y"] / 2000)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            clash += [(rows[j]["label"], r["label"]) for j in near[k[0] + a, k[1] + b] if wv.overlap(box[i], box[j]) and {rows[j]["model"], r["model"]} != {"trekker", "oplegger"}]
    near[k].append(i)
out = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "autos_controle.json"
out.write_text(json.dumps(dict(rows=rows, clash=clash), indent=0))
bad = [r for r in rows if r["gap"] is not None and not -2 < r["gap"] < 10]
for r in bad[:40]:
    unreal.log_warning(f"[autos] off the street: {r['label']} {r['gap']} at {r['x']:.0f}, {r['y']:.0f}, {r['z']:.0f}")
unreal.log_warning(f"[autos] check: {len(rows)} cars, {len(clash)} in each other, {len(bad)} off the street, {sum(r['gap'] is None for r in rows)} without a ground tile (inner city), {sum(not r['glass'] for r in rows)} without windows in place")
