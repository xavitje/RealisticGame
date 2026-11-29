"""Median thread times and the biggest exclusive stats of the newest Unreal csvprofile (Saved/Profiling/CSV)."""
import csv
import pathlib
import statistics as st
import sys

d = pathlib.Path(__file__).resolve().parents[2] / "unreal" / "RealismLab" / "Saved" / "Profiling" / "CSV"
f = sys.argv[1] if len(sys.argv) > 1 else max(d.glob("*.csv"), key=lambda p: p.stat().st_mtime)
r = list(csv.reader(open(f)))
h, rows = r[0], []
for x in r[1:]:
    try:
        rows.append([float(v) if v else 0.0 for v in x[:len(h)]])
    except ValueError:
        pass
col = lambda i: [x[i] for x in rows if len(x) > i]   # noqa: E731
print(f, len(rows), "frames")
for k in ("FrameTime", "GameThreadTime", "RenderThreadTime", "RHIThreadTime", "GPUTime"):
    if k in h:
        print(k, round(st.median(col(h.index(k))), 1))
top = sorted(((st.mean(col(i)), h[i]) for i in range(len(h)) if h[i].startswith("Exclusive/")), reverse=True)[:15]
for m, n in top:
    print(round(m, 2), n)
