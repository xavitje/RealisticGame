"""Heist (Rafi 13-12): sounds for fist fights and stealth, made here like combat_fx.py (wav 48 kHz mono, no licence
questions): a two-note whistle (the distraction), punch thuds, an air swish, a body falling, lockpick clicks.
  python tools/props/melee_fx.py        -> assets/props/combat_fx/S_*.wav (import_combat_fx.py takes the whole folder)"""
import numpy as np

from combat_fx import SR, env, lowpass, rng, save


def whistle():
    """A short 'hey, over here' whistle: a rising note, a gap, a falling one; slight vibrato and breath noise."""
    out = []
    for f0, f1, dur in ((1500.0, 2300.0, 0.32), (None, None, 0.08), (2300.0, 1700.0, 0.45)):
        n = int(SR * dur)
        if f0 is None:
            out.append(np.zeros(n))
            continue
        t = np.arange(n) / SR
        f = f0 + (f1 - f0) * (t / dur) ** 0.6 + 18.0 * np.sin(2 * np.pi * 5.5 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        a = np.minimum(t / 0.03, 1.0) * np.minimum((dur - t) / 0.06, 1.0)
        tone = np.sin(ph) + 0.08 * np.sin(2 * ph)
        breath = lowpass(rng.standard_normal(n), 4000) * 0.12
        out.append((tone + breath) * a)
    return np.concatenate(out)


def thud(low, decay):
    n = int(SR * 0.35)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (low + 60 * np.exp(-t / 0.01)) * t) * env(n, 0.001, decay)
    slap = lowpass(rng.standard_normal(n), 2500) * env(n, 0.0005, 0.012)
    return body + 0.6 * slap


def swish():
    """Air past a fist: noise through a low-pass that opens and closes."""
    n = int(SR * 0.25)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    out = np.empty(n)
    acc = 0.0
    for i, v in enumerate(noise):
        a = np.exp(-2 * np.pi * (300 + 2500 * np.sin(np.pi * t[i] / t[-1])) / SR)
        acc = (1 - a) * v + a * acc
        out[i] = acc
    return out * np.sin(np.pi * t / t[-1])


def fall():
    """Body, then an arm and the head on the floor."""
    n = int(SR * 0.9)
    x = thud(55, 0.12)
    out = np.zeros(n)
    for at, g in ((0.0, 1.0), (0.18, 0.5), (0.33, 0.25)):
        k = int(at * SR)
        m = min(len(x), n - k)
        out[k:k + m] += g * x[:m]
    return out


def picks():
    n = int(SR * 1.6)
    out = np.zeros(n)
    m = int(SR * 0.02)
    for at in np.sort(rng.uniform(0.0, 1.5, 9)):
        k = int(at * SR)
        out[k:k + m] += lowpass(rng.standard_normal(m), 6000) * env(m, 0.0002, 0.002) * rng.uniform(0.4, 1.0)
    return out


if __name__ == "__main__":
    w = whistle()
    assert 0.8 < len(w) / SR < 0.9 and np.isfinite(w).all()
    save("S_Whistle", w)
    save("S_Punch1", thud(95, 0.05))
    save("S_Punch2", thud(80, 0.07))
    save("S_Swish", swish())
    save("S_BodyFall", fall())
    save("S_Lockpick", picks())
    print("ok")
