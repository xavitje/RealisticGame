# Fab- en assetinventaris op de PC (2 december 2026)

Wat er op Rafi's PC staat voor tankstations, de jachthaven, de wrakken op de autosloop en straatmeubilair. Er is nog niets
in Unreal geïmporteerd. De groottes zijn afgerond.

Licenties volgens ATTRIBUTION.md: Fab-downloads vallen onder de **Fab Standard License** (commercieel toegestaan, de
licentie per asset noteren). Kever en Volvo S90 komen van CGTrader (Royalty Free). Sketchfab-modellen moeten per model
gecontroleerd worden (meestal CC BY 4.0, naamsvermelding verplicht). Waar staat "onbekend", is de bron nog niet in
ATTRIBUTION.md vastgelegd.

## Bronmappen

| Map | Wat | Grootte |
|---|---|---|
| `D:\RealisticGame\assets\fab\` | Fab-downloads (kopie van de FabLibrary plus eigen downloads) | 13,7 GB |
| `C:\ProgramData\Epic\EpicGamesLauncher\VaultCache\FabLibrary\` | Fab-cache van de launcher (bijna dezelfde inhoud als hierboven) | 8,5 GB |
| `C:\ProgramData\Epic\EpicGamesLauncher\VaultCache\` | Vault-packs van de launcher als UE-content (.uasset) | 47,8 GB |
| `D:\RealisticGame\assets\cars_src\` | Bronnen van de auto's die al zijn voorbereid | 1,6 GB |
| `C:\Users\rafie\Documents\Blended\Assets\sketchfab_downloads\` | 1 Sketchfab-model ("Simple grass chunks", 3dhdscan, CC BY 4.0) | 272 MB |

## Auto's en wrakken

| Asset | Pad | Formaat | Grootte | Licentie |
|---|---|---|---|---|
| **Vehicle Variety Pack** (Epic): SM_Hatchback, SM_Pickup, SM_SportsCar, SM_SUV, SM_Truck_Box (met skeletten voor rijden) | `VaultCache\VehicleP15e5452c412cV1\data\Content\VehicleVarietyPack\` | .uasset (UE) | 1,4 GB | Epic/Fab, gratis voor UE-projecten. Goede generieke auto's, ook als basis voor wrakken (andere materialen, deuken). |
| Audi RS Q8 2019 | `assets\fab\CARS\Audi+RS+Q8+2019.fbx` | fbx | 72 MB | onbekend. Al voorbereid als `assets\life\cars\audi_q8`. |
| VW Kever | `assets\fab\CARS\Beetle1.fbx` | fbx | 6 MB | CGTrader Royalty Free. In Unreal: `Life/Cars/kever`. |
| Volvo S90 | `assets\fab\CARS\Volvo+S90.zip`, `assets\cars_src\volvo_s90` | fbx/zip | 1,2 GB | CGTrader Royalty Free. In Unreal: `Life/Cars/volvo_s90`. |
| VW-bus (kombi) | `assets\fab\CARS\kombifbx.fbx` | fbx | 15 MB | onbekend. In Unreal: `Life/Cars/vwbus`. |
| Busje (Van_Car_1) | `assets\fab\CARS\Van_Car_1.zip` | zip | 22 MB | onbekend. In Unreal: `Life/Cars/busje`. |
| Bentley Mulliner, Corvette Stingray, GTR 35, Hyundai Ioniq 5, Audi R8, Range Rover Sport (obj), Volvo S60 (blend), Mercedes S W223 Brabus (blend), Bugatti | `assets\fab\CARS\` | fbx/obj/blend | 4 MB tot 237 MB per stuk | onbekend; vaak merkauto's met logo's (de logo's moeten eraf, zoals bij prep_cars.py) |
| Politieauto's: Peugeot 5008 Police Nationale (blend), POLICE.rar, Police_Car_8.zip | `assets\fab\CARS\` | blend/rar/zip | 19 tot 81 MB | onbekend |
| Auto-onderdelen: Car alternator, Car-Dash, Car Key, Free Mechanical Parts, Gears | `assets\fab\<naam>` | divers | 2 tot 58 MB | Fab Standard. Geschikt als rommel op de autosloop. |

**Geen echte autowrakken gevonden.** Voor de autosloop zijn de bruikbaarste opties: de Vehicle Variety Pack (5 types) of
de al voorbereide kever, busje, vwbus en audi_q8 met een roest/wrak-materiaal en zonder wielen of deuren.

## Boten

| Asset | Pad | Formaat | Grootte | Licentie |
|---|---|---|---|---|
| iddqd studio boats, volume 02 (meerdere boten in één fbx) | `assets\fab\Boats\iddqd_model_volume_02.rar`, uitgepakt in `assets\boats_src\iddqd\fbx\iddqd_studio_boats.FBX` | rar/fbx | 823 MB | onbekend. In Unreal: `Life/Boats/SM_iddqd_a/b/c`. |
| Roeiboot | `assets\fab\Boats\Boat (1).fbx` | fbx | 1 MB | onbekend. In Unreal: `Life/Boats/SM_roeiboot`. |
| Bootgroep | `assets\fab\Boats\Boat.fbx` | fbx | 22 MB | onbekend. In Unreal: `Life/Boats/SM_boot_groep`. |
| Sloep | `assets\life\boats\sloep.fbx` | fbx | 0,1 MB | In Unreal: `Life/Boats/SM_sloep` |

**Niet gevonden:** speedboot, zeiljacht, motorjacht. Voor de jachthaven moeten die nog gedownload worden. Tot die tijd
zijn de iddqd-boten en de sloep het beste wat er is.

## Tankstation

**Geen brandstofpompen of tankstation-pakket op de PC.** Wel bruikbaar:

| Asset | Pad | Formaat | Grootte | Licentie |
|---|---|---|---|---|
| Payment terminal | `assets\fab\Payment_terminal-779bd7f8\` | glb | 1 MB | Fab Standard |
| Diesel Generator Enclosure (weathered) | `assets\fab\Diesel_Generator_Enclosure___Weathered-fb9e6b52\` | blend | 1 MB | Fab Standard |
| Canister, Tire (Post-Soviet Village-pack) | zie hieronder | .uasset | - | Epic/Fab |

## Afzettingen, paaltjes, hekken

| Asset | Pad | Formaat | Grootte | Licentie |
|---|---|---|---|---|
| Metal and Concrete Barrier | `assets\fab\Metal_And_Concrete_Barrier-55d3da51\` | blend | 72 MB | Fab Standard |
| Concrete barrier (scan, raw en zbrush) | `assets\fab\concrete_barrier_tlirffpfa_raw.zip`, `concrete_barrier_zbrush.zip` | zip | 328 MB en 630 MB | onbekend (scans, erg zwaar) |
| Chain Link Fence | `assets\fab\Chain_Link_Fence-bd43abe2\` | fbx | 33 MB | Fab Standard. Geschikt als hek om de autosloop. |
| Hekken: FenceBoard A/B/C, FenceChainlink, FenceHigh/Low, FencePost, FencePrefab | Post-Soviet Village (zie hieronder) | .uasset | - | Epic/Fab |

**Geen Amsterdamse paaltjes (Amsterdammertjes) gevonden.** Die maakt `tools/facade/street_props.py` al zelf.

## Straatmeubilair en overig

| Asset | Pad | Formaat | Grootte | Licentie |
|---|---|---|---|---|
| Street lamps set, 90 items | `assets\fab\street_lamps_set_-_90_items-0bd06834\` | fbx | 36 MB | Fab Standard |
| Bicycle Collection Free | `assets\fab\Bicycle_Collection_Free-0dd4f277\` | blend | 91 MB | Fab Standard |
| Dumpster (afvalcontainer) | `assets\fab\dumpster.fbx` (+ .blend) | fbx | 0,2 MB | onbekend |
| Rolling shutter (rolluik) | `assets\fab\rolling_shutter.glb` | glb | 8 MB | onbekend |
| CCTV Camera | `assets\fab\CCTV_Camera-9583cc9d\` | divers | 50 MB | Fab Standard |
| Grass Clumps | `assets\fab\Grass_Clumps-d22b2fc3\` | divers | 30 MB | Fab Standard. Geschikt voor de polder van rand.py. |
| Simple grass chunks | `Documents\Blended\Assets\sketchfab_downloads\imports\98a21fe4...\` | gltf | 272 MB | CC BY 4.0 (3dhdscan) |
| **Post-Soviet Village** (Epic): Bench, Kiosk (met deuren, rolluiken, schappen, reclame), PowerPole(+Lamp), Streetlight, SewerHatch, Trashbag, Pallet, Tire, CanisterPlastic, Garage01-04 (met deuren), WaterTower, Barn, Ladder, Plywood, Shrub, Birch, SpruceTree, TreeMapleDead, Road, Bridge, Car, borden (Groceries, Shop, Newspapers) | `VaultCache\PostSovie4093d325ed1V1\data\Content\Village\` | .uasset (UE) | 6,9 GB (110 MB meshes, rest textures) | Epic/Fab. Kiosk, bank, putdeksel, pallets en banden passen ook in een Nederlandse stad. |
| EF Grounds (bosgrond, interactief sparrenbos) | `VaultCache\EF_Grounds\data\Content\EF_Grounds\` | .uasset | 1,3 GB | Epic/Fab |
| City Sample (5.3) | `VaultCache\CitySample_5.3\` | launcher-chunks (`data\c`, `data\f`), niet als losse bestanden bruikbaar | 21,7 GB | Epic. Moet eerst via de launcher aan een project worden toegevoegd. Bevat Amerikaanse auto's en straatmeubilair. |

## Wat er al in Unreal staat (`unreal\RealismLab\Content`)

- **Auto's** (`Life/Cars`, 523 MB): kever, volvo_s90, busje (elk body, full en wielen L/R), audi_q8 (alleen full),
  vwbus (alleen full). Ook `Life/CarsLean` (32 MB). Het zijn er dus 5, niet alleen de Volvo S90.
- **Boten** (`Life/Boats`): SM_iddqd_a/b/c, SM_roeiboot, SM_sloep, SM_boot_groep.
- **Vogels** (`Life/Birds`): duif, meeuw, wilde eend, meerkoet.
- **Stad/Props** (2,1 GB): vooral binnenruimtes en het museum (kantoor, boeken, vitrines, beelden, dozen, kratten,
  pallets). Voor buiten: `straatlantaarn`, `metal_trash_can`, `Barrel_01`, `pallets`, `wooden_crate_*`, `plastic_crate_01`,
  `portable_generator`, `pinautomaat`, `beveiligingscamera_1`.

## Advies

1. **Tankstation:** zelf houden of pompen downloaden. Lokaal is niets. Een Fab-zoektocht naar "gas station" of "fuel pump"
   met Fab Standard License is nodig.
2. **Autosloop-wrakken:** de Vehicle Variety Pack (5 types, al UE-content) plus de 5 eigen auto's met een wrakmateriaal.
3. **Jachthaven:** de iddqd-boten en de sloep zijn er. Een speedboot, zeiljacht en motorjacht moeten nog gedownload worden.
4. **Straat:** de Post-Soviet Village heeft bruikbare kiosk, bank, putdeksel, afval en pallets. Street lamps set (90
   stuks) en Chain Link Fence zijn direct als fbx te gebruiken.
5. Voor de onbekende CARS- en Boats-bronnen moet de licentie nog worden opgezocht en in ATTRIBUTION.md gezet vóór
   gebruik in de stad.
