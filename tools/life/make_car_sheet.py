"""The pictures of the list of cars (K, ALabHUD::DrawCars): assets/props/map/auto_lijst.png, 5 x 5 cells of 400 x 240 in the order of the
car table (Specs, LabCar.cpp), cut from the approved photos in the game: autos/nieuw_alle_voor.jpg and drissi/ue/unreal_dag.jpg.
  python tools/life/make_car_sheet.py <folder with autos/ and drissi/>
Then: LAB_MAP_NAME=auto_lijst import_map.py (-> /Game/Lab/Map/T_AutoLijst)."""
import pathlib
import re
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = pathlib.Path(sys.argv[1])
CITY = ["sedan", "suv", "gezinsauto", "gezinsbus", "sedan_groot", "pickup", "sportauto", "politie", "taxi", "bezorgbus", "stadsbus", "trekker", "vuilniswagen"]
WORKS = ["dw_" + n for n in ("x1", "x1r", "ottocento", "orizzonte", "ala", "anima", "terra", "ritmo", "rossa")]
CW, CH = 400, 240

cells = {}
a = Image.open(SRC / "autos" / "nieuw_alle_voor.jpg").convert("RGB")
for i, n in enumerate(CITY):
    c = a.crop((i % 3 * 800, i // 3 * 500, i % 3 * 800 + 800, i // 3 * 500 + 500))
    label = {"vuilniswagen": 270, "trekker": 250, "sedan_groot": 240}.get(n, 215)          # the name in the corner of the photo: gravel from just above over it
    c.paste(c.crop((0, 385, label, 435)).transpose(Image.FLIP_TOP_BOTTOM), (0, 443))
    cells[n] = c.crop((60, 40, 800, 484))
d = Image.open(SRC / "drissi" / "ue" / "unreal_dag.jpg").convert("RGB")
for i, n in enumerate(WORKS):
    x, y = i % 3 * 1000, i // 3 * 625
    cells[n] = d.crop((x + 50, y + 70, x + 950, y + 610))

table = (ROOT / "unreal/RealismLab/Source/RealismLab/LabCar.cpp").read_text(encoding="utf-8").split("Specs[] = {")[1].split("\n\t};")[0]
order = re.findall(r'\{TEXT\("(\w+)"\)', table)
assert sorted(order) == sorted(cells) and len(order) <= 25, set(order) ^ set(cells)
sheet = Image.new("RGB", (5 * CW, 5 * CH))
for i, n in enumerate(order):
    sheet.paste(cells[n].resize((CW, CH), Image.LANCZOS), (i % 5 * CW, i // 5 * CH))
out = ROOT / "assets" / "props" / "map" / "auto_lijst.png"
sheet.save(out)
print(out, len(order), "cars")
