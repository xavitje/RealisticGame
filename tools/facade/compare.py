"""Niveau 5 comparison sheets (plain Python + Pillow). Reuses the niveau 2 sheet helpers.

Usage: python tools/facade/compare.py [--fetch]
--fetch downloads the CC0 reference photos (fetch_assets refuses anything not CC0).
Reads renders/niveau5/, writes media/niveau5/.
"""
import pathlib
import shutil
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "materials"))
sys.path.insert(0, str(ROOT / "tools"))
from compare import row  # noqa: E402  (niveau 2 helpers)

R = ROOT / "renders" / "niveau5"
M = ROOT / "media" / "niveau5"
REFS = ROOT / "refs"
REF_TITLES = {
    "gracht": "File:Amsterdam Canal Houses (Unsplash).jpg",
    "herengracht": "File:Herengracht 234.JPG",
    "binnenkant": "File:Sunlight and shadows on the old brick house facades at the street Binnenkant, with city trees "
                  "along the canal border to the right; free photo Amsterdam canals, Fons Heijnsbroek Summer 2022.tif",
}
REF = {k: REFS / (pathlib.Path(t.split(":", 1)[1]).stem.replace(" ", "_") + ".jpg") for k, t in REF_TITLES.items()}


def main():
    if "--fetch" in sys.argv:
        import fetch_assets
        for t in REF_TITLES.values():
            fetch_assets.fetch_ref(t)
            time.sleep(3)   # Wikimedia rate limit (lesson 19)
        return
    M.mkdir(parents=True, exist_ok=True)
    for name in ("gevels", "straat", "detail", "kade", "raam", "lod_dichtbij", "lod_veraf"):
        if (R / f"{name}.png").exists():
            shutil.copyfile(R / f"{name}.png", M / f"{name}.png")
    row([(R / "kade.png", "render: over de kade", None),
         (REF["binnenkant"], "echt: Binnenkant (CC0, Fons Heijnsbroek)", None)], M / "kade_naast_foto.png", h=540)
    v1 = ROOT / "renders" / "niveau5_v3"          # previous round kept for a before/after (round 4: bark, water, render time)
    if v1.exists():
        for name in ("straat", "detail", "kade", "raam"):
            row([(v1 / f"{name}.png", f"ronde 3: {name}", None), (R / f"{name}.png", f"ronde 4: {name}", None)],
                M / f"v3_v4_{name}.png", h=540)
    row([(R / "straat.png", "render: tien gevels aan de gracht (plus LOD2-buren)", None),
         (REF["gracht"], "echt: Amsterdamse grachtenpanden (CC0)", None)], M / "straat_naast_foto.png", h=540)
    row([(R / "detail.png", "render: op de kade", None), (REF["herengracht"], "echt: Herengracht 234 (CC0)", None),
         (REF["binnenkant"], "echt: Binnenkant (CC0, Fons Heijnsbroek)", None)], M / "detail_naast_foto.png", h=540)
    row([(R / "lod_dichtbij.png", "LOD 0 / 1 / 2 van dichtbij", None),
         (R / "lod_veraf.png", "LOD 0 / 1 / 2 van 70 m", None)], M / "lod.png", h=540)


if __name__ == "__main__":
    main()
