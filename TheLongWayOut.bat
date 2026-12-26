@echo off
rem The Long Way Out (Lowland Games). 2560x1440 volledig scherm, DLSS Quality.
rem Start de gekookte build (D:\RG_build, maken met: python tools\unreal\package_game.py --ignore-cook-errors, ~7 min):
rem die laadt in een paar seconden en loopt soepel. Zonder build valt hij terug op de editor (-game), die is trager.
rem Startmenu: Spelen / Online hosten (vrienden: Meedoen met jouw IP, UDP-poort 7777) / Meedoen.
rem Besturing: WASD lopen, muis kijken, Shift sprinten, C hurken, Spatie springen, V first/third person, Q andere schouder,
rem 1 geweer / 2 pistool / 3 zaklamp (nog eens = wegstoppen), X wegstoppen, E helpen/deur/oppakken, M kaart, Esc menu.
set ARGS=-fullscreen -ResX=2560 -ResY=1440 -nosplash "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"
if exist "D:\RG_build\Windows\RealismLab.exe" (
  "D:\RG_build\Windows\RealismLab.exe" %ARGS%
) else (
  "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0unreal\RealismLab\RealismLab.uproject" /Game/Maps/Wereld -game %ARGS%
)
