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
- Kleine oversteken zonder brug: (-491,-106)-(-450,-108), (-488,328)-(-465,318) en (-472,-126): open water.
- (-488.8,-331.6): gracht met kade, geen brug. (-20,-430): gewone straat.
- Twee lampen op het Museumplein blijven 's nachts donker: ze zitten in een samengevoegd model zonder licht op die plek.
- Snelweg bij stuk 9_-10: loopt door, klein kleurverschil op de naad.
- Een deel van de straatbomen heeft witte, blokkerige bladeren (kaartjes zonder doorzichtigheid). Was er al: foto's van 12:09 (voor de mislukte import van 12:41) en 14:42 zijn gelijk. Oorzaak niet uitgezocht.
- Langs de rivierkade in stuk 5_-11 ligt een smalle strook gazon die lichter is dan de weide ernaast; welk materiaal dat is, is niet nagekeken.
- De nieuwe controlefoto van een gewone straat (straat_1/2) mislukte: de camera stond in het water. De straten bij brug 3 en 8 zien er goed uit.
- Zwemmen over de oude grasstrook in de haven is niet echt gezwommen: op twee foto's drijft de speler op die plek in open water.
