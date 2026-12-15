"""A car hits the canal and sinks (Rafi 15-12), made here like siren_fx.py (no licence questions): the slap and the spray,
then the air bubbling out of the car, thick while it fills up and dying away when it is gone (ALabCar::InWater: ~9 s).
  python tools/props/splash_fx.py        -> assets/props/combat_fx/S_CarSplash.wav, then tools/unreal/import_siren.py"""
import numpy as np

from combat_fx import SR, lowpass, save

LENGTH = 11.0


def splash():
    rng = np.random.default_rng(15)
    n = int(SR * LENGTH)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    out = 1.6 * np.sin(2 * np.pi * (55 * t + 18 * (1 - np.exp(-t / 0.08)) * 0.08)) * np.exp(-t / 0.16)      # the car's weight
    low = lowpass(noise, 900.0)
    out += 0.9 * low / low.std() * np.minimum(1, t / 0.006) * np.exp(-t / 0.28)                             # the slap
    spray = noise - lowpass(noise, 1500.0)
    spray = lowpass(spray, 7000.0)
    out += 0.35 * spray / spray.std() * np.minimum(1, t / 0.12) * np.exp(-np.maximum(0, t - 0.12) / 0.75)   # drops raining back
    # bubbles: each a short sine that rises in pitch as it nears the surface (3 m / radius in mm = kHz)
    at = 0.35
    while at < LENGTH - 0.6:
        much = np.interp(at, [0.3, 1.5, 5.0, 8.5, 10.4], [0.5, 0.7, 1.0, 0.8, 0.05])
        at += rng.exponential(1 / (45 * much))
        f0, dur = np.exp(rng.uniform(np.log(140), np.log(900))), rng.uniform(0.03, 0.12)
        m, i = int(SR * dur * 3), int(SR * at)
        b = np.arange(min(m, n - i)) / SR
        if len(b):
            out[i:i + len(b)] += 0.5 * much * rng.uniform(0.2, 1) * (200 / f0) ** 0.3 * np.sin(2 * np.pi * f0 * (b + 0.9 * b * b / dur)) * np.minimum(1, b / 0.003) * np.exp(-b / dur * 1.6)
    return out * np.minimum(1, (LENGTH - t) / 0.8)


if __name__ == "__main__":
    s = splash()
    rms = [np.sqrt((s[int(a * SR):int(b * SR)] ** 2).mean()) for a, b in ((0, 0.4), (4, 6), (10.4, 11))]
    assert np.isfinite(s).all() and rms[0] > 2 * rms[1] > 4 * rms[2] > 0 and abs(s[-1]) < 1e-3, rms
    save("S_CarSplash", s)
    print("ok", len(s) / SR, "s, loudness splash/bubbles/end", [round(r, 2) for r in rms])
