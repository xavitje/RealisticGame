# Niveau 7 – plan: de hele wijk (versie 1)

Geschreven op 27-11-2026 om 17:00, vóór het bouwen. Het logboek met de echte tijden staat in `niveau7_logboek.md`.

## Doel (uit Rafi's opdracht)

Meerdere straten tot één wijk, met LOD- en streaming-systemen. Klaar als: je in Unreal zelf door de wijk kunt lopen en
kijken, het er overal geloofwaardig uitziet (het niveau van de Reguliersgracht na ronde 4) en het vloeiend draait.

## De wijk

**Grachtengordel-Oost rond de Reguliersgracht**: van de Vijzelstraat (west) tot de Amstel (oost), van de Herengracht
(noord) tot de Prinsengracht (zuid). Ongeveer 800 × 800 m. Daarin: vier grachten (Herengracht, Keizersgracht,
Prinsengracht, Reguliersgracht), de Amstel, dwarsstraten (Utrechtsestraat, Kerkstraat, Reguliersdwarsstraat, Vijzelstraat),
het Thorbeckeplein, ±20 bruggen en naar schatting 2500–3000 panden. Dezelfde straat van niveau 6 ligt er middenin, zodat
de wijk direct naast de goedgekeurde straat te beoordelen is.

## Lessen die vanaf het begin gelden (uit LAB.md)

| Les | Wat het hier betekent |
|---|---|
| 1, 2 | GPU in elk renderscript; renders één tegelijk; **bouwen (CPU) wél parallel** per tegel |
| 5, 15 | maten meten, niet schatten (gebruikt: waalformaat, klinkers, gevelhoogtes uit 3DBAG) |
| 7, 8 | herhaling testen op afstand: in een wijk zie je honderden panden tegelijk |
| 9, 14 | slijtage waar het in het echt gebeurt; het karakter niet vervangen |
| 20–23 | licht in echte eenheden, camerameting; bloom begrensd |
| 26–28 | regels in code (`check_spec`), LOD's met hetzelfde silhouet, ouderrelaties zelf zetten |
| 29 | een plek wordt echt door wat eromheen staat: bomen, fietsen, blad overal, niet alleen aan één gracht |
| 30–33 | trianguleren vóór onderverdeling; reliëf alleen dichtbij; water met echte golven |
| 34–35 | **zelftest 3DBAG tegen OSM** (mediaan < 2 m); verzonnen dingen markeren |
| 36–39 | materialen als parameters naar Unreal; assets opslaan; één depsgraph per export; headless vs. editor |
| 40–43 | winter = moment van de foto's; textures oud maken, niet de modellen; blad boven de golven |
| 44–46 | botsingscontrole bij plaatsen; fps meten met de editor vooraan; materiaalslots na een boolean |

## Aanpak (wat nieuw is ten opzichte van niveau 6)

1. **Tegels van 100 m.** Alles (data, Blender-bouw, export, Unreal) per tegel. In Blender bouwt elke tegel apart, zodat ik
   vier tegels tegelijk op de CPU kan bouwen en een fout maar één tegel raakt.
2. **LOD op twee niveaus.** Per pand: LOD 0 (volledige gevel) voor gevels aan straat en water; in Unreal maakt
   **World Partition** de wijk streambaar (alleen tegels dichtbij laden) en **HLOD** vervangt verre tegels door één
   samengevoegd model. Nanite doet de detailafname binnen een mesh.
3. **Export zonder Cycles-renders per tegel**: alleen een paar controlebeelden in Blender; de rest beoordelen we in Unreal.
4. **Snellere export**: één FBX per tegel (in niveau 6 kostte het samenvoegen per huis 45 minuten).
5. **Speler**: een first-person karakter in Unreal (lopen met WASD, kijken met de muis), op ooghoogte 1,70 m.

## Stappen en tijdschatting

| # | Stap | Schatting |
|---|---|---|
| 1 | Plan, logboek, lessen doorlopen | 15 min |
| 2 | Wijk afbakenen, 3DBAG + OSM ophalen, zelftest | 15 min |
| 3 | `prepare_street` ombouwen naar tegels (fronten op alle straten en grachten, bomen/fietsen langs alle kades) | 45 min |
| 4 | Bouwscript per tegel (hergebruik `build_real_street`, bruggen, bladeren, fietsen) + test op één tegel | 60 min |
| 5 | Alle tegels bouwen (±64 tegels, 4 tegelijk) | 90 min |
| 6 | Export per tegel (in hetzelfde proces) | inbegrepen in 5 |
| 7 | Controlebeelden in Blender (winter), naast foto's | 20 min |
| 8 | Unreal: World Partition-level, import per tegel, HLOD bouwen | 60 min |
| 9 | Unreal: speler, licht, camera's, fps-meting, screenshots | 40 min |
| 10 | Controle en herstel van fouten (reserve) | 60 min |
| 11 | LAB.md, logboek afsluiten, uitleg zelf openen | 20 min |
| | **Totaal** | **±7,5 uur** |

## Risico's

- **Geheugen/tijd in Blender**: 2500+ gevels; daarom tegels en parallel bouwen.
- **Unreal-import van ±65 grote FBX's** en HLOD-bouw kan lang duren; de shadercompilatie de eerste keer ook.
- **Gevels op de goede plek**: in een wijk zijn er hoekpanden, binnenplaatsen en grote gebouwen (theaters, kerken,
  kantoren) die geen grachtenpand zijn. Die krijgen de 3DBAG-vorm met getekende ramen.
- **Kwaliteit verschilt per plek**: de Reguliersgracht kreeg vier rondes; de rest van de wijk krijgt in versie 1 dezelfde
  generatoren, maar geen eigen ronde. Dat is precies wat versie 1 moet laten zien.
