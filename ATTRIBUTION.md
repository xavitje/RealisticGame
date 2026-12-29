# Bronvermelding

Elke externe bron in dit project staat hier, per asset één regel. Geen echte merken of logo's, nergens.

## Licentieregels per bron

| Bron | Licentie | Wat we per asset vastleggen | Regel |
|---|---|---|---|
| Eigen werk (scripts in `tools/`) | Eigendom van Lowland Games | Welk script het maakt | – |
| Poly Haven | CC0 | Naam, URL `https://polyhaven.com/a/<id>`, auteur(s) | Vrij te gebruiken; naamsvermelding is niet verplicht, maar we doen het wel. |
| ambientCG | CC0 | Naam, URL, ID | Zoals Poly Haven. |
| Fab / Quixel Megascans | Fab Standard License | Assetnaam, Fab-ID/URL, licentie | Alleen gebruiken onder de Fab Standard License; licentie per asset noteren. |
| BlenderKit | Verschilt per asset (Royalty Free of CC0) | Assetnaam, URL/ID, exacte licentie, auteur | Alleen assets waarvan de licentie gebruik in een **commercieel uitgebrachte game** toestaat. **Twijfel? Niet gebruiken en het Rafi vragen.** |
| Substance 3D (Adobe) assets | Onder de Adobe-licentievoorwaarden van Rafi | Assetnaam, bron (Substance 3D Assets), ID/URL | Per asset vastleggen; alleen binnen de voorwaarden van Rafi's licentie. |
| OpenStreetMap | ODbL 1.0 | Straten, water, bruggen, bomen, gebouwen (per gebied in `assets/street/<naam>/meta.json`) | Naamsvermelding verplicht: "© OpenStreetMap contributors". Afgeleide databases onder ODbL; gerenderde beelden en de game zijn een "produced work" en mogen. |
| 3DBAG (3DGI / TU Delft) | CC BY 4.0 | Gebouwvormen en hoogtes per gebied | Naamsvermelding verplicht: "© 3DBAG by 3DGI and the 3D geoinformation group, TU Delft". |
| Niet toegestaan | – | – | Google Maps/Street View, willekeurige internetfoto's, assets zonder duidelijke licentie, echte merken/logo's. |

## Gebruikte bronnen

| Wat | Waar vandaan | Auteur | Licentie |
|---|---|---|---|
| HDRI "Kloofendal 48d Partly Cloudy (Pure Sky)" – `assets/hdri/kloofendal_48d_partly_cloudy_puresky_2k.exr` | https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky | Greg Zaal, Jarod Guest | CC0 |
| HDRI "Kloofendal Overcast (Pure Sky)" – `assets/hdri/kloofendal_overcast_puresky_2k.exr` | https://polyhaven.com/a/kloofendal_overcast_puresky | Greg Zaal | CC0 |
| Referentiewaarden kleurenkaart (24 sRGB-waarden, D65) – alleen numerieke data, geen logo of merknaam | Gepubliceerde ColorChecker Classic-gemiddelden van BabelColor (D. Pascale, "RGB coordinates of the Macbeth ColorChecker") / X-Rite, zoals vermeld op https://en.wikipedia.org/wiki/ColorChecker | – | Feitelijke meetwaarden (geen auteursrechtelijk werk) |
| Kalibratiebestanden `assets/hdri/*.calib.json` | Gemeten door `build_lookdev_scene.py` | Lowland Games | Eigen werk |
| Lookdev-testscène: grond, raster, grijze bal, chroombal, standaards, kleurenkaart-geometrie, meetlat, camera's | Procedureel gemaakt door Lowland Games (`tools/lookdev/build_lookdev_scene.py`) | Lowland Games | Eigen werk |
| Textuur "Rough Wood" (diffuse, roughness, normal GL, AO, displacement, 2k en 4k) – `assets/textures/rough_wood/` | https://polyhaven.com/a/rough_wood | Rob Tuytel | CC0 |
| Referentiefoto "Wooden crates for supermarkets" – `refs/Wooden_crates_for_supermarkets.jpg` (verkleind naar 2400 px) | https://commons.wikimedia.org/wiki/File:Wooden_crates_for_supermarkets.jpg | Fumikas Sagisavas (Wikimedia Commons) | CC0 |
| Houten krat niveau 1 (`assets/props/crate_old.blend`, `crate_plain.blend`): planken, palen, spijkers, materiaalopbouw | Procedureel gemaakt door Lowland Games (`tools/props/build_crate.py`) | Lowland Games | Eigen werk (textuur CC0) |
| Textuur "Red Brick" (diffuse, roughness, normal GL, AO, displacement, 4k; 1.40 m) – `assets/textures/red_brick/` | https://polyhaven.com/a/red_brick | Rob Tuytel | CC0 |
| Textuur "White Stucco 02" (4k; 1.80 m) – `assets/textures/white_stucco_02/` | https://polyhaven.com/a/white_stucco_02 | Dimitrios Savva | CC0 |
| Textuur "Concrete Pavement" (4k; 1.80 m) – `assets/textures/concrete_pavement/` | https://polyhaven.com/a/concrete_pavement | Charlotte Baglioni | CC0 |
| Textuur "Brick Pavement 04" (4k; 2.00 m) – `assets/textures/brick_pavement_04/` | https://polyhaven.com/a/brick_pavement_04 | Charlotte Baglioni | CC0 |
| Textuur "Asphalt 02" (4k; 3.00 m) – `assets/textures/asphalt_02/` | https://polyhaven.com/a/asphalt_02 | Rob Tuytel | CC0 |
| Textuur "Asphalt 04" (4k; 4.04 m) – `assets/textures/asphalt_04/` | https://polyhaven.com/a/asphalt_04 | Jenelle van Heerden, Sergej Majboroda | CC0 |
| Textuur "Concrete Floor 02" (4k; 2.00 m) – `assets/textures/concrete_floor_02/` | https://polyhaven.com/a/concrete_floor_02 | Rob Tuytel | CC0 |
| Textuur "Weathered Planks" (4k; 2.00 m) – `assets/textures/weathered_planks/` | https://polyhaven.com/a/weathered_planks | Dario Barresi, Dimitrios Savva | CC0 |
| Textuur "Rust Coarse 01" (4k; 2.20 m) – `assets/textures/rust_coarse_01/` | https://polyhaven.com/a/rust_coarse_01 | Dimitrios Savva, Rico Cilliers | CC0 |
| Textuur "Clay Roof Tiles 02" (4k; 2.50 m) – `assets/textures/clay_roof_tiles_02/` | https://polyhaven.com/a/clay_roof_tiles_02 | Amal Kumar | CC0 |
| Textuur "Concrete Pavement 02" (4k; 1.80 m, tegels 30 × 30) – `assets/textures/concrete_pavement_02/` | https://polyhaven.com/a/concrete_pavement_02 | Charlotte Baglioni | CC0 |
| Textuur "Roof 09" (4k en 8k; metadata 4.00 m, gebruikt × 0.68) – `assets/textures/roof_09/` | https://polyhaven.com/a/roof_09 | Rob Tuytel | CC0 |
| Textuur "Metal Plate 02" (4k; 2.00 m) – `assets/textures/metal_plate_02/` | https://polyhaven.com/a/metal_plate_02 | Rob Tuytel | CC0 |
| Referentiefoto baksteen – `refs/Surfaces_brick_wall_with_mortar_closeup_view.jpg` | https://commons.wikimedia.org/wiki/File:Surfaces_brick_wall_with_mortar_closeup_view.JPG | Tomwsulcer | CC0 |
| Referentiefoto klinkers – `refs/Een_soortenrijke_vorm_van_het_Bryo-Saginetum_tussen_klinkers.jpg` | https://commons.wikimedia.org/wiki/File:Een_soortenrijke_vorm_van_het_Bryo-Saginetum_tussen_klinkers.jpg | Cultureel Gelderland | CC0 |
| Referentiefoto stoeptegels – `refs/Sidewalk_of_Shariati_ave_2._-_Nishapur.jpg` | https://commons.wikimedia.org/wiki/File:Sidewalk_of_Shariati_ave_2._-_Nishapur.jpg | Sonia Sevilla | CC0 |
| Referentiefoto asfalt – `refs/Asphalt_texture_on_Bulevardul_Bucureștii_Noi_in_Bucharest.jpg` | https://commons.wikimedia.org/wiki/File:Asphalt_texture_on_Bulevardul_Bucure%C8%99tii_Noi_in_Bucharest.jpg | Neoclassicism Enthusiast | CC0 |
| Referentiefoto beton – `refs/Concrete_wall_-_Arlington,_MA_-_01.jpg` | https://commons.wikimedia.org/wiki/File:Concrete_wall_-_Arlington,_MA_-_01.jpg | Daderot | CC0 |
| Referentiefoto dakpannen – `refs/Roof_tiles_with_lichen-2.jpg` | https://commons.wikimedia.org/wiki/File:Roof_tiles_with_lichen-2.jpg | Øyvind Holmstad | CC0 |
| Referentiefoto roestig metaal – `refs/Rusty_steel_plate.jpg` | https://commons.wikimedia.org/wiki/File:Rusty_steel_plate.jpg | Fumikas Sagisavas | CC0 |
| Referentiefoto kaal hout – `refs/Weatherworn_planks_on_top_of_wooden_table.jpg` | https://commons.wikimedia.org/wiki/File:Weatherworn_planks_on_top_of_wooden_table.jpg | W.carter | CC0 |
| Referentiefoto geverfd hout + glas – `refs/Reflection_in_a_window_with_hand-blown_glass_1.jpg` | https://commons.wikimedia.org/wiki/File:Reflection_in_a_window_with_hand-blown_glass_1.jpg | W.carter | CC0 |
| Materiaalbibliotheek niveau 2 (`assets/materials/matlib.blend`): node-opbouw, knoppen, weer-laag, verf/roest/glas | Procedureel gemaakt door Lowland Games (`tools/materials/matlib.py`) | Lowland Games | Eigen werk (texturen CC0) |
| Referentiefoto verweerd hout met roestige spijkers – `refs/20171016Nagel1.jpg` | https://commons.wikimedia.org/wiki/File:20171016Nagel1.jpg | AnRo0002 | CC0 |
| Referentiefoto algen/mos aan de voet van een bakstenen muur – `refs/A_moss_covered_bricks_on_basement.jpg` | https://commons.wikimedia.org/wiki/File:A_moss_covered_bricks_on_basement.jpg | VladimirWorkspace | CC0 |
| Referentiefoto nieuw asfalt – `refs/Asfalt_1.jpg` | https://commons.wikimedia.org/wiki/File:Asfalt_1.JPG | Øyvind Holmstad | CC0 |
| Referentiefoto mos in een scheur in de weg – `refs/Bryo-Saginetum_in_een_scheur_van_een_weg.jpg` | https://commons.wikimedia.org/wiki/File:Bryo-Saginetum_in_een_scheur_van_een_weg.jpg | Lendskaip | CC0 |
| Verouderingssysteem niveau 3 (`tools/aging/`): node group `AGE_Weathering`, roest-, etiket- en scheurdecals, verouderde kratten `assets/props/crate_<staat>.blend` | Procedureel gemaakt door Lowland Games | Lowland Games | Eigen werk |
| Etiket `assets/decals/label_lowland.png`: **nepmerk** "Lowland Fruit" (naam van de studio zelf), nep-streepjescode (willekeurige streepjes, geen geldige EAN) | Getekend door `tools/aging/make_decals.py` | Lowland Games | Eigen werk |
| Lettertype op het etiket: Aileron Regular (ingebouwd in Pillow, `ImageFont.load_default`) | https://dotcolon.net/fonts/aileron | Sora Sagano (dotcolon) | CC0 |
| Scheurmaskers `assets/decals/crack_<n>.png` (random walk met vertakkingen) | Getekend door `tools/aging/make_decals.py` | Lowland Games | Eigen werk |
| HDRI "Pump House" (2k en 4k) – `assets/hdri/pump_house_*.exr`, alleen als referentie van een echte kleine ruimte (`tools/room/render_ref.py`) | https://polyhaven.com/a/pump_house | Greg Zaal | CC0 |
| Tuinschuur niveau 4 (`assets/scenes/schuur.blend`): muren, dak, raam, deur, werkbank, planken, verfblikken (zonder etiket), potten, emmer, gieter, slang, gereedschap, dozen, zakken, vloervlekken, lamp, licht en gradering | Procedureel gemaakt door Lowland Games (`tools/room/build_shed.py`, `render_shed.py`) | Lowland Games | Eigen werk |
| Fysieke lucht (Sky Texture, multiple scattering) en zwartelichaamkleur van de lamp | Ingebouwd in Blender / eigen formule (Planck + CIE 1931-benadering) | Lowland Games | Eigen werk |
| Etiketten `assets/decals/verf_<n>.png` (**nepmerk** "Lowland Verf") en `potgrond.png` (**nepmerk** "Lowland Tuin"); lettertype Aileron (CC0, zie boven) | Getekend door `tools/room/make_labels.py` | Lowland Games | Eigen werk |
| Referentiefoto grachtenpanden – `refs/Amsterdam_Canal_Houses_(Unsplash).jpg` | https://commons.wikimedia.org/wiki/File:Amsterdam_Canal_Houses_(Unsplash).jpg | zie `refs/Amsterdam_Canal_Houses_(Unsplash).json` | CC0 |
| Referentiefoto Herengracht 234 – `refs/Herengracht_234.jpg` | https://commons.wikimedia.org/wiki/File:Herengracht_234.JPG | zie `refs/Herengracht_234.json` | CC0 |
| Referentiefoto Binnenkant – `refs/Sunlight_and_shadows_on_the_old_brick_house_facades_at_the_street_Binnenkant*.jpg` | Wikimedia Commons (titel in `tools/facade/compare.py`) | Fons Heijnsbroek | CC0 |
| Gevelgenerator niveau 5 (`tools/facade/gevel.py`, `build_street.py`): panden, geveltoppen, ramen, deuren, LOD's, kade en gracht | Procedureel gemaakt door Lowland Games | Lowland Games | Eigen werk |
| Bladkaart `assets/decals/leaves_elm.png` en straatmeubilair (iepen, Amsterdammertjes, fietsen, lantaarnpalen) | Getekend/gebouwd door `tools/facade/make_leaves.py` en `street_props.py` | Lowland Games | Eigen werk |
| Textuur "Bark Willow 02" (2k; 2.15 m) – `assets/textures/bark_willow_02/` | https://polyhaven.com/a/bark_willow_02 | Charlotte Baglioni | CC0 |
| Textuur "Jolcham Oak Bark 01" (2k; 1.0 x 2.0 m) – `assets/textures/jolcham_oak_bark_01/` | https://polyhaven.com/a/jolcham_oak_bark_01 | Charlotte Baglioni | CC0 |
| Gebouwen Reguliersgracht – `assets/street/reguliersgracht/3dbag.json` (1089 panden) | https://3dbag.nl (api.3dbag.nl) | © 3DBAG by 3DGI and the 3D geoinformation group, TU Delft | CC BY 4.0 |
| Straten, water, bruggen, bomen Reguliersgracht – `assets/street/reguliersgracht/osm.json` | https://www.openstreetmap.org (Overpass API) | © OpenStreetMap contributors | ODbL 1.0 |
| Referentiefoto's Reguliersgracht (3) – `refs/*Reguliersgracht*Fons*.jpg` | Wikimedia Commons (titels in `tools/street/compare.py`) | Fons Heijnsbroek | CC0 |
| Referentiefoto "Herfstopname Reguliersgracht" – `refs/Herfstopname_Reguliersgracht,_Bestanddeelnr_917-0527.jpg` | Wikimedia Commons (Nationaal Archief) | zie `refs/*.json` | CC0 |
| Straat niveau 6 (`tools/street/`), Unreal-project en -scripts (`unreal/RealismLab`, `tools/unreal/`), gevallen bladeren `assets/decals/leaf_fallen_<n>.png`, rimpel-normal map | Procedureel gemaakt door Lowland Games | Lowland Games | Eigen werk (op basis van bovenstaande open data) |
| Textuur "Brick Wall 10" (4k; 1.90 m, gebruikt ×0,72) – `assets/textures/brick_wall_10/` | https://polyhaven.com/a/brick_wall_10 | Dimitrios Savva | CC0 |
| Textuur "Floor Klinkers 01" (4k; 1.20 m) – `assets/textures/floor_klinkers_01/` | https://polyhaven.com/a/floor_klinkers_01 | Rob Tuytel | CC0 |
| Niveau 8: MetaHumans Pieter, Anne en 10 voorbijgangers (Daan, Bram, Henk, Youssef, Sem, Sanne, Lotte, Fatima, Ineke, Mila) uit MetaHuman Creator-presets | MetaHuman Creator (Unreal Engine 5.8) | Epic Games | MetaHuman-licentie (gebruik in Unreal Engine-projecten) |
| Niveau 8: kleding (Techwear, Survivor, Tactical Soldier, MetaOutfits Casual, T-shirt, jeans, sneakers) en animaties (MC Sample Pack, dance-pakket, Game Animation Sample) – `assets/fab/` | Fab.com (listings in `assets/fab/<map>`) | per listing | Fab Standard License |
| Niveau 8: auto's Volkswagen Kever (`Beetle1.fbx`) en Volvo S90 – merklogo's verwijderd, verzonnen kenteken (`tools/life/prep_cars.py`) | CGTrader (gedownload door Rafi, 28-11-2026) | auteur per CGTrader-listing | CGTrader Royalty Free |
| Niveau 8: duif "Pigeon" | https://sketchfab.com/3d-models/ddd5ef4a94eb4159937a9de25c45697c | kenchoo | CC BY 4.0 |
| Game M1: pistool "9mm Pistol" | https://sketchfab.com/3d-models/9mm-pistol-43bc09f5aace4346a8a2b6e1580fc03f | TORI106 | CC BY 4.0 |
| Game M2 (1-12): pistool "Custom Pistol 9mm" (pakket met onderdelen, vervangt TORI106) | Fab, door Rafi gedownload (`assets/fab/pistol-9mm-custom`) | zie Fab-pagina | Fab Standard License |
| Niveau 8: wilde eend "Mallard Duck (Male)" | https://sketchfab.com/3d-models/16c14682b3414f34b26bf4d558d40a0f | ucdavisterc | CC BY 4.0 |
| Niveau 8: meeuw "Seagull" | https://sketchfab.com/3d-models/dc42ffc81c86480e9e7f7752fa134174 | Dayvable | CC BY 4.0 |
| Niveau 8: meerkoet "Animated Coot for Game Enviornment (Water Bird)" | https://sketchfab.com/3d-models/379ec153fe2a427881ddf8be093253b5 | saltoc | CC BY 4.0 |
| Niveau 8: looproutes, hoogtekaart, plan van mensen/auto's/vogels, kentekenplaat (`tools/life/`) | Procedureel gemaakt door Lowland Games | Lowland Games | Eigen werk (op basis van 3DBAG/OSM hierboven) |
| Lettertypen Barlow en Barlow Condensed (menu's) – `unreal/RealismLab/Content/Lab/Fonts/*.ttf`, licentietekst in `OFL.txt` daarnaast | https://github.com/google/fonts/tree/main/ofl/barlow | The Barlow Project Authors (Jeremy Tribby) | SIL Open Font License 1.1 |
| `tools/drissi/tex/*.png` (leer, carbon, metaal, rubber, stof, tapijt) | ambientCG: Leather037, Leather026, Fabric004, Fabric030, Fabric061, Metal009, Rubber004, Plastic018A, Carpet012, Carpet016 | ambientCG | CC0 |
| Stad v2 rand: model "Barrel_01" – `assets/models/Barrel_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/Barrel_01 | Jorge Camacho | CC0 |
| Stad v2 rand: model "Celandine 01" – `assets/models/celandine_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/celandine_01 | Rob Tuytel, Rico Cilliers | CC0 |
| Stad v2 rand: model "Compost Bags" – `assets/models/compost_bags/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/compost_bags | James Ray Cock | CC0 |
| Stad v2 rand: model "Dandelion 01" – `assets/models/dandelion_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/dandelion_01 | Rob Tuytel, Rico Cilliers | CC0 |
| Stad v2 rand: model "Garden Gnome" – `assets/models/garden_gnome/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/garden_gnome | Bhargav Kubal | CC0 |
| Stad v2 rand: model "Grass Bermuda 01" – `assets/models/grass_bermuda_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/grass_bermuda_01 | Rico Cilliers | CC0 |
| Stad v2 rand: model "Grass Medium 01" – `assets/models/grass_medium_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/grass_medium_01 | Rob Tuytel, Rico Cilliers | CC0 |
| Stad v2 rand: model "Grass Medium 02" – `assets/models/grass_medium_02/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/grass_medium_02 | Rico Cilliers | CC0 |
| Stad v2 rand: model "Moss 01" – `assets/models/moss_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/moss_01 | Rob Tuytel | CC0 |
| Stad v2 rand: model "Nettle Plant" – `assets/models/nettle_plant/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/nettle_plant | Rob Tuytel, Rico Cilliers | CC0 |
| Stad v2 rand: model "Periwinkle Plant" – `assets/models/periwinkle_plant/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/periwinkle_plant | Amal Kumar | CC0 |
| Stad v2 rand: model "Planter Box 01" – `assets/models/planter_box_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/planter_box_01 | James Ray Cock | CC0 |
| Stad v2 rand: model "Plastic Crate 01" – `assets/models/plastic_crate_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/plastic_crate_01 | PierreB3D | CC0 |
| Stad v2 rand: model "Shrub 01" – `assets/models/shrub_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/shrub_01 | Rico Cilliers | CC0 |
| Stad v2 rand: model "Shrub 02" – `assets/models/shrub_02/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/shrub_02 | Rico Cilliers | CC0 |
| Stad v2 rand: model "Shrub 03" – `assets/models/shrub_03/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/shrub_03 | Rico Cilliers | CC0 |
| Stad v2 rand: model "Shrub 04" – `assets/models/shrub_04/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/shrub_04 | Rico Cilliers | CC0 |
| Stad v2 rand: model "Shrub Sorrel 01" – `assets/models/shrub_sorrel_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/shrub_sorrel_01 | Rico Cilliers | CC0 |
| Stad v2 rand: model "Watering Can Metal 01" – `assets/models/watering_can_metal_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/watering_can_metal_01 | Charles Nderitu | CC0 |
| Stad v2 rand: model "Weed Plant 02" – `assets/models/weed_plant_02/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/weed_plant_02 | Rob Tuytel, Rico Cilliers | CC0 |
| Stad v2 rand: model "Wooden Crate 01" – `assets/models/wooden_crate_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/wooden_crate_01 | James Ray Cock | CC0 |
| Stad v2 rand: model "Wooden Ladder" – `assets/models/wooden_ladder/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/wooden_ladder | Miroslav Turura | CC0 |
| Stad v2 rand: textuur "Farm Soil" – `assets/textures/farm_soil/` | https://polyhaven.com/a/farm_soil | Amal Kumar | CC0 |
| Stad v2 rand: textuur "Brown Mud 02" – `assets/textures/brown_mud_02/` | https://polyhaven.com/a/brown_mud_02 | Rob Tuytel | CC0 |
| Stad v2 rand: textuur "Weathered Plank Siding" – `assets/textures/weathered_plank_siding/` | https://polyhaven.com/a/weathered_plank_siding | Dimitrios Savva | CC0 |
| Stad v2 rand: textuur "Green Rough Planks" – `assets/textures/green_rough_planks/` | https://polyhaven.com/a/green_rough_planks | Rob Tuytel | CC0 |
| Stad v2 rand: textuur "Blue Painted Planks" – `assets/textures/blue_painted_planks/` | https://polyhaven.com/a/blue_painted_planks | Rob Tuytel | CC0 |
| Stad v2 rand: textuur "Distressed Painted Planks" – `assets/textures/distressed_painted_planks/` | https://polyhaven.com/a/distressed_painted_planks | Rob Tuytel | CC0 |
| Stad v2 rand: textuur "Sparse Grass" – `assets/textures/sparse_grass/` | https://polyhaven.com/a/sparse_grass | Amal Kumar | CC0 |
| Stad v2 zee: model "Ocean Buoy" – `assets/models/ocean_buoy/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/ocean_buoy | Mateusz Sadek | CC0 |
| Stad v2 zee: model "Lifebuoy" – `assets/models/lifebuoy/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/lifebuoy | Hank Kaamura | CC0 |
| Stad v2 zee: model "Boulder 01" – `assets/models/boulder_01/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/boulder_01 | Rico Cilliers | CC0 |
| Stad v2 zee: model "Rock 07" – `assets/models/rock_07/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/rock_07 | Jenelle van Heerden | CC0 |
| Stad v2 zee: model "Namaqualand Boulder 02" – `assets/models/namaqualand_boulder_02/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/namaqualand_boulder_02 | Greg Zaal, Rico Cilliers | CC0 |
| Stad v2 zee: model "Namaqualand Boulder 04" – `assets/models/namaqualand_boulder_04/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/namaqualand_boulder_04 | Jenelle van Heerden | CC0 |
| Stad v2 zee: model "Namaqualand Boulder 05" – `assets/models/namaqualand_boulder_05/` (niet in git, `tools/fetch_assets.py --model`) | https://polyhaven.com/a/namaqualand_boulder_05 | Jenelle van Heerden, Dario Barresi | CC0 |
| Stad v2 zee: textuur "Coast Sand 01" – `assets/textures/coast_sand_01/` | https://polyhaven.com/a/coast_sand_01 | Rob Tuytel | CC0 |
| Stad v2 zee: textuur "Cobblestone Large 01" – `assets/textures/cobblestone_large_01/` | https://polyhaven.com/a/cobblestone_large_01 | Rob Tuytel | CC0 |
| Alle renders in `renders/` en `media/` | Gegenereerd uit bovenstaande | Lowland Games | Eigen werk (HDRI's, textuur en referentiefoto CC0) |

Metadata per HDRI staat ook in `assets/hdri/<id>.json`, per textuur in `assets/textures/<id>/<id>.json` en per referentiefoto
in `refs/<naam>.json` (allemaal geschreven door `tools/fetch_assets.py`; `--ref` weigert alles wat niet CC0 is).
| Lettertypen Barlow en Barlow Condensed (menu's) – `unreal/RealismLab/Content/Lab/Fonts/*.ttf`, licentietekst in `OFL.txt` daarnaast | https://github.com/google/fonts/tree/main/ofl/barlow | The Barlow Project Authors (Jeremy Tribby) | SIL Open Font License 1.1 |
| Merkloze auto's (gedownload 28-12 naar D:\RG_voertuigen, nog niet in het spel): City Sample Vehicles | https://www.fab.com/listings/2909157b-ddfa-4cef-a925-69dc2467021f | Epic Games | Fab Standard License (https://www.fab.com/eula), UE-Only Content. Gelezen 28-12: gebruik in een verkocht spel mag, aanpassen mag, naamsvermelding niet verplicht; los doorverkopen of doorgeven mag niet |
