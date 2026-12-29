"""Fingerprint of the stad2 scene per tile, to check that two machines generated the same city (city_scene2.py).
python tools/city/stad2_fingerprint.py -8_2 -2_5 1_-5"""
import hashlib
import json
import pathlib
import sys

D = pathlib.Path(__file__).resolve().parents[2] / "assets" / "street" / "stad2"
s = json.loads((D / "scene.json").read_text(encoding="utf-8"))
t = json.loads((D / "tiles.json").read_text(encoding="utf-8"))
print("scene", len(s["buildings"]), "buildings", len(s["rows"]), "rows", len(s["tram"]), "tram")
for k in sys.argv[1:]:
    bl = [s["buildings"][i] for i in t[k]["buildings"]]
    print(k, len(bl), hashlib.md5(json.dumps(bl, sort_keys=True).encode()).hexdigest()[:10])
