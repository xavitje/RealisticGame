@echo off
rem Niveau 2: reusable materials. Fetch textures + reference photos (CC0), build the material library,
rem render every preset on a 2x2 m plane in the lookdev scene for both HDRIs, then comparison sheets in media\niveau2\.
rem Extra args go to the render scripts, e.g.  render_niveau2.bat --samples 64 --res 960x540
setlocal enabledelayedexpansion
cd /d "%~dp0"

if not defined BLENDER (
  for /f "delims=" %%B in ('where blender 2^>nul') do if not defined BLENDER set "BLENDER=%%B"
)
if not defined BLENDER (
  for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do if exist "%%D\blender.exe" set "BLENDER=%%D\blender.exe"
)
if not defined BLENDER (
  echo Blender niet gevonden. Installeer: winget install -e --id BlenderFoundation.Blender
  exit /b 1
)
echo Blender: %BLENDER%
set PYTHONIOENCODING=utf-8

python tools\fetch_assets.py || exit /b 1
python tools\materials\compare.py --fetch || exit /b 1

"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\materials\matlib.py || exit /b 1

for %%H in (kloofendal_48d_partly_cloudy_puresky kloofendal_overcast_puresky) do (
  echo === %%H ===
  set "KNOBS="
  if "%%H"=="kloofendal_48d_partly_cloudy_puresky" set "KNOBS=--knobs --groot"
  "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\lookdev\build_lookdev_scene.py -- --hdri %%H --cam hero --out renders\niveau2\%%H %* || exit /b 1
  "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\materials\render_materials.py -- renders\niveau2\%%H !KNOBS! %* || exit /b 1
)
python tools\materials\compare.py || exit /b 1
echo Klaar. Renders in renders\niveau2\, selectie in media\niveau2\
