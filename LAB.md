# Realism Lab – Lowland Games

Een lab om stap voor stap te leren wat een render (en later een game) écht realistisch maakt.
Elk niveau bouwt voort op het vorige; de testscène van niveau 0 blijft altijd hetzelfde, zodat we kunnen vergelijken.

## Regels van het lab

1. **Alles is een script.** Niets met de hand in Blender klikken. Scènes, assets en renders komen uit `tools/`.
2. **Alleen legale bronnen.** CC0 (Poly Haven, ambientCG) of eigen procedureel werk.
   Nooit Google Maps/Street View, willekeurige internetfoto's of echte merken/logo's.
3. **Elke bron gelogd** in `ATTRIBUTION.md` (wat, waar vandaan, licentie).
4. **Echte eenheden.** 1 Blender-unit = 1 meter. Echte brandpuntsafstanden, sensor 36 mm.
5. **Vaste meetopstelling.** Camera's en objectposities staan als constanten bovenin
   `tools/lookdev/build_lookdev_scene.py` en veranderen niet tussen niveaus.

## Mappen

| Map | Inhoud |
|---|---|
| `tools/` | alle scripts |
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
`--cam all|hero|close|wide|top`, `--subject model.blend|model.glb` (wordt aan de lege `SUBJECT` gehangen op (0.45, 0, 0)).

Output: `renders/lookdev/<hdri>_<camera>.png`, `<hdri>_contact.png`, `<hdri>_measure.json`, `<hdri>_times.json`,
en `assets/scenes/lookdev.blend` (van de laatst gerenderde HDRI).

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

### Belichtingsmeting (hero, gemiddelde sRGB 8-bit)

| HDRI | grijze bal, belichte kant | grijze bal, midden | patch 22 (neutral 5, gedrukt = 122) |
|---|---|---|---|
| partly_cloudy | 166 / 168 / 170 | 141 / 144 / 147 | 136 / 139 / 142 |
| overcast | 141 / 144 / 149 | 132 / 135 / 140 | 129 / 133 / 137 |

Lezing: bij bewolkt zit patch 22 dicht bij de gedrukte 122 (≈ +8). Bij zon is het ±15 te licht: de HDRI is niet
absoluut gekalibreerd, dus "sterkte 1.0" is geen echte belichting. Overal een lichte blauwzweem (B ≈ R + 6) door de blauwe hemel;
er is geen witbalans toegepast.

### Wat niet werkte / wat nep oogt

- **Grond**: vlak, egaal grijs zonder textuur of ruwheidsvariatie – leest als CG-vloer. Bij `wide` loopt het vlak tot een harde horizonlijn.
- **Zonnige belichting** is ~½ stop te fel voor een 18%-grijs referentie (zie meting).
- **Chroombal**: onderste helft spiegelt alleen het egale grijze vlak – saai en onecht.
- **Standaards/blok**: perfect glad, donker plastic, geen randafronding (bevels) of slijtage.
- **Kleurenkaart**: patches zijn perfecte vlakken met scherpe randen, geen papier/print-structuur.
- **Hero-camera** kijkt 17° omlaag, daardoor convergeren verticale lijnen (meetlat lijkt licht te hellen). Dat is correcte perspectief, maar opvallend.
- Contactsheet-labels gebruiken het standaard Pillow-lettertype (klein).

### Volgende keer anders

- Belichting kalibreren: HDRI-sterkte (of exposure) zo instellen dat patch 22 ≈ 122 sRGB geeft, en dat per HDRI vastleggen.
- Optie voor witbalans meten op patch 20–22.
- Grond met een CC0-materiaal (ambientCG) als aparte variant, de 18%-grijze vloer houden als neutrale referentie.
- Bevels op alle harde randen.

### Open punten

- **Engine-keuze nog open** (Blender/Cycles als referentie; realtime-engine later bepalen).
- Blender 5.3 gebruikt; ook 4.0 en 4.5 LTS staan op deze pc. Het batchbestand kiest de nieuwste.
- `lookdev.blend` wordt per HDRI-run overschreven (laatste wint).
- `--subject` is gebouwd maar nog niet getest met een echt model.
