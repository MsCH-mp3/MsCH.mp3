"""Writes the Windows "Properties > Details" data (name, version, author) for each built .exe into build_info\\.
Used by build_all.ps1. Made by Renderr."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VER = (ROOT / "version.txt").read_text(encoding="utf-8").strip()
NUMS = tuple(int(n) for n in (VER.split(".") + ["0"] * 4)[:4])
EXES = {"app": ("MsCH.COM.exe", "MsCH.mp3 music player"), "setup": ("MsCH.COM Setup.exe", "MsCH.mp3 Setup"),
        "uninstall": ("Uninstall.exe", "MsCH.mp3 Uninstall"), "sep": ("sep.exe", "MsCH.mp3 voice separation")}

TEMPLATE = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Renderr'),
      StringStruct('FileDescription', '{desc}'),
      StringStruct('FileVersion', '{ver}'),
      StringStruct('InternalName', '{name}'),
      StringStruct('LegalCopyright', 'Copyright (C) 2026 Renderr. GPL-3.0'),
      StringStruct('OriginalFilename', '{name}'),
      StringStruct('ProductName', 'MsCH.mp3'),
      StringStruct('ProductVersion', '{ver}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""

out = ROOT / "build_info"
out.mkdir(exist_ok=True)
for key, (name, desc) in EXES.items():
    (out / f"{key}.txt").write_text(TEMPLATE.format(nums=NUMS, ver=VER, name=name, desc=desc), encoding="utf-8")
print("version data written for", VER)
