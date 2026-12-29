"""Diagnosis, no save: line traces from a shoot_wereld view (LAB_VIEWS, default v2_invulling) through the image centre and
a point at the right third (24 mm on a 36 mm sensor: right third = 0.25 x the focal distance to the right), logging
every hit (actor label, component, static mesh, distance) along each ray.

  LAB_VIEWS=v2_invulling python tools/unreal/run_ue.py wereld_trace "Wereld trace" "inv" --timeout 2400 \
      "--args=-ExecutePythonScript=D:/RealisticGame/tools/unreal/wereld_trace.py"
"""
import math
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

EXTRA = {   # copied from shoot_wereld.py (importing it would start its screenshot tick)
    "v2_invulling": ((-766.0, 286.0, 1.7), (-753.5, 299.0, 7.0)),
}
name = os.environ.get("LAB_VIEWS", "v2_invulling")
eye, tgt = EXTRA[name]
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
assert les.load_level("/Game/Maps/Wereld")
wpl = unreal.WorldPartitionBlueprintLibrary
wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

f = [tgt[i] - eye[i] for i in range(3)]
L = math.sqrt(sum(v * v for v in f))
f = [v / L for v in f]
r = [f[1], -f[0], 0.0]                       # forward x up (plan frame: x east, y north, z up)
rl = math.sqrt(r[0] ** 2 + r[1] ** 2)
r = [v / rl for v in r]
rays = {"centre": f, "right_third": [f[i] + 0.25 * r[i] for i in range(3)]}
for ray, d in rays.items():
    dl = math.sqrt(sum(v * v for v in d))
    end = [eye[i] + 500.0 * d[i] / dl for i in range(3)]
    hits = unreal.SystemLibrary.line_trace_multi(world, bl.ue(eye), bl.ue(end), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                 True, [], unreal.DrawDebugTrace.NONE, True)
    if not hits:    # at -ExecutePythonScript time the editor physics scene may not hold the WP actors yet
        unreal.log_warning(f"[ue] trace {name} {ray}: no physics hit, ray against actor bounds instead")
        o = bl.ue(eye)
        o = (o.x, o.y, o.z)
        e = bl.ue(end)
        dv = (e.x - o[0], e.y - o[1], e.z - o[2])
        found = []
        for a in eas.get_all_level_actors():
            c, x = a.get_actor_bounds(False)
            if x.x <= 0 or x.x > 30000:          # skip empty and landscape-sized actors
                continue
            t0, t1 = 0.0, 1.0
            for i, (ci, xi) in enumerate(((c.x, x.x), (c.y, x.y), (c.z, x.z))):
                if abs(dv[i]) < 1e-6:
                    if abs(o[i] - ci) > xi:
                        t0 = 2.0
                    continue
                ta, tb = sorted(((ci - xi - o[i]) / dv[i], (ci + xi - o[i]) / dv[i]))
                t0, t1 = max(t0, ta), min(t1, tb)
            if t0 <= t1:
                smc = a.get_component_by_class(unreal.StaticMeshComponent)
                mesh = smc.static_mesh.get_path_name() if smc and smc.static_mesh else "-"
                found.append((t0 * 500.0, a.get_actor_label(), mesh, round(2 * x.z / 100, 1)))
        for dist, label, mesh, h in sorted(found)[:8]:
            unreal.log_warning(f"[ue] trace {name} {ray}: bounds entry {dist:.1f} m  actor {label}  height {h} m  mesh {mesh}")
        continue
    for h in hits[:6]:
        t = h.to_tuple()
        actor, comp, dist = t[9], t[10], t[3]       # HitResult: ..., distance (3), ..., hit_actor (9), hit_component (10)
        mesh = comp.static_mesh.get_path_name() if isinstance(comp, unreal.StaticMeshComponent) and comp.static_mesh else "-"
        unreal.log_warning(f"[ue] trace {name} {ray}: {dist / 100:.1f} m  actor {actor.get_actor_label() if actor else '-'}"
                           f"  comp {comp.get_name() if comp else '-'}  mesh {mesh}")
unreal.log_warning("[ue] trace done (nothing saved)")
unreal.SystemLibrary.quit_editor()
