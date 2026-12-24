"""MsCH.COM installer and uninstaller (one script, two exes: "MsCH.COM Setup.exe" and "Uninstall.exe").

Build with build_installer.bat. Installs for the current user only (no admin needed):
the app goes to %LOCALAPPDATA%\\Programs\\MsCH.COM, with shortcuts and an entry in Windows "Apps".
"""
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import zipfile
from tkinter import filedialog

RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP = "MsCH.COM"
NAME = "MsCH.mp3"   # the name people see; APP above stays the folder / exe / registry name so updates keep finding the installed copy
VERSION = "1.0"
try:
    VERSION = open(os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "version.txt"), encoding="utf-8").read().strip() or VERSION
except OSError:
    pass
EXE = APP + ".exe"
UNINSTALL_EXE = "Uninstall.exe"
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + APP
RUN_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"   # "start with Windows, in the background" (app.py reads and writes the same value)
NO_WINDOW = 0x08000000

PAYLOAD = os.path.join(RES_DIR, "payload")
UNINSTALLING = "--uninstall" in sys.argv or os.path.basename(sys.executable).lower().startswith("uninstall")
UPDATING = not UNINSTALLING and ("--update" in sys.argv or os.path.basename(sys.executable).lower().startswith("update"))   # "Update.exe": the same program as Setup, but it just updates the installed app

# look
BG, PANEL, INK, MUTED, ACCENT, ACCENT2 = "#0b1626", "#10223a", "#e6f1fb", "#8fa8c2", "#19b5e6", "#0a6fa8"


def res(*p):
    return os.path.join(RES_DIR, *p)


def default_dir():
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "Programs", APP)


def run_hidden(args):
    return subprocess.run(args, creationflags=NO_WINDOW, capture_output=True, text=True, errors="replace")


def kill_app():
    run_hidden(["taskkill", "/F", "/IM", EXE])
    run_hidden(["taskkill", "/F", "/IM", "sep.exe"])   # (the voice separation worker the app starts, from dlc\voice)


def set_autostart(exe, on):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_PATH) as k:
        if on:
            winreg.SetValueEx(k, APP, 0, winreg.REG_SZ, f'"{exe}" --background')
        else:
            try:
                winreg.DeleteValue(k, APP)
            except OSError:
                pass


def lnk_script(links, target, icon):
    """PowerShell that creates every shortcut in `links` (name -> folder expression)."""
    lines = ["$w = New-Object -ComObject WScript.Shell"]
    for folder, name in links:
        lines.append(f"$p = Join-Path ({folder}) '{name}.lnk'; $s = $w.CreateShortcut($p); "
                     f"$s.TargetPath = '{target}'; $s.WorkingDirectory = '{os.path.dirname(target)}'; "
                     f"$s.IconLocation = '{icon}'; $s.Description = '{APP}'; $s.Save()")
    return "; ".join(lines)


UPDATE_GIVE = {"visuals", "layout"}   # add-ons that Update gives once to an existing install that never had them
# Add-ons come in two packs. Setup offers only Visual+ (ticked as a whole, each add-on in it can be unticked with the arrow).
# Mechanics+ (FX Studio, Mashup, Karaoke, Rules), experimental add-ons and engines (the "voice" AI separation) are never offered in Setup:
# they are installed inside the app (Settings > App > Add-ons). Their files still go next to the app (add-ons folder) for that.
MECHANICS = {"fx", "mashup", "karaoke", "rules"}   # (for add-on files without a "pack" in their dlc.json)


def pack_of(info):
    p = str(info.get("pack") or "").lower()
    return p if p in ("visual", "mechanics") else ("mechanics" if str(info.get("id", "")) in MECHANICS else "visual")


def find_addons():
    """Add-on files (.mmdlc): the ones inside Setup, and any in an "add-ons" folder next to Setup.exe."""
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    found, seen = [], set()
    for d in (os.path.join(PAYLOAD, "add-ons"), os.path.join(here, "add-ons")):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.lower().endswith(".mmdlc") or f.lower() in seen:
                continue
            p = os.path.join(d, f)
            try:
                with zipfile.ZipFile(p) as z:
                    info = json.loads(z.read("dlc.json").decode("utf-8"))
            except Exception:  # noqa: BLE001
                continue
            seen.add(f.lower())
            pack = pack_of(info)
            found.append({"path": p, "id": str(info.get("id", "")), "name": str(info.get("name") or f)[:40], "mb": os.path.getsize(p) / 1048576, "pack": pack,
                          "requires": [str(r) for r in (info.get("requires") or []) if isinstance(r, str)],
                          "offer": pack == "visual" and not (info.get("experimental") or info.get("hidden") or info.get("engine") or info.get("optional"))})   # (optional: only downloaded inside the app)
    return found


def install_addon(path, target):
    """Unpack one add-on into <target>\\dlc\\<id> (refusing anything that tries to leave that folder)."""
    with zipfile.ZipFile(path) as z:
        pid = str(json.loads(z.read("dlc.json").decode("utf-8")).get("id", ""))
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,29}", pid):
            raise RuntimeError("Bad add-on: " + os.path.basename(path))
        dest = os.path.join(target, "dlc", pid)
        tmp = dest + ".installing"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        root = os.path.realpath(tmp)
        for m in z.infolist():
            d = os.path.realpath(os.path.join(tmp, m.filename))
            if d != root and not d.startswith(root + os.sep):
                raise RuntimeError("Unsafe add-on: " + os.path.basename(path))
        z.extractall(tmp)
    shutil.rmtree(dest, ignore_errors=True)
    os.rename(tmp, dest)


DESKTOP = "[Environment]::GetFolderPath('Desktop')"
STARTMENU = "Join-Path $env:APPDATA 'Microsoft\\Windows\\Start Menu\\Programs'"


def remove_links():
    cmd = ("Remove-Item -Force -ErrorAction SilentlyContinue "
           f"(Join-Path ({DESKTOP}) '{APP}.lnk'), (Join-Path ({STARTMENU}) '{APP}.lnk')")
    run_hidden(["powershell", "-NoProfile", "-Command", cmd])


# ---------------------------------------------------------------- widgets
class Btn(tk.Canvas):
    """A rounded glass button."""

    def __init__(self, master, text, command, primary=False, width=130, height=36):
        super().__init__(master, width=width, height=height, bg=master["bg"], highlightthickness=0, cursor="hand2")
        self.text, self.command, self.primary, self.w, self.h = text, command, primary, width, height
        self.hover = self.down = False
        self.enabled = True
        self.bind("<Enter>", lambda e: self._set(hover=True))
        self.bind("<Leave>", lambda e: self._set(hover=False, down=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(down=True))
        self.bind("<ButtonRelease-1>", self._release)
        self.draw()

    def _set(self, **kw):
        self.__dict__.update(kw)
        self.draw()

    def _release(self, e):
        was = self.down
        self._set(down=False)
        if was and self.enabled and 0 <= e.x <= self.w and 0 <= e.y <= self.h:
            self.command()

    def enable(self, on):
        self.enabled = on
        self.config(cursor="hand2" if on else "arrow")
        self.draw()

    def draw(self):
        self.delete("all")
        r = self.h // 2
        top, bot = (("#4fd6ff", ACCENT2) if self.primary else ("#2a4468", "#16304f"))
        if self.hover and self.enabled:
            top, bot = (("#7fe4ff", "#0c86c6") if self.primary else ("#35557f", "#1d3b60"))
        if not self.enabled:
            top, bot = "#2a3646", "#1b2634"
        for y in range(self.h):   # vertical gradient, clipped to a pill by drawing rows
            t = y / (self.h - 1)
            c = tuple(int(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t) for i in (1, 3, 5) for a, b in [(top, bot)])
            inset = 0 if r <= y <= self.h - r else r - (r ** 2 - (r - y - .5 if y < r else y + .5 - (self.h - r)) ** 2) ** .5
            self.create_line(inset + 1, y, self.w - inset - 1, y, fill="#%02x%02x%02x" % c)
        self.create_line(r, 1, self.w - r, 1, fill="#ffffff" if self.primary else "#6d8bb0")   # highlight on the top edge
        self.create_text(self.w / 2, self.h / 2 + (1 if self.down else 0), text=self.text, fill="white" if self.enabled else "#6c7a8c",
                         font=("Segoe UI Semibold", 11))


class Progress(tk.Canvas):
    def __init__(self, master, width=520, height=22):
        super().__init__(master, width=width, height=height, bg=master["bg"], highlightthickness=0)
        self.w, self.h, self.value, self.phase = width, height, 0.0, 0
        self.tick()

    def tick(self):
        self.phase = (self.phase + 3) % 24
        self.delete("all")
        self.create_rectangle(0, 0, self.w, self.h, fill="#07101d", outline="#27415f")
        fw = int((self.w - 4) * self.value)
        if fw > 0:
            self.create_rectangle(2, 2, 2 + fw, self.h - 2, fill=ACCENT2, outline="")
            for x in range(-24 + self.phase, fw, 24):   # moving stripes
                x0, x1 = max(2, 2 + x), min(2 + fw, 2 + x + 12)
                if x1 > x0:
                    self.create_rectangle(x0, 2, x1, self.h - 2, fill="#1aa5df", outline="")
            self.create_rectangle(2, 2, 2 + fw, 2 + (self.h - 4) // 2, fill="#5fdcff", outline="", stipple="gray25")
        self.after(40, self.tick)


class Check(tk.Frame):
    def __init__(self, master, text, value=True):
        super().__init__(master, bg=master["bg"])
        self.var = tk.BooleanVar(value=value)
        tk.Checkbutton(self, text=text, variable=self.var, bg=master["bg"], fg=INK, selectcolor="#07101d", activebackground=master["bg"],
                       activeforeground=INK, font=("Segoe UI", 11), bd=0, highlightthickness=0, cursor="hand2").pack(anchor="w")

    def get(self):
        return self.var.get()


class PackBox(tk.Frame):
    """One add-on pack: a tick for the whole pack, and an arrow that opens the add-ons inside it (each can be ticked or unticked)."""

    def __init__(self, master, name, about, items, on=True, recommended=False):
        super().__init__(master, bg=PANEL, highlightthickness=1, highlightbackground="#27415f")
        self.items, self.open, self.busy = items, False, False
        head = tk.Frame(self, bg=PANEL)
        head.pack(fill="x", padx=8, pady=6)
        self.arrow = tk.Label(head, text="▶", bg=PANEL, fg=ACCENT, font=("Segoe UI", 11), cursor="hand2", width=2)
        self.arrow.pack(side="left")
        self.var = tk.BooleanVar(value=on)
        tk.Checkbutton(head, text=name, variable=self.var, command=self._all, bg=PANEL, fg=INK, selectcolor="#07101d", activebackground=PANEL,
                       activeforeground=INK, font=("Segoe UI Semibold", 12), bd=0, highlightthickness=0, cursor="hand2").pack(side="left")
        if recommended:
            tk.Label(head, text="★ Recommended", bg=ACCENT, fg=BG, font=("Segoe UI Semibold", 9), padx=7).pack(side="left", padx=(8, 0))
        self.sum = tk.Label(head, text="", bg=PANEL, fg=MUTED, font=("Segoe UI", 10), cursor="hand2")
        self.sum.pack(side="left", padx=(10, 0))
        self.more = tk.Label(head, text="Choose…", bg=PANEL, fg=ACCENT, font=("Segoe UI", 10, "underline"), cursor="hand2")
        self.more.pack(side="right")
        for w in (self.arrow, self.sum, self.more):
            w.bind("<Button-1>", lambda e: self.toggle())
        tk.Label(self, text=about, bg=PANEL, fg=MUTED, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=560).pack(anchor="w", padx=(40, 8), pady=(0, 6))
        self.inner = tk.Frame(self, bg=PANEL)
        self.checks = []
        for n, a in enumerate(items):
            c = Check(self.inner, a["name"] + (f"  ({a['mb']:.1f} MB)" if a["mb"] >= 1 else ""), on)
            c.grid(row=n // 2, column=n % 2, sticky="w", padx=(0, 28), pady=1)
            c.var.trace_add("write", lambda *_: self._one())
            self.checks.append((a, c))
        self._one()

    def toggle(self):
        self.open = not self.open
        self.arrow.config(text="▼" if self.open else "▶")
        self.more.config(text="Hide" if self.open else "Choose…")
        if self.open:
            self.inner.pack(anchor="w", padx=(40, 8), pady=(0, 8))
        else:
            self.inner.pack_forget()

    def _all(self):   # the pack tick: every add-on in it on or off
        self.busy = True
        for _, c in self.checks:
            c.var.set(self.var.get())
        self.busy = False
        self._one()

    def _one(self):
        if self.busy:
            return
        n = sum(c.get() for _, c in self.checks)
        mb = sum(a["mb"] for a, c in self.checks if c.get())
        self.var.set(n > 0)
        self.sum.config(text=(f"all {n} add-ons" if n == len(self.checks) else f"{n} of {len(self.checks)} add-ons" if n else "not installed")
                        + (f" · {mb:.1f} MB" if n and mb >= .1 else ""))

    def chosen(self):   # the ticked ones, plus what they need from this pack (Visual extras needs Layout Studio)
        want = {a["id"] for a, c in self.checks if c.get()}
        for a, c in self.checks:
            if c.get():
                want |= set(a.get("requires") or [])
        return [a for a, _ in self.checks if a["id"] in want]


# ---------------------------------------------------------------- window
class Window(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(NAME + (" Uninstall" if UNINSTALLING else " Update" if UPDATING else " Setup"))
        self.configure(bg=BG)
        self.resizable(False, False)
        W, H = 680, min(790, self.winfo_screenheight() - 80)
        self.geometry(f"{W}x{H}+{(self.winfo_screenwidth() - W) // 2}+{(self.winfo_screenheight() - H) // 2}")
        try:
            self.iconbitmap(res("logo.ico") if os.path.exists(res("logo.ico")) else res("payload", "logo.ico"))
        except Exception:  # noqa: BLE001
            pass
        self.header(W)
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=34, pady=(12, 0))
        self.foot = tk.Frame(self, bg=BG)
        self.foot.pack(fill="x", padx=30, pady=(0, 20))

    def header(self, W):
        c = tk.Canvas(self, width=W, height=118, highlightthickness=0, bg=BG)
        c.pack()
        for y in range(118):
            t = y / 117
            col = tuple(int(a * (1 - t) + b * t) for a, b in zip((10, 52, 92), (11, 22, 38)))
            c.create_line(0, y, W, y, fill="#%02x%02x%02x" % col)
        for i in range(0, W, 38):   # soft diagonal sheen
            c.create_line(i, 0, i - 70, 118, fill="#12426f", width=1)
        self.imgs = []
        try:
            title = tk.PhotoImage(file=res("assets", "title2.png")) if os.path.exists(res("assets", "title2.png")) else tk.PhotoImage(file=res("payload", "title2.png"))
            title = title.subsample(2, 2)
            self.imgs.append(title)
            c.create_image(W // 2, 52, image=title)
        except Exception:  # noqa: BLE001
            c.create_text(W // 2, 52, text=NAME, fill=ACCENT, font=("Segoe UI Black", 34))
        c.create_text(W // 2, 98, text="Music for you and your friends", fill="#9fd8f2", font=("Segoe UI", 11, "italic"))

    def clear(self):
        for f in (self.body, self.foot):
            for w in f.winfo_children():
                w.destroy()

    def label(self, text, size=11, color=INK, bold=False, pady=(0, 6), wrap=600, anchor="w"):
        tk.Label(self.body, text=text, bg=BG, fg=color, font=("Segoe UI Semibold" if bold else "Segoe UI", size), justify="left",
                 wraplength=wrap, anchor=anchor).pack(anchor="w", pady=pady)


# ---------------------------------------------------------------- installer
class Setup(Window):
    def __init__(self):
        super().__init__()
        self.dir = tk.StringVar(value=default_dir())
        self.opts = {}
        self.q = queue.Queue()
        self.welcome()

    def welcome(self):
        self.clear()
        self.label("Welcome!", 22, ACCENT, True, (6, 6))
        self.label(f"This installs {NAME} on your PC: a music player with mixes, a mini player, "
                   "colors you can change and Jam, so friends can listen along with you.", 11, INK, False, (0, 12))
        for line in ("Search and play almost any song", "Mixes made for your mood", "Listen together with friends (Jam)", "Many looks: Windows 95, Spotify, Frutiger Aero or your own colors"):
            self.label("✦  " + line, 11, "#bcd7ee", False, (0, 3))
        Btn(self.foot, "Cancel", self.destroy, width=110).pack(side="left")
        Btn(self.foot, "Next  ▶", self.options, True).pack(side="right")

    def options(self):
        self.clear()
        self.label("Where to install", 18, ACCENT, True, (4, 8))
        row = tk.Frame(self.body, bg=BG)
        row.pack(anchor="w", fill="x", pady=(0, 14))
        tk.Entry(row, textvariable=self.dir, bg="#07101d", fg=INK, insertbackground=INK, relief="flat", font=("Segoe UI", 11),
                 highlightthickness=1, highlightbackground="#27415f", highlightcolor=ACCENT).pack(side="left", fill="x", expand=True, ipady=6)
        Btn(row, "Browse…", self.browse, width=100, height=32).pack(side="left", padx=(10, 0))
        self.label("Your playlists and settings are kept in this folder. No admin rights needed.", 10, MUTED, False, (0, 12))
        self.opts = {"desktop": Check(self.body, "Put a shortcut on the desktop"),
                     "start": Check(self.body, "Add it to the Start menu"),
                     "launch": Check(self.body, f"Open {NAME} when it is done")}   # (1.15: no background start any more, so Setup no longer asks)
        for c in self.opts.values():
            c.pack(anchor="w", pady=3)
        self.pack_box = None
        visual = [a for a in find_addons() if a["offer"]]
        if visual:
            self.label("Add-ons", 11, ACCENT, True, (10, 4))
            self.pack_box = PackBox(self.body, "Visual+", "How the app looks: styles, colors, layout, visual extras and the video player. "
                                    "Installed as one pack; open the arrow to leave out what you do not want.", visual, recommended=True)
            self.pack_box.pack(anchor="w", fill="x")
            self.label("Mechanics+ (FX Studio, Mashup, Karaoke, Rules) is added later inside the app: Settings > App > Add-ons.", 9, MUTED, False, (6, 0))
        Btn(self.foot, "◀  Back", self.welcome, width=110).pack(side="left")
        Btn(self.foot, "Install", self.install, True).pack(side="right")

    def browse(self):
        d = filedialog.askdirectory(initialdir=os.path.dirname(self.dir.get()) or None, title="Choose a folder")
        if d:
            d = os.path.normpath(d)
            self.dir.set(d if os.path.basename(d).lower() == APP.lower() else os.path.join(d, APP))

    # ---- the work
    def install(self):
        self.target = os.path.normpath(self.dir.get().strip() or default_dir())
        self.want = {k: v.get() for k, v in self.opts.items()}
        self.want_addons = self.pack_box.chosen() if getattr(self, "pack_box", None) else []
        self.clear()
        self.label("Installing…", 18, ACCENT, True, (4, 12))
        self.status = tk.Label(self.body, text="Getting ready", bg=BG, fg=INK, font=("Segoe UI", 11), anchor="w")
        self.status.pack(anchor="w", pady=(0, 10))
        self.bar = Progress(self.body)
        self.bar.pack(anchor="w")
        self.pct = tk.Label(self.body, text="0%", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        self.pct.pack(anchor="w", pady=(6, 0))
        threading.Thread(target=self.work, daemon=True).start()
        self.after(40, self.poll)

    def poll(self):
        try:
            while True:
                kind, a, b = self.q.get_nowait()
                if kind == "p":
                    self.bar.value = a
                    self.pct.config(text=f"{int(a * 100)}%")
                    if b:
                        self.status.config(text=b)
                elif kind == "done":
                    return self.finish()
                elif kind == "err":
                    return self.failed(a)
        except queue.Empty:
            pass
        self.after(40, self.poll)

    def say(self, frac, text=None):
        self.q.put(("p", frac, text))

    def work(self):
        try:
            t = self.target
            self.say(0.02, "Closing the old copy, if it is open")
            kill_app()
            os.makedirs(t, exist_ok=True)
            src = os.path.join(PAYLOAD, EXE)
            dst = os.path.join(t, EXE)
            total = os.path.getsize(src)
            self.say(0.05, "Copying the player")
            done = 0
            tmp = dst + ".new"
            with open(src, "rb") as fi, open(tmp, "wb") as fo:
                while True:
                    chunk = fi.read(1 << 20)
                    if not chunk:
                        break
                    fo.write(chunk)
                    done += len(chunk)
                    self.say(0.05 + 0.70 * done / total)
            for _ in range(20):   # the old exe can stay locked for a moment after it was closed
                try:
                    os.replace(tmp, dst)
                    break
                except PermissionError:
                    threading.Event().wait(.4)
            else:
                raise RuntimeError("The old copy is still running. Close " + APP + " and try again.")
            self.say(0.78, "Adding the uninstaller")
            for f in (UNINSTALL_EXE, "logo.ico"):
                p = os.path.join(PAYLOAD, f)
                if os.path.exists(p):
                    shutil.copy2(p, os.path.join(t, f))
            for i, a in enumerate(getattr(self, "want_addons", [])):
                self.say(0.82 + 0.08 * i / max(1, len(self.want_addons)), "Adding " + a["name"])
                install_addon(a["path"], t)
            if not UPDATING:   # what you left out in Setup is not brought back by a later Update
                try:
                    gf = os.path.join(t, "dlc", ".given_defaults")
                    os.makedirs(os.path.dirname(gf), exist_ok=True)
                    with open(gf, "w", encoding="utf-8") as fh:
                        fh.write("\n".join(sorted(UPDATE_GIVE)))
                except OSError:
                    pass
            # every add-on file stays next to the app (about 3 MB), so an add-on that needs another one gets it by itself later
            keep = os.path.join(t, "add-ons")
            os.makedirs(keep, exist_ok=True)
            now = {os.path.basename(a["path"]).lower() for a in find_addons()}
            for f in os.listdir(keep):   # add-on files of old versions that are not in this Setup any more (Config, Mascot, YouTube …)
                if f.lower().endswith(".mmdlc") and f.lower() not in now:
                    try:
                        os.remove(os.path.join(keep, f))
                    except OSError:
                        pass
            for a in find_addons():
                try:
                    shutil.copy2(a["path"], os.path.join(keep, os.path.basename(a["path"])))
                except OSError:
                    pass
            self.say(0.92, "Creating shortcuts")
            links = []
            if self.want.get("desktop"):
                links.append((DESKTOP, APP))
            if self.want.get("start"):
                links.append((STARTMENU, APP))
            if links:
                run_hidden(["powershell", "-NoProfile", "-Command", lnk_script(links, dst, os.path.join(t, "logo.ico"))])
            if "bg" in self.want:   # (Update and silent installs do not ask, so they change nothing)
                set_autostart(dst, self.want["bg"])
                with open(os.path.join(t, ".bg_asked"), "w", encoding="utf-8") as fh:
                    fh.write("1")
            self.say(0.96, "Telling Windows about it")
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_PATH) as k:
                for name, val in (("DisplayName", APP), ("DisplayVersion", VERSION), ("Publisher", APP), ("InstallLocation", t),
                                  ("DisplayIcon", os.path.join(t, "logo.ico")), ("UninstallString", f'"{os.path.join(t, UNINSTALL_EXE)}"')):
                    winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
                winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, int(total / 1024))
            self.say(1.0, "Done")
            self.q.put(("done", None, None))
        except Exception as e:  # noqa: BLE001
            self.q.put(("err", str(e), None))

    def finish(self):
        self.clear()
        self.label("All done!", 22, ACCENT, True, (6, 6))
        self.label(f"{APP} is installed in:\n{self.target}", 11, INK, False, (0, 10))
        self.label("Tip: it keeps your playlists next to the app, so you can move your music anywhere.", 10, MUTED)

        def close():
            if self.want.get("launch"):
                launch_app(self.target)
            self.destroy()
        Btn(self.foot, "Finish", close, True).pack(side="right")

    def failed(self, msg):
        self.clear()
        self.label("Something went wrong", 20, "#ff7a7a", True, (6, 8))
        self.label(msg, 11, INK, False, (0, 10))
        Btn(self.foot, "Close", self.destroy, width=110).pack(side="right")
        Btn(self.foot, "Try again", self.options, True).pack(side="right", padx=10)


def launch_app(target):
    """Open the installed app. This program is a PyInstaller exe too: the new copy must NOT inherit its unpack folder (it is deleted when we close),
    so the environment is cleaned and a helper starts it a moment later."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI") and k != "_MEIPASS2"}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    exe = os.path.join(target, EXE)
    subprocess.Popen(f'cmd /c "ping -n 3 127.0.0.1 >nul & start "" "{exe}""', cwd=target, env=env, creationflags=0x00000008 | 0x08000000, close_fds=True)


# ---------------------------------------------------------------- updater (Update.exe)
def installed_dir():
    """Where MsCH.mp3 is installed (Windows remembers it), or the usual place."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH) as k:
            d = winreg.QueryValueEx(k, "InstallLocation")[0]
            if d and os.path.exists(os.path.join(d, EXE)):
                return os.path.normpath(d)
    except OSError:
        pass
    return default_dir()


class Updater(Setup):
    """No questions: it closes the app, puts the new version in the same folder (your playlists, settings and shortcuts stay), updates the
    add-ons you already have, and opens the app again if it was open."""
    def welcome(self):
        self.target = installed_dir()
        self.clear()
        if not os.path.exists(os.path.join(self.target, EXE)):
            self.label("Nothing to update", 20, ACCENT, True, (6, 8))
            self.label(NAME + " is not installed on this PC yet. Run MsCH.COM Setup.exe first.", 11, INK)
            Btn(self.foot, "Close", self.destroy, True).pack(side="right")
            return
        have = set()
        d = os.path.join(self.target, "dlc")
        if os.path.isdir(d):
            have = {n for n in os.listdir(d) if os.path.exists(os.path.join(d, n, "dlc.json"))}
        self.want = {"desktop": False, "start": False, "launch": False}
        # add-ons that come with the app by default are given once (an update after you removed one does not bring it back)
        gf = os.path.join(self.target, "dlc", ".given_defaults")
        try:
            given = set(open(gf, encoding="utf-8").read().split())
        except OSError:
            given = set()
        give = UPDATE_GIVE - given
        try:
            os.makedirs(os.path.dirname(gf), exist_ok=True)
            with open(gf, "w", encoding="utf-8") as fh:
                fh.write("\n".join(sorted(given | UPDATE_GIVE)))
        except OSError:
            pass
        self.want_addons = [a for a in find_addons() if a["id"] in have or a["id"] in give]
        try:
            self.was_open = EXE.lower() in (run_hidden(["tasklist", "/FI", "IMAGENAME eq " + EXE]).stdout or "").lower()
        except Exception:  # noqa: BLE001
            self.was_open = False
        self.label("Updating " + APP + "…", 20, ACCENT, True, (4, 12))
        self.label("Version " + VERSION + ". This takes a few seconds.", 10, MUTED, False, (0, 8))
        self.status = tk.Label(self.body, text="Getting ready", bg=BG, fg=INK, font=("Segoe UI", 11), anchor="w")
        self.status.pack(anchor="w", pady=(0, 10))
        self.bar = Progress(self.body)
        self.bar.pack(anchor="w")
        self.pct = tk.Label(self.body, text="0%", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        self.pct.pack(anchor="w", pady=(6, 0))
        threading.Thread(target=self.work, daemon=True).start()
        self.after(40, self.poll)

    def finish(self):
        launch_app(self.target)   # the app always opens again after an update (it was closed for it)
        self.clear()
        self.label("Updated to " + VERSION, 22, ACCENT, True, (6, 6))
        self.label("Your playlists and settings were not touched. " + APP + " opens again by itself.", 11, INK, False, (0, 10))
        Btn(self.foot, "Close", self.destroy, True).pack(side="right")
        self.after(2500, self.destroy)

    def failed(self, msg):
        self.clear()
        self.label("The update did not finish", 20, "#ff7a7a", True, (6, 8))
        self.label(msg, 11, INK, False, (0, 10))
        Btn(self.foot, "Close", self.destroy, True).pack(side="right")


# ---------------------------------------------------------------- uninstaller
class Remove(Window):
    def __init__(self):
        super().__init__()
        self.target = os.path.dirname(os.path.abspath(sys.executable))
        self.q = queue.Queue()
        self.ask()

    def ask(self):
        self.clear()
        self.label("Remove " + APP + "?", 20, ACCENT, True, (6, 8))
        self.label("This removes the app and its shortcuts from this PC. The songs you saved as MP3 are never touched.", 11, INK, False, (0, 12))
        self.wipe = Check(self.body, "Also delete my playlists, favorites and settings", False)
        self.wipe.pack(anchor="w", pady=4)
        Btn(self.foot, "Keep it", self.destroy, width=110).pack(side="left")
        Btn(self.foot, "Remove", self.go, True).pack(side="right")

    def go(self):
        wipe = self.wipe.get()
        self.clear()
        self.label("Removing…", 18, ACCENT, True, (4, 12))
        bar = Progress(self.body)
        bar.pack(anchor="w")
        bar.value = .4
        threading.Thread(target=self.work, args=(wipe,), daemon=True).start()
        self.after(200, lambda: self.poll(bar))

    def poll(self, bar):
        try:
            res_ = self.q.get_nowait()
        except queue.Empty:
            bar.value = min(.95, bar.value + .01)
            return self.after(60, lambda: self.poll(bar))
        self.clear()
        if res_ == "none":
            self.label("Nothing was removed", 20, ACCENT, True, (6, 8))
            self.label(APP + " is not installed in this folder, so I left everything alone. "
                       "Use Uninstall.exe from the installed app's folder, or Windows Settings > Apps.", 11, INK)
        else:
            self.label(APP + " was removed", 20, ACCENT, True, (6, 8))
            self.label("Thank you for listening!", 11, INK)
        Btn(self.foot, "Close", self.destroy, True).pack(side="right")

    def work(self, wipe, clean=False):   # clean: also remove the app's saved window state and caches (webview_data, linecache) but keep playlists and songs
        t = self.target
        if not os.path.exists(os.path.join(t, EXE)):   # not an install folder: never touch anything (e.g. Uninstall.exe sitting in Downloads)
            self.q.put("none")
            return
        kill_app()
        threading.Event().wait(.8)
        remove_links()
        try:
            set_autostart("", False)
        except OSError:
            pass
        try:
            import winreg
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG_PATH)
        except OSError:
            pass
        # only the files this installer put there (plus the app's own log and, if asked, its data) - nothing else
        names = [EXE, EXE + ".new", "logo.ico", "mishamp3.log", "dlc", "add-ons", "phone.json", ".bg_asked", "sep", "sep_cache", "loudness.json"] + (["mymusic.json", "webview_data", "linecache.json", "recs.json", "searches.json", "lyrics.json", "passports.json", "alts.json", "lymine.json", "lytaps.json", "lytaps_old.json", "dlc_seen.json"] if wipe else
                                                                                           ["webview_data", "linecache.json", "recs.json", "searches.json", "lyrics.json", "passports.json", "alts.json", "lymine.json", "lytaps.json", "lytaps_old.json", "dlc_seen.json"] if clean else [])
        for name in names:
            p = os.path.join(t, name)
            try:
                if os.path.isdir(p):
                    shutil.rmtree(p)
                elif os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass
        # this program cannot delete itself while it runs: let a tiny command do it a moment after we close
        bat = os.path.join(os.environ.get("TEMP", t), "msch_cleanup.bat")
        with open(bat, "w") as f:
            f.write("@echo off\nfor /l %%i in (1,1,40) do (\n"
                    f'  del /f /q "{sys.executable}" >nul 2>&1\n  if not exist "{sys.executable}" goto gone\n  ping -n 2 127.0.0.1 >nul\n)\n'
                    f':gone\nrmdir "{t}" >nul 2>&1\ndel /f /q "%~f0"\n')
        subprocess.Popen(["cmd", "/c", bat], creationflags=NO_WINDOW | 0x00000008, close_fds=True)
        self.q.put(1)


def silent_install():
    """`MsCH.COM Setup.exe --silent [--dir C:\\folder] [--no-shortcuts]`: no window (for scripts and testing)."""
    a = sys.argv
    s = Setup()
    s.withdraw()
    s.target = os.path.normpath(a[a.index("--dir") + 1]) if "--dir" in a else default_dir()
    links = "--no-shortcuts" not in a
    s.want = {"desktop": links, "start": links, "launch": False}
    wanted = a[a.index("--addons") + 1].split(",") if "--addons" in a else []
    s.want_addons = [x for x in find_addons() if "--all-addons" in a or x["id"] in wanted]
    s.work()
    err = None
    while not s.q.empty():
        kind, x, _ = s.q.get()
        if kind == "err":
            err = x
    s.destroy()
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    if "--silent" in sys.argv and not UNINSTALLING:
        silent_install()
    if "--silent" in sys.argv:   # Uninstall.exe --silent [--wipe]: no window
        r = Remove()
        r.withdraw()
        r.work("--wipe" in sys.argv, "--clean" in sys.argv)
        sys.exit(0)
    (Remove if UNINSTALLING else Updater if UPDATING else Setup)().mainloop()