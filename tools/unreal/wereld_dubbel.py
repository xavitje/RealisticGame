"""30-12: models that stand twice on one spot in the Wereld. Writes a list; LAB_DUBBEL=weg takes the exact doubles of plain decoration out (one stays).
  LAB_KETEN=wereld_dubbel LAB_UIT=<json> [LAB_DUBBEL=weg]     Undo: D:/RG_backup/hoeken_3012/v3/actors/wereld_actoren.tar
Plain = a StaticMeshActor or PropInstances (instanced props, no code of its own) with one mesh and no tag that the game code asks for, not a pump, post or lamp."""
import collections
import json
import os
import pathlib
import re

import unreal

EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
CODE = "".join(f.read_text(encoding="utf-8", errors="ignore") for f in pathlib.Path("D:/RealisticGame/unreal/RealismLab/Source/RealismLab").glob("*.*"))
WORDS = set(re.findall(r'(?:TEXT\(|FName\()"([^"]+)"', CODE))


def used(tag):
    return any(tag == w or ("%" in w and tag.startswith(w.split("%")[0]) and w.split("%")[0]) or (w.endswith((":", "_")) and tag.startswith(w)) for w in WORDS)


def all_of(c, many):
    return [c.get_instance_transform(i, True) for i in range(many)] if many else [c.get_world_transform()]


at = collections.defaultdict(list)
for a in EAS.get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if c.static_mesh:
            many = c.get_instance_count() if isinstance(c, unreal.InstancedStaticMeshComponent) else 0
            t = c.get_instance_transform(0, True) if many else c.get_world_transform()
            p = t.translation
            at[c.static_mesh.get_path_name(), many, round(p.x), round(p.y), round(p.z)].append((a, c, t))
rows, out = [], []
for (mesh, many, *_), v in sorted(at.items(), key=lambda q: q[0]):
    if len({a.get_name() for a, _, _ in v}) < 2:
        continue
    v.sort(key=lambda q: not any(str(g).startswith("lab_own_") for g in q[0].tags))      # the one its own script knows stays
    a0, c0, t0 = v[0]
    first = all_of(c0, many)
    for a, c, t in v[1:]:
        gap = (t.translation - t0.translation).length()
        same = all((p.translation - q.translation).length() < 0.05 and (p.scale3d - q.scale3d).length() < 1e-3 and abs(p.rotation.angular_distance(q.rotation)) < 1e-3
                   for p, q in zip(all_of(c, many), first))
        mats = [str(m and m.get_path_name()) for m in c.get_materials()] == [str(m and m.get_path_name()) for m in c0.get_materials()]
        why = [str(g) for x in (a, a0) for g in x.tags if used(str(g))]
        plain = all(type(x) in (unreal.StaticMeshActor, unreal.PropInstances) and len(x.get_components_by_class(unreal.StaticMeshComponent)) == 1
                    and not x.get_components_by_class(unreal.LightComponent) for x in (a, a0)) and not why and not any(w in mesh for w in ("pomp", "paal", "lantaarn"))
        gone = same and mats and plain
        rows.append(dict(mesh=mesh.split(".")[-1], labels=[a0.get_actor_label(), a.get_actor_label()], kind=[type(a0).__name__, type(a).__name__], x=round(t.translation.x / 100, 2),
                         y=round(-t.translation.y / 100, 2), z=round(t.translation.z / 100, 2), gap_cm=round(gap, 2), same=same, same_materials=mats, instances=many,
                         tags=sorted({str(g) for x in (a, a0) for g in x.tags}), game_tags=sorted(set(why)), can_go=gone))
        if gone and a not in out:
            out.append(a)
pathlib.Path(os.environ["LAB_UIT"]).write_text(json.dumps(rows, indent=0))
unreal.log_warning(f"[palen] {len(rows)} doubles, {sum(r['same'] for r in rows)} exact, {len(out)} plain ones can go")
if os.environ.get("LAB_DUBBEL") == "weg" and out:
    assert len(out) <= 56, len(out)
    for a in out:
        assert EAS.destroy_actor(a)
    assert unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[palen] {len(out)} taken out, saved")
