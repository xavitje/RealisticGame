# Realism Lab – Lowland Games

Een lab om stap voor stap te leren wat een render (en later een game) écht realistisch maakt.
Elk niveau bouwt voort op het vorige; de testscène van niveau 0 blijft altijd hetzelfde, zodat we kunnen vergelijken.

## Regels van het lab

1. **Alles is een script.** Niets met de hand in Blender klikken. Scènes, assets en renders komen uit `tools/`.
2. **Alleen legale bronnen.** Eigen procedureel werk, CC0 (Poly Haven, ambientCG) of bronnen uit de toolset hieronder
   met een licentie die een commercieel uitgebrachte game toestaat (regels per bron in `ATTRIBUTION.md`).
   Nooit Google Maps/Street View, willekeurige internetfoto's of echte merken/logo's.
3. **Elke bron gelogd** in `ATTRIBUTION.md` (wat, waar vandaan, licentie).
4. **Echte eenheden.** 1 Blender-unit = 1 meter. Echte brandpuntsafstanden, sensor 36 mm.
5. **Vaste meetopstelling.** Camera's en objectposities staan als constanten bovenin
   `tools/lookdev/build_lookdev_scene.py` en veranderen niet tussen niveaus.

## Engine-keuze

**Unreal Engine 5 (5.8) + Blender.** Gekozen door Rafi op 26-11-2026.

- **Blender is de bron van waarheid**: geometrie, schaal, materialen en scène-opbouw ontstaan in Blender-scripts en gaan van daaruit naar Unreal.
- **De Blender Cycles-lookdevscène blijft de neutrale referentie.** Een path tracer met gekalibreerde belichting is
  de maatstaf waartegen we Unreal later vergelijken.
- **Planning engine** (Rafi, 26-11-2026): niveau 4 (schuur) en niveau 5 (gevelgenerator) in Blender/Cycles; niveau 6 brengt
  wat in Blender gemaakt is naar Unreal Engine 5.

## Gereedschap

| Tool | Rol |
|---|---|
| Blender (5.3, ook 4.5 LTS aanwezig) | Bron van waarheid: modelleren, scène-opbouw, Cycles-referentierenders. Alles via Python-scripts. |
| Unreal Engine 5.8 | Realtime doel-engine (vanaf niveau 4): Lumen/Nanite, game-belichting. Bewerkingen via Unreal Python editor-scripts in `tools/unreal/`. |
| Quixel Megascans (via Fab / Fab-plugin in Unreal en Blender) | Gescande materialen, oppervlakken en props van hoge kwaliteit. |
| Fab.com | Marktplaats voor overige assets. Alleen gebruiken met een licentie die een commerciële game toestaat. |
| Poly Haven | CC0 HDRI's, texturen en modellen; eerste keus voor neutrale referenties. Via `tools/fetch_assets.py`. |
| BlenderKit | Extra materialen/modellen in Blender. De licentie verschilt per asset, dus elke asset afzonderlijk controleren. |
| Substance 3D Painter | Textureren met de hand waar scripts tekortschieten (slijtage, randen, vuil op unieke props). |

### Handwerk binnen de regel "alles is een script"

Substance 3D Painter en de Unreal-editor zijn GUI-tools. Daarom:

1. **Eerst scripten.** Gebruik Painter alleen waar procedureel werk echt tekortschiet. Kies waar mogelijk
   Substance Designer-`.sbsar`-bestanden die door een script worden aangestuurd, of de Python API van Substance.
2. **Projectbestand bewaren.** Het `.spp`-project komt in `assets/` (naast de asset waar het bij hoort), via LFS.
3. **Vaste export.** Texturen altijd exporteren met één vast, opgeslagen exportpreset (in de repo). Nooit losse exportinstellingen.
4. **Handwerk loggen.** Noteer in dit bestand, bij het niveau, wat met de hand is gedaan, in welk bestand en waarom het niet in een script kon.
5. **Unreal-editor.** Imports, materiaalinstances, levelopbouw en renderinstellingen gaan via Unreal Python
   editor-scripts in `tools/unreal/`. Wat toch met de hand moet, wordt op dezelfde manier gelogd.

## Mappen

| Map | Inhoud |
|---|---|
| `tools/` | alle scripts (`tools/unreal/` voor Unreal Python editor-scripts) |
| `assets/hdri/` | HDRI's (via `fetch_assets.py`) |
| `assets/scenes/` | gegenereerde `.blend`-bestanden |
| `refs/` | referentiemateriaal (alleen legaal) |
| `renders/` | render-output |
| `media/` | geselecteerde beelden per niveau |

Binaire bestanden (exr, png, blend, glb, …) gaan via Git LFS (`.gitattributes`).

## Vaste wensen van Rafi (meenemen in het eerstvolgende niveau waar het past)

- **Drijvende blaadjes op het water** (gevraagd bij de goedkeuring van niveau 5, 27-11-2026). Gedaan in niveau 6; blijft standaard bij water.

## Lessen (blijvend, bijwerken na elk niveau)

Wat we geleerd hebben en voortaan standaard doen. Nieuwe lessen hier toevoegen, met het niveau waar ze vandaan komen.

**Renderen en snelheid**

1. **GPU altijd in het script zetten** (N2). Apparaatvoorkeuren staan niet in een `.blend`; een script dat een opgeslagen scène opent,
   rendert anders stil op de CPU (±15× trager, GPU ±10%). Elk renderscript roept `tools/lookdev/cycles_gpu.py:use_gpu()` aan.
   Controleer vóór een lange batch de regel `Cycles device: OPTIX` in de log.
2. **Eén render-proces tegelijk op deze GPU** (N2). Twee Blenders tegelijk op de RTX 4060 Ti (8 GB) waren trager (38 s vs 16 s).
   Parallel alleen voor CPU-werk (scènes bouwen, bakken, analyses).
3. **Eerst proefrenders** (64 samples, kleine selectie) vóór de volle batch; alle beelden bekijken, niet alleen de eerste.
4. **Lange batches via het `.bat`-bestand**, met log in `renders/*.log`; nooit een `blender.exe` stoppen zonder de opdrachtregel
   te controleren (Rafi's eigen Blender-venster heeft geen argumenten).

**Maten en realisme**

5. **Meten, niet schatten** (N2). Echte Nederlandse maten opzoeken (waalformaat 210 × 100 × 50 mm, voeg 10–12 mm, stoeptegel
   30 × 30, Hollandse pan ±23 cm dekbreedte) en de scan meten (autocorrelatie van de hoogtekaart). Mijn oogschatting "30% te groot"
   bleek 12%. Poly Haven-metadata kan fout zijn (`roof_09`: 4 m opgegeven, ±2.7 m echt).
6. **Scan kiezen op type, niet alleen op uiterlijk** (N2): eerst controleren of het patroon Nederlands is
   (tegelformaat, pansoort, verband) voordat je gaat tunen.
7. **Herhaling testen op 10 m of meer** (N2). Een vlak van 2 m verbergt herhaling; op 10 m viel een herhalende scheur meteen op.
   Unieke details (scheuren, vlekken) horen in een decal-laag, niet in de basistextuur.
8. **Anti-herhaling moet de structuur respecteren** (N2): bij stenen/tegels hele rijen verschuiven met een veelvoud van de
   steenmaat (gemeten), nooit vrij mengen (dan breken voegen). Vrij mengen alleen bij structuurloze oppervlakken.
9. **Slijtage zit waar het in het echt gebeurt** (N1, N2): randen, voegen, onderkant, plekken waar je vastpakt. Overal gelijk
   verdeelde ruis leest meteen als nep ("dalmatiër"). Laat ruis alleen de rand van het effect rafelig maken.
10. **Ruis eerst normaliseren** (N2). Blender-noise ligt grotendeels rond 0.5; drempels werken pas voorspelbaar na een map-range
    naar ±uniform 0–1. Dekkingspercentages meten (debug-render van het masker), niet gokken.
11. **Elke bewering checken op het beeld zelf**, ook in eerlijke "wat nog nep oogt"-lijsten; liever een meting dan een indruk.

**Bronnen**

12. **CC0-referentiefoto's**: Wikimedia Commons zoeken met `haswbstatement:P275=Q6938433` (CC0). Fons Heijnsbroek heeft veel
    CC0-foto's van Amsterdam. Voor stucwerk en geverfd metaal niets gevonden: eigen foto's van Rafi zijn de beste referentie.
13. **Geen "seamless texture"-foto's als referentie**: die zijn vaak bewerkt of gegenereerd; neem foto's van echte situaties.

**Werkwijze met Rafi**

14. **Een oplossing mag het karakter niet vervangen** (N2, ronde 4). Een andere scan kiezen om een fout weg te werken
    (gladde asfalt i.p.v. grof asfalt met scheuren) veranderde wat het materiaal *is*; Rafi vond het oude beter. Eerst de fout in
    het bestaande materiaal oplossen; een ander soort oppervlak alleen als optie voorleggen.
15. **Een naadloze scan bevat een heel aantal stenen/tegels**: periodes als 1/n rekenen (gemeten n afronden), niet als ruwe meting.
    Met de hand gelegde scans (tegels) liggen niet op een exact raster: dan alleen langs de rijrichting schudden.
16. **Een scan heeft al een leeftijd** (N3). `rough_wood` is al verweerd hout: "nieuw" moest dat terugdraaien (blank grenen, minder
    contrast, vlakkere normal). Voor procedurele veroudering liefst een scan in neutrale staat kiezen; ook `asphalt_02` heeft al een scheur.
17. **Decals pas op definitieve geometrie** (N3). De golving van de planken (Displace op GLOBAL-coördinaten) veranderde toen het
    krat in de scène werd verplaatst; het etiket kreeg een gat. Eerst modifiers toepassen ("bevriezen"), dan decals projecteren.
18. **Begroeiing is een laag, geen tint** (N3). Groen vermenigvuldigen met rode baksteen geeft bruin; algen/mos moeten de kleur
    vervangen (mix), niet vermenigvuldigen.
19. **Wikimedia beperkt snelle scripts** (HTTP 429): een paar seconden wachten tussen verzoeken (`tools/aging/compare.py --fetch` doet dat).

**Licht en camera**

20. **Licht in echte eenheden** (N4). Cycles: 1 W = 683 lm; de fysieke lucht is absoluut (gemeten ±93.000 lux zon). Lampen dus in
    lumen/683 W, zon en lucht onaangepast, en dan meten zoals een camera (log-gemiddelde op ±16% grijs). Nooit binnen "bijlichten".
21. **Glas houdt zon tegen in Cycles** (N4): licht door brekend glas is een caustic. Schaduwstralen moeten een gekleurde
    Transparent BSDF zien (Light Path → Is Shadow Ray), anders komt er geen zonvlek binnen.
22. **Referentie voor een ruimte: een CC0-HDRI van een echte ruimte** (N4), gerenderd met dezelfde camera en grading. Eerlijker
    dan een foto met een onbekende camera. Let op merken in HDRI's (de Poly Haven-garage heeft verfemmers met logo's: niet gebruikt).
23. **Bloom en lensgloed alleen op begrensde hooglichten** (N4): een kale lamp is ±1000× de middentoon; ongeklemd waast hij het halve beeld.
24. **Eerst de camera's, dan inrichten** (N4): spullen die geen camera ziet zijn verspild werk.
25. **Stof in de lucht hangt af van het moment** (N4, ronde 2): dezelfde dichtheid die overdag mooie zonnebundels geeft, zet 's avonds
    een kale lamp in de mist. Dichtheid per lichtsituatie instellen, en de witbalans begrenzen zoals een telefoon doet.

**Generators**

26. **Regels in code, niet in het oog** (N5): een generator krijgt een `check_spec` (penanten, hoogtes, omtrek) en asserts
    (dak onder de top). Afronden kan een regel breken: bij maten naar beneden afronden (`floor`), niet `round`.
27. **Elke LOD heeft hetzelfde silhouet** (N5): detail verdwijnt naar binnen (roeden, kozijnen), nooit de omtrek; dan valt
    het wisselen niet op. Goedkope LOD-panden vullen de achtergrond, zodat geen camera het einde van de wereld ziet.
28. **Objecten aan een ouder hangen**: `matrix_world` van een net gemaakt object is nog niet bijgewerkt; zet de
    `matrix_parent_inverse` zelf (gevonden in N5: elk tweede pand stond op twee keer zijn x).
29. **Een plek wordt echt door wat eromheen staat** (N5, ronde 2): bomen, palen en fietsen deden meer voor `straat` dan alle
    geveldetail samen. Fotografeer zoals echte foto's genomen worden (grachten vanaf een brug) en zet de maten van de
    omgeving goed (gracht 25 m, water 0,9 m onder de kade): anders kijk je naar iets wat niet bestaat.
30. **Boolean-gaten trianguleren vóór (adaptieve) onderverdeling** (N5, ronde 3): een n-hoek met een brug naar het gat wordt
    één patch en het gat gaat dicht. Echte verplaatsing alleen met adaptieve onderverdeling (dicht bij de camera fijn).
31. **Weerspiegelingen verraden goedkope LOD's** (N5, ronde 3): wat de camera niet ziet, ziet het glas wel.
32. **Detail alleen waar de camera het ziet** (N5, ronde 4): echte verplaatsing alleen binnen ~18 m, daarbuiten bump. Een
    close-up ging van 153 naar 48 s. Dezelfde gedachte als LOD's en als Nanite in Unreal.
33. **Water is een spiegel met golfjes, geen kleur** (N5, ronde 4): echte golven (Ocean-modifier) en een heldere spiegeling
    met de goede brekingsindex; vervaagde reflecties of ruis-bump geven een bruine vlek.

**Open data en engine**

34. **Open data altijd tegen elkaar controleren** (N6): de 3DBAG-API geeft per pagina een eigen coördinaat-transform; met één
    transform lagen alle gebouwen 87 m verkeerd. Een zelftest (3DBAG tegen OSM, mediaan < 2 m) vangt dat nu.
35. **Wat de data niet heeft, is verzonnen: zeg het** (N6): bomen en lantaarns langs de Reguliersgracht staan niet in OSM,
    wel op de foto's. Toegevoegd, en apart gemarkeerd in de scène en in LAB.md.
36. **Blender-materialen gaan niet naar Unreal, hun knoppen wel** (N6): exporteer per materiaal de parameters (scan, maat,
    tint) en bouw in Unreal master-materialen met instances uit dezelfde CC0-scans.
37. **Unreal-assets opslaan en standaardtexturen geven** (N6): een nieuw materiaal staat pas op schijf na `save_loaded_asset`,
    en een textuurparameter zonder standaardtextuur compileert niet (grijs ruitjespatroon).
38. **Eén depsgraph voor een export** (N6): na elk nieuw object rekent Blender alles opnieuw door; 265 bomen maakten van een
    export uren. Eerst alles realiseren, dan pas objecten maken. Bladkaarten in één bmesh, niet als 26.000 objecten.
39. **Unreal headless kan geen level vullen** (N6): de commandlet maakt assets, maar actors plaatsen en screenshots maken vraagt
    de editor met venster; `-ExecutePythonScript` stopt vóór het eerste beeld, dus een taakbestand + `init_unreal.py`.
40. **Vergelijk met hetzelfde moment** (N6, ronde 2): een zomerdag naast januarifoto's lijkt nooit; met grijze lucht en kale
    bomen leek dezelfde scène ineens op de foto's. Eerst het moment van de referentie namaken, dan pas details beoordelen.
41. **Shader-trucs reizen niet mee** (N6, ronde 2): wat in Blender een ruismasker of nodelaag is (schuim, windvlagen), bestaat in
    Unreal niet vanzelf; controleer elke export op beeld, niet alleen op aantallen.
42. **Iets dat op water drijft moet boven de golven liggen** (N6, ronde 3): de bladeren lagen 4 mm boven het gemiddelde
    waterpeil, maar de golfkammen zijn ±2 cm: 450 bladeren onzichtbaar. Altijd vergelijken met de golfhoogte.
43. **"Te perfect" zit in de textures, niet in de modellen** (N6, ronde 3): eerst render en foto uitvergroot naast elkaar
    leggen en per oppervlak benoemen wat schoner/egaler is dan de foto; dan pas aanpassen.
44. **Geplaatste dingen controleren tegen wat er al staat** (N6, ronde 4): fietsen stonden in bomen omdat ze de boomposities
    van vóór een verschuiving gebruikten. Plaats altijd tegen de definitieve lijst en controleer botsingen in code.
45. **Fps meten met de editor vooraan** (N6, ronde 4): Unreal remt de editor tot ±8 fps als zijn venster niet vooraan staat;
    dat gaf een ongeldige meting. `bThrottleCPUWhenNotForeground=False` in de projectinstellingen.
46. **Een boolean voegt een lege materiaalslot toe** (N6, ronde 4): het brugdek bleef wit; na een boolean de slots opnieuw zetten.
47. **Wat je zelf rondloopt ziet meer dan vaste camera's** (N7, Rafi's screenshots uit Unreal): zwevende trappen, een gat
    tussen gevel en dak, een boom op de kaderand en blaadjes boven het water waren in geen enkele render te zien. Na elk
    niveau zelf vrij door de scène vliegen (of controle-renders van boven en van dichtbij) vóór het "klaar" heet.
48. **Gegenereerd en gemeten moeten op hetzelfde nulpunt staan** (N7): de gevels stonden op de 3DBAG-maaiveldhoogte (tot
    +1,4 m), de straat lag vlak op 0, dus de stoepen zweefden. Eén referentie kiezen (de straat) en alles daarop zetten.
49. **Een gegenereerde vorm moet passen bij de echte vorm erachter** (N7): een trapgevel past alleen voor een dak met de nok
    naar achteren. Meet het echte dak achter de gevel (dakprofiel uit 3DBAG) en kies de gevel daarna, niet andersom.
50. **Curve-UV's zijn niet in meters** (N7): een tak uit een curve heeft UV 0..1 over de hele lengte; de schors rekte uit
    met een naad. In Unreal wereld-geprojecteerd (zoals de box-projectie in Blender) of eigen UV's in meters maken.
51. **Plaats nooit iets zonder te weten waar het water is** (N7): bomen en straatblaadjes kregen alleen een positie, geen
    controle op land/water. Elke plaatsing op straat controleert afstand tot de waterkant.
52. **Eerst controleren of alle engine-content er is** (N8, mensen): MetaHuman Creator start zonder de launcher-optie
    "MetaHuman Creator Core Data" met alleen een waarschuwing, en crasht dan pas bij de huid-stap. Scripts testen nu vooraf
    of de map `MetaHumanCharacter/Content/Optional` bestaat.
53. **MetaHumans bouwen kan niet headless** (N8): een commandlet heeft geen Epic-login en geen TextureGraph-engine (de bouw
    mislukt op de gebakken textures). Eén keer inloggen in de editor bewaart de login; daarna draaien cloudrig, textures en
    bouwen als editortaak (`run_ue.py make_people`).
54. **Een editortaak moet altijd stoppen** (N8): een fout of een opslag-dialoog liet de editor twee keer een uur leeg draaien.
    Elke taak vangt fouten af en sluit de editor; `run_ue.py` heeft een harde time-out.
55. **Viewport-screenshots alleen met het venster vooraan** (N8, zelfde oorzaak als les 45): drie runs gaven nul bestanden
    zonder logregel. Een SceneCapture2D werkt wel op de achtergrond, maar tekent geen haarstrengen (gele helm, zwevende baard).
56. **Elke run een vers level** (N8): `new_level()` op een bestaand map-pad laadde stil het oude level, met alles dubbel (twee
    zonnen, een witte vloer over de nieuwe, elke MetaHuman twee keer). Testlevels krijgen een eigen naam en worden niet opgeslagen.
57. **Meet de snelheid uit de animatie zelf** (N8): de UE5-loopanimatie heeft wortelbeweging van 2,54 m/s (stevig doorstappen,
    wandelen is 1,2-1,5 m/s). Het personage beweegt met precies die snelheid, dan glijden de voeten niet.
58. **Animatie renderen via Sequencer + Movie Render Queue, niet in de editorwereld** (N8, ronde 2): frame voor frame poseren
    in de editor liet de loopanimatie op één pose hangen (Anne gleed met één been omhoog) en haar haar verdween bij bewegen.
    Een LevelSequence die MRQ in een PIE-wereld afspeelt geeft echte stappen, meebewegend haar en motion blur (`film.py`).
59. **Cine-camera's eerst op 36 mm zetten** (N8, ronde 3): de standaard-filmback van Unreal is kleiner dan full frame, dus
    elke "50 mm" was een uitsnede en hoofden vielen buiten beeld. `cine()` zet nu 36 × 20,25 mm (regel 4 van het lab).
60. **Fab-pakketten zijn zips en soms projectgebonden** (N8, ronde 3): een `.mhpkg` is een zip met uassets en een
    Manifest.json (map = pad van het hoofdasset, soms meerdere outfits per pakket); "Add to project"-pakketten komen uit een
    ander UE-project en gaan met hetzelfde /Game-pad mee. De MetaHuman-kleurknoppen per kledingstuk zijn in 5.8 niet via
    Python te lezen; kleuren gaan via de material instances van de outfit.
52. **Nanite heeft maximaal 64 materialen per mesh** (N7 v2): tegels met 107-305 materialen werden stil ZONDER Nanite
    getekend (alleen een waarschuwing in de log): de grootste oorzaak van ±24 fps. Gelijkende materialen per tegel
    samenvoegen (max 60) en de log automatisch op zulke waarschuwingen laten stoppen.
53. **Meet eerst waar de tijd zit** (N7 v2): ik dacht dat de raamopeningen de export traag maakten; het was het
    samenvoegen van 8000 onderdelen en ze één voor één weggooien (99 van 113 s). Met numpy en batch_remove: 3 s.
54. **Unreal-Python: elementen van een unreal.Array zijn kopieën** (N7): eerst `list(...)`, dan aanpassen, dan het hele
    lijstje terugzetten. Herimporteren over een bestaande mesh houdt de oude materiaalslots: eerst verwijderen.
55. **World Partition laadt in de editor niets** (N7 v2): zonder alles te laden meet je de HLODs, niet de wijk. En een
    'Merged' HLOD bakt materialen met UV's in meters tot een lappendeken: 'Instancing' houdt de echte materialen.
56. **Git Bash verandert /Game/... in een Windows-pad**: `MSYS_NO_PATHCONV=1` bij Unreal-argumenten.
57. **Test in Play, niet alleen in de editor** (N7 v2, Rafi: "geen huis klopt"): in Play laadt World Partition alleen
    tegels rond de speler en toont de rest als HLOD; de Instancing-HLOD gebruikte Nanite's grove reservemesh (gaten in
    gevels, bomen zonder blad). De wijk staat nu helemaal geladen; voor een grotere stad eerst goede HLOD's bouwen en
    elke ronde een Play-screenshot (`tools/unreal/pie_check.py`) in de controle opnemen.
58. **Een herbouw moet eerst echt opruimen** (N8): in een World Partition-kaart ziet `get_all_level_actors` alleen wat
    geladen is. Vier keer bouwen liet 9889 oude kopieën staan (14 GB haar, 8 fps). Eerst alles laden, dan op tag weghalen.
59. **Meet het videogeheugen voordat je gaat raden** (N8): `memreport -full` in Play liet zien dat haarstrengen 58 %
    van het geheugen namen. Voorbijgangers krijgen haar als kaarten (`GroomComponent.use_cards`).
60. **Unreal-botsing is niet altijd wat je denkt** (N8): line traces raakten alleen de watervlakken, niet de Nanite-tegels.
    Hoogtes komen nu uit een eigen hoogtekaart (Blender-raycast op de geëxporteerde tegels, `tools/life/heights.py`).
61. **Een MetaHuman kijkt naar +Y van zijn actor** (N8): zonder -90 graden liepen alle voorbijgangers zijwaarts. Elke
    Play-test controleert nu of de tenen in de looprichting wijzen (`life_pie.py`, facing).
62. **Belichting automatisch keuren** (N8): eerst te donker, toen overbelicht. `tools/life/check_exposure.py` keurt elke
    screenshot (gemiddeld 70-150 van 255, hooguit 3 % uitgebrand). De grenzen van auto-exposure zijn in dit project
    luminantie (cd/m2), geen EV100: L = 0,125 x 2^EV.
63. **Gedownloade modellen eerst afslanken** (N8): 1341 auto's van 3 miljoen driehoeken en 33 materialen, met doorzichtig
    glas op Nanite, haalden de wijk van 94 naar 15 fps. Interieur weg, 6 materialen, 150 duizend driehoeken, ondoorzichtig glas.

---

64. **Wapen in de derde persoon hoort aan de hand, niet aan het oog** (19-12): het pistool hing op de plek voor de eerste persoon
    (38 cm voor de ogen) en IK trok de polsen ernaartoe; van dichtbij brak dat de armen en boog de agent de verkeerde kant op.
    Nu hangt het aan `hand_r`, volgt de linkerhand, en buigen rug en armen samen. Altijd op 1,5 m, 5 m en 15 m van voren en
    opzij bekijken (`lab.agent`, `lab.cam`).
65. **Test of een camera door zijn eigen model heen kijkt** (19-12): alle 12 museumcamera's raakten hun eigen kap en zagen nooit
    iemand. `heist.sightlog` laat zien waar de straal stopt.
66. **Een render target met mips opnieuw laten rekenen na het tekenen** (19-12): het vluchtautobriefje op het planbord was van een
    stap afstand wit en van dichtbij goed; na `EndDrawCanvasToRenderTarget` moet `UpdateResourceImmediate(false)` de kleinere maten maken.
67. **Een puntlamp met schaduw is duur, een spot omlaag bijna gratis** (19-12): 90 museumlampen tegelijk schaduw geven crashte D3D12
    ("No command list slot was available") en 18 kostten nog 12 ms GPU: hun schaduw werd elk beeld opnieuw getekend, zes vlakken
    per lamp. Als spot van 80 graden omlaag (een lampenkap, één vlak) kosten dezelfde 18 minder dan 1 ms. De museumlampen hebben
    van zichzelf geen schaduw en lekken dus door muren en vloer. Meet met `csvprofile start/stop` (GPUTime, RHI/DrawCalls).
68. **Een nieuwe deursoort langs elke plek die deuren opent halen** (20-12): de poorten van het Leverplein zijn deuren met een ketting;
   de politie zet bij aankomst alle deuren open (ForceOpen), dus de poort zwaaide open met de ketting er nog aan. Zoek eerst alle aanroepers.
   Grond meten doe je in de game: in de editor raakt een straal alleen het zeevlak. Een belichtingszone met een vaste EV voor overdag
   is 's nachts zwart: geef hem ook ev100_min (dienstingang).
69. **Met twee spelers testen (20-12).** Een geplaatste mesh verbergen op de server ziet de ander niet: `SetReplicates(true)` alleen is niet genoeg,
   want Unreal stuurt een verborgen actor zonder botsing niet mee; zet ook `bAlwaysRelevant`. Wie de Wereld laadt, geeft minuten geen teken
   (194 s gemeten): `ConnectionTimeout` staat daarom op 240 s. Test pas als de medespeler echt binnen is, niet bij "Join succeeded".
   Alt tikken om een venster naar voren te halen laat de speler wegduiken: gebruik toets 0xE8. Twee games op 8 GB videogeheugen past net.
70. **"Dichtstbijzijnde deur" telt ook de deuren een verdieping hoger** (20-12): het briefje gaf de code van een deur boven (9 m) in plaats
    van de personeelsdeur beneden (14 m). Bij zoeken op afstand in een gebouw eerst op hoogte filteren. Zelfde testrun: een actie op E
    moet ook kijken of de speler ernaar kijkt (E sloeg een bewaker achter je neer), en wat je al hebt mag een ander ding niet afdekken.
71. **De hele vlucht echt rijden (20-12)** vond wat losse tests misten. Een deur zonder vloer in de dikte van de muur is een sleuf waar je
    in vastloopt (`Staff_sill`, `wereld_drempel.py`). Een auto met gewone wrijving (0,7) klemt zich tussen gevel en paal, ook achteruit: 0,15
    op de carrosserie. Een agent die op een collega stuit krijgt steeds dezelfde route (0,3 s per keer): punt overslaan. De straten van de
    wijk liepen op de spelkaart door over de grachten eromheen: drie bruggen die er niet zijn (`make_world_map.py`).
72. **Videogeheugen (gemeten 20-12, 8 GB-kaart, budget 5,8 GB):** Nanite-pool 1088 MB, TSR-geschiedenis 193 MB, haar 312 MB, texturen 1,2 GB.
    Live getest: `r.Nanite.Streaming.StreamingPoolSize 512` en `r.TSR.History.ScreenPercentage 100` geven 0,6-1 GB minder, geen rode
    waarschuwing en 4-14 fps meer, zonder zichtbaar verschil op 3 plekken. Staat nu in DefaultEngine.ini. Voor/na op 9 vaste plekken:
    350-530 MB minder, gemiddeld 3-10 fps erbij (hal met politie 63 -> 84, maar daar staan de agenten elke keer anders), rode waarschuwing
    van 4 plekken naar 0. Haperingen tijdens het rijden (127 ms) blijven ook met vrij geheugen; oorzaak nog niet gemeten.
73. **Loop ook het laatste stuk zelf (20-12):** alle verkooptests begonnen in de woonkamer van de basis, dus niemand zag dat de tv-kast
    (2,36 m) 63 cm van de deur ernaartoe dichtzette (`wereld_tvkast.py`, `basis.py`). "E" op afstand alleen werkt door muren heen:
    `NoWallTo` voor planbord, heler en zijn spullen. De tasbanden (SM_tasbanden) passen alleen Pieter; bij Anne steken ze ~10 cm uit
    (`-LabBody=Anne_Heist` om te testen).
74. **Haperingen tijdens het rijden waren het gras (20-12):** elke grassoort (`polder_pcg.py`) dekt de hele wereld en schoot
    alle stralen van een cel in één frame (4096-9409 stralen: 38-85 ms), ook in de stad waar niets groeit. Nu eerst een
    straal per 1,6 m en de fijne stralen alleen rond die treffers, en cellen van 16 m voor de soorten die maar 36-45 m ver
    reiken (`LAB_PCG_GRAPHS=1` bouwt alleen de grafen opnieuw, de kaart blijft). Dezelfde rijroute: 92 → 14 frames boven
    50 ms, 1% laagste 12 → 20 fps. Valkuil: een treffer kantelt mee met de helling, zijn zoekvak (±90 m hoog) miste dan de
    straalstarts 40 m erboven: geen gras op bermen. Rechtop zetten (`absolute_rotation`); gras tellen per variant in de
    editor (`generate` op losse volumes, niets opslaan) vond het in één ronde. Hoge bermpollen 4% minder, aan smalle randjes.
75. **Een tweede speler had altijd € 0 (20-12, bestond al sinds de heler):** het saldo ging één keer naar de server, in
    `OnRestarted`, voordat de server wist van wie de pion was; die RPC viel weg zonder melding. Kopen kon niet en zijn deel
    van de buit bleef in `Owed` hangen. Nu stuurt de client het elke 2 s tot `bSaldoIn` (alleen naar de eigenaar
    gerepliceerd) terugkomt. Test met twee spelers alles wat geld kost, niet alleen met de host. Heler (Rafi 20-12: "eerst
    politie afschudden"): de basis ligt binnen 300 m van het museum, dus thuis wachten schudt niemand af.
76. **De laatste haperingen tijdens het rijden waren ook gras (21-12):** een trace (`-trace=cpu,frame`, export met
    `UnrealInsights.exe -OpenTraceFile=… -NoUI -AutoQuit -ExecOnAnalysisCompleteCmd=@=<rsp>`; het commando zelf in de
    rsp, inline doet het niets) gaf 178 van de 188 frames boven 30 ms aan `FPCGWorldRaycastElement`: één cel schiet zijn
    fijne stralen in één frame (~10 µs per straal). Cellen van 8 m voor wei, gazon en zode (berm 16 m): tweede rit 19 → 7
    frames boven 50 ms, 1% laagste 19 → 34 fps, gras ziet er hetzelfde uit.
77. **Een game die je sluit is pas weg als de log "Log file closed" zegt (21-12):** `quit` duurt met 60 GB geheugen ~4 min.
    Wie dan al een nieuwe start of bouwt, krijgt een vastzittende DLL; na een crash bleven drie processen (samen ~114 GB)
    hangen die geen `taskkill` weghaalde: alleen een herstart hielp. Wacht op het einde van de log, kijk vóór elke start
    naar `Get-Process UnrealEditor` en het vastgelegde geheugen.
78. **Meerijden (21-12):** een tweede speler die E drukt bij een auto met bestuurder stapt in als passagier (max 3), zijn
    camera volgt de auto, E stapt uit aan de andere kant; in het water stappen alle passagiers eerst uit. Tasbanden
    passen per lichaam (`AnneStraps`, `lab.straps` om te meten); `-LabGod` op de opdrachtregel wint van `lab.god 0`, dus
    voor een speler die neer moet: zonder `-LabGod` starten en `lab.hurt <schade>` (politie raakt niet op commando).
79. **Speeltest van een hele kraak (25-12):** onze code kost 's nachts maar ~0,6 ms per frame (camera's 0,21, bewakers
    0,32, speler 0,13 ms; `TRACE_CPUPROFILER_EVENT_SCOPE` Lab*); twee spellen op één pc halen samen ~40 fps omdat ze
    de cpu delen, niet door onze code. Wat de test vond: er stond nergens een auto die je kunt rijden (verkeer is geen
    `ALabCar`), dus nu parkeert de server de crew-auto op de kade bij de basis; de klok liep 4 uur door achter het
    laadscherm (nu stil tot `WorldReady`); E 0,7 s vasthouden zette de tas neer, ook als je E hield voor buit of een
    slot net buiten bereik (nu 1,5 s). Ontsnappen telt álle spelers: wie thuis bleef (basis < 300 m) houdt de
    politie bezig. Testlopen zonder teleport: `lab.walk x y zk` geeft het pad van de bewakers (FindWay) en de piloot
    loopt het met echte toetsen; FindWay eindigt soms tientallen meters te vroeg of in de gracht.
80. **Een stille kraak is te doen, maar niet blind (25-12):** de route werkt: briefje overdag bij een bezoekersplek
    (drie van de vier plekken lagen achter de deur die het briefje opent, nu kassa, winkel, koffiebalie, hal),
    's nachts ketting knippen, code, trap op, gang, monitorbewaker van achteren, pas, recorder (camera's uit, dan
    alarm uit met pas 2), buit zonder alarm, heler. Wat het zwaar maakt: de camera boven het codeslot hangt binnen
    3 m (licht telt daar niet) en rennen telt x1,6, dus rennend intoetsen gaf alarm; gebukt x0,45 ging goed. De
    patrouille loopt ~150 s heen en terug langs de beveiligingsruimte. De bewaker valt binnen bereik van de recorder,
    en E sleepte dan zijn lichaam in plaats van de recorder: nu gaat een recorder met werk voor. 1 speluur = 1 minuut,
    dus een bezoeker heeft weinig tijd; de waarschuwing komt nu om 16:30. FindWay neemt de kortste weg, ook dwars door
    het museum of over het plein langs de camera's: loop zulke stukken met losse punten.


## Niveau 0 – Lookdev-testscène

### Testscène draaien

Eén klik: dubbelklik `render_lookdev.bat` (of in een terminal):

```powershell
.\render_lookdev.bat
```

Dat doet: HDRI's downloaden (slaat bestaande over) → scène bouwen en alle camera's renderen voor beide HDRI's →
contactsheet + belichtingsmeting. Extra argumenten gaan door naar het buildscript, bv. snelle test:

```powershell
.\render_lookdev.bat --samples 32 --res 960x540
```

Losse run met eigen opties:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P tools/lookdev/build_lookdev_scene.py -- --hdri kloofendal_overcast_puresky --rot 90 --cam hero
```

Opties: `--hdri NAAM|pad.exr`, `--rot GRADEN`, `--samples N` (256), `--res BxH` (1920x1080),
`--cam all|hero|close|wide|top`, `--subject model.blend|model.glb` (wordt aan de lege `SUBJECT` gehangen op (0.45, 0, 0)),
`--recalibrate` (belichting/witbalans opnieuw meten), `--no-calib` (ongekalibreerd renderen, zoals de eerste versie).

Output: `renders/lookdev/<hdri>_<camera>.png`, `<hdri>_contact.png`, `<hdri>_measure.json`, `<hdri>_times.json`,
`assets/hdri/<hdri>.calib.json` (kalibratie) en `assets/scenes/lookdev.blend` (van de laatst gerenderde HDRI).

### Wat we deden

- Repo opgezet: git (`main`) + Git LFS, mappenstructuur, `.gitignore`.
- `tools/fetch_assets.py`: haalt CC0-HDRI's via de Poly Haven API (2k, optioneel `--4k`) en schrijft per HDRI een
  `.json` met auteur en licentie.
  - `kloofendal_48d_partly_cloudy_puresky` – zonnig, harde schaduwen.
  - `kloofendal_overcast_puresky` – bewolkt, zacht licht.
- `tools/lookdev/build_lookdev_scene.py`: bouwt vanuit een lege factory-scène:
  - wereld met HDRI (sterkte 1.0, draaibaar), grondvlak 18% grijs (lineair 0.18, roughness 0.9) met 1 m-raster;
  - grijze bal (r = 0.11 m, lineair 0.18, roughness 0.55) en chroombal (0.95, metallic 1, roughness 0) op standaards van 0.30 m;
  - procedurele 24-vaks kleurenkaart (6×4, 0.279 × 0.216 m, 15° achterover) uit gepubliceerde sRGB-referentiewaarden, zonder logo/merknaam;
  - meetlat 1.00 m met segmenten van 10 cm zwart/wit;
  - lege `SUBJECT` als vaste plek voor modellen in latere niveaus;
  - camera's: `hero` 50 mm, `close` 85 mm, `wide` 24 mm, `top` orthografisch (3.2 m breed);
  - Cycles op GPU (OptiX → CUDA → HIP → CPU), denoise aan, 256 samples, vaste seed 0, AgX, look None, exposure 0, sRGB.
- `tools/lookdev/postprocess.py` (gewone Python + Pillow): contactsheet en meting van de grijze bal en patch 22 in de hero-render.

### Wat werkte

- Alles draait headless met één batchbestand; tweede run downloadt niets opnieuw.
- Renders snel op de RTX 4060 Ti (OptiX): ±3.5–6.6 s per camera op 1920×1080, 256 samples.

| HDRI | hero | close | wide | top |
|---|---|---|---|---|
| partly_cloudy | 5.0 s | 4.8 s | 3.5 s | 6.6 s |
| overcast | 5.0 s | 5.2 s | 3.4 s | 5.5 s |

- Chroombal laat de HDRI schoon zien; geen zichtbare fireflies na denoise.

### Belichtingsmeting vóór kalibratie (commit 0b59b21, hero, gemiddelde sRGB 8-bit)

| HDRI | grijze bal, belichte kant | grijze bal, midden | patch 22 (neutral 5, gedrukt = 122) |
|---|---|---|---|
| partly_cloudy | 166 / 168 / 170 | 141 / 144 / 147 | 136 / 139 / 142 |
| overcast | 141 / 144 / 149 | 132 / 135 / 140 | 129 / 133 / 137 |

Lezing: bij zon ±15 te licht, bij bewolkt ±8. De HDRI is niet absoluut gekalibreerd, dus "sterkte 1.0" is geen echte
belichting. Overal een blauwzweem (B ≈ R + 6) door de blauwe hemel.

### Kalibratie: belichting en witbalans (niveau 0, tweede ronde)

**Wat we deden.** `build_lookdev_scene.py` kalibreert nu per HDRI automatisch:

1. Snelle proefrender (close-camera, 640×360, 32 samples) als 32-bit EXR naar `renders/_tmp/`, met exposure 0.
2. Gemiddelde **scene-lineaire** RGB van patch 22 meten (7×7 px, vóór AgX).
3. **Witbalans**: per kanaal een gain op de HDRI (Vector Math-node `WB` in de wereld), zo dat de kleur van patch 22
   gelijk wordt aan zijn eigen albedo (vrijwel neutraal). De gains zijn genormaliseerd, zodat de luminantie niet verandert.
4. **Belichting**: view-exposure in stops = log2(doel-luminantie / gemeten luminantie). Doel = albedo van patch 22
   (sRGB 122 → lineair 0.195): een grijskaart moet in beeld zijn eigen reflectie teruggeven.
5. Tweede proefrender ter controle. Alles wordt opgeslagen in `assets/hdri/<hdri>.calib.json`. Een volgende run laadt dat
   bestand (reproduceerbaar); `--recalibrate` meet opnieuw. Bij een andere `--rot` wordt automatisch opnieuw gemeten.

| HDRI | exposure | WB-gains R / G / B | patch 22 lineair vóór → na (doel 0.195 / 0.195 / 0.191) |
|---|---|---|---|
| partly_cloudy | −0.47 stop | 1.045 / 0.995 / 0.927 | 0.258 / 0.271 / 0.286 → 0.195 / 0.195 / 0.191 |
| overcast | −0.28 stop | 1.049 / 0.998 / 0.890 | 0.225 / 0.236 / 0.260 → 0.195 / 0.195 / 0.191 |

**Resultaat (hero, sRGB 8-bit, vóór → na):**

| HDRI | patch 22 | grijze bal, belichte kant | grijze bal, midden |
|---|---|---|---|
| partly_cloudy | 136/139/142 → **121/121/120** | 166/168/170 → **152/152/151** | 141/144/147 → **125/126/126** |
| overcast | 129/133/137 → **122/121/121** | 141/144/149 → **133/133/133** | 132/135/140 → **124/124/123** |

**Wat werkte.** Patch 22 komt na AgX op 121–122 uit, binnen ±1 van de gedrukte waarde, en is neutraal (R=G=B binnen ±1).
De grijze bal is ook neutraal. Het verschil tussen zon en bewolkt zit nu alleen nog in contrast en schaduw, niet meer in
de algemene helderheid. De tweede run laadt de `.calib.json` en geeft exact dezelfde pixelwaarden. Rendertijd met kalibratie:
±2 s extra per HDRI (twee proefrenders); de renders zelf duren 3.1–5.0 s per camera.

| HDRI | hero | close | wide | top |
|---|---|---|---|---|
| partly_cloudy | 4.9 s | 4.6 s | 3.3 s | 5.0 s |
| overcast | 4.8 s | 4.9 s | 3.2 s | 5.0 s |

**Kanttekening.** De kalibratie is gemeten op de kaart onder 15° kanteling. Een vlak dat anders staat ten opzichte van de zon
krijgt dus andere waarden; dat is juist en hoort zo. De witbalans corrigeert de hele HDRI, dus ook de blauwe lucht wordt iets warmer.

### Grond zonder harde horizon

Het grondvlak (nu 260 m) wordt tussen 25 m en 120 m afstand geleidelijk transparant (smoothstep naar Transparent BSDF).
Daardoor loopt de vloer over in de onderste helft van de HDRI. Bij zon is de harde horizonlijn weg. Bij bewolkt blijft
een zachte lijn zichtbaar: die zit in de HDRI zelf (overgang lucht/egale onderkant van de "pure sky").

### Wat niet werkte / wat nep oogt

- **Grond**: vlak, egaal grijs zonder textuur of ruwheidsvariatie – leest als CG-vloer.
- **Overcast-horizon**: zachte lijn uit de HDRI zelf (zie hierboven).
- **Chroombal**: onderste helft spiegelt alleen het egale grijze vlak – saai en onecht.
- **Standaards/blok**: perfect glad, donker plastic, geen randafronding (bevels) of slijtage.
- **Kleurenkaart**: patches zijn perfecte vlakken met scherpe randen, geen papier/print-structuur.
- **Hero-camera** kijkt 17° omlaag, daardoor convergeren verticale lijnen (meetlat lijkt licht te hellen). Dat is correcte perspectief, maar opvallend.
- Contactsheet-labels gebruiken het standaard Pillow-lettertype (klein).

### Volgende keer anders

- ~~Belichting kalibreren~~ en ~~witbalans~~: gedaan (zie Kalibratie).
- Kalibratie eventueel op meerdere grijze patches (20–23) tegelijk, om de tooncurve te controleren.
- Grond met een CC0-materiaal (ambientCG) als aparte variant, de 18%-grijze vloer houden als neutrale referentie.
- Bevels op alle harde randen.

### Open punten

- ~~Engine-keuze~~: Unreal Engine 5.8 + Blender (zie Engine-keuze). `tools/unreal/` is aangemaakt, maar nog leeg tot niveau 4.
- Nog geen vaste Substance-exportpreset: die maken we zodra Painter voor het eerst nodig is.
- Blender 5.3 gebruikt; ook 4.0 en 4.5 LTS staan op deze pc. Het batchbestand kiest de nieuwste.
- `lookdev.blend` wordt per HDRI-run overschreven (laatste wint).
- `--subject` is gebouwd maar nog niet getest met een echt model.

---

## Niveau 1 – Oud houten krat (60 × 40 × 40 cm)

### Draaien

```powershell
.\render_niveau1.bat
```

Dat doet: textuur + referentiefoto ophalen → krat bouwen (`tools/props/build_crate.py`, ook een kale "voor"-versie met
`--plain`) → beide kratten in de vaste lookdev-scène renderen voor beide HDRI's (vaste camera's + drie extra krat-camera's
via `tools/props/render_crate.py`) → contactsheets → vergelijkingsbeelden (`tools/props/compare.py`).
Totaal ±8 minuten; de renders zelf 3.5–6 s per camera, de rest is Blender opstarten en kalibratie laden.

Output: `renders/niveau1/<crate|plain>/<hdri>/`, selectie in `media/niveau1/`.

### Wat we deden

- **Bronnen (CC0, gelogd in `ATTRIBUTION.md`)**
  - Textuur Poly Haven `rough_wood` (Rob Tuytel), 2k, echte maat 50 × 50 cm: diffuse, roughness, normal (OpenGL), AO, displacement (16-bit png).
  - Referentiefoto Wikimedia Commons "Wooden crates for supermarkets" (CC0). `fetch_assets.py --ref` weigert alles wat niet CC0 is.
  - `tools/fetch_assets.py` kan nu ook `--tex ID` (Poly Haven-texturen) en `--ref "File:…"` (Commons-foto's).
- **Krat** (`tools/props/build_crate.py`, alles in meters, oorsprong onderaan in het midden):
  - opbouw als een fruitkrat: 4 hoekpalen 4 × 4 cm, per zijde 3 latten van 11 cm × 1.5 cm, 4 bodemlatten van 8.5 cm, 96 spijkers;
  - **ronde randen overal**: Bevel-modifier 1.8–3.5 mm (per plank anders), 3 segmenten;
  - **onregelmatigheden**: plankbreedte ±2 mm en -dikte ±0.8 mm, positie ±1.5 mm, scheefstand ±0.6°, lichte kromming (bend ±1.2°),
    golvend oppervlak (clouds-displacement ±0.6 mm op een fijn verdeelde mesh), spijkers die iets uitsteken of verzonken zijn;
  - **UV's per plank** in het script: de houtnerf loopt altijd in de lengte van de plank, 1 UV = 50 cm (echte textuurmaat),
    per plank een willekeurige UV-verschuiving zodat geen twee planken hetzelfde stuk textuur tonen;
  - **materiaal**: base color × textuur-AO (50%) × lichte vuilgradiënt onderin (eerste 12 cm), per plank ±15% helderheid en
    een klein beetje kleurtoon (geen twee planken uit dezelfde boom); roughness-map herschaald naar 0.62–0.95 (droog hout is mat);
    normal map + bump uit de displacement-map (2 mm); spijkers: staal met roestvlekjes (procedurele noise);
  - zelftest in het script: geëvalueerde maat moet 60 × 40 × 40 cm zijn (±1.2 cm) en het krat staat met zijn laagste punt op de grond.
    Resultaat: 60.7 × 41.0 × 40.4 cm (de extra mm's zijn spijkerkoppen en de scheefstand).
- **Lookdev-scène** onveranderd; nieuw: `--out MAP` (renders én `scene.blend` daarheen, `assets/scenes/lookdev.blend` blijft
  van niveau 0) en `postprocess.py <hdri> [map]`. De kalibratie verandert niet door het krat: patch 22 blijft 121/121/120 (zon) en 122/121/121 (bewolkt).

### Beelden (`media/niveau1/`)

| Bestand | Wat |
|---|---|
| `referentie_vs_render.png` | echte kratten (foto) naast de render, bewolkt |
| `voor_na_crate34.png`, `voor_na_crateeye.png` | kale blokken vs. eindresultaat, zon |
| `krat_zon_34.png`, `krat_bewolkt_34.png` | 3/4-aanzicht in beide lichtsituaties |
| `krat_zon_hoek_macro.png` | macro (100 mm) op een hoek: bevels, nerf, spijkers |
| `krat_zon_hero.png` | vaste hero-camera, krat naast grijze bal/kaart voor schaal |

### Wat werkte

- Schaal klopt naast meetlat en grijze bal; het krat leest direct als "echt hout" in de 3/4-weergave en de bewolkte versie.
- De per-plank variatie (kleur, UV-verschuiving, scheefstand) haalt het "gekopieerde plank"-effect weg.
- Bevels vangen een dun lichtrandje op de bovenkanten bij zon: precies wat de kale versie mist.
- Alles in één batchbestand, reproduceerbaar (vaste seed 7), niets met de hand.

### Wat nog nep oogt (eerlijk)

1. **Hout klopt niet met de referentie.** De foto toont nieuw, licht, geschaafd grenenhout met smalle latten (5–6 per kant)
   en open tussenruimtes; ons krat is grijs verweerd hout met 3 brede latten. Het is een *oud* krat (zoals gevraagd),
   maar daardoor is het geen 1-op-1-vergelijking. Een eigen foto van een écht oud krat zou een eerlijkere referentie zijn.
2. **Kopse kanten** (zaagvlakken aan de plankuiteinden) tonen dezelfde nerfstrepen als de zijkant, geen jaarringen of zaagsporen.
3. **Randen te netjes.** Bevels zijn overal gelijkmatig rond; echte oude planken hebben afgebrokkelde hoeken, splinters,
   uitgesleten randen en lichtere/donkerdere slijtplekken precies op de randen. Daar is nu geen randmasker voor.
4. **Vuil alleen op hoogte.** Geen vuil in hoeken, tussen latten of rond spijkers; geen roestuitloop onder spijkers.
5. **Textuur-scherpte.** 2k op 50 cm = 4 px/mm: in de macro net zacht. 4k zou helpen voor close-ups.
6. **Planken zijn perfect recht gezaagd** aan de uiteinden en allemaal exact dezelfde lengte.
7. **Spijkers** zijn alleen koppen, te klein om op afstand iets te doen, en precies gelijk van vorm.
8. **"Voor"-versie** heeft smooth shading zonder bevels, waardoor de randen extra blobbig ogen; het verschil is daardoor iets overdreven.

### Volgende keer anders

- Randmasker (bijv. Geometry Nodes "edge angle" of een AO/pointiness-bake) voor slijtage en lichtere randen.
- Aparte kopse-kant-textuur (jaarringen) en willekeurig afgezaagde/afgebrokkelde uiteinden.
- 4k-textuur voor de macro-camera.
- Referentie: liefst een eigen foto van een oud krat bij bewolkt weer, op 1–2 m, met iets van bekende maat ernaast.

### Handwerk

Geen. Substance Painter is niet gebruikt.

### Verbeterronde (v2, akkoord Rafi 26-11-2026)

Vuil en roest bewust overgeslagen (komt in niveau 3). v1-renders bewaard in `renders/niveau1/crate_v1/` (niet meer
reproduceerbaar met het huidige script; de code van v1 staat in commit e0fb2fa).

**Wat we deden** (alles in `tools/props/build_crate.py`):

- **Jaarringen op de kopse kanten**: in de shader. Masker = normaal in objectruimte langs de plank (kopse kant).
  Wave-textuur "rings" rond een hart dat per plank 0–14 cm buiten de plank ligt (zoals in een echte stam), ringafstand ±4.5 mm,
  vervormd met ruis, donkere smalle "latewood"-band per ring, kopse kant donkerder/warmer en ruwer (0.95), ringen licht verhoogd (bump 0.3 mm).
- **Afgebrokkelde randen en splinterige uitscheuringen**: echte geometrie. Elke plank is nu een dicht raster
  (5 mm in de lengte, 1.2 mm dwars) in plaats van een kubus met bevel-modifier. In Python (numpy):
  ronde randen via een "rounded box" (straal 1.8–3.5 mm per plank), daarna binnen 6 mm van een rand stukjes weggedrukt
  tot 3 mm diep met ruis die 5× uitgerekt is langs de nerf (lange, dunne uitscheuringen zoals afgebroken splinters),
  met een steile drempel (scherpe breukwanden). In de laatste 3 cm van elke plank breekt meer af (daar wordt een krat gestoten).
- **Scheve, ongelijke uiteinden**: elke plankkop is tot ±2° uit het haakse gezaagd (in twee richtingen), heeft een ruw
  zaagvlak (±0.3 mm) en planken verschillen ±3 mm in lengte.
- **Scherpere textuur**: `rough_wood` in 4k (8 px/mm i.p.v. 4 px/mm). `fetch_assets.py --tex rough_wood --res 4k`.
- Totaal 410k vlakken; het krat bouwen duurt ±4 s, renders 3.6–6.4 s per camera (zelfde als v1). Kalibratie ongewijzigd
  (patch 22: 121/121/120 zon, 122/121/121 bewolkt).

**Beelden**: `v1_v2_corner.png` en `v1_v2_crate34.png` (v1 naast v2), `krat_v2_zon_34.png`, `krat_v2_bewolkt_34.png`,
`krat_v2_zon_hoek_macro.png`. `referentie_vs_render.png` en `voor_na_*.png` tonen nu v2.

**Wat werkte**: de macro is duidelijk scherper; randen zijn niet meer overal even rond maar hebben hier en daar
een hap eruit, vooral aan de plankkoppen; de bovenrand van het krat vangt nu onregelmatig licht.

**Wat nog nep oogt (eerlijk)**:

1. **Jaarringen** zie je bij 15 mm dikke latten vooral als strepen; op de bovenkant van de palen (4 × 4 cm) zijn ze te
   regelmatig en het kopse hout heeft geen zaagsporen of uitgerafelde vezels.
2. **Uitscheuringen** zijn ingedrukte stukjes, geen losse splinters die omhoogstaan. Het breukvlak houdt dezelfde houttextuur
   (in het echt is vers gebroken hout lichter en vezeliger dan het verweerde oppervlak).
3. **Spijkers** zijn platte grijze schijfjes: geen bolling, geen ingedeukt hout eromheen (bewust bewaard voor niveau 3, samen met roest/vuil).
4. Hout wijkt nog steeds af van de referentiefoto (nieuw grenen vs. oud verweerd hout); een eigen foto van een oud krat blijft welkom.
5. Een ronde rand + afbrokkeling is nog steeds overal min of meer even groot; echte slijtage zit vooral op de plekken
   waar het krat wordt vastgepakt en neergezet.

---

## Niveau 2 – Herbruikbare materialen met knoppen

### Draaien

```powershell
.\render_niveau2.bat
```

Dat doet: texturen (4k) en referentiefoto's ophalen (`tools/materials/compare.py --fetch`, alleen CC0) → materiaalbibliotheek
bouwen en testen (`tools/materials/matlib.py` → `assets/materials/matlib.blend`) → per HDRI de vaste lookdev-scène
(`--cam hero --out renders\niveau2\<hdri>`) → alle presets op een 2 × 2 m vlak renderen (`tools/materials/render_materials.py`,
bij zon ook het knoppenvel) → vergelijkingsbeelden (`tools/materials/compare.py`). Totaal ±13 minuten:
72 beelden 1920×1080 (256 samples, OptiX) in gemiddeld 7–8 s, plus 60 knopbeelden 960×540.

### Wat we deden

- **Tien materialen, twaalf presets.** Baksteen, stucwerk, stoeptegels, klinkers, asfalt, beton, dakpannen, hout, metaal, glas.
  Een preset is een materiaal plus knopwaarden: `hout_kaal`/`hout_geverfd` en `metaal_geverfd`/`metaal_roestig` gebruiken
  hetzelfde materiaal, alleen andere knoppen. Basis per materiaal: een gescande CC0-textuurset van Poly Haven (zie `ATTRIBUTION.md`);
  glas is volledig procedureel.
- **Knoppen** (Value/RGB-nodes met vaste namen, straks de parameters van de Unreal-materiaalinstance):
  `knob_color` (tint; bij hout/metaal de verfkleur, bij glas de doorlaatkleur), `knob_wear`, `knob_dirt`, `knob_wet` (0–1),
  plus `knob_paint` (verfdekking) en `knob_rust` bij hout/metaal. Script-API: `matlib.build()`, `set_knobs()`, `get_knobs()`, `apply_preset()`.
- **Schaalbaar.** UV's in meters (1 UV = 1 m); het materiaal schaalt zelf naar de echte textuurmaat uit de Poly Haven-metadata.
  Vuil, nat en grote kleurvariatie gebruiken de wereldpositie en de wereldnormaal: één materiaal werkt op vloer, muur en dak.
  Een ruis op ±1.6 m schaal (±8% helderheid, ±0.06 ruwheid) breekt herhaling van de textuur op afstand.
- **Gedeelde weer-laag** (node group `MAT_Weather`):
  - *slijtage*: hoge punten + fijne ruis worden lichter, minder verzadigd en krijgen een eigen ruwheid (vloeren gepolijst, muren ruwer);
  - *vuil*: holtes (AO, lage hoogte) + vlekken, op muren ook afloopstrepen naar beneden; vuil is een film (35% van het oppervlak blijft zichtbaar);
  - *nat*: poreuze materialen worden donkerder (tot −64% bij baksteen), alles glanzender; op muren in strepen,
    op vlakke vloeren vanaf wet 0.45 plassen (±27% van het vlak bij wet 1) met ruwheid 0.02 en vlakke normaal.
- **Verf** (hout, metaal): dekking via `knob_paint`, afbladderen via `knob_wear` (wear 0.35 ≈ 20% kaal), verf volgt de ondergrond
  gedempt en verkrijt/verbleekt in vlekken. **Roest** (metaal): `rust_coarse_01`-laag in holtes en op kale plekken, niet-metallisch, iets dikker.
- **Glas**: dunne ruit (thin wall, IOR 1.52), stof bij randen en onderkant, krassen als dunne lijnen, druppels (voronoi) en lopers bij nat.
  Achter de ruit een onverlichte kamer met één licht blok, zodat doorzicht én spiegeling te zien zijn.
- **Testopstelling** (vaste lookdev-scène ongewijzigd, kalibratie geladen): 2 × 2 m vlak met 2.5 mm raster en echte displacement.
  Muur op y = 0.55 achter de bollen, vloer onder de bollen, dak 40° achter de bollen. Camera's: `dichtbij` 50 mm op ±0.55 m,
  `hero` (vaste camera), `veraf` 50 mm op ±9 m.
- **Snelheid (fout gevonden door Rafi).** Een script dat een opgeslagen `.blend` opent, renderde stil op de CPU (±90 s per beeld, GPU ±10%):
  apparaatvoorkeuren staan niet in een `.blend`. Nu roept elk renderscript eerst `tools/lookdev/cycles_gpu.py:use_gpu()` aan
  (ook `render_crate.py` van niveau 1, dat dezelfde fout had). Twee Blender-processen tegelijk op één GPU bleken trager (38 s vs 16 s).

### Beelden (`media/niveau2/`)

| Bestand | Wat |
|---|---|
| `<preset>.png` | referentiefoto (CC0) naast dichtbij zon, dichtbij bewolkt en veraf bewolkt |
| `<preset>_knoppen.png` | dichtbij per knop: basis, kleur, slijtage, vuil, nat (zon) |
| `overzicht_dichtbij.png`, `overzicht_hero.png` | alle presets naast elkaar |

### Wat werkte

- Klinkers, asfalt, baksteen en dakpannen lezen dichtbij als echt: dat is vooral de kwaliteit van de scans plus echte displacement.
- De knoppen doen wat ze moeten op alle materialen, met één gedeelde weer-laag; kleur/vuil/nat/slijtage zijn per script te zetten.
- Belichting blijft gekalibreerd (zelfde `.calib.json`), dus materialen zijn onderling eerlijk te vergelijken.

### Wat nog nep oogt (eerlijk)

1. **Niet Nederlands genoeg.** Baksteen: stenen ±30% te groot (±8 cm per laag i.p.v. ±6.2 cm voor waalformaat) en te oranje vergeleken met de foto.
   Stoeptegels: de scan heeft tegels van ±60 × 30 cm i.p.v. de 30 × 30 stoeptegel. Dakpannen: mediterrane monnik-non-pannen, geen Hollandse (OVH-)pannen.
2. **Geverfd hout**: schilfers liggen als gelijkmatige vlekjes over het hele vlak ("dalmatiër"), niet geconcentreerd op randen,
   onderkant en plankkoppen waar verf echt loslaat. Verfkleur leest bijna wit.
3. **Geverfd metaal** oogt als vlak plastic: te egaal, geen sinaasappelhuid, geen roestuitloop onder schilfers.
4. **Roestig metaal**: de verfresten zijn grote witte vlekken die eerder op sneeuw/schuim lijken; nat doet bijna niets (porositeit 0, terwijl roest juist water opneemt).
5. **Glas**: dichtbij zie je alleen de gespiegelde lucht; stof en krassen zijn bij de standaardwaarden nauwelijks zichtbaar. Geen kozijn, en dat maakt een ruit pas geloofwaardig.
6. **Beton** heeft een gele, vlekkerige scan; leest meer als vuile garagevloer dan als Nederlands beton.
7. **Veraf**: een vlak van 2 × 2 m laat herhaling van de textuur niet zien; de anti-herhalingsruis is daarmee niet echt getest. Een vlak van 10 × 10 m zou dat wel doen.
8. **Puddels** zijn spiegelvlakken met een harde rand; geen rimpels, geen natte overgangszone, en displacement loopt er nog onder door.
9. **Geen referentiefoto** (CC0) gevonden voor stucwerk en geverfd metaal; daar staat de hero-render in plaats van een foto.

### Volgende keer anders

- Waalformaat-baksteen en 30 × 30-stoeptegel als procedureel patroon (eigen stenen-indeling) met de scan alleen voor oppervlaktedetail.
- Verfschilfers sturen met een randmasker (Geometry Nodes edge/pointiness of AO-bake) en zwaartekracht (onderkant).
- Roest poreus maken (nat donkerder) en roestuitloop onder chips; verfresten kleiner en scherper.
- Groot testvlak (10 × 10 m) voor het herhalingsprobleem; eigen foto's van Nederlandse straten als referentie.

### Handwerk

Geen. Substance Painter niet gebruikt.

### Verbeterronde (v2, gevraagd door Rafi op 26-11-2026)

v1-renders bewaard in `renders/niveau2_v1/` (code van v1 in commit 93320b9).

**Wat we deden:**

- **Baksteen in waalformaat.** Gemeten met autocorrelatie van de hoogtekaart: de scan had lagen van 69.7 mm en steen+voeg van 232 mm
  (de v1-schatting "30% te groot" was dus te ruim, het was ±12%). Nu geschaald naar 62 mm per laag (50 mm steen + 12 mm voeg) en
  220 mm per steen (u × 0.95, v × 0.89) via een nieuwe `scale` per materiaal. Standaardtint dieper rood-bruin (0.78 / 0.60 / 0.56).
- **Stoeptegels 30 × 30.** Andere scan: `concrete_pavement_02` (Charlotte Baglioni, CC0), gemeten periode 300 mm in beide richtingen.
- **Hollandse pannen.** `roof_09` (Rob Tuytel, CC0): S-vormige pannen in plaats van mediterrane monnik-non. De metadata zegt 4 m,
  maar dan werden pannen 33 cm breed; geschaald × 0.68 (±23 cm, zoals een Hollandse pan). Tint warmer rood.
- **Verf laat los waar het in het echt gebeurt:** in voegen en naden (lage AO), in de onderste 60 cm van een muur (spatzone),
  in clusters. Gedeeltelijke dekking (`paint` < 1) geeft kleine, scherpe resten in plaats van grote vlekken.
- **Geverfd metaal minder plastic:** sinaasappelhuid (bump ±1 mm), roestuitloop als dunne bruine strepen naar beneden (sterkte via `knob_rust`).
- **Roestig metaal:** verfresten kleiner, scherper en grijsgroen; roest is nu poreus (wordt donkerder als het nat is), kaal staal niet.
- **Glas met kozijn:** 8 × 7 cm, gemaakt met hetzelfde geverfd-houtmateriaal uit de bibliotheek (hergebruik getest; box-UV's in meters,
  nerf langs de lange kant). Close-up nu op de onderhoek: kozijn, stof langs de onderrand, doorzicht.
- **Herhalingstest:** `--groot` rendert baksteen (10 × 5 m muur), stoeptegels, klinkers en asfalt (10 × 10 m) met 35 mm van 9–13 m.

**Beelden:** `v1_v2_<preset>_<camera>.png` (voor/na), `herhaling_groot.png`, en alle `<preset>.png` / `_knoppen.png` / overzichten opnieuw.

**Wat werkte:** baksteen leest nu als Nederlandse gevel (kleinere, donkerdere stenen); stoeptegels en pannen hebben de goede vorm
en maat; geverfd hout bladdert af langs naden en onderaan in plaats van overal; roestig metaal heeft geloofwaardige verfresten;
het kozijn maakt het glas meteen een raam; hetzelfde houtmateriaal werkte zonder aanpassing op het kozijn.

**Wat nog nep oogt (eerlijk):**

1. **Herhaling op 10 m (nieuw zichtbaar dankzij de grote test):** in asfalt herhaalt dezelfde scheur elke 3 m als vier parallelle
   lijnen: meteen nep. Op de bakstenen muur zie je een licht vlekkenpatroon dat zich herhaalt. Stoeptegels en klinkers vallen mee.
   De grote ruis (±8%) is te zwak; nodig: textuur-"bombing" / willekeurig gedraaide en verschoven tegels, of scheuren als eigen decal-laag.
2. **Dakpannen dichtbij** zijn wazig: de scan is na herschaling maar ±1.5 px/mm. Pannen zijn grijs-wit uitgeslagen; dat is de scan, niet ons vuil.
3. **Geverfd metaal** is beter (sinaasappelhuid, roeststrepen), maar de afbladderzone onderaan lijkt nog meer op een vuilrand dan op verf die loslaat.
4. **Geen randmasker voor echte modellen:** schilfers volgen voegen en de onderkant, niet de randen van een mesh (dat vraagt een gebakken randmasker per prop).
5. **Glas**: het kozijn zit plat in de muur zonder sponning of kit; geen tussenroede/roeden zoals bij Nederlandse ramen.
6. Nog steeds geen CC0-referentie voor stucwerk en geverfd metaal (eigen foto's welkom).

### Ronde 3: herhaling (gevraagd door Rafi op 26-11-2026)

v2-renders bewaard in `renders/niveau2_v2/` (code van v2 in commit 777d0b0).

**Wat we deden:**

- **Rijen willekeurig verschuiven** (`shuffle` in `texture_set`): de baksteen- en tegelscan zijn eerst gemeten (rijperiode en
  positie van de voeg in de hoogtekaart). Elke laag stenen / rij tegels krijgt een eigen willekeurige verschuiving van een héle
  steen (232 mm) of tegel (300 mm). Voegen lopen dus door, het verband blijft kloppen, maar het vlekkenpatroon van de scan herhaalt niet meer.
- **Asfalt: andere scan** (`asphalt_04`, 4 m, zonder scheur) plus een tweede, verschoven lookup die met een zachte ruis wordt ingemengd.
  De scheur uit `asphalt_02` herhaalde als parallelle lijnen; scheuren horen in een aparte decal-laag (later niveau).
- **Dakpannen in 8k** (`roof_09`), want 4k na herschaling gaf ±1.5 px/mm.
- **Geverfd metaal: geen spatzone-afbladderen meer** onderaan (las als een vuilrand); alleen naden en de schilferruis.

**Beelden:** `v2_v3_<preset>_<camera>.png` (voor/na), `v2_v3_baksteen_groot_detail.png` (uitsnede 10 m-muur), `herhaling_groot.png`.

**Wat werkte:** op de 10 m-muur is het raster van vlekken weg (zie de uitsnede); de voegen en het halfsteensverband kloppen dichtbij nog.
Het asfalt heeft geen herhalende scheuren meer; geverfd metaal heeft geen vuilrand meer onderaan.

**Wat nog nep oogt (eerlijk):**

1. **Baksteen 10 m**: zwakke horizontale banden blijven (in de hoogte herhaalt de scan nog elke ±1.25 m; alleen de breedte is geschud).
2. **Stoeptegels**: de tegelmaat in de scan is niet precies 300 mm, dus bij verschoven rijen staan de voegen hier en daar 1–3 mm verspringend.
3. **Asfalt** is nu een egaal, licht en wat glad oppervlak (meer een parkeerplaats dan een Nederlandse weg met grof ZOAB); dichtbij zachter (4 m-scan in 4k).
4. **Dakpannen dichtbij** blijven wazig, ook in 8k: de scan zelf is zacht. Van normale afstand prima. Een scherpere pannenscan (of eigen procedurele pan) is nodig voor close-ups.
5. Punten 3–6 van ronde 2 (randmasker voor modellen, glasdetails, referentiefoto's) staan nog open.

### Ronde 4 (gevraagd door Rafi op 26-11-2026)

Rafi vond het v2-asfalt (`asphalt_02`, grof, met scheuren) veel beter dan het gladde v3-asfalt: "lijkt gewoon ander soort asfalt".
v3-renders bewaard in `renders/niveau2_v3/` (code in commit bf4bc49).

**Wat we deden:**

- **Asfalt terug naar `asphalt_02`.** De herhaling breken we nu door de helft van het oppervlak (ruismasker, vlekken van ±2 m)
  met een 90° gedraaide en verschoven tweede lookup te tonen; de tangent-space normal van die lookup draait mee terug
  ((r, g) → (g, 1 − r)). De scheur loopt dus niet meer als vier evenwijdige lijnen.
- **Baksteen ook in de hoogte geschud**: elke laag pakt een willekeurige andere laag uit de scan (een even aantal lagen verder,
  zodat het halfsteensverband klopt) én schuift een hele steen opzij. Periodes nu exact 1/6 (stenen) en 1/20 (lagen):
  een naadloze scan bevat altijd een heel aantal stenen.
- **Stoeptegels**: alleen nog in de hoogte geschud. De tegels in de scan liggen niet op een exact raster (met de hand gelegd);
  zijwaarts schuiven liet voegen 5–10 mm verspringen.

**Beelden:** `v3_v4_*.png`, `v2_v4_asfalt_*.png` (v2-look terug, zonder evenwijdige scheuren), `v2_v4_baksteen_groot_detail.png`.

**Wat werkte:** het asfalt heeft de grove v2-look terug en de scheur vormt geen vier evenwijdige lijnen meer; de bakstenen muur
heeft op 10 m geen vlekkenraster en geen banden meer; de voegen van de stoeptegels lopen weer recht door.

**Wat nog nep oogt (eerlijk):**

1. **Asfalt op 10 m**: door de 90°-draaiing liggen er nu ook lange rechte dwarsscheuren; samen lijkt het soms op een raster
   van betonplaten. Echte scheuren hebben willekeurige richtingen. Oplossing: scheuren als losse decals (later niveau) en de
   basis-asfalt zonder scheur; of meer dan twee lookups met kleine draaiingen (dan wel opletten voor de normal map).
2. **Baksteen**: een paar opvallend donkere stenen komen op 10 m herkenbaar terug (minder dan het raster, maar zichtbaar als je zoekt).
3. Dakpannen dichtbij wazig, glasdetails, randmasker voor modellen en referentiefoto's (stucwerk, geverfd metaal) staan nog open.

---

## Niveau 3 – Verouderingssysteem (nieuw, gebruikt, oud)

### Draaien

```powershell
.\render_niveau3.bat
```

Dat doet: texturen en CC0-referentiefoto's ophalen → decal-texturen tekenen (`tools/aging/make_decals.py`) → per staat het krat
bouwen (`build_crate.py --chips`) en verouderen (`tools/aging/age_crate.py`) → krat in de lookdev-scène voor beide HDRI's
(+ `render_crate.py`) → bakstenen muur en asfalt in drie staten (`tools/aging/render_planes.py`) → vergelijkingsbeelden
(`tools/aging/compare.py`). Totaal ±12 minuten; OptiX overal gecontroleerd in `renders/niveau3.log`.

### Wat we deden

- **Eén getal voor de leeftijd**: 0 = nieuw, 0.5 = gebruikt, 1 = oud. Per effect staat in `age.AMOUNTS` hoe sterk het is per staat;
  elk effect is per materiaal te overschrijven (`set_age(mat, 1.0, moss=0)`: zo krijgt asfalt alleen mos in de scheuren).
- **Werkt op elk object** (`tools/aging/age.py`): de invoer van elke Principled BSDF (kleur, ruwheid, normal, metallic) gaat door één
  gedeelde node group `AGE_Weathering`. De maskers komen uit de geometrie tijdens het renderen, dus geen UV's of bakken nodig:
  holtes = Cycles-AO-node (3 cm, andere objecten tellen mee: de kier tussen twee planken is een holte), bolle randen = Bevel-node
  vergeleken met de echte normaal (alleen waar AO hoog is, dus geen binnenhoeken), boven/zijkant uit de wereldnormaal,
  spatzone (onderste 18 cm) en vochtzone (onderste 10 cm) uit de hoogte boven de grond. Knoppen: Value-nodes `age_<effect>`.
- **Effecten**: vuil (holtes, spatzone, stof op bovenvlakken), randslijtage (hout lichter, metaal kaal staal), roest (alleen metaal,
  eerst in holtes; oranje tot donkerbruin, niet-metallisch, ruw), regenstrepen (verticale vlakken), mos/algen (laag, holtes en
  bovenvlakken, in eilanden; algenfilm plus mos-kussentjes met bump), hout vergrijst (blootgestelde vlakken eerst, kieren blijven bruin)
  of is juist vers gezaagd.
- **Decals** (zoals mesh-decals in een game): een rastermesh die met ray-casts op het oppervlak wordt geprojecteerd en stopt bij randen
  en kieren. Drie soorten, allemaal eigen werk:
  - *roestuitloop*: onder een spijker een vlek rond de kop en een streep naar beneden die smaller en zwakker wordt; vermenigvuldigt
    wat erachter ligt (gekleurde Transparent BSDF), zodat de houtnerf blijft. Gebruikt: 20 van de 48 spijkers, oud: alle 48.
  - *etiket*: nepmerk "Lowland Fruit" (naam van de studio, nep-streepjescode, lettertype Aileron CC0). Met de leeftijd vergeeld,
    verbleekte inkt, grauw, waterranden, vuil van onderen, rafelige randen en bij oud een afgescheurde hoek.
  - *asfaltscheuren*: 6 gegenereerde scheurmaskers (random walk met vertakkingen), willekeurig gekozen, geschaald (0.8–2.4 m)
    en gedraaid; gebruikt 7, oud 16 op 10 × 10 m; bij oud mos in de scheur.
- **Krat (uitgestelde punten van niveau 1)**: spijkers zijn bolle koppen (±0.8 mm boven het hout, iets scheef ingeslagen) in plaats
  van platte schijfjes; de spijkers zijn schoon staal en roesten via de verouderingslaag; het vuilverloop onderin zit niet meer in
  `build_crate.py` maar in de verouderingslaag (`render_niveau1.bat` geeft dus nu een schoner krat dan in niveau 1);
  `--chips` (0.25 / 0.6 / 1.0) maakt de afbrokkeling dieper met de leeftijd (zelfde seed, dezelfde planken).
  Correctie: het krat heeft 48 spijkers, niet 96 zoals bij niveau 1 stond.
- **Materiaalvlakken**: bakstenen muur (2 × 2 m; camera's dichtbij, voet en heel) en asfalt (10 × 10 m; dichtbij en veraf).
  Nieuw asfalt is donkerder (vers bitumen) via de kleurknop van de bibliotheek.

### Beelden (`media/niveau3/`)

| Bestand | Wat |
|---|---|
| `krat_drie_staten.png` | krat nieuw / gebruikt / oud: 3/4, ooghoogte en macro (bewolkt) |
| `krat_drie_staten_zon.png` | 3/4 bij zon |
| `krat_nieuw_referentie.png`, `krat_oud_referentie.png` | naast nieuwe kratten en verweerd hout met roestige spijkers (CC0) |
| `muur_drie_staten.png`, `muur_oud_referentie.png` | bakstenen muur; oud naast algen aan de voet van een muur (CC0) |
| `asfalt_drie_staten.png`, `asfalt_nieuw_referentie.png`, `asfalt_oud_referentie.png` | asfalt met scheur-decals; naast nieuw asfalt en mos in een scheur (CC0) |

### Wat werkte

- De drie staten van het krat lezen meteen als nieuw (blank grenen, glanzende spijkers, schoon etiket), gebruikt (bruin-grijs,
  etiket iets vergeeld) en oud (zilvergrijs, roestige spijkers met uitloop, vergaan etiket, algen onderin).
- Roestuitloop en etiket volgen de echte plank en stoppen bij de rand.
- Asfaltscheuren dichtbij overtuigen: onregelmatig, vertakt, in alle richtingen, bij oud groen in de scheur.
- Eén node group voor hout, staal, baksteen en asfalt, zonder aanpassing per object.

### Wat nog nep oogt (eerlijk)

1. **Oud hout is te koud en te donker** naast de referentie: echt verweerd hout is lichter, zilver-beige met warme plekken; ons oud
   is vrij egaal donkergrijs (vuil, regenstrepen en vergrijzen stapelen).
2. **Algen onderaan het oude krat** vormen een te gelijkmatige band langs de hele onderrand; in de referentie zit het groen in plekken.
3. **Nieuw krat**: de scan houdt zijn diepe scheuren en nerfgroeven; een echt nieuw krat is glad geschaafd (andere scan nodig, zie les 16).
4. **Asfalt veraf**: de rechte scheuren uit de basisscan (`asphalt_02`) blijven als raster zichtbaar, ook bij "nieuw"; de decals zijn
   op 10 m nauwelijks te zien.
5. **Muur**: "gebruikt" verschilt bijna niet van "nieuw"; regenstrepen zijn ruis en beginnen niet onder een dorpel of afdekking.
   Algen aan de voet zijn een dunne groene rand, geen plukjes in de voegen.
6. **Mos is alleen kleur + bump**, geen echte plukjes; dichtbij leest het als groene verf.
7. **Spijkers**: geen ingedeukt hout rond de kop, en geen enkele is krom of uitgestoken (de referentie heeft dat juist).
8. **Etiket** plakt perfect vlak; een oud etiket krult en bladdert op aan de randen.
9. **Voor Unreal (niveau 4)** moeten de AO- en Bevel-maskers gebakken worden (vertex colors of textuur): Unreal heeft geen AO/Bevel-shadernode.
10. Geen CC0-referentie voor een "gebruikt" krat gevonden; dat oordeel is op gevoel.

### Volgende keer anders

- Een geschaafde houtscan als basis voor procedurele veroudering in plaats van een al verweerde scan.
- Uitrekenen waar water blijft staan (ray-cast naar boven: beschut of niet) in plaats van alleen hoogte en holtes.
- Kromme en uitstekende spijkers als variatie; echte mos-geometrie voor dichtbij.

### Handwerk

Geen. Alles via scripts; Substance Painter niet gebruikt.

---

## Niveau 4 – Eén ruimte: een stenen tuinschuur

### Draaien

```powershell
.\render_niveau4.bat
```

Dat doet: texturen, decals en de CC0-HDRI `pump_house` ophalen → de drie kratten van niveau 3 opnieuw verouderen (met de
fixes hieronder) → de schuur bouwen (`tools/room/build_shed.py` → `assets/scenes/schuur.blend`) → dag en avond vanuit drie
camera's renderen, belichten en graderen (`tools/room/render_shed.py`) → referentiebeelden van een echte ruimte door dezelfde
camera en grading (`tools/room/render_ref.py`) → vergelijkingsbeelden (`tools/room/compare.py`). Totaal ±7 minuten:
dag ±45 s en avond ±20 s per beeld (1920×1080, 256 samples, OptiX).

### Waarom een schuur

Alles wat erin staat bestaat al in het lab: baksteen, beton, planken, geverfd hout, metaal, glas, de kratten en het
verouderingssysteem. Zo gaat dit niveau over het licht, niet over nieuwe materialen. Een keuken vraagt eerst kastjes, tegels,
apparaten en kranen.

### Wat we deden

- **Echte maten** (constanten bovenin `build_shed.py`): binnen 3,00 × 2,40 m, halfsteens muren (100 mm), lessenaarsdak van
  2,35 naar 2,05 m, sporen 44 × 120 mm h.o.h. 600 mm met dakbeschot van 18 mm, raam 800 × 700 mm (borstwering 1,05 m) met
  middenstijl, deur 850 × 2000 mm naar buiten open, werkbank 1,60 × 0,60 m (blad op 900 mm), wandplanken op stalen hoeksteunen.
- **Alles uit eerdere niveaus**: elk materiaal is een eigen kopie uit de bibliotheek van niveau 2 met eigen knoppen
  (binnenkant van de muur doffer en stoffiger dan een gevel), daarna de verouderingslaag van niveau 3 (vuil in hoeken, slijtage op
  randen, stof op bovenvlakken; binnen geen regen of mos). De drie kratten (nieuw, gebruikt, oud) komen uit niveau 3.
- **Rommel** (allemaal procedureel en merkloos): verfblikken met hengsel, terracotta potten, weckpotten, oude planken tegen de
  muur, kartonnen dozen met tape, zakken potgrond, zinken emmer en gieter, tuinslang aan de muur, schop, bezem, kruk,
  opbouw-leidingbuis met schakelaar, vlekken en gemorste potgrond op de vloer. Buiten: een betegelde tuin, schutting en de muur van de buren.
- **Licht in echte eenheden.** Gemeten: Cycles rekent 1 W = 683 lm, en de fysieke lucht (`MULTIPLE_SCATTERING`) geeft
  ±93.000 lux zon op 60° en ±10.000 lux van de lucht alleen. Dus:
  - *lucht*: fysieke lucht zonder zonneschijf; *zon*: een Sun-lamp met de directe instraling die het luchtmodel op die
    hoogte geeft (gemeten tabel `SUN_IRR`, bv. 24°: ±115 W/m² en warm), hoek 0,53° zoals de echte zon;
  - *lamp*: gloeilamp 60 W-equivalent, 806 lm → 1,18 W, 2700 K (kleur via Planck); de matte peer gloeit met de
    luminantie die bij die lichtstroom hoort, het licht zelf komt van een puntlamp (geen dubbele telling);
  - dag: zon 24° hoog, schijnt schuin door het raam (zonvlek met de schaduw van de middenstijl en de schutting op de muur);
    avond: zon 6° onder de horizon (einde burgerlijke schemering), de lamp neemt het over.
- **Belichten zoals een camera** (`render_shed.py`): eerst een ruwe scene-lineaire EXR, dan meten zoals matrixmeting
  (centrumgewogen log-gemiddelde, felste 3% genegeerd) en dat op 16% grijs leggen. Dag binnen: +0,6 tot +2,3 EV, avond:
  +6,4 tot +6,9 EV: de schuur is 's avonds ±4,6 stops donkerder dan overdag, zoals in het echt. Raam en deur klappen
  overdag dicht (wit), zoals bij een echte foto van binnen.
- **Gradering in lineair licht**, vóór AgX (Medium High Contrast): automatische witbalans op halve sterkte (een camera haalt
  een gloeilampzweem nooit helemaal weg), lensgloed en bloom rond begrensde hooglichten, vignettering, laterale chromatische
  aberratie (±0,06%), sensorruis (schot- plus leesruis), scherptediepte (f/4, f/2,8) en een camera die nooit helemaal recht
  wordt gehouden (0,6–1,2° rol).
- **Referentie: een echte kleine ruimte.** Geen CC0-foto van een schuur van binnen gevonden. Wel een HDRI van een echt
  bakstenen pomphuisje met raam (Poly Haven `pump_house`, CC0): `render_ref.py` kijkt daarin met dezelfde 22 mm-camera en
  stuurt het beeld door precies dezelfde belichting, witbalans, lens en AgX. Zelfde "camera", dus een eerlijke vergelijking.
- **Fixes uit niveau 3** (in `tools/aging/age.py`; de kratten van niveau 3 zijn opnieuw verouderd): oud hout is nu
  zilver-beige met warme plekken in plaats van egaal koud grijs, en algen groeien in eilanden in plaats van als gelijkmatige
  band langs de onderrand. Binnen staat het mos van het oude krat op 0,35 (opgedroogd). Mos als echte plukjes staat nog open.

### Beelden (`media/niveau4/`)

| Bestand | Wat |
|---|---|
| `schuur_dag_<camera>.png`, `schuur_avond_<camera>.png` | de "foto's": deur (in de deuropening), hoek (naar raam en deur), bank (werkbank onder het raam) |
| `klein_bekeken.png` | alle zes op 480 px breed naast twee beelden van het echte pomphuis: de test "klein bekeken" |
| `dag_avond.png` | dezelfde drie standpunten overdag en 's avonds |
| `naast_referentie.png`, `naast_referentie_raam.png` | schuur naast het echte pomphuis, zelfde camera en grading |

### Wat werkte

- Klein bekeken lezen vooral `dag deur` en `avond deur` als foto: het licht doet het werk. De zonvlek met de schaduw van de
  middenstijl en de schutting, het dichtgeslagen raam, het zachte indirecte licht op de achterwand en de warme lamp met
  harde schaduwen 's avonds komen allemaal vanzelf uit de echte verhoudingen; niets is met de hand bijgelicht.
- Fysieke eenheden plus camerameting geven vanzelf de goede verhouding tussen binnen en buiten, en tussen dag en avond.
- Hergebruik werkte: bibliotheekmaterialen, verouderingslaag en kratten zonder aanpassing in een nieuwe scène.
- Gemiddelde sRGB van `dag deur` 122/101/87, van het echte pomphuis 110/101/83: dezelfde orde van helderheid en kleur.

### Wat nog nep oogt (eerlijk)

1. **Baksteen is te netjes.** Naast het pomphuis zie je het meteen: echte binnenmuren hebben uitgeknepen, ongelijke voegen,
   kalkuitslag, scheve stenen en vlekken. Onze muur is overal even regelmatig (behangpapier van dichtbij).
2. **Te opgeruimd, te weinig kleine dingen.** Geen spinnenwebben, geen stof op de planken, geen losse schroeven, lappen,
   handschoenen of kabels; alles staat los van elkaar.
3. **Verfblikken** zonder etiket (bewust: geen merken) lezen als plastic bakjes. Een eigen nep-etiketset zou helpen.
4. **Zakken potgrond** lezen als groene blokken.
5. **Avond: buiten te verzadigd blauw.** De halve witbalans (blauw × 1,9) maakt de schemering door de deur feller blauw dan een telefoon zou doen.
6. **Ramen**: het stof op het glas leest als matglas, de schutting erachter als witte strepen.
7. **Geen stof in de lucht**: geen zichtbare zonnestraal door het raam (volumetrisch licht niet gedaan).
8. **Hooglichten**: het nieuwe krat in de zon klapt bijna wit dicht (2,35% van `dag deur` is geclipt, het pomphuis 0%);
   een echte foto loopt zachter af in de hooglichten.
9. **Buiten** is kaal: tegels, schutting en een muur, geen groen.
10. **Unreal**: nog niet gedaan. De scène is Cycles-only; voor Unreal moeten de AO/Bevel-maskers van de verouderingslaag
    gebakken worden en de lichteenheden vertaald (lux/candela, belichting in EV100).

### Volgende keer anders

- Eerst de camera's neerzetten, dan inrichten: in de eerste opzet stonden planken, schop en bezem tegen de linkermuur, die geen camera ziet.
- Een "binnenmuur"-variant van baksteen (uitgeknepen voegen, kalk, vochtplekken) en decals voor kleine rommel en spinnenwebben.
- Meer referenties van echte ruimtes via CC0-HDRI's van Poly Haven (workshop, garage, attic).

### Handwerk

Geen. Alles via scripts; Substance Painter niet gebruikt.

### Ronde 2 (gevraagd door Rafi op 26-11-2026)

Rafi: "ziet er goed uit maar kan beter", met de vijf grootste nep-punten van ronde 1. Ronde 1 bewaard in `renders/niveau4_v1/`
(code in commit 9ecdc70).

**Wat we deden:**

- **Rommelige binnenmuur** (`masonry_layer` in `build_shed.py`), een laag tussen de bibliotheek en de BSDF:
  - *uitgeknepen voegen*: de voeg is het laagste deel van de hoogtekaart van de scan (gemeten: de laagste ±18% ligt onder 0,28);
    de drempel schuift met een ruis omhoog, zodat specie hier en daar over de steenranden is gesmeerd, met een eigen reliëf;
  - *optrekkend vocht*: onder een rafelige vochtlijn op 25–45 cm is de steen donkerder, en precies op die lijn zit witte kalk
    (zouten kristalliseren waar het water verdampt); hoger nog losse kalkplekken, vooral op de voegen;
  - *lekstrepen*: een paar donkere strepen die van onder het dak naar beneden lopen.
- **Stof** (`dust_layer`): een lichtgrijze film op alles wat naar boven kijkt (planken, werkbank, blikken, kratten, vloer), gevlekt.
  Huisstof is licht; het vuil van de verouderingslaag is donker. Allebei nodig.
- **Spinnenwebben** in vijf hoeken (straalsgewijze draden plus een doorhangende spiraal, onderbroken, met stof erin), allemaal procedureel.
- **Kleine spullen**: hamer, losse schroeven en een poetslap op de werkbank, een handzaag aan een spijker, een stapel schoteltjes.
- **Nepmerk-etiketten** (`tools/room/make_labels.py`, Pillow): "Lowland Verf" op elk verfblik (soort, kleurvlak in de kleur van de
  verf, 2,5 L, pictogrammen, kleine letters als grijze lijntjes), "Lowland Tuin POTGROND 40 L" op de zakken. Allemaal eigen werk,
  geen echt merk, geen streepjescode.
- **Echte zakken potgrond**: lensvormige doorsnede, platte onderkant, dichtgelaste platte uiteinden, klonterige inhoud, glanzend plastic met opdruk.
- **Zonnestralen**: een volume met zwevend stof vult de schuur (verstrooiing 0,012 per meter, gevlekt, voorwaarts strooiend zoals
  stof). Overdag zie je de zon als bundels door het raam. 's Avonds staat het stof op een kwart (neergedaald), anders zette de
  kale lamp de hele schuur in de mist.
- **Schemering minder blauw**: de automatische witbalans is begrensd zoals bij een telefoon (versterking per kanaal tussen 0,75 en 1,5;
  ronde 1 ging tot 1,9 op blauw).
- Renders nu met 512 samples (het stofvolume ruist meer): dag ±2 min, avond ±30 s per beeld.

**Beelden:** `v1_v2_dag_deur.png`, `v1_v2_avond_deur.png`, `v1_v2_dag_hoek.png` (voor/na), en alle andere bladen opnieuw.

**Wat werkte:** de muur leest nu als een echte, snel gemetselde binnenmuur (vergelijk met het pomphuis); de blikken lezen als
verfblikken; de zakken als zakken; de bundels zon door het raam maken `dag hoek` en `dag bank` veel fotografischer;
's avonds is de lucht door de deur donkerblauw in plaats van fel cyaan.

**Wat nog nep oogt (eerlijk):**

1. **Avond is erg oranje.** Dat is wat een gloeilamp doet en de witbalans is nu bewust begrensd, maar een moderne telefoon zou
   het binnen wat neutraler maken; buiten blijft daardoor nog redelijk blauw. Het is een afweging tussen die twee.
2. **De muur is nu overal even vies**: de kalk en vochtlijn lopen langs alle muren gelijk; echt vocht zit vooral waar water
   bij kan (buitenhoek, onder de dakrand), niet overal.
3. **Spinnenwebben** zijn klein bekeken nauwelijks te zien; van dichtbij zijn het platte vlakken.
4. **Stofvolume** maakt overdag het hele beeld een tikje waziger; in het echt zie je stof vooral ín de bundel.
5. Punten van ronde 1 die blijven: ramen lezen als matglas, buiten is kaal, het nieuwe krat klapt in de zon bijna wit dicht
   (2,2% geclipt in `dag deur`), en de Unreal-versie is nog niet gemaakt.

Gemiddelde sRGB `dag deur`: ronde 1 122/101/87, ronde 2 117/106/94; het echte pomphuis 110/101/83.

---

## Niveau 5 – Eén gevel: generator voor grachtenpanden

### Draaien

```powershell
.\render_niveau5.bat
```

Dat doet: CC0-referentiefoto's ophalen → tien willekeurige panden (seed 5) op een kade aan een gracht bouwen en renderen
(`tools/facade/build_street.py`: `gevels` recht van voren, `straat` vanaf de overkant, `detail` op de kade) → de LOD-test
(`--lodtest`) → vergelijkingsbladen (`tools/facade/compare.py`). Totaal ±2 minuten (1920×1080, 256 samples).
Andere straat: `render_niveau5.bat --seed 12`. Elke `.json` naast een render bevat alle specs, dus elke straat is exact terug te bouwen.

### Wat we deden

- **Generator** (`tools/facade/gevel.py`): `random_spec(rng)` maakt een pand, `build(spec, x0, lod)` bouwt het.
  Parameters: breedte, verdiepingshoogtes, geveltop, aantal traveeën, raambreedte, roedeverdeling, baksteenkleur (of geverfd
  of stucwerk), kozijnkleur, deurkleur, deurzijde, aantal treden. `check_spec()` bewaakt de regels (penanten ≥ 45 cm,
  verdiepingen worden naar boven niet hoger, breedte 4,4–9 m).
- **Echte maten** (Amsterdamse grachtenpanden, 17e–18e eeuw): 4,8–8,4 m breed, gevel 300 mm, begane grond 3,6–3,9 m
  (verhoogd, stoep van 2–4 treden), verdiepingen 3,2 → 2,7 m, schuiframen 1,05–1,30 m breed met kozijn 80 mm, roeden 22 mm,
  hardstenen onderdorpels, plint van hardsteen, souterrainramen.
- **Vier geveltoppen**, elk als omtrek-polygoon:
  - *trapgevel*: 3–4 treden van ±1 m met natuurstenen afdekkingen;
  - *halsgevel*: hals van 1,7–3,2 m breed met fronton, natuurstenen klauwstukken op de schouders;
  - *tuitgevel*: steile tuit (62°) met kapje;
  - *lijstgevel*: rechte bovenkant met een houten kroonlijst (geprofileerd, met consoles) en een dak evenwijdig aan de straat.
  Ramen in de top worden alleen geplaatst waar ze binnen de omtrek passen; elke top krijgt een luik en een hijsbalk met kapje.
  Het dak achter de top is een zadeldak dat gecontroleerd onder de omtrek blijft (assert), zodat het nergens boven de gevel uitsteekt.
- **Details die het Amsterdams maken**: strekken (rollaag van staande stenen) boven elk raam en elke deur, schuiframen waarvan
  er soms één openstaat, vitrage of gordijnen achter sommige ramen, een donkere kamer van 90 cm achter elk raam (diepte),
  deuren met panelen en bovenlicht, en elk pand helt 0,3–1,4° voorover (Amsterdamse gevels zijn "op vlucht" gebouwd).
- **Kleuren**: baksteen in negen tinten (roodbruin, donkerbruin, paarsbruin, oranje en geverfd: zwart, donkergrijs, diep rood,
  oker); 10% stucwerk (30% bij lijstgevels); kozijnen meestal wit, soms crème, donkergroen of zwart. Buren krijgen nooit
  dezelfde top of dezelfde steen achter elkaar.
- **LOD's** (zelfde omtrek, dus geen "plop" bij wisselen):
  - LOD 0: alles (voorbeeldpand 27.510 driehoeken);
  - LOD 1: gaten in de muur, één kozijnring en één ruit per raam, geen roeden of ornamenten (11.192);
  - LOD 2: één geëxtrudeerde omtrek per pand, ramen en deuren als vlakken met kozijn en roeden erop getekend (114).
  In de straat staan aan beide kanten acht extra panden in LOD 2, zodat geen camera het einde van de rij ziet.
- **Licht en camera** uit niveau 4: fysieke lucht en zon (38° hoog, middag), dezelfde belichtingsmeting en gradering.
  Bestaande materialen uit niveau 2 (baksteen, stucwerk, geverfd hout, glas, dakpannen, klinkers) en de verouderingslaag.

### Beelden (`media/niveau5/`)

| Bestand | Wat |
|---|---|
| `gevels.png` | de tien panden recht van voren naast elkaar (de "klaar als"-test) |
| `straat.png`, `straat_naast_foto.png` | vanaf de overkant van de gracht, naast een CC0-foto van Amsterdamse grachtenpanden |
| `detail.png`, `detail_naast_foto.png` | op de kade, naast Herengracht 234 en de Binnenkant (CC0) |
| `lod_dichtbij.png`, `lod_veraf.png`, `lod.png` | hetzelfde pand in LOD 0, 1 en 2, van dichtbij en van 70 m |

### Wat werkte

- In `gevels.png` lezen alle tien panden als grachtenpand: de vier toptypes, de afwisseling in breedte, hoogte en kleur, en
  de vaste Amsterdamse ritmiek (raamassen, strekken, stoep, hijsbalk) geven samen het bekende beeld.
- De regels (penanten, omtrek, dak onder de top) voorkomen onmogelijke panden; het enige dat een keer misging (een penant van
  0,449 m door afronding) werd door `check_spec` gevangen.
- LOD 2 is van 70 m nauwelijks van LOD 0 te onderscheiden bij 0,4% van de driehoeken.

### Wat nog nep oogt (eerlijk)

1. **De straat is leeg.** Naast de foto mis je meteen bomen langs de gracht, fietsen, auto's, woonboten, lantaarnpalen en
   mensen. Dat zijn aparte assets (later niveau), maar zonder voelt het als een maquette.
2. **Te nieuw en te netjes**: geen verzakking, geen scheve ramen, geen reparaties of verschil in voegwerk, regenstrepen alleen zwak.
3. **Te regelmatig**: elk pand heeft dezelfde raamassen op elke verdieping; in het echt verschillen begane grond (winkelpui,
   souterrain met eigen deur) en zolder sterk.
4. **Tuitgevel** is te groot en kaal: geen afdekking op de schuine kanten, geen zandstenen details; leest als een driehoek.
5. **Klauwstukken** zijn gladde vormen, geen gebeeldhouwde krullen.
6. **Lijstgevels** hebben een kale dakvlakte zonder dakkapel of schoorsteen; in `gevels.png` (recht van voren) valt dat op.
7. **Water** is een gladde spiegel met lange strepen; echte grachten zijn troebeler met kleinere rimpels.
8. **LOD 2** tekent altijd een kruis in het raam, ook als het echte raam 6×6 roeden heeft; van 70 m net zichtbaar.
9. Geen schoorstenen, geen dakgoten of regenpijpen.

### Volgende keer anders

- Een "begane grond"-module (winkelpui, souterrain, dubbele stoep met hek) en een zolder-module (dakkapel, schoorsteen).
- Straatmeubilair en bomen als eigen assetgenerators, met dezelfde LOD-aanpak.

### Handwerk

Geen. Alles via scripts.

### Ronde 2 (gevraagd door Rafi op 26-11-2026)

Rafi: "de gevels zijn niet realistisch genoeg, gebruik wat je hebt geleerd en wat jij zei dat nep oogt". Ronde 1 bewaard in
`renders/niveau5_v1/` (code in commit cf1540f).

**Wat we deden** (per punt van de nep-lijst van ronde 1):

- **Te nieuw en te netjes** → de verouderingslaag van niveau 3 op elk pand (regenstrepen, vuil in de neggen en de spatzone,
  afgesleten verf op kozijnranden; les 9: slijtage waar het in het echt gebeurt), plus een laag op de muur zelf:
  vervangen/opnieuw gevoegde blokken (iets lichter of roder), grote zachte kleurverschillen en een door de zon gebleekte bovenkant.
  Gevelankers (smeedijzer) op elke balklaag. Ramen staan per stuk ±12 mm scheef/verschoven (met de hand gemetseld), en elk
  pand is behalve voorover ook 0,1° opzij gezakt.
- **Te regelmatig, elke verdieping gelijk** → winkelpuien op de begane grond (glaspui met stijlen, bovenlichten, borstwering
  en een naambord; minstens twee per straat, zoals op de foto's), schoorstenen met potten op 80% van de panden,
  dakkapellen op 65% van de lijstgevels, en een vijfde geveltop: de **klokgevel**.
- **Tuitgevel te groot en kaal** → alleen nog op smalle panden (4,6–5,8 m), steiler (64°), natuurstenen afdekking langs de
  schuine kanten en een zandstenen topstuk met bol. Ook hals- en klokgevels kregen afdekkingen.
- **Lege straat** → iepen langs de gracht om de 8–11 m (stam, gesplitste takken, bladkaarten: een getekende tak met ±70
  bladeren als textuur, `tools/facade/make_leaves.py`, honderden kaarten per boom zoals in games), Amsterdammertjes langs de
  stoeprand, fietsen ertegenaan (28-inch, spatborden, bagagedrager, spaken), lantaarnpalen, en aan de overkant van de gracht
  een rij LOD2-panden. De gracht is nu 25 m breed (Herengracht), niet 55 m.
- **Water** → troebel groenbruin, korte rimpels (5–20 cm) in plaats van lange strepen, water 0,9 m onder de kade; de
  straatcamera staat nu op een brug (4,6 m), zoals de meeste grachtfoto's.
- Nieuwe camera `kade`: over de kade langs de panden (vergelijk met de foto van de Binnenkant).

**Beelden:** `v1_v2_straat.png`, `v1_v2_detail.png` (voor/na), `kade.png`, `kade_naast_foto.png`, en alle bladen opnieuw.

**Wat werkte:** de bomen veranderen het meest: door hun schaduwen op de gevels en de bladeren voor de panden leest `straat`
meteen als een gracht in plaats van een maquette. Klein bekeken lijken `kade` en `detail` op foto's. De oudere, gevlekte
gevels met ankers en scheve ramen ogen gebruikt in plaats van nieuw. Afdekkingen maken de tuitgevel af.

**Wat nog nep oogt (eerlijk):**

1. **De woonboot** is gebouwd maar weggelaten: vanaf de overkant las hij als een betonnen doos. Geen boten, auto's of mensen.
2. **Bomen** zijn van dichtbij te regelmatig (alle takken even dik en recht, geen kleine twijgjes) en de bladkaarten zijn alle
   dezelfde tak; van een afstand prima.
3. **Water** dicht bij de kade weerspiegelt vooral de bakstenen kademuur (natuurkundig juist, maar egaal bruin); nog geen
   golfjes tegen de muur, drijfvuil of schuim.
4. **Gevels** hebben nog geen lijsten boven de ramen, geen cordonbanden, geen jaartalstenen of gevelstenen; alle strekken zijn gelijk.
5. **Winkelpuien** zijn leeg (geen uitstalling, geen opschrift).
6. **Fietsen** hebben geen ketting, kettingkast of slot; van dichtbij simpel.
7. **LOD 2 aan de overkant** is vlak (getekende ramen) en dat zie je vanaf de kade net; in de verte van `kade` houdt de overkant op en loopt het water door tot de horizon.

### Volgende keer anders

- Bomen met een echte L-systeem-groei en meerdere bladkaarten; een woonboot met romp in de vorm van een schip.
- Gevelversieringen (lijsten, cordonbanden, gevelstenen) als aparte module.

### Ronde 3 (gevraagd door Rafi op 26-11-2026)

Rafi: "de gevels zijn te perfect nog en te glad, alles: de ramen en muren en stenen; de bomen ook". Ronde 2 bewaard in
`renders/niveau5_v2/` (code in commit 94af1d7).

**Wat we deden:**

- **Stenen met echt reliëf.** De gevelmuren krijgen nu echte verplaatsing (geen bump meer): adaptieve onderverdeling op
  ±1,5 pixel (Cycles verdeelt alleen wat de camera ziet, dus dichtbij fijn en veraf grof). De voegen liggen 6 mm terug, op
  de scan zelf, en hier en daar is een steen door vorst afgebrokkeld (4 mm dieper, lichter, ruw).
  Valkuil: een boolean-gat in een muur wordt een n-hoek met een "brug" naar het gat; adaptieve onderverdeling maakte daar
  weer één vlak van en de ramen verdwenen. Eerst trianguleren lost het op (les 30).
- **Elke steen een eigen tint**: het verschil tussen de stenen in de scan zelf ×2,2 versterkt (donkere stenen donkerder,
  lichte lichter), voegen donker van vuil. Zo ontstaat het bonte van een oude gevel zonder dat kleuren over de voegen lopen.
- **Ramen**: oud getrokken glas is nooit vlak: elke ruit heeft zijn eigen flauwe golven (Object Info random), zodat een rij
  ramen de straat niet als één spiegel weerkaatst; vuilere ruiten; verf op de kozijnen meer afgesleten, en het "wit" is per pand
  anders vergeeld of vergrijsd.
- **Bomen** opnieuw gekweekt: wortelvoet en licht gebogen stam, 3–5 gesteltakken die vijf keer vertakken (pijpmodel: takken
  delen de doorsnede van hun ouder), splitsingen ook vóór het eind van een tak, buitenste takken hangen door hun gewicht;
  bladkaarten langs de laatste twee takordes (niet alleen aan de uiteinden) en vier verschillende, gebogen bladkaarten
  willekeurig gekozen. Per boom ±217 takken en ±26.000 bladkaarten.
- Nieuwe camera `raam`: een raam op de begane grond van dichtbij in strijklicht, om reliëf en glas te beoordelen.

**Beelden:** `raam.png`, `v2_v3_straat.png`, `v2_v3_detail.png`, `v2_v3_kade.png`, en alle bladen opnieuw.

**Wat werkte:** dichtbij (`raam`) heeft de muur nu echte diepte: in het strijklicht werpen de stenen schaduw in de voegen,
afgebrokkelde stenen en vuile voegen maken het onregelmatig. De bomen hebben een volle, onregelmatige kruin met licht erdoor.

**Wat nog nep oogt (eerlijk):**

1. **Rendertijd en geheugen**: de echte verplaatsing kost veel (rechte gevelfoto 70 s, dichtbij 155 s; de eerste run zag
   ±22 GB werkgeheugen). Voor Unreal (niveau 6) moet dit een gebakken normal/height map of Nanite-geometrie worden.
2. **Stenen**: de scan is nog steeds herkenbaar dezelfde stenen; geen enkele steen steekt uit of staat scheef.
3. **Glas**: de golving is nu subtiel; de stoflaag op de ruit is een egale waas, geen vlekken of opgedroogde regendruppels.
4. **Bomen** van heel dichtbij: de schors is één bump-patroon, geen mos of littekens; bladkaarten zijn vlak (gebogen, maar dun).
5. **Spiegelingen** in de ruiten laten de LOD2-panden aan de overkant zien, met hun getekende ramen: zichtbaar in `raam`.
6. Punten van ronde 2 die blijven: geen boten, de overkant houdt op in de verte van `kade`, geen gevelstenen of lijsten.

### Ronde 4 (gevraagd door Rafi op 27-11-2026)

Rafi: ronde 3 is veel beter, maar eerst niveau 5 goed: "hoe lossen we de rendertijd voor het reliëf op?", de bomen moeten
een betere schors hebben dan één patroon, en het water is nog niet echt. Ronde 3 bewaard in `renders/niveau5_v3/` (commit 904187d).

**Wat we deden:**

- **Rendertijd: reliëf alleen waar het zichtbaar is.** Vóór elke render kijkt `relief_lod()` per gevel hoe ver die van de
  camera is. Binnen 18 m: echte verplaatsing (adaptieve onderverdeling, nu 2 px); daarbuiten alleen bump, want een voeg van
  6 mm is op die afstand kleiner dan een pixel en ziet er met bump hetzelfde uit. Gemeten (1920×1080, 256 samples):

  | Beeld | ronde 3 | ronde 4 |
  |---|---|---|
  | `raam` (dichtbij) | 153 s | 48 s |
  | `detail` | 73 s | 42 s |
  | `kade` | 89 s | 47 s |
  | `straat` (vanaf de brug) | 44 s | 36 s |
  | `gevels` (recht van voren) | 70 s | 48 s |

  Valkuil: een camera die net is gemaakt heeft nog geen bijgewerkte `matrix_world` (les 28 opnieuw); de eerste meting koos
  daardoor de gevels bij de oorsprong in plaats van die bij de camera.
  **Voor Unreal (niveau 6)**: daar doet Nanite dit vanzelf. De baksteen gaat als Nanite-mesh met *displacement/tessellation*
  (een hoogtekaart die Nanite per pixel onderverdeelt, alleen dichtbij), of de muur krijgt een gebakken normal map plus
  "pixel depth offset" voor veraf. De afstandsregel uit deze ronde is dezelfde gedachte.
- **Schors uit echte scans** in plaats van één procedureel patroon: `bark_willow_02` (gegroefde schors, lijkt op iep) en in
  plekken `jolcham_oak_bark_01` (schors met mos en korstmos), meer laag aan de stam en aan de schaduwkant, met reliëf uit de
  hoogtekaart en per boom een iets andere tint. Box-projectie in objectruimte, dus geen UV's nodig op de takken.
- **Water**: de Ocean-modifier van Blender (golven uit een windspectrum, dezelfde wiskunde als zee-simulaties) op grachtschaal:
  bries van 2 m/s, golfjes van ±4 cm, tegels van 25 m. Donker water met de echte brekingsindex (1,33), helder spiegelend,
  dus je ziet de gevels gebroken in het water in plaats van een bruine vlek; een donkergroene algenrand op beide kademuren.

**Beelden:** `v3_v4_straat.png`, `v3_v4_kade.png`, `v3_v4_detail.png`, `v3_v4_raam.png`, en alle bladen opnieuw.

**Wat werkte:** het water leest nu als grachtwater (gebroken weerspiegeling van gevels en bomen); de stammen hebben echte
schors met mos onderaan; de close-up is drie keer sneller zonder zichtbaar verschil in de muur.

**Wat nog nep oogt (eerlijk):**

1. **Stammen in de zon** zijn wat licht; iepenschors is donkerder dan de wilgenscan.
2. **Water**: geen drijvend blad of vuil, geen schuim tegen de kademuur; de golfjes zijn overal even groot (geen windvlagen).
3. **De grens van 18 m** is een harde knip: een gevel net binnen en net buiten krijgt verschillend reliëf. Op deze beelden
   zie je dat niet; in een bewegende camera zou je het kunnen zien (Unreal/Nanite lost dit geleidelijk op).
4. Punten van ronde 3 blijven: dezelfde baksteenscan op elk pand, geen boten, spiegelingen tonen de LOD2-overkant.

---

## Niveau 6 – Eén straat: de Reguliersgracht (Blender én Unreal Engine 5.8)

### Draaien

```powershell
.\render_niveau6.bat
```

Dat doet: open data ophalen (`tools/street/fetch_street.py`) → omzetten naar een lokale scène in meters
(`prepare_street.py`) → de straat bouwen en renderen in Blender (`build_real_street.py`, `render_real.py`) → exporteren
voor Unreal (`export_ue.py`) → Unreal-project, assets en level per script (`tools/unreal/`), screenshots en fps → vergelijkingsbladen
(`tools/street/compare.py`). Duur: Blender-bouw ±25 min, renders ±10 min, export ±45 min, Unreal ±10 min.

### Wat we deden

- **Straat**: de Reguliersgracht tussen Herengracht en Keizersgracht, met de rest tot de Prinsengracht voor het zicht door de gracht.
- **Open data** (licenties in `ATTRIBUTION.md`):
  - *3DBAG* (CC BY 4.0): 1089 gebouwen met echte vorm en dakhoogte (LoD 2.2), plus bouwlagen, nok- en goothoogte;
  - *OpenStreetMap* (ODbL): straten, water, bruggen, bomen (180), lantaarns, paaltjes.
  - Zelftest: de gebouwen van 3DBAG en OSM moeten op elkaar liggen. De eerste keer lagen ze 87 m uit elkaar: elke
    pagina van de 3DBAG-API heeft een eigen coördinaat-transform (les 34). Nu 4 cm (mediaan over 1052 gebouwen).
- **Gevels**: elke gevelrand van 3DBAG die naar een straat of het water kijkt, krijgt een gegenereerde gevel van
  niveau 5, op de echte breedte, goothoogte en dakhoogte (de geveltop past zich aan het dak aan). Brede panden worden 2–3
  huizen. Aan de Reguliersgracht LOD 0 (86 gevels), daaromheen LOD 2 (117); verder weg tekent het muurmateriaal ramen op de 3DBAG-muren.
- **Kades en water**: het land uit OSM is naar beneden doorgetrokken tot onder het water: dat zijn de kademuren.
  Waterpeil NAP −0,40 m (Amsterdams stadspeil), de straat ligt op NAP +0,69: water 1,1 m onder de kade.
- **Bruggen**: elke OSM-brug wordt een bakstenen boogbrug met bolle rijbaan, zandstenen boogrand, gietijzeren hek met spijlen.
- **Bomen, lantaarns, fietsen**: OSM heeft op dit stuk géén bomen, terwijl de foto's ze wel tonen. Daarom zijn er langs de
  kades bomen om de ±9,5 m **toegevoegd** (met gaten en jonge bomen ertussen), plus lantaarns en fietsen tegen de bomen.
  Dat is bewust "verzonnen", niet uit de data.
- **Drijvende blaadjes** (Rafi's wens): 450 gevallen iepenbladeren (vier kleuren, 7–11 cm), door de wind langs de kademuren verzameld.
- **Unreal Engine 5.8** (alles per script, geen handwerk):
  - project met Lumen, Nanite, virtual shadow maps, hardware raytracing (`tools/unreal/make_project.py`);
  - export uit Blender per huis en per 3DBAG-blok van 60 m, 6 boom-prototypes met hun bladkaarten (265 bomen als instances);
  - materialen: dezelfde CC0-scans als in Blender, als master-materialen + ±650 materiaal-instances met de knopwaarden van niveau 2;
  - licht: fysieke zon (75.000 lux) met sky atmosphere, sky light en hoogtemist; belichting handmatig zoals een camera
    (f/8, 1/160 s, ISO 100);
  - water: donker, glad, met rimpels uit een zelfgemaakte normal map (pure wiskunde, geen externe afbeelding).
- **Prestaties in Unreal** (RTX 4060 Ti, 1920×1080, editor-venster): ±120 fps op alle vier camera's (1%-laagste 89–116 fps),
  ±1,07 miljoen driehoeken aan bomen plus ±0,6 miljoen aan gebouwen, allemaal Nanite. 120 fps is waarschijnlijk de limiet van
  scherm/editor, dus het echte plafond ligt hoger. "Vloeiend in de engine" is gehaald.

### Beelden (`media/niveau6/`)

| Bestand | Wat |
|---|---|
| `blender_unreal_echt_<camera>.png` | per standpunt: Blender (offline) – Unreal (realtime) – foto van de echte gracht |
| `<camera>_naast_foto.png`, `klein_bekeken.png` | Blender-render naast de CC0-foto's van Fons Heijnsbroek (januari 2022) |
| `unreal_fps.json` | gemeten fps per camera |

### Wat werkte

- De straat **klopt**: gebouwen, kades, bruggen en water liggen op de echte plek met de echte hoogtes; de rij gevels heeft
  het ritme van de echte gracht, en de bruggen staan waar ze horen.
- De hele pijplijn draait van open data tot Unreal zonder handwerk, en Unreal haalt ±120 fps met Lumen en Nanite.
- Unreal ziet er al bijna hetzelfde uit als Blender: dezelfde scans, dezelfde maten, fysiek licht in beide.

### Wat nog nep oogt (eerlijk)

1. **Herkenbaarheid**: de foto's zijn van januari: kale bomen, grijze lucht, auto's langs het water, mensen. Onze versie is
   een zonnige zomerdag met volle bomen en zonder auto's of mensen. Dezelfde plek, maar een ander moment: klein bekeken lijkt
   het daardoor minder op de foto dan het zou kunnen.
2. **Bruggen**: van dichtbij te glad en te dun; de echte bruggen hebben zware zandstenen randen, pijlers en een gietijzeren hek
   met krullen. In Unreal is het hek wit in plaats van donkergroen (het materiaal kwam niet goed over).
3. **Gevels**: alle panden gebruiken dezelfde baksteenscan; echte grachtpanden verschillen veel meer (gepleisterd, geschilderd,
   19e-eeuws, winkels). De 3DBAG-muren zonder eigen gevel tonen een getekend raampatroon.
4. **Bomen** staan nu bijna overal; bij de echte gracht staan ze op vaste plekken die we niet uit de data hebben.
5. **Unreal**: het water spiegelt goed maar is in de verte groenig-egaal; nog geen nat glanzende kade, geen schaduw van
   zachte wolken; lantaarns zijn simpel.
6. **Fietsen** zijn er maar 50 en staan los tegen bomen; in het echt staan ze in rijen tegen elke brugleuning.

### Volgende keer anders

- Een "winter"- en "bewolkt"-variant (kale bomen, grijze lucht) om echt naast de foto's te kunnen leggen.
- Bruggen als eigen generator (pijlers, zandstenen banden, krullenhek), en auto's/mensen als placeholders.
- Bomen alleen waar de gemeente ze heeft: Amsterdam heeft een open bomenkaart (licentie nog te controleren).

### Handwerk

Geen. Alles via scripts, ook in Unreal (`tools/unreal/`, plus `unreal/RealismLab/Content/Python/init_unreal.py` voor de
taak die een venster nodig heeft).

### Ronde 2 (gevraagd door Rafi op 27-11-2026)

Rafi: "de straat nog niet goed genoeg; water te perfect, huizen en straat ook nog te perfect" (plus mijn eigen lijst: bruggen,
seizoen van de foto's, auto's).

**Wat we deden:**

- **Water** (`roughen_water`, `debris`): windvlagen van 10–20 m maken matte stukken naast spiegelgladde, een stof- en
  stuifmeelfilm maakt het water dof in vlekken, de kleur wisselt tussen groenbruin en grijsbruin; drijfvuil: 120 takjes,
  een paar plastic flesjes en schuim-/kroosvlekken (naast de 450 blaadjes).
- **Huizen**: een tweede baksteenscan (`brick_wall_10`, donkere handvormsteen; gemeten 86 mm per laag → ×0,72 = waalformaat),
  willekeurig per pand; elk pand een eigen leeftijd (0,35–0,9), vuil en slijtage, dus ook meer of minder regenstrepen.
- **Straat** (`roughen_street`): verzakte en bolle klinkers (lage bump over meters), donkere natte/olievlekken, kauwgomvlekjes.
- **Bruggen**: zwaardere zandstenen boogrand (dieper en verder naar voren); het hek is nu donkergroen, ook in Unreal.
- **Winter** (`render_real.py --winter`): dezelfde scène op een grijze januaridag zoals de foto's: bewolkte CC0-hemel
  (Poly Haven, de lookdev-HDRI), geen zon, kale bomen, natte straat. Pas zo vergelijk je eerlijk met de foto's.

**Beelden:** `zomer_winter_echt_<camera>.png`, `klein_bekeken_winter.png`.

**Wat werkte:** de wintervariant lijkt klein bekeken veel meer op de foto's: kale bomen, grijze lucht en donker spiegelend
water zijn het beeld van de Reguliersgracht. Het water is niet meer één gladde spiegel en de gevels verschillen per pand.

**Wat nog nep oogt (eerlijk):**

1. **De bruggen** blijven het zwakste punt en juist het herkenningspunt: te dun, de boog te plat. De echte zijn massief, met
   een halfronde boog, pijlers en een zwaar sierhek. Een eigen brug-generator is nodig.
2. **Geen auto's en mensen**; op de foto's staan auto's langs het water en fietsers op straat.
3. **Gevels in de verte** (LOD 2 en de 3DBAG-muren) zijn nog steeds vlak met getekende ramen.
4. **Unreal** heeft de nieuwe huizen en de hekkleur, maar nog het oude, gladde water: de windvlagen, film en het drijfvuil
   zitten alleen in Blender.
5. De kale bomen zijn de zomerbomen zonder bladeren: te weinig fijne twijgen.

Unreal na ronde 2: ±120 fps op alle camera's (1%-laagste 111–114 fps), 2,8 miljoen driehoeken in Nanite. Het schuim was in Unreal
een witte rechthoek (het ruismasker gaat niet mee): nu als water weergegeven.

### Ronde 3 (gevraagd door Rafi op 27-11-2026)

Rafi: "alles is te perfect, het lijkt een nieuwe straat; te glad; waar zijn de blaadjes? straat en bomen: te perfecte
textures. De modellen zijn goed, de textures niet. Water troebeler, drijfvuil en vlekken."

Eerst gemeten waar het zit: render en foto uitvergroot naast elkaar (kade). Straat egaal en schoon, kademuur oranje en
schoon (de echte: kalkuitslag, zwarte getijdenrand), schors veel te licht, geen blad op straat.

**Wat we deden:**

- **Straat**: andere scan, `floor_klinkers_01` (oude Nederlandse klinkers met mos en zand in de voegen, gemeten 52 mm per
  laag = klinker op zijn kant), getint naar Amsterdams grijsrood; meer vuil en slijtage, plus de vlekken en verzakking van ronde 2.
- **Kademuur**: de rommelige muurlaag van niveau 4 (kalkuitslag, lekstrepen, uitgesmeerde voegen) plus een zwartgroene
  getijdenrand 20–50 cm boven het water.
- **Gevels**: elk pand ouder (leeftijd 0,6–1,0 in plaats van 0,35–0,9), meer vuil (0,5–0,9) en afgesleten kozijnverf.
- **Bomen**: schors 45% donkerder (de wilgenscan was te licht) en groene algen aan de voet en de weerkant.
- **Blaadjes**: lagen in ronde 2 ónder de golfkammen (±2 cm) en waren daardoor onzichtbaar (les 42). Nu 9000 drijvende
  bladeren (9–15 cm), langs de wanden opgehoopt maar ook verspreid, en 15.300 op straat rond de bomen.
- **Water**: troebel bruingroen (meer licht komt terug uit het slib) met grotere doffe vlekken.
- Nieuwe camera `detail`: naar beneden op de kaderand, water en bladeren.

**Beelden:** `v2_v3_winter_kade.png`, `v2_v3_winter_brug.png` (voor/na), `klein_bekeken_winter.png`, `zomer_winter_echt_<camera>.png`.

**Wat nog nep oogt (eerlijk):**

1. **Bruggen**: nog steeds te dun en plat (zie ronde 2) - het grootste verschil met de foto's.
2. **Gevels in de verte** zijn vlak met getekende ramen; geen auto's, mensen, verkeersborden, fietsen in rijen.
3. **Klinkers** zijn nu misschien wat te geel-bruin; de echte zijn grauwer.
4. **Unreal** krijgt de nieuwe textures en bladeren, maar de schaduwlaag-trucs (kalk, getijdenrand, algen op schors) zitten
   alleen in Blender (les 41).

Unreal na ronde 3: ±120 fps op alle vijf camera's (1%-laagste 96–116 fps), 2,9 miljoen driehoeken.

### Ronde 4 (gevraagd door Rafi op 27-11-2026)

Rafi: brug als eigen generator (de brug en de railing zijn te perfect en glad), stoeptrapjes te perfect, blaadjes beter en
realistischer, en sommige fietsen staan in bomen.

**Wat we deden:**

- **Brug-generator** (`tools/street/bridge.py`): bakstenen lijf met één elliptische boog die onder water doorloopt (zoals op
  de foto's: je ziet alleen het bovenste deel), zandstenen wigstenen van ±32 cm (elk iets anders van breedte) met een grotere
  sluitsteen, zandstenen band langs de rijbaan, kämpferstenen en hoekstenen, een bolle rijbaan (0,9 m) van oude klinkers.
  Alles verweerd: donkere handvormsteen met kalk en lekstrepen, vuile zandsteen, algen.
- **Gietijzeren hek**: palen met bollen om de ±2 m (een paar mm uit het lood), platte bovenregel, onderregel, spijlen om de 12 cm;
  donkergroen geverfd metaal uit de bibliotheek met afbladderende verf, roest en vuil in plaats van een gladde kleur.
- **Stoeptrappen**: hardsteen (een steenscan donker blauwgrijs, randen afgesleten, vuil in de hoeken), elke trede iets scheef,
  verzakt en verschoven, afgeschuurde randen. Ook dorpels en plinten gebruiken die hardsteen.
- **Bladeren**: acht soorten (iep met getande rand en nerven, plataan met vijf lobben), van groen via geel naar bruin, met
  vlekkerige kleur, een droge rand, rotte en teervlekken, insectengaatjes en gescheurde randen; als 4×3-raster opgekruld (droge
  bladeren op straat meer dan natte op het water), zodat ze licht vangen en schaduw werpen.
- **Fietsen**: stonden in bomen omdat ze de bomen van vóór de verschuiving gebruikten. Nu: 55 cm van de echte stam, frame
  langs de stam, en een controle dat geen enkel punt van de fiets in een boom, paal of andere fiets staat (108 fietsen).

**Beelden:** `v3_v4_winter_brugzicht.png`, `v3_v4_winter_keizersgracht.png`, `v3_v4_winter_detail.png` en alle bladen opnieuw.

**Wat nog nep oogt (eerlijk):**

1. **De boog is nog te laag**: de straat ligt in onze data maar 1,1 m boven het water, daardoor blijft de brug plat; de echte
   bruggen liggen hoger en de boog is ronder. Het brugdek moet hoger dan de kade kunnen (aanloop).
2. **De zandsteen** is te donker en egaal; echte zandsteen is lichter met zwarte korsten.
3. **Fietsen** zijn simpel (geen ketting, geen slot), en staan nog niet in rijen tegen de brugleuningen.
4. **Unreal** krijgt de nieuwe geometrie; de veroudering op de brug (kalk, algen) zit alleen in Blender.

Unreal na ronde 4: ±120 fps op alle vijf camera's (1%-laagste 112–115 fps), 3,5 miljoen driehoeken.

**Goedgekeurd door Rafi op 27-11-2026 na ronde 4.** Open voor later: brugdek hoger dan de kade (aanloop), lichtere zandsteen, fietsen in rijen.

---

## Niveau 7 – De hele wijk: Grachtengordel-Oost (Blender → Unreal Engine 5.8), versie 1

Plan: `docs/niveau7_plan.md`. Logboek met begin- en eindtijd van elke activiteit: `docs/niveau7_logboek.md`
(automatisch bijgehouden met `tools/lablog.py`).

### Draaien
1. `python tools/street/fetch_street.py --name grachtengordel_oost` en `python tools/street/prepare_street.py --name grachtengordel_oost`
   (3DBAG + OSM, 85 tegels van 100 m).
2. `python tools/district/build_all.py --jobs 4` (elke tegel in Blender bouwen en als FBX exporteren; ±2 uur).
   Controle van één tegel: `build_tile.py --tile=KEY --save` en `check_tile.py` (Eevee-renders).
3. Unreal stap 1 (headless): `UnrealEditor-Cmd.exe RealismLab.uproject -run=pythonscript -script=tools/unreal/build_district.py`
   (materialen, 85 Nanite-tegels; ±25 min).
4. Unreal stap 2: `district` in `Saved/lab_task.txt`, dan `UnrealEditor.exe RealismLab.uproject` (World Partition-map
   `/Game/Maps/Wijk`, bomen, water, licht, PlayerStart, camera's, fps + screenshots). Editor vooraan houden.

### Wat we deden
- Wijk tussen Vijzelstraat en Amstel, Herengracht en Prinsengracht: 1843 3DBAG-panden, 2007 gegenereerde gevels,
  890 bomen, 394 fietsen, 54 miljoen driehoeken in 85 tegels.
- Rafi's screenshots van niveau 6 in Unreal (27-11) leverden zeven fouten op, eerst in de gedeelde code opgelost
  (lessen 47-51): gevels volgen het echte dakprofiel met een kort dak achter elke topgevel; gevels op straatniveau en
  de onderste trede de grond in; brugdek loopt af naar de straat; bomen ≥ 1,6 m van de waterkant; geen straatblaadjes
  boven water; blaadjes glad en met 1024 px-texturen; schors in Unreal wereld-geprojecteerd (`M_Bark`).
- Unreal-import versneld van ±8 min naar ±20 s per tegel (alle materiaalslots in één keer, identieke materialen
  delen een instance: 2067 in plaats van 6905).

### Wat nog nep oogt / nog niet af (eerlijk)
- Fps: ±24 in de eerste geldige meting (met een tweede editor open); doel 60. Bomen zijn 890 losse actors
  (moeten instances worden) en er is nog geen HLOD voor verre tegels.
- Screenshots en fps-meting van versie 1 nog niet compleet (editor draaide achter een ander venster: 8 fps).
- Water is één vlak per 100 m onder de hele wijk; de Amstel en brede grachten zijn even vlak als de smalle.

---

## Niveau 8 – Mensen: realistische personages en animatie (Unreal Engine 5.8, MetaHuman)

Gevraagd door Rafi op 27-11-2026: eerst realistische mensen, dan animaties, zodat ze later de wijk kunnen bevolken.

### Draaien
- `python tools/people/make_project.py` – apart project `unreal/MensenLab` (los van RealismLab, zodat de wijk niet geraakt wordt).
- `python tools/people/run_ue.py make_people` – MetaHumans maken (preset als start, lengte, cloudrig, textures, bouwen).
  Eenmalig nodig: launcher-optie "MetaHuman Creator Core Data" en één keer inloggen met het Epic-account in MetaHuman Creator.
- `UnrealEditor-Cmd.exe unreal/MensenLab/MensenLab.uproject -run=pythonscript -script=tools/people/retarget.py` – loop/jog van
  de UE5-mannequin naar elke MetaHuman (IK Retargeting, alles automatisch gemapt).
- `python tools/people/run_ue.py film` – testscène via Sequencer + Movie Render Queue naar `renders/niveau8/film/`; filmpje met ffmpeg
  (ronde 1 gebruikte viewport-screenshots via een inmiddels verwijderd `stage.py`, zie les 55 en 58).

### Wat we deden
- Twee MetaHumans uit de 28 presets van MetaHuman Creator: Pieter (preset Dominic, 183 cm = gemiddelde Nederlandse man) en Anne
  (preset Grace, 169 cm = gemiddelde Nederlandse vrouw), met volledige gezichtsrig en scherpe huidtextures uit de cloud.
- Animatie: stilstaan met de MetaHuman-mocap-idle (al op het MetaHuman-skelet), lopen en joggen omgezet van de UE5-mannequin.
- Testscène: lage novemberzon 80 klux, camera ISO 100 1/500 f/8 (EV 15), asfalt-albedo 0,08, portretten op 85 mm.

### Beelden (`media/niveau8/`)
`m8_pieter_heel.png`, `m8_pieter_portret.png`, `m8_anne_portret.png`, `m8_lopen.mp4` (3,5 s, 30 fps).

### Wat werkte
- Gezichten, huid (poriën, rimpels, ouderdomsvlekken) en haarstrengen zien er op de portretten echt uit.
- Alles via scripts, behalve de eenmalige login en het aanvinken van de Core Data in de launcher.

### Wat nog nep oogt / nog niet af (eerlijk)
- Kleding: MetaHuman levert maar één kledingset (wit shirt en boxer). Echte straatkleding moet van Fab komen (licentie per item checken).
- Anne verliest in de loopbeelden haar haar zodra haar actor beweegt (editorwereld); stilstaand is het goed. Waarschijnlijk
  op te lossen door via Sequencer/Movie Render Queue te renderen in plaats van frame voor frame in de editor.
- De loopanimatie is stevig doorstappen (2,54 m/s) en mannequin-achtig; voor een wandelend publiek zijn echte mocap-loops
  nodig (Game Animation Sample van Epic, motion matching).
- Het shirt sluit bij Pieter niet aan in de nek (kraag staat open).

### Ronde 2 (gevraagd door Rafi op 28-11-2026: kleding, Anne fixen, animatie verbeteren)
- Renderen via Sequencer + Movie Render Queue (`python tools/people/run_ue.py film`): de loopanimatie speelt nu echt af,
  Anne houdt haar haar en hoofd, de shirtkraag sluit. Beelden `m8r2_*` in `media/niveau8/`.
- Loopanimatie: echte mocap uit Epic's Game Animation Sample (`install_gasp.py`, `retarget.py`): `M_Relaxed_Walk_Loop_F`,
  gemeten 1,44 m/s (echte wandelsnelheid; ronde 1 was 2,54 m/s).
- Kleding uit Fab (`install_outfits.py` pakt de .mhpkg uit, `make_people.py` kiest de outfit met `set_single_slot_selection`):
  Pieter Techwear Outfit, Anne Survivor Outfit, met schoenen/laarzen. Het witte standaardshirt prikte eerst door de nieuwe
  kleding heen omdat een extra selectie de oude liet staan.
- Nog open: Pieters techwear is fel geel/wit; voor heist-kleding donker maken (kleurparameters van de outfit).

### Handwerk
- Rafi vinkte "MetaHuman Creator Core Data" aan in de launcher en logde één keer in (cloudrig voor Pieter via de knop).


### Versie 2 (gevraagd door Rafi op 28-11-2026, na de analyse in `docs/niveau7_analyse.md`)
1. **Alles compleet**: voorgevel = elke muur die uitkijkt op de open ruimte die met straat of water verbonden is
   (1916 -> 3221 voorgevels); gevels ook smal (vanaf 2,4 m, 1 raam), 1 laag (aanbouw met borstwering) en tot 10 lagen.
   Gevelstukken 2007 -> 4371, kale straatmuur 3,2 km -> 0,76 km (alleen tuinmuurtjes en kiosken < 2,8 m).
   Muren altijd tot 0,4 m onder de straat (het zwarte gat).
2. **Sneller**: tegel samenvoegen 99 s -> 3 s; alle 85 tegels 2 u -> 50 min met twee keer zoveel gevels.
   Unreal-stappen via `tools/unreal/run_ue.py` (bewaker: stopt bij Python-fout, crash, Nanite-waarschuwing of tijdslimiet);
   keuring per tegel in `build_tile.py` (kale muur in meters, lege materialen, boom in water).
3. **Fps**: max 60 materialen per tegel (Nanite werkt weer), bomen Nanite, Lumen in software (hardware-raytracing hield
   1,4 GB geometrie vast), HLOD 'Instancing' voor verre cellen (144), streaming via World Partition.
   Editor-fps met alle 1296 actors geladen: 82-107 (1%-laagste 76-99), versie 1: ±24.
4. Beelden: `media/niveau7/ue_*_v2.jpg`, `media/niveau7/v2_overzicht.jpg`, `media/niveau7/unreal_fps_v2.json`.

Na Rafi's Play-test (28-11): streaming liet de helft als grove HLOD-vervangers zien; nu is alles altijd geladen
(`tools/unreal/wijk_nostream.py`), gecontroleerd met een Play-screenshot (`media/niveau7/play_voor_na.jpg`).

Nog niet gelukt: fps meten in een losse game (`tools/unreal/measure_game.py`): het -game-proces start maar schrijft
geen log of CSV. Nog nep: verre daken zien er vlak en licht uit; tuinmuurtjes < 2,8 m blijven kaal.

### Ronde 3 (gevraagd door Rafi op 28-11-2026: nieuwe animaties zoals zwaaien en dansjes, custom kleding)
- Animaties: het gratis MC Sample Pack (MoCap Central, door Rafi aan het Game Animation Sample-project toegevoegd; zwaaien,
  dansjes, emoties) en het Fab-dancepakket (11 FBX-dansen, `import_anims.py`), allemaal omgezet naar Pieter en Anne
  (`retarget.py`, 48 animaties per persoon). "Take the L" is niet nagemaakt (Fortnite-emote); de plagerige dans is de
  handen-in-de-zij-dans uit het MC-pakket.
- Kledingsets (`make_people.py`, SETS): **heist** = techwear helemaal zwart, **missie** = Tactical Soldier Outfit + helm,
  **undercover** = de MetaOutfits Casual-outfit als navy werkshirt + donkergrijze broek (eerst een los T-shirt met verzonnen
  logo + losse jeans: het shirt prikte in de taille door de broek, in welke volgorde ook; één complete outfit botst niet).
  Elke set is een kopie van de al gerigde persoon (geen nieuwe cloudstappen), dus zes personages in ±15 minuten.
- Film `film3.py` (MRQ): lineup, elke set als paar, Pieter zwaait, Anne plaagt, Pieter danst. Beelden `m8r3_*` in `media/niveau8/`.
- Rafi (28-11): "voor nu goed genoeg", na de shirt-fix.
- Nog open: bij de dans loopt Pieter tegen Anne aan (de dans verplaatst zijn heupen, de personages staan 1,1 m uit elkaar);
  de zwarte techwear glanst als leer; een echte conciërge-outfit (Cleaner Uniform) is nog niet binnen.


### Ronde 4: leven in de wijk (gevraagd door Rafi op 28-11-2026: "niveau 8, het laatste niveau na de wijk")
Opdracht uit het oorspronkelijke plan: *mensen (MetaHuman), auto's met nepmerken, vogels en verkeer; klaar als de wijk
levend aanvoelt en niets je meteen uit de illusie haalt.* Niveau 9 slaan we over; hierna begint de echte game.
Plan: `docs/niveau8_plan.md`.

**Draaien** (alles in deze volgorde, de pc moet vrij zijn tijdens de Unreal-stappen):
- `python tools/people/run_ue.py "make_people Daan Bram ..."` – tien voorbijgangers (presets, Nederlandse lengtes), daarna
  `MetaHumans`, `Mensen`, `Outfits`, `MetaOutfits`, `Anim`, ... van `unreal/MensenLab/Content` naar `unreal/RealismLab/Content`.
- `python tools/life/paths.py` – looproutes: rondes om elk bouwblok, 0,9 m de straat in vanaf de stoeprand.
- `blender -b -P tools/life/heights.py` – hoogtekaart (0,5 m) van alles waar je op staat, uit de geëxporteerde tegels.
- `blender -b -P tools/life/prep_cars.py -- kever volvo_s90`, `python tools/life/make_plate.py` – auto's: logo's en
  interieur weg, verzonnen geel kenteken, 6 materialen, 150 duizend driehoeken.
- `blender -b -P tools/life/prep_birds.py`, `blender -b -P tools/life/make_boat.py` – vogels op echte maat, eigen sloep.
- `python tools/life/plan_life.py` – wie loopt waar, welke auto staat/rijdt waar, vogels, boten (`assets/life/<wijk>/life.json`).
- `python tools/unreal/run_ue.py n8_life ... --task life` – alles in `/Game/Maps/Wijk`, aangedreven door één Level Sequence
  (`/Game/Life/SEQ_Leven`) die in Play vanzelf speelt en herhaalt.
- `python tools/unreal/run_ue.py n8_pie ... --task life_pie --front` + `python tools/life/check_exposure.py` – de Play-test:
  fps per plek, kijkrichting van alles wat beweegt, geheugenrapport, tijden per thread, belichting.

**Wat er nu in de wijk is:** 120 lopers en 20 stilstaande mensen (18 verschillende MetaHumans, drukker rond de
Reguliersgracht waar je begint), ±1350 geparkeerde en 4 rijdende auto's (Kever en Volvo, 8 lakkleuren), 546 aangemeerde en
6 varende sloepen, duiven op straat, eenden en meerkoeten langs de kades, meeuwen boven het water.
Regels die de illusie bewaken (in `plan_life.py`): lopers op één ronde lopen even snel en dezelfde kant op (niemand loopt
door een ander), dezelfde persoon nooit twee keer binnen 60 m, auto's rijden over lussen zonder gedeelde straten en
een tijdsimulatie houdt ze 4 m uit elkaar, geparkeerde auto's vrij van bomen, palen en lopers.

**Beelden:** `media/niveau8/n8_leven_*.jpg` (Play-screenshots, 1920x1080), `n8_leven_overzicht.jpg`.

**Metingen (Play in de editor, RTX 4060 Ti):** 32-54 fps met alles, 89 zonder de mensen, 94-104 zonder leven.
Videogeheugen 6,6 GB (was 17 GB). Kijkrichting 78 van 80 bewegende mensen goed (de 2 andere staan net in een bocht).
Belichting: alle screenshots binnen de grenzen; door Rafi goedgekeurd.

**Wat nog nep oogt of nog niet af is (eerlijk):**
- Nog geen fietsers: er is geen fietsanimatie (gratis niets goeds gevonden).
- Onder de 60 fps: de mensen kosten ±12 ms animatie per beeld. Voor de game is een crowd-systeem (Mass) met lichtere
  personages op afstand nodig in plaats van 140 volle MetaHumans.
- Alleen twee automodellen, dus herhaling in lange rijen; het busje heeft nog een Mercedes-ster in de textuur.
- Mensen lopen alleen rondjes langs de stoeprand; geen groepjes die praten, niemand steekt over of gaat een deur in.
- Vogels: Rafi vindt ze minder echt dan de rest; materialen nog niet verbeterd.
- De vaste belichting gaf eerst een te donkere schaduwkant, toen overbelichting; nu automatisch (EV100 12,2-17, -1 stop).

**Handwerk:** Rafi downloadde de auto's (CGTrader, Royalty Free), vogels (Sketchfab, CC-BY) en fietsen (Fab).
- Na Rafi's Play-test (28-11, avond): **merken blijven** voorlopig (lokaal, niet gedeeld); erbij: Mercedes-busje (rijdt ook),
  VW-bus en Audi Q8 (alleen geparkeerd, wielen niet los). Ioniq (geen materialen) en S60 (losse rig-onderdelen) vallen af.
- **Scheve mensen op afstand:** iedereen liep met de animatie van Pieter of Anne, op een lichaam met andere botlengtes.
  Nu per lichaam omgezet (`LAB_PEOPLE=... retarget.py`, 40 animaties); loopsnelheid per persoon uit de root motion
  (1,44-1,78 m/s), met een controle dat die menselijk is.
- **Boten:** Rafi's roeiboten (`tools/life/prep_boats.py`, 5 modellen) in plaats van de eigen sloep; elk model drijft op
  zijn eigen laagste punt (diepgang 0,23-0,30 m). Geen varende boten meer: een roeiboot zonder roeier.
- Fietsers: niet nodig (Rafi). Play nu 34-60 fps, kijkrichting 79 van 80 goed.
- **Deuren** (Rafi: "nep, allemaal dezelfde deur in een andere kleur"): `front_door` in `tools/facade/gevel.py` kiest nu per
  huis vier of zes panelen met echt reliëf (lijstwerk 2,3 cm, afgeschuind veld), glas boven met roeden, of een dubbele
  deur; bovenlicht glad, met roeden of een waaier; koperen of zwarte knop, koperen brievenbus en belplaat. Getest op
  tegel -1_0 (`tools/life/check_doors.py`, `media/niveau8/n8_deuren_nieuw.jpg`). **Gaat pas in de wijk bij de volgende
  herbouw** (Rafi: nu niet de hele wijk herbouwen).
- **Boten**: de textures van de downloads kwamen niet mee (wit). Nu geverfd/gelakt hout per onderdeel op basis van de
  materiaalnamen (iroko, zwart essen, antiekwit, leer) en een rompkleur per boot. `Boat.fbx` eruit: de textures komen uit
  de game Black Desert (niet te gebruiken, ook niet lokaal).

## Game M0 – Fundament (gestart 28-11-2026, plan: "The Long Way Out – gameplan")
Doelen: (1) /Game/Maps/Wijk stabiel 60 fps op 1440p met DLSS Quality (RTX 4060 Ti 8 GB, VRAM is het risico);
(2) herbouw met de nieuwe deuren en getextureerde boten; (3) projectstructuur + besturing (first/third-person wissel,
gear zonder inventaris).

**Stand 29-11, 00:45:**
- Herbouw: `python tools/district/build_all.py --jobs 4` – 85/85 tegels met de nieuwe `front_door`, 66 min
  (`renders/m0_build.log`). Oude export bewaard in `unreal/export/grachtengordel_oost_v2_backup`.
- Unreal stap 1 opnieuw: `python tools/unreal/run_ue.py m0_tiles ... --cmd tools/unreal/build_district.py` – 85 tegels
  geïmporteerd, 0 lege materiaalslots, 46 min (de deuren maken de Nanite-bouw zwaarder). Stap 2 (`district`) bewust
  NIET gedraaid: die leegt de map en zou het leven en de 'altijd geladen'-fix weghalen; de map-actors wijzen naar
  dezelfde asset-paden en krijgen zo de nieuwe tegels.
- Boten: de geverfde boten (`MI_Boat_*` in `build_life.py`) stonden al sinds 28-11 21:43 in de wijk.
- Play-controle na de herbouw: `run_ue.py m0_pie ... --task life_pie --front` + `check_exposure.py` (`renders/m0_pie.log`).

**Morgen verder:**
1. Play-controle nakijken (deuren zichtbaar in Play, boten getextureerd, fps/VRAM als nulmeting).
2. Performance: verre mensen lichter (Mass Crowd of eenvoudige LOD-personages, geen groom op afstand),
   animatie-kosten (±12 ms) omlaag; meten op 1440p + DLSS Quality.
3. Projectstructuur en besturing: first/third-person wissel, GTA-achtige gear zonder inventarisrooster.

**Play-controle 29-11 00:35** (`renders/m0_pie.log`, `Saved/life_fps.json`, collage `media/niveau8/m0_play_na_herbouw.jpg`):
106-120 fps gemiddeld, 1%-laagste 55-102, belichting 6/6 binnen de grenzen. **Verdacht:** kijkrichting controleerde
0 bewegende mensen (was 80) en er is vrijwel niemand in beeld, terwijl er 880 leven-actors zijn. De hoge fps komt dus
waarschijnlijk doordat de mensen niet lopen/niet in beeld zijn: morgen als eerste uitzoeken (speelt SEQ_Leven in Play?
raakte de herimport de looproutes/hoogtes?). Deuren in de collage nog niet goed te beoordelen: dichtbij-shot maken.

**Stand 29-11, ±18:15 (M0 bijna af):**
- Oorzaken en fixes: leven stond op World Partition-streaming (in Play niet geladen; nu altijd geladen, ook in
  `build_life.py`); Nanite-streamingpool te klein met alles geladen (grove auto's, kale bomen; nu 1 GB in
  `DefaultEngine.ini`); glas/water/schors misten de Nanite-vlag, waardoor huizen en bomen in de losse game zonder Nanite
  (grove noodversie) werden getekend (`tools/life/budget.py nanite_usage`, slaat nu echt op); noodversie (fallback) van
  alle tegels opnieuw met kleine fout (`tools/unreal/fix_fallback.py`, `build_level.fallback`).
- Fps: voorbijgangers nooit in de twee fijnste LOD's (`budget.py`, LODSync min_lod 2), tekenafstand leven, C++
  `UPasserbySubsystem` (gezicht volgt lichaam, haar alleen dichtbij). **Losse game 2560x1440 DLSS Quality: 76 fps
  gemiddeld, 1%-laagste 67** (`tools/unreal/measure_game.py`, startpunt). Play in de editor: 56-61 fps (editor kost tijd).
- Project is C++ (`unreal/RealismLab/Source`, bouwen: `Build.bat RealismLabEditor Win64 Development -Project=...`).
  DLSS-plugin in `Plugins/` (niet in git); Streamline frame generation gaf een GPU-crash bij opstarten en staat in
  `unreal/NvidiaUnused`.
- Speler `ALabCharacter` (game mode `ALabGameMode`): Pieter_Heist (MetaHuman) volgt een onzichtbare UE5-mannequin;
  V first/third-person, Q schouder, Shift sprint, C hurken (crouch-loops uit de Game Animation Sample via
  `tools/unreal/setup_crouch.py`), 1-3 gear pakken, X wegstoppen. Gear: `tools/props/gear.py` + `import_gear.py`
  (AR-15, pistool zonder textures in de download → mat zwart, zaklamp), riem uit /Game/Heist (wit geïmporteerd →
  zwart in code). Testen: `speel_wijk.bat`; screenshots uit de game: `sh tools/unreal/game_shots.sh naam -LabBoom=170`.
- Nog open: echte bewegingsanimaties (Game Animation Sample motion matching) in M1; LabTurn-parameter draait de
  camera niet betrouwbaar; benchmarkroute over meerdere plekken in de losse game.

## Game M1 – Samen lopen in de Wijk (29-11-2026)
- **Speler** = `/Game/Lab/Player/BP_LabPlayer` (kind van de Game Animation Sample `SandboxCharacter_CMC`: motion matching,
  sprint/wandel/hurk met overgangen, klimmen, replicatie) + C++ `ULabPlayerComponent` (Pieter_Heist als lichaam, gear,
  first-person op V, gear in de hand en gedragen voorwerp gerepliceerd). Maken: `tools/unreal/make_player.py`.
  Sample-content met `robocopy` uit `D:\GameAnimationSample` (Blueprints, Characters, Audio, Input, Widgets, Misc,
  Levels/LevelPrototyping), plugins + ini-secties (collision, ConsoleVariables, PoseSearch, DataDrivenConsoleVariables,
  GameplayTags, NetworkPrediction). Debugtoetsen weg: `tools/unreal/clean_input.py`.
- **Richtpose**: `ULabBodyAnimInstance` op Pieters Body (anim graph in C++: CopyPoseFromMesh van de mannequin + vanaf
  spine_01 de UE5-mannequin ADS-pose; `tools/unreal/setup_hold.py` maakt de skeletten compatibel).
- **Interactie** (E): buittas bij de start (ALabGameMode::StartPlay), oppakken op de rug / neerzetten, server beslist.
- **Online** (sinds 31-12 via Steam, zie hieronder bij Menu's); eigen startplek per speler. Test op één pc:
  `python tools/unreal/net_test.py 2` (server zonder beeld + 2 clients; 2 joins, zien elkaar). Vier spelers past niet
  op één pc (RAM/VRAM).
- **GPU-crash bij de start** (DXGI_ERROR_DEVICE_HUNG, page fault in Nanite VSM-culling): `r.Nanite.Streaming.ReservedResources=0`
  en `r.Nanite.PersistentThreadsCulling=0`; daarna 3/3 starts goed (eerder ±1 op 3 mis).
- Pistool: "9mm Pistol" (TORI106, Sketchfab, CC BY 4.0) via `tools/props/gear.py` + `import_gear.py`.
- Fps losse game 2560x1440 DLSS Q: 63 (game thread 15,8 ms; de sample-speler kost ±2 ms meer dan de oude).
- Screenshots uit de game: `sh tools/unreal/game_shots.sh naam [-LabGear=1] [-LabInteract=40]` (de eerste ±90 s na het
  laden hapert de game: shaders/motion-matching-database).
- Open: iedereen is Pieter; wapen niet in een echte grip (M2); voorbijgangers niet gesynchroniseerd tussen spelers.

**M1 testronde 1 (Rafi kijkt mee met de testruns, 29-11 avond):**
- Gefixt: crash in ULabBodyAnimInstance (IK-retargetnode in C++ crashte → CopyPose + Pieters eigen botlengtes), tweede hoofd
  bij rennen (tick-volgorde), camera na first-person achter Pieter (first-person via een camera-actor; het lichaam draait
  mee met het zicht), pistool omgedraaid (`gear.py upright`), outfit-handen verborgen (Pieters vingers grijpen),
  GPU-crash: `r.Shadow.Virtual.Enable=0` (bleef page faults geven in VSM-culling).
- Open M1: knikje in het middel bij draaien, terugverspringen tijdens lopen, voorbijganger met uitgerekte kleding,
  busje/verre auto's grof.
- Naar M2 (Rafi akkoord): richten alleen met rechtermuis + richtkruis, echte grip/richtanimaties (Rafi's
  `assets/fab/Modern_Gun_Shooting_Mocap_Pack-*`, en "60 Finger Poses" in zijn Fab-library), botsen met rijdende auto's,
  aangereden/neergeschoten worden met physics (ragdoll).
- Testargumenten van ULabPlayerComponent: -LabGear=N -LabFirst -LabLook=90 -LabRun -LabInteract=S -LabShot=S
  -LabShotFile=pad -LabDebugHands -LabOutfitHands; screenshots: `sh tools/unreal/game_shots.sh naam ...`.

**29-11 ±00:15, stand voor morgen:**
- Gefixt vanavond: voorbijgangers verspringen niet meer (de GASP-plugin MovieSceneAnimMixer liet de loopanimaties het
  lichaam tot 7 m verplaatsen; uitgezet in RealismLab.uproject; gemeten met -LabTrackWalker: < 8 cm), busje glad
  gearceerd (`prep_cars.smooth`: shade by angle + weighted normals; subdivisie gaf strepen), kleding van voorbijgangers
  in hun LODSync (`budget.py`), GPU-crash (VSM uit).
- NIET opgelost: camera na first-person staat bij grote draaiingen (120°) nog naast Pieter. Het lichaam draait in
  first-person niet mee: SetActorRotation wordt door de sample overschreven, en of `SetSampleFlag("WantsToStrafe")`
  het veld in CharacterInputState echt vindt is nog niet gecontroleerd (eerst loggen). Test: `LABSHOT=135 sh
  tools/unreal/game_shots.sh cam120 -LabFirst -LabLook=120` (draait na 100 s, terug na 115 s).
- Ook open: knikje in het middel bij draaien (vermoedelijk de root-offset van de sample bij turn-in-place).

## Game M2 – Vuurgevechten (30-11-2026, plan: Claude Doc "M2 – Vuurgevechten")

Wat erin zit (alles in C++ in `unreal/RealismLab/Source/RealismLab`):
- **Richten** (rechtermuis, alleen met iets in de hand): `ULabBodyAnimInstance` heeft drie lagen vanaf spine_01: lage
  houding (bevroren loopframe met geweer, lokaal), richtpose (mesh space, anders wees het geweer 45° naar links) en een
  actielaag (schot, herladen, wegschrikken). Bij richten in third person een eigen schoudercamera (`PlaceShoulderCam`,
  de sample-camera hield Pieters hoofd voor het richtkruis) en strafe (hij kijkt waar je mikt). Richtkruis in `ALabHUD`.
- **Schieten** (`ULabCombatComponent`, op BP_LabPlayer via `tools/unreal/add_combat.py`): linkermuis (geweer automatisch,
  pistool per klik), R herladen, munitie rechtsonder. De server traceert elk schot (van het zicht, dan van de loop naar
  dat punt; op objecttype: het visibility-kanaal ging door capsules heen), schade geweer 35 / pistool 25, hoofd x3.
  Schutter ziet flits/geluid/terugslag meteen. Geluiden + kogelgat + mondingsvuur zelf gemaakt: `tools/props/combat_fx.py`
  → `tools/unreal/import_combat_fx.py` (/Game/Lab/Fx). Animaties (UE5-mannequin, geretarget): `tools/unreal/retarget_actions.py`.
- **Geraakt / neer / oppeppen**: rode rand, wegschrikken; bij 0 leven ragdoll (de verborgen mannequin gaat slap, Pieter
  kopieert hem). Teamgenoot drukt E bij hem: na 4 s weer op met 30 leven.
- **Vijanden** (`ALabEnemyController`, `-LabEnemies=N`, max 15): BP_LabPlayer met een ander MetaHuman-lichaam
  (Bram/Daan/Henk/Sem/Youssef), zoeken de dichtstbijzijnde zichtbare speler (45 m), salvo's van 3-5, spreiding groeit met
  afstand en krimpt als ze je langer zien; lopen naar waar ze je het laatst zagen.
- **Aangereden worden** (`ULabTrafficSubsystem`): rijdende auto's (sequence) raken mensen op de server; vanaf 12 km/u
  omver als ragdoll met de vaart van de auto, langzamer opzij geduwd.
- **Dekking** (Q): tegen een muur of achter iets lagers (< 150 cm, auto) gehurkt; richten = opstaan; stopt aan het eind
  van de dekking; weglopen = los.
- **Menu's**: pauzemenu op Esc (`ULabMenuWidget`; de wereld staat alleen stil zolang er niemand anders in speelt).
- **Startscherm** (31-12, `LabStart.h`): het spel start in de lege map `/Engine/Maps/Entry` met `ALabStartMode`; de stad laadt pas bij
  verder spelen, spel laden, nieuw spel of meedoen. Eén laadscherm (`SLabLoading`) voor de MoviePlayer en daarna over de wereld heen.
  Plaatjes zijn losse bestanden in `Content/Splash`: `start_1..6.png`, `laden_<plek>.png`, `personages/<naam>.png` (900 x 1200).
  Testen: -LabPage=load|join|choose, -LabContinue.
- **Bewaren** (`LabSave.h`): per wereld één bestand `Saved/SaveGames/World_<id>.sav` op je eigen pc: personage, geld, spullen, uiterlijk,
  tijd van de dag. Ook voor werelden van vrienden. De oude voortgang uit GameUserSettings.ini wordt één keer World 1.
  Testruns (-LabNoMenu, -LabShot) schrijven niets weg; met -LabSave wel.
- **Vrienden** (`LabOnline.h`): een wereld die je speelt is een Steam-lobby voor alleen je vrienden. App-id 480 is Valve's testnummer; voor een
  uitgave is een eigen nummer nodig. Zonder Steam of met `-nosteam` het gewone netwerk: `net_test.py` verbindt zo via 127.0.0.1.

Testargumenten erbij: -LabAim -LabFire=S [-LabPitch=-20] [-LabReload] -LabEnemies=N -LabReviveAfter=S -LabCarTest=S
-LabCover=S -LabMenu -LabPauseMenu -LabNoMenu -LabBigHoles. Fps: `python tools/unreal/measure_game.py --args "-LabNoMenu
-LabEnemies=10 -LabGear=1"`; online: `NET_SERVER_ARGS=... NET_CLIENT_ARGS=... python tools/unreal/net_test.py 4`.

Metingen: 10 vijanden 55,5 fps (1 % laag 46) bij 1440p DLSS Q; game thread 17,9 ms (animatie 5 ms, end-of-frame 4,9 ms,
leven-sequence 2,6 ms), GPU 13 ms. Zonder vijanden 63.
Fps-analyse 30-11 middag: zonder vijanden 62 fps (game thread 16,0 ms: animatie 4,5, end-of-frame 4,4, leven-sequence 2,5 ms), 10 vijanden kosten ±2,3 ms. Botsing van de verborgen mannequin staat nu uit tot de ragdoll (fysica 1,25 → 0,3 ms). Mensen tot 70 m tekenen en body-postprocess uit hielpen niet meetbaar. De echte winst zit in de wijk zelf (voorbijgangers via de Level Sequence, 585 skeletal-mesh-ticks).
Open: fps met veel vijanden, first-person vizier niet precies in het midden, kogelgaten op
kinderkopjes klein, vijanden gebruiken geen dekking, iedereen die meedoet is Pieter, gracht = ragdoll zakt naar de bodem.

**30-11 middag/avond (na Rafi's test):**
- Bovenlijf verdween bij schieten: schiet/treffer-clips zijn additief → nu via ApplyAdditive.
- Naam: The Long Way Out (DefaultGame.ini ProjectName/ProjectDisplayedTitle, startmenu).
- First person zoals fps-shooters: eigen armen (kopie van Pieters Body + mouwen, hoofd/benen verborgen) en het wapen
  hangen aan de camera (FirstCam); handen met two-bone IK in component space op grip-punten uit de mesh-bounds; het hele
  lichaam is voor de eigen camera verborgen (SetHiddenInGame + schaduw). Neer = third person. Pistool zit onder het
  richtkruis; geweer: Rafi's holografisch vizier (assets/fab/holographicpacked.fbx, vervangt de ACOG in gear.py, glas als
  cut-out) waar je bij richten echt doorheen kijkt (dot-punt in gear.py-uitvoer → PlaceViewModel).
- Vijanden zoeken dekking: obstakels binnen 15 m (botsvorm, niet de getekende bounds: boomkroon), plek erachter gezien
  vanaf de speler, zelfde straatniveau (boten/gracht uit), vrij, en echt gedekt (objecttype-trace zoals kogels). Test
  met -LabGod (spelers gaan niet neer). Werkt bij bomen; auto's staan in de test-straat te ver weg.
- Museumdeuren (stad-thread) in main; E: helpen → deur/codepaneel → oppakken.
- Open: handen staan nog laag in beeld (linkerhand onder het geweer buiten beeld), vizier kiezen + silencer + Rafi's
  pistol-9mm-custom (volgende mijlpaal), vijanden lopen een speler na de gracht in, fps voorbijgangers.
- NOOIT `taskkill //IM UnrealEditor.exe`: de stad-thread draait een eigen editor; Unreal-vensters afspreken via de coordinator.

**30-11 avond (Rafi speelt zelf):**
- Rusthouding first person (low ready), heupvuur brengt het wapen even naar voren, terugslag op het view-model, herladen =
  wapen kantelt (handen blijven erop), linkerhand onder de handguard (vast punt 9,0,3.5 cm in het geweer).
- Camera: na het verplaatsen van FirstCam `PlayerCameraManager->UpdateCamera(0)`, anders loopt het wapen een beeld voor
  op het kruis bij draaien. First->third laat de kijkrichting staan.
- Wapenonderdelen: `tools/props/attachments.py` (kaal geweer + sight_holo/sight_acog/suppressor in het frame van het
  geweer; gear.py heeft holo_sight weer, HOLO_ON_RIFLE=False). Keuze in het pauzemenu (Uitrusting), GameUserSettings
  [LabLoadout], gerepliceerd (FLabLoadout). Kijker = HUD-kijkerbeeld, holo/ijzer = echt 3D.
- Geluiden: Fab "Free Weapon Sound Effects" (SoundLab1, Standard License) in Content/FreeWeaponSFX (niet in git; uit
  D:\GameAnimationSample gekopieerd). Geen gedempte opnames: demper = zachter + hogere toon.
- Opnieuw beginnen (Enter als je neer ligt / pauzemenu), laadscherm (MoviePlayer, Lowland Games) + HUD-dekking tot
  streaming rustig is, voorbijgangers raken via UPasserbySubsystem::RayHitPerson (hun body heeft geen collision) en
  dan ragdoll, zaklamp met spotlight (linkermuis), boten deinen (ULabWaterSubsystem), HUD-magazijnstreepjes.
- Open: echte gracht-water/zwemmen, Rafi's pistol-9mm-custom (pak is een losse onderdelenset), instellingenmenu (later,
  eerst bedenken), fps voorbijgangers, misvormde voorbijganger (vermoedelijk streaming/LOD bij de start).

**1-12 (Rafi test, fixes):** opnieuw beginnen na aanrijding (animatie opnieuw gestart, `InitAnim`), kijkhoek third person
±40° en het wapen volgt die maar tot 30°, geparkeerde auto's 1348 → 555 met echte lengte en gaten en alleen waar de wijk
gebouwd is, rijdende auto's op een eigen klok door de sequence (`ULabTrafficSubsystem`): ze remmen en stoppen voor
mensen en spelers, kogelgaten blijven aan bewegende auto's hangen. Minimap + kaart op M (ontwerp B "tactisch").

**26-12 (Rafi's speeltest, 16 punten):**
- Grove auto's en huizen met driehoekige gaten waren geen slechte modellen maar een te kleine Nanite-pool: in de stad is
  750-820 MB zichtbaar en de pool was 512 MB (`stat NaniteStreaming`: 146 %, kwaliteit 0,30). Nu 1024, en de texturepool
  1400 in plaats van 2000 zodat het samen in 8 GB past.
- De veerarm van de auto begon op straathoogte (het nulpunt van de carrosserie): bij een stoeprand of brug begint de botstest
  dan in de grond en staat de camera onder de auto. Een veerarm begint boven het dak.
- De wereldkaart tekent alleen wegen die echt gebouwd zijn (`road_net.built_roads()`), niet het stadsplan: dat gaf bruggen
  die niet bestaan. Straatnamen staan op het langste rechte stuk.
- Geen import draaien terwijl een `-game` uit dezelfde projectmap loopt: bestanden zijn dan op slot (fout 32).
- "Rennen, makkelijk te zien" komt alleen als een bewaker je opmerkt of binnen 90 m van het gesloten museum.

**Later (Rafi 1-12, niet deze fase, wel in de game):**
- Elke auto stelen, geparkeerd en rijdend; in een rijdende auto zit een npc-bestuurder die je eruit haalt.
- Autoglas breekt echt (physics/Chaos-fractuur) bij inslaan of schieten.
- Deuken in auto's bij botsingen (vertex-offset/morph of Chaos-vervorming).
- Instellingenmenu (eerst samen bedenken).
