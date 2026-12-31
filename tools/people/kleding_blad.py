"""Sheets of the clothes shop's photos (kleding_foto.py).
  python tools/people/kleding_blad.py PHOTOS OUT.jpg COLUMNS KEY:POSE [KEY:POSE ...]     each pair: front and back"""
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

NAMES = {"Leer": "Bruine jas en laarzen", "Zomer": "Zomerkleding", "Groen": "Groen T-shirt", "Sport": "Geel sportjack", "Ruit": "Geruit overhemd en jeans",
         "Werk": "Opgerolde mouwen, werkbroek", "Tshirt": "Zwart T-shirt en jeans", "Training": "Trainingsbroek", "Oranje": "Oranje werkshirt",
         "Donker": "Donker overhemd, zwarte jeans"}
photos, out, cols = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
items = [a.split(":") for a in sys.argv[4:]]
W, H, T = 330, 640, 40
font = ImageFont.truetype("arial.ttf", 22)
sheet = Image.new("RGB", (cols * (2 * W + 16), -(-len(items) // cols) * (H + T)), "white")
d = ImageDraw.Draw(sheet)
for n, (key, pose) in enumerate(items):
    x, y = n % cols * (2 * W + 16), n // cols * (H + T)
    for j, view in enumerate(("voor", "achter")):
        im = Image.open(photos / f"kleding_{key}_{pose}_{view}.png").convert("RGB")
        s = H / im.height
        im = im.resize((round(im.width * s), H), Image.LANCZOS)
        left = (im.width - W) // 2
        sheet.paste(im.crop((left, 0, left + W, H)), (x + j * W, y))
    d.text((x + W, y + H + 6), NAMES[key] + ("" if pose == "staan" else f" ({pose})"), "black", font, anchor="ma")
sheet.save(out, quality=88)
print(out, sheet.size)
