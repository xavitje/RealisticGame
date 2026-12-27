"""Diagnosis, no save (27-12, the hole in the N201): follow every road that leaves the city over its seam with the polder and
note what lies under the wheels (height, mesh, material), every half metre from 100 m inside to 100 m outside.
Road lines: LAB_ROADS (json with "roads" of polder_full.road_list and "plan"). Writes Saved/uitvalswegen.json.

  python tools/unreal/run_ue.py uitvalswegen "Uitvalswegen" "lezen" --timeout 2400
      "--args='-ExecCmds=py <repo>/tools/unreal/wereld_uitvalswegen.py'"   (the other ways quit before the first tick)
"""
import json
import math
import os
import pathlib

import unreal

D = json.loads(pathlib.Path(os.environ["LAB_ROADS"]).read_text())
HOLE = {tuple(h) for h in D["hole"]}
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
if not os.environ.get("LAB_KETEN"):       # wereld_keten.py has the map open already
    assert les.load_level("/Game/Maps/Wereld")
    wpl = unreal.WorldPartitionBlueprintLibrary
    wpl.load_actors([d.guid for d in wpl.get_actor_descs()])
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()


def under(x, y):
    h = unreal.SystemLibrary.line_trace_single(world, unreal.Vector(x * 100, -y * 100, 250), unreal.Vector(x * 100, -y * 100, -600),
                                               unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    if not h:
        return None, "NIETS"
    t = h.to_tuple()
    c = next((v for v in t if isinstance(v, unreal.PrimitiveComponent)), None)
    p = [v for v in t if isinstance(v, unreal.Vector)][1]
    face = [v for v in t if isinstance(v, int) and not isinstance(v, bool)]
    m = c.get_material_from_collision_face_index(face[-1]) if c else None
    m = m[0] if isinstance(m, tuple) else m
    return round(p.z / 100, 3), f"{c.get_owner().get_actor_label() if c else '-'}|{m.get_name() if m else '-'}"


def main():
    out = []
    for r in D["roads"]:
        line = [tuple(p[:2]) for p in D["plan"][r["name"]]]
        if math.dist(line[-1], r["line"][-1]) > 1:
            line += [tuple(p[:2]) for p in r["line"] if math.dist(p[:2], line[-1]) > 1 and p is r["line"][-1]]
        pts = []
        for a, b in zip(line, line[1:]):
            n = max(1, int(math.dist(a, b) * 2))
            u = ((b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b))
            pts += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, u) for i in range(n)]
        cell = [(math.floor(x / 100), math.floor(y / 100)) in HOLE for x, y, _ in pts]
        seams = [i for i in range(1, len(pts)) if cell[i] != cell[i - 1]]
        for i in seams:
            rows = []
            for x, y, u in pts[max(0, i - 200):i + 200]:
                row = [round(x, 2), round(y, 2)]
                for off in (-2.5, 0.0, 2.5):
                    row += under(x - u[1] * off, y + u[0] * off)
                rows.append(row)
            out.append(dict(road=r["id"], style=r["style"], seam=pts[i][:2], rows=rows))
            unreal.log_warning(f"[ue] uitvalsweg {r['id']} at {pts[i][:2]}: {len(rows)} points")
    p = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())) / "uitvalswegen.json"
    p.write_text(json.dumps(out))
    unreal.log_warning(f"[ue] uitvalswegen written {p}")
    unreal.SystemLibrary.quit_editor()


_n = [0]


def _tick(dt):                    # the first ticks: loaded meshes have no collision yet (run 1 hit only the water planes)
    _n[0] += 1
    if _n[0] == 400:
        unreal.unregister_slate_post_tick_callback(_h)
        main()


_h = unreal.register_slate_post_tick_callback(_tick)
