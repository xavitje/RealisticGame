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


def band(n, lo, hi, poles=3):
    """Noise between lo and hi Hz, loudest sample 1."""
    x = rng.standard_normal(n + SR // 10)
    for _ in range(poles):
        x = lowpass(x, hi)
        x = x - lowpass(x, lo)
    return x[-n:] / np.abs(x[-n:]).max()


def punch(weight, snap):
    """A fist on a jacket (Rafi 26-12: the old sine boom sounded odd): the knuckles' dull smack, the body giving way under it, the
    cloth moving after. All noise, no note in it."""
    n = int(SR * 0.32)
    late = int(SR * 0.004)
    body = np.concatenate([np.zeros(late), band(n - late, 45, 170 * weight, 2) * env(n - late, 0.004, 0.045)])
    meat = band(n, 220, 750, 2) * env(n, 0.0015, 0.022)
    smack = band(n, 900, 2600 * snap, 2) * env(n, 0.0006, 0.009)
    cloth = band(n, 1800, 5500, 1) * env(n, 0.02, 0.06)
    return np.tanh(1.6 * (body + 0.75 * meat + 0.4 * smack + 0.05 * cloth))


def swish():
    """A sleeve through the air: a soft breath of noise that comes and goes, no whistle."""
    n = int(SR * 0.22)
    t = np.linspace(0, 1, n)
    return band(n, 250, 900, 2) * np.sin(np.pi * t ** 0.8) ** 2 + 0.25 * band(n, 1500, 4000, 1) * np.sin(np.pi * t) ** 4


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
    save("S_Punch1", punch(1.0, 1.0))
    save("S_Punch2", punch(0.85, 0.8))
    save("S_Swish", swish())
    save("S_BodyFall", fall())
    save("S_Lockpick", picks())
    for w in (punch(1.0, 1.0), punch(0.85, 0.8)):              # no single tone may stand out, and it is over quickly
        s = np.abs(np.fft.rfft(w)) ** 2
        assert s.max() < 0.12 * s.sum() and np.abs(w[int(0.25 * SR):]).max() < 0.05 * np.abs(w).max()
    print("ok")
