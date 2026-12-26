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


# Wereld ronde 3: painted sheet metal (Blender "metaal_geverfd" -> M_Paint on metal_plate_02) drew as a flat colour;
# it gets M_PaintMetal (grime, rust, corrugation). Corrugated parts by material name (pitch m, depth), wear as in Blender.
METAL = {"As_clad": dict(Pitch=0.2, Depth=0.35, Wear=0.4, Tint=(0.42, 0.42, 0.40)),   # 0.55 read white in the sun
         "As_container_b": dict(Pitch=0.3, Depth=0.3, Wear=0.5),
         "As_container_r": dict(Pitch=0.3, Depth=0.3, Wear=0.5), "As_container_g": dict(Pitch=0.3, Depth=0.3, Wear=0.5),
         "Ts_white": dict(Wear=0.08)}     # the tank canopy: white enamelled steel, M_Simple in Blender


def is_metal(name, m):
    return name in METAL or (m["master"] == "M_Paint" and m.get("params", {}).get("tex") == "metal_plate_02")


def metal_instance(mi_name, name, m, master):
    p = m.get("params", {})
    tint = p.get("tint") or p.get("color") or (0.8, 0.8, 0.76)
    if name == "Ts_white":
        tint = (0.78, 0.78, 0.76)        # 0.86 white clipped in the sun
    return bl.instance(mi_name, master, dict(dict(Tint=tint, Wear=0.3, Depth=0.0), **METAL.get(name, {})))


def glow_master():
    """Unlit light: lit letters and lamp bars (supermarkt 26-12). Glow in cd/m2, as the exposure rooms expect."""
    m = bl.new_material("M_Glow")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    c = bl.expr(m, unreal.MaterialExpressionVectorParameter, -400, -100, parameter_name="Color", default_value=unreal.LinearColor(1, 1, 1, 1))
    g = bl.expr(m, unreal.MaterialExpressionScalarParameter, -400, 100, parameter_name="Glow", default_value=500.0)
    x = bl.expr(m, unreal.MaterialExpressionMultiply, -200, 0)
    bl.mel.connect_material_expressions(c, "", x, "A")
    bl.mel.connect_material_expressions(g, "", x, "B")
    bl.mel.connect_material_property(x, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    bl.mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def main():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    bl.G = G
    info = json.loads((EXP / f"{NAME}.json").read_text(encoding="utf-8"))
    masters = dict(M_Scan=bl.master_scan(), M_Paint=bl.master_paint(), M_Simple=bl.master_simple(),
                   M_Glass=bl.master_glass(), M_PaintMetal=bl.master_paint_metal())
    for m in masters.values():     # recreated masters lose the flag: Map Check then hides the viewport (no screenshots)
        m.set_editor_property("used_with_nanite", True)
        m.set_editor_property("used_with_instanced_static_meshes", True)     # the Wereld draws props as ISM (13-12)
        eal.save_loaded_asset(m)
    wood = bl.scan_textures("weathered_planks")
    mi = {}
    for name, m in info["materials"].items():
        p, kind = m.get("params", {}), m["master"]
        if is_metal(name, m):
            mi[name] = metal_instance(PRE + safe(name), name, m, masters["M_PaintMetal"])
        elif kind == "M_Scan":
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
        elif kind == "M_Glow":
            mi[name] = bl.instance(PRE + safe(name), masters.get(kind) or masters.setdefault(kind, glow_master()), dict(Color=p["color"], Glow=p["glow"]))
        elif kind == "M_Leaf":      # 26-12: hedge leaves (car park) fell back to M_Simple: white
            mi[name] = bl.instance(PRE + safe(name), masters.get(kind) or masters.setdefault(kind, unreal.load_asset("/Game/Stad2Tegels/Materials/M_Leaf")),
                                   dict(Diff=bl.texture(bl.DEC / (p.get("image") or "leaves_elm.png"))))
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
        if stem.endswith("_water"):                     # rand_water (the polder ditches): the city's own water material
            water = unreal.load_asset("/Game/Wijk/Materials/M_Water")
            for s in slots:
                s.set_editor_property("material_interface", water)
            sm.set_editor_property("static_materials", slots)
            eal.save_loaded_asset(sm)
            unreal.log_warning(f"[ue] {stem}: {len(slots)} water slots")
            continue
        if stem.endswith("_glas"):                      # see-through: clear glass, no Nanite (it cannot draw glass)
            clear = bl.master_glass_clear()
            for s in slots:
                s.set_editor_property("material_interface", clear)
            sm.set_editor_property("static_materials", slots)
            ns = sm.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", False)
            sm.set_editor_property("nanite_settings", ns)
            eal.save_loaded_asset(sm)
            unreal.log_warning(f"[ue] {stem}: {len(slots)} glass slots")
            continue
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
    props(EXP / "props", masters["M_Simple"])
    import fix_ism_usage  # noqa: F401,E402  (runs on import) the glTF/glass materials made above come back without the ISM flag


def see_through(mat):
    """Translucent (or additive ...) material: Nanite cannot draw it. The glTF importer sets the blend mode as an
    override on the material instance, so look at the overrides before the parent."""
    ok = (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED)
    while isinstance(mat, unreal.MaterialInstance):
        ov = mat.get_editor_property("base_property_overrides")
        if ov and ov.get_editor_property("override_blend_mode"):
            return ov.get_editor_property("blend_mode") not in ok
        mat = mat.get_editor_property("parent")
    return bool(mat) and mat.get_editor_property("blend_mode") not in ok


def props(src, simple):
    """The free Sketchfab props (tools/buildings/museum_props.py --unreal: 1 m tall, bottom centre on the origin) as
    Nanite meshes with their own textures in /Game/Stad/Props/<name>; build_grey_city.py places and scales them."""
    files = sorted(src.glob("*.glb")) if src.exists() else []
    tasks = []
    for f in files:
        if os.environ.get("LAB_PROPS_KEEP") and eal.does_directory_exist(f"{G}/Props/{f.stem}"):
            continue      # 26-12: a prop other buildings already use stays as it is
        if eal.does_directory_exist(f"{G}/Props/{f.stem}"):
            eal.delete_directory(f"{G}/Props/{f.stem}")       # a reimport keeps old materials
        t = unreal.AssetImportTask()
        t.filename, t.destination_path = str(f), f"{G}/Props/{f.stem}"
        t.automated, t.replace_existing, t.save = True, True, True
        tasks.append(t)
    if tasks:
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    glaze = bl.instance(PRE + "wc_glaze", simple, dict(Color=(0.86, 0.86, 0.84), Roughness=0.3, Metallic=0.0))
    for t, f in zip(tasks, [pathlib.Path(t.filename) for t in tasks]):
        meshes = [p for p in t.imported_object_paths if isinstance(unreal.load_asset(p), unreal.StaticMesh)]
        if not meshes:
            raise RuntimeError(f"no mesh from {t.filename}")
        for p in meshes:
            sm = unreal.load_asset(p)
            # 13-12: the glTF M_Default instance drew the white basin dark and blotchy whatever its values; the engine
            # basic material drew it white and smooth. Glazed sanitary ware gets our own M_Simple white.
            if f.stem.startswith("wc_"):
                slots = list(sm.get_editor_property("static_materials"))
                for sl in slots:
                    if any(k in str(sl.material_slot_name).lower() for k in ("ceramic", "terracotta")):
                        sl.set_editor_property("material_interface", glaze)
                        unreal.log_warning(f"[ue] {f.stem}: slot {sl.material_slot_name} -> wc_glaze")
                sm.set_editor_property("static_materials", slots)
            glassy = any(see_through(sl.material_interface) for sl in sm.get_editor_property("static_materials"))
            ns = sm.get_editor_property("nanite_settings")      # Nanite cannot draw glass: those stay normal meshes
            ns.set_editor_property("enabled", not glassy)
            # the fallback mesh (Lumen, and Nanite's stand-in) at the default relative error 1.0 cut the 145k-tri Geberit
            # basin to ~970 faceted tris (13-12 game shot); props are small, so keep them almost whole
            ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.RELATIVE_ERROR)
            ns.set_editor_property("fallback_relative_error", 0.05)
            if glassy:
                unreal.log_warning(f"[ue] see-through, no Nanite: {p}")
            sm.set_editor_property("nanite_settings", ns)
            eal.save_loaded_asset(sm)
            unreal.log_warning(f"[ue] {p}: LOD0 {sm.get_num_triangles(0)} tris")
        unreal.log_warning(f"[ue] prop {pathlib.Path(t.filename).stem}: {meshes}")


if not os.environ.get("LAB_BASIS_LIB"):       # paint_metal.py imports this file for its materials
    main()
