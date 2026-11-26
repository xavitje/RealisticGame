@echo off
rem Niveau 5: canal-house facade generator. Ten random houses side by side on a canal quay (plus LOD2 neighbours),
rem the LOD test, and comparison sheets next to CC0 photos of Amsterdam in media\niveau5\.
rem Extra args go to build_street.py, e.g.  render_niveau5.bat --seed 12 --samples 64 --res 960x540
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

python tools\materials\compare.py --fetch || exit /b 1
python tools\facade\compare.py --fetch || exit /b 1
python tools\facade\make_leaves.py || exit /b 1
python tools\fetch_assets.py --tex bark_willow_02 --res 2k || exit /b 1
python tools\fetch_assets.py --tex jolcham_oak_bark_01 --res 2k || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\facade\build_street.py -- %* || exit /b 1
"%BLENDER%" -b --factory-startup --python-exit-code 1 -P tools\facade\build_street.py -- --lodtest %* || exit /b 1
python tools\facade\compare.py || exit /b 1
echo Klaar. Renders in renders\niveau5\, selectie in media\niveau5\
