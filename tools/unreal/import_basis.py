"""Stad stap 3: the crew base (tools/buildings/basis.py --export) into Unreal as /Game/Stad/Basis: one Nanite mesh in
the city frame (place at the origin, like the grey city) and the front door leaf with its origin on the hinge.

Run (headless): python tools/unreal/run_ue.py basis_import "Basis" "import" --cmd tools/unreal/import_basis.py
Other buildings the same way, named by env LAB_BUILDING (tools/buildings/<name>.py --export -> unreal/export/<name>/):
                LAB_BUILDING=politie python tools/unreal/run_ue.py politie_import "Politie" "import" --cmd ...
Materials as the Wijk tiles (build_district.py): the Blender knobs travel as parameters of the same CC0-scan masters,
made here under /Game/Stad (the /Game/Wijk masters are left alone). build_grey_city.py places both meshes.
"""
import json
import os
import pathlib
import sys

import unreal

os.environ["LAB_NO_AUTORUN"] = "1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import build_level as bl  # noqa: E402

NAME = os.environ.get("LAB_BUILDING", "basis")
EXP = ROOT / "unreal" / "export" / NAME
PRE = NAME.capitalize() + "_"          # material instance prefix: Basis_..., Politie_...
G = "/Game/Stad"
eal = unreal.EditorAssetLibrary


def safe(t):
    return "".join(ch if ch.isalnum() else "_" for ch in t)


def main():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    bl.G = G
    info = json.loads((EXP / f"{NAME}.json").read_text(encoding="utf-8"))
    masters = dict(M_Scan=bl.master_scan(), M_Paint=bl.master_paint(), M_Simple=bl.master_simple(),
                   M_Glass=bl.master_glass())
    wood = bl.scan_textures("weathered_planks")
    mi = {}
    for name, m in info["materials"].items():
        p, kind = m.get("params", {}), m["master"]
        if kind == "M_Scan":
            tx = bl.scan_textures(p["tex"])
            mi[name] = bl.instance(PRE + safe(name), masters[kind], dict(
                Diff=tx["diff"], Normal=tx["nor"], Rough=tx["rough"], Tint=p.get("tint", (1, 1, 1)),
                ScaleU=p["size_u"], ScaleV=p["size_v"]))
        elif kind == "M_Paint":
            mi[name] = bl.instance(PRE + safe(name), masters[kind], dict(Tint=p.get("tint", (0.8, 0.8, 0.76)),
                                                                              Normal=wood["nor"]))
        elif kind == "M_Simple":
            mi[name] = bl.instance(PRE + safe(name), masters[kind], dict(Color=p["color"], Roughness=p["roughness"],
                                                                              Metallic=p["metallic"]))
        else:
            mi[name] = masters.get(kind, masters["M_Simple"])
    by_safe = {safe(k): v for k, v in mi.items()}
    for stem in info["triangles"]:          # basis: basis + basis_deur; politie: politie
        path = f"{G}/Meshes/SM_{stem}"
        if eal.does_asset_exist(path):
            eal.delete_asset(path)       # a reimport keeps old material slots
        sm = bl.import_fbx(EXP / f"{stem}.fbx")
        if sm is None:
            raise RuntimeError(f"import failed {stem}")
        slots = list(sm.get_editor_property("static_materials"))
        bad = []
        for s in slots:
            nm = str(s.material_slot_name)
            base = nm[:-4] if nm[-4:-3] == "_" and nm[-3:].isdigit() else nm
            hit = by_safe.get(safe(nm)) or by_safe.get(safe(base))
            unreal.log_warning(f"[ue] {stem} slot {nm} -> {hit.get_name() if hit else None}")
            if hit:
                s.set_editor_property("material_interface", hit)
            else:
                bad.append(nm)
        sm.set_editor_property("static_materials", slots)
        bsu = sm.get_editor_property("body_setup")
        if bsu:          # walk on the real floors and stairs
            bsu.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        eal.save_loaded_asset(sm)
        if bad:
            raise RuntimeError(f"{stem}: no material for {bad[:8]}")     # the watchdog stops on this
        unreal.log_warning(f"[ue] {stem}: {len(slots)} slots")


main()
