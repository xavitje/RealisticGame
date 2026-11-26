"""Download CC0 HDRIs from Poly Haven into assets/hdri/ (idempotent).

Usage: python tools/fetch_assets.py [--4k] [ids...]
Writes <id>_<res>.exr plus <id>.json (name, url, authors, license) for ATTRIBUTION.md.
"""
import argparse
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "hdri"
DEFAULT_IDS = [
    "kloofendal_48d_partly_cloudy_puresky",  # sunny: hard shadow test
    "kloofendal_overcast_puresky",           # overcast: soft light test
]
UA = {"User-Agent": "realism-lab-fetch/1.0"}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def download(url, dest):
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.replace(dest)  # only a complete file gets the final name


def fetch(asset_id, res):
    dest = OUT / f"{asset_id}_{res}.exr"
    meta_path = OUT / f"{asset_id}.json"
    if dest.exists() and meta_path.exists():
        print(f"skip   {dest.name} (exists)")
        return
    files = get_json(f"https://api.polyhaven.com/files/{asset_id}")
    info = get_json(f"https://api.polyhaven.com/info/{asset_id}")
    entry = files["hdri"][res]["exr"]
    if not dest.exists():
        print(f"fetch  {entry['url']}")
        download(entry["url"], dest)
        if dest.stat().st_size != entry["size"]:
            dest.unlink()
            raise RuntimeError(f"size mismatch for {asset_id}")
    meta = {
        "id": asset_id,
        "name": info.get("name", asset_id),
        "page": f"https://polyhaven.com/a/{asset_id}",
        "file_url": entry["url"],
        "authors": list(info.get("authors", {}).keys()),
        "license": "CC0",
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"ok     {dest.name}  by {', '.join(meta['authors'])}  (CC0)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", default=DEFAULT_IDS)
    ap.add_argument("--4k", dest="res4k", action="store_true", help="also fetch 4k versions")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for asset_id in a.ids:
        fetch(asset_id, "2k")
        if a.res4k:
            fetch(asset_id, "4k")


if __name__ == "__main__":
    main()
