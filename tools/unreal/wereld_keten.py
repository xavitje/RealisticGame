"""Several Wereld scripts in one editor session: loading the whole map takes ~10 minutes each time.
  LAB_KETEN=wereld_stad2,wereld_stadbomen,... python tools/unreal/run_ue.py keten "Keten" "x" --timeout 5400
      "--args=-ExecutePythonScript=<repo>/tools/unreal/wereld_keten.py"
An item NAME=value sets that variable for the scripts after it ("LAB_KEYS=": all tiles again).
LAB_KAART=0: without the map, for scripts that only edit meshes (LAB_TREES=0, LAB_STAP=mesh): far less memory.
The map is loaded once; the scripts' own load and quit calls do nothing. A script that fails stops the chain (nothing after it runs)."""
import os
import pathlib
import runpy
import sys
import traceback

import unreal

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["LAB_NO_AUTORUN"] = os.environ["LAB_WORLD_LIB"] = "1"
import build_world_city as bwc  # noqa: E402


class _Les:                       # the loaded map stays: opening it again in the same session crashes the editor
    def load_level(self, _):
        return True

    def __getattr__(self, k):
        return getattr(real, k)


real = bwc.les
if os.environ.get("LAB_KAART") != "0":
    assert real.load_level(bwc.MAP)
    bwc.load_all()
bwc.les, bwc.load_all = _Les(), lambda *a, **k: None
_quit = unreal.SystemLibrary.quit_editor


class _Lib:
    def __getattr__(self, k):
        return (lambda *a: None) if k == "quit_editor" else getattr(_lib, k)


_lib = unreal.SystemLibrary
unreal.SystemLibrary = _Lib()
try:
    for name in os.environ["LAB_KETEN"].split(","):
        if "=" in name:
            os.environ.update([name.split("=", 1)])
            continue
        runpy.run_path(str(HERE / f"{name}.py"), run_name="__main__")
        unreal.log_warning(f"[keten] {name} done")
except BaseException:
    unreal.log_error(f"[keten] STOP in {name}: {traceback.format_exc()}")
finally:
    unreal.SystemLibrary = _lib
unreal.log_warning("[keten] end")
if os.environ.get("LAB_KETEN_LAST"):      # this one quits by itself (it may need editor ticks)
    f = HERE / f"{os.environ['LAB_KETEN_LAST']}.py"      # not runpy: that clears the globals its tick callback needs (crash 27-12)
    exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), dict(__name__="__main__", __file__=str(f)))
else:
    _quit()
