"""Niveau 8: exposure check of the Play-test screenshots (Rafi, 28-11: first too dark, then far too bright).

Mean sRGB value (0-255) of each screenshot must lie between LO and HI, and at most CLIP % of the pixels may be
burnt out (all channels >= 250). A sunny Amsterdam street half in shade lands around 90-130 in our reference photos.
  python tools/life/check_exposure.py [screenshot.png ...]   (default: the newest 6 in RealismLab/Saved/Screenshots)
"""
import glob
import os
import sys

import numpy as np
from PIL import Image

LO, HI, CLIP = 70, 185, 3.0   # HI 185: Rafi approved sunlit views at 153-177 (28-11)
files = sys.argv[1:] or sorted(glob.glob("unreal/RealismLab/Saved/Screenshots/WindowsEditor/*.png"), key=os.path.getmtime)[-6:]
bad = 0
for f in files:
    a = np.asarray(Image.open(f).convert("RGB"), dtype=np.float32)
    mean = a.mean()
    clip = (a.min(axis=2) >= 250).mean() * 100
    ok = LO <= mean <= HI and clip <= CLIP
    bad += not ok
    print(f"{'ok  ' if ok else 'FOUT'} {os.path.basename(f)}: gemiddeld {mean:.0f} (doel {LO}-{HI}), uitgebrand {clip:.1f} %")
sys.exit(1 if bad else 0)
