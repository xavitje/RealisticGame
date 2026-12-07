"""Download CC0 assets (idempotent): Poly Haven HDRIs/textures and CC0 Wikimedia Commons reference photos.

Usage: python tools/fetch_assets.py [--4k] [ids...]          HDRIs -> assets/hdri/
       python tools/fetch_assets.py --tex ID [--res 2k]       PBR texture -> assets/textures/<id>/
       python tools/fetch_assets.py --model ID [ID ...]       model .blend + textures -> assets/models/<id>/
         (zee pier armour rock: boulder_01 namaqualand_boulder_02 namaqualand_boulder_04 namaqualand_boulder_05 rock_07)
       python tools/fetch_assets.py --ref "File:Name.jpg"     CC0 photo -> refs/ (refuses anything not CC0)
       python tools/fetch_assets.py --acg Grass004 --size 2   ambientCG CC0 texture (size in m) -> assets/textures/<id>/
Each download gets a .json (name, url, authors, license) for ATTRIBUTION.md.
"""
import argparse
import json
import pathlib
import urllib.parse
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


TEX_MAPS = {"Diffuse": "diff", "Rough": "rough", "nor_gl": "nor_gl", "AO": "ao", "Displacement": "disp"}


def fetch_texture(asset_id, res):
    out = ROOT / "assets" / "textures" / asset_id
    out.mkdir(parents=True, exist_ok=True)
    files = get_json(f"https://api.polyhaven.com/files/{asset_id}")
    info = get_json(f"https://api.polyhaven.com/info/{asset_id}")
    for key, short in TEX_MAPS.items():
        entry = files[key][res]["png" if short in ("disp",) else "jpg"]  # 16-bit png keeps height smooth
        dest = out / f"{asset_id}_{short}_{res}{pathlib.Path(entry['url']).suffix}"
        if dest.exists():
            print(f"skip   {dest.name} (exists)")
            continue
        print(f"fetch  {entry['url']}")
        download(entry["url"], dest)
        if dest.stat().st_size != entry["size"]:
            dest.unlink()
            raise RuntimeError(f"size mismatch for {dest.name}")
    meta = {"id": asset_id, "name": info.get("name", asset_id), "page": f"https://polyhaven.com/a/{asset_id}",
            "authors": list(info.get("authors", {}).keys()), "real_size_cm": info.get("dimensions"),
            "license": "CC0"}
    (out / f"{asset_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"ok     texture {asset_id} by {', '.join(meta['authors'])} (CC0)")


def fetch_model(asset_id, res):
    """Poly Haven model as a .blend with its textures (Blender sets up alpha, dry variant etc.) -> assets/models/<id>/."""
    out = ROOT / "assets" / "models" / asset_id
    files = get_json(f"https://api.polyhaven.com/files/{asset_id}")
    info = get_json(f"https://api.polyhaven.com/info/{asset_id}")
    entry = files["blend"][res]["blend"]
    todo = [(entry["url"], out / pathlib.Path(entry["url"]).name, entry["size"])]
    todo += [(v["url"], out / k, v["size"]) for k, v in entry["include"].items()]
    for url, dest, size in todo:
        if dest.exists() and dest.stat().st_size == size:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"fetch  {url}")
        download(url, dest)
        if dest.stat().st_size != size:
            dest.unlink()
            raise RuntimeError(f"size mismatch for {dest.name}")
    meta = {"id": asset_id, "name": info.get("name", asset_id), "page": f"https://polyhaven.com/a/{asset_id}",
            "authors": list(info.get("authors", {}).keys()), "real_size_cm": info.get("dimensions"),
            "license": "CC0"}
    (out / f"{asset_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"ok     model {asset_id} by {', '.join(meta['authors'])} (CC0)")


ACG_MAPS = {"Color": "diff", "Roughness": "rough", "NormalGL": "nor_gl", "AmbientOcclusion": "ao", "Displacement": "disp"}


def fetch_acg(asset_id, res, size_m):
    """ambientCG (CC0) zip, renamed to the Poly Haven layout matlib.texture_set reads. ambientCG gives no real size."""
    import io
    import zipfile
    out = ROOT / "assets" / "textures" / asset_id
    out.mkdir(parents=True, exist_ok=True)
    url = f"https://ambientcg.com/get?file={asset_id}_{res.upper()}-JPG.zip"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))
    got = set()
    for n in z.namelist():
        for key, short in ACG_MAPS.items():
            if n.endswith(f"_{key}.jpg") or n.endswith(f"_{key}.png"):
                (out / f"{asset_id}_{short}_{res}{pathlib.Path(n).suffix}").write_bytes(z.read(n))
                got.add(short)
    if "ao" not in got:   # some ambientCG sets have no AO: a white one keeps texture_set's five maps
        from PIL import Image
        Image.new("L", (8, 8), 255).save(out / f"{asset_id}_ao_{res}.jpg")
        got.add("ao")
    missing = set(ACG_MAPS.values()) - got
    if missing:
        raise RuntimeError(f"{asset_id}: no {sorted(missing)} in the zip")
    meta = {"id": asset_id, "name": asset_id, "page": f"https://ambientcg.com/view?id={asset_id}",
            "authors": ["ambientCG"], "real_size_cm": [size_m * 1000.0], "license": "CC0"}   # mm, like Poly Haven
    (out / f"{asset_id}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"ok     texture {asset_id} (ambientCG, CC0)")


def fetch_ref(title, max_px=2400):
    """Wikimedia Commons photo, only if its license is CC0. Saved downscaled to refs/<name>.jpg + .json."""
    q = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "format": "json", "titles": title, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": max_px,
        "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription"})
    page = next(iter(get_json(q)["query"]["pages"].values()))
    ii = page["imageinfo"][0]
    lic = ii["extmetadata"]["LicenseShortName"]["value"]
    if not lic.startswith("CC0"):
        raise SystemExit(f"refusing {title}: license is {lic!r}, not CC0")
    stem = pathlib.Path(title.split(":", 1)[1]).stem.replace(" ", "_")
    dest = ROOT / "refs" / f"{stem}.jpg"
    if not dest.exists():
        download(ii.get("thumburl", ii["url"]), dest)
    meta = {"title": title, "page": ii["descriptionurl"], "license": lic,
            "artist_html": ii["extmetadata"].get("Artist", {}).get("value", ""),
            "description_html": ii["extmetadata"].get("ImageDescription", {}).get("value", "")}
    (ROOT / "refs" / f"{stem}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"ok     {dest.name} ({lic})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", default=DEFAULT_IDS)
    ap.add_argument("--4k", dest="res4k", action="store_true", help="also fetch 4k versions")
    ap.add_argument("--tex", help="Poly Haven texture id")
    ap.add_argument("--model", nargs="+", help="Poly Haven model ids (.blend + textures)")
    ap.add_argument("--res", default="2k")
    ap.add_argument("--acg", help="ambientCG texture id")
    ap.add_argument("--size", type=float, default=2.0, help="real size of an ambientCG texture in m")
    ap.add_argument("--ref", help='Wikimedia Commons title, e.g. "File:Name.jpg" (CC0 only)')
    a = ap.parse_args()
    if a.model:
        for m in a.model:
            fetch_model(m, a.res)
        return
    if a.acg:
        fetch_acg(a.acg, a.res, a.size)
        return
    if a.tex or a.ref:
        if a.tex:
            fetch_texture(a.tex, a.res)
        if a.ref:
            fetch_ref(a.ref)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for asset_id in a.ids:
        fetch(asset_id, "2k")
        if a.res4k:
            fetch(asset_id, "4k")


if __name__ == "__main__":
    main()
