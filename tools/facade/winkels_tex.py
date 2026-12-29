"""Textures for the shop types (winkels.py, stadsaudit 09-12): lettering, blade signs, window posters, menu and news
boards, lightboxes. All names are invented (never a real brand). Run with system python (PIL):
  python tools/facade/winkels_tex.py   ->  assets/decals/winkels/*.png + letters.json (aspect of each lettering card)
Photos on postcards and estate-agent cards are crops of our own renders (renders/stad/...).
"""
import json
import math
import pathlib
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "decals" / "winkels"
F = "C:/Windows/Fonts/"
FONT = dict(sans="bahnschrift.ttf", serif="BOOKOSB.TTF", bodoni="BOD_B.TTF", script="BRUSHSCI.TTF",
            gill="GILB____.TTF", rock="ROCKB.TTF", stencil="STENCIL.TTF", candara="Candarab.ttf", century="CENTURY.TTF",
            engr="ENGR.TTF", felix="FELIXTI.TTF", gab="Gabriola.ttf", ink="Inkfree.ttf", bern="BERNHC.TTF")
PHOTOS = ["stad/audit2/stadshart/terras.jpg", "stad/audit2/stadshart/straat.jpg", "stad/audit2/stadshart/overzicht.jpg",
          "stad/audit2/snelweg/rijden.jpg"]

# type: (shop name, font, letter colour, sub line)  -- invented names only
LETTERS = dict(
    restaurant=("Restaurant De Vergulde Lepel", "serif", (238, 226, 196), ""),
    cafe=("Café 't Hoekje", "bodoni", (232, 200, 120), ""),
    coffeeshop=("Coffeeshop Groene Wolk", "stencil", (210, 230, 200), ""),
    souvenir=("Holland Souvenirs", "rock", (250, 250, 250), "Delfts blauw - klompen - tulpen"),
    super=("Buurtsuper Van Dijk", "sans", (255, 255, 255), "dagelijks vers"),
    kleding=("MARLOWE", "bodoni", (30, 30, 30), "dames - heren"),
    barbier=("BARBER CO.", "stencil", (214, 180, 110), ""),
    kapsalon=("Kapsalon Lotte", "felix", (92, 70, 66), ""),
    bakker=("Bakkerij Verhoeven", "serif", (250, 236, 200), "sinds 1923"),
    slager=("Keurslager Bosman", "serif", (255, 255, 255), "eigen worst"),
    bloemist=("Bloemenhuis Iris", "script", (255, 255, 255), ""),
    snack=("Snackbar De Frietkoning", "rock", (255, 220, 40), ""),
    shoarma=("Pizzeria Shoarma Anatolia", "sans", (255, 255, 255), ""),
    tabak=("Tabak & Lectuur", "sans", (255, 255, 255), "staatsloten - tijdschriften"),
    apotheek=("Apotheek De Gracht", "candara", (255, 255, 255), ""),
    opticien=("Brillenhuis Smit", "gill", (40, 40, 44), "opticien"),
    fiets=("Rijwielhandel Kok", "rock", (255, 255, 255), "verkoop - reparatie"),
    makelaar=("Van Veen Makelaars", "century", (255, 255, 255), "wonen in de stad"),
    bank=("Lage Landen Bank", "sans", (255, 255, 255), ""),
)


def font(key, px):
    return ImageFont.truetype(F + FONT[key], px)


def lettering(kind, name, fkey, rgb, sub):
    """Tight transparent card: name in a large size, optional small line below; soft shadow for raised letters."""
    f = font(fkey, 220)
    fs = font("sans", 70)
    W = int(f.getlength(name)) + 80
    H = 260 + (90 if sub else 0)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((48, 28), name, font=f, fill=(0, 0, 0, 150))
    if sub:
        ImageDraw.Draw(sh).text((W // 2 + 8, 268), sub, font=fs, fill=(0, 0, 0, 120), anchor="ma")
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(im)
    d.text((40, 20), name, font=f, fill=rgb + (255,))
    if sub:
        d.text((W // 2, 260), sub, font=fs, fill=rgb + (235,), anchor="ma")
    im.save(OUT / f"letters_{kind}.png")
    return W / H


def blade(kind, draw, bg, size=(512, 512), round_=False):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, h = size
    if round_:
        d.ellipse((8, 8, w - 8, h - 8), fill=bg, outline=(20, 20, 20), width=10)
    else:
        d.rounded_rectangle((8, 8, w - 8, h - 8), 24, fill=bg, outline=(20, 20, 20), width=10)
    draw(d, w, h)
    im.save(OUT / f"blade_{kind}.png")


def txt(d, xy, s, fkey, px, rgb, anchor="mm"):
    d.text(xy, s, font=font(fkey, px), fill=rgb, anchor=anchor)


def leaf(d, cx, cy, r, rgb):
    """A plain seven-fingered leaf (no logo, no flag colours)."""
    for k in range(7):
        a = math.radians(-90 + (k - 3) * 28)
        L = r * (1.0 - abs(k - 3) * 0.18)
        tip = (cx + L * math.cos(a), cy + L * math.sin(a))
        sideA = (cx + 0.22 * L * math.cos(a + 0.5), cy + 0.22 * L * math.sin(a + 0.5))
        sideB = (cx + 0.22 * L * math.cos(a - 0.5), cy + 0.22 * L * math.sin(a - 0.5))
        d.polygon([(cx, cy), sideA, tip, sideB], fill=rgb)
    d.line((cx, cy, cx, cy + r * 0.55), fill=rgb, width=max(3, int(r * 0.05)))


def blades():
    blade("bakker", lambda d, w, h: (d.ellipse((120, 150, 392, 330), fill=(196, 140, 70), outline=(120, 70, 30), width=8),
                                    [d.arc((150 + 50 * i, 170, 230 + 50 * i, 310), 200, 340, fill=(120, 70, 30), width=6) for i in range(4)],
                                    txt(d, (256, 420), "BAKKER", "serif", 58, (250, 236, 200))), (120, 40, 30, 255), round_=True)
    blade("apotheek", lambda d, w, h: (d.rectangle((196, 90, 316, 422), fill=(30, 200, 90)),
                                      d.rectangle((90, 196, 422, 316), fill=(30, 200, 90))), (245, 245, 245, 255))
    blade("barbier", lambda d, w, h: (txt(d, (256, 200), "BARBER", "stencil", 92, (214, 180, 110)),
                                     txt(d, (256, 330), "est. 2019", "sans", 52, (200, 200, 200))), (18, 18, 18, 255))
    blade("kapsalon", lambda d, w, h: (txt(d, (256, 230), "Lotte", "felix", 130, (92, 70, 66)),
                                      txt(d, (256, 350), "kapsalon", "sans", 50, (92, 70, 66))), (226, 206, 198, 255), round_=True)
    blade("coffeeshop", lambda d, w, h: leaf(d, 256, 250, 190, (210, 230, 200)), (16, 30, 22, 255))
    blade("cafe", lambda d, w, h: (txt(d, (256, 170), "BIER", "bodoni", 110, (232, 200, 120)),
                                  txt(d, (256, 300), "Drie Bogen", "felix", 76, (250, 240, 220)),
                                  txt(d, (256, 390), "brouwerij", "sans", 44, (232, 200, 120))), (90, 20, 20, 255), round_=True)
    blade("snack", lambda d, w, h: (d.polygon([(180, 230), (332, 230), (310, 440), (202, 440)], fill=(220, 30, 30)),
                                   [d.rectangle((188 + 20 * i, 120 + (i % 3) * 25, 202 + 20 * i, 250), fill=(250, 210, 60)) for i in range(7)],
                                   txt(d, (256, 470), "FRITES", "rock", 50, (255, 255, 255))), (250, 200, 30, 255))
    blade("tabak", lambda d, w, h: (txt(d, (256, 190), "TABAK", "sans", 100, (255, 255, 255)),
                                   txt(d, (256, 320), "LECTUUR", "sans", 80, (255, 255, 255))), (20, 60, 140, 255))
    blade("fiets", lambda d, w, h: ([d.ellipse((x - 80, 250, x + 80, 410), outline=(255, 255, 255), width=12) for x in (150, 362)],
                                   d.line((150, 330, 230, 230, 330, 230, 362, 330), fill=(255, 255, 255), width=12),
                                   d.line((230, 230, 256, 330, 150, 330), fill=(255, 255, 255), width=12),
                                   txt(d, (256, 120), "RIJWIELEN", "rock", 64, (255, 255, 255))), (180, 30, 30, 255), round_=True)
    blade("opticien", lambda d, w, h: ([d.ellipse((x - 85, 190, x + 85, 320), outline=(30, 30, 30), width=16) for x in (156, 356)],
                                      d.arc((220, 220, 292, 280), 200, 340, fill=(30, 30, 30), width=14),
                                      txt(d, (256, 400), "OPTICIEN", "gill", 60, (30, 30, 30))), (240, 240, 236, 255))
    blade("slager", lambda d, w, h: (txt(d, (256, 200), "Keur", "serif", 110, (255, 255, 255)),
                                    txt(d, (256, 330), "SLAGER", "serif", 84, (255, 255, 255))), (150, 20, 24, 255))


def board(fname, lines, bg, fg, size=(600, 900), fkey="ink", px=56, frame=(70, 45, 25)):
    """A menu / chalk board: frame, background, lines of text."""
    im = Image.new("RGB", size, frame)
    d = ImageDraw.Draw(im)
    w, h = size
    d.rectangle((30, 30, w - 30, h - 30), fill=bg)
    noise = Image.effect_noise((w, h), 18).convert("L")
    im = Image.composite(im, Image.new("RGB", size, tuple(min(255, c + 22) for c in bg)), noise.point(lambda v: 255 if v > 120 else 230))
    d = ImageDraw.Draw(im)
    y = 80
    for ln in lines:
        big = ln.isupper()
        d.text((w // 2, y), ln, font=font(fkey, int(px * (1.25 if big else 1.0))), fill=fg, anchor="ma")
        y += int(px * (1.6 if big else 1.3))
    im.save(OUT / fname)


def lightbox(fname, lines, bg, fg, size=(1024, 384), fkey="sans"):
    im = Image.new("RGB", size, bg)
    d = ImageDraw.Draw(im)
    w, h = size
    y = h // (len(lines) + 1)
    for i, (s, px, f) in enumerate(lines):
        d.text((w // 2, y * (i + 1)), s, font=font(f or fkey, px), fill=fg, anchor="mm")
    im.save(OUT / fname)


def crop(i, box, size):
    src = Image.open(ROOT / "renders" / PHOTOS[i % len(PHOTOS)]).convert("RGB")
    W, H = src.size
    return src.crop((int(box[0] * W), int(box[1] * H), int(box[2] * W), int(box[3] * H))).resize(size)


def makelaar_cards(rng):
    for k in range(4):
        im = Image.new("RGB", (600, 840), (250, 250, 248))
        d = ImageDraw.Draw(im)
        x0, y0 = rng.uniform(0.05, 0.45), rng.uniform(0.0, 0.25)
        im.paste(crop(k, (x0, y0, x0 + 0.45, y0 + 0.5), (560, 420)), (20, 20))
        d.rectangle((0, 470, 600, 540), fill=(20, 60, 110))
        d.text((300, 505), rng.choice(("TE KOOP", "TE KOOP", "VERKOCHT", "NIEUW")), font=font("sans", 52),
               fill=(255, 255, 255), anchor="mm")
        street = rng.choice(("Gracht", "Kade", "straat", "plein"))
        d.text((300, 590), f"{rng.choice(('Lange', 'Korte', 'Oude', 'Nieuwe'))} {street} {rng.randint(2, 140)}",
               font=font("century", 40), fill=(30, 30, 30), anchor="mm")
        d.text((300, 660), f"€ {rng.randint(3, 12)}{rng.choice(('25', '49', '75', '95'))}.000 k.k.", font=font("sans", 50),
               fill=(20, 60, 110), anchor="mm")
        d.text((300, 740), f"{rng.randint(55, 160)} m²  -  {rng.randint(2, 6)} kamers", font=font("sans", 36),
               fill=(80, 80, 80), anchor="mm")
        im.save(OUT / f"makelaar_{k}.png")


def postcards(rng):
    im = Image.new("RGB", (1024, 1024), (240, 238, 230))
    for k in range(9):
        x0, y0 = rng.uniform(0.0, 0.5), rng.uniform(0.0, 0.4)
        c = crop(k, (x0, y0, x0 + 0.5, y0 + 0.5), (316, 316))
        d = ImageDraw.Draw(c)
        d.text((158, 290), rng.choice(("Groeten uit Holland", "Holland", "Amstelland", "Hollandse groeten")),
               font=font("felix", 30), fill=(255, 255, 255), anchor="mm")
        im.paste(c, (12 + 338 * (k % 3), 12 + 338 * (k // 3)))
    im.save(OUT / "ansichtkaarten.png")


def delft():
    im = Image.new("RGB", (512, 512), (240, 242, 246))
    d = ImageDraw.Draw(im)
    b = (30, 60, 150)
    d.ellipse((16, 16, 496, 496), outline=b, width=14)
    d.ellipse((60, 60, 452, 452), outline=b, width=4)
    for k in range(12):
        a = k * math.pi / 6
        x, y = 256 + 215 * math.cos(a), 256 + 215 * math.sin(a)
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=b)
    d.polygon([(256, 140), (300, 330), (212, 330)], outline=b, width=6)     # a mill: body
    d.rectangle((236, 260, 276, 330), fill=b)
    for a in (0.6, 2.17, 3.74, 5.31):
        d.line((256, 180, 256 + 120 * math.cos(a), 180 + 120 * math.sin(a)), fill=b, width=10)
    d.line((120, 360, 392, 360), fill=b, width=6)
    im.save(OUT / "delfts.png")


def stripes():
    """Barber pole: diagonal red/white/blue bands that tile vertically."""
    im = Image.new("RGB", (256, 256), (245, 245, 245))
    d = ImageDraw.Draw(im)
    for k in range(-2, 4):
        for c, off in (((200, 20, 30), 0), ((30, 50, 150), 128)):
            y = k * 256 + off
            d.polygon([(0, y), (256, y - 256), (256, y - 256 + 64), (0, y + 64)], fill=c)
    im.save(OUT / "barberpaal.png")


def posters(rng):
    for k, (top, mid, bg) in enumerate((("AANBIEDING", "2e halve prijs", (230, 30, 30)),
                                        ("VERS FRUIT", "€ 1,99 per kilo", (250, 200, 20)),
                                        ("BROOD", "vers afgebakken", (30, 120, 60)))):
        im = Image.new("RGB", (600, 840), bg)
        d = ImageDraw.Draw(im)
        d.rectangle((24, 24, 576, 816), outline=(255, 255, 255), width=8)
        d.text((300, 230), top, font=font("rock", 66), fill=(255, 255, 255), anchor="mm")
        d.text((300, 420), mid, font=font("sans", 60), fill=(255, 255, 255), anchor="mm")
        d.text((300, 640), "deze week", font=font("ink", 70), fill=(255, 255, 255), anchor="mm")
        im.save(OUT / f"poster_super_{k}.png")
    for k, (head, sub) in enumerate((("BRUG DICHT TOT MAANDAG", "omleiding via de ring"),
                                     ("GRACHTEN BEVROREN?", "schaatsers wachten op kou"))):
        im = Image.new("RGB", (600, 900), (250, 250, 245))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 600, 120), fill=(200, 20, 30))
        d.text((300, 60), "STADSKOERIER", font=font("bodoni", 60), fill=(255, 255, 255), anchor="mm")
        y = 200
        for w in head.split():
            d.text((300, y), w, font=font("sans", 96), fill=(20, 20, 20), anchor="mm")
            y += 110
        d.text((300, y + 40), sub, font=font("sans", 40), fill=(60, 60, 60), anchor="mm")
        im.save(OUT / f"krant_{k}.png")


def frosted(fname, rgb):
    """Coffeeshop window film: frosted, with a darker band and a faint leaf."""
    im = Image.new("RGBA", (512, 512), rgb + (225,))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 300, 512, 340), fill=(10, 20, 14, 245))
    leaf(d, 256, 180, 90, (200, 220, 190, 150))
    im.save(OUT / fname)


def atm():
    im = Image.new("RGB", (400, 600), (60, 64, 70))
    d = ImageDraw.Draw(im)
    d.rectangle((40, 40, 360, 90), fill=(20, 70, 150))
    d.text((200, 65), "GELDAUTOMAAT", font=font("sans", 34), fill=(255, 255, 255), anchor="mm")
    d.rectangle((90, 130, 310, 290), fill=(40, 120, 190))
    d.text((200, 210), "Welkom", font=font("sans", 40), fill=(255, 255, 255), anchor="mm")
    for r in range(4):
        for c in range(3):
            d.rounded_rectangle((120 + c * 60, 330 + r * 45, 165 + c * 60, 365 + r * 45), 6, fill=(190, 190, 195))
    d.rectangle((250, 330, 330, 345), fill=(15, 15, 15))
    d.rectangle((150, 520, 250, 532), fill=(15, 15, 15))
    im.save(OUT / "geldautomaat.png")


def fit(d, s, fk, px, width):
    """The largest font size up to px at which s fits in width."""
    while px > 8 and d.textlength(s, font=font(fk, px)) > width:
        px -= 1
    return px


MAGS = [("Wonen & Stijl", (196, 64, 52), "serif"), ("Het Weekblad", (230, 230, 225), "bodoni"), ("Fiets!", (250, 200, 30), "rock"),
        ("Koken Nu", (60, 120, 70), "felix"), ("Puzzel Plus", (40, 90, 170), "sans"), ("Reizen", (20, 120, 150), "gill"),
        ("Tuin & Buiten", (110, 150, 60), "century"), ("Muziek", (30, 30, 30), "stencil")]


def magazines(rng):
    """Tijdschriftomslagen (invented titles): masthead, a photo crop of our own renders, headlines."""
    for k, (title, bg, fk) in enumerate(MAGS):
        im = Image.new("RGB", (300, 400), bg)
        x, y = rng.uniform(0, 0.5), rng.uniform(0.1, 0.45)
        im.paste(crop(k, (x, y, x + 0.45, y + 0.5), (270, 250)), (15, 95))
        d = ImageDraw.Draw(im)
        fg = (20, 20, 20) if sum(bg) > 500 else (255, 255, 255)
        txt(d, (150, 50), title, fk, fit(d, title, fk, 52, 276), fg)
        d.rectangle((15, 300, 285, 385), fill=bg)
        for j, line in enumerate(rng.sample(["NIEUW", "de 10 beste", "zomer special", "+ gratis gids", "interview",
                                             "zo doe je dat", "test: 12 merken", "nr. %d" % rng.randint(2, 52)], 3)):
            txt(d, (150, 318 + j * 27), line, "sans", 24, fg)
        im.save(OUT / f"tijdschrift_{k}.png")


def packaging(rng):
    """Apotheek etalage: a shelf of medicine boxes, tubes and bottles as one printed card (white boxes, coloured bands)."""
    im = Image.new("RGBA", (1024, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 6
    names = ["Neusspray", "Paracet", "Vitamine C", "Handcrème", "Hoestdrank", "Zonnebrand", "Pleisters", "Keeltabl."]
    while x < 1000:
        w, h = rng.randint(70, 120), rng.randint(130, 240)
        if x + w > 1018:
            break
        col = rng.choice([(30, 100, 180), (30, 140, 80), (200, 70, 30), (150, 40, 120), (230, 170, 20)])
        d.rectangle((x, 256 - h, x + w, 255), fill=(244, 244, 240), outline=(200, 200, 196))
        d.rectangle((x, 256 - h + 18, x + w, 256 - h + 48), fill=col)
        nm = rng.choice(names)
        txt(d, (x + w // 2, 256 - h + 33), nm, "sans", fit(d, nm, "sans", 17, w - 6), (255, 255, 255))
        for j in range(3):
            d.line((x + 8, 256 - h + 70 + j * 14, x + w - 8, 256 - h + 70 + j * 14), fill=(150, 150, 150), width=3)
        x += w + rng.randint(4, 14)
    im.save(OUT / "doosjes.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(9)
    aspect = {k: round(lettering(k, *v), 4) for k, v in LETTERS.items()}
    (OUT / "letters.json").write_text(json.dumps(aspect, indent=1), encoding="utf-8")
    blades()
    board("menu_restaurant.png", ["MENU", "soep van de dag  7,50", "stamppot  16,50", "kibbeling  15,00",
                                  "vis van de dag  22,50", "", "DAGSCHOTEL", "19,50"], (24, 30, 28), (235, 235, 225))
    board("menu_cafe.png", ["VANDAAG", "erwtensoep", "bitterballen", "", "BIER", "Drie Bogen tripel", "vers van de tap"],
          (24, 30, 28), (235, 235, 225))
    board("menu_kapsalon.png", ["WELKOM", "knippen  32,50", "föhnen  18,00", "kleuren v.a. 55", "", "zonder afspraak"],
          (240, 234, 226), (92, 70, 66), fkey="felix", frame=(200, 190, 180))
    lightbox("lichtbak_cafe.png", [("Brouwerij Drie Bogen", 74, "felix"), ("BIER  -  SINDS 1897", 56, "bodoni")],
             (110, 20, 20), (240, 210, 140))
    lightbox("lichtbak_snack.png", [("FRITES - KROKETTEN - FRIKANDELLEN", 42, "rock"), ("MAYO  0,75", 50, "sans")],
             (250, 200, 30), (180, 20, 20))
    lightbox("lichtbak_shoarma.png", [("SHOARMA  -  PIZZA  -  DÜRÜM", 66, "sans"), ("ook bezorgen", 50, "ink")],
             (160, 20, 20), (255, 255, 255))
    lightbox("lichtbak_super.png", [("open 8 - 22 uur", 80, "sans")], (230, 120, 20), (255, 255, 255), size=(1024, 256))
    makelaar_cards(rng)
    postcards(rng)
    delft()
    stripes()
    posters(rng)
    frosted("folie_coffeeshop.png", (70, 90, 76))
    atm()
    magazines(rng)
    packaging(rng)
    print(f"[winkels_tex] {len(list(OUT.glob('*.png')))} textures in {OUT}")


if __name__ == "__main__":
    main()
