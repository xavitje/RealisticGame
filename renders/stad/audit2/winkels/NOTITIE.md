# Winkeltypes (stadsaudit 09-12): review vóór tegels en Unreal

Renders (Cycles OPTIX, 96 samples, 1920x1080) uit `tools/facade/winkels_review.py`, in een verzonnen straat van 14 m van gevel tot gevel:

- `lineup_0` t/m `lineup_6`: recht van de overkant, 2 à 3 winkels per beeld. Samen tonen ze alle 19 types.
- `straat_a`, `straat_b`: twee straatbeelden op ooghoogte, langs beide gevelrijen.

## Wat een winkel nu is

Tot nu toe kreeg elke winkel dezelfde kale pui: glas, een plint en een gekleurd fasciabord. Nu kiest `winkels.apply(spec, type)` per winkel een type. Dat bepaalt eerst de kleuren van het kozijn en het fasciabord. `winkels.dress()`, aangeroepen vanuit `gevel.shopfront`, voegt daarna toe:

- **Naam op het fasciabord**: een verzonnen naam, bij cafetaria's, apotheek, bank en dergelijke verlicht. Er staan nergens echte merken; ook de brouwerij "Drie Bogen" en de "Lage Landen Bank" zijn verzonnen.
- **Zonnescherm** (gestreept doek met volant en armen) of **uithangbord** aan een smeedijzeren arm, met aan beide kanten de goede kant leesbaar.
- **Etalage**:
  - broden op planken bij de bakker, een toonbank met vlees bij de slager;
  - etalagepoppen bij de kledingzaak, tijdschriftenrek bij tabak & lectuur;
  - huiskaarten bij de makelaar (de foto's zijn uitsneden van onze eigen renders), Delfts-blauwe borden bij de souvenirwinkel;
  - doosjes bij de apotheek, brillen op standaards bij de opticien, fietsbanden bij de fietsenmaker;
  - aanbiedingsposters bij de super, matglasfolie met blad bij de coffeeshop, vitrage bij het bruine café;
  - verlichte menubakken bij de snackbar en de shoarma/pizzeria.
- **Op de stoep**:
  - een terras en stoepbord bij het restaurant, een bank en krijtbord bij het café;
  - kratten groente en fruit op een kraam bij de super, emmers bloemen op een trap bij de bloemist;
  - ansichtkaartenmolen, klompen en tulpen bij de souvenirwinkel, krantenborden bij tabak;
  - fietsen bij de fietsenmaker, een statafel bij de snackbar, een barbierspaal, plantenbakken bij de kapsalon;
  - een geldautomaat in een natuurstenen paneel bij de bank.

Types: restaurant, bruin café, coffeeshop, souvenirs, buurtsuper, kleding, barbier, kapsalon, bakker, slager, bloemist, snackbar, shoarma/pizzeria, tabak & lectuur, apotheek, opticien, fietsenmaker, makelaar, bank.

De textures maakt `tools/facade/winkels_tex.py` (PIL); ze staan in `assets/decals/winkels/`.

## Nog niet gedaan (pas na Rafi's akkoord)

1. **Verdeling over de stad**: nog niet aangesloten in `build_tile`. Plan: centrum- en winkelstraten krijgen dicht op elkaar alle types; in de woonwijken alleen op hoeken de buurtsuper, bakker, kapsalon, snackbar en tabak.
2. **Meer variatie in gewone gevels** (kleuren, baksteen, lijsten, raamtypes): nog niet gedaan.
3. **Pui-hoogte**: de etalage begint nu op 1,05 m (de bestaande plint van gevel.py). Echte winkelpuien hebben vaak glas vanaf ~0,4 m. Dat kan lager als Rafi het wil.
4. **Winkeldeur**: elke winkel gebruikt nu de huisdeur naast de pui als ingang; er is geen aparte deur in de pui.
