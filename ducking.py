"""Lower the music while other programs make sound (Windows only, no extra packages: the Windows audio API through ctypes).

Every program that plays sound has an "audio session" on the default speakers, and every session has a meter. We look at those meters a few
times a second. A program counts as "making sound" when its meter is above a small threshold. The programs of this app itself (the app and the
web view inside it) are ignored, so the music never ducks itself.

Settings (set from Settings > Sound):
    on      switch
    level   how loud the music stays while ducked, in percent (10-90)
    lower   program names (like "discord.exe"): only these make the music quieter. Empty = every program does.
    never   program names that never make the music quieter, even when "lower" is empty.
"""
import ctypes
import os
import sys
import threading
import time
import uuid
from ctypes import wintypes

IS_WIN = sys.platform == "win32"

cfg = {"on": False, "level": 35, "lower": [], "never": []}
state = {"active": False, "progs": [], "ts": 0.0}
known = {}            # exe name -> last time it had an audio session (for the pickers in Settings)
_lock = threading.Lock()
_started = False
THRESHOLD = 0.012     # peak meter value (0-1) above which a program counts as making sound


def configure(c):
    """Takes the settings (from the page) and keeps the clean version."""
    def names(v):
        out = []
        for x in (v if isinstance(v, list) else [])[:40]:
            x = str(x).strip().lower()[:60]
            if x and x not in out:
                out.append(x if x.endswith(".exe") or "." in x else x + ".exe")
        return out
    with _lock:
        cfg["on"] = bool(c.get("on"))
        try:
            cfg["level"] = max(10, min(90, int(c.get("level", 35))))
        except (TypeError, ValueError):
            cfg["level"] = 35
        cfg["lower"] = names(c.get("lower"))
        cfg["never"] = names(c.get("never"))
    start()
    return dict(cfg)


def snapshot():
    with _lock:
        return {"on": cfg["on"], "level": cfg["level"], "lower": list(cfg["lower"]), "never": list(cfg["never"]),
                "active": state["active"] and time.time() - state["ts"] < 2, "progs": list(state["progs"])}


def programs():
    """Programs that have had sound sessions lately (for the pickers): [{name, playing}]."""
    now = time.time()
    with _lock:
        playing = set(state["progs_all"]) if "progs_all" in state else set()
        return sorted(({"name": n, "playing": n in playing} for n, t in known.items() if now - t < 600), key=lambda d: (not d["playing"], d["name"]))


# ---------------------------------------------------------------- the Windows audio API by hand
if IS_WIN:
    ole32 = ctypes.windll.ole32
    kernel32 = ctypes.windll.kernel32

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]

    def guid(s):
        return GUID.from_buffer_copy(uuid.UUID(s).bytes_le)

    CLSID_ENUM = guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
    IID_ENUM = guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
    IID_MGR2 = guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
    IID_CTL2 = guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
    IID_METER = guid("C02216F6-8C67-4B5B-9D00-D008E73E0064")

    def vcall(obj, index, argtypes, *args):
        """Call method number `index` of a COM object (obj is a pointer to the interface)."""
        vt = ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0]
        fn = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)(ctypes.cast(vt, ctypes.POINTER(ctypes.c_void_p))[index])
        return fn(obj, *args)

    def release(obj):
        if obj:
            try:
                vt = ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0]
                ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(ctypes.cast(vt, ctypes.POINTER(ctypes.c_void_p))[2])(obj)
            except Exception:  # noqa: BLE001
                pass

    def query(obj, iid):
        out = ctypes.c_void_p()
        vcall(obj, 0, [ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(iid), ctypes.byref(out))
        return out

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_void_p),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]

    kernel32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]

    def process_table():
        """pid -> (parent pid, exe name) of every running process."""
        snap = kernel32.CreateToolhelp32Snapshot(2, 0)
        table = {}
        if not snap or snap == ctypes.c_void_p(-1).value:
            return table
        pe = PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(pe)
        ok = kernel32.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(pe))
        while ok:
            table[pe.th32ProcessID] = (pe.th32ParentProcessID, pe.szExeFile.lower())
            ok = kernel32.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(pe))
        kernel32.CloseHandle(ctypes.c_void_p(snap))
        return table

    def our_tree(table):
        """This app's process and everything below it (the web view makes its own helper processes)."""
        me = os.getpid()
        kids = {me}
        changed = True
        while changed:
            changed = False
            for pid, (ppid, _) in table.items():
                if ppid in kids and pid not in kids:
                    kids.add(pid)
                    changed = True
        return kids

    def sessions():
        """[(pid, peak 0-1)] of every audio session on the default speakers."""
        out = []
        enum = ctypes.c_void_p()
        ole32.CoCreateInstance(ctypes.byref(CLSID_ENUM), None, 23, ctypes.byref(IID_ENUM), ctypes.byref(enum))
        if not enum:
            return out
        dev = ctypes.c_void_p()
        mgr = ctypes.c_void_p()
        senum = ctypes.c_void_p()
        try:
            vcall(enum, 4, [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)], 0, 1, ctypes.byref(dev))   # eRender, eMultimedia
            vcall(dev, 3, [ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(IID_MGR2), 23, None, ctypes.byref(mgr))
            vcall(mgr, 5, [ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(senum))
            n = ctypes.c_int()
            vcall(senum, 3, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(n))
            for i in range(n.value):
                ctl = ctypes.c_void_p()
                try:
                    vcall(senum, 4, [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)], i, ctypes.byref(ctl))
                    ctl2 = query(ctl, IID_CTL2)
                    meter = query(ctl, IID_METER)
                    pid = wintypes.DWORD()
                    peak = ctypes.c_float()
                    if ctl2:
                        vcall(ctl2, 14, [ctypes.POINTER(wintypes.DWORD)], ctypes.byref(pid))
                    if meter:
                        vcall(meter, 3, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(peak))
                    out.append((pid.value, float(peak.value)))
                    release(ctl2)
                    release(meter)
                except Exception:  # noqa: BLE001
                    pass
                finally:
                    release(ctl)
        finally:
            release(senum)
            release(mgr)
            release(dev)
            release(enum)
        return out


def _loop():
    if not IS_WIN:
        return
    ole32.CoInitializeEx(None, 0)
    table, table_t, tree = {}, 0.0, set()
    while True:
        with _lock:
            on = cfg["on"]
            lower, never = list(cfg["lower"]), list(cfg["never"])
        if not on:
            with _lock:
                state.update(active=False, progs=[], ts=time.time())
            time.sleep(1.0)
            continue
        try:
            now = time.time()
            if now - table_t > 3:
                table = process_table()
                tree = our_tree(table)
                table_t = now
            loud, every = set(), set()
            for pid, peak in sessions():
                if pid == 0 or pid in tree:
                    continue
                name = (table.get(pid) or (0, ""))[1]
                if not name:
                    table = process_table()
                    tree = our_tree(table)
                    table_t = now
                    name = (table.get(pid) or (0, ""))[1]
                if not name:
                    continue
                every.add(name)
                known[name] = now
                if peak > THRESHOLD:
                    loud.add(name)
            hit = sorted(n for n in loud if n not in never and (not lower or n in lower))
            with _lock:
                state.update(active=bool(hit), progs=hit, ts=now, progs_all=sorted(loud))
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.25)


def start():
    global _started
    if _started or not IS_WIN:
        return
    _started = True
    threading.Thread(target=_loop, daemon=True, name="ducking").start()
