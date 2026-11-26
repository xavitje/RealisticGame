"""Niveau 3 comparison sheets (plain Python + Pillow). Reuses the niveau 2 sheet helpers.

Usage: python tools/aging/compare.py [--fetch]
--fetch only downloads the CC0 reference photos in REF_TITLES (fetch_assets refuses anything not CC0).
Reads renders/niveau3/ and refs/, writes media/niveau3/.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "materials"))
sys.path.insert(0, str(ROOT / "tools"))
from compare import grid, row  # noqa: E402  (niveau 2 helpers)

R = ROOT / "renders" / "niveau3"
M = ROOT / "media" / "niveau3"
REFS = ROOT / "refs"
SUN, OVC = "kloofendal_48d_partly_cloudy_puresky", "kloofendal_overcast_puresky"
STATES = ("nieuw", "gebruikt", "oud")
REF_TITLES = {
    "krat_nieuw": "File:Wooden crates for supermarkets.jpg",
    "krat_oud": "File:20171016Nagel1.jpg",
    "muur_oud": "File:A moss covered bricks on basement.jpg",
    "asfalt_nieuw": "File:Asfalt 1.JPG",
    "asfalt_oud": "File:Bryo-Saginetum in een scheur van een weg.jpg",
}
REF = {k: REFS / (pathlib.Path(t.split(":", 1)[1]).stem.replace(" ", "_") + ".jpg") for k, t in REF_TITLES.items()}


def crate(state, hdri, cam):
    return R / f"krat_{state}" / hdri / f"{hdri}_{cam}.png"


def plane(name, state, cam, hdri=OVC):
    return R / "vlakken" / hdri / f"{name}_{state}_{cam}.png"


def main():
    M.mkdir(parents=True, exist_ok=True)
    grid([(crate(s, OVC, c), f"{s} - {c} (bewolkt)") for c in ("crate34", "crateeye", "corner") for s in STATES],
         M / "krat_drie_staten.png", cols=3)
    grid([(crate(s, SUN, "crate34"), f"{s} - zon") for s in STATES], M / "krat_drie_staten_zon.png", cols=3)
    row([(REF["krat_nieuw"], "REFERENTIE: nieuwe kratten (CC0)", None),
         (crate("nieuw", OVC, "crateeye"), "RENDER: nieuw, bewolkt", None)], M / "krat_nieuw_referentie.png")
    row([(REF["krat_oud"], "REFERENTIE: verweerd hout, roestige spijkers (CC0)", None),
         (crate("oud", OVC, "corner"), "RENDER: oud, macro 100 mm", None),
         (crate("oud", SUN, "crate34"), "RENDER: oud, zon", None)], M / "krat_oud_referentie.png")
    grid([(plane("muur", s, c), f"muur {s} - {c}") for c in ("voet", "heel", "dichtbij") for s in STATES],
         M / "muur_drie_staten.png", cols=3)
    row([(REF["muur_oud"], "REFERENTIE: algen/mos aan de voet (CC0)", None),
         (plane("muur", "oud", "voet"), "RENDER: muur oud, voet", None)], M / "muur_oud_referentie.png")
    grid([(plane("asfalt", s, c), f"asfalt {s} - {c}") for c in ("dichtbij", "veraf") for s in STATES],
         M / "asfalt_drie_staten.png", cols=3)
    row([(REF["asfalt_nieuw"], "REFERENTIE: nieuw asfalt (CC0)", None),
         (plane("asfalt", "nieuw", "veraf"), "RENDER: nieuw, 10 m", None)], M / "asfalt_nieuw_referentie.png")
    row([(REF["asfalt_oud"], "REFERENTIE: mos in een scheur (CC0)", None),
         (plane("asfalt", "oud", "dichtbij"), "RENDER: oud, dichtbij", None)], M / "asfalt_oud_referentie.png")


def fetch():
    import fetch_assets
    import time
    for t in REF_TITLES.values():
        if not (REFS / (pathlib.Path(t.split(":", 1)[1]).stem.replace(" ", "_") + ".jpg")).exists():
            fetch_assets.fetch_ref(t)
            time.sleep(5)   # Wikimedia rate-limits fast scripted requests (HTTP 429)


if __name__ == "__main__":
    fetch() if "--fetch" in sys.argv else main()
