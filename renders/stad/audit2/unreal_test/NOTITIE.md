# Unreal-test 09-12: testtegels in /Game/Maps/Wereld

Tegels 1_5, 0_5 (plein), -9_0 (oude stad, winkels), -2_-8 (gordel, winkels), 8_-9 en 8_-10 (snelweg) gebouwd en
geïmporteerd in /Game/Stad2Tegels, met de nieuwe meshes _props, _winkel (geprint) en _waar (waren). Daarna geplaatst met
wereld_stad2.py (LAB_KEYS) en wereld_stadbomen.py: 136 bomen, linde_1 en kastanje_1.
Ook gedaan: klinker_tint (MI_Real_klinkers) en SM_tile_proto_linde_1 opnieuw, zonder steltwortels.

Shots in de editor, 1920x1080, Nanite-pool uit de ini (1024 MB). Fps is gemeten over de laatste 120 frames voor elk shot:

| shot | fps |
|---|---|
| gordel_-1_-8 | 54.9 |
| stadshart_1_5 | 55.9 |
| plein_0_5 | 55.9 |
| tegel_-9_0_a | 56.1 |
| tegel_-9_0_b | 40.6 |
| tegel_-2_-8_a | 23.8 |
| tegel_-2_-8_b | 50.4 |
| snelweg_8_-9 | 53.4 |
| snelweg_rijden | 52.7 |

## Kapot of open
- Snelweg 8_-10: er ligt water over het asfalt. De weg spiegelt en de strepen steken erboven uit.
  - Plane361, de 100 m-waterplaat op -1,07 m, is uitgezet en staat nu ook in dry_water.json onder "ring". Dat hielp niet.
  - Waarschijnlijk ligt de zee (een waterbody zonder landschap) rond 0 m, terwijl de weg in de tegel op 0 m ligt.
  - Oplossing: de snelweg-tegels hoger leggen, of de zee daar wegknippen.
- Aan het eind van de snelweg ligt een bakstenen kademuur dwars over de weg.
- Bomen achter de snelweg: kale takken steken uit de kruinen, net als eerder bij de scans.
- -9_0 en -2_-8: de winkelkant ligt in de schaduw en is erg donker vergeleken met Blender.
