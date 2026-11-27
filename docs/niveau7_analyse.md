# Niveau 7 – analyse van versie 1 (28-11-2026)

Gevraagd door Rafi na het rondlopen in de wijk: waarom zweven er blaadjes, wat is het zwarte gat onder een gebouw,
waarom zijn sommige huizen alleen een kale muur, wat duurde er lang en waarom, wat kan sneller en beter, en hoe
krijgen we de fps omhoog voor een later, nog grotere speelbare game. Geen nieuwe renders gemaakt; alles hieronder
komt uit het logboek (`niveau7_logboek.md`), de tegelgegevens, de Unreal-logs en een telling over alle gevels.

## 1. Wat je zag en waarom

| Wat je zag | Oorzaak | Oplossing |
|---|---|---|
| **Zwart gat onder een gebouw** (afb. 2) | 3DBAG zet een muur op de echte maaiveldhoogte (tot +1,4 m); onze straat ligt vlak op 0. Ik verlaag de muren tot onder de straat, maar door een fout in mijn code alleen bij gebouwen die óók een gegenereerde gevel kregen. Gebouwen zonder gevel bleven zweven. | Altijd verlagen, bij elk gebouw. Eén regel. Plus een automatische controle: geen enkele muuronderkant boven de straat. |
| **"Het huis is geen huis, gewoon een muur"** (afb. 3 en 4) | Geteld over de hele wijk: 2007 straatgevelstukken kregen een gevel, **665 niet** (samen 3,2 km kale muur): 466 waren smaller dan 4,4 m, 104 lager dan 6,2 m (1–2 lagen), 95 hoger dan 20,5 m (grote panden). Daarnaast hebben 315 van de 1843 gebouwen helemaal geen herkende voorgevel (de herkenning kijkt alleen naar muren binnen 14 m van een straatlijn). Op al die plekken bleef de kale 3DBAG-muur staan. | Geen enkele straatmuur meer kaal: smalle stukken samenvoegen met de buurgevel of een smal éénraamshuis; lage panden krijgen een eigen type (pakhuisje, winkel, poort); hoge panden een 19e/20e-eeuws bloktype met dezelfde raamregels; voorgevelherkenning tegen alle straat-, stoep- en kade-randen. Zijmuren die boven lagere buren uitsteken krijgen echte zijgevel-details (ankers, blinde nissen, schoorsteen). Controle: 0 meter kale straatmuur, anders stopt de bouw. |
| **Zwevende blaadjes** (afb. 1) | Je screenshots tonen kale bomen met losse blaadjes in de lucht, terwijl dezelfde bomen bij mijn screenshots van 22:20 vol in het blad zaten. Unreal meldt op al je beelden "video memory has been exhausted (1 GB over budget)" en "ray tracing geometry 1,4 GB / 400 MB": de videokaart zat vol (twee editors tegelijk open, plus de hele wijk). Dan laat Unreal textures en delen van de bladkaarten vallen; wat overblijft zijn losse blaadjes. | Eerst geheugen omlaag (zie 3). Daarna controleren met één editor open. Als het dan nog gebeurt: de bladkaarten aan de takken vastzetten in de boomgenerator. |

## 2. Waar de tijd zat (logboek, 27-11, 16:57 – 22:48 = 5 u 51)

| Stap | Tijd | Opmerking |
|---|---|---|
| Plan, data ophalen, tegels maken, scripts | 9 min | Snel: hergebruik van niveau 6. |
| Fouten uit je eerste screenshots oplossen + testtegel | 18 min | |
| **85 tegels bouwen en exporteren** | **1 u 59** (4 tegelijk) | Per tegel: bouwen **15 s** (mediaan), exporteren **215 s**. 93 % van de tijd zit in de export: elke raamopening is een boolean-bewerking die pas bij de export wordt uitgerekend, en alles (54 mln driehoeken) gaat als één grote FBX per tegel. Eén tegel duurde 37 min. |
| Unreal-import, 1e poging | 1 u 25 **verloren** | Elk materiaalslot apart zetten liet Unreal de hele tegel ~100 keer opnieuw bouwen (8 min per tegel = 12 uur totaal). Gestopt. |
| Unreal-import, 2e poging | 25 min | Na de fix 20 s per tegel. |
| Unreal-level, pogingen 1–3 | 57 min, waarvan **47 min verloren** | Fout van mij in het script; Unreal bleef daarna stil openstaan en ik zag het pas toen je om status vroeg. Daarna een crash bij het opslaan (World Partition). |
| Materialen opnieuw + level, poging 4 | 25 min | Bij poging 2 bleken 76 van de 85 tegels toch zonder materiaal (grijs schaakbord): mijn "alles in één keer"-fix werkte niet. |
| Meting en screenshots | mislukt | Mijn Unreal-venster stond achter jouw MensenLab-venster; Windows remt het dan af tot 8 fps. |

Ongeveer **2 u 50 van de 5 u 51 was verloren tijd** (mislukte pogingen en stilstand). De echte werkstappen samen
waren ±3 uur.

## 3. Wat sneller kan

1. **Ramen zonder boolean**: openingen direct in de gevelgeometrie maken in plaats van met boolean-gereedschap. Verwacht:
   export per tegel van ±3,5 min naar enkele tientallen seconden; hele wijk ±20–30 min in plaats van 2 uur.
2. **Herhaalde onderdelen als instances**: ramen, deuren, trappen, hijsbalken, lantaarns, fietsen zijn steeds dezelfde
   paar vormen. Eén keer naar Unreal, daarna alleen posities. Kleinere FBX'en, snellere import, veel minder geheugen.
3. **Alleen veranderde tegels opnieuw**: per tegel een vingerafdruk van invoer + code; een fix in de bruggen bouwt alleen
   tegels met een brug opnieuw.
4. **Controles vóór Unreal** (een "keuring" per tegel, in seconden): kale straatmuur = 0 m, geen muuronderkant boven de
   straat, geen blad boven water of in de lucht, geen boom binnen 1,6 m van de kade, elk materiaalslot gevuld. Faalt er
   iets, dan stopt de bouw met een duidelijke melding, in plaats van dat jij het in Unreal moet vinden.
5. **Nooit meer stil wachten**: elke Unreal-stap krijgt een bewaker die de log leest en bij een Python-fout of crash
   direct stopt en het meldt; ik zet ook een tijdslimiet per stap.
6. **Meten in de game zelf, niet in de editor**: fps en screenshots via een losse game-build (`-game`), die niet wordt
   afgeremd als er een ander venster vooraan staat en niet concurreert met een tweede editor.

Verwachting met 1–5: de hele wijk van data tot Unreal in ±1 uur, zonder verloren pogingen.

## 4. Fps omhoog, ook voor een grotere speelbare game

Je idee klopt: **alleen renderen wat rond de speler is en wat hij kan zien.** Unreal heeft daar al alles voor; in
versie 1 gebruiken we het nog maar half.

| Techniek | Wat het doet | Status nu → plan |
|---|---|---|
| **World Partition-streaming** | Alleen tegels binnen een straal rond de speler zijn geladen (bv. 300 m); de rest staat niet in het geheugen. | Map is al World Partition, maar alles stond nog "altijd geladen". → Laadstraal instellen. |
| **HLOD** | Verre tegels als één samengevoegd, vereenvoudigd blok met één texture (de silhouetten van de stad blijven zichtbaar). | Nog niet gebouwd. → HLOD-bouw als vaste stap. |
| **Nanite** | Detail per pixel: een gevel op 500 m kost bijna niets. | Tegels wel, **bomen niet**: 890 losse bomen zonder Nanite met doorzichtige bladkaarten. Dat is de grote vreter (Unreal waarschuwt er zelf voor: "VSM non-Nanite marking overflow"). → Bomen als Nanite-foliage, als instances, en verre bomen als impostor (plaatje). |
| **Culling** | Wat achter een gebouw of buiten beeld is, wordt niet getekend. | Werkt automatisch; wordt beter met kleinere stukken (instances i.p.v. één tegel-mesh). |
| **Geheugen** | Videokaart vol = alles stort in. | Nu ±2067 materiaal-instances met veel 2K/4K-scans en hardware-raytracing over budget. → Raytracing-geometrie beperken (Lumen software-modus of alleen nabije objecten), virtuele textures, minder unieke materialen per tegel (variatie via parameters en vertexkleur in plaats van eigen materiaal per huis). |
| **Meten** | | Doel: 60 fps in een game-build op deze pc, met één editor dicht. |

Voor een veel grotere stad (Amsterdam binnen de ring is ruwweg 60 keer zo groot als deze wijk):
dezelfde aanpak schaalt, omdat de kosten dan afhangen van wat rond de speler staat en niet van de grootte van de stad.
Het bouwen moet dan per tegel incrementeel en op de achtergrond kunnen (punt 3).

## 5. Voorstel voor versie 2 (volgorde)

1. Gat onder gebouwen + kale muren: alle straatmuren compleet (nieuwe gevel-types, betere herkenning), met de keuring.
2. Ramen zonder boolean, herhaalde onderdelen als instances, incrementeel bouwen.
3. Bomen: Nanite-foliage/instances/impostors; blaadjes vast aan de takken.
4. Unreal: laadstraal, HLOD, geheugen (raytracing, textures, materialen), bewaker op elke stap.
5. Meten in een game-build; pas daarna screenshots voor jou.

Schatting: 4–6 uur werk, waarvan ±1 uur rekentijd. Unreal is daarbij twee keer nodig (±30 min elk); dat stem ik met je
af, zodat het niet botst met de MensenLab-thread of Fab-installaties.
