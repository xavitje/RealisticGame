@echo off
rem The Long Way Out (Lowland Games). 2560x1440 volledig scherm, DLSS Quality.
rem Start de gekookte build (C:\TheLongWayOut, maken met: python tools\unreal\package_game.py --maps /Game/Maps/Wereld --out C:\TheLongWayOut --ignore-cook-errors):
rem die laadt in een paar seconden en loopt soepel. Zonder build valt hij terug op de editor (-game), die is trager.
rem Startscherm: verder spelen, spel laden, meedoen met een vriend (via Steam: zet Steam eerst aan), instellingen, afsluiten.
rem Besturing: WASD lopen, muis kijken, Shift sprinten, C hurken, Spatie springen, V first/third person, Q andere schouder,
rem 1 geweer / 2 pistool / 3 zaklamp (nog eens = wegstoppen), X wegstoppen, E helpen/deur/oppakken, M kaart, Esc menu.
set ARGS=-fullscreen -ResX=2560 -ResY=1440 -nosplash "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"
if exist "C:\TheLongWayOut\Windows\RealismLab.exe" (
  "C:\TheLongWayOut\Windows\RealismLab.exe" %ARGS%
) else (
  "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0unreal\RealismLab\RealismLab.uproject" -game %ARGS%
)
