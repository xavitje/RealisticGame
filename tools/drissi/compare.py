"""Design sheet crops (left) next to the renders (right)."""
import os, sys
sys.path[:0] = [os.environ.get("REFS", "/home/user/w")]
from PIL import Image
from crops import crop


def sheet(car, views, out, h=400):
    rows = []
    for v in views:
        fit = lambda im: im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        rows.append((fit(crop(car, v)), fit(Image.open(f"{out}/{car}_{v}.jpg"))))
    W = Image.new("RGB", (max(r.width + a.width for r, a in rows), h * len(rows)))
    for i, (r, a) in enumerate(rows):
        W.paste(r, (0, i * h)); W.paste(a, (r.width, i * h))
    W.thumbnail((1700, 1700))
    W.save(f"{out}/{car}_cmp.jpg", quality=90)


if __name__ == "__main__":
    sheet(sys.argv[1], sys.argv[2].split(","), sys.argv[3] if len(sys.argv) > 3 else "/home/user/w/out")
