"""Niveau 1 side-by-side images (plain Python + Pillow).

Usage: python tools/props/compare.py
Writes media/niveau1/referentie_vs_render.png and media/niveau1/voor_na_<cam>.png from renders/niveau1/.
"""
import pathlib

from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[2]
R = ROOT / "renders" / "niveau1"
M = ROOT / "media" / "niveau1"
REF = ROOT / "refs" / "Wooden_crates_for_supermarkets.jpg"
SUN, OVC = "kloofendal_48d_partly_cloudy_puresky", "kloofendal_overcast_puresky"
H = 720


def side_by_side(items, out):
    ims = []
    for path, label in items:
        im = Image.open(path).convert("RGB")
        ims.append((im.resize((round(im.width * H / im.height), H), Image.LANCZOS), label))
    sheet = Image.new("RGB", (sum(i.width for i, _ in ims), H + 28), (20, 20, 20))
    d, x = ImageDraw.Draw(sheet), 0
    for im, label in ims:
        sheet.paste(im, (x, 28))
        d.text((x + 8, 8), label, fill=(230, 230, 230))
        x += im.width
    sheet.save(out)
    print("ok", out.relative_to(ROOT))


def main():
    M.mkdir(parents=True, exist_ok=True)
    side_by_side([(REF, "REFERENTIE: echte kratten (CC0, Wikimedia Commons)"),
                  (R / "crate" / OVC / f"{OVC}_crateeye.png", "RENDER: bewolkt, 50 mm")], M / "referentie_vs_render.png")
    for cam in ("crate34", "crateeye"):
        side_by_side([(R / "plain" / SUN / f"{SUN}_{cam}.png", "VOOR: scherpe blokken, egale kleur"),
                      (R / "crate" / SUN / f"{SUN}_{cam}.png", "NA: PBR-hout, ronde randen, onregelmatig, spijkers")],
                     M / f"voor_na_{cam}.png")
    # verbeterronde: v1 (first version, kept in renders/niveau1/crate_v1) vs the current crate
    v1 = R / "crate_v1" / SUN
    if v1.exists():
        for cam in ("corner", "crate34"):
            side_by_side([(v1 / f"{SUN}_{cam}.png", "V1: gladde bevels, 2k, rechte uiteinden"),
                          (R / "crate" / SUN / f"{SUN}_{cam}.png",
                           "V2: jaarringen, afgebrokkelde randen, 4k, scheve uiteinden")],
                         M / f"v1_v2_{cam}.png")


if __name__ == "__main__":
    main()
