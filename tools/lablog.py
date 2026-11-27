"""Activity log for the lab (Rafi, niveau 7: "every activity with a description and the exact start and end time").

Usage (shell):
  python tools/lablog.py start ID "title" "description"     -> logs the start time
  python tools/lablog.py end ID ["result / note"]             -> logs the end time and the duration
  python tools/lablog.py note "text"                          -> a timestamped note (a finding, a mistake, a decision)
  python tools/lablog.py run ID "title" "description" -- cmd args...   -> start, run the command, end (with exit code)
Writes docs/niveau7_logboek.jsonl (the raw log, one event per line) and regenerates docs/niveau7_logboek.md (a table
per activity: start, end, duration, description, result) after every event. Times are local (Europe/Amsterdam).
"""
import datetime
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "docs" / "niveau7_logboek.jsonl"
MD = ROOT / "docs" / "niveau7_logboek.md"


def now():
    return datetime.datetime.now().astimezone()


def append(ev):
    RAW.parent.mkdir(parents=True, exist_ok=True)
    with RAW.open("a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    render()


def render():
    evs = [json.loads(line) for line in RAW.read_text(encoding="utf-8").splitlines() if line.strip()]
    acts, order, notes, cur = {}, [], [], {}
    for e in evs:
        if e["type"] == "start":       # an id can be started again (a retry): every start is its own row
            k = f"{e['id']}#{sum(1 for o in order if o.split('#')[0] == e['id'])}"
            if e["id"] in cur and acts[cur[e["id"]]]["end"] is None:   # the earlier try never ended: it was stopped
                acts[cur[e["id"]]]["end"] = e["time"]
                acts[cur[e["id"]]]["result"] = "afgebroken (opnieuw gestart)"
            acts[k] = dict(e, end=None, result="")
            order.append(k)
            cur[e["id"]] = k
        elif e["type"] == "end" and e["id"] in cur:
            acts[cur[e["id"]]]["end"] = e["time"]
            acts[cur[e["id"]]]["result"] = e.get("result", "")
        elif e["type"] == "note":
            notes.append(e)
    t = lambda s: datetime.datetime.fromisoformat(s)  # noqa: E731
    lines = ["# Niveau 7 – logboek versie 1", "",
             "Automatisch bijgehouden door `tools/lablog.py` (ruwe data: `niveau7_logboek.jsonl`). Tijden in lokale tijd.",
             "", "| # | Activiteit | Begin | Eind | Duur | Beschrijving | Resultaat |", "|---|---|---|---|---|---|---|"]
    total = datetime.timedelta()
    for i, k in enumerate(order, 1):
        a = acts[k]
        b = t(a["time"])
        if a["end"]:
            d = t(a["end"]) - b
            total += d
            dur = str(d).split(".")[0]
            end = t(a["end"]).strftime("%d-%m %H:%M:%S")
        else:
            dur, end = "loopt", "–"
        lines.append(f"| {i} | {a['title']} | {b.strftime('%d-%m %H:%M:%S')} | {end} | {dur} | {a['desc']} | {a['result']} |")
    lines += ["", f"Totaal gelogde activiteitstijd: {str(total).split('.')[0]}", ""]
    if notes:
        lines += ["## Notities (vondsten, fouten, beslissingen)", ""]
        lines += [f"- **{t(n['time']).strftime('%d-%m %H:%M:%S')}** {n['text']}" for n in notes]
    MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    a = sys.argv[1:]
    if a[0] == "start":
        append(dict(type="start", id=a[1], title=a[2], desc=a[3] if len(a) > 3 else "", time=now().isoformat()))
    elif a[0] == "end":
        append(dict(type="end", id=a[1], result=a[2] if len(a) > 2 else "", time=now().isoformat()))
    elif a[0] == "note":
        append(dict(type="note", text=a[1], time=now().isoformat()))
    elif a[0] == "run":
        i = a.index("--")
        append(dict(type="start", id=a[1], title=a[2], desc=a[3] if i > 3 else "", time=now().isoformat()))
        rc = subprocess.call(a[i + 1:])
        append(dict(type="end", id=a[1], result=f"exitcode {rc}", time=now().isoformat()))
        sys.exit(rc)


if __name__ == "__main__":
    main()
