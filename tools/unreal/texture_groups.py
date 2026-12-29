"""Stap 18 (14-12): which texture LOD groups hold the 4K maps (city tiles vs characters), and how many 4K textures
there are per folder; read-only, writes Saved/texture_groups.json."""
import collections, json
import unreal

ar = unreal.AssetRegistryHelpers.get_asset_registry()
out = collections.defaultdict(lambda: collections.Counter())
big = collections.Counter()
for a in ar.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Engine", "Texture2D"), False):
    path = str(a.package_name)
    if not path.startswith("/Game/"):
        continue
    t = a.get_asset()
    if not t:
        continue
    w = t.blueprint_get_size_x()
    top = "/".join(path.split("/")[:3])
    g = str(t.get_editor_property("lod_group")).split(".")[-1]
    out[top][g] += 1
    if w >= 4096:
        big[(top, g)] += 1
res = {"groups": {k: dict(v) for k, v in out.items()}, "4k": {f"{k[0]} {k[1]}": n for k, n in big.items()}}
open(unreal.Paths.project_saved_dir() + "texture_groups.json", "w").write(json.dumps(res, indent=1))
unreal.log_warning(f"[ue] texture groups: {len(big)} folder/group pairs with 4K")
