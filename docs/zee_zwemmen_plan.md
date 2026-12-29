# Zwemmen en drijven op de echte zee (plan, 08-12)

Wacht op: de Water-plugin aan in `RealismLab.uproject` (Rafi). Daarna pas bouwen, en alleen als er geen andere editor draait.

## 1. Build
- `RealismLab.Build.cs`: `"Water"` bij `PublicDependencyModuleNames` (de module heet `Water`, uit de Water-plugin).

## 2. ULabSwimComponent: de echte hoogte van het water
Nu: een vaste waterlijn `WaterZ = -106.7` (of `-LabWaterZ=`) voor alle water.

Nieuw: `float SurfaceZ(const FVector& P, float& OutDepth)` per tick:
- Overlap op de plek van de speler (`OverlapMultiByObjectType`, WorldStatic + WorldDynamic). Een component waarvan de eigenaar een `AWaterBody` is geeft de waterbody.
- Daarop `UWaterBodyComponent::GetWaterSurfaceInfoAtLocation(P, PlaneLoc, PlaneNormal, SurfacePos, Depth, BodyIdx, Velocity, /*bIncludeWaves*/ true)`. `SurfacePos.Z` is de hoogte met golven en tij (het tij is de hoogte van de oceaan zelf). `Depth` is de diepte tot de bodem.
- Geen waterbody (de grachten achter de sluizen: gewone vlakken met de tag `lab_water`): terugvallen op `WaterZ`, zoals nu.

Waar `WaterZ` nu staat, komt `SurfaceZ`:
- Erin vallen: `P.Z < Surface - FloatDepth` en vallend.
- **Nieuw:** het strand op lopen tot het water dieper is dan ~130 cm (lopend, niet vallend). Daarna zwemmen.
- Drijven: `Want = Surface - FloatDepth`. Dan dein je mee op de golven. De FInterpTo van 4/s houdt het rustig. Server en client rekenen met dezelfde Gerstner-golven op speltijd, dus dat klopt ongeveer, en de interp vangt het verschil op.
- Eruit: grond binnen bereik én de grond hoger dan `Surface - 40`. Op het strand loop je er zo weer uit.
- De camera blijft minstens 40 cm boven `Surface`.
- Debug `-LabDebugSwim` logt ook de oppervlaktehoogte en of die van een waterbody komt of van de vaste lijn.

## 3. Drijftest (BuoyancyComponent)
- Bestaand echt model: `/Game/Life/Boats/SM_roeiboot` (of `SM_sloep`), geen blokje.
- Test-actor (unsaved, net als ocean_test.py): StaticMeshComponent met physics aan, massa ~150 kg, plus `UBuoyancyComponent` met 4 pontons op de hoeken van de romp (radius ~40 cm) en de standaard drag.
- Neerzetten in de Voorhaven en net buiten de pieren. Shot / korte video in -game: de boot deint en kantelt mee. Golfhoogte en positie loggen over 20 s.

## 4. Testvolgorde
1. Build (geen editor open).
2. -game met `-LabTeleport` in de Voorhaven, zwemmen, `-LabDebugSwim`: hoogte volgt de golven.
3. Teleport naar een gracht: zwemmen werkt nog op de vaste lijn.
4. Strand: erin lopen, gaan zwemmen, er weer uit lopen.
5. Boot drijft. fps in -game meten met en zonder de oceaan.
