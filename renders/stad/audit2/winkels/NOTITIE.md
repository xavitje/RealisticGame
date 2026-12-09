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

## Na Rafi's akkoord (09-12, "ja goed")

- **Lage etalage**: het glas begint ~0,4 m boven de stoep, met een lage stallriser en een onderbroken hardstenen plint. De pui loopt nu van muur tot muur naast de huisdeur.
- **Eigen winkeldeur**: aan het eind van de pui zit een glazen deur in een portiek van 0,85 m diep, met glazen zijwangen, een hardstenen vloer en een duwstang. De huisdeur blijft de opgang naar de bovenwoningen.
- **Verdeling over de stad** (`winkels.pick`, aangeroepen vanuit `build_tile.style`):
  - Stadshart: alles door elkaar, veel kleding, horeca, opticien, bank.
  - Oude stad: souvenirs, cafés, restaurants, coffeeshops.
  - Grachten west: horeca, bakker, kapper, makelaar, bloemist.
  - Woonwijken (gordel, tuinstad): alleen hoekwinkels, zoals buurtsuper, bakker, café, kapper, snackbar en tabak.
  - Twee gelijke types naast elkaar komen niet voor.
- **Eigen tegelmesh**: de winkelspullen gaan als `tile_<k>_winkel` naar Unreal, met een eigen materiaalbudget van ≤60 voor Nanite. Zonder die scheiding werd het hoofdmesh te grof samengevoegd. `build_district` en `wereld_stad2` kennen het achtervoegsel, maar zijn nog niet gedraaid.
- **Testtegels** -9_0 (oude stad) en -2_-8 (gordel): tile_guard schoon. Straatbeelden staan in `tegel_<k>_a/b.jpg`.

## Open

1. `_winkel` van -9_0 heeft 90 materialen; die worden samengevoegd tot 52 met stap 0,54. Fruit- en bloemkleuren lopen daardoor deels in elkaar over. Dat kan beter door minder losse kleuren te gebruiken.
2. Het hoofdmesh blijft grof samengevoegd (-9_0: 240 naar 59 materialen, stap 0,21). Elk huis heeft zijn eigen baksteen-, kozijn- en deurmateriaal. Dat was al zo vóór de winkels.
