# 28-12: negen bruggen, de Amstel buiten de stad, fietsen en palen

Goedgekeurd door Rafi op 28-12 ("Ja, in het spel"). Reservekopie van alles wat is gewijzigd: `D:\RG_backup\bruggen_2812`.

## Bruggen
- Negen bruggen geplaatst (`assets/street/stad2/bruggen.json`): Ringweg 1 en 2, Ringparallelweg 3 en 4, Marktbrug 5, Werfwegen 6 t/m 9. Grond van 19 stukken opnieuw gemaakt, kaart en route (LabRoads.inl) bijgewerkt, C++ gebouwd.
- Brug 9 kwam eerst 5,3 m tekort; `grond3.py` rekent nu alleen met het land van stad2.
- Lampen op brug 5 t/m 9 kwamen nooit in het spel (te vroege `return` in `build_grey_city.py`); nu wel, en het glas brandt (`wereld_own.py`).
- Gereden met de kever, -game, met `-LabCarTrace`:

| Brug | Over de brug | Hoogte | Snelheid | Resultaat |
|---|---|---|---|---|
| 1 Ringweg | hele brug | -2 tot 127 cm | 47-68 km/u | geen bult |
| 2 Ringweg | hele brug | -2 tot 127 cm | 47-67 km/u | geen bult |
| 4 Ringparallelweg | hele brug | -2 tot 127 cm | 45-67 km/u | geen bult |
| 7 Werfweg 1 | hele brug | -2 tot 127 cm | 47-68 km/u | geen bult |
| 9 Werfweg 3 | hele brug (149 m gereden) | -3 tot 128 cm | niet apart genoteerd | geen bult (grootste oneffenheid 2,1 cm) |

  Brug 3, 5, 6 en 8 zijn alleen op foto's bekeken, niet gereden.
- Snelheid Parklaan: gemiddeld 64 beelden per seconde, 1% laagste 28-37, langste beeld 134 ms, om 12:00 en om 23:00 (27-12: 22 gemiddeld). De oorzaak van het verschil is niet uitgezocht.

## Amstel buiten de Ringweg (brug 1)
- Stuk 5_-11 opnieuw gemaakt met rivier, watervlak eronder (`wereld_water_rand.py`), polderrivier van -0,50 naar -1,067 m in 44 stukken (`polder_amstel.py`).
- Over het water lagen nog: oud gras en een oude strook weg in `SM_rand` (12 vlakken weg, `rand_gat.py`) en de groene onderlaag `P_ver` op -1,00 m (nu -2,00).
- 11 kieren tussen oever en polderveld gedicht (`polder_kieren.py`).

## Overig
- `MI_Rand_gras` (gras op de stadsrand) stond op het oude, felgele gras (M_Scan, Grass004); nu dezelfde waarden als het poldergras `MI_P_wei` (`rand_gras2.py`). Geen instantie van Stad2Tegels was vandaag door de mislukte import veranderd: deze kleur was er al.
- Haven: 14 stukken `Stad2_<x>_11` waren alleen een strook gras in het water; uit de Wereld gehaald (`wereld_havenstrook.py`), de meshes bestaan nog.
- Palen: alle 470 stukken met een mesh gemeten, geen paal op de weg (twee staan 14 en 19 cm naast de rand).
- Fietsen: 475 van 3589 geparkeerde fietsen stonden met een wiel op de weg; weggehaald in 158 stukken. Bij brug 3 en 8 op foto gecontroleerd.

## Fout onderweg
`build_district.py` stopte halverwege een import en had toen zeven gedeelde hoofdmaterialen van Stad2Tegels opnieuw gemaakt zonder hun Nanite- en instancing-vlag. De vlaggen staan er weer op en alle 4776 instanties hebben hun hoofdmateriaal. Nieuwe stand `LAB_MI=blijf` laadt een stuk in zonder gedeelde materialen aan te raken: gebruik die voortaan voor losse stukken.

## Open
- Kleine oversteken zonder brug: gedicht of overbrugd met brug 10, zie onder.
- (-488.8,-331.6): gracht met kade, geen brug. (-20,-430): gewone straat.
- Twee lampen op het Museumplein blijven 's nachts donker: ze zitten in een samengevoegd model zonder licht op die plek.
- Snelweg bij stuk 9_-10: loopt door, klein kleurverschil op de naad.
- Witte, blokkerige bladeren van de straatiepen: opgelost, zie onder.
- Langs de rivierkade in stuk 5_-11 ligt een smalle strook gazon die lichter is dan de weide ernaast; welk materiaal dat is, is niet nagekeken.
- De nieuwe controlefoto van een gewone straat (straat_1/2) mislukte: de camera stond in het water. De straten bij brug 3 en 8 zien er goed uit.
- Zwemmen over de oude grasstrook in de haven is niet echt gezwommen: op twee foto's drijft de speler op die plek in open water.

# 28-12 avond: brug 10 (Prinsengracht), bladeren, dubbele grond
- **Brug 10** (-471,-114): mesh, 4 lampen en grond van -5_-1, -5_-2 en -5_3. Volgorde: `import_basis` (LAB_KEYS), `import_map`, `wereld_grond3` (mesh, dan plaats), `wereld_twee_lagen`, `wereld_brug10_vrij`, `wereld_own`.
- **Dubbele grond:** 36 stukken `Stad2_<k>_grond` lagen op z 0 op de nog levende oude `Tile_<k>` van /Game/Wijk. Ze staan nu 6 mm hoger (`wereld_twee_lagen.py`; opnieuw draaien na `wereld_grond3`). Terug: LAB_STAP2=terug.
- **Los spul:** 2 auto's, 2 bomen en 6 bootjes verplaatst (`wereld_brug10_vrij.py`, terug: LAB_STAP3=terug). 2 fietsen uit `/Game/Wijk/Meshes/SM_tile_-5_-2` gehaald (`brug10_fiets.py`): in de Wijk-tegels zitten straat en fietsen in één mesh en heet het frame `Bike_...`, niet `Prop_...`.
- **Straatiepen** (`iep_blad.py`, `iep_lods.py`): materiaal kreeg zijn uitgeknipte blaadjes terug. LOD 1-3 zijn nu de helft, een kwart en een achtste van de eigen bladkaartjes, zoveel groter dat de kroon vol blijft. Na `tree_lods.py` opnieuw draaien.
- **Lampen Museumplein:** 4 lichten zonder paal en geen paal zonder licht binnen 75 m (`wereld_pleinlampen`).
- Reservekopie: `D:\RG_backup\brug10_2812`.
- Bouwen duurt op de harde schijf een kwartier door het lezen van de PCH van 2,5 GB; eerst `cat` op dat bestand scheelt.
- **Proefritten** (alleen rechtuit, zonder bijsturen): brug 10 heen en terug zonder hobbel, 77 fps. 13 stukken stad en polder: 10 goed. straat_1 en straat_6 niet helemaal gereden, want de auto startte scheef. straat_8 (Grensstraat, 432,456) loopt tegen een huis.
- **Open, wegen door oude huizen:** in `stadsplan_v2.json` lopen 14 wegen door huizen van de oude binnenstad (eigen scene grachtengordel_oost). In `LabRoads.inl` gaan 26 routestukken meer dan 4 m door zo'n huis, dus de route kan je tegen een gevel sturen. Op foto loopt het wegdek zichtbaar tegen huizen aan bij weg 248, 250 en 299. Bij 9, 100, 340, 344 en 513 staat er een gevel op de lijn van de weg, maar dat kan er als gewone T-splitsing uitzien. 303, 316 en 504: straat loopt ernaast door. 341 en 346 onduidelijk, 465 niet gefotografeerd. Niets aan veranderd.
- Foto's: `docs/fotos_2812`.

## Wegen tegen huizen van de oude stad (28-12 laat in het spel gezet)

Veertien wegen van het plan liepen door huizen van de oude stad. Ze eindigen er nu voor, met een stoep en paaltjes; waar de weg weg is, ligt gras.
De route (LabRoads.inl) gaat ook niet meer door een oud huis; de C++ is daarvoor opnieuw gebouwd.

- Grond opnieuw (build_grond3 + wereld_grond3, daarna wereld_twee_lagen): 0_-5, 3_-4, 4_-4, -5_0, 2_5, 3_5, 4_3, 4_4, 3_4, 5_4
- Lampen (wereld_wegvrij met LAB_KEYS, EEN keer, LAB_TREES=0; daarna wereld_straatlicht): 3_-4, 8_0, 6_3, -5_-2, -10_-1, -10_-4, -2_6, 6_-3, 4_4
- Controle: weg_check 0 van 20002 lampen, bomen en borden op de weg.

In het spel gezet: alle tien tegels grond, de tien lampen, `wereld_twee_lagen` (5 van 36 tegels opgetild), `import_regen`. De lampstap NIET nog een keer draaien.

Daarna gevonden en opgelost met `tools/unreal/wereld_gazon_laag.py` (`LAB_STAP4=terug` zet het terug):

- Het gazon van de nieuwbouwblokken (`NB_gras` in SM_tile_4_4, 4_3 en 3_-4) lag op 3 cm, het nieuwe asfalt op 2 cm: gras over de bocht. Het gazon ligt nu 2 cm lager.
- Vijf bomen stonden op de rijbaan (Stad2_4_4_boom38, Stad2_3_-4_boom27 en 38, SM_tree_833 en 836); ze staan er nu naast. Oude plekken: `assets/street/stad2/gazon_bomen.json`.
- Wie deze drie tegels (SM_tile_<k>) opnieuw importeert, moet dit script daarna weer draaien.

Reservekopie: `D:\RG_backup\wegen_2812`.

Fietsen: `wereld_fiets_vrij.py` haalde vier fietsen en de bloemen van de rijbaan (3_-4 en 0_-5). Terug: SM_tile_<k>_props uit de reservekopie.

Klinkers: die van de nieuwe straten (`Stad2Tegels/MI_Real_klinkers`) waren paars. Hun Tint (0.50 0.40 0.70) is blauwer dan die van de oude straten (0.72 0.58 0.55), en Dagkleur kwam daar gelijk overheen. `import_regen.py` rekent Dagkleur nu uit de Tint, zodat Tint x Dagkleur overal gelijk is. De kleurnaad bij brug 10 is daarmee ook weg.

### Open: zwarte schaduw (voor de grafische thread)

Kalverstraat 5, 12:00, zelfde camera (`fotos_2812/schaduwproef_kalverstraat.jpg`). Bijna zwarte pixels: na 20 s 39%, na 90 s 17%, `lab.DayMin 256` 2%, `lab.DayShadows 0.3` 4%, Lumen-GI uit 2%.

- Zonder Lumen-GI verlicht de hemel de straat gewoon; met Lumen komt er bijna niets binnen. Op de gevel zit een zwart gat met rechte randen, en in de bocht bij (428,420) een zwarte vlek met rechte randen (er ligt daar maar een laag asfalt).
- `lab.DayMin 2048` (ronde 3) laat de camera in zo'n straat niet verder open, dus wat er weinig is wordt zwart. DayMin en DayShadows verlichten het gevolg, niet de oorzaak in Lumen.
- Niet uitgezocht: waarom Lumen hier zo weinig licht geeft. Er is niets aan het licht veranderd.

# 29-12: laatste wegpunten

- 12 lantaarnpalen van weggehaalde straten weg (2_5, 3_5, 4_4), ook hun licht. `lamp_moves.json` had alleen deze 12; niet nog eens draaien.
- Paarse klinkers: `klinker_scan.py` zet alle klinkermaterialen op een rij (Tint x Dagkleur). Alleen `MI_NB_klinkers` en `MI_KV_klinker` waren nog paars; `import_regen.py` geeft ze nu Dagkleur 0.60 0.44 0.36.
- Bocht (368,-328): het eerste stuk van het straatje is klinkers, het asfalt eindigt recht bij (367,-319). Grond van 3_-4 opnieuw geimporteerd zonder kaart (LAB_STAP=mesh): de actor houdt zijn hoogte, `wereld_twee_lagen` is dan niet nodig.
- Reservekopie: D:\RG_backup\wegen_2912. Tegels en LabRoads.inl van voor de avondronde: map `v2`.

## 29-12, avond: ritten, foto's en reparaties (`docs/fotos_2912`)

- `rij_route.py`, 16 ritten met de taxi: geen hobbels, gemiddeld 67 tot 106 fps, dips tot 11. 13 kwamen aan. Vast bij (-779,41): terras op Steeg 45, opgelost in LabRoads.inl (b8191c1), gebouwd, rit komt nu aan. Vast bij (634,627) en (892,-766): bocht van 130 graden terug, de testbestuurder rijdt rechtdoor; de weg is vrij, blijft zo. Bij (702,-473) werd niets geraakt (remmen in een traag beeldje).
- `tegel_herstel29.py` (een keer, slaat over wat al klaar is): gazon over de klinkers in 3_-4 2 cm lager; stoep van 12 cm dwars op de snelweg in 9_-10, (900,-941)-(904,-926), vlak en asfalt; talud in 5_-11 van Real_grass naar Rand_gras (Tint 0.84/0.95/0.74 tegen 0.46/0.57/0.33).
- `wereld_museumlicht.py`: vier klassieke lantaarns aan de grachtkant van het museum hadden geen licht. De 4 lichten zonder paal zijn 2 camera's en 2 plafondlampen in het museum.
- Fietsen bij (50,-487) en (97,-493): weg vrij.

Blijft open:
- Kleurnaad snelweg bij 9_-10: polderasfalt (MI_P_asfalt) heeft Tint 0.62, stadsasfalt 1.0. Gelijktrekken verandert alle polderwegen.
- Dun oranje lijntje op de snelweg waar de stoeprand zat.
- 56 modellen staan twee of drie keer op dezelfde plek in de Wereld, waaronder 15 groepen losse spullen (autosloop: banden, wrakken, velgen; benzinepompen; de lantaarns van het museum). Niets weggehaald.

### Zwarte schaduw: oorzaak gevonden (`schaduw_proef.py`, foto `schaduwproef_kalverstraat.jpg`)

Kalverstraat (243,516), 12:00, zelfde camera, telkens een wijziging in het draaiende spel, niets opgeslagen. Bijna zwarte pixels:

| Proef | Bijna zwart |
|---|---|
| Nu | 40,7% |
| Huizenmodellen `SM_tile_<x>_<y>` zonder afstandsveld | 0,2% |
| Bomen zonder | 50,0% |
| Losse spullen zonder | 41,6% |
| Grond zonder | 38,5% |
| r.Lumen.TraceMeshSDFs 0 | 41,7% |
| r.DistanceFieldAO 0 | 28,8% |
| Lumen-GI uit | 1,9% |
| Nu, aan het eind | 37,1 en 41,1% |

Vermoeden, niet nagemeten: alle huizen van een tegel van 100 x 100 m zijn een model, dus een grof veld dat de straat half dichtzet.
Voorstel: `affect_distance_field_lighting` uit op die modellen, eerst op twee tegels, met foto's 's nachts en binnen (daar kan licht door muren komen) en een fps-meting. Lumen kent die huizen dan niet meer.
