"""28-12, after iep_blad.py: the engine's reduction (tree_lods.py) deletes loose leaf cards, so with real, see-through leaves the street elms were bare from
~100 m. LOD 1-3 of the two street elms: every 2nd / 4th / 8th card of LOD 0, each sqrt(2) / 2 / sqrt(8) times as large about its own centre (the same leaf
area); trunk and branches keep the reduced LODs. Run it again after tree_lods.py.   LAB_KAART=0 LAB_KETEN=iep_lods (wereld_keten.py, GeometryScripting)"""
import collections
import random

import unreal

A, Q, E, S = unreal.GeometryScript_AssetUtils, unreal.GeometryScript_MeshQueries, unreal.GeometryScript_MeshEdits, unreal.GeometryScript_MeshSelection
TRI, LOD = unreal.GeometryScriptMeshSelectionType.TRIANGLES, unreal.GeometryScriptLODType
ses = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def pick(r, kind):
    return next(v for v in (r if isinstance(r, tuple) else (r,)) if isinstance(v, kind))


def read(sm, kind, i):
    dm = unreal.DynamicMesh()
    A.copy_mesh_from_static_mesh_v2(sm, dm, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD(lod_type=kind, lod_index=i), False)
    return dm


def of_slot(dm, m):
    return pick(S.convert_mesh_selection_to_index_array(dm, pick(S.select_mesh_elements_by_material_id(dm, m, TRI), unreal.GeometryScriptMeshSelection)), unreal.Array)


def drop(dm, tris):
    if tris:
        E.delete_selected_triangles_from_mesh(dm, pick(S.convert_index_array_to_mesh_selection(dm, tris, TRI), unreal.GeometryScriptMeshSelection))


def cards(dm, tris):
    """The loose cards: [(triangles, vertices)], in a fixed random order (so each LOD keeps a part of the one before it)."""
    top = {}

    def root(i):
        while top.setdefault(i, i) != i:
            top[i] = i = top[top[i]]
        return i
    V, at = {}, {}
    for t in tris:
        v = pick(Q.get_triangle_indices(dm, t), unreal.IntVector)
        V[t] = (v.x, v.y, v.z)
        top[root(v.x)] = root(v.y)
        top[root(v.y)] = root(v.z)
        for i in V[t]:                          # the two halves of a card have vertices of their own at the same place
            p = pick(Q.get_vertex_position(dm, i), unreal.Vector)
            top[root(i)] = root(at.setdefault((round(p.x, 2), round(p.y, 2), round(p.z, 2)), i))
    out = collections.defaultdict(lambda: ([], set()))
    for t, v in V.items():
        c = out[root(v[0])]
        c[0].append(t)
        c[1].update(v)
    out = sorted(out.values(), key=lambda c: c[0][0])
    random.Random(28).shuffle(out)
    return out


for scan in ("straat_iep_1", "straat_iep_3"):
    sm = unreal.load_asset(f"/Game/PolderTegels/Meshes/SM_tile_proto_{scan}")
    leaf = next(i for i, m in enumerate(sm.static_materials) if "foliage" in str(m.material_slot_name))
    n, before = sm.get_num_lods(), [sm.get_num_triangles(i) for i in range(sm.get_num_lods())]
    assert n == 4, (scan, n)
    todo = []
    for lod in (1, 2, 3):                        # everything is read before anything is written
        dm = read(sm, LOD.SOURCE_MODEL, 0)
        leaves = list(of_slot(dm, leaf))
        C = cards(dm, leaves)
        if lod == 1:
            unreal.log_warning(f"[ue] {scan}: triangles per card {collections.Counter(len(c[0]) for c in C).most_common(6)}")
        assert max(len(c[0]) for c in C) <= 40, f"{scan}: no loose cards, largest part {max(len(c[0]) for c in C)} triangles"
        keep, k = C[:len(C) >> lod], 2 ** (lod / 2)
        for tris, verts in keep:
            P = {v: pick(Q.get_vertex_position(dm, v), unreal.Vector) for v in verts}
            mid = sum(P.values(), unreal.Vector()) / len(P)
            for v, p in P.items():
                E.set_vertex_position(dm, v, mid + (p - mid) * k, True)
        kept = {t for c in keep for t in c[0]}
        drop(dm, [t for t in leaves if t not in kept] + [t for i in range(len(sm.static_materials)) if i != leaf for t in of_slot(dm, i)])
        bark = read(sm, LOD.RENDER_DATA, lod)
        drop(bark, list(of_slot(bark, leaf)))
        nl, nb = Q.get_triangle_count(dm) if hasattr(Q, "get_triangle_count") else dm.get_triangle_count(), bark.get_triangle_count()
        E.append_mesh(dm, bark, unreal.Transform())
        assert dm.get_triangle_count() == nl + nb and nl == len(kept) and nb > 0, (scan, lod, nl, nb, len(kept))
        todo.append((lod, dm, nl, nb, len(C)))
    for lod, dm, nl, nb, nc in todo:
        rs = ses.get_lod_reduction_settings(sm, lod)
        rs.set_editor_property("percent_triangles", 1.0)      # or the engine reduces LOD 0 again and ignores this mesh
        rs.set_editor_property("percent_vertices", 1.0)
        ses.set_lod_reduction_settings(sm, lod, rs)
        o = unreal.GeometryScriptCopyMeshToAssetOptions()
        o.set_editor_property("enable_recompute_tangents", True)
        o.set_editor_property("emit_transaction", False)
        A.copy_mesh_to_static_mesh(dm, sm, o, unreal.GeometryScriptMeshWriteLOD(lod_index=lod))
        assert sm.get_num_triangles(lod) == nl + nb, f"{scan} LOD {lod}: {sm.get_num_triangles(lod)} triangles, wanted {nl + nb}"
        assert [ses.get_lod_material_slot(sm, lod, j) for j in range(sm.get_num_sections(lod))] in ([0, 1], [1, 0]), (scan, lod)
        unreal.log_warning(f"[ue] {scan} LOD {lod}: {nl} leaf + {nb} bark triangles, {nc >> lod} of {nc} cards")
    unreal.log_warning(f"[ue] {scan}: triangles {before} -> {[sm.get_num_triangles(i) for i in range(4)]}, screen {[round(x, 2) for x in ses.get_lod_screen_sizes(sm)]}")
    unreal.EditorAssetLibrary.save_loaded_asset(sm, False)
