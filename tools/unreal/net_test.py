"""Game M1: online test on this PC. A dedicated server (no window, no video memory) runs the Wijk; N game clients join
it on 127.0.0.1, each takes a screenshot from inside the game (-LabShot) and the server log is checked for the joins.
  python tools/unreal/net_test.py [clients=2] [seconds=240]
Extra arguments: NET_SERVER_ARGS (e.g. "-LabEnemies=6"), NET_CLIENT_ARGS (e.g. "-LabGear=1 -LabFire=70"), NET_SHOT (s, 60)."""
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
UE = r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe"
PROJ = str(ROOT / "unreal" / "RealismLab" / "RealismLab.uproject")
LOGS = ROOT / "unreal" / "RealismLab" / "Saved" / "Logs"
n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
wait = float(sys.argv[2]) if len(sys.argv) > 2 else 240
procs = [subprocess.Popen([UE, PROJ, "/Game/Maps/Wijk", "-server", "-log", "-nosplash", "-nosteam", "-unattended", f"-abslog={LOGS / 'lab_net_server.log'}",
                          *os.environ.get("NET_SERVER_ARGS", "").split()])]
# wait until the server has the map loaded (±3.5 min as a dedicated server): clients that come earlier time out
t0 = time.time()
srv_log = LOGS / "lab_net_server.log"
while time.time() - t0 < 600:
    time.sleep(10)
    if srv_log.exists() and "Load map complete" in srv_log.read_text(encoding="utf-8", errors="replace"):
        break
print(f"[net] server ready after {time.time() - t0:.0f} s")
for i in range(n):
    shot = ROOT / "renders" / f"m1_net_client{i + 1}.png"
    shot.unlink(missing_ok=True)
    # small windows and low settings: two or more clients share one 8 GB card
    procs.append(subprocess.Popen([UE, PROJ, "127.0.0.1", "-game", "-windowed", "-ResX=1280", "-ResY=720", "-nosplash", "-nosteam",
                                   f"-abslog={LOGS / f'lab_net_client{i + 1}.log'}", f"-LabShot={os.environ.get('NET_SHOT', '60')}", f"-LabShotFile={shot.as_posix()}",
                                   *os.environ.get("NET_CLIENT_ARGS", "").split(),
                                   "-ExecCmds=sg.TextureQuality 0,sg.ShadowQuality 1,r.ScreenPercentage 50"]))
    time.sleep(20)
time.sleep(wait)
for p in procs:
    p.kill()
srv = (LOGS / "lab_net_server.log").read_text(encoding="utf-8", errors="replace")
joins = srv.count("Join succeeded")
crashes = sum((LOGS / f"lab_net_client{i + 1}.log").read_text(encoding="utf-8", errors="replace").count("GPU crash")
              for i in range(n) if (LOGS / f"lab_net_client{i + 1}.log").exists())
shots = [i + 1 for i in range(n) if (ROOT / "renders" / f"m1_net_client{i + 1}.png").exists()]
print(f"[net] clients {n}, joins {joins}, screenshots from clients {shots}, GPU crashes {crashes}")
