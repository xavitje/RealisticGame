"""Diagnosis, no save (stap 20, grass street by the museum): which actors cover a few ground points of the Wereld,
by their bounds (a vertical ray from 30 m up to 5 m down), with mesh and first material. Scene metres in LAB_POINTS
("x,y;x,y"), default: the grass street on the Keizersgracht west of the Nieuwe Spiegelstraat and a normal Wijk street.

  python tools/unreal/run_ue.py wereld_ground_probe "Wereld grond" "lezen" --timeout 2400
      "--args=-ExecutePythonScript=D:/RG_k/tools/unreal/wereld_ground_probe.py"
"""
import json
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
PTS = [tuple(float(v) for v in p.split(",")) for p in os.environ.get("LAB_POINTS", "-470,130;-520,180;-300,70").split(";")]
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert les.load_level("/Game/Maps/Wereld")
wpl = unreal.WorldPartitionBlueprintLibrary
wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
out = {}
actors = []
for a in eas.get_all_level_actors():
    c, x = a.get_actor_bounds(False)
    if 0 < x.x < 100000 and 0 < x.y < 100000:
        actors.append((a, c, x))
for px, py in PTS:
    X, Y = px * 100.0, -py * 100.0
    rows = []
    for a, c, x in actors:
        if abs(X - c.x) <= x.x and abs(Y - c.y) <= x.y and c.z - x.z < 3000 and c.z + x.z > -500:
            smc = a.get_component_by_class(unreal.StaticMeshComponent)
            mesh = smc.static_mesh.get_name() if smc and smc.static_mesh else "-"
            mat = smc.get_material(0).get_name() if smc and smc.static_mesh and smc.get_material(0) else "-"
            rows.append(dict(label=a.get_actor_label(), cls=a.get_class().get_name(), mesh=mesh, mat=mat,
                             z=[round((c.z - x.z) / 100, 2), round((c.z + x.z) / 100, 2)], size=[round(2 * x.x / 100), round(2 * x.y / 100)],
                             tags=[str(t) for t in a.tags]))
    rows.sort(key=lambda r: r["size"][0] * r["size"][1])
    out[f"{px},{py}"] = rows[:40]
    unreal.log_warning(f"[ue] probe {px},{py}: {len(rows)} actors")
(ROOT / "unreal" / "RealismLab").exists()
p = pathlib.Path(unreal.Paths.project_saved_dir()) / "ground_probe.json"
p.write_text(json.dumps(out, indent=1))
unreal.log_warning(f"[ue] probe written {p}")
unreal.SystemLibrary.quit_editor()
