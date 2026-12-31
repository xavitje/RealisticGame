# Speeltest 29-12: stoephoekjes en parkeergarage (uitgevoerd 30-12)

## Groene driehoeken bij Woonerf B
- Oorzaak: het gazon van de oude nieuwbouwtegels (`NB_gras`, soms het tuinpad `NB_tegels`) ligt op 3 cm, de nieuwe straat op 0 cm. De nieuwe stoep heeft ronde hoeken, het gazon rechte: de punt steekt eronderuit op de straat.
- `wereld_grond3.py` met `LAB_STAP=tel` vindt hier 0 vlakken: `NB_gras` staat niet in zijn lijst, en hoort daar ook niet in, want dan verdwijnen de voortuinen.
- Nieuw: `tools/city/gazon_scan.py` (kiest de vlakjes op de rijbaan; voortuinen raken de rijbaan nergens) en `wereld_gazon_hoek.py` (haalt precies die vlakjes weg en slaat een tegel over als hij veranderd is).
- Gedaan: -14_-5 (37 vlakjes) en -14_-4 (31 vlakjes), samen 18,8 m2. In deze tegels steekt geen ander materiaal boven de rijbaan uit.
- Uitlezen gaat zonder Unreal: `tools/city/tegel_fbx.py` leest de FBX van de oude tegels en van de nieuwe grond in Blender. `wereld_gazon_hoek.py` zoekt de vlakken in Unreal op plaats terug.

- **Eerste proef niet af** (foto's `hoek_noord`, `hoek_boven`): de staande zijkanten bleven staan. De "oude rechte stoepband" is het tegelblok `NB_tegels` van 12 cm, niet de oude stoepplaat: van de oude straat is in deze twee tegels niets over. Het zoekscript neemt nu ook staande vlakken mee; tweede proef volgt.
- Stoepband die leek op te houden: opgelost in `grond3.py` (dd3dba7), 285 grondtegels opnieuw geexporteerd; alleen -14_-5, -14_-4 en de vier garagetegels staan in het spel.

### Tweede proef, 30-12 middag (klaar)
- Nieuwe grond en alle resten weg op -14_-5 (129 vlakken) en -14_-4 (79). Foto's `hoek_*`, dag en nacht: de band loopt door, geen groen meer op straat. De supermarkt eronder staat er nog (`supermarkt_buiten`, ook van binnen bekeken).
- Op de tegelnaad bleef eerst een stukje van 35 cm staan. `gazon_scan.py` neemt nu ook de grond van de buurtegels mee, en toetst een plek ook op een punt binnenin: de randpunten liggen precies op de wegrand.
- Hele stad (`hoeken_telling_3012.json`, een regel per tegel): 95 tegels, 10.113 vlakken, waarvan 9.997 op de weghaallijst. 24 andere vlakken blijven liggen omdat ze ook elders te zien zijn (of klinkererf zijn), 116 liggen binnen 3 m van water, brug of landrand; die vlakken staan apart.
- De m2 komen uit de exportbestanden. Op de bovenfoto's van 3_-2, 3_-3, 4_-2 en 3_3 ligt de straat in het spel al vrij. Het grasveld in 3_3 hoort bij de nieuwe grond en blijft.

## Schaduwproef, 30-12 (niets opgeslagen)
`affect_distance_field_lighting` tijdelijk uit in het draaiende spel, op 2_5, -14_-5 en SM_parkeergarage. Overal stond hij aan. Foto's `schaduw_*`: links aan (zoals nu), rechts uit.

| Plek | Bijna zwart, aan -> uit | Helderheid, aan -> uit | fps, aan -> uit |
|---|---|---|---|
| Straat 2_5, dag | 42,3% -> 0,4% | 28 -> 60 | 102 -> 101 |
| Straat 2_5, nacht | 2,3% -> 5,6% | 60 -> 53 | 105 -> 104 |
| Woonerf B, dag | 8,1% -> 3,6% | 32 -> 49 | 86 -> 85 |
| Woonerf B, nacht | 0% -> 0% | 73 -> 75 | 85 -> 85 |
| Supermarkt binnen | 1,2% -> 2,3% | 95 -> 68 | 67 -> 67 |
| Garage-inrit, dag | 50,5% -> 15,0% | 22 -> 41 | 96 -> 97 |
| Garage binnen | 0,5% -> 0% | 65 -> 221 | 87 -> 87 |

- De straatfoto's overdag zijn een enkele meting, met wisselend weer. Winkel en garage zijn bij droog weer twee keer heen en terug geschakeld, met telkens hetzelfde beeld.
- Op straat een duidelijke winst. In de garage niet bruikbaar zonder de belichting binnen te verlagen: het beeld wordt bijna wit. De winkel wordt ruim een kwart donkerder.

## Parkeergarage
- Rijtest in het spel: erin en de helling op, de helling af en eruit, zonder botsing; gemiddeld 91-94 fps, laagste 42-48. De slagboom gaat open en dicht, het uiteinde blijft horizontaal (foto's `slagboom_*`).
- Opgevallen: overdag is de garage van buiten gezien erg donker.
- Alleen de rechte rit vanaf de straat is getest, niet het indraaien.
- Model, slagboom en grondtegels: zie commit 43e336f. `import_basis.py` niet in een editor met de hele Wereld draaien: de materiaalcontrole aan het eind loopt dan tegen de grens van de videokaart (crash, D3D12 descriptors).
- `rij_route.py <map> garage_in,garage_uit,slagboom`: de garage in en de helling op, de helling af en eruit, foto's van de slagboom.

Reservekopie: `D:\RG_backup\hoeken_3012` (tegels, garage, slagboom, oude DLL, alle actoren van de Wereld).

## 30-12: snelwegnaad bij (900,-930), voorbereid buiten Unreal (nog niet in het spel)

- Het zijn twee naden met een kale helling ertussen (cel 9_-10): x = 900 (stad 8_-10) en y = -1000 (polder 9_-11). De helling is `SM_uitrit_snelweg` (`uitritten.py`).
- De poldertegels in het spel zijn van 06-12, van voor de nieuwe snelwegaankleding. Hun lijnen en middenrail beginnen al precies op de grens, dus geen poldertegel opnieuw geexporteerd: met de nieuwe code schuift de naad anders naar 9_-11/10_-11.
- `uitritten.py`: lijnen en vangrail over de helling, van de stadsmaten (8.6 / 4.85 / 1.28 m) naar de poldermaten (10.7 / 5.8 / 0.9 m). Zijrails lopen af waar de polder begint, die heeft ze niet. Gemeten op beide naden: hoogte binnen 4 mm.
- Wegdek polder: `MI_P_asfalt` (asphalt_02, 3 m, Tint 0.62/0.62/0.60). De snelweg in 8_-10 krijgt datzelfde materiaal: nieuwe grond via `grond3_mesh.py`, oude mesh via `snelweg_wegdek.py`, dat ook het randje van 2 cm bij x = 900 ophoogt (al het asfalt dat daar over is, is snelweg). 9_-9 heeft geen snelweg.
- Oranje lijntje: niet de stoeprand maar een open strook van 30 cm rond de oude stoep in 9_-10, waar de bakstenen onderlaag doorheen kwam. Een dek van polderasfalt vanaf x = 900 ligt er nu over.
- `wereld_grond3.py`: de randvlakken zakken niet meer elke ronde 2 cm; alleen nog met `LAB_ZAK=1` bij een vers geimporteerde tegel.
- Zetten: `LAB_KEYS=8_-10` met `wereld_grond3` (mesh), dan `snelweg_wegdek` (zonder kaart), daarna `LAB_KEYS=uitrit_snelweg` met `wereld_uitritten.py`. Render: `docs/fotos_3012/snelwegnaad_render.jpg` (effen kleuren).

## 30-12, middag: proef in het spel

- Backup vooraf: `D:\RG_backup\hoeken_3012\v3` (630 meshes, 30.788 actoren, Wereld.umap, uitrit_snelweg).
- Geplaatst: snelwegnaad, 5 grondtegels (8_-10, 4_4, 4_6, 4_3, 5_5), schaduwinstelling uit op 2_5, 3_5, 5_5. `snelweg_wegdek`: 40 vlakken van 0 naar 2 cm.
- Ritten over x = 900 en y = -1000: beide richtingen aangekomen, geen hobbel, niets geraakt, gemiddeld 96 fps, laagste 1% 54 tot 59.
- Foto's: `docs/fotos_3012/proef_*.jpg`. Eén gat in de kantlijn boven op de helling: de lijnstukken van 4 m doken onder de bolling. Nu stukken van 1 m (`uitritten.py`), wordt met de laatste ronde opnieuw geplaatst.

## 30-12, middag: hele stad

- 284 grondtegels in 5 porties geimporteerd (zonder kaart, `wereld_grond3` LAB_STAP=mesh en `wereld_gazon_hoek`), geen onverwacht gesneden vlakken.
- Weghaallijst 9.997 vlakken: 9.368 vandaag weg, 208 waren al weg (-14_-5, -14_-4), 421 niet gevonden, vooral bij de oude binnenstad (3_-4, 3_-3, 3_-2, 3_3, 4_-3, 4_-2). Natelling in de tegels zelf (`LAB_TEL=1`): boven de grond nog 25 vlakjes in 17 tegels. In het FBX-bestand zijn er 18 terug te vinden: allemaal staande randjes van 5 cm hoog (3 cm boven de grond) zonder bovenvlak.
- Schaduwinstelling uit op 416 huizentegels (de overige 37 van de lijst staan niet in de Wereld). Oude waarden: `assets/street/stad2/schaduw_oud.json`, terug met LAB_SCHADUW=terug.
- Kantlijn op de helling opnieuw geplaatst: het gat is weg (`eind_snelweg.jpg`).
- `weg_check.py`: 19.990 palen, bomen en borden in het plan, 0 op de weg.
- Foto's `eind_*`: zes hoeken vanaf de straat, vier woonstraten dag en nacht. Geen losse vlakken, geen zwarte schaduw.
- Ritten: snelweg heen en terug, bocht_zuid, nieuwbouw en polder komen aan zonder hobbel. tuinstad_noord loopt vast bij (632,627), zoals op 28-12: bocht van 130 graden, de testbestuurder rijdt rechtdoor, de weg is vrij.

## 30-12, avond: fietsen, los spul en de parkeergarage
- Fietsen: 6.088 geteld, 230 met een wiel meer dan 15 cm op rijbaan of fietspad. 204 naar de stoep langs de band (`fiets_plan.py`, `wereld_fiets_stoep.py`), 24 pasten nergens en zijn weg, 2 hoorden bij een rek. In 182 tegels delen de banden het materiaal van de putroosters (AK_rooster): een telling op Prop_rubber mist die fietsen.
- Rekken met fietsen verschoven in -6_5, -1_6 en -5_-3; het rek in -8_4 had nergens plek (`rek_plan.py`). Kast in -9_2 verschoven.
- De "vuilniszakken" uit de eerste lijst waren zwarte fietsonderdelen: AK_vuilniszak wordt gedeeld.
- Trammasten op zijstraten (5 paar) langs de lijn verschoven met hun dwarsdraad; 6 masten op het fietspad van de Utrechtseweg opzij, dwarsdraad meegerekt (`mast_plan.py`).
- Parkeergarage: kolommen 12 cm de vloer en het plafond in. `import_basis` schrijft ook de gedeelde materialen in /Game/Stad/Materials opnieuw: daarna uit de reservekopie teruggezet.
- Licht in de garage: afstandsveld uit, lampen 2500 lm, belichting EV 4 tot 10 (was 6000 lm en vast 7,5; terug met LAB_GARAGE=terug). Lampen en belichting in het spel veranderen heeft geen zin: LabHeist zet ze elke tik terug zolang het label lab_own_parkeergarage erop zit.
- Terug: D:/RG_backup/hoeken_3012/v3 (props, garage, actors).
- Dubbele modellen: 71 gevonden, alle exact gelijk; 56 decoratie weg (een blijft), 15 pompen, palen en lantaarns alleen op de lijst (`dubbele_modellen_3012.md`, `wereld_dubbel.py`).
- Rek in -8_4 is weg met zijn fietsen.
- Foto's: `fotos_3012/rekken_en_masten.jpg`, `fotos_3012/garage_eindstand.jpg`.
- Eindritten (fps gemiddeld / laagste 1%): garage in 91/43, garage uit 81/43, nieuwbouw 83/27, snelweg uit 90/34, bocht zuid 87/17. Alles aangekomen, geen hobbels en geen botsingen. Slagboom gaat open en dicht.
- `rij_route.py` wil de ritten met komma's. Rijd garage_uit los: na garage_in staat de vorige taxi op de startplek.
- Start een nieuwe editor pas als de vorige helemaal weg is, anders mislukt het opslaan van een mesh.

# 30-12 avond: zwarte schaduw bij winkels en hapering in de bocht

## Hapering in de bocht (400, -312)
- Vier trage beelden achter elkaar (170, 80, 62, 70 ms), bij elke rit op dezelfde plek. Gemeten met Unreal Insights (`rij_route.py`, `LAB_ARGS`, `LAB_CSV=1`).
- Oorzaak 1: bij het laden van een nieuw stuk stad wacht het spel op alle modellen die nog klaargemaakt worden (`FinishCompilationsForGame`, 77 ms). Oorzaak 2: Unreal werkt na elk geladen bestand zijn bestandslijst bij (`Asset Registry Tick`, 20 tot 64 ms per beeld).
- Beide bestaan alleen als het project zelf gestart wordt. Daarom alleen in `TheLongWayOut_test.bat`: `Editor.AsyncStaticMeshPlayInEditorMode=2`, `...Distance=2` en `bUpdateDiskCacheAfterLoad=false`.
- Voor en na, dezelfde ritten: bocht 158/78/70/56 -> 100 ms, nieuwbouw 78/103/63/44 -> 42/82/39/48 ms, snelweg 43 -> 62/53 ms (een rit, kan toeval zijn).
- Wat over is: tien modellen van de oude binnenstad komen daar tegelijk binnen met auto's en voetgangers erop; daar moet het spel op wachten.
- `gezakt.py` telt poppen en auto's meer dan 4 m onder de straat: 0 na alle zeven ritten.

## Zwarte schaduw bij betreedbare gebouwen
- Zelfde oorzaak als in de woonstraten: het afstandsveld van de huistegels. Dat gaf ook het bleke blauwe licht overdag en de waas met groene gloed 's avonds in supermarkt 2 (aan, uit, weer aan getest).
- Opgeslagen (8 tegels): supermarkt 1 (7_2, 7_3), supermarkt 2 (-13_-5, -14_-5, -14_-6), kapper (-1_-8, -2_-8), snackbar (0_-7). Belichtingscorrectie van beide supermarkten van -1,5 naar -1,1 (`wereld_binnenlicht.py`), geen lampen erbij.
- Restaurant is goed, maar deelt tegels met museum en politie: samen met die twee doen. Kleding en tankstations: binnen nog niet gemeten (camera op straat).
- Na het opslaan gecontroleerd in een nieuw gestart spel (`LAB_NU=1`), dag en nacht: gelijk aan de proef. `TheLongWayOut_test.bat` zelf ook gestart: wereld geladen, instellingen actief, netjes afgesloten.
- Nog 32 tegels: museum, basis, politie, garage, restaurant, kleding, tankstations, autosloop, theehuis.
- Meten: `schaduw_gebouw.py` (speler blijft op straat, camera zoekt zelf een plek binnen). Terug: `LAB_SCHADUW=terug` met `LAB_KEYS`, `LAB_BINNEN=terug`; kopie in `D:\RG_backup\schaduw2_3012`.
- Foto's: `schaduw_<gebouw>.jpg`, links voor en rechts na.

## Scherpe hoeken (30-12, voorbereiding)
- 98 tegels geexporteerd, niets geplaatst. Reservekopie: `D:\RG_backup\hoeken2_3012`. Weghaallijst voor gras: 4.808 vlakjes in 37 tegels (`hoeken2_gras.json`).

# 31-12
## Scherpe hoeken
- 98 tegels geplaatst: 2 als proef (622,-153 en 287,-763), daarna de rest. 57 bomen van de weg af gezet, 0 zonder plek. Regen, lampen en gras opnieuw berekend. Steekproef van 6 plekken op de foto: goed.
- Losse fietsen op de nieuwe weg: 23 verplaatst als hele fiets, 1 weggehaald (geen plek). `fiets_plan.py` vindt ze aan de banden, `fiets_plan2.py` de rest aan het lakdeel (576 vlakken).
- Let op: `AK_vuilniszak` is ook de lak van zwarte fietsen. Een "stapel vuilniszakken" is dus meestal een fiets; nooit losse stukken verplaatsen. 7 tegels zijn daarom uit de reservekopie teruggezet en opnieuw gedaan.
- Terug: `D:\RG_backup\hoeken2_3012`.

## Lindes: dunne stam (goedgekeurd door Rafi)
- Oude stam 92 tot 129 cm dik op borsthoogte, nu ongeveer 50 cm. Alleen de punten van het model zijn verschoven (`linde_dun.py`, `linde_dun_ue.py`): zelfde driehoeken, LOD's, materialen en kroon. Kleinere LOD's worden opnieuw berekend.
- Het model had helemaal geen botsing. Nu een capsule van 26 cm straal om de stam. Speler en taxi stoppen ertegen.
- Iepen 35 tot 50 cm: goed. Kastanjes en eiken blijven zo.
- Terug: `D:\RG_backup\linde_3112`.

## Museumbewakers in het water
- Oorzaak: ver van het museum verdwijnt de vloer uit het geheugen, en de rem daarvoor werkte pas nadat het startscherm weg was. Opgelost in `LabHeist.cpp`. Twee keer 1,7 km weg en terug: 5 van 5 op de vloer.
- Testsprongen (`lab.goto`) naar een plek die nog niet geladen is laten de speler wel door de straat zakken: twee keer springen, met 18 s ertussen.

## Zwarte schaduw: laatste 32 tegels
Gemiddelde helderheid (0 tot 255) met de schaduw aan en uit:

| Gebouw | Dag | Nacht |
|---|---|---|
| Museum, hal | 119 -> 116 | 51 -> 51 |
| Museum, winkel en gangen | hooguit +9% | gelijk |
| Restaurant | 93 -> 104 | 54 -> 77 |
| Kledingzaak | 33 -> 67 | 20 -> 25 |
| Parkeergarage | 191 -> 191 | 63 -> 63 |
| Basis | 60 -> 62 | 26 -> 26 |
| Tankstation stad | 109 -> 105 | 50 -> 73 |
| Tankstation snelweg (buiten) | 116 -> 150 | 24 -> 65 |
| Politiepost (buiten) | 67 -> 80 | 56 -> 60 |
| Autosloop (buiten) | 116 -> 129 | 79 -> 84 |
| Theehuis (buiten) | 122 -> 126 | 7 -> 4 |

- Geen gebouw had een aanpassing nodig. Alleen supermarkt 1 kreeg een correctie van -1,1 naar -0,85, omdat het fruit overdag te donker was: 76 -> 85 overdag, 99 -> 109 's avonds.
- Bewakers en camera's kijken niet naar licht, dus die zien je even goed als eerst.
- `schaduw_gebouw.py` controleert nu eerst of de speler op straat staat. Zakt hij erdoor, dan springt de camera naar hem toe en klopt de meting niet.
- Terug: `LAB_SCHADUW=terug` en `LAB_BINNEN=terug`; lijsten in `D:\RG_backup\schaduw3_3112`.
- Foto's: `fotos_3112/schaduw_winkels.jpg` en `schaduw_overig.jpg`, steeds eerst voor en dan na.

## Parkeergarage in en uit vanaf de straat
- Vier ritten met `rij_route.py` (`straat_in_oost`, `straat_in_west`, `straat_uit_oost`, `straat_uit_west`): geen botsing, geen hobbel, 94 tot 103 fps.

## Voetgangers en fietsen bij de bomen
- Routes van alle 123 mensen 2,5 minuut opgenomen, 52 liepen. Niemand loopt door een stam. Bomen: 11.720 echte plekken uit de kaart (`bomen_plek.py`).
- Van de 5.156 fietsen stonden er 319 in een stam: 68 van de 69 in de 98 hoektegels stonden daar al voor vandaag.
- `fiets_boom.py` maakt het plan, `wereld_fiets_stoep.py` verplaatst: eerst 278 ernaast gezet (meestal minder dan 1 m).
- Op de foto bleek dat de brede parkbomen (kastanje, eik, populier) ver uitlopende wortels hebben (`boomwortels.py`: 1 tot 2,7 m). Tweede ronde: 251 fietsen uit stam en wortels, mediaan 1,4 m, meeste 3,1 m.
- Fout onderweg: het script keurde zonder weg in de buurt elke plek af (afstand tot een lege vorm is nan). Daardoor waren 23 fietsen weggehaald; die zijn uit de reservekopie teruggezet en gewoon verplaatst. Er is dus geen fiets verdwenen.
- 18 staan er nog, omdat er geen losse fiets te pakken was (meestal staat er een andere tegenaan). Plekken in meters: (-4.8, -812.1), (-119.9, -481.3), (-195.1, -744.7), (-148.3, -823.2), (-498.6, -615.1), (-576.1, 764.7), (-898.9, 764.5), (133.8, -722.2), (291.2, -494.0), (252.7, 630.5), (424.0, -736.0), (566.2, 190.9), (668.0, 145.7), (723.9, 69.9), (789.1, 156.3), (783.3, 477.0), (767.3, 990.2), (801.1, 282.8).
- Reservekopie: `D:\RG_backup\fietsen_3112` (tegels van voor de eerste verplaatsing).

## Eindcontrole in een vers gestart spel
- Kledingzaak, supermarkt 1 en tankstation snelweg: licht goed, geen zwarte vlekken (`fotos_3112/eindcontrole.jpg`).
- Ritten: `bocht_zuid` 97 fps, `nieuwbouw` 75 fps, beide zonder botsing of hobbel. Er blijven korte haperingen bij het laden: een piek van 146 ms bij (399, -312) in bocht_zuid.

