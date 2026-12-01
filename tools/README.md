# tools/

Alle scripts van het lab. Niets met de hand: elke asset, scène en render komt uit een script hier.

- `fetch_assets.py` – downloadt CC0-HDRI's van Poly Haven naar `assets/hdri/` (idempotent).
- `lookdev/build_lookdev_scene.py` – bouwt de lookdev-testscène in Blender en rendert alle camera's.
  Kalibreert per HDRI belichting en witbalans op patch 22 (`assets/hdri/<hdri>.calib.json`).
- `unreal/` – Unreal Python editor-scripts (vanaf niveau 4).
- `lookdev/postprocess.py` – contactsheet + belichtingsmeting (grijze bal, patch 22).
- `room/build_shed.py` – niveau 4: bouwt de tuinschuur (echte maten, bibliotheekmaterialen, verouderingslaag, rommel, lamp).
- `room/render_shed.py` – licht in echte eenheden (lucht, zon, lamp), camerameting, gradering en AgX; dag en avond.
- `room/render_ref.py` – referentiebeeld van een echte ruimte uit een CC0-HDRI, door dezelfde camera en gradering.
- `room/compare.py` – vergelijkingsbladen naar `media/niveau4/`.
- `facade/gevel.py` – niveau 5: generator voor grachtenpanden (vier geveltoppen, ramen, deur, LOD 0/1/2).
- `facade/build_street.py` – tien willekeurige panden aan een gracht renderen, plus de LOD-test (`--lodtest`).
- `facade/compare.py` – vergelijkingsbladen naar `media/niveau5/`.
- `street/fetch_street.py`, `prepare_street.py` – niveau 6: open data (3DBAG, OSM) ophalen en omzetten naar een lokale scène.
- `street/build_real_street.py`, `render_real.py`, `export_ue.py`, `compare.py` – de echte straat in Blender, renders, export naar Unreal.
- `city/stadsplan.py` – stad stap 1: verzonnen havenstad (2 x 2 km) rond de Wijk als data (`assets/city/stadsplan.json`), zelftest met rijtijden, plattegrond naar `media/stad/`.
- `city/grey_city.py` + `city/grey_fbx.py` – stad stap 2: de grijze stad (blokken op hoogte, wegen, parken, sleutelgebouwen) als OBJ in `assets/city/grijs/`, dan FBX via Blender; `unreal/build_grey_city.py` bouwt de testmap `/Game/Maps/StadGrijs` met de Wijk erin.
- `buildings/basis.py` – stad stap 3: de basis van de crew, een grachtenpand uit `facade/gevel.py` (zelfde generator als de buren) met een volledig interieur (kelder tot zolder, trappenhuis, tuin met poort), renders naar `renders/stad/basis/`. Met `--export` naar `unreal/export/basis/`, `unreal/import_basis.py` zet hem in Unreal (testmap StadGrijs).
- `buildings/politie.py` – stad stap 3: het hoofdbureau van politie (1925, Amsterdamse School): blok van 60 x 50 m rond een binnenplaats, toren met klok en paraboolpoort, garages, parkeervakken. Van binnen nog hol. Renders naar `renders/stad/politie/`, `--export` naar `unreal/export/politie/`; import met `LAB_BUILDING=politie` en `unreal/import_basis.py`. Het grijze blok eromheen valt weg (`city/grey_city.py`, REAL).
- `buildings/museum.py` – stad stap 3: het museum (oude beurs, 1890) aan de Keizersgracht: 64 x 100 m, hoekpaviljoens, middenrisaliet met trappen en fronton, kelderramen aan de gracht, hal onder een glazen zadeldak, laadperron achter. Hergebruikt de helpers van `politie.py`. Export naar `unreal/export/museum/`, import met `LAB_BUILDING=museum`.
- `buildings/parkeergarage.py` – de parkeergarage aan de Stadsweg (70 x 45 m, 5 lagen, open dak): betonnen casco met rechte hellingen aan de korte kanten, pilaren en balken, borstweringen met stalen lamellen, twee trappenhuizen met lift, vaklijnen en tl-plekken. Hergebruikt `politie.py` en `museum.py`. Export naar `unreal/export/parkeergarage/`, import met `LAB_BUILDING=parkeergarage`; `build_grey_city.py` zet hem neer met tl-lampen en een belichtingszone.
- `unreal/make_project.py`, `build_level.py`, `shoot.py` – Unreal-project, assets en level per script, screenshots en fps.
