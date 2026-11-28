"""Niveau 8 (mensen): copy the UEFN mannequin + walk/idle mocap from Epic's Game Animation Sample (and the MC Sample
pack Rafi added to that project) into MensenLab.

Usage: python tools/people/install_gasp.py [D:/GameAnimationSample]
The sample is a UE 5.8 project made from the launcher by Rafi; its assets live under /Game/Characters/UEFN_Mannequin and
are copied to the same /Game path, so every reference stays valid (only the folders the walk needs; 2.7 GB in total).
Epic content: may be used in Unreal Engine projects (see ATTRIBUTION.md). Not versioned (.gitignore).
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "D:/GameAnimationSample") / "Content" / "Characters" / "UEFN_Mannequin"
DST = ROOT / "unreal" / "MensenLab" / "Content" / "Characters" / "UEFN_Mannequin"
PARTS = ["Meshes", "Materials", "Textures", "Rigs", "Animations/Walk", "Animations/Idle"]

assert SRC.exists(), f"{SRC} missing: create the Game Animation Sample project from the Epic launcher"
for part in PARTS:
    shutil.copytree(SRC / part, DST / part, dirs_exist_ok=True)
assert (DST / "Animations" / "Walk" / "M_Relaxed_Walk_Loop_F.uasset").exists()
# MoCap Central's free MC Sample pack (wave, dances, emotes; own mannequin skeleton), which Fab only adds to a project:
# Rafi added it to the Game Animation Sample project. Copied whole (160 MB) to the same /Game/MC_Sample path.
mc = SRC.parents[1] / "MC_Sample"
if mc.exists():
    shutil.copytree(mc, DST.parents[1] / "MC_Sample", dirs_exist_ok=True)
    assert (DST.parents[1] / "MC_Sample" / "Animations" / "Idle" / "am_Stand_Wave_02_LHand.uasset").exists()
print("[mensen] GASP walk/idle + UEFN mannequin ->", DST)
