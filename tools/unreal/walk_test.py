"""Walk test in the game (-game) on the Wereld: per spot the player is put just above the ground (-LabTeleport, after
20 s, falling as from a jump), keeps running forward (-LabRun) and logs height, movement mode and the actor under the
feet every 2 s (-LabDebugSwim); a screenshot at 40 s. A spot passes when the player lands and stays on a tile
(mode 1 = walking) instead of falling on (mode 3 with z dropping) or swimming.
  python tools/unreal/walk_test.py [spot,...]       (LAB_UEPROJ = the project dir; one game at a time, ~70 s a spot)
The uncooked game runs at ~1 fps for its first ~60 s (World Partition loading): a shot in that minute shows coarse Nanite
clusters (big coloured shards on facades, 07-12), not broken tiles. For a look shot: LAB_WALK_RUN=0 LAB_WALK_SHOT=100.
"""
import os
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "people"))
from run_ue import front  # noqa: E402  (a game window in the background keeps Nanite at its coarsest: wedge facades)

UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
PROJ = pathlib.Path(os.environ.get("LAB_UEPROJ", pathlib.Path(__file__).resolve().parents[2] / "unreal" / "RealismLab"))
UPROJ = next(PROJ.glob("*.uproject"))
# name: (x, y, ground z cm) in stadsplan metres (UE x = 100 x, UE y = -100 y), ground from the collision probe of 07-12
SPOTS = dict(stad2_binnenstad=(50.0, 550.0, 3), stad2_nieuwbouw=(-1350.0, -950.0, 12), stad_oud=(-950.0, -950.0, 0),
             polder_weg=(678.3, -1650.0, 60), polder_wei=(-650.0, -3150.0, 18), gracht=(-1150.0, -850.0, 0),
             polder_gras=(-3150.0, 150.0, 18),     # the gras_v2 pasture view; 07-12 the player fell through there (streaming)
             bedr_a=(623.0, -639.6, 0), bedr_b=(831.8, -628.6, 0), bedr_c=(822.9, -458.9, 0))   # 09-12: Rafi swam on the bedrijventerrein


def run(name, x, y, gz):
    log = PROJ / "Saved" / "Logs" / f"lab_walk_{name}.log"
    shot = f"walk_{name}{os.environ.get('LAB_WALK_TAG', '')}.png"
    drop = float(os.environ.get("LAB_WALK_DROP", 150))   # cm above the ground; high = time to stream in while falling
    tele = f"{x * 100:.0f}_{-y * 100:.0f}_{gz + drop:.0f}"
    cmd = [UE, str(UPROJ), "/Game/Maps/Wereld", "-game", "-windowed", "-ResX=1280", "-ResY=720", "-nosplash",
           "-LabNoMenu", f"-LabTeleport={tele}", *(["-LabRun"] if os.environ.get("LAB_WALK_RUN", "1") == "1" else []), "-LabDebugSwim", f"-LabShot={os.environ.get('LAB_WALK_SHOT', 40)}", f"-LabShotFile={shot}",
           "-dpcvars=r.Nanite.Streaming.StreamingPoolSize=" + os.environ.get("LAB_WALK_POOL", "1536") + os.environ.get("LAB_WALK_CVARS", ""), f"-abslog={log}"]
    if os.environ.get("LAB_WALK_EXEC"):          # e.g. "stat unit": the overlay lands in the screenshot (fps in the game)
        cmd.append(f"-ExecCmds={os.environ['LAB_WALK_EXEC']}")
    p = subprocess.Popen(cmd)
    t0 = time.time()
    while time.time() - t0 < 240:
        time.sleep(5)
        front(p.pid)
        if log.exists() and "[lab] screenshot walk_" in log.read_text(encoding="utf-8", errors="ignore"):
            time.sleep(8)       # a few more 2 s samples after the shot
            break
    p.kill()
    p.wait()
    txt = log.read_text(encoding="utf-8", errors="ignore") if log.exists() else ""
    rows = re.findall(r"\[swim\] at z (-?\d+), mode (\d+), vel z (-?\d+)", txt)
    under = re.findall(r"standing on (\S+) / \S+ mesh (\S+)", txt)[-1:]
    swam = "in the water" in txt
    after = rows[-6:]
    ok = bool(after) and not swam and all(m == "1" for _, m, _ in after[-3:]) and int(after[-1][0]) > gz - 300
    print(f"[walk] {name}: tele {tele}, last samples {after}, swim {swam}, under {under} -> {'OK' if ok else 'CHECK'}")
    return ok


if __name__ == "__main__":
    names = sys.argv[1].split(",") if len(sys.argv) > 1 else list(SPOTS)
    res = {n: run(n, *SPOTS[n]) for n in names}
    print("[walk] done", res)
