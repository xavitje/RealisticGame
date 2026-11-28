"""Niveau 8 (mensen): unpack Fab MetaHuman outfit packages (.mhpkg) into unreal/MensenLab/Content.

Usage: python tools/people/install_outfits.py
A .mhpkg is a zip of .uasset files plus Manifest.json/FileList.json; the assets reference /Game/Outfits/<name>/...,
so they go to Content/Outfits/<name>/ unchanged (no editor needed; the editor's import is C++-only in UE 5.8).
Sources: assets/fab/<listing>/metahuman/*.mhpkg (downloaded by Rafi from Fab, licences per listing; see ATTRIBUTION.md).
"""
import json
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONTENT = ROOT / "unreal" / "MensenLab" / "Content"


def root_of(manifest):
    """/Game folder of the main asset: the zip holds paths relative to it, so that is where the assets expect to live."""
    return manifest["assetData"]["objectPath"].split(".")[0].rsplit("/", 1)[0].removeprefix("/Game/")


def install(pkg):
    z = zipfile.ZipFile(pkg)
    names = z.namelist()
    # a pack with several outfits has one sub-folder per outfit, each with its own Manifest.json
    subs = {n[:-len("Manifest.json")]: root_of(json.loads(z.read(n))) for n in names if n.endswith("/Manifest.json")}
    subs = subs or {"": root_of(json.loads(z.read("Manifest.json")))}
    for prefix, root in subs.items():
        files = [n for n in names if n.startswith(prefix) and n.endswith(".uasset")]
        for n in files:
            out = CONTENT / root / n[len(prefix):]
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(n))
        assert any(n[len(prefix):].startswith("WI_") for n in files), f"{pkg.name}/{prefix}: no wardrobe item"
        print(f"[mensen] {pkg.name} {prefix or '.'} -> /Game/{root} ({len(files)} files)")


for pkg in sorted((ROOT / "assets" / "fab").glob("*/metahuman/*.mhpkg")):  # every outfit Rafi downloaded
    install(pkg)
