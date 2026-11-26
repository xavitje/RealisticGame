@echo off
rem Niveau 3: aging system. Decal textures, CC0 reference photos, the niveau 1 crate in three states (nieuw, gebruikt,
rem oud) and a brick wall + asphalt road in three states, rendered in the lookdev scene; comparison sheets in media\niveau3\.
rem Extra args go to the render scripts, e.g.  render_niveau3.bat --samples 64 --res 960x540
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
python tools\fetch_assets.py --tex rough_wood --res 4k || exit /b 1
python tools\materials\compare.py --fetch || exit /b 1
python tools\aging\compare.py --fetch || exit /b 1
python tools\aging\make_decals.py || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\materials\matlib.py || exit /b 1

rem crate: same seed, chips deeper with age; then the aging layer, rust streaks and label
for %%S in (nieuw:0.25 gebruikt:0.6 oud:1.0) do (
  for /f "tokens=1,2 delims=:" %%A in ("%%S") do (
    "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\props\build_crate.py -- --chips %%B --out assets\props\crate_base_%%A.blend || exit /b 1
    "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\aging\age_crate.py -- --state %%A --in assets\props\crate_base_%%A.blend --out assets\props\crate_%%A.blend || exit /b 1
    for %%H in (kloofendal_48d_partly_cloudy_puresky kloofendal_overcast_puresky) do (
      echo === krat %%A / %%H ===
      "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\lookdev\build_lookdev_scene.py -- --hdri %%H --cam hero --subject assets\props\crate_%%A.blend --out renders\niveau3\krat_%%A\%%H %* || exit /b 1
      "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\props\render_crate.py -- renders\niveau3\krat_%%A\%%H %* || exit /b 1
    )
  )
)

rem planes: brick wall and asphalt road with crack decals
for %%H in (kloofendal_48d_partly_cloudy_puresky kloofendal_overcast_puresky) do (
  echo === vlakken / %%H ===
  "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\lookdev\build_lookdev_scene.py -- --hdri %%H --cam hero --out renders\niveau3\vlakken\%%H %* || exit /b 1
  "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\aging\render_planes.py -- renders\niveau3\vlakken\%%H %* || exit /b 1
)
python tools\aging\compare.py || exit /b 1
echo Klaar. Renders in renders\niveau3\, selectie in media\niveau3\
