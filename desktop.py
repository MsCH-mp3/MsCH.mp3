"""
MsCH.mp3 as a desktop app: the Flask server runs in a background thread and
the player opens in a native window (pywebview) instead of a browser tab.

Run:  python desktop.py      (or build "MsCH.exe" with build.bat)
"""
import ctypes
import ctypes.wintypes
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import webview

import app as mm

URL = f"http://127.0.0.1:{mm.PORT}"
TITLE = "MsCH.mp3"
ICON = mm.RES_DIR / "logo.ico"
OWN_PY = str(sys.executable).replace("%", "%%").replace("'", "''") if getattr(sys, "frozen", False) else "-"   # (the Python inside our own folder: never another one)
OWN_ICON = mm.APP_DIR / "appicon.ico"   # the icon in the look chosen in Settings (made by the page)


def icon_now():
    return OWN_ICON if OWN_ICON.is_file() else ICON


def taskbar_identity(tries=80):
    """Windows would call the window "Python" when it is pinned to the taskbar: tell it the name, the icon and how to open the player again."""
    if os.name != "nt" or not getattr(sys, "msch_open", ""):
        return

    class Guid(ctypes.Structure):
        _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    class Key(ctypes.Structure):
        _fields_ = [("id", Guid), ("pid", ctypes.c_uint32)]

    class Value(ctypes.Structure):   # a PROPVARIANT that holds a text
        _fields_ = [("vt", ctypes.c_uint16), ("r", ctypes.c_uint16 * 3), ("text", ctypes.c_wchar_p), ("more", ctypes.c_void_p)]
    h = None
    for _ in range(tries):
        h = find_hwnd(TITLE)
        if h:
            break
        time.sleep(.25)
    if not h:
        return
    try:
        ctypes.windll.ole32.CoInitializeEx(None, 0)
        iid = Guid(0x886D8EEB, 0x8CF2, 0x4446, (ctypes.c_ubyte * 8)(0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99))
        store = ctypes.c_void_p()
        get = ctypes.windll.shell32.SHGetPropertyStoreForWindow
        get.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        if get(h, ctypes.byref(iid), ctypes.byref(store)) or not store:
            return
        table = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        put = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(table[6])
        fmt = Guid(0x9F4C2855, 0x9F79, 0x4B39, (ctypes.c_ubyte * 8)(0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3))
        for pid, text in ((2, sys.msch_open), (4, TITLE), (3, f"{icon_now()},0"), (5, "Renderr.MsCH.mp3")):   # RelaunchCommand, name, icon, ID (last)
            put(store, ctypes.byref(Key(fmt, pid)), ctypes.byref(Value(31, (ctypes.c_uint16 * 3)(), text, None)))
        ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(table[7])(store)   # Commit
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(store)   # Release
    except Exception as e:  # noqa: BLE001
        print("taskbar:", e)


def update_ytdlp():
    """Best effort: grab a newer yt-dlp when running from source (a packaged exe cannot pip install)."""
    if getattr(sys, "frozen", False):
        return
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-U", "yt-dlp", "-q"],
                       timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        pass


def show_error(msg):
    print(msg)
    if os.name == "nt":
        ctypes.windll.user32.MessageBoxW(None, msg, TITLE, 0x10)


def focus_existing_window():
    """Bring the open app window forward; if there is none (an old server owns the port), open a browser tab."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, TITLE)
        if hwnd:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        pass
    return False


def ask_running_copy_to_show():
    """The copy that already runs (maybe waiting in the background with no window) brings its window out."""
    try:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)   # (this new start may hand the front over)
        req = urllib.request.Request(URL + "/api/app/show", data=b"{}", method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5) as r:
            return json.load(r).get("ok") is True
    except Exception:  # noqa: BLE001
        return False


def another_start():
    """Two starts at the same moment (Windows starts it just as you click): the second one waits for the first one's server."""
    if os.name != "nt":
        return False
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    handle = k.CreateMutexW(None, False, f"MsCH.mp3-start-{mm.PORT}")
    globals()["_mutex"] = handle   # (kept until this program ends)
    return ctypes.get_last_error() == 183   # it exists already


def tray_start(api):
    """The icon by the clock while the app may wait in the background: open it, or quit it completely."""
    try:
        import clr
        clr.AddReference("System.Windows.Forms")
        clr.AddReference("System.Drawing")
        from System.Threading import ApartmentState, Thread, ThreadStart
        from System.Windows.Forms import Application, ContextMenuStrip, MouseButtons, NotifyIcon, Timer
        from System.Drawing import Icon, SystemIcons

        def run():
            icon = NotifyIcon()
            icon.Icon = Icon(str(icon_now())) if icon_now().exists() else SystemIcons.Application
            icon.Text = TITLE
            menu = ContextMenuStrip()
            menu.Items.Add("Open " + TITLE).Click += lambda s, e: threading.Thread(target=api.show_app, daemon=True).start()
            menu.Items.Add("Quit completely").Click += lambda s, e: threading.Thread(target=api.quit_app, daemon=True).start()
            icon.ContextMenuStrip = menu

            def clicked(s, e):
                if e.Button == MouseButtons.Left:
                    threading.Thread(target=api.show_app, daemon=True).start()
            icon.MouseClick += clicked
            timer = Timer()
            timer.Interval = 1500

            def tick(s, e):
                want = (mm.bg_enabled() or api._hidden) and not api._quitting
                if bool(icon.Visible) != want:
                    icon.Visible = want
            timer.Tick += tick
            timer.Start()
            api._tray = icon
            tick(None, None)
            Application.Run()
        t = Thread(ThreadStart(run))
        t.IsBackground = True
        t.SetApartmentState(ApartmentState.STA)
        t.Start()
    except Exception:  # noqa: BLE001
        import traceback; traceback.print_exc()


def stop_old_copy():
    """An earlier MsCH.mp3 keeps the port but has no window: stop it (only a process named MsCH.mp3) so this launch can start normally."""
    ps = ("$c=Get-NetTCPConnection -LocalPort %d -State Listen -EA 0|Select-Object -First 1;"
          "if($c){$p=Get-Process -Id $c.OwningProcess -EA 0;if($p -and ($p.ProcessName -in 'MsCH','MsCH.'+'COM' -or $p.Path -eq '%s')){Stop-Process -Id $p.Id -Force;'ok'}else{'other'}}else{'none'}") % (mm.PORT, OWN_PY)
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=20,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    except Exception:
        return False
    if out != "ok":
        return False
    for _ in range(25):
        if not mm.already_running():
            return True
        time.sleep(0.2)
    return False


def clear_web_cache():
    """Settings > Cache asks for this; the window's cache can only be deleted while it is closed."""
    if not mm.CLEAR_FLAG.exists():
        return
    for p in mm.web_cache_paths():
        shutil.rmtree(p, ignore_errors=True)
    try:
        mm.CLEAR_FLAG.unlink()
    except OSError:
        pass


def clean_stale_unpacks():
    """A one-file build unpacks itself into Temp\\_MEIxxxxx (about 140 MB) and removes it on exit. A hard close leaves it behind (it had piled up to 3 GB):
    delete the old ones of this app. Only called by the first instance, so no running copy loses its files."""
    import tempfile
    from pathlib import Path
    cur = str(getattr(sys, "_MEIPASS", ""))
    try:
        for d in Path(tempfile.gettempdir()).glob("_MEI*"):
            if d.is_dir() and str(d) != cur and (d / "guest.html").exists() and (d / "index.html").exists():
                shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


def trim_caches():
    """Keeps the cache folders from growing for ever: the window's own cache is deleted when it is over 150 MB (settings and playlists are not in it),
    the karaoke cache keeps its newest 250 MB."""
    try:
        if sum(mm.dir_size(p) for p in mm.web_cache_paths()) > 150 * 1024 * 1024:   # (the window is open now: it is deleted at the next start)
            mm.CLEAR_FLAG.write_text("1")
    except Exception:  # noqa: BLE001
        pass
    try:
        files = [f for f in mm.KAR_DIR.rglob("*") if f.is_file()]
        total = sum(f.stat().st_size for f in files)
        limit = 250 * 1024 * 1024
        if total > limit:
            for f in sorted(files, key=lambda x: x.stat().st_atime):
                if total <= limit:
                    break
                try:
                    total -= f.stat().st_size
                    f.unlink()
                except OSError:
                    pass
            for d in sorted((x for x in mm.KAR_DIR.rglob("*") if x.is_dir()), key=lambda x: -len(x.parts)):
                try:
                    d.rmdir()   # only empty folders
                except OSError:
                    pass
    except Exception:  # noqa: BLE001
        pass


def lean(win, low):
    """While the app waits in the background it keeps as little as it can: WebView2 drops its caches (memory target Low)
    and Windows takes back the unused pages of this process. When the window shows again everything is Normal at once."""
    try:
        import System  # pythonnet, there with pywebview on Windows
        form = win.native
        wv = form.browser.webview

        def go():
            core = wv.CoreWebView2
            if core is not None:
                core.MemoryUsageTargetLevel = getattr(core.MemoryUsageTargetLevel.__class__, "Low" if low else "Normal")
        form.Invoke(System.Action(go))
    except Exception:  # noqa: BLE001
        pass
    if low:
        import gc
        gc.collect()
        try:
            ctypes.windll.psapi.EmptyWorkingSet(ctypes.windll.kernel32.GetCurrentProcess())
        except Exception:  # noqa: BLE001
            pass


def wait_for_server(timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        if mm.already_running():
            return True
        time.sleep(0.2)
    return False

# ---- windows that must never disturb a game: the song-intro banner is shown with plain Windows calls
# (no activation, no taskbar button, topmost) and not at all while a full-screen game or app is running.
_u32 = ctypes.windll.user32
HWND_TOPMOST, SWP_NOACTIVATE, SWP_SHOWWINDOW = -1, 0x0010, 0x0040
GWL_EXSTYLE, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW = -20, 0x08000000, 0x00000080


def find_hwnd(title):
    found = []
    proto = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def each(h, _):
        buf = ctypes.create_unicode_buffer(256)
        _u32.GetWindowTextW(ctypes.c_void_p(h), buf, 256)
        if buf.value == title:
            found.append(h)
        return True
    _u32.EnumWindows(proto(each), 0)
    return found[0] if found else None


def quiet_window(h):
    """Never takes focus from what you are doing, and has no taskbar button."""
    _u32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    _u32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _u32.GetWindowLongPtrW.restype = ctypes.c_void_p
    old = _u32.GetWindowLongPtrW(ctypes.c_void_p(h), GWL_EXSTYLE) or 0
    _u32.SetWindowLongPtrW(ctypes.c_void_p(h), GWL_EXSTYLE, ctypes.c_void_p(old | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW))


def put(h, x, y, w, hh):
    _u32.SetWindowPos(ctypes.c_void_p(h), ctypes.c_void_p(HWND_TOPMOST), int(x), int(y), int(w), int(hh), SWP_NOACTIVATE | SWP_SHOWWINDOW)


def hide_hwnd(h):
    _u32.ShowWindow(ctypes.c_void_p(h), 0)


def screen_px():
    return _u32.GetSystemMetrics(0), _u32.GetSystemMetrics(1)


def scale_of(h):
    try:
        return max(1.0, _u32.GetDpiForWindow(ctypes.c_void_p(h)) / 96)
    except Exception:  # noqa: BLE001
        return 1.0


def busy_with_a_game():
    """A full-screen game or app (or a presentation) is running: do not pop anything over it."""
    if os.environ.get("MM_ALWAYS_SHOW"):  # for testing only
        return False
    try:
        state = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0:
            return state.value in (1, 2, 3, 4)   # screen saver or locked, busy full screen, Direct3D full screen, presentation mode
    except Exception:  # noqa: BLE001
        pass
    return False


# ---- the in-game overlay (like the Steam overlay): a hotkey dims the game and shows MsCH.mp3's remote on top of it
HOTKEYS = {"ctrl+shift+m": (0x0004 | 0x0002, 0x4D), "ctrl+alt+m": (0x0001 | 0x0002, 0x4D), "ctrl+alt+o": (0x0001 | 0x0002, 0x4F), "ctrl+shift+o": (0x0004 | 0x0002, 0x4F),
           "ctrl+alt+p": (0x0001 | 0x0002, 0x50), "ctrl+shift+f9": (0x0004 | 0x0002, 0x78), "ctrl+alt+space": (0x0001 | 0x0002, 0x20), "ctrl+shift+space": (0x0004 | 0x0002, 0x20),
           "f10": (0, 0x79), "ctrl+f10": (0x0002, 0x79)}
WM_HOTKEY, WM_APP_HK = 0x0312, 0x8001
WS_EX_LAYERED, LWA_COLORKEY, LWA_ALPHA = 0x00080000, 0x1, 0x2
KEY_GRAY = 0x00F0F0F0   # the colour of an empty window (Windows "control" grey): every pixel of it becomes see-through and click-through


def see_through(h):
    """The empty parts of the window show what is behind it (the game); only what the page draws stays."""
    _u32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    _u32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _u32.GetWindowLongPtrW.restype = ctypes.c_void_p
    old = _u32.GetWindowLongPtrW(ctypes.c_void_p(h), GWL_EXSTYLE) or 0
    _u32.SetWindowLongPtrW(ctypes.c_void_p(h), GWL_EXSTYLE, ctypes.c_void_p(old | WS_EX_LAYERED))
    _u32.SetLayeredWindowAttributes(ctypes.c_void_p(h), KEY_GRAY, 255, LWA_COLORKEY)   # empty = glass; the panels stay solid


def plain_window(h):
    """No Windows backdrop (Mica), no rounded corners, no border and no opening animation: only what the page draws."""
    dwm = ctypes.windll.dwmapi
    dwm.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    for attr, value in ((38, 1), (33, 1), (34, -2), (3, 1)):
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(h), attr, ctypes.byref(ctypes.c_int(value)), 4)


def cut_window(h, polys):
    """The window exists only inside these outlines (points in screen pixels from its corner): everywhere else you see, and click, what is under it."""
    gdi = ctypes.windll.gdi32
    for f in (gdi.CreateRectRgn, gdi.CreatePolygonRgn):
        f.restype = ctypes.c_void_p
    gdi.CombineRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    gdi.DeleteObject.argtypes = [ctypes.c_void_p]
    _u32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    whole = gdi.CreateRectRgn(0, 0, 0, 0)
    for p in list(polys or [])[:220]:
        if len(p) < 3 or len(p) > 80:
            continue
        pts = (ctypes.wintypes.POINT * len(p))(*[(int(x), int(y)) for x, y in p])
        part = gdi.CreatePolygonRgn(pts, len(p), 2)
        if part:
            gdi.CombineRgn(whole, whole, part, 2)
            gdi.DeleteObject(part)
    _u32.SetWindowRgn(ctypes.c_void_p(h), whole, 1)   # (Windows owns the region from here on)


class DimWindow:
    """A plain Windows window painted black and made half see-through: the dark layer behind the overlay (the game stays visible, darker).
    It has its own thread, because every window needs a message loop. Clicks go straight through it."""

    def __init__(self):
        self.h = None
        self._ready = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(3)

    def _run(self):
        u = _u32
        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)

        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("style", ctypes.c_uint), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", ctypes.c_void_p), ("hIcon", ctypes.c_void_p), ("hCursor", ctypes.c_void_p), ("hbrBackground", ctypes.c_void_p),
                        ("lpszMenuName", ctypes.c_wchar_p), ("lpszClassName", ctypes.c_wchar_p), ("hIconSm", ctypes.c_void_p)]
        u.DefWindowProcW.restype = ctypes.c_ssize_t
        u.DefWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        self._proc = WNDPROC(lambda h, m, w, l: u.DefWindowProcW(h, m, w, l))   # (kept on self: it must not be garbage collected)
        ctypes.windll.gdi32.GetStockObject.restype = ctypes.c_void_p
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._proc
        wc.hbrBackground = ctypes.windll.gdi32.GetStockObject(4)   # the black brush
        wc.lpszClassName = "MsCHDimLayer"
        u.RegisterClassExW(ctypes.byref(wc))
        u.CreateWindowExW.restype = ctypes.c_void_p
        u.CreateWindowExW.argtypes = [ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        # layered | topmost | tool window (no taskbar button) | no activation | click-through ; a plain popup window with a black background
        ex = 0x00080000 | 0x00000008 | 0x00000080 | 0x08000000 | 0x00000020
        self.h = u.CreateWindowExW(ex, "MsCHDimLayer", "", 0x80000000, 0, 0, 1, 1, None, None, None, None)
        self._ready.set()
        msg = ctypes.wintypes.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            u.TranslateMessage(ctypes.byref(msg))
            u.DispatchMessageW(ctypes.byref(msg))

    def show(self, alpha, sw, sh):
        if self.h:
            _u32.SetLayeredWindowAttributes(ctypes.c_void_p(self.h), 0, int(alpha), LWA_ALPHA)
            put(self.h, 0, 0, sw, sh)

    def hide(self):
        if self.h:
            hide_hwnd(self.h)


class Api:
    """What the page can ask the app to do (window.pywebview.api.*)."""
    _mini = None
    _ov = None
    _ov_vis = False
    _hk = "ctrl+shift+m"
    _hk_tid = None
    _mk = {}          # your own global shortcuts: action -> "ctrl+alt+right"
    _mk_tid = None
    _mk_res = {}

    _hk_active = ""

    _dim = None
    _ovn = None
    _geo = None
    OV_MIN = {"remote": (340, 400), "np": (260, 100)}

    def _overlay_default_geo(self):
        s = max(1.0, _u32.GetDpiForSystem() / 96)
        sw, sh = screen_px()
        rw, rh = int(500 * s), min(int(860 * s), int(sh - 110 * s))
        return {"remote": [sw - rw - int(56 * s), int(50 * s), rw, rh], "np": [int(56 * s), int(50 * s), int(380 * s), int(150 * s)]}

    def _geo_file(self):
        return mm.APP_DIR / "overlay.json"

    def _load_geo(self):
        geo = self._overlay_default_geo()
        try:
            saved = json.loads(self._geo_file().read_text(encoding="utf-8"))
            sw, sh = screen_px()
            for k in geo:
                g = saved.get(k)
                if isinstance(g, list) and len(g) == 4 and all(isinstance(v, int) for v in g) and 0 <= g[0] < sw - 60 and 0 <= g[1] < sh - 40 and g[2] > 200 and g[3] > 60:
                    geo[k] = g
        except (OSError, ValueError):
            pass
        return geo

    def _overlay_make(self):
        """Like the Steam overlay: a half see-through dark layer over the screen (a plain Windows window) and, on top of it, small windows
        (the remote, the now-playing card) that you can move and resize."""
        s = max(1.0, _u32.GetDpiForSystem() / 96)
        if self._dim is None:
            self._dim = DimWindow()
        self._geo = self._load_geo()
        self._ovn = {}
        for name, title, path in (("remote", f"{TITLE} Overlay", "/overlay?w=remote"), ("np", f"{TITLE} Overlay Now", "/overlay?w=np")):
            g = self._geo[name]
            w = webview.create_window(title, URL + path, width=int(g[2] / s), height=int(g[3] / s), x=-4000, y=-4000, frameless=True, on_top=True,
                                      resizable=False, easy_drag=False, js_api=self, focus=(name == "remote"))
            self._ovn[name] = title
            if name == "remote":
                self._ov = w
                w.events.closed += lambda: setattr(self, "_ov", None)

        def settle():   # (the windows need a moment to exist before Windows can be asked about them)
            for _ in range(60):
                time.sleep(.2)
                if all(find_hwnd(t) for t in self._ovn.values()):
                    break
            self._place_overlay(True)
        threading.Thread(target=settle, daemon=True).start()

    def _place_overlay(self, show):
        hs = {k: find_hwnd(t) for k, t in (self._ovn or {}).items()}
        if not hs.get("remote"):
            return
        if show:
            sw, sh = screen_px()
            if self._dim:
                self._dim.show(105, sw, sh)    # the dark layer first, the windows on top of it
            for k, h in hs.items():
                if h:
                    put(h, *self._geo[k])
            try:
                _u32.SetForegroundWindow(ctypes.c_void_p(hs["remote"]))
            except Exception:  # noqa: BLE001
                pass
        else:
            for h in hs.values():
                if h:
                    hide_hwnd(h)
            if self._dim:
                self._dim.hide()

    def ov_move(self, name, dx, dy):
        g = self._geo and self._geo.get(name)
        h = find_hwnd(self._ovn.get(name, ""))
        if g and h:
            sw, sh = screen_px()
            g[0] = int(max(-g[2] + 80, min(sw - 80, g[0] + dx)))
            g[1] = int(max(0, min(sh - 40, g[1] + dy)))
            put(h, *g)
        return True

    def ov_resize(self, name, dx, dy):
        g = self._geo and self._geo.get(name)
        h = find_hwnd(self._ovn.get(name, ""))
        if g and h:
            mw, mh = self.OV_MIN.get(name, (200, 80))
            s = max(1.0, _u32.GetDpiForSystem() / 96)
            g[2] = int(max(mw * s, g[2] + dx))
            g[3] = int(max(mh * s, g[3] + dy))
            put(h, *g)
        return True

    def overlay_save(self):
        try:
            self._geo_file().write_text(json.dumps(self._geo), encoding="utf-8")
        except OSError:
            pass
        return True

    def overlay_toggle(self):
        """Show or hide the overlay (the game stays visible, a little darker, with the windows floating over it)."""
        try:
            if self._ov is None or not self._ovn:
                self._overlay_make()
                self._ov_vis = True
                return True
            self._ov_vis = not self._ov_vis
            self._place_overlay(self._ov_vis)
        except Exception:  # noqa: BLE001
            import traceback; traceback.print_exc()
            self._ov = None
            self._ovn = None
            self._ov_vis = False
        return self._ov_vis

    def overlay_close(self):
        if self._ov is not None and self._ov_vis:
            self._ov_vis = False
            self._place_overlay(False)
        return True

    _fs = False

    def set_fullscreen(self, on):
        """The video window's full screen mode: the whole app window goes full screen (and back)."""
        try:
            on = bool(on)
            if on != self._fs and webview.windows:
                webview.windows[0].toggle_fullscreen()
                self._fs = on
        except Exception:  # noqa: BLE001
            pass
        return self._fs

    def set_icon(self, pics):
        """The icon of the window, the taskbar and the tray. pics: [[size, png in base64]] from the page; None: the usual icon."""
        import base64
        import struct
        try:
            if pics:
                got = []
                for size, b in list(pics)[:8]:
                    raw = base64.b64decode(str(b)[:900000], validate=True)
                    if int(size) not in (16, 24, 32, 48, 64, 256) or raw[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", raw[16:24]) != (int(size), int(size)):
                        return False
                    got.append((int(size), raw))
                head, at = struct.pack("<HHH", 0, 1, len(got)), 6 + 16 * len(got)
                for size, raw in got:
                    head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(raw), at)
                    at += len(raw)
                tmp = OWN_ICON.with_suffix(".tmp")
                tmp.write_bytes(head + b"".join(raw for _, raw in got))
                os.replace(tmp, OWN_ICON)
            elif OWN_ICON.is_file():
                OWN_ICON.unlink()
            else:
                return True
            f, h = str(icon_now()), find_hwnd(TITLE)
            _u32.LoadImageW.restype = ctypes.c_void_p
            if h:
                for big, px in ((1, 32), (0, 16)):   # WM_SETICON
                    ic = _u32.LoadImageW(None, ctypes.c_wchar_p(f), 1, px, px, 0x10)
                    if ic:
                        _u32.SendMessageW(ctypes.c_void_p(h), 0x80, ctypes.c_void_p(big), ctypes.c_void_p(ic))
            if self._tray is not None:
                from System.Drawing import Icon
                self._tray.Icon = Icon(f)
            return True
        except Exception:  # noqa: BLE001
            import traceback; traceback.print_exc()
            return False

    def icon_shortcut(self):
        """The shortcuts of this app on the desktop get the chosen icon (only those that open this very program)."""
        if not getattr(sys, "frozen", False):
            return False
        exe, ico = sys.executable.replace("'", "''"), str(icon_now()).replace("'", "''")
        ps = ("$w = New-Object -ComObject WScript.Shell; $n = 0; foreach($d in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('StartMenu')) { "
              "Get-ChildItem -LiteralPath $d -Filter *.lnk -Recurse -ErrorAction SilentlyContinue | % { $s = $w.CreateShortcut($_.FullName); "
              f"if($s.TargetPath -eq '{exe}') {{ $s.IconLocation = '{ico},0'; $s.Save(); $n++ }} }} }}; $n")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=25, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return int((r.stdout or "0").strip() or 0) > 0
        except Exception:  # noqa: BLE001
            return False

    def toggle_fullscreen(self):
        """F11: the whole app window goes full screen (and back)."""
        return self.set_fullscreen(not self._fs)

    def get_hotkey(self):
        """The key that really works (the chosen one can be taken by another program)."""
        return self._hk_active or self._hk

    def set_hotkey(self, code):
        """Settings > Game overlay picks the key."""
        code = str(code or "").lower()
        if code in HOTKEYS:
            self._hk = code
            if self._hk_tid:
                ctypes.windll.user32.PostThreadMessageW(self._hk_tid, WM_APP_HK, 0, 0)
                time.sleep(.15)
        return self._hk_active or self._hk

    def save_file(self, name, text):
        """A real "Save as" window (backups, M3U playlists). Returns the path, or "" when it was cancelled."""
        try:
            kind = getattr(getattr(webview, "FileDialog", None), "SAVE", None) or webview.SAVE_DIALOG
            r = self._main.create_file_dialog(kind, save_filename=str(name)[:80])
            if not r:
                return ""
            path = r if isinstance(r, str) else r[0]
            Path(path).write_text(str(text), encoding="utf-8")
            return str(path)
        except Exception as e:  # noqa: BLE001
            print("save_file:", e)
            return ""

    def set_media_keys(self, mapping):
        """Settings > Shortcuts: global keys that work even when MsCH.mp3 is in the background. Returns {action: true/false} (false = taken or not valid)."""
        self._mk = {str(k)[:20]: str(v)[:40].lower() for k, v in (mapping or {}).items() if isinstance(v, str) and v}
        if self._mk_tid:
            ctypes.windll.user32.PostThreadMessageW(self._mk_tid, WM_APP_HK, 0, 0)
            time.sleep(.2)
        return dict(self._mk_res)

    def fire_key(self, action):
        try:
            if self._main:
                self._main.evaluate_js(f"window.mmKey && window.mmKey({json.dumps(action)})")
        except Exception:  # noqa: BLE001
            pass

    def open_mini(self):
        """The little player window: only the current song, the next one, and all the buttons."""
        if self._mini is not None:
            try:
                self._mini.restore()
                return True
            except Exception:  # noqa: BLE001  (it was closed meanwhile)
                self._mini = None
        self._mini = webview.create_window(f"{TITLE} Mini", URL + "/mini", width=360, height=470, min_size=(280, 150), on_top=True)
        self._mini.events.closed += lambda: setattr(self, "_mini", None)
        return True

    def restart_app(self):
        """Close MsCH.mp3 and open it again (after an add-on was added or removed). A helper starts the new copy once this one is gone."""
        if getattr(sys, "frozen", False):
            launch = 'start "" ' + getattr(sys, "msch_open", f'"{sys.executable}"')
        else:
            launch = f'start "" "{sys.executable}" "{Path(__file__).resolve()}"'
        env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI") and k != "_MEIPASS2"}
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"   # (the new copy unpacks itself again instead of borrowing this one's folder)
        self._quitting = True   # (this close is a real one, never "into the background")
        # (one plain string, so Windows does not re-quote it: cmd removes the outer quotes and runs the rest as written)
        subprocess.Popen(f'cmd /c "ping -n 5 127.0.0.1 >nul & {launch}"', creationflags=0x00000008 | 0x08000000, close_fds=True,
                         cwd=str(mm.APP_DIR), env=env)
        threading.Timer(.6, lambda: self._main and self._main.destroy()).start()
        threading.Timer(3.0, lambda: (mm.tunnel_stop(), os._exit(0))).start()   # (if closing the window is not enough)
        return True

    def _grab(self, attr, title):
        h = find_hwnd(title)
        if h:
            quiet_window(h); setattr(self, attr, h)
        return h

    _main = None
    _hidden = False      # the window is closed, the app waits in the background
    _blank = False       # the page itself was unloaded while hidden (it comes back from its saved place when shown)
    _quitting = False
    _tray = None

    def show_app(self):
        w = self._main
        if w is None or self._quitting:
            return False
        try:
            was, self._hidden = self._hidden, False
            reload = was and self._blank
            if was:
                lean(w, False)
                if reload:   # the page was unloaded in the background: it loads again and goes back to where it was
                    self._blank = False
                    w.load_url(URL)
                w.show()
            h = find_hwnd(TITLE)
            if h:
                if _u32.IsIconic(ctypes.c_void_p(h)):
                    _u32.ShowWindow(ctypes.c_void_p(h), 9)
                _u32.SetForegroundWindow(ctypes.c_void_p(h))
            if was and not reload:
                w.evaluate_js("window.appShown && appShown()")
        except Exception:  # noqa: BLE001
            import traceback; traceback.print_exc()
            return False
        return True

    def go_background(self):
        """The window was closed while "wait in the background" is on: hide it, stop the music, end a Jam (nothing stays open to others)."""
        try:
            self._main.hide()
            self._hidden = True
            self._main.evaluate_js("window.appHidden && appHidden()")   # (it also saves what was on screen)
            self._main.load_url("about:blank")   # then the whole page goes: no timers, no sound, no pictures, no 3D
            self._blank = True
        except Exception:  # noqa: BLE001
            import traceback; traceback.print_exc()
        try:
            mm.sep_stop()   # the voice separation worker (GPU) is started again when it is needed
        except Exception:  # noqa: BLE001
            pass
        self.overlay_close()
        self.intro_hide()
        self.tv_done()
        if self._mini is not None:
            try:
                self._mini.destroy()
            except Exception:  # noqa: BLE001
                pass
        mm.jam_end()
        threading.Timer(2, lambda: self._hidden and lean(self._main, True)).start()   # (after the page has gone)

    def quit_app(self):
        self._quitting = True
        if self._tray is not None:
            try:
                self._tray.Visible = False
            except Exception:  # noqa: BLE001
                pass
        threading.Timer(3.0, lambda: (mm.tunnel_stop(), os._exit(0))).start()   # (if closing the window is not enough)
        if self._main:
            self._main.destroy()
        return True

    # ---- the song intro outside the app: a frameless window that slides the banner in on the desktop
    _introw = None
    _intro_h = None
    _intro_vis = False
    _intro_xy = (0, 0, 0, 0)

    # ---- the "new song" television outside the app: a window over the screen, cut at every moment to the outline of the set
    _tvw = None
    _tv_h = None
    _tv_end = None

    def tv_open(self):
        if self._tvw is not None:
            return True
        s = max(1.0, _u32.GetDpiForSystem() / 96)
        sw, sh = screen_px()
        self._tv_h = None
        self._tvw = webview.create_window(f"{TITLE} TV", URL + "/tvwin", width=int(sw / s), height=int(sh / s) - 1, x=-20000, y=-20000, frameless=True,
                                          on_top=True, resizable=False, focus=False, easy_drag=False, shadow=False, background_color="#101010", js_api=self)
        self._tvw.events.closed += lambda: setattr(self, "_tvw", None)

        def settle():
            for _ in range(50):
                time.sleep(.2)
                h = find_hwnd(f"{TITLE} TV")
                if h:
                    break
            else:
                return
            time.sleep(2.5)   # (the page inside needs a moment)
            quiet_window(h)
            plain_window(h)
            cut_window(h, [])
            hide_hwnd(h)
            self._tv_h = h
        threading.Thread(target=settle, daemon=True).start()
        return True

    def tv_close(self):
        w, self._tvw, self._tv_h = self._tvw, None, None
        if w is not None:
            try:
                w.destroy()
            except Exception:  # noqa: BLE001
                pass
        return True

    def tv_play(self, payload):
        """The main page says which song and where; the TV page draws it and keeps telling us the outline."""
        if self._tvw is None:
            self.tv_open()
        h = self._tv_h
        if not h or busy_with_a_game():
            return False
        try:
            plain_window(h)
            cut_window(h, [])
            sw, sh = screen_px()
            put(h, 0, 0, sw, sh - 1)   # (one pixel short: Windows must not take it for a full-screen program)
            self._tvw.evaluate_js(f"tvPlay({json.dumps(payload)})")
        except Exception:  # noqa: BLE001
            import traceback; traceback.print_exc()
            self.tv_done()
            return False
        if self._tv_end:
            self._tv_end.cancel()
        self._tv_end = threading.Timer(10, self.tv_done)   # (whatever happens inside the page, it does not stay)
        self._tv_end.daemon = True
        self._tv_end.start()
        return True

    def tv_shape(self, polys):
        if self._tv_h:
            cut_window(self._tv_h, polys)
        return True

    def tv_done(self):
        if self._tv_h:
            cut_window(self._tv_h, [])
            hide_hwnd(self._tv_h)
        return True

    def intro_open(self):
        if self._introw is not None:
            return True
        self._intro_vis = False
        self._introw = webview.create_window(f"{TITLE} Intro", URL + "/introwin", width=760, height=200, x=-4000, y=-4000, frameless=True,
                                            on_top=True, resizable=False, focus=False, easy_drag=False, js_api=self)
        self._introw.events.closed += lambda: setattr(self, "_introw", None)

        def settle():
            time.sleep(5)
            self._intro_h = find_hwnd(f"{TITLE} Intro")
            if self._intro_h:
                quiet_window(self._intro_h)
                if not self._intro_vis:
                    hide_hwnd(self._intro_h)
        threading.Thread(target=settle, daemon=True).start()
        return True

    def intro_close(self):
        w, self._introw, self._intro_h = self._introw, None, None
        if w is not None:
            try:
                w.destroy()
            except Exception:  # noqa: BLE001
                pass
        return True

    def intro_show(self, payload):
        """The main page sends what to show; the intro page does the layout and then asks us for a place."""
        if self._introw is None or busy_with_a_game():
            return False
        try:
            self._introw.evaluate_js(f"introWinShow({json.dumps(payload)})")
        except Exception:  # noqa: BLE001
            return False
        return True

    def intro_extra(self, text):
        try:
            if self._introw is not None and self._intro_vis:
                self._introw.evaluate_js(f"introWinExtra({json.dumps(str(text))})")
        except Exception:  # noqa: BLE001
            pass
        return True

    def _slide(self, hw, x0, x1, y, wp, hp, secs=.4):
        steps = 12
        for i in range(1, steps + 1):
            k = 1 - (1 - i / steps) ** 3  # ease out
            put(hw, x0 + (x1 - x0) * k, y, wp, hp)
            time.sleep(secs / steps)

    def intro_place(self, w, h, pos):
        """Put the banner's window at its place on the right edge. It slides in from outside the screen the first time."""
        hw = self._intro_h or self._grab('_intro_h', f"{TITLE} Intro")
        if hw is None or busy_with_a_game():
            return False
        try:
            s = scale_of(hw)
            sw, sh = screen_px()
            wp, hp = int(int(w) * s), int(int(h) * s)
            y = max(0, {"top": int(sh * .12), "bottom": sh - hp - int(90 * s)}.get(pos, int(sh * .38)))
            x = max(0, sw - wp)
            self._intro_xy = (x, y, wp, hp)
            if self._intro_vis:  # already on screen (the second line made it taller): just stay
                put(hw, x, y, wp, hp)
                return True
            self._intro_vis = True
            threading.Thread(target=self._slide, args=(hw, sw, x, y, wp, hp), daemon=True).start()
        except Exception:  # noqa: BLE001
            import traceback; traceback.print_exc()
            return False
        return True

    def intro_leave(self):
        hw = self._intro_h
        if hw is None or not self._intro_vis:
            return True
        try:
            x0, y, wp, hp = self._intro_xy
            self._slide(hw, x0, screen_px()[0], y, wp, hp, .3)
        except Exception:  # noqa: BLE001
            pass
        return self.intro_hide()

    def intro_hide(self):
        self._intro_vis = False
        if self._intro_h:
            hide_hwnd(self._intro_h)
        return True


def hotkey_loop(api):
    """One thread owns the global hotkey: it registers it, and shows or hides the overlay when it is pressed."""
    u = ctypes.windll.user32
    msg = ctypes.wintypes.MSG()
    u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)   # makes this thread's message queue
    api._hk_tid = ctypes.windll.kernel32.GetCurrentThreadId()

    def register():
        u.UnregisterHotKey(None, 1)
        order = [api._hk] + [k for k in HOTKEYS if k != api._hk]   # the chosen key; if another program owns it, the next free one
        api._hk_active = ""
        for k in order:
            mod, vk = HOTKEYS[k]
            if u.RegisterHotKey(None, 1, mod | 0x4000, vk):   # (0x4000: no repeat when held)
                api._hk_active = k
                if k != api._hk:
                    print("hotkey busy:", api._hk, "- using", k)
                return
        print("no hotkey could be registered")
    register()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
        if msg.message == WM_HOTKEY:
            api.overlay_toggle()
        elif msg.message == WM_APP_HK:
            register()


VK_NAMES = {"space": 0x20, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "enter": 0x0D, "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
            "insert": 0x2D, "delete": 0x2E, "[": 0xDB, "]": 0xDD, ";": 0xBA, "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF, "-": 0xBD, "=": 0xBB, "`": 0xC0, "\\": 0xDC,
            "mediaplay": 0xB3, "medianext": 0xB0, "mediaprev": 0xB1, "mediastop": 0xB2}


def parse_combo(s):
    """"ctrl+alt+right" -> (modifier bits, virtual key), or None."""
    mod, vk = 0, None
    for part in str(s).lower().split("+"):
        part = part.strip()
        if part in ("ctrl", "control"):
            mod |= 0x0002
        elif part == "alt":
            mod |= 0x0001
        elif part == "shift":
            mod |= 0x0004
        elif part in ("win", "meta"):
            mod |= 0x0008
        elif part in VK_NAMES:
            vk = VK_NAMES[part]
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", part):
            vk = 0x6F + int(part[1:])
        else:
            return None
    if vk is None or (not mod and not (0x70 <= vk <= 0x87 or 0xB0 <= vk <= 0xB3)):   # a plain letter would block typing everywhere
        return None
    return mod, vk


def media_keys_loop(api):
    """One thread owns your global shortcuts (play/pause, next ...) and tells the page which one was pressed."""
    u = ctypes.windll.user32
    msg = ctypes.wintypes.MSG()
    u.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
    api._mk_tid = ctypes.windll.kernel32.GetCurrentThreadId()
    ids = {}

    def register():
        for i in list(ids):
            u.UnregisterHotKey(None, i)
        ids.clear()
        res = {}
        for n, (act, combo) in enumerate(api._mk.items(), start=20):
            p = parse_combo(combo)
            ok = bool(p and u.RegisterHotKey(None, n, p[0] | 0x4000, p[1]))
            if ok:
                ids[n] = act
            res[act] = ok
        api._mk_res = res
    register()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
        if msg.message == WM_HOTKEY:
            act = ids.get(msg.wParam)
            if act:
                api.fire_key(act)
        elif msg.message == WM_APP_HK:
            register()


def main():
    if mm.BG_REMOVED:   # starting with Windows was removed: an old Run entry is taken away, and a start from it does nothing
        try:
            if mm.bg_enabled():
                mm.bg_set(False)
        except Exception:  # noqa: BLE001
            pass
        if "--background" in sys.argv:
            return
    background = "--background" in sys.argv   # Windows started us: load everything, show nothing yet
    if another_start() and not mm.already_running():
        wait_for_server()
    if mm.already_running():  # second launch: just bring the first window forward
        if background or ask_running_copy_to_show() or focus_existing_window():
            return
        # no window, but something holds the port (an old copy still running in the background): offer to restart it, never open a browser
        if os.name != "nt" or ctypes.windll.user32.MessageBoxW(None, "MsCH.mp3 is still running in the background without a window.\n\nRestart it now?", TITLE, 0x24) != 6 or not stop_old_copy():
            show_error("MsCH.mp3 could not open: an old copy is still running. Close it in Task Manager (MsCH) and open the app again.")
            return
    update_ytdlp()
    clear_web_cache()
    threading.Thread(target=trim_caches, daemon=True).start()   # (counting the caches no longer holds up the window)
    threading.Thread(target=clean_stale_unpacks, daemon=True).start()
    mm.first_addons()
    threading.Thread(
        target=lambda: mm.app.run(host="0.0.0.0", port=mm.PORT, debug=False, threaded=True, use_reloader=False),
        daemon=True,
    ).start()
    if not wait_for_server():
        show_error(f"MsCH.mp3 could not start its server on port {mm.PORT}.\nSee mishamp3.log next to the app.")
        os._exit(1)
    threading.Timer(25, mm.voice_wanted).start()
    threading.Thread(target=mm.priority_loop, daemon=True).start()   # Settings > Performance
    api = Api()
    threading.Thread(target=hotkey_loop, args=(api,), daemon=True).start()
    threading.Thread(target=media_keys_loop, args=(api,), daemon=True).start()   # Settings > Shortcuts
    threading.Thread(target=mm.clip_loop, daemon=True).start()   # the link catcher
    api._hidden = background
    api._blank = background   # started with Windows: no page at all until the window is opened
    main_win = webview.create_window(TITLE, "about:blank" if background else URL, width=1100, height=720, min_size=(420, 320), hidden=background, js_api=api, maximized=True)   # (opens across the whole screen, owner)
    api._main = main_win
    mm.APP_HOOKS.update(show=api.show_app, quit=api.quit_app)
    if mm.bg_possible():
        tray_start(api)
    if background:   # started with Windows: wait small until someone opens the window
        threading.Timer(3, lambda: api._hidden and lean(main_win, True)).start()

    def main_closing():   # the X button: with "wait in the background" on, the window only hides
        if api._quitting or not (mm.bg_possible() and mm.bg_enabled()) or _u32.GetSystemMetrics(0x2000):   # (0x2000: Windows is shutting down)
            return None
        threading.Timer(.05, api.go_background).start()
        return False
    main_win.events.closing += main_closing
    if os.environ.get("MM_RESTART_TEST"):   # for testing only: restart the app by itself a few seconds after launch (once)
        flag = mm.APP_DIR / "restart-test.flag"
        if not flag.exists():
            flag.write_text("1")
            threading.Timer(float(os.environ["MM_RESTART_TEST"]), api.restart_app).start()
        else:
            flag.unlink()
    def main_closed():  # closing the main window closes the mini player and the song intro window too
        api._quitting = True
        if api._tray is not None:
            try:
                api._tray.Visible = False
            except Exception:  # noqa: BLE001
                pass
        if api._mini is not None:
            try:
                api._mini.destroy()
            except Exception:  # noqa: BLE001
                pass
        api.intro_close()
        api.tv_close()
        for w in list(webview.windows):
            if w is not main_win:
                try:
                    w.destroy()
                except Exception:  # noqa: BLE001
                    pass
        if api._dim is not None:
            api._dim.hide()
    main_win.events.closed += main_closed
    # the window engine (Edge WebView2) starts a process per window and per job: fewer, lighter ones
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--renderer-process-limit=2 --disable-background-networking --disable-component-update --disable-sync --disable-features=Translate,MediaRouter,OptimizationHints,AutofillServerCommunication")
    # keep the page's saved settings between launches (pywebview forgets them by default)
    webview.settings["ALLOW_DOWNLOADS"] = True   # (pictures and lists the page saves: Windows asks where)
    threading.Thread(target=taskbar_identity, daemon=True).start()
    webview.start(icon=str(icon_now()) if icon_now().exists() else None, private_mode=False,
                  storage_path=str(mm.APP_DIR / "webview_data"))
    mm.tunnel_stop()  # window closed: stop any Jam tunnel, then the server with it
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001  (a windowed exe has no console: show the error instead of dying silently)
        import traceback
        traceback.print_exc()
        show_error(f"MsCH.mp3 failed to open:\n{e}\n\nIf it mentions WebView2, install the Microsoft Edge WebView2 Runtime.")
        os._exit(1)
