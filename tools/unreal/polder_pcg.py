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
import re
import os
import pathlib

import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXP = ROOT / "unreal" / "export" / "polder"
G = "/Game/PolderTegels"
PCG_DIR = f"{G}/PCG"
TAG = "lab_polder_pcg"
GROUND = "lab_polder_grond"        # the tile ground actors (Polder_<k>): the only thing the rays may hit
MAP = "/Game/Maps/Wereld"
COARSE = float(os.environ.get("LAB_PCG_COARSE", 16.67))   # cm between rays (06-12: one ray per blade, 36/m2)
N_CLUSTER = int(os.environ.get("LAB_PCG_CLUSTER", 1))   # >1: NxN copies per coarse ray (lost ~80% of the blades)
# kind: ground material slots, cull (start, end) cm, hi-gen grid, generation radius cm
KINDS = dict(
    berm=dict(slots=("P_berm", "P_maai"), cull=(8000, 14000), grid="GRID64", radius=16000.0, src="grass"),
    wei=dict(slots=("P_wei", "P_wei2", "P_ver", "PF_maistop"), cull=(800, 1800), grid="GRID8", radius=4500.0, src="grass_field",
             coarse=33.0),        # 07-12 grass v2: weeds and tufts on top of the blade sward, a quarter of the old density
    # grass v2 (07-12, Rafi: "echt nog lelijk"): gras_zode.py blade patches (0.6 m, Nanite) on a jittered 0.5 m grid hide
    # the ground near the camera; the ground material beyond the cull matches their colour
    gazon=dict(slots=(), cull=(2200, 3200), grid="GRID8", radius=3600.0, coarse=40.0, patch="gazon", margin=45.0,   # 12-12: patch radius ~33 cm + ~10 cm, see edge_margin
               city=("/Game/StadTegels/Materials/Instances/MI_Real_grass", "/Game/Stad2Tegels/Materials/Instances/MI_Real_grass",
                                         "/Game/Stad/Materials/Instances/MI_Zee_Z_zode")),   # 08-12: the sea dike is mown
    zode=dict(slots=("P_wei", "P_wei2", "P_ver", "PF_maistop", "P_berm", "P_maai"), cull=(3200, 3400), grid="GRID8",
              radius=3600.0, coarse=50.0, patch="weide", scale=(0.7, 1.4),
              ),
)
# 15-12 cooked run: every hitch (~0.7 s, every ~4 s on foot) was berm generating one 64 m cell = 384x384 rays in one
# frame. LAB_PCG_BERM=off drops the verge blades (zode's patches still cover P_berm/P_maai near the camera);
# LAB_PCG_BERM=GRID32:50 keeps them on a coarser raster (64x64 rays per 32 m cell, as zode).
_B = os.environ.get("LAB_PCG_BERM", "GRID16:50")      # 15-12: closest to the old verge on the shots (berm_*.jpg); 21-12: 16 m cells
if _B == "off":
    del KINDS["berm"]
elif _B:
    KINDS["berm"].update(grid=_B.split(":")[0], coarse=float(_B.split(":")[1]))
# 20-12 driving: each kind covers the whole world and shot all rays of a cell in one frame (4096-9409 rays: 38/59/85 ms),
# also in town where none of it grows. Now a ray every PROBE cm first and the fine rays only around its hits; 16 m cells
# for the kinds that only reach 36-45 m. 21-12 trace: still 178 of 188 slow frames were one fine raycast in a grassy
# cell (~10 us a ray, 1000-4096 rays): 8 m cells (berm 16 m) so one cell costs ~6-10 ms. LAB_PCG_GRAPHS=1 rebuilds just the graphs in place (no change to the map).
PROBE = 160.0
CITY_TILE = r"Stad2?_-?\d+_-?\d+"      # city tile ground actors: their lawns (MI_Real_grass) get the pasture blades too (Rafi 07-12)
FAMILIES = ("grass_medium_01", "grass_medium_02", "dandelion_01", "shrub_sorrel_01", "nettle_plant", "celandine_01")
YELLOW = ("dandelion_01", "celandine_01")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
log = unreal.log_warning


def recipe(kind):
    """{family: (share, smin, smax, {mesh: weight})} from the baked test tile's blades of this kind."""
    pts = json.loads((EXP / "tile_6_-17.json").read_text(encoding="utf-8"))[KINDS[kind]["src"]]
    fam = collections.defaultdict(lambda: ([], {}))
    for proto, v in pts.items():
        f = next(f for f in FAMILIES if f in proto)
        if kind == "wei" and f in YELLOW:     # grazed pasture: no flowers (Rafi 07-12: yellow dots up close)
            continue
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
    """The material instances of the kind's slots: MI_<slot> (06-12, full polder import: every slot its own instance;
    the import shares instances with equal parameters: P_berm renders MI_P_maai, P_wei2 MI_PF_maistop)."""
    paths = sorted(unreal.load_asset(p).get_path_name() for p in
                   [f"{G}/Materials/Instances/MI_{s}" for s in KINDS[kind]["slots"]] + list(KINDS[kind].get("city", ()))
                   if unreal.EditorAssetLibrary.does_asset_exist(p))
    assert paths, f"no ground material for {kind}"
    log(f"[ue] pcg {kind}: materials {paths}")
    return paths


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
    for k, v in dict(trace_complex=True, get_reference_to_render_material=True, ignore_pcg_hits=True,
                     actor_tag_filter=unreal.PCGWorldQueryFilter.INCLUDE, actor_tags_list=GROUND).items():  # past tree crowns
        q.set_editor_property(k, v)
    s.set_editor_property("world_query_params", q)
    return n


def keep_materials(g, prev, mats, rest=None):
    """Points whose ImpactRenderMaterial is one of mats: a chain of EQUAL filters, the hits merged.
    rest (a list): gets the (node, pin) of the points that hit something else."""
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
    if rest is not None:
        rest.append(prev)
    if len(hits) == 1:
        return hits[0], pins(hits[0], True)[0]
    mg, _ = node(g, unreal.PCGMergeSettings)
    for h in hits:
        edge(g, h, mg, pins(h, True)[0])
    return mg, None


def near_ground(g, fine, half, mats):
    """The fine ray origins within PROBE of a probe ray that hit one of mats (PROBE: wider strips are always found)."""
    grid, _ = node(g, unreal.PCGCreatePointsGridSettings, grid_extents=unreal.Vector(half + PROBE, half + PROBE, 0),
                   cell_size=unreal.Vector(PROBE, PROBE, 100), coordinate_space=unreal.PCGCoordinateSpace.LOCAL_COMPONENT,
                   cull_points_outside_volume=False, point_position=unreal.PCGPointPosition.CELL_CENTER)
    up, _ = node(g, unreal.PCGTransformPointsSettings, offset_min=unreal.Vector(0, 0, 4000), offset_max=unreal.Vector(0, 0, 4000))
    edge(g, grid, up)
    n, pin = keep_materials(g, (edge(g, up, raycast(g)), None), mats)
    box, _ = node(g, unreal.PCGBoundsModifierSettings, mode=unreal.PCGBoundsModifierMode.SET, affect_steepness=True, steepness=1.0,
                  bounds_min=unreal.Vector(-PROBE, -PROBE, -9000), bounds_max=unreal.Vector(PROBE, PROBE, 9000))
    # a hit leans with the slope: upright again, or its box misses the ray origins 40 m up (no grass on the verges)
    flat, _ = node(g, unreal.PCGTransformPointsSettings, absolute_rotation=True)
    edge(g, n, flat, pin)
    edge(g, flat, box)
    both, _ = node(g, unreal.PCGInnerIntersectionSettings)
    edge(g, fine, both)
    edge(g, box, both)
    pts, _ = node(g, unreal.PCGConvertToPointDataSettings)
    return edge(g, both, pts)


def build_graph(kind, mats):
    name = f"PG_Gras_{kind}"
    path = f"{PCG_DIR}/{name}"
    g = None
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        if os.environ.get("LAB_PCG_GRAPHS"):         # the volumes in the map keep pointing at this asset
            g = unreal.load_asset(path)
            for n in list(g.get_editor_property("nodes")):
                g.remove_node(n)
        else:
            unreal.EditorAssetLibrary.delete_asset(path)
    g = g or unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, PCG_DIR, unreal.PCGGraph, unreal.PCGGraphFactory())
    g.set_editor_property("use_hierarchical_generation", True)
    g.set_editor_property("hi_gen_grid_size", getattr(unreal.PCGHiGenGrid, KINDS[kind]["grid"]))
    half = int(KINDS[kind]["grid"][4:]) * 50.0
    coarse = KINDS[kind].get("coarse", COARSE)
    grid, _ = node(g, unreal.PCGCreatePointsGridSettings, grid_extents=unreal.Vector(half, half, 0),
                   cell_size=unreal.Vector(coarse, coarse, 100), coordinate_space=unreal.PCGCoordinateSpace.LOCAL_COMPONENT,
                   cull_points_outside_volume=True, point_position=unreal.PCGPointPosition.CELL_CENTER)
    j = coarse / 2 if N_CLUSTER <= 1 else 0.0        # one ray per blade: jitter the grid itself
    up, _ = node(g, unreal.PCGTransformPointsSettings, offset_min=unreal.Vector(-j, -j, 4000), offset_max=unreal.Vector(j, j, 4000))
    edge(g, grid, up)
    hit = edge(g, near_ground(g, up, half, mats), raycast(g))
    rest = []
    kept = keep_materials(g, (hit, None), mats, rest)
    if N_CLUSTER <= 1:                   # one ray per blade: no cluster copy
        blades = kept
    else:
        blades = cluster(g, kept, mats)
    if KINDS[kind].get("margin"):
        blades = edge_margin(g, blades, rest[0], KINDS[kind]["margin"])
    dn, _ = node(g, unreal.PCGDensityNoiseSettings)
    edge(g, blades[0], dn, blades[1])
    families(g, kind, dn)
    radii(g, kind)
    unreal.EditorAssetLibrary.save_loaded_asset(g)
    return g


def edge_margin(g, kept, rest, r):
    """12-12: no patch whose centre is within ~r cm of a ray that hit another material (kerb strips: the
    0.6 m lawn patches grew over the edge onto the road). The other hits become r-sized boxes subtracted from
    the kept points, which are shrunk to a dot so only their centre counts."""
    z = unreal.Vector
    dot, _ = node(g, unreal.PCGBoundsModifierSettings, mode=unreal.PCGBoundsModifierMode.SET,
                  bounds_min=z(-1, -1, -60), bounds_max=z(1, 1, 60))
    edge(g, kept[0], dot, kept[1])
    box, _ = node(g, unreal.PCGBoundsModifierSettings, mode=unreal.PCGBoundsModifierMode.SET,
                  bounds_min=z(-r, -r, -60), bounds_max=z(r, r, 60))
    edge(g, rest[0], box, rest[1])
    df, _ = node(g, unreal.PCGDifferenceSettings, mode=unreal.PCGDifferenceMode.DISCRETE,
                 density_function=unreal.PCGDifferenceDensityFunction.BINARY)
    edge(g, dot, df, None, "Source")
    edge(g, box, df, None, "Differences")
    return df, None


def cluster(g, kept, mats):
    """NxN jittered blades per kept coarse point, each with its own ray and material check."""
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
    return keep_materials(g, (fine, None), mats)


def families(g, kind, dn):
    lo = 0.0
    pk = KINDS[kind].get("patch")
    sc = KINDS[kind].get("scale", (0.9, 1.15))
    w = {0: 8, 1: 8, 2: 8, 3: 1, 4: 1, 5: 1} if pk == "gazon" else {0: 1, 1: 1, 2: 1}   # gazon 3-4 clover, 5 a weed
    rec = {pk: (1.0, *sc, {f"/Game/Gras/Meshes/SM_Gras_{pk}_{v}": n for v, n in w.items()})} if pk else recipe(kind)
    for f, (share, smin, smax, w) in sorted(rec.items()):
        hi = min(1.0, lo + share)
        df, _ = node(g, unreal.PCGDensityFilterSettings, lower_bound=lo, upper_bound=hi)
        edge(g, dn, df)
        lo = hi
        tr, _ = node(g, unreal.PCGTransformPointsSettings, uniform_scale=True, absolute_scale=True,
                     scale_min=unreal.Vector(smin, smin, smin), scale_max=unreal.Vector(smax, smax, smax),
                     absolute_rotation=True, rotation_min=unreal.Rotator(-7, -7, 0) if not pk else unreal.Rotator(-2, -2, 0),
                     rotation_max=unreal.Rotator(7, 7, 360) if not pk else unreal.Rotator(2, 2, 360))
        edge(g, df, tr)
        sp, ss = node(g, unreal.PCGStaticMeshSpawnerSettings)
        sel = ss.get_editor_property("mesh_selector_parameters")
        entries = []
        for proto, weight in sorted(w.items()):
            sm = unreal.load_asset(proto if proto.startswith("/") else f"{G}/Meshes/SM_{proto}")
            assert sm, proto
            d = unreal.PCGSoftISMComponentDescriptor()
            for k, v in dict(static_mesh=sm, instance_start_cull_distance=KINDS[kind]["cull"][0],
                             instance_end_cull_distance=KINDS[kind]["cull"][1], cast_shadow=True).items():
                d.set_editor_property(k, v)
            if pk and not entries:
                log(f"[ue] pcg descriptor fields: {sorted(d.to_dict())}")
            e = unreal.PCGMeshSelectorWeightedEntry()
            e.set_editor_property("descriptor", d)
            e.set_editor_property("weight", max(1, weight))
            entries.append(e)
        sel.set_editor_property("mesh_entries", entries)
        edge(g, tr, sp)
        log(f"[ue] pcg {kind} {f}: share {share:.3f}, scale {smin:.2f}-{smax:.2f}, {len(entries)} meshes")


def radii(g, kind):
    rad = g.get_editor_property("generation_radii")
    key = f"radius{int(KINDS[kind]['grid'][4:]) * 100}"
    pq = rad.get_editor_property(key)
    pq.set_editor_property("default", KINDS[kind]["radius"])     # PerQualityLevelFloat: the same on every quality
    rad.set_editor_property(key, pq)
    g.set_editor_property("generation_radii", rad)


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
    if os.environ.get("LAB_PCG_GRAPHS"):
        for k in KINDS:
            g = build_graph(k, ground_materials(k))
            log(f"[ue] pcg graph {k}: {len(g.get_editor_property('nodes'))} nodes, grid {KINDS[k]['grid']}, saved")
        unreal.SystemLibrary.quit_editor()
        return
    assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP), MAP
    wpl = unreal.WorldPartitionBlueprintLibrary
    wpl.load_actors([d.guid for d in wpl.get_actor_descs()])      # only loaded actors are found and hit by rays
    n = 0
    for a in eas.get_all_level_actors():
        if TAG in [str(t) for t in a.tags]:
            eas.destroy_actor(a)
        elif (re.fullmatch(r"Polder_-?\d+_-?\d+(x\d+)?", a.get_actor_label()) or re.fullmatch(CITY_TILE, a.get_actor_label())
                 or a.get_actor_label() == "Zee")                 and GROUND not in [str(t) for t in a.tags]:
            a.modify()                                   # else the WP actor package is not saved
            a.tags = list(a.tags) + [GROUND]           # tiles placed before wereld_polder.py tagged them
            n += 1
    log(f"[ue] pcg: {n} tile actors tagged {GROUND}")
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
