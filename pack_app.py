"""Builds the installed form of MsCH.mp3 without a one-file packer:  python pack_app.py <out folder>

The shortcut opens  runtime\\pythonw.exe app\\start.py : no program of our own, only the signed one of python.org.

out\\runtime\\                      the official Python (its signed files, unchanged) + the packages the player uses
out\\app\\                          the code and the pages of the player, readable
"""
import compileall
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
VERSION = (ROOT / "version.txt").read_text(encoding="utf-8").strip()
CODE = ["app.py", "desktop.py", "ducking.py", "genres.py", "genreweb.py", "lysync.py", "mashdsp.py", "quickfind.py", "songid.py"]
PAGES = ["index.html", "overlay.html", "guest.html", "phone.html", "songs.txt", "mixes.txt", "songseed.json", "logo.ico", "version.txt"]
LIB_OUT = {"site-packages", "test", "idlelib", "tkinter", "ensurepip", "turtledemo", "lib2to3", "venv", "pydoc_data", "__pycache__", "__phello__"}
ZIP_OK = {"yt_dlp", "werkzeug", "urllib3", "flask", "pycparser"}   # (they have a few other files too, and are made to run from a zip)
PKG_OUT = ("pip", "setuptools", "pkg_resources", "_distutils_hack", "distutils-precedence", "pyinstaller", "_pyinstaller", "altgraph", "pefile", "peutils", "ordlookup",
           "pywin32_ctypes", "win32ctypes", "vosk", "sounddevice", "_sounddevice", "srt", "tqdm", "__pycache__")


def zip_code(folder, target):
    """Pure Python code goes into one zip next to it, the way the official "embeddable" Python does it: a few files instead of thousands."""
    import zipfile
    with zipfile.ZipFile(target, "a", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(folder.parent if folder.parent.name == "site-packages" else folder).as_posix())
    shutil.rmtree(folder)


def pure(folder):
    """Only Python code inside, nothing that has to lie on the disk by itself."""
    return all(f.suffix in (".py", ".pyi", ".typed", ".pyc") for f in folder.rglob("*") if f.is_file())


def build(out):
    if out.exists():
        shutil.rmtree(out)
    rt, app = out / "runtime", out / "app"
    base = Path(sys.base_prefix)
    rt.mkdir(parents=True)
    for f in base.iterdir():
        if f.suffix.lower() == ".dll" and not f.name.endswith("t.dll") or f.name in ("LICENSE.txt", "pythonw.exe"):
            shutil.copy2(f, rt / f.name)
    shutil.copytree(base / "DLLs", rt / "DLLs", ignore=shutil.ignore_patterns("_test*", "*.ico", "_tkinter*", "tcl*", "tk*", "zlib1.dll"))
    shutil.copytree(base / "Lib", rt / "Lib", ignore=lambda d, names: [n for n in names if n in LIB_OUT or n in ("test", "tests")])
    site = Path(sys.prefix) / "Lib" / "site-packages"
    shutil.copytree(site, rt / "site-packages", ignore=lambda d, names: [n for n in names if n in ("__pycache__", "tests", "pyinstaller") or n == "f2py" and Path(d).name == "numpy" or Path(d) == site and n.lower().startswith(PKG_OUT)])
    dll = next(p for p in rt.glob("python3??.dll"))
    (rt / (dll.stem + "._pth")).write_text(f"{dll.stem}.zip\nDLLs\npackages.zip\nsite-packages\n..\\app\n", encoding="utf-8")   # (the only places Python looks in: nothing of another Python on the PC gets in)
    app.mkdir()
    for f in CODE + PAGES:
        shutil.copy2(ROOT / f, app / f)
    shutil.copy2(ROOT / "starter" / "start.py", app / "start.py")
    shutil.copytree(ROOT / "assets", app / "assets")
    shutil.copy2(ROOT / "dlc_src" / "visuals" / "title2.png", app / "assets" / "title2.png")
    # compiled in advance, so the first start is as quick as the next ones
    for d in ("Lib", "site-packages"):   # (type hints and notes for programmers are not needed to run)
        for f in list((rt / d).rglob("*")):
            if f.is_file() and (f.suffix in (".pyi", ".typed", ".pxd", ".h", ".c", ".lib") or f.parent.name.endswith(".dist-info") and "licen" not in f.name.lower() and f.name not in ("METADATA", "entry_points.txt")):
                f.unlink()
    ok = compileall.compile_dir(rt / "Lib", quiet=2, workers=0, legacy=True, stripdir=str(out), invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    ok = compileall.compile_dir(rt / "site-packages", quiet=2, workers=0, legacy=False, stripdir=str(out), invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH) and ok
    if not compileall.compile_dir(app, quiet=1, stripdir=str(out), invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH):
        raise SystemExit("the code of the player does not compile")
    lib = rt / f"{dll.stem}.zip"
    for f in (rt / "Lib").rglob("*.py"):
        f.unlink()   # (the compiled file next to it is used; the source of the official library is on python.org)
    zip_code(rt / "Lib", lib)
    code = rt / "packages.zip"
    for p in sorted((rt / "site-packages").iterdir()):
        if p.is_dir() and not p.name.endswith((".dist-info", ".libs")) and p.name != "__pycache__" and (pure(p) or p.name in ZIP_OK):
            for f in p.rglob("*.pyc"):   # (inside a zip the compiled file lies next to the source)
                f.replace(f.parent.parent / (f.name.split(".")[0] + ".pyc"))
            for d in sorted(p.rglob("__pycache__"), reverse=True):
                d.rmdir()
            zip_code(p, code)
    shutil.copy2(ROOT / "logo.ico", out / "logo.ico")
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"{VERSION}: {out}  {size / 1e6:.0f} MB, {sum(1 for f in out.rglob('*') if f.is_file())} files")


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
