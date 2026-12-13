"""Public-domain old masters from Wikimedia Commons for the museum (heist step 3): the canvases of the procedural
frames become real paintings, and the stealable ones are separate loot actors. Only files Commons marks as public
domain are kept; a credits.json goes next to the images (title, artist, licence, source page).

  python tools/props/fetch_paintings.py [--per 3] [--width 1600]
Writes assets/museum_props/schilderijen/<slug>.jpg + credits.json.
"""
import argparse
import json
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "museum_props" / "schilderijen"
API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "LabMuseumProps/1.0 (offline game asset fetch)"}
# Dutch / Flemish golden age, as a city museum on a canal would show; Google Art Project scans are big and clean
QUERIES = ["Vermeer Google Art Project", "Rembrandt portrait Google Art Project", "Frans Hals portrait Google Art Project",
           "Ruisdael landscape Google Art Project", "Hobbema Google Art Project", "Pieter de Hooch Google Art Project",
           "Jan Steen Google Art Project", "Aelbert Cuyp Google Art Project", "Willem van de Velde ships Google Art Project",
           "Ferdinand Bol portrait Google Art Project", "Gerard ter Borch Google Art Project", "Hendrick Avercamp winter"]


def get(url, tries=6):
    """GET with backoff: Commons answers 429 to bursts (shared egress addresses get throttled)."""
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1:
                raise
            time.sleep(20 * (k + 1))


def api(**kw):
    kw.update(format="json")
    time.sleep(3.0)
    return json.loads(get(API + "?" + urllib.parse.urlencode(kw)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=3)
    ap.add_argument("--width", type=int, default=1600)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    credits = []
    seen = set()
    for q in QUERIES:
        res = api(action="query", generator="search", gsrsearch=f"filetype:bitmap {q}", gsrnamespace=6, gsrlimit=12,
                  prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=a.width)
        pages = sorted(res.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
        got = 0
        for p in pages:
            ii = (p.get("imageinfo") or [{}])[0]
            md = ii.get("extmetadata", {})
            lic = md.get("LicenseShortName", {}).get("value", "")
            if "public domain" not in lic.lower() or ii.get("width", 0) < 1500 or p["title"] in seen:
                continue
            artist = re.sub("<[^>]+>", "", md.get("Artist", {}).get("value", "")).strip()
            slug = re.sub(r"[^a-z0-9]+", "_", p["title"][5:].rsplit(".", 1)[0].lower())[:60].strip("_")
            dst = OUT / f"{slug}.jpg"
            if not dst.exists():
                dst.write_bytes(get(ii["thumburl"]))
                time.sleep(3.0)
            seen.add(p["title"])
            credits.append(dict(file=dst.name, title=p["title"][5:], artist=artist[:120], licence=lic,
                                source=ii.get("descriptionurl"), width=ii["width"], height=ii["height"]))
            got += 1
            print(f"[schilderij] {dst.name}  ({ii['width']}x{ii['height']}, {lic})", flush=True)
            if got >= a.per:
                break
    (OUT / "credits.json").write_text(json.dumps(credits, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[schilderij] {len(credits)} paintings -> {OUT}")


if __name__ == "__main__":
    main()
