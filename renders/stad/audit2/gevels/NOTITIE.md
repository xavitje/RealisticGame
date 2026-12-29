# Meer variatie in gewone gevels (stadsaudit 09-12)

`lineup_0` t/m `lineup_5` en `straat_a/b` komen uit `tools/facade/winkels_review.py --plain`: 16 willekeurige gevels uit `gevel.random_spec`, zonder winkels.

Nieuw in `gevel.py` en `matlib.py`:
- Twee nieuwe baksteenscans, die al in de repo stonden maar nog niet gebruikt werden:
  - `baksteen_oud` (red_bricks_02): verweerd, met grijze voegen;
  - `baksteen_bont` (mixed_brick_wall): handvorm, rood, zwart en wit door elkaar.

  Ze krijgen hun eigen kleur, alleen iets lichter of donkerder, en zijn geschaald naar waalformaat (62 mm), zoals baksteen_donker.
- Stuc: vier kleuren erbij (grijsgroen, warmgeel, roze-beige, grijsblauw), nu zeven in totaal.
- Kozijnen: crème, ossenbloedrood en grijsblauw erbij, naast wit, groen en zwart.

Dit geldt voor alle gevels zodra een tegel opnieuw wordt gebouwd. De grachtengordel-v1 en de Wijk gebruiken dezelfde `random_spec`.
