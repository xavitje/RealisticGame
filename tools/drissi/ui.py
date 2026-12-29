"""Pictures for the cockpit, drawn at build time: gauge faces, screens, key caps, shift pattern, plate. Slot ui_<name>.
images(accent colours) -> {name: (png, roughness, emission)}"""
import math, os, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter

F = "/usr/share/fonts/truetype/inter/%s.ttf"


def font(px, bold=False):
    import glob
    c = [p for p in glob.glob("/usr/share/fonts/**/Inter*", recursive=True) if ("Bold" in p if bold else "Regular" in p or "Medium" in p) and "Italic" not in p]
    v = glob.glob("/usr/share/fonts/**/Inter*.ttc", recursive=True)
    p = sorted(c)[0] if c else "/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % ("-Bold" if bold else "")
    return ImageFont.truetype(p, px)


def hexa(c, k=1.0):
    return tuple(int(255 * min(1, max(0, x * k)) ** (1 / 2.2)) for x in c)


def text(d, xy, s, px, col, bold=False, anchor="mm"):
    d.text(xy, s, font=font(int(px), bold), fill=col, anchor=anchor)


def dial(path, labels, unit, red=1.0, col=(240, 240, 235), face=(10, 10, 12), sweep=(135, 405), minor=4, S=768):
    """Printed gauge face: fine scale, numbers, red zone, unit."""
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = S / 2
    d.ellipse((2, 2, S - 2, S - 2), fill=(*face, 255))
    for r in range(int(S * .30), int(S * .10), -3):                  # guilloche rings in the middle, like a turned face
        d.ellipse((c - r, c - r, c + r, c + r), outline=tuple(int(f + 5 + (r % 6 > 2) * 5) for f in face))
    n = (len(labels) - 1) * (minor + 1)
    at = lambda t, r: (c + r * math.cos(math.radians(sweep[0] + (sweep[1] - sweep[0]) * t)), c + r * math.sin(math.radians(sweep[0] + (sweep[1] - sweep[0]) * t)))
    if red < 1:
        d.arc((S * .045, S * .045, S * .955, S * .955), sweep[0] + (sweep[1] - sweep[0]) * red, sweep[1], fill=(205, 30, 20), width=int(S * .028))
    for i in range(n + 1):
        t, big = i / n, i % (minor + 1) == 0
        d.line((*at(t, S * .455), *at(t, S * (.385 if big else .42))), fill=(215, 45, 30) if t > red + 1e-6 and not big else col, width=int(S * (.013 if big else .006)))
    for i, l in enumerate(labels):
        text(d, at(i / (len(labels) - 1), S * .305), l, S * (.095 if len(labels) < 11 else .072), col, True)
    text(d, (c, S * .66), unit, S * .045, tuple(int(x * .75) for x in col))
    im.save(path)


def shade(d, W, H, a, b):
    for y in range(H):
        k = y / H
        d.line((0, y, W, y), fill=tuple(int(p * (1 - k) + q * k) for p, q in zip(a, b)) + (255,))


def ring(d, x, y, r, v, col, big, small, dim=(60, 64, 72)):
    d.arc((x - r, y - r, x + r, y + r), 140, 400, fill=dim, width=int(r * .09))
    d.arc((x - r, y - r, x + r, y + r), 140, 140 + 260 * v, fill=col, width=int(r * .09))
    for i in range(27):
        a = math.radians(140 + 10 * i)
        q = .80 if i % 2 else .74
        d.line((x + r * .86 * math.cos(a), y + r * .86 * math.sin(a), x + r * q * math.cos(a), y + r * q * math.sin(a)), fill=(170, 175, 182), width=max(1, int(r * .015)))
    text(d, (x, y - r * .05), big, r * .52, (245, 247, 250), True)
    text(d, (x, y + r * .36), small, r * .15, (150, 156, 165))


def cluster(path, col):
    W, H = 1400, 480
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    shade(d, W, H, (6, 7, 10), (12, 14, 19))
    ring(d, 270, 250, 190, .34, col, "87", "km/h"); ring(d, 1130, 250, 190, .42, col, "3.2", "x1000 tpm")
    text(d, (700, 120), "D4", 110, (245, 247, 250), True); text(d, (700, 205), "COMFORT", 30, col, True)
    for i, (a, b) in enumerate((("Actieradius", "412 km"), ("Verbruik", "9,8 l/100"), ("Rit", "26,4 km"))):
        text(d, (540, 275 + 48 * i), a, 27, (140, 146, 155), anchor="lm"); text(d, (860, 275 + 48 * i), b, 27, (230, 233, 238), True, "rm")
    text(d, (700, 440), "11:42        8°C", 28, (165, 170, 178))
    for i, c in enumerate(((60, 200, 90), (60, 140, 255), (235, 170, 40))):
        d.ellipse((520 + i * 34, 26, 538 + i * 34, 44), fill=c)
    im.save(path)


def meter(path, col, big, small, v, side):
    """One round gauge on its own display (Ala)."""
    W, H = 960, 600
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    shade(d, W, H, (6, 7, 10), (12, 14, 19))
    ring(d, 480, 300, 250, v, col, big, small)
    for i, (a, b) in enumerate(side):
        x = 40 if i % 2 == 0 else W - 40
        text(d, (x, 60 if i < 2 else H - 80), a, 27, (140, 146, 155), anchor="lm" if x < 99 else "rm"); text(d, (x, 98 if i < 2 else H - 42), b, 35, (235, 238, 242), True, "lm" if x < 99 else "rm")
    im.save(path)


def chart(path, col, W=1200):
    """Navigation: a small harbour town with canals, a route and a side panel."""
    H = 700
    im = Image.new("RGBA", (W, H), (24, 27, 33, 255)); d = ImageDraw.Draw(im)
    import random
    R = random.Random(4)
    d.polygon([(330, 0), (520, 0), (610, 260), (560, 470), (690, 700), (470, 700), (420, 450), (455, 270)], fill=(28, 58, 92, 255))
    for i in range(W // 80):
        a, b = R.randint(300, W), R.randint(0, 700)
        d.rounded_rectangle((a, b, a + R.randint(60, 150), b + R.randint(40, 110)), 8, fill=(34, 40, 40, 255) if i % 4 else (30, 52, 40, 255))
    for i in range(9):
        y = 30 + 82 * i + R.randint(-18, 18); d.line((300, y, W, y + R.randint(-90, 90)), fill=(62, 67, 77, 255), width=7 if i % 3 else 15)
    for i in range((W - 300) // 100):
        x = 330 + 100 * i + R.randint(-20, 20); d.line((x, 0, x + R.randint(-110, 110), 700), fill=(62, 67, 77, 255), width=7 if i % 3 else 13)
    rt = [(820, 640), (808, 520), (700, 480), (722, 330), (880, 300), (905, 120), (1060, 70)]
    d.line(rt, fill=(255, 255, 255, 255), width=17, joint="curve"); d.line(rt, fill=(*col, 255), width=11, joint="curve")
    d.polygon([(820, 606), (846, 668), (820, 652), (794, 668)], fill=(250, 250, 250, 255))
    d.rectangle((0, 0, 300, 700), fill=(13, 15, 19, 255))
    d.polygon([(60, 130), (60, 70), (44, 70), (72, 36), (100, 70), (84, 70), (84, 130)], fill=(245, 245, 245, 255))
    text(d, (130, 66), "300 m", 42, (245, 247, 250), True, "lm"); text(d, (130, 112), "Havenkade", 25, (160, 166, 175), anchor="lm")
    for i, (a, b) in enumerate((("Aankomst", "11:58"), ("Afstand", "7,4 km"), ("Media", "Radio 4"), ("Telefoon", "Verbonden"))):
        d.line((28, 176 + 118 * i, 272, 176 + 118 * i), fill=(44, 48, 56, 255), width=2)
        text(d, (28, 208 + 118 * i), a, 24, (140, 146, 155), anchor="lm"); text(d, (28, 248 + 118 * i), b, 33, (235, 238, 242), True, "lm")
    d.rectangle((0, 640, 300, 700), fill=(*[int(c * .35) for c in col], 255)); text(d, (150, 670), "Route stoppen", 26, (245, 247, 250))
    im.save(path)


def climate(path, col, W, H):
    """Touch panel for heating, seats and drive mode."""
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    shade(d, W, H, (14, 16, 20), (7, 8, 10))
    u = min(W, H) / 10
    n, m = (2, 4) if H > W else (4, 2)
    names = ["Ventilatie", "Stoel links", "Stoel rechts", "Ontwasemen", "Rijmodus", "Vering", "Geluid", "Camera"]
    top = u * 2.6
    text(d, (u * 1.7, u * 1.2), "20,5°", u * 1.05, (245, 247, 250), True); text(d, (W - u * 1.7, u * 1.2), "21,0°", u * 1.05, (245, 247, 250), True)
    if W > H * .6: text(d, (W / 2, u * 1.2), "AUTO", u * .55, col, True)
    cw, ch = (W - u * .6) / n, (H - top - u * .3) / m
    for i, s in enumerate(names):
        x, y = u * .3 + cw * (i % n), top + ch * (i // n)
        on = i in (1, 4)
        d.rounded_rectangle((x + u * .15, y + u * .15, x + cw - u * .15, y + ch - u * .15), u * .35, fill=(*[int(c * .30 + 10) for c in col], 255) if on else (30, 33, 39, 255))
        cx, cy, r = x + cw / 2, y + ch * .42, min(cw, ch) * .17
        k = (245, 247, 250, 255) if on else (170, 176, 185, 255)
        w = max(2, int(r * .16))
        if i == 0: [d.pieslice((cx - r, cy - r, cx + r, cy + r), a, a + 55, fill=k) for a in (0, 120, 240)]
        elif i in (1, 2): d.line([(cx - r * .7, cy - r), (cx - r * .3, cy + r * .5), (cx + r * .9, cy + r * .5)], fill=k, width=w * 2, joint="curve"); d.line((cx - r * .3, cy + r, cx + r * .7, cy + r), fill=k, width=w)
        elif i == 3: d.arc((cx - r, cy - r, cx + r, cy + r * 1.4), 200, 340, fill=k, width=w); [d.line((cx + q * r, cy, cx + q * r + r * .1, cy + r * .8), fill=k, width=w) for q in (-.5, 0, .5)]
        elif i == 4: d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=k, width=w); d.line((cx, cy, cx + r * .6, cy - r * .6), fill=k, width=w)
        elif i == 5: d.line([(cx + (-1) ** j * r * .5, cy - r + j * r * .3) for j in range(8)], fill=k, width=w)
        elif i == 6: d.polygon([(cx - r, cy - r * .35), (cx - r * .4, cy - r * .35), (cx + r * .1, cy - r), (cx + r * .1, cy + r), (cx - r * .4, cy + r * .35), (cx - r, cy + r * .35)], fill=k); d.arc((cx - r * .4, cy - r * .8, cx + r, cy + r * .8), 300, 60, fill=k, width=w)
        else: d.rounded_rectangle((cx - r, cy - r * .6, cx + r, cy + r * .7), r * .2, outline=k, width=w); d.ellipse((cx - r * .4, cy - r * .35, cx + r * .4, cy + r * .45), outline=k, width=w)
        text(d, (cx, y + ch * .78), s, min(ch * .13, cw * .125), (205, 210, 218))
    im.save(path)


def keys(path, items, col=(225, 228, 232), S=160):
    """Row of printed key caps; the keys themselves are geometry, this is only the print."""
    im = Image.new("RGBA", (S * len(items), S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, s in enumerate(items):
        x, y, r = S * (i + .5), S * .5, S * .22
        if s == "!": d.polygon([(x, y - r), (x + r * 1.1, y + r * .8), (x - r * 1.1, y + r * .8)], outline=(230, 40, 30), width=9)
        elif s == "fan": [d.pieslice((x - r, y - r, x + r, y + r), a, a + 60, fill=col) for a in (0, 120, 240)]
        elif s == "slot": d.rounded_rectangle((x - r * .8, y - r * .1, x + r * .8, y + r), 6, fill=col); d.arc((x - r * .5, y - r, x + r * .5, y + r * .5), 180, 360, fill=col, width=8)
        elif s == "raam": d.rounded_rectangle((x - r, y - r * .8, x + r, y + r * .8), 10, outline=col, width=8); d.line((x - r, y, x + r, y), fill=col, width=8)
        elif s == "licht": d.pieslice((x - r, y - r, x + r, y + r), 270, 90, fill=col); [d.line((x - r * 1.2, y + q * r, x - r * .2, y + q * r), fill=col, width=8) for q in (-.6, 0, .6)]
        elif s == "stoel": d.line([(x - r * .6, y - r), (x - r * .3, y + r * .4), (x + r * .8, y + r * .4)], fill=col, width=20, joint="curve")
        else: text(d, (x, y), s, S * (.34 if len(s) < 3 else .26 if len(s) < 5 else .2), col, True)
    im.save(path)


def start(path):
    S = 384
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((2, 2, S - 2, S - 2), fill=(168, 16, 14, 255)); d.ellipse((14, 14, S - 14, S - 14), outline=(225, 90, 80, 255), width=4)
    text(d, (S / 2, S * .33), "ENGINE", 46, (250, 245, 240), True); text(d, (S / 2, S * .50), "START", 74, (250, 245, 240), True); text(d, (S / 2, S * .67), "STOP", 46, (250, 245, 240), True)
    im.save(path)


def pattern(path):
    S = 384
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    k = (18, 18, 20, 255)
    for x in (110, 192, 274): d.line((x, 120, x, 264), fill=k, width=13)
    d.line((110, 192, 274, 192), fill=k, width=13); d.line((40, 192, 40, 264), fill=k, width=13); d.line((40, 192, 110, 192), fill=k, width=13)
    for x, a, b in ((110, "1", "2"), (192, "3", "4"), (274, "5", "6")): text(d, (x, 84), a, 62, k, True); text(d, (x, 302), b, 62, k, True)
    text(d, (40, 302), "R", 62, k, True)
    im.save(path)


def band(path):
    """Raised letters on the side wall, around the tyre."""
    S = 1400
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    f = font(46, True)
    for word, mid in (("LOWLAND  SPORT", -90), ("265/35 ZR21", 90), ("LOWLAND  SPORT", 90 + 90), ("265/35 ZR21", 0)):
        w = sum(f.getlength(c) + 5 for c in word)
        a = mid - math.degrees(w / 2 / (S * .4335))
        for c in word:
            g = Image.new("RGBA", (80, 80), (0, 0, 0, 0)); ImageDraw.Draw(g).text((40, 40), c, font=f, fill=(62, 62, 62, 255), anchor="mm")
            t = a + math.degrees((f.getlength(c) + 5) / 2 / (S * .4335)); g = g.rotate(-(t + 90), resample=Image.BICUBIC)
            im.alpha_composite(g, (int(S / 2 + S * .4335 * math.cos(math.radians(t)) - 40), int(S / 2 + S * .4335 * math.sin(math.radians(t)) - 40)))
            a += math.degrees((f.getlength(c) + 5) / (S * .4335))
    im.save(path)


def plate(path, s="DW-800-X"):
    im = Image.new("RGBA", (1040, 220), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 1039, 219), 22, fill=(246, 188, 28, 255)); d.rounded_rectangle((8, 8, 1031, 211), 16, outline=(20, 20, 20, 255), width=5)
    d.rectangle((14, 14, 110, 205), fill=(16, 62, 150, 255)); text(d, (62, 160), "NL", 52, (255, 255, 255, 255), True)
    text(d, (575, 112), s, 158, (18, 18, 18, 255), True)
    im.save(path)


_done = {}


def images(scherm=(.15, .6, .9), accent=(.9, .2, .02), kenteken="DW-800-X"):
    key = (tuple(scherm), tuple(accent), kenteken)
    if key in _done:
        return _done[key]
    o = tempfile.mkdtemp(prefix="ui_")
    p = lambda n: f"{o}/{n}.png"
    c = hexa(scherm)
    dial(p("toeren"), [str(i) for i in range(11)], "x1000 r/min", .80); dial(p("kmh"), [str(40 * i) for i in range(10)], "km/h", minor=3)
    dial(p("olie"), ["0", "2", "4", "6", "8"], "bar OLIE", 1, minor=3, S=512); dial(p("temp"), ["40", "70", "100", "130"], "°C WATER", .80, minor=2, S=512); dial(p("benzine"), ["0", "½", "1"], "BENZINE", 1, minor=3, S=512)
    dial(p("volt"), ["8", "12", "16"], "VOLT", 1, minor=3, S=512); dial(p("klok"), ["12", "3", "6", "9", "12"], "", 1, minor=2, sweep=(-90, 270), S=512)
    cluster(p("cluster"), c); chart(p("kaart"), c); chart(p("kaart_breed"), c, 1680); chart(p("kaart_lint"), c, 2660); climate(p("klimaat_vier"), c, 640, 745); climate(p("klimaat_lint"), c, 1260, 450)
    meter(p("meter_snel"), c, "87", "km/h", .24, (("Actieradius", "412 km"), ("Buiten", "8°C"), ("Rit", "26,4 km"), ("Stand", "D4"))); meter(p("meter_toer"), c, "3.2", "x1000 tpm", .32, (("Olie", "96°C"), ("Koppel", "410 Nm"), ("Modus", "SPORT"), ("Tijd", "11:42")))
    climate(p("klimaat"), c, 900, 620); climate(p("klimaat_hoog"), c, 560, 860)
    keys(p("toets_a"), ["fan", "A/C", "AUTO", "!", "licht", "slot"]); keys(p("toets_b"), ["TC", "ESC", "raam", "stoel"]); keys(p("prnd"), ["P", "R", "N", "D"]); keys(p("race"), ["PIT", "ABS", "TC", "MAP"]); keys(p("vlak"), ["DW"], S=256)
    start(p("start")); pattern(p("pook")); plate(p("plaat"), kenteken); band(p("band"))
    lit = dict(cluster=1.1, kaart_breed=1., kaart_lint=1., klimaat_vier=1., klimaat_lint=1., meter_snel=1.1, meter_toer=1.1, kaart=1.0, klimaat=1.0, klimaat_hoog=1.0, toeren=.12, kmh=.12, olie=.12, temp=.12, benzine=.12, volt=.12, klok=.12, toets_a=.25, toets_b=.25, prnd=.4, race=.25)
    r = {n[:-4]: (f"{o}/{n}", .10 if lit.get(n[:-4], 0) >= 1 else .45, lit.get(n[:-4], 0)) for n in os.listdir(o)}
    _done[key] = r
    return r


if __name__ == "__main__":
    im = images()
    S = Image.new("RGB", (1600, 1500), (70, 72, 76)); x = y = h = 0
    for n, (f, *_) in sorted(im.items()):
        a = Image.open(f); a.thumbnail((390, 300))
        if x + a.width > 1600: x, y, h = 0, y + h + 8, 0
        S.paste(a, (x, y), a); x += a.width + 8; h = max(h, a.height)
    S.save(os.environ.get("OUT", "/tmp") + "/ui.jpg")
