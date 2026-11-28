"""Niveau 8: Dutch-style yellow number plate with an invented number (assets/life/cars/kenteken.png), and the car check
sheets renders/niveau8/cars/<car>.jpg from the four views prep_cars.py rendered (Blender's Python has no PIL)."""
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
p = ROOT / "assets" / "life" / "cars" / "kenteken.png"
p.parent.mkdir(parents=True, exist_ok=True)
im = Image.new("RGB", (520, 110), (247, 197, 0))
d = ImageDraw.Draw(im)
d.rectangle([0, 0, 44, 110], fill=(0, 51, 153))
d.text((70, 12), "ZX-847-Q", fill=(10, 10, 10), font=ImageFont.truetype("arialbd.ttf", 78))
d.rectangle([0, 0, 519, 109], outline=(10, 10, 10), width=4)
im.save(p)
for car in sys.argv[1:]:
    tiles = [Image.open(ROOT / "renders" / "niveau8" / "cars" / f"{car}_{v}.png").convert("RGB").resize((450, 300))
             for v in ("voor", "achter", "links", "schuin")]
    sheet = Image.new("RGB", (900, 600))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 2) * 450, (i // 2) * 300))
    sheet.save(ROOT / "renders" / "niveau8" / "cars" / f"{car}.jpg", quality=75)
