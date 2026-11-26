@echo off
rem Niveau 1: old wooden crate. Fetch texture + reference, build crate (and a plain "before" crate),
rem render both in the lookdev scene for both HDRIs, then side-by-side images in media\niveau1\.
rem Extra args go to the render scripts, e.g.  render_niveau1.bat --samples 64 --res 960x540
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

python tools\fetch_assets.py || exit /b 1
python tools\fetch_assets.py --tex rough_wood --res 4k || exit /b 1
python tools\fetch_assets.py --ref "File:Wooden crates for supermarkets.jpg" || exit /b 1

"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\props\build_crate.py || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\props\build_crate.py -- --plain --out assets\props\crate_plain.blend || exit /b 1

for %%V in (crate plain) do (
  if "%%V"=="crate" (set "SUBJ=assets\props\crate_old.blend") else (set "SUBJ=assets\props\crate_plain.blend")
  for %%H in (kloofendal_48d_partly_cloudy_puresky kloofendal_overcast_puresky) do (
    echo === %%V / %%H ===
    "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\lookdev\build_lookdev_scene.py -- --hdri %%H --subject !SUBJ! --out renders\niveau1\%%V\%%H %* || exit /b 1
    "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\props\render_crate.py -- renders\niveau1\%%V\%%H %* || exit /b 1
    python tools\lookdev\postprocess.py %%H renders\niveau1\%%V\%%H || exit /b 1
  )
)
python tools\props\compare.py || exit /b 1
echo Klaar. Renders in renders\niveau1\, selectie in media\niveau1\
