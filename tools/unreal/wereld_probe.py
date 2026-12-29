"""Diagnosis, no save: which actors stand at a point of /Game/Maps/Wereld (all World Partition actors loaded, as shoot_wereld).
For the named actors: transform and mesh; for each probe point: every actor whose bounds come within RADIUS of it
(label, class, meshes incl. ISM/HISM sources, folder, tags, level, data layers). Output: Saved/wereld_probe.txt.

  python tools/unreal/run_ue.py wereld_probe "Wereld probe" "b14" --timeout 2400 \
      "--args=-ExecutePythonScript=D:/RealisticGame/tools/unreal/wereld_probe.py"
"""
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

NAMED = ["Stad2_-8_2", "Stad2_-2_5"]
POINTS = {"v2_invulling": (-766.0, 286.0, 1.7), "v2_warenhuis": (-166.1, 547.5, 1.7)}   # plan m (shoot_wereld eyes)
RADIUS = 3000.0     # cm
OUT = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "wereld_probe.txt"

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert les.load_level("/Game/Maps/Wereld")
wpl = unreal.WorldPartitionBlueprintLibrary
descs = wpl.get_actor_descs()
wpl.load_actors([d.guid for d in descs])
actors = eas.get_all_level_actors()
lines = [f"Wereld: {len(descs)} WP actor descs, {len(actors)} actors loaded"]


def meshes(a):
    out = []
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        sm = c.static_mesh
        kind = type(c).__name__
        n = c.get_instance_count() if isinstance(c, unreal.InstancedStaticMeshComponent) else 1
        out.append(f"{kind}({n}) {sm.get_path_name() if sm else '-'}")
    return out


def data_layers(a):
    try:
        return [str(d.get_name()) for d in a.get_editor_property("data_layer_assets") or []]
    except Exception as e:      # property name differs between versions
        return [f"? {type(e).__name__}"]


def describe(a):
    t = a.get_actor_transform()
    c, x = a.get_actor_bounds(False)
    v = lambda u: f"({u.x / 100:.0f},{-u.y / 100:.0f},{u.z / 100:.0f})"    # noqa: E731  (plan m: x east, y north)
    r = lambda u: f"({u.roll:.0f},{u.pitch:.0f},{u.yaw:.0f})"                # noqa: E731
    return (f"{a.get_actor_label()} [{type(a).__name__}] loc {v(t.translation)} rot {r(t.rotation.rotator())} scale {t.scale3d.x:g},{t.scale3d.y:g},{t.scale3d.z:g}"
            f" bounds plan {v(c - x)}..{v(c + x)}"
            f" folder '{a.get_folder_path()}' tags {[str(x) for x in a.tags]} level {a.get_level().get_path_name() if a.get_level() else '-'}"
            f" layers {data_layers(a)} meshes {meshes(a)[:6]}")


by_label = {a.get_actor_label(): a for a in actors}
for n in NAMED:
    lines.append(f"NAMED {n}: " + (describe(by_label[n]) if n in by_label else "NOT FOUND"))
for name, p in POINTS.items():
    q = bl.ue(p)
    near = []
    for a in actors:
        c, x = a.get_actor_bounds(False)
        if x.x <= 0 and x.y <= 0 and x.z <= 0:
            continue
        d = sum(max(abs(qi - ci) - xi, 0.0) ** 2 for qi, ci, xi in ((q.x, c.x, x.x), (q.y, c.y, x.y), (q.z, c.z, x.z))) ** 0.5
        if d <= RADIUS:
            near.append((d, a))
    lines.append(f"POINT {name} plan {p} ue ({q.x:.0f},{q.y:.0f},{q.z:.0f}): {len(near)} actors within {RADIUS / 100:.0f} m")
    for d, a in sorted(near, key=lambda t: t[0]):
        lines.append(f"  {d / 100:5.1f} m  " + describe(a))
odd = [a for a in actors if any(k in type(a).__name__ for k in ("LevelInstance", "PackedLevel", "HLOD", "WorldPartitionHLOD"))]
lines.append(f"level instances / packed level / HLOD actors in the whole map: {len(odd)}")
lines += ["  " + describe(a) for a in odd[:20]]
OUT.write_text("\n".join(lines), encoding="utf-8")
unreal.log_warning(f"[ue] probe written {OUT} ({len(lines)} lines, nothing saved)")
unreal.SystemLibrary.quit_editor()
