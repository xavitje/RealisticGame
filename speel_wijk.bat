@echo off
rem Game M0: de Wijk als losse game, 2560x1440 volledig scherm, DLSS Quality. Sluit Unreal Editor eerst.
rem Besturing: WASD lopen, muis kijken, Shift sprinten, C hurken, Spatie springen, V first/third-person,
rem Q andere schouder, 1 geweer / 2 pistool / 3 zaklamp pakken (nog eens = wegstoppen), X wegstoppen, Esc of Alt+F4 stoppen.
"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0unreal\RealismLab\RealismLab.uproject" /Game/Maps/Wijk -game -fullscreen -ResX=2560 -ResY=1440 -nosplash "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"
