"""Re-export single polder tree protos (tile_proto_<scan>.fbx/.json for Unreal) without rebuilding the polder, e.g.
after a scan fix in polder2 (stadsaudit 09-12: linde_1 without its stilt roots).
  blender -b --factory-startup -P tools/city/proto_reexport.py -- linde_1 [more scans]
Then: LAB_TILES=polder LAB_KEYS=proto_linde_1 run build_district.py headless (-> /Game/PolderTegels).
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import polder2  # noqa: E402
import polder_export  # noqa: E402

for scan in sys.argv[sys.argv.index("--") + 1:]:
    polder2.scan_lib(scan.rsplit("_", 1)[0])          # imports every scan of the kind (roots dropped per polder2.ROOTS)
    polder_export.export_proto(f"S_{scan}")
    print(f"[proto] {scan} -> {polder_export.OUT / f'tile_proto_{scan}.fbx'}", flush=True)
