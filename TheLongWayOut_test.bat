@echo off
rem The Long Way Out, nieuwste versie om te testen: start het project zelf (-game), zonder .exe in te pakken.
rem Laden duurt langer dan de ingepakte versie; TheLongWayOut.bat start de laatst ingepakte .exe.
rem Laat de cacheserver van Unreal (zenserver) aan staan, anders vraagt Unreal bij elke start "Wait for ZenServer?". Komt die vraag toch: Yes.
set "UE-ZenLimitProcessLifetime=false"
start "" "C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "D:\RealisticGame\unreal\RealismLab\RealismLab.uproject" /Game/Maps/Wereld -game -fullscreen -ResX=2560 -ResY=1440 -nosplash "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"
