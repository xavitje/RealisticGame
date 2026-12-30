# Speeltest 29-12: stoephoekjes en parkeergarage (uitgevoerd 30-12)

## Groene driehoeken bij Woonerf B
- Oorzaak: het gazon van de oude nieuwbouwtegels (`NB_gras`, soms het tuinpad `NB_tegels`) ligt op 3 cm, de nieuwe straat op 0 cm. De nieuwe stoep heeft ronde hoeken, het gazon rechte: de punt steekt eronderuit op de straat.
- `wereld_grond3.py` met `LAB_STAP=tel` vindt hier 0 vlakken: `NB_gras` staat niet in zijn lijst, en hoort daar ook niet in, want dan verdwijnen de voortuinen.
- Nieuw: `tools/city/gazon_scan.py` (kiest de vlakjes op de rijbaan; voortuinen raken de rijbaan nergens) en `wereld_gazon_hoek.py` (haalt precies die vlakjes weg en slaat een tegel over als hij veranderd is).
- Gedaan: -14_-5 (37 vlakjes) en -14_-4 (31 vlakjes), samen 18,8 m2. In deze tegels steekt geen ander materiaal boven de rijbaan uit.
- Uitlezen gaat zonder Unreal: `tools/city/tegel_fbx.py` leest de FBX van de oude tegels en van de nieuwe grond in Blender. `wereld_gazon_hoek.py` zoekt de vlakken in Unreal op plaats terug.

- **Eerste proef niet af** (foto's `hoek_noord`, `hoek_boven`): de staande zijkanten bleven staan. De "oude rechte stoepband" is het tegelblok `NB_tegels` van 12 cm, niet de oude stoepplaat: van de oude straat is in deze twee tegels niets over. Het zoekscript neemt nu ook staande vlakken mee; tweede proef volgt.
- Stoepband die leek op te houden: opgelost in `grond3.py` (dd3dba7), 285 grondtegels opnieuw geexporteerd, nog niet in het spel.

## Parkeergarage
- Rijtest in het spel: erin en de helling op, de helling af en eruit, zonder botsing; gemiddeld 91-94 fps, laagste 42-48. De slagboom gaat open en dicht, het uiteinde blijft horizontaal (foto's `slagboom_*`).
- Opgevallen: overdag is de garage van buiten gezien erg donker.
- Alleen de rechte rit vanaf de straat is getest, niet het indraaien.
- Model, slagboom en grondtegels: zie commit 43e336f. `import_basis.py` niet in een editor met de hele Wereld draaien: de materiaalcontrole aan het eind loopt dan tegen de grens van de videokaart (crash, D3D12 descriptors).
- `rij_route.py <map> garage_in,garage_uit,slagboom`: de garage in en de helling op, de helling af en eruit, foto's van de slagboom.

Reservekopie: `D:\RG_backup\hoeken_3012` (tegels, garage, slagboom, oude DLL, alle actoren van de Wereld).
