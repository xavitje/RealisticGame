@echo off
rem Game M1: host de Wijk voor 2-4 spelers (jij speelt mee). Sluit Unreal Editor eerst.
rem Vrienden starten join_wijk.bat met jouw IP-adres. Over internet: zet UDP-poort 7777 open naar deze PC in je router.
"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0unreal\RealismLab\RealismLab.uproject" "/Game/Maps/Wijk?listen" -game -fullscreen -ResX=2560 -ResY=1440 -nosplash "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"
