"""Niveau 6: download the open data for one real street (idempotent).

Usage: python tools/street/fetch_street.py [--name reguliersgracht] [--bbox lat0,lon0,lat1,lon1]
Writes assets/street/<name>/:
  osm.json        OpenStreetMap features in the box (streets, footways, water, quay walls, trees, bridges, street
                  lamps, bollards, building outlines) via the Overpass API.            Licence: ODbL 1.0, (c) OpenStreetMap contributors
  3dbag.json      3DBAG buildings (CityJSON features: footprint, roof heights, LoD 1.2/1.3/2.2 geometry) via the
                  3DBAG OGC API, coordinates in RD New (EPSG:28992).                   Licence: CC BY 4.0, (c) 3DBAG by 3DGI and TU Delft
  meta.json       bbox (WGS84 and RD), download date, sources and licences.
No personal data is sent: only the bounding box. A generic User-Agent is used.
"""
import argparse
import datetime
import json
import pathlib
import time
import urllib.parse
import urllib.request

from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parents[2]
UA = {"User-Agent": "realism-lab-fetch/1.0"}
STREETS = {
    # Reguliersgracht between Herengracht and Keizersgracht (Amsterdam), plus a margin for the corners
    "reguliersgracht": (52.36060, 4.89105, 52.36700, 4.89870),   # south margin to the Prinsengracht: the view down the canal
    # niveau 7: Grachtengordel-Oost, Vijzelstraat - Amstel, Herengracht - Prinsengracht (+ the far banks)
    "grachtengordel_oost": (52.36000, 4.88950, 52.36720, 4.90100),
}
OVERPASS = "https://overpass-api.de/api/interpreter"
BAG = "https://api.3dbag.nl/collections/pand/items"


def get(url, data=None, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001  (network hiccups: retry with backoff)
            if k == tries - 1:
                raise
            print(f"retry {k + 1}: {e}")
            time.sleep(4 * (k + 1))


def fetch_osm(bbox, out):
    s, w, n, e = bbox
    q = f"""[out:json][timeout:120];
(
  way["highway"]({s},{w},{n},{e});
  way["waterway"]({s},{w},{n},{e});
  way["natural"="water"]({s},{w},{n},{e});
  relation["natural"="water"]({s},{w},{n},{e});
  way["man_made"~"quay|bridge"]({s},{w},{n},{e});
  way["bridge"]({s},{w},{n},{e});
  way["barrier"]({s},{w},{n},{e});
  node["natural"="tree"]({s},{w},{n},{e});
  node["highway"="street_lamp"]({s},{w},{n},{e});
  node["barrier"="bollard"]({s},{w},{n},{e});
  node["amenity"="bicycle_parking"]({s},{w},{n},{e});
  way["building"]({s},{w},{n},{e});
);
out body geom;"""
    data = get(OVERPASS, urllib.parse.urlencode({"data": q}).encode())
    out.write_bytes(data)
    j = json.loads(data)
    kinds = {}
    for el in j["elements"]:
        t = el.get("tags", {})
        k = ("tree" if t.get("natural") == "tree" else t.get("highway") or t.get("waterway") or t.get("natural") or
             ("building" if "building" in t else None) or t.get("barrier") or t.get("man_made") or t.get("bridge") or "other")
        kinds[k] = kinds.get(k, 0) + 1
    print("osm:", dict(sorted(kinds.items(), key=lambda kv: -kv[1])))


def fetch_bag(bbox_rd, out):
    feats, meta = [], None
    url = BAG + "?" + urllib.parse.urlencode({"bbox": ",".join(f"{v:.1f}" for v in bbox_rd), "limit": 100})
    while url:
        j = json.loads(get(url))
        meta = meta or j.get("metadata")
        for f in j.get("features", []):    # every page has its own vertex transform: keep it with the feature
            f["transform"] = j["metadata"]["transform"]
            feats.append(f)
        url = next((ln["href"] for ln in j.get("links", []) if ln.get("rel") == "next"), None)
        time.sleep(1)
    out.write_text(json.dumps({"metadata": meta, "features": feats}), encoding="utf-8")
    print(f"3dbag: {len(feats)} buildings")
    return len(feats)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="reguliersgracht")
    ap.add_argument("--bbox", help="lat0,lon0,lat1,lon1 (WGS84)")
    a = ap.parse_args()
    bbox = tuple(float(v) for v in a.bbox.split(",")) if a.bbox else STREETS[a.name]
    to_rd = Transformer.from_crs("EPSG:4326", "EPSG:28992", always_xy=True)
    x0, y0 = to_rd.transform(bbox[1], bbox[0])
    x1, y1 = to_rd.transform(bbox[3], bbox[2])
    d = ROOT / "assets" / "street" / a.name
    d.mkdir(parents=True, exist_ok=True)
    if not (d / "osm.json").exists():
        fetch_osm(bbox, d / "osm.json")
    if not (d / "3dbag.json").exists():
        fetch_bag((x0, y0, x1, y1), d / "3dbag.json")
    meta = dict(name=a.name, bbox_wgs84=bbox, bbox_rd=[round(v, 1) for v in (x0, y0, x1, y1)],
                downloaded=datetime.date.today().isoformat(),
                sources=[dict(what="OpenStreetMap (Overpass API)", licence="ODbL 1.0",
                              credit="(c) OpenStreetMap contributors", url="https://www.openstreetmap.org/copyright"),
                         dict(what="3DBAG (api.3dbag.nl)", licence="CC BY 4.0",
                              credit="(c) 3DBAG by 3DGI and the 3D geoinformation group, TU Delft",
                              url="https://3dbag.nl")])
    (d / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("ok", d)


if __name__ == "__main__":
    main()
