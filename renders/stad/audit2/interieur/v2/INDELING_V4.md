# Kamers v4: indeling met regels en automatische checks (10-12)

Rafi (via de coördinator, 10-12): niets zweeft, meubels staan naar hun gebruik, een vrij looppad van ~80 cm van de deur de kamer in, niets in de deur of de draaicirkel, kantoren 2-4 bureaus met gangpaden, keukens blijven zoals ze zijn.

## Regels (tools/room/interior_v2.py)
- De deur zit altijd in een achterhoek. De muur aan de deurkant is het looppad; het zware meubilair staat aan de andere muur.
- Woonkamer (oneven): de bank tegen de verre zijmuur, kijkend naar de tv op een lage kast tegen de deurmuur. De salontafel staat ertussen, de fauteuil bij het raam gedraaid naar de salontafel. De eettafel staat achterin met stoelen, zonder stoel aan de looppadkant.
- Woonkamer (even): de bank tegen de achtermuur in de verre hoek, met de salontafel ervoor en de fauteuil schuin ernaartoe. De boekenkast staat aan de zijmuur, de schemerlamp ernaast.
- Slaapkamer (v4c, na de review): het tweepersoonsbed staat met het hoofdbord tegen de verre zijmuur en is helemaal zichtbaar. Aan beide kanten staat een nachtkastje met lamp. Er staat één stoel tegen de muur bij het raam, de kamer in gekeerd. De kledingkast (hout, geen witte doos meer) staat in de verre hoek tegen de achtermuur; tegen de deurmuur zou het looppad onder 80 cm komen.
- Kinder- en studentenkamer: het eenpersoonsbed met het hoofdbord tegen de achtermuur, met het nachtkastje met lamp ernaast. Op de vloer liggen alleen tassen, schoenen, manden en speelgoed; geen stapels dozen of wasgoed meer (die lazen als planken).
- Studentenkamer: het bureau tegen de deurmuur bij het raam, de stoel aan het bureau ernaartoe.
- Kantoor: twee bureaus tegen de verre muur, met de mensen naar de muur gekeerd en de stoelen aan de gangpadkant. Het whiteboard hangt aan de gangpadmuur. De deurhelft van de kamer is het gangpad.
- Lege kamer: de dozen staan in de verre helft. Een gestapelde doos staat altijd op een andere doos.
- Wat op een tafel staat, staat op de echte tafelhoogte (van het model), niet op een vaste 0,60 m.

## Checks (tools/room/layout_check.py, met zelftest)
- **Zweven:** alles staat op de vloer, op iets anders, hangt aan het plafond of zit met de rug tegen een muur.
- **Overlap:** twee meubels staan niet in elkaar. Stoelen onder een tafel of bureau mogen wel.
- **Deur:** niets staat in de deuropening plus de draaicirkel van het blad (0,9 m).
- **Stoelen (v4c):** elke stoel staat aan een tafel of bureau (gemeten 0,3-0,9 m voor de stoel) of met de rug tegen een muur. Geen stoel kijkt naar het raam, tenzij er een bureau voor staat. Voor de richting is aan elk stoelmodel gemeten waar de rugleuning zit.
- **Looppad:** er is een route van minstens 80 cm breed van de deur tot 1,5 m van het raam. Dit wordt berekend met een rooster van 5 cm, waarbij muren en meubels 40 cm worden opgeblazen.

Elke kamer wordt gebouwd en gecheckt. Faalt een check, dan wordt de deur of variant opnieuw gegooid (maximaal 8 pogingen) en blijft de eerste schone variant over. De nacht gebruikt dezelfde poging. Het rapport per kamer staat in `layout_rapport.json`. Alleen checken, zonder te renderen, kan met `--check=1` (circa 30 s voor alle kamers).
