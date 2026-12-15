"""Police siren (Rafi 15-12): the Dutch two-tone horn, made here like combat_fx.py (no licence questions). Tones of the
Regeling optische en geluidssignalen 2009: low ~375 Hz, high ~500 Hz, evenly taking turns (0.5-5 Hz). Loops seamlessly.
  python tools/props/siren_fx.py        -> assets/props/combat_fx/S_Siren.wav, then tools/unreal/import_siren.py"""
import numpy as np

from combat_fx import SR, save

TONE = 0.48          # s per tone: whole periods of both, so the loop has no click


def siren():
    n = int(SR * TONE)
    t = np.arange(n) / SR
    edge = np.minimum(1.0, np.minimum(t, TONE - t) / 0.006)
    out = []
    for f in (375.0, 500.0):
        # a compressed-air horn: many harmonics, strongest around 1-2 kHz
        x = sum(np.exp(-((k * f - 1300.0) / 1500.0) ** 2) * np.sin(2 * np.pi * k * f * t + 0.7 * k * k) for k in range(1, 14))
        out.append(x / np.sqrt((x ** 2).mean()) * edge)
    x = np.concatenate(out)
    # the street answers: echoes off the facades, wrapped round so the loop stays closed
    return x + sum(g * np.roll(x, int(SR * s)) for s, g in ((0.031, 0.25), (0.067, 0.18), (0.113, 0.10)))


if __name__ == "__main__":
    s = siren()
    spec = np.abs(np.fft.rfft(s))
    hz = np.fft.rfftfreq(len(s), 1 / SR)
    assert len(s) == int(2 * TONE * SR) and abs(s[0] - s[-1]) < 0.2 * np.abs(s).max()
    assert all(spec[np.abs(hz - f) < 3].max() > 20 * np.median(spec) for f in (375, 500))
    save("S_Siren", s)
    print("ok", len(s) / SR, "s")
