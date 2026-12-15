"""Street lights of the old canal district in /Game/Maps/Wereld (Rafi 15-12: "Stad verlicht, polder donker").
wereld_straatlicht.py only reads the stad2 plan, so the district's own 278 posts stayed dark. This lights those and places
the extra posts of tools/street/wijk_lamps.py (mesh: tools/props/make_lamp_post.py), one actor per 100 m tile.

Same light, glass and tag (Nachtlicht) as wereld_straatlicht.py, with its own tag lab_wijklicht; idempotent.
  LAB_LAMP_TILES=-3_-2,-3_-1   only these tiles (a trial)
"""
import collections
import json
import math
import os
import pathlib
import sys

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
os.environ["LAB_LIGHT_LIB"] = "1"
import wereld_straatlicht as ws  # noqa: E402

bl, bwc, eas = ws.bl, ws.bwc, ws.eas
TAG, ONLY = "lab_wijklicht", set(filter(None, os.environ.get("LAB_LAMP_TILES", "").split(",")))
AREA = ROOT / "assets" / "street" / "grachtengordel_oost"


def post_mesh():
    path = "/Game/Lab/Meshes/SM_Lantaarn"
    sm = unreal.load_asset(path)
    if not sm:
        o = unreal.FbxImportUI()
        o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal = True, False, False, False
        o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
        o.static_mesh_import_data.combine_meshes = True
        bl.import_file(ROOT / "unreal" / "export" / "lantaarn" / "lantaarn.fbx", "/Game/Lab/Meshes", o, "SM_Lantaarn")
        sm = unreal.load_asset(path)
        sm.set_material(0, unreal.load_asset("/Game/Wijk/Materials/Instances/MI_Prop_pole"))
        unreal.EditorAssetLibrary.save_asset(path)
    h = sm.get_bounding_box()
    assert 480 < h.max.z < 505 and abs(h.min.z) < 5, f"lamp post has the wrong size: {h.min.z} .. {h.max.z} cm"
    return sm


def obstacles():
    """Footprints (Unreal cm) of cars, benches and other props up to 12 m; trees are skipped, their crowns hang over lamps.
    Bounds instead of traces: at -ExecutePythonScript time the physics scene does not hold the district tiles yet."""
    out = []
    for a in eas.get_all_level_actors():
        c = a.get_component_by_class(unreal.MeshComponent)
        if not c or a.actor_has_tag(TAG):
            continue
        mesh = c.static_mesh if isinstance(c, unreal.StaticMeshComponent) else None
        if mesh and "tree" in mesh.get_name().lower():
            continue
        o, e = a.get_actor_bounds(False)
        if 5 < max(e.x, e.y) < 600 and o.z + e.z > 35 and o.z - e.z < 450:
            out.append((o.x - e.x - 30, o.y - e.y - 30, o.x + e.x + 30, o.y + e.y + 30, a.get_actor_label()))
    return out


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    gone = 0
    for a in eas.get_all_level_actors():
        if a.actor_has_tag(TAG):
            eas.destroy_actor(a)
            gone += 1
    tiles = json.loads((AREA / "tiles.json").read_text(encoding="utf-8"))
    per = collections.defaultdict(lambda: ([], []))            # tile -> (posts in the tile mesh, extra posts)
    for k, t in tiles.items():
        per[k][0].extend((x, y, 0.0) for x, y in {tuple(p[:2]) for p in t["lamps"] + t["added_lamps"]})
    blocked, obs = 0, obstacles()
    for x, y, z in json.loads((AREA / "lamps_extra.json").read_text(encoding="utf-8")):
        u = bl.ue((x, y, 0))
        hit = next((o[4] for o in obs if o[0] < u.x < o[2] and o[1] < u.y < o[3]), None)
        if hit:
            blocked += 1
            unreal.log_warning(f"[wijklicht] blocked at {x} {y}: {hit}")
            continue
        per[f"{math.floor(x / 100)}_{math.floor(y / 100)}"][1].append((x, y, z))
    sm, mat, cyl = post_mesh(), ws.glow_material(), unreal.load_asset("/Engine/BasicShapes/Cylinder")
    n_a = n_old = n_new = 0
    for k, (old, new) in per.items():
        pts = old + new
        if not pts or (ONLY and k not in ONLY):
            continue
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, bl.ue((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), 0)))
        a.set_actor_label(f"Wijklicht_{k}")
        a.tags = [TAG, ws.NIGHT]
        a.set_editor_property("is_spatially_loaded", True)
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        glass = ws.add(a, unreal.HierarchicalInstancedStaticMeshComponent)
        glass.set_static_mesh(cyl)
        glass.set_material(0, mat)
        glass.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        glass.set_editor_property("cast_shadow", False)
        glass.set_editor_property("instance_end_cull_distance", ws.DRAW)
        glass.add_instances([unreal.Transform(bl.ue((x, y, z + 4.55)), unreal.Rotator(0, 0, 0), unreal.Vector(0.41, 0.41, 0.3))
                             for x, y, z in pts], False, True)
        if new:
            posts = ws.add(a, unreal.HierarchicalInstancedStaticMeshComponent)
            posts.set_static_mesh(sm)
            posts.set_collision_profile_name("BlockAll")
            posts.set_editor_property("instance_end_cull_distance", ws.DRAW)
            posts.add_instances([unreal.Transform(bl.ue(p), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1)) for p in new], False, True)
        for x, y, z in pts:
            ws.point(a, (x, y, z + ws.LAMP["z"]), ws.LAMP)
        n_a, n_old, n_new = n_a + 1, n_old + len(old), n_new + len(new)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[wijklicht] Wereld: removed {gone} old actors, {n_a} tile actors, {n_old} own posts lit, {n_new} new posts, "
                       f"{blocked} spots blocked (car, bench, wall); saved")


main()
