@echo off
rem The Long Way Out (Lowland Games): de hele wereld - de Wijk met daaromheen de stad, het museum en de crew base.
rem 2560x1440 volledig scherm, DLSS Quality. Sluit Unreal Editor eerst.
rem Startmenu: Spelen / Online hosten (vrienden: Meedoen met jouw IP, UDP-poort 7777) / Meedoen.
rem Besturing: WASD lopen, muis kijken, Shift sprinten, C hurken, Spatie springen, V first/third person, Q andere schouder,
rem 1 geweer / 2 pistool / 3 zaklamp (nog eens = wegstoppen), X wegstoppen, E helpen/deur/oppakken, M kaart, Esc menu.
"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0unreal\RealismLab\RealismLab.uproject" /Game/Maps/Wijk -game -fullscreen -ResX=2560 -ResY=1440 -nosplash "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"
