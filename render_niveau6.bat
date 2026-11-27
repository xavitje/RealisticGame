@echo off
rem Niveau 6: one real street, the Reguliersgracht (Amsterdam), from 3DBAG + OpenStreetMap, built in Blender and in UE 5.8.
rem Steps: open data -> local scene -> Blender build + renders -> export -> Unreal assets -> Unreal level, screenshots, fps.
rem The Blender build takes ~25 min, the export ~45 min, Unreal ~10 min (first run longer: shaders).
setlocal enabledelayedexpansion
cd /d "%~dp0"

if not defined BLENDER (
  for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do if exist "%%D\blender.exe" set "BLENDER=%%D\blender.exe"
)
if not defined UE set "UE=%ProgramFiles%\Epic Games\UE_5.8\Engine\Binaries\Win64"
set PYTHONIOENCODING=utf-8
set PROJ=%~dp0unreal\RealismLab\RealismLab.uproject

python tools\fetch_assets.py --tex bark_willow_02 --res 2k || exit /b 1
python tools\fetch_assets.py --tex jolcham_oak_bark_01 --res 2k || exit /b 1
python tools\fetch_assets.py --tex brick_wall_10 --res 4k || exit /b 1
python tools\fetch_assets.py --tex floor_klinkers_01 --res 4k || exit /b 1
python tools\facade\make_leaves.py || exit /b 1
python tools\street\compare.py --fetch || exit /b 1
python tools\street\fetch_street.py || exit /b 1
python tools\street\prepare_street.py || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\street\build_real_street.py -- --cams brug || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\street\render_real.py || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\street\render_real.py -- --winter || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\street\export_ue.py || exit /b 1

python tools\unreal\make_project.py || exit /b 1
"%UE%\UnrealEditor-Cmd.exe" "%PROJ%" -run=pythonscript -script="%~dp0tools\unreal\build_level.py" -unattended -nop4 -nosplash || exit /b 1
rem stage 2 needs the editor with a window (screenshots, fps): init_unreal.py picks up this task file and quits when done
echo level> unreal\RealismLab\Saved\lab_task.txt
"%UE%\UnrealEditor.exe" "%PROJ%" -nosplash || exit /b 1
if not exist renders\niveau6\ue mkdir renders\niveau6\ue
copy /y unreal\RealismLab\Saved\Screenshots\WindowsEditor\ue_*.png renders\niveau6\ue\ >nul
copy /y unreal\RealismLab\Saved\lab_fps.json media\niveau6\unreal_fps.json >nul
python tools\street\compare.py || exit /b 1
echo Klaar. Beelden in media\niveau6\
