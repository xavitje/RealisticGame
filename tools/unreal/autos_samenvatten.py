"""29-12: puts what autos_materialen.py and autos_opdruk.py read into assets/life/city_sample_materialen.json, with the badges and the print tiles.
  python tools/unreal/autos_samenvatten.py [D:/RG_voertuigen/Saved] [repo]"""
import glob
import json
import os
import shutil
import sys

import numpy as np
from PIL import Image

SAVED, REPO = (sys.argv[1:] + ["D:/RG_voertuigen/Saved", "."][len(sys.argv) - 1:])[:2]
# badge boxes read off the nose and rear photos: middle, size of the box (cm, car space, x forward)
SEDAN = [("achter", (-269.5, 0, 101.3), (6, 20, 6)), ("voor", (242.8, 0, 67.6), (6, 20, 6))]
BOXES = {
    "vehicle01_Van": [("achter", (-227.6, .2, 119.7), (8, 10, 13)), ("voor", (230.8, 0, 70.5), (8, 10, 13))],
    "vehicle02_Car": [("achter", (-232.2, .8, 120.7), (8, 10, 14)), ("voor", (229.3, -.4, 77.8), (9, 12, 18))],
    "vehicle03_Car": SEDAN, "vehicle12_Car": SEDAN, "vehicle13_Car": SEDAN,
    "vehicle04_Truck": [("achter", (-297.8, 0, 102.1), (5, 22, 15)), ("voor", (248.5, 0, 92.8), (7, 23, 15))],
    "vehicle05_Car": [("achter links", (-213.5, -59.4, 75.2), (4, 10, 13)), ("voor", (224.6, 0, 84.2), (7, 12, 14)),
                      ("scherm links", (103, -79.9, 96), (12, 4, 15)), ("scherm rechts", (103, 79.9, 96), (12, 4, 15))],
    "vehicle06_Car": [("achter", (-211, 0, 78.3), (4, 16, 6)), ("voor", (199.6, 0, 68.1), (6, 16, 4))],
    "vehicle07_Car": [("achter", (-210.9, 0, 100), (6, 11, 8)), ("voor", (201.3, 0, 65.4), (6, 11, 9))],
    "vehicle09_Van": [("achter", (-287.9, 0, 245), (3, 20, 9)), ("voor", (308.3, 0, 112.4), (3, 20, 9))],
}
d = json.load(open(f"{SAVED}/materialen.json"))
loose = json.load(open(f"{SAVED}/stukken.json"))

badges = {}
for veh, boxes in BOXES.items():
    mesh = next(n for n, b in d["bodies"].items() if b["voertuig"] == veh and n.endswith("No_Wheel"))
    for where, mid, size in boxes:
        for slot in ("veh_metal_chrome", "veh_metal_steel", "veh_engine"):
            for r in loose[mesh].get(slot, []):
                if all(abs(r["mid"][i] - mid[i]) + r["size"][i] / 2 <= size[i] / 2 + .05 for i in range(3)):
                    badges.setdefault(veh, []).append(dict(plek=where, mesh=mesh, slot=slot, middelpunt=r["mid"], afmeting=r["size"], driehoeken=r["tris"]))
    found = {b["plek"] for b in badges.get(veh, []) if b["slot"] == "veh_metal_chrome"}
    assert found == {b[0] for b in boxes}, f"{veh}: badge missing, found {found}"

out = f"{REPO}/renders/autos/opdruk"
os.makedirs(out, exist_ok=True)
prints = {}
for f in sorted(glob.glob(f"{SAVED}/opdruk/*.png")):
    name, udim = os.path.basename(f)[:-4].rsplit(".", 1)
    plate = name.startswith("T_LicensePlate") and name.endswith("_C")
    if not (plate or "Graphic" in name or name == "T_vehBus_vehicle10_Emissive"):
        continue
    a = np.asarray(Image.open(f))
    if a.shape[0] < 64:
        continue      # 8 px = empty tile
    cover = 1.0 if plate else float(((a[..., 3] if "Graphic" in name else a[..., :3].max(-1)) > 25).mean())
    if cover > .00005:
        shutil.copy(f, out)
        prints.setdefault(name, dict(tegels={}, gebruikt_door={}))["tegels"][udim] = dict(px=a.shape[0], dekking=round(cover, 4))
for path, i in d["instances"].items():
    for kind in ("own", "inherited"):
        for par, tex in i[kind]["texture"].items():
            n = str(tex).split("/")[-1].split(".")[0]
            if n in prints:
                prints[n]["gebruikt_door"].setdefault(par, []).append(path)
for i in d["masters"].values():
    for par, tex in (i["parameters"]["texture"].items() if isinstance(i["parameters"]["texture"], dict) else ()):
        n = str(tex).split("/")[-1].split(".")[0]
        if n in prints:
            prints[n]["gebruikt_door"].setdefault(par, []).append("master")

facts = dict(
    LEES_MIJ="Paden zonder /Game/CitySampleVehicles ervoor. instances: own = anders dan de ouder, inherited = van de ouder. Maten in cm in autoruimte, x vooruit, links is min y. "
             "Slotnamen misleiden soms (02 heeft zijn lampen in slot veh_windshield): kies op materiaal (M_veh_light). bron_driehoeken = volle Nanite-mesh.",
    lak=dict(hoe="custom primitive data 0 op de carrosserie (scalar 'Paint Var Lookup' in M_Veh_CarPaint) = plek in /Texture/Gradient/CarPaint_Gradient (rijen: kleur, vlok A, vlok B, ruwheid). BP_Vehicle SetColor doet precies dit.",
             waarden=dict(wit=.035, zilver=.2, zwart=.43, grijs=.64, blauw=.79, rood=.855, beige=.91, groen=.95), op_foto_bevestigd=["blauw", "rood"],
             nodig="switches 'Paint Variation' en 'Albedo Variation' aan"),
    lampen=dict(
        probleem="Zoals geleverd brandt er niets: in MaterialFunction VehicleEmissive is de verwijzing van MaterialFunctionCall_9 leeg, en de uitgang van M_Veh_Opaque slaat opdruk, lampen en vuil over (hij komt van SetMaterialAttributes_0).",
        oplossing="1) MaterialFunctionCall_9 van VehicleEmissive -> /Material/MF_UnpackTrafficVehicleInstanceCustomData; 2) uitgang van M_Veh_Opaque -> MaterialFunctionCall_5 (keten 0 -> 1 opdruk -> 8 lampen -> 5 vuil). Zie wire_lamps in tools/unreal/autos_lak_licht.py; daar alleen in het geheugen.",
        parameters=["Run Amt LE", "Headlight Amt LE", "Brake Amt LE", "Reverse Amt LE", "Turn Amt Left LE", "Turn Amt Right LE", "PoliceLight Amt"],
        gezien_op_foto=["Run", "Headlight", "Brake", "Reverse"], niet_gezien=["Turn Amt Left LE: op 1 was er geen knipperlicht te zien", "Turn Amt Right LE en PoliceLight Amt: niet geprobeerd"]),
    instance_data=dict(per_instance_custom_data_0="een ingepakt getal: laagste 16 bits = RandomFraction (half float), daarna een bit per lamp",
                       bits=dict(stadslicht_linksvoor=16, stadslicht_rechtsvoor=17, stadslicht_linksachter=18, stadslicht_rechtsachter=19, rem_links=20, rem_rechts=21, knipper_links=22,
                                 knipper_rechts=23, koplamp_links=24, koplamp_rechts=25, achteruit=26, extra=27), let_op="de lak gebruikt custom primitive data, geen instance data"),
    kentekens="master M_Veh_FullTexture met switch 'Is License Plate'; scalar 'Plate Index Offset' kiest de tegel (0 = 1001, 1 = 1011, ...); tekst staat in T_LicensePlate_C / T_LicensePlate_Police_C, bovenste helft van de tegel",
    emblemen=badges,
    geen_embleem=dict(voertuigen=["vehicle08_Truck", "vehicle08_Trailer", "vehicle10_Bus", "vehicle11_Truck"], velgen="alle voorwielen bekeken: geen merk",
                      stuur="de twee gebruikte stuurvormen (02 en 03) bekeken: geen merk; het busstuur niet", zijkant="alleen 05 (beide voorschermen); de rest heeft in chroom alleen deurgrepen en sierdelen"),
    opdruk=prints)
json.dump({**facts, "bodies": d["bodies"], "masters": d["masters"], "instances": d["instances"]}, open(f"{REPO}/assets/life/city_sample_materialen.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
for v, b in badges.items():
    print(v, {w: sum(x["plek"] == w for x in b) for w in {x["plek"] for x in b}})
print({n: (len(p["tegels"]), {k: len(v) for k, v in p["gebruikt_door"].items()}) for n, p in prints.items()})
