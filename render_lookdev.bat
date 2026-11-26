@echo off
rem Niveau 0 lookdev: fetch HDRIs, build scene, render all cameras for both HDRIs, contact sheets.
rem Extra args are passed to the build script, e.g.  render_lookdev.bat --samples 64 --res 960x540
setlocal enabledelayedexpansion
cd /d "%~dp0"

rem --- find Blender: %BLENDER%, then PATH, then newest in Program Files, then Steam
if not defined BLENDER (
  for /f "delims=" %%B in ('where blender 2^>nul') do if not defined BLENDER set "BLENDER=%%B"
)
if not defined BLENDER (
  rem shortcut: alphabetical order picks the newest only while versions are single-digit majors
  for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do if exist "%%D\blender.exe" set "BLENDER=%%D\blender.exe"
)
if not defined BLENDER if exist "%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe" set "BLENDER=%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe"
if not defined BLENDER (
  echo Blender niet gevonden. Installeer: winget install -e --id BlenderFoundation.Blender
  exit /b 1
)
echo Blender: %BLENDER%

python tools\fetch_assets.py || exit /b 1

for %%H in (kloofendal_48d_partly_cloudy_puresky kloofendal_overcast_puresky) do (
  echo === %%H ===
  "%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\lookdev\build_lookdev_scene.py -- --hdri %%H %* || exit /b 1
  python tools\lookdev\postprocess.py %%H || exit /b 1
)
echo Klaar. Renders staan in renders\lookdev\
