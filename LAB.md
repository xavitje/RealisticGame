# Realism Lab – Lowland Games

Een lab om stap voor stap te leren wat een render (en later een game) écht realistisch maakt.
Elk niveau bouwt voort op het vorige; de testscène van niveau 0 blijft altijd hetzelfde, zodat we kunnen vergelijken.

## Regels van het lab

1. **Alles is een script.** Niets met de hand in Blender klikken. Scènes, assets en renders komen uit `tools/`.
2. **Alleen legale bronnen.** Eigen procedureel werk, CC0 (Poly Haven, ambientCG) of bronnen uit de toolset hieronder
   met een licentie die een commercieel uitgebrachte game toestaat (regels per bron in `ATTRIBUTION.md`).
   Nooit Google Maps/Street View, willekeurige internetfoto's of echte merken/logo's.
3. **Elke bron gelogd** in `ATTRIBUTION.md` (wat, waar vandaan, licentie).
4. **Echte eenheden.** 1 Blender-unit = 1 meter. Echte brandpuntsafstanden, sensor 36 mm.
5. **Vaste meetopstelling.** Camera's en objectposities staan als constanten bovenin
   `tools/lookdev/build_lookdev_scene.py` en veranderen niet tussen niveaus.

## Engine-keuze

**Unreal Engine 5 (5.8) + Blender.** Gekozen door Rafi op 26-11-2026.

- **Blender is de bron van waarheid**: geometrie, schaal, materialen en scène-opbouw ontstaan in Blender-scripts en gaan van daaruit naar Unreal.
- **De Blender Cycles-lookdevscène blijft de neutrale referentie.** Een path tracer met gekalibreerde belichting is
  de maatstaf waartegen we Unreal later vergelijken.
- **De engine telt vanaf niveau 4.** Tot die tijd werken we alleen in Blender/Cycles.

## Gereedschap

| Tool | Rol |
|---|---|
| Blender (5.3, ook 4.5 LTS aanwezig) | Bron van waarheid: modelleren, scène-opbouw, Cycles-referentierenders. Alles via Python-scripts. |
| Unreal Engine 5.8 | Realtime doel-engine (vanaf niveau 4): Lumen/Nanite, game-belichting. Bewerkingen via Unreal Python editor-scripts in `tools/unreal/`. |
| Quixel Megascans (via Fab / Fab-plugin in Unreal en Blender) | Gescande materialen, oppervlakken en props van hoge kwaliteit. |
| Fab.com | Marktplaats voor overige assets. Alleen gebruiken met een licentie die een commerciële game toestaat. |
| Poly Haven | CC0 HDRI's, texturen en modellen; eerste keus voor neutrale referenties. Via `tools/fetch_assets.py`. |
| BlenderKit | Extra materialen/modellen in Blender. De licentie verschilt per asset, dus elke asset afzonderlijk controleren. |
| Substance 3D Painter | Textureren met de hand waar scripts tekortschieten (slijtage, randen, vuil op unieke props). |

### Handwerk binnen de regel "alles is een script"

Substance 3D Painter en de Unreal-editor zijn GUI-tools. Daarom:

1. **Eerst scripten.** Gebruik Painter alleen waar procedureel werk echt tekortschiet. Kies waar mogelijk
   Substance Designer-`.sbsar`-bestanden die door een script worden aangestuurd, of de Python API van Substance.
2. **Projectbestand bewaren.** Het `.spp`-project komt in `assets/` (naast de asset waar het bij hoort), via LFS.
3. **Vaste export.** Texturen altijd exporteren met één vast, opgeslagen exportpreset (in de repo). Nooit losse exportinstellingen.
4. **Handwerk loggen.** Noteer in dit bestand, bij het niveau, wat met de hand is gedaan, in welk bestand en waarom het niet in een script kon.
5. **Unreal-editor.** Imports, materiaalinstances, levelopbouw en renderinstellingen gaan via Unreal Python
   editor-scripts in `tools/unreal/`. Wat toch met de hand moet, wordt op dezelfde manier gelogd.

## Mappen

| Map | Inhoud |
|---|---|
| `tools/` | alle scripts (`tools/unreal/` voor Unreal Python editor-scripts) |
| `assets/hdri/` | HDRI's (via `fetch_assets.py`) |
| `assets/scenes/` | gegenereerde `.blend`-bestanden |
| `refs/` | referentiemateriaal (alleen legaal) |
| `renders/` | render-output |
| `media/` | geselecteerde beelden per niveau |

Binaire bestanden (exr, png, blend, glb, …) gaan via Git LFS (`.gitattributes`).

---

## Niveau 0 – Lookdev-testscène

### Testscène draaien

Eén klik: dubbelklik `render_lookdev.bat` (of in een terminal):

```powershell
.\render_lookdev.bat
```

Dat doet: HDRI's downloaden (slaat bestaande over) → scène bouwen en alle camera's renderen voor beide HDRI's →
contactsheet + belichtingsmeting. Extra argumenten gaan door naar het buildscript, bv. snelle test:

```powershell
.\render_lookdev.bat --samples 32 --res 960x540
```

Losse run met eigen opties:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P tools/lookdev/build_lookdev_scene.py -- --hdri kloofendal_overcast_puresky --rot 90 --cam hero
```

Opties: `--hdri NAAM|pad.exr`, `--rot GRADEN`, `--samples N` (256), `--res BxH` (1920x1080),
`--cam all|hero|close|wide|top`, `--subject model.blend|model.glb` (wordt aan de lege `SUBJECT` gehangen op (0.45, 0, 0)),
`--recalibrate` (belichting/witbalans opnieuw meten), `--no-calib` (ongekalibreerd renderen, zoals de eerste versie).

Output: `renders/lookdev/<hdri>_<camera>.png`, `<hdri>_contact.png`, `<hdri>_measure.json`, `<hdri>_times.json`,
`assets/hdri/<hdri>.calib.json` (kalibratie) en `assets/scenes/lookdev.blend` (van de laatst gerenderde HDRI).

### Wat we deden

- Repo opgezet: git (`main`) + Git LFS, mappenstructuur, `.gitignore`.
- `tools/fetch_assets.py`: haalt CC0-HDRI's via de Poly Haven API (2k, optioneel `--4k`) en schrijft per HDRI een
  `.json` met auteur en licentie.
  - `kloofendal_48d_partly_cloudy_puresky` – zonnig, harde schaduwen.
  - `kloofendal_overcast_puresky` – bewolkt, zacht licht.
- `tools/lookdev/build_lookdev_scene.py`: bouwt vanuit een lege factory-scène:
  - wereld met HDRI (sterkte 1.0, draaibaar), grondvlak 18% grijs (lineair 0.18, roughness 0.9) met 1 m-raster;
  - grijze bal (r = 0.11 m, lineair 0.18, roughness 0.55) en chroombal (0.95, metallic 1, roughness 0) op standaards van 0.30 m;
  - procedurele 24-vaks kleurenkaart (6×4, 0.279 × 0.216 m, 15° achterover) uit gepubliceerde sRGB-referentiewaarden, zonder logo/merknaam;
  - meetlat 1.00 m met segmenten van 10 cm zwart/wit;
  - lege `SUBJECT` als vaste plek voor modellen in latere niveaus;
  - camera's: `hero` 50 mm, `close` 85 mm, `wide` 24 mm, `top` orthografisch (3.2 m breed);
  - Cycles op GPU (OptiX → CUDA → HIP → CPU), denoise aan, 256 samples, vaste seed 0, AgX, look None, exposure 0, sRGB.
- `tools/lookdev/postprocess.py` (gewone Python + Pillow): contactsheet en meting van de grijze bal en patch 22 in de hero-render.

### Wat werkte

- Alles draait headless met één batchbestand; tweede run downloadt niets opnieuw.
- Renders snel op de RTX 4060 Ti (OptiX): ±3.5–6.6 s per camera op 1920×1080, 256 samples.

| HDRI | hero | close | wide | top |
|---|---|---|---|---|
| partly_cloudy | 5.0 s | 4.8 s | 3.5 s | 6.6 s |
| overcast | 5.0 s | 5.2 s | 3.4 s | 5.5 s |

- Chroombal laat de HDRI schoon zien; geen zichtbare fireflies na denoise.

### Belichtingsmeting vóór kalibratie (commit 0b59b21, hero, gemiddelde sRGB 8-bit)

| HDRI | grijze bal, belichte kant | grijze bal, midden | patch 22 (neutral 5, gedrukt = 122) |
|---|---|---|---|
| partly_cloudy | 166 / 168 / 170 | 141 / 144 / 147 | 136 / 139 / 142 |
| overcast | 141 / 144 / 149 | 132 / 135 / 140 | 129 / 133 / 137 |

Lezing: bij zon ±15 te licht, bij bewolkt ±8. De HDRI is niet absoluut gekalibreerd, dus "sterkte 1.0" is geen echte
belichting. Overal een blauwzweem (B ≈ R + 6) door de blauwe hemel.

### Kalibratie: belichting en witbalans (niveau 0, tweede ronde)

**Wat we deden.** `build_lookdev_scene.py` kalibreert nu per HDRI automatisch:

1. Snelle proefrender (close-camera, 640×360, 32 samples) als 32-bit EXR naar `renders/_tmp/`, met exposure 0.
2. Gemiddelde **scene-lineaire** RGB van patch 22 meten (7×7 px, vóór AgX).
3. **Witbalans**: per kanaal een gain op de HDRI (Vector Math-node `WB` in de wereld), zo dat de kleur van patch 22
   gelijk wordt aan zijn eigen albedo (vrijwel neutraal). De gains zijn genormaliseerd, zodat de luminantie niet verandert.
4. **Belichting**: view-exposure in stops = log2(doel-luminantie / gemeten luminantie). Doel = albedo van patch 22
   (sRGB 122 → lineair 0.195): een grijskaart moet in beeld zijn eigen reflectie teruggeven.
5. Tweede proefrender ter controle. Alles wordt opgeslagen in `assets/hdri/<hdri>.calib.json`. Een volgende run laadt dat
   bestand (reproduceerbaar); `--recalibrate` meet opnieuw. Bij een andere `--rot` wordt automatisch opnieuw gemeten.

| HDRI | exposure | WB-gains R / G / B | patch 22 lineair vóór → na (doel 0.195 / 0.195 / 0.191) |
|---|---|---|---|
| partly_cloudy | −0.47 stop | 1.045 / 0.995 / 0.927 | 0.258 / 0.271 / 0.286 → 0.195 / 0.195 / 0.191 |
| overcast | −0.28 stop | 1.049 / 0.998 / 0.890 | 0.225 / 0.236 / 0.260 → 0.195 / 0.195 / 0.191 |

**Resultaat (hero, sRGB 8-bit, vóór → na):**

| HDRI | patch 22 | grijze bal, belichte kant | grijze bal, midden |
|---|---|---|---|
| partly_cloudy | 136/139/142 → **121/121/120** | 166/168/170 → **152/152/151** | 141/144/147 → **125/126/126** |
| overcast | 129/133/137 → **122/121/121** | 141/144/149 → **133/133/133** | 132/135/140 → **124/124/123** |

**Wat werkte.** Patch 22 komt na AgX op 121–122 uit, binnen ±1 van de gedrukte waarde, en is neutraal (R=G=B binnen ±1).
De grijze bal is ook neutraal. Het verschil tussen zon en bewolkt zit nu alleen nog in contrast en schaduw, niet meer in
de algemene helderheid. De tweede run laadt de `.calib.json` en geeft exact dezelfde pixelwaarden. Rendertijd met kalibratie:
±2 s extra per HDRI (twee proefrenders); de renders zelf duren 3.1–5.0 s per camera.

| HDRI | hero | close | wide | top |
|---|---|---|---|---|
| partly_cloudy | 4.9 s | 4.6 s | 3.3 s | 5.0 s |
| overcast | 4.8 s | 4.9 s | 3.2 s | 5.0 s |

**Kanttekening.** De kalibratie is gemeten op de kaart onder 15° kanteling. Een vlak dat anders staat ten opzichte van de zon
krijgt dus andere waarden; dat is juist en hoort zo. De witbalans corrigeert de hele HDRI, dus ook de blauwe lucht wordt iets warmer.

### Grond zonder harde horizon

Het grondvlak (nu 260 m) wordt tussen 25 m en 120 m afstand geleidelijk transparant (smoothstep naar Transparent BSDF).
Daardoor loopt de vloer over in de onderste helft van de HDRI. Bij zon is de harde horizonlijn weg. Bij bewolkt blijft
een zachte lijn zichtbaar: die zit in de HDRI zelf (overgang lucht/egale onderkant van de "pure sky").

### Wat niet werkte / wat nep oogt

- **Grond**: vlak, egaal grijs zonder textuur of ruwheidsvariatie – leest als CG-vloer.
- **Overcast-horizon**: zachte lijn uit de HDRI zelf (zie hierboven).
- **Chroombal**: onderste helft spiegelt alleen het egale grijze vlak – saai en onecht.
- **Standaards/blok**: perfect glad, donker plastic, geen randafronding (bevels) of slijtage.
- **Kleurenkaart**: patches zijn perfecte vlakken met scherpe randen, geen papier/print-structuur.
- **Hero-camera** kijkt 17° omlaag, daardoor convergeren verticale lijnen (meetlat lijkt licht te hellen). Dat is correcte perspectief, maar opvallend.
- Contactsheet-labels gebruiken het standaard Pillow-lettertype (klein).

### Volgende keer anders

- ~~Belichting kalibreren~~ en ~~witbalans~~: gedaan (zie Kalibratie).
- Kalibratie eventueel op meerdere grijze patches (20–23) tegelijk, om de tooncurve te controleren.
- Grond met een CC0-materiaal (ambientCG) als aparte variant, de 18%-grijze vloer houden als neutrale referentie.
- Bevels op alle harde randen.

### Open punten

- ~~Engine-keuze~~: Unreal Engine 5.8 + Blender (zie Engine-keuze). `tools/unreal/` is aangemaakt, maar nog leeg tot niveau 4.
- Nog geen vaste Substance-exportpreset: die maken we zodra Painter voor het eerst nodig is.
- Blender 5.3 gebruikt; ook 4.0 en 4.5 LTS staan op deze pc. Het batchbestand kiest de nieuwste.
- `lookdev.blend` wordt per HDRI-run overschreven (laatste wint).
- `--subject` is gebouwd maar nog niet getest met een echt model.
