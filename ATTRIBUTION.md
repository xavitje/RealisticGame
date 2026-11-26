# Bronvermelding

Elke externe bron in dit project staat hier, per asset één regel. Geen echte merken of logo's, nergens.

## Licentieregels per bron

| Bron | Licentie | Wat we per asset vastleggen | Regel |
|---|---|---|---|
| Eigen werk (scripts in `tools/`) | Eigendom van Lowland Games | Welk script het maakt | – |
| Poly Haven | CC0 | Naam, URL `https://polyhaven.com/a/<id>`, auteur(s) | Vrij te gebruiken; naamsvermelding is niet verplicht, maar we doen het wel. |
| ambientCG | CC0 | Naam, URL, ID | Zoals Poly Haven. |
| Fab / Quixel Megascans | Fab Standard License | Assetnaam, Fab-ID/URL, licentie | Alleen gebruiken onder de Fab Standard License; licentie per asset noteren. |
| BlenderKit | Verschilt per asset (Royalty Free of CC0) | Assetnaam, URL/ID, exacte licentie, auteur | Alleen assets waarvan de licentie gebruik in een **commercieel uitgebrachte game** toestaat. **Twijfel? Niet gebruiken en het Rafi vragen.** |
| Substance 3D (Adobe) assets | Onder de Adobe-licentievoorwaarden van Rafi | Assetnaam, bron (Substance 3D Assets), ID/URL | Per asset vastleggen; alleen binnen de voorwaarden van Rafi's licentie. |
| Niet toegestaan | – | – | Google Maps/Street View, willekeurige internetfoto's, assets zonder duidelijke licentie, echte merken/logo's. |

## Gebruikte bronnen

| Wat | Waar vandaan | Auteur | Licentie |
|---|---|---|---|
| HDRI "Kloofendal 48d Partly Cloudy (Pure Sky)" – `assets/hdri/kloofendal_48d_partly_cloudy_puresky_2k.exr` | https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky | Greg Zaal, Jarod Guest | CC0 |
| HDRI "Kloofendal Overcast (Pure Sky)" – `assets/hdri/kloofendal_overcast_puresky_2k.exr` | https://polyhaven.com/a/kloofendal_overcast_puresky | Greg Zaal | CC0 |
| Referentiewaarden kleurenkaart (24 sRGB-waarden, D65) – alleen numerieke data, geen logo of merknaam | Gepubliceerde ColorChecker Classic-gemiddelden van BabelColor (D. Pascale, "RGB coordinates of the Macbeth ColorChecker") / X-Rite, zoals vermeld op https://en.wikipedia.org/wiki/ColorChecker | – | Feitelijke meetwaarden (geen auteursrechtelijk werk) |
| Kalibratiebestanden `assets/hdri/*.calib.json` | Gemeten door `build_lookdev_scene.py` | Lowland Games | Eigen werk |
| Lookdev-testscène: grond, raster, grijze bal, chroombal, standaards, kleurenkaart-geometrie, meetlat, camera's | Procedureel gemaakt door Lowland Games (`tools/lookdev/build_lookdev_scene.py`) | Lowland Games | Eigen werk |
| Textuur "Rough Wood" (diffuse, roughness, normal GL, AO, displacement, 2k en 4k) – `assets/textures/rough_wood/` | https://polyhaven.com/a/rough_wood | Rob Tuytel | CC0 |
| Referentiefoto "Wooden crates for supermarkets" – `refs/Wooden_crates_for_supermarkets.jpg` (verkleind naar 2400 px) | https://commons.wikimedia.org/wiki/File:Wooden_crates_for_supermarkets.jpg | Fumikas Sagisavas (Wikimedia Commons) | CC0 |
| Houten krat niveau 1 (`assets/props/crate_old.blend`, `crate_plain.blend`): planken, palen, spijkers, materiaalopbouw | Procedureel gemaakt door Lowland Games (`tools/props/build_crate.py`) | Lowland Games | Eigen werk (textuur CC0) |
| Alle renders in `renders/` en `media/` | Gegenereerd uit bovenstaande | Lowland Games | Eigen werk (HDRI's, textuur en referentiefoto CC0) |

Metadata per HDRI staat ook in `assets/hdri/<id>.json`, per textuur in `assets/textures/<id>/<id>.json` en per referentiefoto
in `refs/<naam>.json` (allemaal geschreven door `tools/fetch_assets.py`; `--ref` weigert alles wat niet CC0 is).
