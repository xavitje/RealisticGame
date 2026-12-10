"""Count Stad2_<k>_boom<i> actors per mesh kind (scan proto vs procedural SM_tree), outside the given test keys."""
import os, re, collections
import unreal
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Wereld")
test = set(os.environ.get("LAB_KEYS", "").split(","))
pat = re.compile(r"^Stad2_(-?\d+_-?\d+)_boom(\d+)$")
c, keys = collections.Counter(), collections.Counter()
for a in eas.get_all_level_actors():
    m = pat.match(a.get_actor_label())
    if not m:
        continue
    smc = a.get_component_by_class(unreal.StaticMeshComponent)
    mesh = smc.static_mesh.get_name() if smc and smc.static_mesh else "?"
    kind = "scan" if "proto" in mesh else "procedural"
    where = "test" if m.group(1) in test else "rest"
    c[(where, kind)] += 1
    if where == "rest" and kind == "scan":
        keys[m.group(1)] += 1
unreal.log_warning(f"[count] {dict(c)} rest-scan tiles {dict(keys.most_common(12))}")
unreal.SystemLibrary.quit_editor()
