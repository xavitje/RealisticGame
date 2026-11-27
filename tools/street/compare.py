"""Niveau 6 comparison sheets (plain Python + Pillow): our Reguliersgracht next to CC0 photos of the real one.

Usage: python tools/street/compare.py [--fetch]
--fetch downloads the CC0 reference photos (fetch_assets refuses anything not CC0).
Reads renders/niveau6/, writes media/niveau6/.
"""
import pathlib
import shutil
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "materials"))
sys.path.insert(0, str(ROOT / "tools"))
from compare import grid, row  # noqa: E402  (niveau 2 helpers)

R = ROOT / "renders" / "niveau6"
M = ROOT / "media" / "niveau6"
REF_TITLES = {
    "brug": "File:Canal view in Amsterdam downtown with old brick bridge over the water of Reguliersgracht; free photo by "
            "Fons Heijnsbroek, january 2022.jpg",
    "kade": "File:Amsterdam, old city; picture of crossing of canals Prinsengracht and Reguliersgracht - free photo Fons "
            "Heijnsbroek, 2022-01.jpg",
    "keizersgracht": "File:Amsterdam free canal photo with brick old bridge, location Reguliersgracht 01-2022, Fons "
                     "Heijnbroek.jpg",
    "detail": "File:Amsterdam free canal photo with brick old bridge, location Reguliersgracht 01-2022, Fons "
              "Heijnbroek.jpg",
    "brugzicht": "File:Amsterdam free canal photo with brick old bridge, location Reguliersgracht 01-2022, Fons "
                 "Heijnbroek.jpg",
}
REF = {k: ROOT / "refs" / (pathlib.Path(t.split(":", 1)[1]).stem.replace(" ", "_") + ".jpg") for k, t in REF_TITLES.items()}


def main():
    if "--fetch" in sys.argv:
        import fetch_assets
        for t in REF_TITLES.values():
            fetch_assets.fetch_ref(t)
            time.sleep(3)   # Wikimedia rate limit (lesson 19)
        return
    M.mkdir(parents=True, exist_ok=True)
    for cam in REF:
        if (R / f"{cam}.png").exists():
            shutil.copyfile(R / f"{cam}.png", M / f"{cam}.png")
            row([(R / f"{cam}.png", f"render: Reguliersgracht, {cam}", None),
                 (REF[cam], "echt: Reguliersgracht (CC0, Fons Heijnsbroek, jan. 2022)", None)],
                M / f"{cam}_naast_foto.png", h=540)
    for cam in REF:                    # Blender (path tracing, offline) | Unreal 5.8 (Lumen, real time) | the real canal
        if (R / "ue" / f"ue_{cam}.png").exists():
            row([(R / f"{cam}.png", f"Blender/Cycles: {cam}", None), (R / "ue" / f"ue_{cam}.png", f"Unreal 5.8 realtime: {cam}", None),
                 (REF[cam], "echt (CC0, Fons Heijnsbroek)", None)], M / f"blender_unreal_echt_{cam}.png", h=400)
    for cam in REF:                    # summer | winter (same grey January day as the photos) | the real canal
        if (R / f"winter_{cam}.png").exists():
            row([(R / f"{cam}.png", f"zomer: {cam}", None), (R / f"winter_{cam}.png", f"winter: {cam}", None),
                 (REF[cam], "echt, januari 2022 (CC0, Fons Heijnsbroek)", None)], M / f"zomer_winter_echt_{cam}.png", h=400)
    if (R / "winter_brug.png").exists():
        grid([(R / f"winter_{c}.png", f"winter {c}") for c in REF] + [(REF[c], f"echt ({c})") for c in REF],
             M / "klein_bekeken_winter.png", cols=len(REF), w=480, h=270)
    grid([(R / f"{c}.png", c) for c in REF] + [(REF[c], f"echt ({c})") for c in REF], M / "klein_bekeken.png",
         cols=len(REF), w=480, h=270)


if __name__ == "__main__":
    main()
