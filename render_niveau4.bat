@echo off
rem Niveau 4: one small real room (a Dutch brick garden shed) with physical daylight, a bulb, camera exposure and grading.
rem Builds the niveau 3 crates (aging layer), the shed scene, renders day + evening from three cameras, renders reference
rem views of real rooms from CC0 HDRIs through the same photo pipeline, and writes comparison sheets to media\niveau4\.
rem Extra args go to render_shed.py, e.g.  render_niveau4.bat --samples 64 --res 960x540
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

rem textures, decals and CC0 HDRIs of real rooms (pump_house, garage) for the reference views
python tools\fetch_assets.py || exit /b 1
python tools\fetch_assets.py --4k pump_house || exit /b 1
python tools\fetch_assets.py --tex rough_wood --res 4k || exit /b 1
python tools\materials\compare.py --fetch || exit /b 1
python tools\aging\make_decals.py || exit /b 1
python tools\room\make_labels.py || exit /b 1

rem crates in three states (niveau 3 pipeline; age.py has the niveau 4 fixes: warmer old wood, algae in islands)
for %%S in (nieuw:0.25 gebruikt:0.6 oud:1.0) do (
  for /f "tokens=1,2 delims=:" %%A in ("%%S") do (
    if not exist assets\props\crate_base_%%A.blend (
      "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\props\build_crate.py -- --chips %%B --out assets\props\crate_base_%%A.blend || exit /b 1
    )
    "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\aging\age_crate.py -- --state %%A --in assets\props\crate_base_%%A.blend --out assets\props\crate_%%A.blend || exit /b 1
  )
)

"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\room\build_shed.py || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\room\render_shed.py -- %* || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\room\render_ref.py -- --hdri pump_house --headings 60,300 || exit /b 1
python tools\room\compare.py || exit /b 1
echo Klaar. Renders in renders\niveau4\, selectie in media\niveau4\
