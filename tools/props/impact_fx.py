"""Stap 19 (Rafi 14-12: "schieten op een muur doet niets"): per-surface bullet impacts, made here like combat_fx.py.
References (slow-motion hit footage, Modular Ballistics / SAPSdigi brick-plaster-glass sets): brick throws a reddish
dust puff and chips and leaves a chipped crater; plaster a light grey/white puff and a wider flaked rim; glass no
dust but a crack star and a bright tinkle.
  python tools/props/impact_fx.py   -> assets/props/combat_fx/impact/{T_Dust,T_GlassCrack}.png, S_Impact{Brick,Plaster,Glass}.wav
Import: python tools/unreal/run_ue.py impact_fx "Inslagen" "importeren" --cmd tools/unreal/import_impact_fx.py"""
import pathlib
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from combat_fx import SR, env, lowpass  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props" / "combat_fx" / "impact"
rng = np.random.default_rng(19)


def save(name, x):
    x = x / max(1e-6, np.abs(x).max()) * 0.9
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def sounds():
    n = int(SR * 0.35)
    noise = rng.standard_normal(n)
    hi = noise - lowpass(noise, 1500)            # crack: the high part of the noise
    save("S_ImpactBrick", 0.8 * lowpass(noise, 4000) * env(n, 0.0002, 0.025) + 0.5 * hi * env(n, 0.0001, 0.006)
         + 0.3 * lowpass(noise, 600) * env(n, 0.002, 0.08))          # thud and grit trickling down
    save("S_ImpactPlaster", 0.9 * lowpass(noise, 2500) * env(n, 0.0003, 0.03) + 0.4 * lowpass(noise, 400) * env(n, 0.003, 0.1))
    n = int(SR * 0.9)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    pings = sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * env(n, 0.0005, d) * a
                for f, d, a in ((3150, 0.18, 0.5), (4720, 0.12, 0.4), (6100, 0.09, 0.35), (2380, 0.25, 0.3)))
    shards = np.zeros(n)
    for _ in range(14):                          # small pieces landing after the hit
        k = int(rng.uniform(0.05, 0.7) * SR)
        m = int(0.015 * SR)
        shards[k:k + m] += rng.uniform(0.1, 0.35) * (rng.standard_normal(m) - lowpass(rng.standard_normal(m), 3000)) * env(m, 0.0001, 0.003)
    save("S_ImpactGlass", (noise - lowpass(noise, 2500)) * env(n, 0.0001, 0.02) + pings + shards)


def textures():
    S = 256
    # dust: a soft lumpy puff, white (tinted in the material), alpha = density
    y, x = np.mgrid[0:S, 0:S] / (S - 1) * 2 - 1
    r = np.sqrt(x * x + y * y)
    lump = np.array(Image.fromarray((rng.random((16, 16)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)) / 255
    a = np.clip((1 - r) * 1.4, 0, 1) ** 1.6 * (0.55 + 0.45 * lump)
    im = Image.new("RGBA", (S, S))
    im.putalpha(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)))
    im.paste((255, 255, 255), (0, 0, S, S), im.getchannel("A"))
    im.save(OUT / "T_Dust.png")
    # glass crack: radial cracks with a few rings, white lines on transparent, small hole
    S = 512
    c = S // 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    angles = np.sort(rng.uniform(0, 2 * np.pi, 11))
    ends = []
    for ang in angles:
        L = rng.uniform(0.55, 0.98) * c
        pts, p = [(c, c)], np.array([c, c], float)
        for s in range(1, 7):
            a2 = ang + rng.normal(0, 0.12)
            p = np.array([c, c]) + np.array([np.cos(a2), np.sin(a2)]) * L * s / 6
            pts.append(tuple(p))
        d.line(pts, fill=(235, 240, 245, 230), width=2)
        ends.append(pts)
    for ring in (0.18, 0.36, 0.6):               # concentric cracks between the spokes
        for i in range(len(ends)):
            if rng.random() < 0.7:
                p0, p1 = ends[i][int(ring * 6)], ends[(i + 1) % len(ends)][int(ring * 6)]
                d.line([p0, p1], fill=(230, 235, 240, 200), width=1)
    d.ellipse([c - 30, c - 30, c + 30, c + 30], fill=(250, 250, 250, 160))     # the crushed spot round the hole
    d.ellipse([c - 9, c - 9, c + 9, c + 9], fill=(10, 10, 12, 255))
    im.save(OUT / "T_GlassCrack.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sounds()
    textures()
    print("ok", sorted(p.name for p in OUT.iterdir()))
