# Snelweg A: echte snelweg-aankleding (stadsaudit 09-12), review vóór Unreal

Renders (Blender Cycles OPTIX, 128 samples, 1920x1080): `rijden.jpg` (bestuurder richting stad, ANWB-portaal en
matrixportaal), `berm.jpg` (op de vluchtstrook langs de vangrail, hectometerpaaltje 31,2), `portaal.jpg` (vanuit de
wei: portaal over beide rijbanen, berm, sloot, populieren). Script: `tools/district/snelweg_review.py`.

## Wat er was
- Tegel 8_-9 ligt op het knooppunt zelf (district bedrijven). Snelweg A begint daar (844,-890) en loopt bijna meteen
  de stad uit: binnen de stadstegels ligt alleen een stompje in 8_-10 (district ring). De rest ligt in de polder
  (`polder_full.build_roads`), waar de snelweg alleen twee doorgetrokken lijnen, streepjes en één grijs blok als
  middenvangrail had: geen bermvangrails, geen paaltjes, geen borden.
- De audit-opname liep over de oude klinker-"land"-vlakken: in 8_-9 is dat het bedrijventerreinerf (sinds 40ae594
  grijs asfalt), in de ring-tegels (8_-10, 9_-9, ...) bleef het klinkers.
- Het losse bakstenen huisje in 8_-9 is `stad_81_2`, een bedrijfshal (type bedrijfshal, hoekkavel 42 x 31 m) die in
  de oude export een kale baksteendoos was; de huidige build_tile maakt er een echte hal van (`[hal] stad_81_2: front
  24 m, depth 29 m`), dus die is na de volgende tegelexport weg.

## Wat er veranderd is
- Nieuw `tools/district/snelweg.py` (`dress(line, z, coll, s_range)`): markering volgens NL-profiel (kantstreep
  0,15 m, deelstreep 3/9 m, vluchtstrookstreep 0,20 m), verzinkte W-profiel vangrails (310 mm, twee golven) op
  C-/sigmapalen om de 2 m met afstandhouders, reflectoren om de 50 m, aflopende einden; dubbele vangrail in de
  middenberm; groene hectometerbordjes om de 100 m beide kanten (km 31,0 bij het knooppunt); ANWB-portaal (s=330 m)
  over beide rijbanen met S100 Ring/Haven/Westpolder, S102 Havenstad Centrum en uitgaand A Polderveen/Oostmeer;
  matrixportaal (s=140 m) met LED-80 in rode ring per rijstrook; afstandsbord Polderveen 12 / Oostmeer 27 / Dijkdorp
  41; rond bord 100 met onderbord 6-19 h, beide richtingen. Fictieve plaatsnamen en routes.
- Borden: `tools/district/snelweg_tex.py` -> `assets/decals/snelweg/*.png` (Bahnschrift, DIN-letter).
- `polder_full.build_roads`: snelweg krijgt ZOAB (donkerder grijs) en `snelweg.dress` i.p.v. het blok en de losse
  lijnen. Bermen en sloten blijven van polder_full.
- `build_tile.py`: tegels met district `ring` krijgen gras (Rand_gras) i.p.v. klinkers voor het overgebleven land;
  waar Snelweg A door een tegel loopt, bouwt die tegel zijn eigen stuk dress (getest: 8_-10, alleen het begin, de
  aankleding start 28 m na het knooppunt).

## Tegels / exports die het raakt
- Stadstegels: alle `ring`-tegels (grond), 8_-10 (snelwegstuk). 8_-9 zelf verandert niet door deze stap.
- Polder-export (`polder_full`): heel Snelweg A tot de horizon.
- Niets in Unreal gedraaid; de tegels en de polder moeten na akkoord opnieuw geëxporteerd en geïmporteerd worden.

## Open
- Gras in de review is gras v2 (weide-plukken van gras_zode.py) rond de camera's; in Unreal plaatst PCG dat zelf.
- Geen verkeer, geen verlichting (NL-snelwegen buiten knooppunten zijn vaak onverlicht).
- De ring (A10-achtig) zelf heeft nog geen vangrails/portalen in de stadstegels: bewust niet aangeraakt.
