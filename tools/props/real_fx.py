"""Real recordings (Rafi 15-12: "Geluiden A allemaal") -> game sounds in assets/props/combat_fx, replacing siren_fx.py and
splash_fx.py. Sources: assets/props_ext/geluid (assets/props_ext/LICENTIES.md), read with ffmpeg.
  python tools/props/real_fx.py        -> S_Siren, S_CarSplash, S_Swim, S_ChainGrip and S_ChainCut.wav, then tools/unreal/import_siren.py"""
import subprocess
from pathlib import Path

import numpy as np

from combat_fx import SR, save

SRC = Path(__file__).resolve().parents[2] / "assets/props_ext/geluid"


def read(name, rumble=60, speed=1.0):
    """The recording in mono without wind rumble (below rumble Hz); speed 0.5 = half as fast and an octave lower."""
    chain = f"highpass=f={rumble}:p=2,highpass=f={rumble}:p=2,asetrate={{}}*{speed}"
    rate = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate", "-of", "csv=p=0", str(SRC / name)], capture_output=True, check=True, text=True).stdout.strip()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(SRC / name), "-af", chain.format(rate), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def tone(x, hz, win=0.04):
    """How strong hz is in x over time (a sliding window)."""
    k = int(SR * win)
    z = np.cumsum(np.concatenate([[0], x * np.exp(-2j * np.pi * hz * np.arange(len(x)) / SR)]))
    return np.pad(np.abs(z[k:] - z[:-k]) / k, (k // 2, k - k // 2 - 1))


def loop(x, a, b, fade):
    """x[a:b] that repeats without a click: its end runs over into what came before a."""
    n = int(SR * fade)
    out = x[a:b].copy()
    r = np.linspace(0, 1, n)
    out[-n:] = out[-n:] * np.sqrt(1 - r) + x[a - n:a] * np.sqrt(r)
    return out


def siren():
    x = read("sirene_beeldengeluid.ogg")
    # one high and one low tone while the car is close and its pitch holds still: from switch to switch
    high = tone(x, 528) > tone(x, 406)
    up = np.flatnonzero(high[1:] & ~high[:-1]) + 1
    a = up[np.argmin(abs(up - 12.17 * SR))]
    b = up[np.argmin(abs(up - 13.57 * SR))]
    # the car comes closer: the same loudness throughout
    k = int(SR * 0.25)
    power = np.convolve(x[a - k:b + k] ** 2, np.ones(k) / k, "same")
    y = x[a - k:b + k] / np.sqrt(power)
    s = loop(y, k, k + b - a, 0.012)
    assert 1.2 < len(s) / SR < 1.6, len(s) / SR
    half = [np.argmax(np.abs(np.fft.rfft(p, SR))[300:700]) + 300 for p in (s[:int(0.45 * SR)], s[int(0.75 * SR):int(1.2 * SR)])]
    assert abs(half[0] - 528) < 12 and abs(half[1] - 406) < 12, half
    save("S_Siren", s)
    print("siren", round(len(s) / SR, 2), "s, tones", half)


def level(x):
    return np.sqrt((x ** 2).mean())


def car_splash():
    """Someone jumping into a harbour, slowed down and stacked: a car's weight. Then the air gurgling out of it as it sinks
    (ALabCar::InWater: ~9 s), thick while it fills up and dying away."""
    n = int(SR * 11.0)
    out = np.zeros(n)
    for speed, late, gain in ((0.8, 0.0, 0.5), (0.5, 0.02, 1.0), (0.33, 0.05, 0.9), (0.6, 0.45, 0.35)):
        x = read("plons_blaukreuz.wav", 40, speed)
        hit = int(np.argmax(np.abs(x)))                            # the splash is the loudest moment of the recording
        x = x[hit - int(0.12 / speed * SR):hit + int(1.3 / speed * SR)]
        t = np.arange(len(x)) / SR * speed
        x = x * np.clip(t / 0.06, 0, 1) * np.exp(-np.maximum(0, t - 0.5) / 0.25)      # the harbour's own noise fades with it
        i = int(late * SR) + int((0.12 / 0.33 - 0.12 / speed) * SR)                   # all hit the water together
        out[i:i + len(x)] += gain * x[:n - i] / np.abs(x).max()
    b = read("borrelen_breiti.wav", 60, 0.6)
    k = int(SR * 0.1)
    loud = np.convolve(b ** 2, np.ones(k) / k, "same") > 10 ** (-36 / 10)             # only the gulps, not the waiting in between
    edge = np.flatnonzero(np.diff(np.concatenate([[0], loud.astype(int), [0]])))
    gulps = [b[s:e] for s, e in zip(edge[::2], edge[1::2]) if e - s > 0.15 * SR]
    rng = np.random.default_rng(15)
    air = np.zeros(n + 10 * SR)
    at = 0.7
    while at < 10.0:
        g = gulps[rng.integers(len(gulps))][:int(2.5 * SR)]
        f = min(len(g) // 2, int(0.04 * SR))
        w = np.ones(len(g))
        w[:f], w[-f:] = np.linspace(0, 1, f), np.linspace(1, 0, f)
        i = int(at * SR)
        air[i:i + len(g)] += g * w / level(g)
        at += len(g) / SR * rng.uniform(0.3, 0.6)                                     # they overlap: more than one way out
    t = np.arange(n) / SR
    air = air[:n] * np.interp(t, [0.6, 2.0, 5.0, 8.5, 10.8, 11.0], [0.0, 0.8, 1.0, 0.6, 0.05, 0.0])
    out = out / np.abs(out).max() + 0.09 * air
    out = out[int(0.3 * SR):] * np.minimum(1, np.arange(n - int(0.3 * SR)) / (0.01 * SR))      # it sounds when the car hits, not 0.36 s later
    rms = [level(out[int(a * SR):int(b * SR)]) for a, b in ((0, 0.7), (4, 6), (10.3, 10.7))]
    assert rms[0] > 1.5 * rms[1] > 3 * rms[2] and abs(out[-1]) < 1e-3, rms
    save("S_CarSplash", out)
    print("car splash 10.7 s, splash / gurgling / end", [round(float(r), 3) for r in rms], len(gulps), "gulps")


def swim():
    """Four breaststrokes (~1.45 s each), from the quiet before the first to the quiet after the last."""
    x = read("zwemmen_antoniodeluca.wav", 120)
    s = loop(x, int(186.05 * SR), int(191.95 * SR), 0.15)
    save("S_Swim", s)
    print("swim", round(len(s) / SR, 2), "s, jump at the seam", round(abs(s[0] - s[-1]) / level(s), 2))


def chain():
    """Bolt cutters on a lock: 2.8 s of setting the jaws, and apart from that the snap (so a cut broken off stays silent)."""
    x = read("betonschaar_schots.wav")
    i = int(SR * 2.0) + int(np.argmax(np.abs(x[int(SR * 2.0):int(SR * 2.3)]) > 0.3))      # the snap starts here
    f = int(SR * 0.08)
    a, b = x[int(SR * 0.6):i - f].copy(), x[int(SR * 4.1):int(SR * 5.08)].copy()
    for y in (a, b):
        y[:f] *= np.linspace(0, 1, f)
        y[-f:] *= np.linspace(1, 0, f)
    save("S_ChainGrip", np.concatenate([b, a, b[:int(SR * 0.4)] * np.linspace(1, 0, int(SR * 0.4))]))
    cut = x[i - int(SR * 0.005):int(SR * 4.1)].copy()
    cut[-f:] *= np.linspace(1, 0, f)
    save("S_ChainCut", cut)
    print("chain: snap at", round(i / SR, 3), "s, cut", round(len(cut) / SR, 2), "s")


if __name__ == "__main__":
    siren()
    car_splash()
    swim()
    chain()
