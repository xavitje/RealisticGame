"""M0 diagnosis: start the Wijk as a separate game (-game), wait, grab the screen, then close it.
  python tools/unreal/game_peek.py [seconds] [out.png] [extra unreal arguments...]"""
import pathlib
import subprocess
import sys
import time

from PIL import ImageGrab

ROOT = pathlib.Path(__file__).resolve().parents[2]
UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
PROJ = ROOT / "unreal" / "RealismLab" / "RealismLab.uproject"
wait = float(sys.argv[1]) if len(sys.argv) > 1 else 120
out = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / "renders" / "m0_game_peek.png")
log = ROOT / "unreal" / "RealismLab" / "Saved" / "Logs" / "lab_game_peek.log"
p = subprocess.Popen([UE, str(PROJ), "/Game/Maps/Wijk", "-game", "-windowed", "-ResX=1920", "-ResY=1080", "-nosplash",
                      f"-abslog={log}", *sys.argv[3:]])
time.sleep(wait)
ImageGrab.grab().save(out)
p.kill()
print(out, log, log.exists())
