"""Stadsaudit 09-12 (punt 7: "one tree species everywhere + bare grey trees"): the city's procedural elm protos
(Stad2_<k>_boom<i>, /Game/Lab/Meshes/SM_tree_<0-5>) become the approved Sketchfab scans that already stand in the polder
(/Game/PolderTegels/Meshes/SM_tile_proto_<scan>), with the per-scan root sink of polder2.SINK.

Dutch practice: an avenue or street is planted with ONE species (so one species per tile on streets), parks and the
garden suburb get a mix. Tiles keep their tree spots; only the mesh changes.

  LAB_KEYS=<k,k|all> python tools/unreal/run_ue.py stadbomen "Stadbomen" "trees" --cmd tools/unreal/wereld_stadbomen.py
Test tiles first (Rafi 03-12): e.g. LAB_KEYS=-1_-8,1_5 (gordel, stadshart).
LAB_REVERT=1 puts the procedural protos (SM_tree_<proto>) back on the LAB_KEYS tiles, at their tile-json spot.
Idempotent (10-12): the height comes from the tile json, not from the current actor, so a rerun does not sink twice.
"""
import json
import os
import pathlib
import re
import sys
import zlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "city")]
os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"     # import build_level/build_world_city as libraries only
import build_level as bl          # noqa: E402
import build_world_city as bwc    # noqa: E402
import wegvrij  # noqa: E402

G = "/Game/PolderTegels"
PEXP = ROOT / "unreal" / "export" / "polder"
SEXP = ROOT / "unreal" / "export" / "stad2"
# 09-12 Unreal test: kastanje_1 showed bare twigs through the crown and huge leaf cards, linde_1's trunk base flared like
# a skirt at eye level; the red oak scans hold up close, so streets get those until linde/kastanje are fixed
# 10-12 (Rafi, card): streets get iep, linde and esdoorn (Sketchfab CC BY, tools/city/straatbomen_prep.py), one species
# per street tile, its variants mixed; the plane is dropped. Parks and the garden suburb keep the mix below.
# 10-12 later (Rafi, card): the maple was too coarse up close (big dark leaf cards), streets use elm and lime only
STREET = dict(iep=("straat_iep_1", "straat_iep_3"), linde=("linde_1",))
PARK = ("rode_eik_1", "rode_eik_2", "rode_eik_3", "kastanje_2", "zwarte_populier_1")  # no linde_2: see polder2.SKIP
MIXED = ("park",)   # 12-12: tuinstad trees are street trees (added_trees along the roads); park scans hung to eye level there
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def main():
    assert bwc.les.load_level(bwc.MAP), f"cannot load {bwc.MAP}"
    bwc.load_all()
    protos = {}
    for s in sorted(set(sum(STREET.values(), ()) + PARK)):
        sm = unreal.load_asset(f"{G}/Meshes/SM_tile_proto_{s}")
        f = PEXP / f"tile_proto_{s}.json"
        if sm:
            protos[s] = (sm, json.loads(f.read_text(encoding="utf-8")).get("sink", 0.45) if f.exists() else 0.45)
    assert protos, "no scanned tree protos in /Game/PolderTegels: import the polder first"
    street = {sp: [s for s in v if s in protos] for sp, v in STREET.items() if any(s in protos for s in v)}
    assert street, "no street-tree protos imported (LAB_TILES=polder LAB_KEYS=proto_straat_... build_district.py)"
    species = sorted(street)
    park = [s for s in PARK if s in protos] or list(protos)
    keys = os.environ.get("LAB_KEYS", "")
    pat = re.compile(r"^Stad2_(-?\d+_-?\d+|museumplein)_boom(\d+)$")
    district, tj = {}, {}
    revert = os.environ.get("LAB_REVERT") == "1"
    n, per, fails = 0, {}, []
    for a in eas.get_all_level_actors():
        m = pat.match(a.get_actor_label())
        if not m or (keys != "all" and m.group(1) not in keys.split(",")):
            continue
        k, i = m.group(1), int(m.group(2))
        if k not in district:
            f = SEXP / f"tile_{k}.json"
            for alt in filter(None, os.environ.get("LAB_SEXP", "").split(";")):   # a worktree holds only its own tiles
                if not f.exists():
                    f = pathlib.Path(alt) / f"tile_{k}.json"
            tj[k] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            district[k] = tj[k].get("district", "")
        trs = tj[k].get("trees", [])
        if i >= len(trs):
            continue                             # no tile-json spot: leave it as it is
        tr = trs[i]
        tags, label = list(a.tags), a.get_actor_label()
        if revert:
            tm = unreal.load_asset(f"/Game/Lab/Meshes/SM_tree_{tr['proto']}")
            eas.destroy_actor(a)
            b = eas.spawn_actor_from_object(tm, bl.ue(tr["pos"]), unreal.Rotator(0, 0, tr["yaw"]))
            b.set_actor_label(label)
            b.tags = tags
            b.set_editor_property("is_spatially_loaded", True)
            n += 1
            per["procedural"] = per.get("procedural", 0) + 1
            continue
        h = zlib.crc32(f"{k}:{i}".encode())
        if district[k] in MIXED:
            s = park[h % len(park)]
        else:   # one species per street tile, variants mixed (salt s0: test tiles -9_0 linde, 1_5 and -2_-8 iep)
            sp = street[tj[k].get("species") or species[zlib.crc32(f"s0:{k}".encode()) % len(species)]]
            s = sp[h % len(sp)]
        sm, sink = protos[s]
        x, y, z = tr["pos"]                       # 27-12: older tile jsons have trees on the asphalt
        if k != "museumplein":
            x, y = wegvrij.free(x, y, wegvrij.TREE) or (x, y)
        loc, rot = bl.ue((x, y, z)), a.get_actor_rotation()
        loc.z -= sink * 100.0                    # the root flare in the soil (polder2.SINK, m -> cm), from the json spot
        b = eas.spawn_actor_from_object(sm, loc, rot)
        if not b:                                # 11-12: a spawn can fail; keep the old tree then, never lose a spot
            fails.append(label)
            continue
        eas.destroy_actor(a)
        b.set_actor_label(label)                 # same label: wereld_stad2.py still finds and replaces it
        b.tags = tags
        b.set_editor_property("is_spatially_loaded", True)
        sc = 0.85 + 0.3 * ((h >> 8) % 1000) / 1000.0
        if tr.get("height"):                     # Museumplein: young limes, the height of the approved render
            sc = tr["height"] * 100.0 / (sm.get_bounding_box().max.z - sm.get_bounding_box().min.z)
        b.set_actor_scale3d(unreal.Vector(sc, sc, sc))
        n += 1
        per[s] = per.get(s, 0) + 1
    assert n, f"no Stad2_<k>_boom<i> actors for LAB_KEYS={keys!r}"
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log_warning(f"[stadbomen] {n} trees -> scans {per}; districts {sorted(set(district.values()))}; saved; spawn failed {len(fails)} {fails[:5]}")


main()
unreal.SystemLibrary.quit_editor()     # run in the editor (-ExecutePythonScript): a commandlet cannot spawn in the WP map
