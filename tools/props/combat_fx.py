"""Game M2: sounds and textures for shooting, made here (no license questions): gunshots, dry fire, reload clicks,
impacts (wav, 48 kHz mono) and a bullet-hole and muzzle-flash texture (png).
  python tools/props/combat_fx.py        -> assets/props/combat_fx/*.wav|png
Import: python tools/unreal/run_ue.py sfx "Sfx" "importeren" --cmd tools/unreal/import_combat_fx.py --timeout 900"""
import pathlib
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = pathlib.Path(__file__).resolve().parents[2] / "assets" / "props" / "combat_fx"
SR = 48000
rng = np.random.default_rng(7)


def lowpass(x, cut):
    """One-pole low-pass, cut in Hz."""
    a = np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(t / max(attack, 1e-5), 1.0) * np.exp(-t / decay)


def echo(x, delays, gains):
    """Street reflections: a few delayed, darker copies (gracht walls)."""
    out = np.concatenate([x, np.zeros(int(SR * 1.2))])
    for d, g in zip(delays, gains):
        k = int(d * SR)
        out[k:k + len(x)] += g * lowpass(x, 2500)
    return out


def shot(length, crack_cut, body_cut, thump_hz, decay, tail):
    n = int(SR * length)
    noise = rng.standard_normal(n)
    crack = lowpass(noise, crack_cut) * env(n, 0.0002, 0.006) * 1.6
    body = lowpass(noise, body_cut) * env(n, 0.001, decay)
    t = np.arange(n) / SR
    thump = np.sin(2 * np.pi * thump_hz * t * (1 - 0.4 * t)) * env(n, 0.001, decay * 0.8)
    x = crack + body + 0.8 * thump
    return echo(x, [0.045, 0.11, 0.23, 0.41], [0.35 * tail, 0.25 * tail, 0.15 * tail, 0.08 * tail])


def click(f, decay=0.004, level=0.7):
    n = int(SR * 0.08)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) + 0.6 * lowpass(rng.standard_normal(n), 6000)) * env(n, 0.0001, decay)
    return level * x


def seq(parts, length):
    """parts: [(time s, samples)] mixed into one clip."""
    out = np.zeros(int(SR * length))
    for at, x in parts:
        k = int(at * SR)
        m = min(len(x), len(out) - k)
        out[k:k + m] += x[:m]
    return out


def save(name, x):
    x = x / max(1e-6, np.abs(x).max()) * 0.9
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def textures():
    # bullet hole in brick/stone: dark core, chipped rim, light dust ring (decal: rgb + alpha)
    s = 256
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s / 2
    for i in range(70):                       # chips around the hole
        a = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(40, 100)
        w = rng.uniform(6, 18)
        x, y = c + r * np.cos(a), c + r * np.sin(a)
        g = int(rng.uniform(150, 200))
        d.ellipse([x - w, y - w, x + w, y + w], fill=(g, g - 8, g - 18, int(rng.uniform(60, 140))))
    d.ellipse([c - 48, c - 48, c + 48, c + 48], fill=(85, 75, 66, 240))     # broken surface
    d.ellipse([c - 28, c - 28, c + 28, c + 28], fill=(12, 10, 9, 255))      # the hole
    im = im.filter(ImageFilter.GaussianBlur(1.5))
    im.save(OUT / "T_BulletHole.png")
    # muzzle flash: a hot core with four uneven spikes (additive, rgb only)
    im = Image.new("RGB", (s, s), (0, 0, 0))
    d = ImageDraw.Draw(im)
    for k in range(4):
        a = k * np.pi / 2 + rng.uniform(-0.2, 0.2)
        L = rng.uniform(70, 120)
        p = [(c + L * np.cos(a), c + L * np.sin(a)), (c + 14 * np.cos(a + 1.4), c + 14 * np.sin(a + 1.4)),
             (c + 14 * np.cos(a - 1.4), c + 14 * np.sin(a - 1.4))]
        d.polygon(p, fill=(255, 150, 50))
    im = im.filter(ImageFilter.GaussianBlur(6))
    d = ImageDraw.Draw(im)
    d.ellipse([c - 26, c - 26, c + 26, c + 26], fill=(255, 230, 170))
    im = im.filter(ImageFilter.GaussianBlur(5))
    im.save(OUT / "T_MuzzleFlash.png")


if __name__ == "__main__":
    save("S_RifleShot", shot(0.5, 9000, 2200, 70, 0.07, 1.0))
    save("S_PistolShot", shot(0.4, 7000, 1800, 95, 0.05, 0.8))
    save("S_DryFire", click(2600, 0.003))
    save("S_RifleReload", seq([(0.15, click(1400, 0.006)), (0.25, click(900, 0.01, 0.5)),
                               (1.1, click(700, 0.012)), (1.15, click(1600, 0.005)),
                               (1.7, click(1200, 0.006)), (1.78, click(2100, 0.004))], 2.2))
    save("S_PistolReload", seq([(0.1, click(1500, 0.005)), (0.8, click(800, 0.01)), (0.85, click(1800, 0.004)),
                                (1.25, click(2200, 0.004))], 1.6))
    n = int(SR * 0.25)
    save("S_ImpactStone", lowpass(rng.standard_normal(n), 3500) * env(n, 0.0002, 0.02))
    save("S_ImpactFlesh", lowpass(rng.standard_normal(n), 900) * env(n, 0.001, 0.03))
    textures()
    print("ok", sorted(p.name for p in OUT.iterdir()))
