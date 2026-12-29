"""The crew's plan board (stap 41) into /Game/Maps/Wereld: imports tools/props/planbord.py --export (board, push pin, string,
the game's sticky notes) to /Game/Stad/Props/planbord*, hangs an ALabPlanBoard on the wall of the base's living room, and
reimports SM_basis (the old block board on the 1e is gone from basis.py). Saves only its own actor.

Before: blender -b --factory-startup -P tools/buildings/basis.py -- --gang --export --cams none
        python tools/props/planbord_tex.py game;  blender -b --factory-startup -P tools/props/planbord.py -- --export
Then:   set LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab
        python tools/unreal/run_ue.py wereld_planbord "Wereld planbord" "ophangen" --timeout 1800 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_planbord.py"
"""
import json
import math
import os
import pathlib
import sys

import unreal

for k in ("LAB_NO_AUTORUN", "LAB_WORLD_LIB", "LAB_CITY_LIB", "LAB_BASIS_LIB"):
    os.environ[k] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
sys.path.insert(0, str(ROOT / "tools" / "buildings"))
import build_level as bl  # noqa: E402
import build_world_city as bwc  # noqa: E402
import import_basis  # noqa: E402
import museum_heist  # noqa: E402

TAG = "lab_planbord"
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def basis():
    """SM_basis again from its new fbx, every slot with the material it had."""
    path = "/Game/Stad/Meshes/SM_basis"
    had = {str(s.material_slot_name): s.material_interface for s in unreal.load_asset(path).get_editor_property("static_materials")}
    eal.delete_asset(path)
    bl.G = import_basis.G
    sm = bl.import_fbx(ROOT / "unreal" / "export" / "basis" / "basis.fbx")
    assert sm and sm.get_path_name().startswith(path), sm
    slots = list(sm.get_editor_property("static_materials"))
    for s in slots:
        assert had.get(str(s.material_slot_name)), f"new slot {s.material_slot_name}"
        s.set_editor_property("material_interface", had[str(s.material_slot_name)])
    sm.set_editor_property("static_materials", slots)
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    eal.save_loaded_asset(sm)
    unreal.log_warning(f"[ue] SM_basis: {len(slots)} slots (had {len(had)})")


def sharp():
    """Text stays readable with the textures on Low: the UI group ignores that setting."""
    n = 0
    for name in ("plattegrond", "geeltje_", "spel_"):
        for p in eal.list_assets("/Game/Stad/Props", recursive=True):
            t = unreal.load_asset(p) if "/planbord" in p and p.rsplit("/", 1)[1].startswith(name) else None
            if isinstance(t, unreal.Texture2D):
                t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
                eal.save_loaded_asset(t)
                n += 1
    assert n >= 16, f"{n} textures"
    unreal.log_warning(f"[ue] planbord: {n} textures sharp on every setting")


def mesh(name):
    sms = [unreal.load_asset(x) for x in eal.list_assets(f"/Game/Stad/Props/{name}", recursive=True)]
    sm = [x for x in sms if isinstance(x, unreal.StaticMesh)]
    assert len(sm) == 1, f"{name}: {len(sm)} meshes"
    return sm[0]


def main():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    src = ROOT / "unreal" / "export" / "planbord" / "props"
    import_basis.props(src, unreal.load_asset("/Game/Stad/Materials/M_Simple"))
    sharp()
    basis()
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    old = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG)]
    for a in old:
        eas.destroy_actor(a)
    at = json.loads((ROOT / "unreal" / "export" / "basis" / "basis.json").read_text(encoding="utf-8"))["planbord"]
    data = json.loads((ROOT / "assets" / "props" / "planbord" / "planbord.json").read_text())
    a = eas.spawn_actor_from_class(unreal.LabPlanBoard, unreal.Vector(at["pos"][0] * 100, -at["pos"][1] * 100, at["pos"][2] * 100),
                                   unreal.Rotator(0, 0, -at["yaw"]))
    a.set_actor_label("Planbord")
    a.tags = [TAG]
    a.get_editor_property("mesh").set_static_mesh(mesh("planbord"))
    a.set_editor_property("pin", mesh("planbord_punaise"))
    a.set_editor_property("string", mesh("planbord_touw"))
    a.set_editor_property("sheets", {f.stem[len("planbord_spel_"):]: mesh(f.stem) for f in sorted(src.glob("planbord_spel_*.glb"))})
    f = museum_heist.to_city()
    o, x = f(0, 0), f(1, 0)
    n = math.hypot(x[0] - o[0], x[1] - o[1])
    corner = (2.6 - 58.0, 24.6 - 43.0)                  # planbord.py PLAN from the middle of the 116 x 86 cork
    v2 = unreal.Vector2D
    a.set_editor_property("print_", v2(*corner)) if hasattr(a, "print_") else a.set_editor_property("print", v2(*corner))
    a.set_editor_property("cm_per_m", data["cm_per_m"])
    a.set_editor_property("ground_floor", v2(*data["origin_cm"]["bg"]))
    a.set_editor_property("first_floor", v2(*data["origin_cm"]["1e"]))
    a.set_editor_property("museum", v2(o[0] * 100, -o[1] * 100))
    a.set_editor_property("museum_x", v2((x[0] - o[0]) / n, -(x[1] - o[1]) / n))
    # the board must put the cameras in the Wereld where planbord.json has them
    want = [(c["cm"][0] + corner[0], c["cm"][1] + corner[1]) for c in data["cameras"]]
    cams = [c for c in eas.get_all_level_actors() if isinstance(c, unreal.LabSecurityCamera)]
    assert len(cams) == len(want), f"{len(cams)} cameras in the Wereld, {len(want)} in planbord.json"
    for c in cams:
        p = a.on_board(c.get_actor_location())
        d = min(math.hypot(p.x - w[0], p.y - w[1]) for w in want)
        assert d < 0.1, f"{c.get_actor_label()}: {d:.2f} cm off"
    unreal.EditorLoadingAndSavingUtils.save_packages([a.get_package()] + [p for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()
                                                      if TAG in p.get_name()], False)
    ext = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "__ExternalActors__/Maps/Wereld"
    disk = [q for q in ext.rglob("*.uasset") if b"LabPlanBoard" in q.read_bytes()]
    assert len(disk) == 1, f"{len(disk)} plan boards on disk"
    b, e = a.get_actor_bounds(False)
    unreal.log_warning(f"[ue] Wereld planbord: removed {len(old)}, at {a.get_actor_location()} size {e * 2.0}, {len(cams)} cameras fit; saved {disk[0].name}")


main()
unreal.SystemLibrary.quit_editor()
