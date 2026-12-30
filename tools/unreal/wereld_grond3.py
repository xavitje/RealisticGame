"""The new street ground (tools/district/build_grond3.py) into /Game/Maps/Wereld, per stad2 tile:
import SM_tile_<k>_grond, cut the old pavement, grass and road faces out of SM_tile_<k>, place Stad2_<k>_grond at the origin.

  LAB_KEYS=-6_-4,-5_-7 LAB_UEPROJ=D:/RealisticGame/unreal/RealismLab python tools/unreal/run_ue.py grond3 "Stoepen en straten" "wegen"
      --timeout 1800 "--args=-EnablePlugins=Water,PCG,PCGGeometryScriptInterop,GeometryScripting -ExecutePythonScript=<repo>/tools/unreal/wereld_grond3.py"
LAB_STAP=mesh: only the meshes, without loading the Wereld (several editors side by side, LAB_DEEL=0/3, 1/3, 2/3 = every third tile);
LAB_STAP=plaats: only the actors, in one editor. Without it: both.
LAB_STAP=snij: only the old ground out of tile meshes; LAB_STAP=tel: only count what snij would take, per tile (changes nothing).
No LAB_KEYS = every exported tile. A tile whose old ground is already gone is only re-imported (safe to run again).
Undo: import the old tile FBX again (build_district.py, LAB_KEYS) and delete the actors tagged lab_grond3.
Never run while another thread saves the Wereld.
"""
import json
import os
import pathlib
import sys

import unreal

for v in ("LAB_NO_AUTORUN", "LAB_WORLD_LIB", "LAB_CITY_LIB"):
    os.environ[v] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_world_city as bwc  # noqa: E402
sys.path.insert(0, str(ROOT / "tools" / "city"))
import wegvrij  # noqa: E402

G, TAG = "/Game/Stad2Tegels", "lab_grond3"
SRC = pathlib.Path(os.environ.get("LAB_GROND", ROOT / "unreal" / "export" / "stad2_grond"))
ZAK = os.environ.get("LAB_ZAK") == "1"      # only for a freshly imported tile: every run would lower its edge another 2 cm (all tiles had it 27-12)
OLD = {"Real_tiles", "Real_tiles_mos", "Real_asphalt", "Real_grass", "Real_klinkers", "BT_erf", "Rand_gras"}
bl, eal = bwc.bl, unreal.EditorAssetLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sel, edits = unreal.GeometryScript_MeshSelection, unreal.GeometryScript_MeshEdits


def base(slot):
    n = str(slot)
    return n[:-4] if n[-4:-3] in "._" and n[-3:].isdigit() else n


def off_land(dm, old, land):
    """The old faces that (partly) lie beyond the land of the tile: the new ground stops there, the city roads did not (27-12, the
    motorway at the city's edge became a hole). They stay, 2 cm lower."""
    def on(x, y):
        return any(wegvrij.inside((x, y), r[0]) and not any(wegvrij.inside((x, y), h) for h in r[1:]) for r in land)
    out = []
    ids = sel.convert_mesh_selection_to_index_array(dm, old)
    for i in next(v for v in (ids if isinstance(ids, tuple) else (ids,)) if isinstance(v, unreal.Array)):
        p = [v for v in unreal.GeometryScript_MeshQueries.get_triangle_positions(dm, i) if isinstance(v, unreal.Vector)]
        assert len(p) == 3, i
        cx, cy = sum(v.x for v in p) / 3, sum(v.y for v in p) / 3
        if not all(on((cx + (x - cx) * 0.9) / 100, -(cy + (y - cy) * 0.9) / 100) for x, y in [(cx, cy)] + [(v.x, v.y) for v in p]):
            out.append(i)
    if not out:
        return None
    r = sel.convert_index_array_to_mesh_selection(dm, out, unreal.GeometryScriptMeshSelectionType.TRIANGLES)
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, unreal.GeometryScriptMeshSelection))


def cut_old(sm, keep, land, count=False):
    """Delete the flat ground faces (all corners 3 cm under to 13 cm above the street) of the old tile mesh."""
    assets, tri = unreal.GeometryScript_AssetUtils, unreal.GeometryScriptMeshSelectionType.TRIANGLES      # as wereld_wegvrij.py
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    ids = [i for i, m in enumerate(slots) if base(m) in OLD - keep]
    held = getattr(bwc, "HELD", {}).pop(sm.get_name(), None)      # posts already moved by wereld_wegvrij.py, not written yet
    if not ids and not held:
        return 0
    dm = held or unreal.DynamicMesh()
    if not held:
        assets.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(),
                                             unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL), False)
    b = sm.get_bounding_box()
    _, low = sel.select_mesh_elements_in_box(dm, unreal.Box(unreal.Vector(b.min.x - 1, b.min.y - 1, -3.0), unreal.Vector(b.max.x + 1, b.max.y + 1, 13.0)), tri, False, 3)
    _, old = sel.select_mesh_elements_by_material_id(dm, ids[0] if ids else -1, tri)
    for i in ids[1:]:
        _, one = sel.select_mesh_elements_by_material_id(dm, i, tri)
        old = sel.combine_mesh_selections(old, one, unreal.GeometryScriptCombineSelectionMode.ADD)
    old = sel.combine_mesh_selections(old, low, unreal.GeometryScriptCombineSelectionMode.INTERSECTION)
    edge = off_land(dm, old, land)
    if count:
        return sel.get_mesh_selection_info(old)[1] - (sel.get_mesh_selection_info(edge)[1] if edge else 0)
    if edge:
        old = sel.combine_mesh_selections(old, edge, unreal.GeometryScriptCombineSelectionMode.SUBTRACT)
        if ZAK:
            unreal.GeometryScript_MeshTransforms.translate_mesh_selection(dm, edge, unreal.Vector(0, 0, -2))
        unreal.log_warning(f"[grond3] {sm.get_name()}: {sel.get_mesh_selection_info(edge)[1]} old faces beyond the land stay")
    if sm.get_name() == "SM_tile_4_-3":              # 28-12: the narrow old bridge beside Werfweg 3 makes room for brug_9 (tools/buildings/bruggen.py)
        for i in [i for i, m in enumerate(slots) if base(m).startswith("Bridge_")]:
            _, one = sel.select_mesh_elements_by_material_id(dm, i, tri)
            old = sel.combine_mesh_selections(old, one, unreal.GeometryScriptCombineSelectionMode.ADD)
    before = dm.get_triangle_count()
    edits.delete_selected_triangles_from_mesh(dm, old)
    n = before - dm.get_triangle_count()
    if n or held or (edge and ZAK):
        o = unreal.GeometryScriptCopyMeshToAssetOptions()
        for flag in ("enable_recompute_normals", "enable_recompute_tangents", "emit_transaction"):
            o.set_editor_property(flag, False)
        assets.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(), False)
        assert [str(m.material_slot_name) for m in sm.static_materials] == slots, "material slots changed"
        assert sm.get_editor_property("nanite_settings").enabled, "Nanite went off"
        eal.save_loaded_asset(sm, False)
    return n


def materials():
    out = {}
    for n, info in json.loads((SRC / "materials.json").read_text(encoding="utf-8")).items():
        mi = unreal.load_asset(f"{'/Game/PolderTegels' if n == 'P_asfalt' else G}/Materials/Instances/MI_{n}")
        if not mi:                          # new: kerb concrete, red asphalt, paint, posts, sign fronts
            bl.G, p = G, info["params"]
            master = unreal.load_asset(f"{G}/Materials/{info['master']}") or unreal.load_asset(f"/Game/Lab/Materials/{info['master']}")
            assert master, info["master"]
            if info["master"] == "M_Scan":
                tx = bl.scan_textures(p["tex"])
                look = dict(Diff=tx["diff"], Normal=tx["nor"], Rough=tx["rough"], Tint=p["tint"], ScaleU=p["size_u"], ScaleV=p["size_v"])
            elif info["master"] == "M_Leaf":
                look = dict(Diff=bl.texture(bl.DEC / p["image"]))
            else:
                look = dict(Color=p["color"], Roughness=p["roughness"], Metallic=p["metallic"])
            mi = bl.instance(n, master, look)
        assert mi, n
        out[n] = mi
    return out


def mesh(k, mi, meadow, land):
    """SM_tile_<k>_grond in, the old ground out of SM_tile_<k>."""
    old = unreal.load_asset(f"{G}/Meshes/SM_tile_{k}")
    assert old, f"no mesh of tile {k}"
    path = f"{G}/Meshes/SM_tile_{k}_grond"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    sm = bl.import_fbx(SRC / f"tile_{k}_grond.fbx", nanite=False)
    assert sm, k
    slots = list(sm.get_editor_property("static_materials"))
    for s in slots:
        s.set_editor_property("material_interface", mi[base(s.material_slot_name)])
    sm.set_editor_property("static_materials", slots)
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    bl.enable_nanite(sm)
    eal.save_loaded_asset(sm, False)
    return cut_old(old, {"Rand_gras"} if meadow else set(), land)


def main():
    keys = [k for k in os.environ.get("LAB_KEYS", "").split(",") if k] or [f.stem[5:-6] for f in sorted(SRC.glob("tile_*_grond.fbx"))]
    i, n_ = map(int, os.environ.get("LAB_DEEL", "0/1").split("/"))
    keys, step = keys[i::n_], os.environ.get("LAB_STAP", "")
    tiles = json.loads((ROOT / "assets" / "street" / "stad2" / "tiles.json").read_text(encoding="utf-8"))
    have = {}
    if step not in ("mesh", "snij", "tel"):
        assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
        bwc.load_all()
        have = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
        for k in keys:
            assert f"Stad2_{k}" in have, f"tile {k} is not in the Wereld"
    bl.G, cut, pkgs = G, 0, []
    mi = materials() if step != "plaats" else {}
    bl.G = G
    for j, k in enumerate(keys):
        label = f"Stad2_{k}_grond"
        if step != "plaats":
            if label in have:                       # its mesh is about to be replaced
                pkgs.append(have[label].get_package())
                eas.destroy_actor(have.pop(label))
            if step in ("snij", "tel"):          # only the old ground out of a tile mesh that came back from the backup
                n = cut_old(unreal.load_asset(f"{G}/Meshes/SM_tile_{k}"), {"Rand_gras"} if tiles[k].get("meadow") else set(), tiles[k]["land"], step == "tel")
            else:
                n = mesh(k, mi, tiles[k].get("meadow"), tiles[k]["land"])
            cut += n
            unreal.log_warning(f"[grond3] {j + 1}/{len(keys)} {k}: {n} old faces {'found' if step == 'tel' else 'cut'}")
            if j % 10 == 9:
                unreal.SystemLibrary.collect_garbage()
        if step not in ("mesh", "snij", "tel"):
            if label in have:
                pkgs.append(have[label].get_package())
                eas.destroy_actor(have[label])
            sm = unreal.load_asset(f"{G}/Meshes/SM_tile_{k}_grond")
            assert sm, f"no ground mesh of {k}"
            a = bwc.mark(eas.spawn_actor_from_object(sm, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0)), label)
            a.tags = list(a.tags) + [TAG, "lab_polder_grond"]          # polder_pcg.py grows the lawn blades on this tag
            pkgs.append(a.get_package())
    if pkgs:
        unreal.EditorLoadingAndSavingUtils.save_packages(pkgs, False)
    unreal.log_warning(f"[grond3] {len(keys)} tiles {step or 'placed'}, {cut} old faces cut, saved")


main()
unreal.SystemLibrary.quit_editor()
