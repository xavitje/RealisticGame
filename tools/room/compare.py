"""Niveau 4 comparison sheets (plain Python + Pillow). Reuses the niveau 2 sheet helpers.

Usage: python tools/room/compare.py
Reads renders/niveau4/ (shed + reference views), writes media/niveau4/:
  schuur_<state>_<cam>.png    full-size graded renders (the "photos")
  klein_bekeken.png           all renders at 480 px wide next to two real rooms (the "viewed small" test)
  dag_avond.png               the same three views by day and in the evening
  naast_referentie.png        our shed next to a real brick pump shed (CC0 HDRI, same camera and grading)
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "materials"))
from compare import grid, row  # noqa: E402  (niveau 2 helpers)

R = ROOT / "renders" / "niveau4"
M = ROOT / "media" / "niveau4"
CAMS = ("deur", "hoek", "bank")
STATES = ("dag", "avond")


def main():
    M.mkdir(parents=True, exist_ok=True)
    for st in STATES:
        for cam in CAMS:
            src = R / f"{st}_{cam}.png"
            if src.exists():
                shutil.copyfile(src, M / f"schuur_{st}_{cam}.png")
    small = [(R / f"{st}_{cam}.png", f"schuur {st} {cam}") for st in STATES for cam in CAMS]
    small += [(R / "ref" / "pump_house_60.png", "ECHT: pomphuis (CC0 HDRI)"),
              (R / "ref" / "pump_house_300.png", "ECHT: pomphuis, raam (CC0 HDRI)")]
    grid(small, M / "klein_bekeken.png", cols=4, w=480, h=270)
    grid([(R / f"{st}_{cam}.png", f"{st} - {cam}") for cam in CAMS for st in STATES], M / "dag_avond.png", cols=2,
         w=960, h=540)
    row([(R / "dag_deur.png", "render: schuur, dag", None),
         (R / "ref" / "pump_house_60.png", "echt: pomphuis (Poly Haven HDRI, CC0), zelfde camera en grading", None)],
        M / "naast_referentie.png", h=540)
    row([(R / "dag_hoek.png", "render: schuur, raam en deur", None),
         (R / "ref" / "pump_house_300.png", "echt: pomphuis, raam (CC0), zelfde camera en grading", None)],
        M / "naast_referentie_raam.png", h=540)
    v1 = ROOT / "renders" / "niveau4_v1"          # round 1 kept for a before/after (round 2: Rafi's fake-list)
    if v1.exists():
        for st, cam in (("dag", "deur"), ("avond", "deur"), ("dag", "hoek")):
            row([(v1 / f"{st}_{cam}.png", f"ronde 1: {st} {cam}", None), (R / f"{st}_{cam}.png", f"ronde 2: {st} {cam}", None)],
                M / f"v1_v2_{st}_{cam}.png", h=540)


if __name__ == "__main__":
    main()
