"""Builds the add-on files: every folder in dlc_src\\ becomes release\\add-ons\\<Name>.mmdlc (a zip with dlc.json at its root).

  intro    the song intro banner (+ desktop banner)
  visuals  big equalizer, frames, poster, notes, ...       styles   Windows 10, Steampunk, Cyberpunk, Frutiger Aero
  colors   Color mode and photo layers                     layout   layout mode, window looks, player designs
  video    the Play video button

Settings > Add-ons > "Install add-on file..." installs one. Setup installs the ones you tick.
"""
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent
SRC = ROOT / "dlc_src"
OUT = ROOT / "release" / "add-ons"
SEPARATE = ROOT / "release" / "separate"   # files given out by hand: NOT in "add-ons", because Update.exe run from release\\ takes everything from there
NAMES = {"karaoke": "Karaoke", "visuals": "Visual-extras", "styles": "More-styles",
         "colors": "Color-Studio", "layout": "Layout-Studio", "video": "Video-player", "rules": "Rules-and-Automation", "fx": "FX-Studio", "mashup": "Mashup", "misaki": "Misaki", "workshop": "Workshop-Styles", "newstyles": "New-UI-styles", "orbit": "Glass-Space", "beatlab": "Beat-Lab"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    SEPARATE.mkdir(parents=True, exist_ok=True)
    for old in [*OUT.glob("*.mmdlc"), *SEPARATE.glob("*.mmdlc")]:
        old.unlink()
    for folder in sorted(p for p in SRC.iterdir() if (p / "dlc.json").exists()):
        pid = json.loads((folder / "dlc.json").read_text(encoding="utf-8"))["id"]
        name = NAMES.get(pid, pid.title()) + ".mmdlc"
        out = (SEPARATE if pid == "misaki" else OUT) / name
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for f in sorted(folder.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts:
                    z.write(f, f.relative_to(folder).as_posix())
        print(f"{name:22} {out.stat().st_size / 1024:7.0f} KB")
    voice()


VOICE = ROOT / "build_voice"   # made by pack_voice.py (the official Python + the code of the engine + the models), before this runs


def voice():
    """The AI voice separation engine as a hidden add-on (dlc\\voice): installed only together with an add-on that needs it (Karaoke, Mashup)."""
    if not (VOICE / "sepworker.py").is_file():
        print("voice engine: not built (build_sep\\out\\sep missing), skipped")
        return
    info = {"id": "voice", "name": "AI voice separation", "version": "2.6", "hidden": True, "engine": True,
            "description": "The engine that splits a song into voice and instrumental on this PC (UVR MDX-Net, on the graphics card when there is one), and the speech model that times the words of the lyrics. Installed with Karaoke and Mashup."}
    out = OUT / "AI-Voice-engine.mmdlc"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr("dlc.json", json.dumps(info, indent=2))
        for f in sorted(VOICE.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(VOICE).as_posix())
    print(f"{out.name:22} {out.stat().st_size / 1048576:7.1f} MB")


if __name__ == "__main__":
    main()

