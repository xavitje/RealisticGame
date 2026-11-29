@echo off
rem Game M1: doe mee met een host (host_wijk.bat). Gebruik: join_wijk.bat 192.168.1.20  (of dubbelklik en typ het IP)
set IP=%1
if "%IP%"=="" set /p IP=IP-adres van de host: 
"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0unreal\RealismLab\RealismLab.uproject" %IP% -game -fullscreen -ResX=2560 -ResY=1440 -nosplash "-ExecCmds=r.NGX.DLSS.Enable 1,r.ScreenPercentage 66.7,t.MaxFPS 0"
