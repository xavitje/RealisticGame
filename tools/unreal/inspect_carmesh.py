"""M2: which car meshes have stray stretched geometry: compare the mesh bounds with the size from tools/life/prep_cars.py."""
import json
import pathlib
import unreal

ROOT = pathlib.Path(__file__).resolve().parents[2]
for car in ("audi_q8", "busje", "kever", "volvo_s90", "vwbus"):
    size = json.loads((ROOT / "assets" / "life" / "cars" / car / "car.json").read_text())["size"]
    for part in ("full", "body"):
        sm = unreal.load_asset(f"/Game/Life/CarsLean/{car}/SM_{car}_{part}")
        if not sm:
            continue
        e = sm.get_bounding_box()
        d = [(e.max.x - e.min.x) / 100, (e.max.y - e.min.y) / 100, (e.max.z - e.min.z) / 100]
        bad = any(abs(a - b) > 0.08 for a, b in zip(d, size))
        unreal.log_warning(f"[carmesh] {car} {part}: {[round(x, 2) for x in d]} vs {size} {'STRETCHED' if bad else 'ok'}")
