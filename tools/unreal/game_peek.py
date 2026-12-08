"""M0 diagnosis: start the Wijk as a separate game (-game), wait, grab the screen, then close it.
  python tools/unreal/game_peek.py [seconds] [out.png] [extra unreal arguments...]"""
import os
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
p = subprocess.Popen([UE, str(PROJ), os.environ.get("LAB_MAP", "/Game/Maps/Wijk"), "-game", "-windowed", "-ResX=1920", "-ResY=1080", "-nosplash",
                      f"-abslog={log}", *sys.argv[3:]])
sys.path.insert(0, str(ROOT / "tools" / "people"))
from run_ue import front  # noqa: E402
end = time.time() + wait
while time.time() < end:          # in the background the game runs at ~3 fps (memory: unreal-foreground)
    front(p.pid)
    time.sleep(5)


def grab_window(prefix="RealismLab"):
    """The game window itself, also when another window is in front (PrintWindow, full DirectX content)."""
    import ctypes
    import win32gui
    import win32ui
    from PIL import Image
    hits = []
    win32gui.EnumWindows(lambda h, _: hits.append(h) if win32gui.GetWindowText(h).startswith(prefix) else None, None)
    if not hits:
        return None
    h = hits[0]
    l, t, r, b = win32gui.GetClientRect(h)
    w, ht = r - l, b - t
    hdc = win32gui.GetWindowDC(h)
    src = win32ui.CreateDCFromHandle(hdc)
    mem = src.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(src, w, ht)
    mem.SelectObject(bmp)
    ctypes.windll.user32.PrintWindow(h, mem.GetSafeHdc(), 3)     # 1 client area + 2 render full content
    img = Image.frombuffer("RGB", (w, ht), bmp.GetBitmapBits(True), "raw", "BGRX", 0, 1)
    win32gui.DeleteObject(bmp.GetHandle())
    mem.DeleteDC()
    src.DeleteDC()
    win32gui.ReleaseDC(h, hdc)
    return img


img = grab_window()
(img or ImageGrab.grab()).save(out)
p.kill()
print(out, log, log.exists())
