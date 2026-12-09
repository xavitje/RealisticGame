# Stadshart: het plein (tegel 1_5), stadsaudit 09-12

Renders (Cycles OPTIX, 128 samples, 1920x1080, nog níet in Unreal):

- `straat.jpg`: lopend door de winkelstraat vanaf het zuiden. Rechts de terrassen, links de linden en fietsenrekken, achterin het plein en het water.
- `terras.jpg`: vanaf het plein naast de fontein, kijkend naar de cafés aan de oostrij.
- `overzicht.jpg`: vanaf een eerste verdieping aan de overkant van de weg. Je ziet het hele plein, de fontein, de kade en de gracht.

## Wat er was

Het stadsplan heeft in stadshart geen plein. Er lag een klinkerstraat van 8 m (x 104–112) tussen het westblok (0_5) en de winkelrij (oost). Ten noorden daarvan lag een grasveld tot aan het water.

## Wat er nu is (`tools/district/plein.py`, `plein_tex.py`)

- **Bestrating**: één voetgangersplein. Het beslaat de straat (y 531–554), het veld tot de weg (y 554–580) en een kadestrook langs de gracht (x 61–100). Rode gebakken klinkers liggen in keperverband; de textuur is procedureel met voegen van 4 mm (`assets/decals/plein/keper_*.png`). Er zijn banden van blauwe hardsteen, goten en een hardstenen kadeafdekking. Langs de weg ligt een granieten band met Amsterdammertjes, 1,6 m uit elkaar.
- **Terrassen**: drie terrassen met rieten bistrostoelen en marmeren tafeltjes. Ze hebben parasols in drie kleuren: crème, donkergroen en bordeaux. Twee terrassen staan aan de oostrij, één aan de noordgevel van het westblok.
- **Fontein**: een hardstenen bassin met een zuil en een schaal, met een bronzen reiger erop. Bewust bescheiden gehouden, en zonder bestaand beeld of logo.
- **Straatmeubilair**: zes linden in gietijzeren boomroosters, zes lantaarns (dezelfde `lamp_post` als de rest van de stad) en vijf houten banken. Daarnaast vier groene afvalbakken en fietsenrekken vol fietsen: 2×4 nietjes in de straat en 3 aan de kade.
- De eigen fietsen, lantaarns en aankleding van de tegel binnen het plein vallen weg; het plein brengt zijn eigen spullen mee.

## Open punten / vragen aan Rafi

1. Aangesloten (Rafi koos 'Ja, autovrij'): `build_tile.py` bouwt het plein mee met tegel 1_5 (`plein.TILE`). Het meubilair zit in `tile_1_5_props` met een eigen materiaalbudget; de linden worden boomplekken voor de Unreal-bomen (`tile_1_5.json`). tile_guard is schoon. In het stadsplan zelf (`stadsplan_v2.json`) staat de straat nog als `aansluiting`; er is geen verkeersnet dat hem gebruikt.
2. Bomen (09-12): `linde_2` is een low-poly download met bladkaarten van ~75 cm (stripfiguurblad) en is eruit (`polder2.SKIP`, ook in `wereld_stadbomen.py`). `linde_1` stond op losse steltwortels tot ~1,1 m; die vallen er nu af bij het importeren (`polder2.ROOTS`). Kastanje en rode eik kloppen van dichtbij. In Unreal moet het proto `SM_tile_proto_linde_1` daarvoor opnieuw worden geëxporteerd.
3. **Amsterdammertjes**: ze hebben de ossenbloedrode stadskleur. In laag zonlicht lezen ze oranje; als dat stoort, maak ik ze donkerder.
4. **Bovenleiding**: de draden van de tram boven de weg (`overzicht`) komen uit de tegel en horen niet bij het plein.
5. De fontein staat stil water; stromend water komt pas in Unreal (Niagara).
