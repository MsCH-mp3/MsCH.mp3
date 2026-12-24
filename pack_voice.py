"""Builds the voice engine (add-on "voice"):  .venv312\\Scripts\\python.exe pack_voice.py <out folder>

out\\py\\               the official Python 3.12 (its signed files, unchanged) + onnxruntime, faster-whisper, …
out\\sepworker.py …     the code of the engine, readable
out\\models\\           the speech and voice models
"""
import compileall
import py_compile
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
LIB_OUT = {"site-packages", "test", "tests", "idlelib", "ensurepip", "turtledemo", "lib2to3", "venv", "pydoc_data", "tkinter", "__pycache__"}
PKG_OUT = ("pip", "pyinstaller", "_pyinstaller", "altgraph", "pefile", "peutils", "ordlookup", "pywin32_ctypes", "win32ctypes", "sympy", "mpmath", "isympy", "_distutils_hack", "distutils-precedence", "__pycache__")
MODELS = ["UVR-MDX-NET-Voc_FT.onnx", "w2v_align.onnx", "w2v_vocab.json", "mms_align.onnx", "mms_vocab.json", "whisper-small", "cuda"]


def build(out, models=True):
    if out.exists():
        shutil.rmtree(out)
    py, base = out / "py", Path(sys.base_prefix)
    py.mkdir(parents=True)
    for n in ("python.exe", "python3.dll", "python312.dll", "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt"):
        shutil.copy2(base / n, py / n)
    shutil.copytree(base / "DLLs", py / "DLLs", ignore=shutil.ignore_patterns("_test*", "*.ico", "_tkinter*", "tcl*", "tk*", "_ctypes_test*"))
    shutil.copytree(base / "Lib", py / "Lib", ignore=lambda d, names: [n for n in names if n in LIB_OUT])
    site = Path(sys.prefix) / "Lib" / "site-packages"
    shutil.copytree(site, py / "site-packages", ignore=lambda d, names: [n for n in names if n in ("__pycache__", "tests") or Path(d) == site and n.lower().startswith(PKG_OUT)
                                                                         or Path(d).name == "onnxruntime" and n in ("transformers", "quantization", "tools", "datasets")])
    (py / "python312._pth").write_text("Lib\nDLLs\nsite-packages\n..\n", encoding="utf-8")
    for f in ("sepworker.py", "w2valign.py"):
        shutil.copy2(ROOT / f, out / f)
    for d in ("Lib", "site-packages"):
        compileall.compile_dir(py / d, quiet=2, workers=0, stripdir=str(out), invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    if models:
        (out / "models").mkdir()
        for m in MODELS:
            src = ROOT / "models" / m
            if src.exists():
                (shutil.copytree if src.is_dir() else shutil.copy2)(src, out / "models" / m)
            else:
                print("  model missing, left out:", m)
    print(f"voice engine: {sum(f.stat().st_size for f in out.rglob('*') if f.is_file()) / 1e6:.0f} MB")


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve(), "--no-models" not in sys.argv)
