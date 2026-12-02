# Wereld laden: meting vooraf

2026-12-02 18:50, `/Game/Maps/Wereld` in -game (editor exe, 1920x1080), 180 s, args `-`. Script: tools/unreal/measure_load.py

| meting | waarde |
|---|---|
| map | /Game/Maps/Wereld |
| args |  |
| launch_to_loadmap_s | [24.49225] |
| launch_to_play_s | 35.9 |
| ram_peak_mb | 20929 |
| ram_steady_mb | 19042 |
| vram_peak_mb | 6619 |
| vram_steady_mb | 6011 |
| memreport | Pid21804_Wereld-WindowsEditor-02-18.48.11.memreport |
| memreport_process_mb | 18970.47 |
| mic_count | 4024 |
| nanite_gpu_mb | 1303.14 |
| rhi_tracked_mb | 4782.07 |
| csv_StreamingPool | 746.5 |
| csv_SafetyPool | 5.0 |
| csv_TemporaryPool | 50.0 |
| csv_CachedMips | 0.4 |
| csv_WantedMips | 746.5 |
| csv_ResidentMeshMem | 0.0 |
| csv_StreamedMeshMem | 0.0 |
| csv_NonStreamingMips | 71.9 |
| csv_PendingStreamInData | 0.0 |
| csv_DesiredDataLoadedPercent | 100.0 |
| csv_RenderAssetStreamingUpdate | 0.1 |
| warnings | 0 |

## Klassen met het meeste geheugen bij de start (memreport, resource size)

| MB | klasse | aantal |
|---|---|---|
| 1324 | StaticMesh | 777 |
| 1243 | NavCollision | 643 |
| 913 | BodySetup | 782 |
| 96 | GroomAsset | 64 |
| 94 | SkeletalMesh | 54 |
| 41 | Texture2D | 1424 |
| 22 | TextureCube | 5 |
| 22 | MaterialInstanceConstant | 4024 |
| 13 | Material | 148 |
| 10 | GroomComponent | 936 |
| 9 | SkeletalMeshComponent | 595 |
| 6 | StaticMeshComponent | 5112 |
| 5 | FontFace | 6 |
| 2 | GroomBindingAsset | 64 |
| 1 | AnimSequence | 1337 |

## 20 grootste geladen assets bij de start (meshes: resource size; textures: grootte in geheugen)

| MB | soort | asset |
|---|---|---|
| 17.6 | Texture2D 6000x6000 | /Game/Levels/LevelPrototyping/Textures/T_GameAnimationSample_Logo |
| 16.1 | Texture2D 512x512 | /Engine/MapTemplates/Sky/DaylightAmbientCubemap |
| 14.5 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-3_-1 |
| 12.7 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-1_2 |
| 12.4 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-1_-4 |
| 10.4 | StaticMesh | /Game/Wijk/Meshes/SM_tile_0_3 |
| 10.3 | StaticMesh | /Game/Wijk/Meshes/SM_tile_3_4 |
| 10.1 | StaticMesh | /Game/Wijk/Meshes/SM_tile_1_-1 |
| 10.0 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-2_-1 |
| 10.0 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-1_3 |
| 9.6 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-1_-1 |
| 9.6 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-2_-4 |
| 9.4 | StaticMesh | /Game/Wijk/Meshes/SM_tile_1_2 |
| 9.2 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-2_3 |
| 8.9 | StaticMesh | /Game/Wijk/Meshes/SM_tile_2_2 |
| 8.7 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-1_-2 |
| 8.6 | StaticMesh | /Game/Wijk/Meshes/SM_tile_1_3 |
| 8.5 | StaticMesh | /Game/StadTegels/Meshes/SM_tile_5_-1 |
| 8.5 | StaticMesh | /Game/Stad/Meshes/SM_museum |
| 8.3 | StaticMesh | /Game/Wijk/Meshes/SM_tile_-2_-3 |

## Waarschuwingen (0)


## RAM/VRAM-verloop (s, werkset MB, VRAM MB boven idle)

```
    3   1456     46
    6   1508     46
    9   2791    223
   13   4023    312
   16   5042    304
   19   7028    660
   22   8541    651
   26  10401    651
   29  11011    685
   32  13686    685
   36  18858   5712
   39  18973   6543
   42  18957   6543
   45  19802   6619
   49  19699   6158
   52  19208   6010
   55  19206   6007
   58  19193   6008
   62  19179   6008
   65  19099   6008
   68  19094   6008
   71  19094   6008
   75  19095   6003
   78  19092   6003
   81  19084   5992
   85  19079   5992
   88  19080   6026
   91  19036   6026
   94  19036   6017
   98  19036   6004
  101  19036   6003
  104  19037   6003
  107  19036   6003
  111  19037   6005
  114  19038   6007
  117  19035   6007
  121  19035   6007
  124  19035   6007
  127  19035   6019
  130  19035   6019
  134  19036   6019
  137  19036   6019
  140  19036   6009
  143  19039   6015
  147  19039   6039
  150  19040   6036
  153  19041   6024
  157  19042   6018
  160  19042   6008
  163  19043   6008
  166  19042   6008
  170  19043   6008
  173  19043   6008
  176  19043   6008
  179  19043   6008
  183  19042   6008
```

## Notities (02-12)

- Gemeten met de editor-exe in -game, niet met een gecookte build. De RAM-waarde bevat dus ook editordata, zoals de AssetRegistry (321 MB). Een gecookte build zit lager.
- De laadtijd is gemeten met een warme DDC. Bij een koude start duurde LoadMap 77 s (valtest 17:31).
- De memreport komt van het eerste frame. Op dat moment waren de textures nog nauwelijks gestreamd (Texture2D 41 MB). De poolwaarden komen uit de CSV (laatste 300 frames). De streamingpool vraagt 747 MB van de 1000 MB die is ingesteld, en er zijn geen over-budget-waarschuwingen.
- Er zijn 4024 MaterialInstanceConstants geladen, niet 7807.
- Grootste posten: StaticMesh 1,3 GB, NavCollision 1,2 GB en BodySetup 0,9 GB (complexe collision van de tegels). Op de GPU gebruikt Nanite 1,3 GB van de 4,8 GB.
- De Nanite-streamingpool staat op 1024 MB. Bij alles geladen (editorshots) is dat te klein: de gevels worden dan grof getekend, met rafelige ruiten. Met 2000 MB zijn ze schoon. Op deze kaart kan het maximaal 2048 MB zijn.
- Stap 3 (de laadwinst) is op verzoek van Rafi niet uitgevoerd.
