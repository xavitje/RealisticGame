"""Rafi's shot 13-12: the showcase rows in the hall arcade stood across the arcade and 0.25 m into the court wall (the
pack is a row of six cases along its own y; museum.py placed it at yaw +-90). museum.py now puts every row along its
wall (yaw 0 / 180, 0.45 m off it). This moves the rows already in /Game/Maps/Wereld (Props_showcases_pack_*) and in
museum.json the same way, without a full museum export and rebuild, and saves. Never run while another thread saves
the Wereld.

  python tools/unreal/run_ue.py wereld_showcases "Wereld vitrines" "vitrines" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_showcases.py"
"""
import json
import math
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "buildings"))
import museum_heist  # noqa: E402  (plain python: the museum frame from stadsplan_v2.json)

CX0, CX1 = 14.0, 50.0           # museum.py hall walls (local x)


def frame():
    plan = json.loads((ROOT / "assets" / "city" / "stadsplan_v2.json").read_text(encoding="utf-8"))
    poly = next(p["poly"] for p in plan["buildings"] if p["id"] == "museum")
    (fx, fy), (rx, ry) = poly[1], poly[2]
    return fx, fy, math.atan2(ry - fy, rx - fx)


def fix(x, y, yaw):
    """An old row (city x, y; yaw as in museum.json, local + the museum angle) -> (new city x, y, yaw change),
    None when it is already along its wall (so a second run changes nothing)."""
    fx, fy, th = frame()
    if abs((yaw - math.degrees(th)) % 180.0 - 90.0) > 1.0:
        return None
    c, s = math.cos(th), math.sin(th)
    lx = c * (x - fx) + s * (y - fy)
    dx = -1.15 if abs(lx - (CX0 + 1.6)) < 0.2 else 1.15 if abs(lx - (CX1 - 1.6)) < 0.2 else 0.05   # hall W, E, rooms
    return x + c * dx, y + s * dx, -90.0


def patch_json(path):
    info = json.loads(path.read_text(encoding="utf-8"))
    n = 0
    for p in info.get("props", []):
        f = fix(p["pos"][0], p["pos"][1], p["yaw"]) if p["name"] == "showcases_pack" else None
        if f:
            p["pos"][0], p["pos"][1], p["yaw"] = round(f[0], 4), round(f[1], 4), p["yaw"] + f[2]
            n += 1
    if n:
        path.write_text(json.dumps(info, indent=1), encoding="utf-8")
    return n


def self_check():
    fx, fy, th = frame()
    c, s = math.cos(th), math.sin(th)
    td = math.degrees(th)
    nx, ny, d = fix(fx + c * (CX0 + 1.6) - s * 30.0, fy + s * (CX0 + 1.6) + c * 30.0, 90.0 + td)
    back = (c * (nx - fx) + s * (ny - fy), -s * (nx - fx) + c * (ny - fy))
    assert abs(back[0] - (CX0 + 0.45)) < 1e-6 and abs(back[1] - 30.0) < 1e-6 and d == -90.0, back
    assert fix(nx, ny, 90.0 + td + d) is None       # second run: already along the wall


self_check()

if __name__ == "__main__" and "unreal" not in sys.modules and os.environ.get("LAB_IN_UE") is None:
    try:
        import unreal  # noqa: F401
    except ImportError:
        print("self check ok")
        sys.exit(0)

import unreal  # noqa: E402

os.environ["LAB_NO_AUTORUN"] = "1"
os.environ["LAB_WORLD_LIB"] = "1"
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
bwc.load_all()
moved = 0
for a in eas.get_all_level_actors():
    label = a.get_actor_label()
    if not label.startswith(("Props_showcases_pack", "Prop_showcases_pack")):
        continue
    comp = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
    if comp is not None:
        for i in range(comp.get_instance_count()):
            t = comp.get_instance_transform(i, True)
            f = fix(t.translation.x / 100.0, -t.translation.y / 100.0, -t.rotation.rotator().yaw)
            if f:
                r = t.rotation.rotator()
                t2 = unreal.Transform(unreal.Vector(f[0] * 100.0, -f[1] * 100.0, t.translation.z),
                                      unreal.Rotator(r.roll, r.pitch, r.yaw - f[2]), t.scale3d)
                comp.update_instance_transform(i, t2, True, True, True)
                moved += 1
    else:
        p = a.get_actor_location()
        f = fix(p.x / 100.0, -p.y / 100.0, -a.get_actor_rotation().yaw)
        if f:
            r = a.get_actor_rotation()
            a.set_actor_location_and_rotation(unreal.Vector(f[0] * 100.0, -f[1] * 100.0, p.z),
                                              unreal.Rotator(r.roll, r.pitch, r.yaw - f[2]), False, True)
            moved += 1
js = 0
for base in (ROOT, pathlib.Path("D:/RealisticGame")):
    j = base / "unreal" / "export" / "museum" / "museum.json"
    if j.exists():
        js += patch_json(j)
        break
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log_warning(f"[ue] showcases: moved {moved} rows in the Wereld, {js} in museum.json; saved")
unreal.SystemLibrary.quit_editor()
