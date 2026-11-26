# tools/

Alle scripts van het lab. Niets met de hand: elke asset, scène en render komt uit een script hier.

- `fetch_assets.py` – downloadt CC0-HDRI's van Poly Haven naar `assets/hdri/` (idempotent).
- `lookdev/build_lookdev_scene.py` – bouwt de lookdev-testscène in Blender en rendert alle camera's.
  Kalibreert per HDRI belichting en witbalans op patch 22 (`assets/hdri/<hdri>.calib.json`).
- `unreal/` – Unreal Python editor-scripts (vanaf niveau 4).
- `lookdev/postprocess.py` – contactsheet + belichtingsmeting (grijze bal, patch 22).
