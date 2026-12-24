"""Packs the installer:  python pack_setup.py   (after make_dlc.py)

release\\MsCH.mp3-Setup.exe   for people: an ordinary NSIS installer (small enough for VirusTotal, so the scanned file is the file people get)
release\\AI-Voice-engine.mmdlc the voice engine (about 1 GB of speech models): Setup takes it when it lies next to it, or downloads it
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pack_app

ROOT = Path(__file__).parent
REL = ROOT / "release"
REPO = "https://github.com/AdamStachowskyi/MsCH.mp3/releases/download"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def find_nsis():
    here = sorted((ROOT.parent / "MishaMP3_extra" / "tools").glob("nsis-*/makensis.exe"))
    usual = Path(os.environ.get("ProgramFiles(x86)", "")) / "NSIS" / "makensis.exe"
    return os.environ.get("MAKENSIS") or (str(here[-1]) if here else None) or shutil.which("makensis") or (str(usual) if usual.is_file() else None)


def main():
    work = ROOT / "build_setup"
    inst = work / "inst"
    pack_app.build(inst)
    voice = REL / "add-ons" / "AI-Voice-engine.mmdlc"
    if voice.is_file():
        info = {"file": voice.name, "size": voice.stat().st_size, "sha256": sha(voice), "url": f"{REPO}/v{pack_app.VERSION}/{voice.name}"}
        (inst / "app" / "voice.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    (inst / "add-ons").mkdir()
    for f in sorted((REL / "add-ons").glob("*.mmdlc")):
        if f != voice and not f.name.startswith("Misaki"):
            shutil.copy2(f, inst / "add-ons" / f.name)
    pub = REL / "MsCH.mp3-Setup.exe"
    nsis = find_nsis()
    if nsis:
        subprocess.run([nsis, "-V2", f"-DVERSION={pack_app.VERSION}", f"-DSRC={inst}", f"-DICO={ROOT / 'logo.ico'}", f"-DOUT={pub}", str(ROOT / "starter" / "setup.nsi")], check=True)
        print(f"Setup for people: {pub.stat().st_size / 1e6:.0f} MB")
    else:
        raise SystemExit("NSIS 3 is missing (https://nsis.sourceforge.io, or set MAKENSIS to makensis.exe)")
    print(f"voice engine {voice.stat().st_size / 1e6:.0f} MB" if voice.is_file() else "no voice engine")
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
