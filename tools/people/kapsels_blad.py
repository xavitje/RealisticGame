"""Contact sheets of the photos of kapsels_foto.py, Dutch names from LabShop.cpp under each look: renders/kapper/kapsels.jpg and kleuren.jpg.
  python tools/people/kapsels_blad.py <folder with the kapper_*.png photos> [kapsels kleuren proef controle]"""
import pathlib
import re
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC, OUT, W, BAR = pathlib.Path(sys.argv[1]), ROOT / "renders/kapper", 560, 64
SHOP = (ROOT / "unreal/RealismLab/Source/RealismLab/LabShop.cpp").read_text(encoding="utf-8")
FONT = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 34)


def names(what):
    return re.findall(r'\{TEXT\("(\w+)"\), TEXT\("[^"]*"\), TEXT\("([^"]*)"\)', SHOP.split(what + "[]")[1].split("};")[0])


def sheet(out, looks):
    if sys.argv[2:] and out.split(".")[0] not in sys.argv[2:]:
        return
    rows = (len(looks) + 1) // 2
    im = Image.new("RGB", (4 * W + 20, rows * (W + BAR)), "white")
    d = ImageDraw.Draw(im)
    for n, (stem, name) in enumerate(looks):
        x, y = (n % 2) * (2 * W + 20), n // 2 * (W + BAR)
        for i, view in enumerate(("voor", "achter")):
            im.paste(Image.open(SRC / f"kapper_{stem}_{view}.png").convert("RGB").resize((W, W), Image.LANCZOS), (x + i * W, y))
        d.text((x + W, y + W + BAR // 2 - 4), name, "black", FONT, anchor="mm")
    OUT.mkdir(parents=True, exist_ok=True)
    im.save(OUT / out, quality=88)


sheet("kapsels.jpg", [(f"Pieter_Heist_{k}_eigen", n) for k, n in names("CutList")])
sheet("kleuren.jpg", [(f"Pieter_Heist_eigen_{k}", n) for k, n in names("ColourList")])
sheet("proef.jpg", [("Pieter_Missie_lok_eigen", "Pieter, missiekleding: lok opzij"), ("Pieter_Undercover_lok_eigen", "Pieter, undercover: lok opzij"),
                    ("Anne_Heist_eigen_eigen", "Anne: eigen haar"), ("Anne_Heist_bob_eigen", "Anne: korte bob"), ("Anne_Heist_vlechten_eigen", "Anne: opgestoken vlechten")])
CUT = dict(names("CutList"))
sheet("controle.jpg", [("Pieter_Heist_eigen_rood", "Pieter: rood, eigen haar"), ("Pieter_Heist_laagjes_rood", "Pieter: rood, halflang in laagjes"),
                       ("Pieter_Missie_buzzcut_eigen", "Pieter, missiekleding: kort haar onder de helm")]
      + [(f"Anne_Heist_{k}_eigen", f"Anne: {CUT[k].lower()}") for k in ("kaal", "buzzcut", "krullen_fade", "lok", "laagjes", "kroes", "staart")])
