"""Niveau 7 v2: the district's HLOD layers as 'Instancing' instead of 'Merged'. A merged HLOD bakes every material into
one texture atlas; with our metre-based UVs that baked into a patchwork of random colour blocks (seen 28-11). An
instancing HLOD draws the real Nanite tile meshes with their own materials, which Nanite already makes cheap far away.
Run headless before the HLOD builder."""
import unreal

eal = unreal.EditorAssetLibrary
for path in eal.list_assets("/Game/Maps", recursive=False):
    a = unreal.load_asset(path)
    if isinstance(a, unreal.HLODLayer):
        before = a.get_editor_property("layer_type")
        a.set_editor_property("layer_type", unreal.HLODLayerType.INSTANCING)
        eal.save_loaded_asset(a)
        unreal.log_warning(f"[ue] HLOD layer {path}: {before} -> INSTANCING")
