# Kamers achter de ramen in Unreal (10-12)

Dit is de eerste test van de v3-kameratlas op de testtegels -9_0, 1_5 en -2_-8 (stad2), overdag en 's nachts. Het gaat om het Spider-Man-trucje: echte 3D-kamers zitten er niet in.

## Hoe het werkt

- **Materiaal:** `/Game/Lab/Materials/M_Interior` wordt gebouwd door `tools/unreal/interior_master.py`.
- **Welke kamer:** elk raam kiest een kamer uit de 4x4-atlas (`interieur/v2/atlas_v3_dag.jpg` en `atlas_v3_nacht.jpg`). De kamer volgt uit de raam-UV van `gevel.window_uv`.
- **Diepte:** het raam is een gat van ongeveer 1,1 m in de voorwand van een kamer van 3,4 x 2,6 x 4,5 m. Daardoor zie je diepte. Van beneden zie je vooral het plafond, op ooghoogte de kamer zelf.
- **Gordijnen:** ongeveer 35% van de ramen krijgt een gordijn of luxaflex uit `gordijnen.png`.
- **Dag of nacht:** dat staat in één schakelaar, `MPC_Tijd.Nacht` (0 is dag, 1 is nacht). Het spel kan die op elk moment omzetten zonder hercompileren. 's Nachts brandt in ongeveer 70% van de kamers licht; dat zit al in de nachtatlas.
- **Nachtshots:** eerst `set_tijd.py` met `LAB_TIJD=1`, dan `shoot_wereld.py` met `LAB_SETUP_PY=nacht_setup.py`, daarna `set_tijd.py` met `LAB_TIJD=0`.

## Fps (1920x1080, editor op de voorgrond)

| shot | dag | nacht |
|---|---|---|
| 1_5_gevel (5 m, omhoog) | 54,5 | 53,8 |
| 1_5_ooghoogte (1e verdieping) | 51,9 | 54,3 |
| 1_5_14m | 54,9 | 12,2 |
| -9_0_a | 55,0 | 52,3 |
| -9_0_b | 40,0 | 37,3 |
| -2_-8_a | 54,1 | 51,9 |
| -2_-8_b | 52,3 | niet geschoten (tijdslimiet) |

De lage fps bij 1_5_14m komt niet door de ramen. Hetzelfde zicht gaf eerder ook 14,6 fps bij dag en een keer 54,9; het wisselt per run. Dat moet ik nog uitzoeken.

## Nog open

- 's Nachts is de straat pikzwart, want de Wereld heeft nog geen straatverlichting.
- Kijk je schuin langs een gevel, dan zie je de kamers wat uitgerekt.
- De mip-keuze gaat op afstand (Nanite kent geen ddx), dus bij sommige hoeken flikkert het een beetje.
- De gordijnlaag is nog niet los beoordeeld.
