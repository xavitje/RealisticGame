# Niveau 8 – plan: leven in de wijk

## Doel (uit Rafi's opdracht van 26-11-2026)
"Mensen (MetaHuman), auto's met nepmerken, vogels en verkeer. Klaar als: de wijk levend aanvoelt, en niets je meteen
uit de illusie haalt." Niveau 9 (vertical slice) slaan we over (Rafi, 28-11-2026): na dit niveau begint de echte game.

## Wat er al ligt
- Wijk v2 in `unreal/RealismLab`, map `/Game/Maps/Wijk`: 85 tegels, Nanite, alles altijd geladen, 82-107 fps in de editor.
- Pieter en Anne als MetaHuman in `unreal/MensenLab` (4 kledingsets elk, 48 animaties: lopen, idle, zwaaien, dansen,
  door een raam kijken).

## Aanpak
1. **Mensen naar de wijk.** MetaHuman-plugin aan in RealismLab, de personages overzetten. Er komen ±10 extra mensen bij
   uit de MetaHuman-presets (verschillende leeftijden, lengtes uit de Nederlandse gemiddelden), in gewone novemberkleding.
   Zonder variatie zie je klonen naast elkaar lopen; dat haalt je direct uit de illusie.
2. **Looproutes.** Uit de OSM-data van niveau 7: stoepen, kades, bruggen. Voetgangers lopen 1,2-1,5 m/s over die routes,
   sommigen staan stil (idle, door een raam kijken), soms een paar samen. Drukker op de Utrechtsestraat, rustiger aan de
   grachten. ±150 mensen in de wijk.
3. **Fietsers.** De meest Nederlandse beweging in de straat; fietsen rijden over de rijbaan met 15-18 km/h.
4. **Auto's met nepmerken.** Geparkeerd langs de grachten (daar staan er in het echt veel) en een paar rijdende auto's
   die de echte rijrichting volgen. Logo's vervangen door eigen verzonnen merken, gele Nederlandse kentekens met
   verzonnen nummers.
5. **Boten.** Een rondvaartboot en een paar sloepen die over de grachten varen (eigen model, script in Blender).
6. **Vogels.** Meeuwen in de lucht en op palen, duiven op straat, eenden/meerkoeten op het water.
7. **Controle "niets haalt je uit de illusie".** Een vaste lijst die een script nakijkt: mensen door elkaar of door
   auto's heen, glijdende voeten, dezelfde persoon twee keer vlak bij elkaar, auto's door mensen, vogels in muren,
   en de fps (doel: ≥ 60 in Play).

## Prestaties (RTX 4060 Ti, 8 GB)
MetaHumans zijn zwaar. Dichtbij (< 20 m) volledig met echt haar, verder weg lagere LOD's zonder haarstrengen, voorbij
±150 m onzichtbaar. Animaties worden gedeeld zodat 150 mensen niet 150 keer apart berekend worden.

## Nodig uit Fab (Rafi downloadt, ik controleer de licentie per item)
| Wat | Waarom | Kandidaat |
|---|---|---|
| 3-6 Europese stadsauto's (hatchback, bestelbus) | zelf modelleren oogt niet echt | Vehicle Variety Pack (gratis), City Sample Vehicles (gratis, wel Amerikaans) |
| Fietser-animatie | geen fietsanimatie in wat we hebben | Cyclist Animated / Cyclists Animated Bundle |
| Duif, meeuw, eend met animaties | vogels met echte bewegingen | Pigeon, Seagull, Birds Pack |

## Stappen en tijdschatting
| # | Stap | Fab nodig? | Schatting |
|---|---|---|---|
| 1 | Mensen overzetten + 10 extra mensen | nee | 60 min |
| 2 | Looproutes en voetgangers | nee | 90 min |
| 3 | Fietsers | ja | 45 min |
| 4 | Auto's, nepmerken, kentekens | ja | 90 min |
| 5 | Boten | nee | 45 min |
| 6 | Vogels | ja | 45 min |
| 7 | Controle, Play-test, fps, beelden, LAB.md | nee | 60 min |

Tijdens de Unreal-stappen moet de pc vrij zijn (editor vooraan, anders kloppen fps en screenshots niet).
