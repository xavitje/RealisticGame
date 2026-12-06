"""Runtime PCG grass on the polder tiles around the player (06-12): the verges/ditch banks (P_berm) and the
pastures/farm grass (P_wei, P_wei2) get the same Poly Haven blades as the approved baked test tiles, generated only
near the player (or the editor camera), so the whole polder needs no baked grass.

Graph (one per kind, hierarchical generation on a 2D grid, runtime trigger, partitioned):
  points grid every COARSE cm in the cell -> up 40 m -> ray down (complex, render material) -> keep the kind's materials
  -> copy a NxN cluster onto each kept point -> jitter -> ray down again -> keep the kind's materials (crisp edges)
  -> random 0..1 density -> one slice per plant family (share, scale range from the baked test tile) -> spawner.
Recipe (shares, scales) from unreal/export/polder/tile_6_-17.json (verge "grass", pasture "grass_field").

Run (editor, PCG enabled on the command line; Rafi's uproject is not edited):
  LAB_POLDER_PCG_TEST=6_-17 python tools/unreal/run_ue.py polder_pcg "Polder PCG" "x" --timeout 2400
      --task script:D:/RG_x/tools/unreal/polder_pcg.py "--args=-EnablePlugins=PCG,PCGGeometryScriptInterop"
With LAB_POLDER_PCG_TEST=<tile> it first generates both graphs on-demand over that tile and logs instance counts
per mesh (the check that the material filter works), then places the runtime volumes and saves.
"""
import collections
import json
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXP = ROOT / "unreal" / "export" / "polder"
G = "/Game/PolderTegels"
PCG_DIR = f"{G}/PCG"
TAG = "lab_polder_pcg"
MAP = "/Game/Maps/Wereld"
COARSE = 50.0                    # cm between the first rays
N_CLUSTER = 3                    # NxN blades per coarse cell: (3 / 0.5 m)^2 = 36 per m2 (verge 38, pasture ~32 baked)
# kind: ground material slots, cull (start, end) cm, hi-gen grid, generation radius cm
KINDS = dict(
    berm=dict(slots=("P_berm",), cull=(8000, 14000), grid="GRID64", radius=16000.0, src="grass"),
    wei=dict(slots=("P_wei", "P_wei2"), cull=(1500, 3000), grid="GRID32", radius=4500.0, src="grass_field"),
)
FAMILIES = ("grass_medium_01", "grass_medium_02", "dandelion_01", "shrub_sorrel_01", "nettle_plant", "celandine_01")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
log = unreal.log_warning


def recipe(kind):
    """{family: (share, smin, smax, {mesh: weight})} from the baked test tile's blades of this kind."""
    pts = json.loads((EXP / "tile_6_-17.json").read_text(encoding="utf-8"))[KINDS[kind]["src"]]
    fam = collections.defaultdict(lambda: ([], {}))
    for proto, v in pts.items():
        f = next(f for f in FAMILIES if f in proto)
        fam[f][0].extend(p[4] for p in v)
        fam[f][1][proto] = len(v)
    n = sum(len(s) for s, _ in fam.values())
    out = {}
    for f, (sc, w) in fam.items():
        sc = sorted(sc)
        out[f] = (len(sc) / n, sc[len(sc) // 20], sc[len(sc) * 19 // 20], w)
    assert abs(sum(v[0] for v in out.values()) - 1.0) < 1e-6
    return out


def ground_materials(kind):
    """The material instance paths of the kind's slots on the test tile meshes (slots share instances)."""
    paths = set()
    for k in ("6_-17", "-23_-1", "-23_-2"):
        sm = unreal.load_asset(f"{G}/Meshes/SM_tile_{k}")
        if sm is None:
            continue
        for s in sm.get_editor_property("static_materials"):
            if str(s.material_slot_name).split(".")[0] in KINDS[kind]["slots"] and s.material_interface:
                paths.add(s.material_interface.get_path_name())
    assert paths, f"no ground material for {kind}"
    others = set()                       # the same instance on another slot gets grass too: say so
    for k in ("6_-17", "-23_-1", "-23_-2"):
        sm = unreal.load_asset(f"{G}/Meshes/SM_tile_{k}")
        for s in (sm.get_editor_property("static_materials") if sm else []):
            if s.material_interface and s.material_interface.get_path_name() in paths:
                others.add(str(s.material_slot_name))
    log(f"[ue] pcg {kind}: materials {sorted(paths)} (slots {sorted(others)})")
    return sorted(paths)


def pins(node, out):
    return [str(p.get_editor_property("properties").get_editor_property("label"))
            for p in node.get_editor_property("output_pins" if out else "input_pins")]


def edge(g, a, b, a_pin=None, b_pin=None):
    ao, bi = pins(a, True), pins(b, False)
    a_pin = a_pin or ao[0]
    b_pin = b_pin or bi[0]
    assert a_pin in ao and b_pin in bi, f"pins {a.get_name()} {ao} -> {b.get_name()} {bi}: {a_pin} -> {b_pin}"
    g.add_edge(a, a_pin, b, b_pin)
    return b


def node(g, cls, **props):
    n, s = g.add_node_of_type(cls)
    for k, v in props.items():
        s.set_editor_property(k, v)
    return n, s


def selector(name):
    sel = unreal.PCGAttributePropertyInputSelector()
    r = unreal.PCGAttributePropertySelectorBlueprintHelpers.set_attribute_name(sel, name)
    return r[0] if isinstance(r, tuple) else sel if r is not False else sel


def raycast(g):
    n, s = node(g, unreal.PCGWorldRaycastElementSettings, unbounded=True)
    q = s.get_editor_property("world_query_params")
    for k, v in dict(trace_complex=True, get_reference_to_render_material=True, ignore_pcg_hits=True).items():
        q.set_editor_property(k, v)
    s.set_editor_property("world_query_params", q)
    return n


def keep_materials(g, prev, mats):
    """Points whose ImpactRenderMaterial is one of mats: a chain of EQUAL filters, the hits merged."""
    hits = []
    for m in mats:
        t = unreal.PCGMetadataTypesConstantStruct()
        t.set_editor_property("type", unreal.PCGMetadataTypes.SOFT_OBJECT_PATH)
        t.set_editor_property("soft_object_path_value", unreal.SoftObjectPath(m))
        f, fs = node(g, unreal.PCGAttributeFilteringSettings, operator=unreal.PCGAttributeFilterOperator.EQUAL,
                     use_constant_threshold=True, attribute_types=t, target_attribute=selector("ImpactRenderMaterial"))
        edge(g, prev[0], f, prev[1])
        out = pins(f, True)
        hits.append(f)
        prev = (f, out[1])               # the rest goes on to the next material
    if len(hits) == 1:
        return hits[0], pins(hits[0], True)[0]
    mg, _ = node(g, unreal.PCGMergeSettings)
    for h in hits:
        edge(g, h, mg, pins(h, True)[0])
    return mg, None


def build_graph(kind, mats):
    name = f"PG_Gras_{kind}"
    path = f"{PCG_DIR}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    g = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, PCG_DIR, unreal.PCGGraph, unreal.PCGGraphFactory())
    g.set_editor_property("use_hierarchical_generation", True)
    g.set_editor_property("hi_gen_grid_size", getattr(unreal.PCGHiGenGrid, KINDS[kind]["grid"]))
    half = int(KINDS[kind]["grid"][4:]) * 50.0
    grid, _ = node(g, unreal.PCGCreatePointsGridSettings, grid_extents=unreal.Vector(half, half, 0),
                   cell_size=unreal.Vector(COARSE, COARSE, 100), coordinate_space=unreal.PCGCoordinateSpace.LOCAL_COMPONENT,
                   cull_points_outside_volume=True, point_position=unreal.PCGPointPosition.CELL_CENTER)
    up, _ = node(g, unreal.PCGTransformPointsSettings, offset_min=unreal.Vector(0, 0, 4000), offset_max=unreal.Vector(0, 0, 4000))
    edge(g, grid, up)
    coarse = edge(g, up, raycast(g))
    kept = keep_materials(g, (coarse, None), mats)
    step = COARSE / N_CLUSTER
    ext = COARSE / 2 - step / 2
    cl, _ = node(g, unreal.PCGCreatePointsGridSettings, grid_extents=unreal.Vector(ext + 1, ext + 1, 0),
                 cell_size=unreal.Vector(step, step, 100), coordinate_space=unreal.PCGCoordinateSpace.WORLD,
                 point_position=unreal.PCGPointPosition.CELL_CENTER)
    cp, _ = node(g, unreal.PCGCopyPointsSettings)
    edge(g, cl, cp, None, "Source")
    edge(g, kept[0], cp, kept[1], "Target")
    jit, _ = node(g, unreal.PCGTransformPointsSettings, offset_min=unreal.Vector(-step / 2, -step / 2, 4000),
                  offset_max=unreal.Vector(step / 2, step / 2, 4000), absolute_rotation=True,
                  rotation_min=unreal.Rotator(0, 0, 0), rotation_max=unreal.Rotator(0, 0, 0))
    edge(g, cp, jit)
    fine = edge(g, jit, raycast(g))
    blades = keep_materials(g, (fine, None), mats)
    dn, _ = node(g, unreal.PCGDensityNoiseSettings)
    edge(g, blades[0], dn, blades[1])
    lo = 0.0
    for f, (share, smin, smax, w) in sorted(recipe(kind).items()):
        hi = min(1.0, lo + share)
        df, _ = node(g, unreal.PCGDensityFilterSettings, lower_bound=lo, upper_bound=hi)
        edge(g, dn, df)
        lo = hi
        tr, _ = node(g, unreal.PCGTransformPointsSettings, uniform_scale=True, absolute_scale=True,
                     scale_min=unreal.Vector(smin, smin, smin), scale_max=unreal.Vector(smax, smax, smax),
                     absolute_rotation=True, rotation_min=unreal.Rotator(-7, -7, 0), rotation_max=unreal.Rotator(7, 7, 360))
        edge(g, df, tr)
        sp, ss = node(g, unreal.PCGStaticMeshSpawnerSettings)
        sel = ss.get_editor_property("mesh_selector_parameters")
        entries = []
        for proto, weight in sorted(w.items()):
            sm = unreal.load_asset(f"{G}/Meshes/SM_{proto}")
            assert sm, proto
            d = unreal.PCGSoftISMComponentDescriptor()
            for k, v in dict(static_mesh=sm, instance_start_cull_distance=KINDS[kind]["cull"][0],
                             instance_end_cull_distance=KINDS[kind]["cull"][1], cast_shadow=True).items():
                d.set_editor_property(k, v)
            e = unreal.PCGMeshSelectorWeightedEntry()
            e.set_editor_property("descriptor", d)
            e.set_editor_property("weight", max(1, weight))
            entries.append(e)
        sel.set_editor_property("mesh_entries", entries)
        edge(g, tr, sp)
        log(f"[ue] pcg {kind} {f}: share {share:.3f}, scale {smin:.2f}-{smax:.2f}, {len(entries)} meshes")
    rad = g.get_editor_property("generation_radii")
    key = f"radius{int(KINDS[kind]['grid'][4:]) * 100}"
    pq = rad.get_editor_property(key)
    pq.set_editor_property("default", KINDS[kind]["radius"])     # PerQualityLevelFloat: the same on every quality
    rad.set_editor_property(key, pq)
    g.set_editor_property("generation_radii", rad)
    unreal.EditorAssetLibrary.save_loaded_asset(g)
    return g


def volume(g, centre, half, label, runtime):
    a = eas.spawn_actor_from_class(unreal.PCGVolume, unreal.Vector(*centre))
    a.set_actor_scale3d(unreal.Vector(half[0] / 100, half[1] / 100, half[2] / 100))   # the brush is 200 cm
    c = a.get_component_by_class(unreal.PCGComponent)
    c.set_graph(g)
    c.set_editor_property("generation_trigger", unreal.PCGComponentGenerationTrigger.GENERATE_AT_RUNTIME if runtime
                          else unreal.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)
    c.set_editor_property("is_component_partitioned", runtime)
    a.set_actor_label(label)
    a.tags = list(a.tags) + [TAG]
    return a, c


def main():
    assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP), MAP
    wpl = unreal.WorldPartitionBlueprintLibrary
    wpl.load_actors([d.guid for d in wpl.get_actor_descs()])      # only loaded actors are found and hit by rays
    for a in eas.get_all_level_actors():
        if TAG in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
    graphs = {k: build_graph(k, ground_materials(k)) for k in KINDS}
    test = os.environ.get("LAB_POLDER_PCG_TEST", "")
    tests = []
    if test:
        i, j = (int(v) for v in test.split("_"))
        for k, g in graphs.items():          # on-demand, one 100 m cell, not partitioned: count what comes out
            tests.append((k, *volume(g, ((i + 0.5) * 10000, -(j + 0.5) * 10000, 0),
                                     (5000, 5000, 6000), f"pcg_test_{k}", False)))
    state = dict(t=0, started=False)

    def finish():
        for k, a, c in tests:
            n = collections.Counter()
            for ism in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                n[ism.get_editor_property("static_mesh").get_name() if ism.get_editor_property("static_mesh") else "?"] \
                    += ism.get_instance_count()
            log(f"[ue] pcg test {k}: {sum(n.values())} instances in {len(n)} meshes {dict(n.most_common(6))}")
            try:
                td = c.get_generated_graph_output().get_editor_property("tagged_data")
                log(f"[ue] pcg test {k} output: {[(str(t.get_editor_property('pin')), t.get_editor_property('data')) for t in td][:8]}")
            except Exception as e:  # noqa: BLE001  (diagnosis only)
                log(f"[ue] pcg test {k} output: {e}")
            tile = [x for x in eas.get_all_level_actors() if x.get_actor_label() == f"Polder_{test}"]
            log(f"[ue] pcg test: tile actor {tile[:1]}, bounds {c.get_editor_property('last_generated_bounds')}")
            eas.destroy_actor(a)
        # the runtime volumes: the whole polder (the tile plan's bounds), the ring outside it has no polder material
        for k, g in graphs.items():
            a, c = volume(g, (0, 0, 0), (900000, 900000, 6000), f"PolderGras_{k}", True)
            log(f"[ue] pcg runtime volume {k}: grid {KINDS[k]['grid']}, radius {KINDS[k]['radius']} cm")
        wa = None
        for a in eas.get_all_level_actors():   # editor shots: the viewport camera generates too
            if isinstance(a, unreal.PCGWorldActor):
                a.set_editor_property("treat_editor_viewport_as_generation_source", True)
                wa = a
        log(f"[ue] pcg world actor: {wa}")
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        log("[ue] polder pcg saved")
        _REAL.quit_editor()

    def tick(dt):
        state["t"] += dt
        if not state["started"]:
            for _, _, c in tests:
                c.generate(True)
            state["started"] = True
            return
        busy = any(c.get_editor_property("generation_in_progress") for _, _, c in tests)
        if (not busy and state["t"] > 5) or state["t"] > 600:
            unreal.unregister_slate_post_tick_callback(handle)
            finish()

    handle = unreal.register_slate_post_tick_callback(tick)


_REAL = unreal.SystemLibrary


class _Once:
    """init_unreal.py quits right after a "script:" task returns, before a frame: skip that first quit (shoot_polder)."""
    def __getattr__(self, k):
        if k == "quit_editor":
            def skip():
                unreal.SystemLibrary = _REAL
            return skip
        return getattr(_REAL, k)


main()
unreal.SystemLibrary = _Once()
