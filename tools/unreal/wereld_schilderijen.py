"""The museum's real paintings (stap 43) into /Game/Maps/Wereld: imports tools/props/schilderijen.py's glb files to
/Game/Stad/Props/schilderij_*, reimports SM_museum (the drawn placeholders are gone from museum.py) and hangs one actor per
painting from museum.json "art". Saves only its own actors; a rerun replaces them.

Before: blender -b --factory-startup -P tools/buildings/museum.py -- --export --cams none
        blender -b --factory-startup -P tools/props/schilderijen.py
Then:   set LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab
        python tools/unreal/run_ue.py wereld_schilderijen "Wereld schilderijen" "ophangen" --timeout 3000 "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_schilderijen.py"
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
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "buildings")]
import build_level as bl  # noqa: E402
import build_world_city as bwc  # noqa: E402
import import_basis  # noqa: E402

TAG = "lab_schilderij"
eal = unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
ART = json.loads((ROOT / "unreal" / "export" / "museum" / "museum.json").read_text(encoding="utf-8"))["art"]


def museum():
    """SM_museum again from its new fbx, every slot with the material it had."""
    path = "/Game/Stad/Meshes/SM_museum"
    old = unreal.load_asset(path)
    had = {str(s.material_slot_name): s.material_interface for s in old.get_editor_property("static_materials")}
    trace = old.get_editor_property("body_setup").get_editor_property("collision_trace_flag")
    eal.delete_asset(path)
    bl.G = import_basis.G
    sm = bl.import_fbx(ROOT / "unreal" / "export" / "museum" / "museum.fbx")
    assert sm and sm.get_path_name().startswith(path), sm
    slots = list(sm.get_editor_property("static_materials"))
    for s in slots:
        assert had.get(str(s.material_slot_name)), f"new slot {s.material_slot_name}"
        s.set_editor_property("material_interface", had[str(s.material_slot_name)])
    sm.set_editor_property("static_materials", slots)
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", trace)
    eal.save_loaded_asset(sm)
    unreal.log_warning(f"[ue] SM_museum: {len(slots)} slots (had {len(had)}), {trace}")


def mesh(q):
    sm = [x for x in (unreal.load_asset(p) for p in eal.list_assets(f"/Game/Stad/Props/schilderij_{q}", recursive=True)) if isinstance(x, unreal.StaticMesh)]
    assert len(sm) == 1, f"{q}: {len(sm)} meshes"
    return sm[0]


def compress():
    """A texture whose sides are no powers of two (or 4) gets no mips, no streaming and no compression: 157 paintings took
    1.4 GB of video memory that way (16-12). Stretched to a power of two (the uv undoes it), at most 2K."""
    n = 0
    for a in ART:
        for p in eal.list_assets(f"/Game/Stad/Props/schilderij_{a['q']}", recursive=True):
            t = unreal.load_asset(p)
            if isinstance(t, unreal.Texture2D):
                t.set_editor_property("power_of_two_mode", unreal.TexturePowerOfTwoSetting.STRETCH_TO_POWER_OF_TWO)
                t.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
                t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
                t.set_editor_property("never_stream", False)
                t.set_editor_property("max_texture_size", 2048)
                eal.save_loaded_asset(t)
                n += 1
    assert n == len(ART), f"{n} textures"
    unreal.log_warning(f"[ue] schilderijen: {n} textures compressed")


def turn(a):
    """Front of the mesh = +y. Flat: the front up, the top of the picture away from the workshop's door side."""
    if not a["flat"]:
        return unreal.Rotator(0, 0, -a["yaw"])
    r = math.radians(-a["yaw"])
    return unreal.MathLibrary.make_rot_from_yz(unreal.Vector(0, 0, 1), unreal.Vector(math.sin(r), -math.cos(r), 0))


def main():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    import_basis.props(ROOT / "unreal" / "export" / "museum_art" / "props", unreal.load_asset("/Game/Stad/Materials/M_Simple"))
    compress()
    meshes = {a["q"]: mesh(a["q"]) for a in ART}
    assert len(meshes) == len(ART), "a painting hangs twice"
    museum()
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    old = [a for a in eas.get_all_level_actors() if a.actor_has_tag(TAG)]
    for a in old:
        eas.destroy_actor(a)
    new = []
    for a in ART:
        x, y, z = a["pos"]
        s = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x * 100, -y * 100, z * 100), turn(a))
        s.set_actor_label(f"Schilderij_{a['q']}")
        s.tags = [TAG]
        s.set_folder_path("Museum/Schilderijen")
        c = s.static_mesh_component
        c.set_static_mesh(meshes[a["q"]])
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        new.append(s)
    dirty = [p for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages() if "__ExternalActors__" in p.get_name()]
    mine = [s.get_package() for s in new]
    if old:                                             # the removed ones have to go from disk too
        mine += [p for p in dirty if p not in mine]
    unreal.EditorLoadingAndSavingUtils.save_packages(mine, False)
    ext = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())) / "__ExternalActors__/Maps/Wereld"
    disk = sum(TAG.encode() in q.read_bytes() for q in ext.rglob("*.uasset"))
    assert disk == len(ART), f"{disk} paintings on disk, {len(ART)} wanted"
    unreal.log_warning(f"[ue] Wereld schilderijen: removed {len(old)}, hung {len(new)}, {disk} on disk")


if not os.environ.get("LAB_SCHILDERIJ_LIB"):
    main()
    unreal.SystemLibrary.quit_editor()
