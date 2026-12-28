"""One texture with the fronts of the street signs (RVV): B1, B6, L2, zone 30 and end of zone 30 -> assets/decals/borden/borden.png."""
import pathlib

from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "decals" / "borden" / "borden.png"
S = 512                                                            # cell; drawn 4x and scaled down
CELL = {"B1": 0, "B6": 1, "L2": 2, "zone30": 3, "zone30_einde": 4}      # column in the texture
RED, BLUE, YELLOW, WHITE, BLACK, GREY = (178, 24, 28), (0, 72, 152), (248, 180, 8), (236, 236, 232), (22, 22, 22), (120, 120, 120)


def font(px):
    for f in ("C:/Windows/Fonts/bahnschrift.ttf", "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, px)
        except OSError:
            continue
    raise SystemExit("no font for the signs")


def thick(d, pts, w, col):
    d.line(pts, fill=col, width=w, joint="curve")
    for x, y in pts:
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=col)


def draw(kind):
    n = S * 4
    im = Image.new("RGB", (n, n), {"B1": WHITE, "B6": RED, "L2": BLUE}.get(kind, WHITE))
    d, c = ImageDraw.Draw(im), n / 2
    if kind == "B1":                                              # yellow diamond in a white one
        r = 0.36 * n
        d.polygon([(c, c - r), (c + r, c), (c, c + r), (c - r, c)], fill=YELLOW)
    elif kind == "B6":                                            # white triangle, point down, red border
        h = n * 0.866
        top = (n - h) / 2
        m = (c, top + h / 3)
        d.polygon([(m[0] + (x - m[0]) * 0.60, m[1] + (y - m[1]) * 0.60) for x, y in ((0, top), (n, top), (c, top + h))], fill=WHITE)
    elif kind == "L2":                                            # walking figure on a zebra in a white triangle
        d.polygon([(c, 0.10 * n), (0.92 * n, 0.86 * n), (0.08 * n, 0.86 * n)], fill=WHITE)
        for i in range(5):
            x = (0.25 + i * 0.11) * n
            d.polygon([(x, 0.82 * n), (x + 0.06 * n, 0.82 * n), (x + 0.065 * n, 0.75 * n), (x + 0.02 * n, 0.75 * n)], fill=BLACK)
        p = lambda x, y: (x * n, y * n)  # noqa: E731
        w = int(0.040 * n)
        d.ellipse((*p(0.475, 0.265), *p(0.545, 0.335)), fill=BLACK)
        thick(d, [p(0.505, 0.375), p(0.500, 0.52)], int(0.062 * n), BLACK)
        thick(d, [p(0.500, 0.53), p(0.555, 0.62), p(0.585, 0.735)], w, BLACK)
        thick(d, [p(0.495, 0.53), p(0.465, 0.63), p(0.405, 0.725)], w, BLACK)
        thick(d, [p(0.510, 0.385), p(0.570, 0.44), p(0.600, 0.50)], int(0.028 * n), BLACK)
        thick(d, [p(0.500, 0.385), p(0.445, 0.45), p(0.425, 0.52)], int(0.028 * n), BLACK)
    else:                                                         # zone board: the cell is the 0.53 x 0.67 m plate
        end = kind.endswith("einde")
        k = 0.53 / 0.67                                           # the cell is stretched on the plate: draw round things as ovals
        ink = GREY if end else BLACK
        d.rounded_rectangle((0.025 * n, 0.02 * n, 0.975 * n, 0.98 * n), int(0.05 * n), outline=ink, width=int(0.012 * n))
        ry, cy = 0.29, 0.64
        rx = ry / k
        d.ellipse(((0.5 - rx) * n, (cy - ry) * n, (0.5 + rx) * n, (cy + ry) * n), fill=GREY if end else RED)
        d.ellipse(((0.5 - rx * 0.78) * n, (cy - ry * 0.78) * n, (0.5 + rx * 0.78) * n, (cy + ry * 0.78) * n), fill=WHITE)

        def text(t, px, y):                                       # drawn upright, then widened by 1/k
            f = font(px)
            box = f.getbbox(t)
            tw, th = box[2] - box[0], box[3] - box[1]
            ti = Image.new("L", (tw, th), 0)
            ImageDraw.Draw(ti).text((-box[0], -box[1]), t, font=f, fill=255)
            ti = ti.resize((int(tw / k), th))
            im.paste(ink, (int(c - ti.width / 2), int(y * n - th / 2)), ti)
        text("30", int(0.33 * n), cy)
        text("ZONE", int(0.20 * n), 0.19)
        if end:
            for o in (-0.06, -0.02, 0.02, 0.06):
                d.line(((0.10 + o) * n, 0.93 * n, (0.90 + o) * n, 0.35 * n), fill=BLACK, width=int(0.012 * n))
    return im.resize((S, S), Image.LANCZOS)


def main():
    im = Image.new("RGB", (S * 8, S), WHITE)                      # 8 columns: 4096 x 512, powers of two for the mips
    for k, i in CELL.items():
        im.paste(draw(k), (i * S, 0))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    im.save(OUT)


if __name__ == "__main__":
    main()
