"""Board per car in the style of the design sheets: python board.py <car> "<Name>" "<subtitle>" -> out/<car>_blad.jpg"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
O = os.environ.get("OUT", "/home/user/w/out")
car, name, sub = sys.argv[1:4]
W, H, g = 2400, 1485, 24
B = Image.new("RGB", (W, H), (14, 17, 20))
d = ImageDraw.Draw(B)
f = lambda s, b=False: ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if b else ''}.ttf", s)
d.text((g, 20), "DRISSI WORKS " + name.upper(), (240, 240, 240), f(52, True)); d.text((g, 86), sub, (150, 155, 160), f(28))
def put(v, x, y, w, h):
    p = f"{O}/{car}_{v}.jpg"
    if not os.path.exists(p): return
    im = Image.open(p); s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    B.paste(im.crop(((im.width - w) // 2, (im.height - h) // 2, (im.width - w) // 2 + w, (im.height - h) // 2 + h)), (x, y))
    d.rectangle((x, y, x + w - 1, y + h - 1), outline=(60, 66, 72))
put("hero", g, 140, 1500, 670); put("in_dash", 1548, 140, 828, 648); put("in_open", 1548, 812, 828, 649)
put("rear34", g, 834, 738, 331); put("side", 786, 834, 738, 331)
put("neus", g, 1189, 484, 272); put("rear_wiel", 532, 1189, 484, 272); put("in_pook", 1040, 1189, 484, 272)
B.save(f"{O}/{car}_blad.jpg", quality=91)
