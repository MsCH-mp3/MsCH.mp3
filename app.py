"""
Misha MP3 - your personal music player.
Search a song, click it, it plays instantly (streamed, nothing to download).
Playlists, albums, favorites, queue and history are remembered.
Optional "Save as MP3" button.

Run:  python app.py

Vibe-coded by Renderr (with Claude).  MsCH.mp3  (c) Renderr
"""
import lysync
import quickfind
import songid
import hashlib
import unicodedata
import difflib
import atexit
import hmac
import base64
import json
import math
import os
import random
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote_plus, urlparse

from flask import Flask, Response, abort, g, has_request_context, jsonify, redirect, request, send_from_directory
import ctypes
import yt_dlp

# The song that was clicked goes first: every other question to YouTube (mixes, searches ahead, facts) waits while a link for it is being found,
# and at most two of them run at once. Before this, building a mix held the next song back for 3-5 s.
_yt_me = threading.local()
_yt_now = [0]                    # how many clicked songs are waiting for their link
_yt_free = threading.Event()
_yt_free.set()
_yt_nlock = threading.Lock()
_yt_slots = threading.BoundedSemaphore(2)


class play_first:
    """with play_first(): this thread is finding the link of the song that was clicked."""
    def __enter__(self):
        with _yt_nlock:
            _yt_now[0] += 1
            _yt_free.clear()
        self.old = getattr(_yt_me, "first", False)
        _yt_me.first = True

    def __exit__(self, *a):
        _yt_me.first = self.old
        with _yt_nlock:
            _yt_now[0] -= 1
            if _yt_now[0] <= 0:
                _yt_free.set()


def no_queue(f):
    """What a person typed and waits for does not stand in the queue of two behind mixes and lookups ahead (a search took up to 18 s there)."""
    def run(*a, **k):
        old = getattr(_yt_me, "slot", False)
        _yt_me.slot = True
        try:
            return f(*a, **k)
        finally:
            _yt_me.slot = old
    run.__name__ = f.__name__
    return run


_yt_wslots = threading.BoundedSemaphore(5)   # for a mix a person opened and looks at: a queue of its own, so it does not stand behind the background


def person_waits(f):
    """A mix that was opened by hand: its lookups use the wider queue (the clicked song still goes first)."""
    def run(*a, **k):
        old = getattr(_yt_me, "wait", False)
        _yt_me.wait = True
        try:
            return f(*a, **k)
        finally:
            _yt_me.wait = old
    run.__name__ = f.__name__
    return run


def carry(f):
    """f for a thread pool: the pool's threads take over whether a person waits for this work."""
    return person_waits(f) if getattr(_yt_me, "wait", False) else f


class _PoliteYDL(yt_dlp.YoutubeDL):
    def extract_info(self, *a, **k):
        if getattr(_yt_me, "first", False) or getattr(_yt_me, "slot", False):
            return super().extract_info(*a, **k)
        waits = getattr(_yt_me, "wait", False)
        slots = _yt_wslots if waits else _yt_slots
        _yt_free.wait(3 if waits else 6)
        got = slots.acquire(timeout=25)
        _yt_me.slot = True
        try:
            return super().extract_info(*a, **k)
        finally:
            _yt_me.slot = False
            if got:
                slots.release()


yt_dlp.YoutubeDL = _PoliteYDL

import ducking

if getattr(sys, "frozen", False):  # packaged .exe: data next to the exe, bundled files in the temp folder
    APP_DIR = Path(getattr(sys, "msch_home", "") or Path(sys.executable).parent).resolve()
    RES_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = RES_DIR = Path(__file__).parent.resolve()

# Running with no window (pythonw): send messages to a log file instead of nowhere
if sys.stdout is None:
    sys.stdout = open(APP_DIR / "mishamp3.log", "a", encoding="utf-8", buffering=1)
if sys.stderr is None:
    sys.stderr = sys.stdout
MUSIC_DIR = Path(os.environ.get("TV_MUSIC_DIR", Path.home() / "Music" / "MsCH.mp3"))
if "TV_MUSIC_DIR" not in os.environ and not MUSIC_DIR.exists():
    _old = next((p for p in (Path.home() / "Music" / n for n in ("MsCH." + "COM", "MishaMP3")) if p.is_dir()), Path.home() / "Music" / "MishaMP3")   # the folder used to be called MishaMP3: same songs, new name
    if _old.is_dir():
        try:
            _old.rename(MUSIC_DIR)
        except OSError:
            MUSIC_DIR = _old                     # could not rename it (something has it open): keep using it
MUSIC_DIR.mkdir(parents=True, exist_ok=True)
DATA_FILE = APP_DIR / "mymusic.json"
PORT = int(os.environ.get("TV_PORT", 5173))
VID_RE = re.compile(r"^(?:[A-Za-z0-9_-]{11}|sc\d{4,15})$")   # a YouTube id, or "sc" + a SoundCloud track number
ALB_RE = re.compile(r"^[A-Za-z0-9_-]{12,80}$")

app = Flask(__name__)

data_lock = threading.Lock()
jobs = {}
jobs_lock = threading.Lock()
stream_cache = {}  # video id -> (direct url, headers, time)
_LINK_EXP = re.compile(r"[?&/]expire[=/](\d{9,11})")


def link_ok(c, spare=900):
    """Is this play link still good? YouTube writes into it until when (about 6 hours); others count for half an hour."""
    if not c:
        return False
    m = _LINK_EXP.search(c[0] or "")
    return time.time() < int(m.group(1)) - spare if m else time.time() - c[2] < 1800




def find_ffmpeg():
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


FFMPEG = find_ffmpeg()


# ---------- saved data: favorites, history, playlists, albums ----------
EQ_PRESETS = ("flat", "bass", "vocal", "night", "custom", "deep", "sub808", "smile", "loud", "warm", "bright", "soft", "talk", "rap", "rnb", "rock", "metal", "punk", "pop", "electro", "house", "dnb", "hyper", "lofi", "jazz", "classic", "acoustic", "piano", "latin", "phones", "laptop", "car", "radio")
PLAYER_BUTTONS = ("genre", "smart", "blend", "author", "dislikeA", "dislikeS", "playlist", "save", "page", "speed")


def load_data():
    try:
        d = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    for k in ("favorites", "history", "playlists", "albums", "friends", "follows"):
        d.setdefault(k, [])
    if not isinstance(d.get("dislikes"), dict):
        d["dislikes"] = {}
    d["dislikes"].setdefault("songs", [])
    d["dislikes"].setdefault("artists", [])   # "I do not like this song / author": left out of every mix and recommendation
    if not isinstance(d.get("plays"), dict):
        d["plays"] = {}   # song id -> how many times you listened to it (30 seconds or more)
    if not isinstance(d.get("quick"), dict):
        d["quick"] = {}  # quick-playlist sign -> playlist id
    if not isinstance(d.get("settings"), dict):
        d["settings"] = {}  # look of the app: {"style": "win95|win7|win10", "theme": "light|dark"}
    return d


def save_data(d):
    DATA_FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


track_meta = {}  # video id -> (title, duration) of every song the app has seen (used to find another upload)


def clean_track(t):
    if not isinstance(t, dict):
        return None
    vid = str(t.get("id", ""))
    if not VID_RE.match(vid):
        return None
    dur = t.get("duration")
    dur = dur if isinstance(dur, (int, float)) and not isinstance(dur, bool) and 0 <= dur < 10 ** 7 else 0
    if t.get("title"):
        track_meta[vid] = (str(t["title"])[:200], dur)
        if len(track_meta) > 3000:
            track_meta.pop(next(iter(track_meta)), None)
    return {
        "id": vid,
        "title": str(t.get("title") or "")[:200],
        "channel": re.sub(r"\s+[-–—]\s+(?:тема|Тема|topic)\s*$", " - Topic", str(t.get("channel") or ""))[:100],   # (YouTube answers in the language of the place)
        "duration": dur,
        "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
    }


def clean_album(a):
    if not isinstance(a, dict):
        return None
    aid = str(a.get("id", ""))
    if not ALB_RE.match(aid):
        return None
    thumb = str(a.get("thumb") or "")
    if not thumb.startswith("https://"):
        thumb = ""
    return {
        "id": aid,
        "title": str(a.get("title") or "")[:200],
        "channel": str(a.get("channel") or "")[:100],
        "thumb": thumb[:400],
    }


def find_playlist(d, pid):
    return next((p for p in d["playlists"] if p["id"] == pid), None)


@app.get("/api/data")
def get_data():
    with data_lock:
        return jsonify(load_data())


@app.post("/api/favorite")
def toggle_favorite():
    t = clean_track(request.get_json(force=True))
    if not t:
        return jsonify(error="bad track"), 400
    with data_lock:
        d = load_data()
        if any(x["id"] == t["id"] for x in d["favorites"]):
            d["favorites"] = [x for x in d["favorites"] if x["id"] != t["id"]]
        else:
            d["favorites"].insert(0, t)
        save_data(d)
        return jsonify(d)


@app.post("/api/history")
def add_history():
    t = clean_track(request.get_json(force=True))
    if not t:
        return jsonify(error="bad track"), 400
    with data_lock:
        d = load_data()
        d["history"] = ([t] + [x for x in d["history"] if x["id"] != t["id"]])[:60]
        save_data(d)
        return jsonify(d)


@app.post("/api/played")
def played():
    """The page says: this song was listened to for 30 seconds. Counted for the (optional) play counts."""
    vid = str((request.get_json(force=True, silent=True) or {}).get("id") or "")
    if not (VID_RE.match(vid) or vid.startswith("local:")):
        return jsonify(error="bad id"), 400
    with data_lock:
        d = load_data()
        d["plays"][vid] = min(99999, int(d["plays"].get(vid, 0)) + 1)
        if len(d["plays"]) > 5000:   # keep the file small: forget the songs heard only once, oldest first
            for k in [k for k, v in d["plays"].items() if v <= 1][:500]:
                d["plays"].pop(k, None)
        save_data(d)
        body = request.get_json(force=True, silent=True) or {}
        listen_log_add(vid, str(body.get("title") or "")[:160], str(body.get("channel") or "")[:80], int(body.get("duration") or 0))
        return jsonify(plays=d["plays"])


# ---------- Wrapped: a log of what you listened to (kept on this PC only, listens.json next to the app) ----------
LISTEN_FILE = APP_DIR / "listens.json"
listen_lock = threading.Lock()


def _listen_read():
    for f in (LISTEN_FILE, LISTEN_FILE.with_suffix(".bak")):
        try:
            v = json.loads(f.read_text(encoding="utf-8"))
            if isinstance(v, list):
                return v
        except Exception:  # noqa: BLE001
            continue
    return []


def _listen_write(log):
    """Written beside and swapped in, the last good file kept as .bak: an app closed in the middle of writing no longer loses the log."""
    tmp = LISTEN_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(log[-30000:], ensure_ascii=False), encoding="utf-8")
    if LISTEN_FILE.is_file():
        shutil.copyfile(LISTEN_FILE, LISTEN_FILE.with_suffix(".bak"))
    os.replace(tmp, LISTEN_FILE)


def _listen_merge(log):
    """The weekly recap keeps its own list (21 days, in the settings): what it knows and this log does not is taken over."""
    try:
        ui = (load_data().get("settings") or {}).get("ui") or {}
        have = {}
        for e in log:
            have.setdefault(e[1], []).append(e[0])
        new = []
        for vid, title, who, ms, dur, part in ((list(e) + [0] * 6)[:6] for e in ui.get("wlog") or []):
            ts, secs = int(ms / 1000), int((dur or 200) * min(1, part or 0))
            if secs >= 30 and not any(-30 < t - ts < 1500 for t in have.get(vid, ())):
                new.append([ts, vid, title, who, secs])
                have.setdefault(vid, []).append(ts)
        if new:
            log = sorted(log + new, key=lambda e: e[0])
            _listen_write(log)
    except Exception as e:  # noqa: BLE001
        print("[wrapped] merge:", str(e)[:120], flush=True)
    return log


def listen_log_add(vid, title, channel, dur):
    """One line per song heard for 30 s or more: [unix time, id, title, channel, seconds heard]."""
    with listen_lock:
        log = _listen_read()
        log.append([int(time.time()), vid, title, channel, 30 if not dur else min(30, dur)])
        _listen_write(log)


@app.post("/api/listened")
def listened():
    """The page says how long a song was really heard, when it ends or another one starts."""
    body = request.get_json(force=True, silent=True) or {}
    vid, secs = str(body.get("id") or ""), max(0, min(4 * 3600, int(body.get("secs") or 0)))
    if body.get("skip"):   # left in its first seconds: this song counts less in mixes and recommendations
        if VID_RE.match(vid):
            with data_lock:
                d = load_data()
                sk = d.setdefault("skips", {})
                sk[vid] = min(9, int(sk.pop(vid, 0)) + 1)
                while len(sk) > 1000:
                    sk.pop(next(iter(sk)))
                save_data(d)
        return jsonify(ok=True)
    with listen_lock:
        log = _listen_read()
        for e in reversed(log[-20:]):
            if e[1] == vid:
                e[4] = max(int(e[4] or 0), secs)
                break
        else:
            return jsonify(ok=False)
        _listen_write(log)
    return jsonify(ok=True)


def _wr_artist(title, channel):
    a = re.sub(r"\s*(-\s*Topic|VEVO|\bOfficial)$|^Official\s+", "", artist_of({"title": title or "", "channel": channel or ""}), flags=re.I)
    return re.split(r"\s*(?:,(?!\s*the\b)|\s&\s| x | feat\.?\s| ft\.?\s)\s*", a.strip(), maxsplit=1, flags=re.I)[0].strip() or "Unknown"


def _wr_song(title):
    t = re.sub(r"\s*[\(\[][^\)\]]*(official|video|audio|lyric|visuali[sz]er|hd|4k|mv)[^\)\]]*[\)\]]", "", title or "", flags=re.I)
    m = re.match(r"\s*.+?\s+[-–—]\s+(.+)", t) or re.match(r"\s*([^-]+)-[^-]*(?:&|,)[^-]*$", t)   # ("Artist - Song", "SONG-A & B")
    t = re.sub(r"\s*[\(\[]?\s*\b(?:feat|ft|featuring)\b\.?.*$", "", (m.group(1) if m else t), flags=re.I)
    return t.strip().strip('"') or title


@app.get("/api/wrapped")
def wrapped():
    """Your listening, summed up for Wrapped: days = 7, 30, 365 or 0 (everything)."""
    days = int(request.args.get("days") or 0)
    now = time.time()
    with listen_lock:
        full = _listen_merge(_listen_read())
    log = [e for e in full if not days or now - e[0] < days * 86400]
    if not log:
        return jsonify(empty=True, days=days)
    before = {(_norm_name(_wr_artist(e[2], e[3])), _norm_name(_wr_song(e[2]))) for e in full if e[0] < log[0][0]}
    songs, artists, hours, wdays, dates = {}, {}, [0] * 24, [0] * 7, {}
    for ts, vid, title, ch, secs in log:
        secs = int(secs or 0)
        name, who = _wr_song(title), _wr_artist(title, ch)   # (two uploads of one song are one song)
        s = songs.setdefault((_norm_name(who), _norm_name(name)), {"id": vid, "title": name, "artist": who, "n": 0, "secs": 0, "days": {}})
        s["n"] += 1
        s["secs"] += secs
        a = artists.setdefault(s["artist"].lower(), {"name": s["artist"], "n": 0, "secs": 0, "ids": [], "first": ts})
        a["n"] += 1
        a["secs"] += secs
        if vid not in a["ids"] and len(a["ids"]) < 5:
            a["ids"].append(vid)
        lt = time.localtime(ts)
        hours[lt.tm_hour] += secs
        wdays[lt.tm_wday] += secs
        d = time.strftime("%Y-%m-%d", lt)
        dates[d] = dates.get(d, 0) + secs
        s["days"][d] = s["days"].get(d, 0) + 1
    streak, best, prev = 0, 0, None   # the longest run of days in a row with music
    for d in sorted(dates):
        t = time.mktime(time.strptime(d, "%Y-%m-%d"))
        streak = streak + 1 if prev is not None and abs(t - prev - 86400) < 7200 else 1
        best, prev = max(best, streak), t
    top = sorted(songs.values(), key=lambda s: (-s["n"], -s["secs"]))
    tar = sorted(artists.values(), key=lambda a: (-a["secs"], -a["n"]))
    loop = max(((n, d, s) for s in songs.values() for d, n in s["days"].items()), key=lambda x: x[0])
    big = max(dates.items(), key=lambda x: x[1])
    total, first = sum(dates.values()), log[0]
    prev_min = round(sum(int(e[4] or 0) for e in full if days and days * 86400 <= now - e[0] < 2 * days * 86400) / 60)
    out = lambda s: {k: v for k, v in s.items() if k != "days"}
    return jsonify(days=days, plays=len(log), minutes=round(total / 60), prev=prev_min, songs=len(songs), artists=len(artists), top_songs=[out(s) for s in top[:10]],
                   top_artists=tar[:8], hours=hours, wdays=wdays, days_on=len(dates), streak=best, since=first[0], fresh=len([v for v in songs if v not in before]) if before else None,
                   once=sum(1 for s in songs.values() if s["n"] == 1), share=round(100 * tar[0]["secs"] / max(1, total)),
                   loop={"n": loop[0], "day": loop[1], **out(loop[2])}, big={"day": big[0], "minutes": round(big[1] / 60)},
                   cal=[[d, round(v / 60)] for d, v in sorted(dates.items())][-371:],
                   first={"id": first[1], "title": _wr_song(first[2]), "artist": _wr_artist(first[2], first[3]), "at": first[0]})


@app.post("/api/playlist")
def create_playlist():
    body = request.get_json(force=True)
    name = str(body.get("name") or "").strip()[:60] or "New playlist"
    pid = uuid.uuid4().hex[:8]
    with data_lock:
        d = load_data()
        d["playlists"].append({"id": pid, "name": name, "tracks": []})
        save_data(d)
        return jsonify({**d, "created": pid})


@app.post("/api/playlist/<pid>/rename")
def rename_playlist(pid):
    name = str(request.get_json(force=True).get("name") or "").strip()[:60]
    with data_lock:
        d = load_data()
        p = find_playlist(d, pid)
        if not p:
            return jsonify(error="not found"), 404
        if name:
            p["name"] = name
        save_data(d)
        return jsonify(d)


@app.delete("/api/playlist/<pid>")
def delete_playlist(pid):
    with data_lock:
        d = load_data()
        d["playlists"] = [p for p in d["playlists"] if p["id"] != pid]
        for p in d["playlists"]:   # a playlist that was inside others is taken out of them
            if p.get("children"):
                p["children"] = [c for c in p["children"] if c != pid]
        d["quick"] = {s: p for s, p in d["quick"].items() if p != pid}
        save_data(d)
        return jsonify(d)


def _inside(d, pid, seen=None):
    """Every playlist that is inside this one, at any depth."""
    seen = set() if seen is None else seen
    p = find_playlist(d, pid)
    for c in ((p or {}).get("children") or []):
        if c not in seen:
            seen.add(c)
            _inside(d, c, seen)
    return seen


@app.post("/api/playlist/<pid>/nest")
def playlist_nest(pid):
    """A playlist inside a playlist: its songs play with this one (never in a loop)."""
    cid = str((request.get_json(force=True, silent=True) or {}).get("child") or "")
    with data_lock:
        d = load_data()
        p = find_playlist(d, pid)
        if not p or (cid != "liked" and not find_playlist(d, cid)):
            return jsonify(error="not found"), 404
        if cid == pid or (cid != "liked" and pid in _inside(d, cid)):
            return jsonify(error="That would make a loop: a playlist cannot contain itself."), 400
        ch = p.setdefault("children", [])
        if cid not in ch:
            ch.append(cid)
        save_data(d)
        return jsonify(d)


@app.post("/api/playlist/<pid>/unnest")
def playlist_unnest(pid):
    cid = str((request.get_json(force=True, silent=True) or {}).get("child") or "")
    with data_lock:
        d = load_data()
        p = find_playlist(d, pid)
        if not p:
            return jsonify(error="not found"), 404
        p["children"] = [c for c in (p.get("children") or []) if c != cid]
        save_data(d)
        return jsonify(d)


QUICK_SIGNS = ("star", "cube", "triangle", "diamond", "circle", "plus")


@app.post("/api/quick")
def set_quick():
    body = request.get_json(force=True, silent=True) or {}
    sign, pid = body.get("sign"), body.get("pid")
    if sign not in QUICK_SIGNS:
        return jsonify(error="bad sign"), 400
    with data_lock:
        d = load_data()
        if pid and find_playlist(d, str(pid)):
            d["quick"] = {s: p for s, p in d["quick"].items() if p != str(pid)}  # one sign per playlist
            d["quick"][sign] = str(pid)
        else:
            d["quick"].pop(sign, None)
        save_data(d)
        return jsonify(d)


COLOR_PARTS = ("desk", "face", "field", "text", "title", "btn", "task", "eq", "jack", "logo", "logo2")
PLAYER_SKINS = ("classic", "compact", "bigcover", "vinyl", "cassette", "lcd", "minimal",
                "glass3d", "clay", "neonbox", "hifi", "arcade", "paperfold")
WINDOW_LOOKS = ("glass", "brass", "neon", "flat", "rounded", "borderless", "transparent")


# ======================================================================
#  Priority: how much the app (and its window process) may take from your games and other programs.
#  Settings > Performance: Normal / Below normal / Low / Above normal, "lower while a full-screen game runs", "efficiency mode".
# ======================================================================
PRIORITY_CLASSES = {"low": 0x00000040, "below": 0x00004000, "normal": 0x00000020, "above": 0x00008000}
PRIORITY_NAMES = {"low": "Low", "below": "Below normal", "normal": "Normal", "above": "Above normal"}
priority_state = {"level": "normal", "game": False, "eco": False, "processes": 0}


def busy_with_a_game():
    """A full-screen game or app (or a presentation) is running."""
    if os.environ.get("MM_ALWAYS_SHOW"):  # for testing only
        return False
    if os.name != "nt":
        return False
    try:
        import ctypes
        state = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0:
            return state.value in (1, 2, 3, 4)  # screen saver/locked, busy full screen, Direct3D full screen, presentation mode
    except Exception:  # noqa: BLE001
        pass
    return False


def _process_table():
    """pid -> (parent pid, exe name) of every process."""
    import ctypes
    from ctypes import wintypes

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]
    k = ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    snap = k.CreateToolhelp32Snapshot(0x2, 0)
    table = {}
    try:
        pe = PE()
        pe.dwSize = ctypes.sizeof(PE)
        ok = k.Process32FirstW(ctypes.c_void_p(snap), ctypes.byref(pe))
        while ok:
            table[pe.th32ProcessID] = (pe.th32ParentProcessID, pe.szExeFile)
            ok = k.Process32NextW(ctypes.c_void_p(snap), ctypes.byref(pe))
    finally:
        k.CloseHandle(ctypes.c_void_p(snap))
    return table


def my_processes():
    """This app: the running program, its launcher (same exe) and every process they started (the window's WebView2 processes)."""
    table = _process_table()
    me = os.getpid()
    root = me
    parent = table.get(me, (0, ""))[0]
    if parent in table and table[parent][1].lower() == table.get(me, (0, ""))[1].lower():
        root = parent  # the one-file exe starts itself: the launcher is the parent
    family, todo = {root}, [root]
    while todo:
        cur = todo.pop()
        for pid, (ppid, _) in table.items():
            if ppid == cur and pid not in family:
                family.add(pid)
                todo.append(pid)
    return family


def apply_priority():
    """Put the chosen priority on the app's processes. Safe to call often."""
    if os.name != "nt":
        return priority_state
    import ctypes
    from ctypes import wintypes
    cfg = (load_data().get("settings") or {}).get("priority") or {}
    level = cfg.get("level") if cfg.get("level") in PRIORITY_CLASSES else "normal"
    game = busy_with_a_game()
    effective = "low" if (cfg.get("auto", True) and game) else level
    eco = bool(cfg.get("eco")) or (cfg.get("auto", True) and game)
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    done = 0
    for pid in my_processes():
        h = k.OpenProcess(0x0200 | 0x1000, False, pid)  # set information + query limited
        if not h:
            continue
        try:
            if k.SetPriorityClass(ctypes.c_void_p(h), PRIORITY_CLASSES[effective]):
                done += 1
            class THROTTLE(ctypes.Structure):
                _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]
            st = THROTTLE(1, 1, 1 if eco else 0)  # ProcessPowerThrottling: efficiency mode (EcoQoS)
            k.SetProcessInformation(ctypes.c_void_p(h), 4, ctypes.byref(st), ctypes.sizeof(st))
        finally:
            k.CloseHandle(ctypes.c_void_p(h))
    priority_state.update(level=effective, game=game, eco=eco, processes=done)
    return priority_state


def priority_loop():
    while True:
        try:
            apply_priority()
        except Exception:  # noqa: BLE001
            pass
        time.sleep(15)  # new window processes appear now and then, and a game may start or stop


@app.get("/api/priority")
def priority_info():
    st = dict(apply_priority())
    st["name"] = PRIORITY_NAMES.get(st["level"], "Normal")
    return jsonify(st)


# ---- lower the music while other programs make sound (ducking.py watches the audio of the other programs)
@app.get("/api/duck")
def duck_state():
    return jsonify(ducking.snapshot())


@app.post("/api/duck/config")
def duck_config():
    ducking.configure(request.get_json(force=True, silent=True) or {})
    return jsonify(ducking.snapshot())


@app.get("/api/duck/programs")
def duck_programs():
    return jsonify(ducking.programs())


@app.get("/api/game")
def game_state():
    """Is a full-screen game running right now (the Performance loop keeps this up to date)?"""
    return jsonify(game=bool(priority_state.get("game")))


# ---- link catcher: a YouTube link that was copied (anywhere on this PC) is offered to the player
YT_LINK = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^\s#]*&)?v=|shorts/|embed/|live/)|music\.youtube\.com/watch\?(?:[^\s#]*&)?v=)([A-Za-z0-9_-]{11})")
clip = {"id": "", "url": "", "ts": 0.0, "seen": True, "seq": -1}


def read_clipboard():
    if os.name != "nt":
        return ""
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.OpenClipboard.argtypes = [ctypes.c_void_p]
    u.GetClipboardData.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [ctypes.c_void_p]
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    if not u.OpenClipboard(None):
        return ""
    try:
        h = u.GetClipboardData(13)   # CF_UNICODETEXT
        if not h:
            return ""
        p = k.GlobalLock(h)
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p)[:2000]
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def clip_loop():
    """Started by the desktop app: looks at the clipboard once a second (only the text, only when it changed)."""
    try:
        clip["seq"] = ctypes.windll.user32.GetClipboardSequenceNumber()   # what is already there at start is not new
    except Exception:  # noqa: BLE001
        return
    while True:
        time.sleep(1.0)
        try:
            seq = ctypes.windll.user32.GetClipboardSequenceNumber()
            if seq == clip["seq"]:
                continue
            clip["seq"] = seq
            m = YT_LINK.search(read_clipboard())
            if m and (m.group(1) != clip["id"] or clip["seen"]):   # (the same link copied again after the card was closed shows the card again)
                clip.update(id=m.group(1), url="https://www.youtube.com/watch?v=" + m.group(1), ts=time.time(), seen=False)
        except Exception:  # noqa: BLE001
            pass


@app.get("/api/clip")
def clip_get():
    fresh = (not clip["seen"]) and time.time() - clip["ts"] < 600
    return jsonify(id=clip["id"] if fresh else "", ts=clip["ts"])


@app.post("/api/clip/seen")
def clip_seen():
    clip["seen"] = True
    return jsonify(ok=True)


_resolved = {}


@app.get("/api/resolve")
def resolve_one():
    """One YouTube video id -> a song (title, channel, length, picture)."""
    vid = request.args.get("id", "")
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    try:
        return jsonify(resolve_track(vid))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


def resolve_track(vid):
    if vid in _resolved:
        return _resolved[vid]
    yt_gate()
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, "socket_timeout": 12}) as ydl:
        info = ydl.extract_info("https://www.youtube.com/watch?v=" + vid, download=False, process=False)
    t = {"id": vid, "title": str(info.get("title") or vid)[:200], "channel": str(info.get("uploader") or info.get("channel") or "")[:100],
         "duration": int(info.get("duration") or 0), "thumb": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"}
    _resolved[vid] = t
    return t


_bpm = {}
bpm_sem = threading.Semaphore(1)   # one song is analysed at a time (the computer stays calm)


def bpm_from_pcm(a, rate=8000):
    """(Tempo in beats per minute, loud hits per second) of 8 kHz mono samples: the loudness changes, then the repeat time that fits best (plain Python, no extra libraries)."""
    hop = rate // 100   # 10 ms
    env = [sum(map(abs, a[i:i + hop])) for i in range(0, len(a) - hop, hop)]
    if len(env) < 600:
        return None
    top = max(env) or 1
    env = [e / top for e in env]
    on = [max(0.0, env[i] - env[i - 1]) for i in range(1, len(env))]
    mean = sum(on) / len(on)
    on = [x - mean for x in on]
    n = len(on)
    # how busy the song is: loud hits per second (a breakcore song at 98 BPM has many hits in every beat and feels much faster than its BPM)
    sd = math.sqrt(sum(x * x for x in on) / n) or 1.0
    hits, lastp = 0, -10
    for i in range(1, n - 1):
        if on[i] > 1.0 * sd and on[i] >= on[i - 1] and on[i] > on[i + 1] and i - lastp >= 3:
            hits += 1
            lastp = i
    dens = hits / (n / 100.0)
    ac = {l: sum(on[i] * on[i + l] for i in range(n - l)) for l in range(28, 103)}   # 214 .. 59 BPM
    best, bs = None, 0.0
    for l in range(30, 101):
        bpm = 6000.0 / l
        sc = ac[l] * math.exp(-0.5 * (math.log2(bpm / 120.0) / 0.75) ** 2)   # (a gentle liking for the usual tempos: 120)
        if sc > bs:
            best, bs = l, sc
    if best is None:
        return None
    y0, y1, y2 = ac[best - 1], ac[best], ac[best + 1]
    den = y0 - 2 * y1 + y2
    off = 0.5 * (y0 - y2) / den if den else 0.0
    lag = best + max(-1.0, min(1.0, off))
    return round(6000.0 / lag, 1), dens


def analyze_bpm(vid):
    if vid in _bpm:
        return _bpm[vid]
    if not FFMPEG:
        raise RuntimeError("no ffmpeg")
    url, hdrs = resolve_stream(vid)
    try:
        dur = float((track_meta.get(vid) or ("", 0))[1] or 0)
    except (TypeError, ValueError):
        dur = 0.0
    ss = 20 if dur > 110 else 0
    hh = "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())
    with bpm_sem:
        if vid in _bpm:
            return _bpm[vid]
        p = subprocess.run([FFMPEG, "-v", "error", "-headers", hh, "-ss", str(ss), "-t", "40", "-i", url, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                           capture_output=True, timeout=90, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        import array
        a = array.array("h")
        a.frombytes(p.stdout[: len(p.stdout) // 2 * 2])
        res = bpm_from_pcm(a)
    bpm, dens = res if res else (None, 0.0)
    # "feel": a song with many loud hits per second (breakcore, hardcore) feels faster than its BPM says; 8 hits a second is a normal song
    feel = round(bpm * min(1.8, 1 + max(0.0, dens / 8.0 - 1) * 1.2), 1) if bpm else None
    out = {"bpm": bpm, "feel": feel, "hits": round(dens, 1)}
    _bpm[vid] = out
    if len(_bpm) > 400:
        _bpm.pop(next(iter(_bpm)), None)
    return out


@app.get("/api/bpm/<vid>")
def bpm_route(vid):
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    try:
        return jsonify(analyze_bpm(vid))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


_ramp = {}
ramp_sem = threading.Semaphore(2)


def analyze_ramp(vid, dur):
    """For smooth transitions: the silence at the start, the silence and the fade at the end, and how loud the song is (from 20 s of its start and 30 s of its end)."""
    if vid in _ramp:
        return _ramp[vid]
    if not FFMPEG:
        raise RuntimeError("no ffmpeg")
    import array
    url, hdrs = resolve_stream(vid)
    hh = "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())

    def pcm(ss, t):
        p = subprocess.run([FFMPEG, "-v", "error", "-headers", hh, "-ss", str(max(0, int(ss))), "-t", str(t), "-i", url, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                           capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        a = array.array("h")
        a.frombytes(p.stdout[: len(p.stdout) // 2 * 2])
        return a

    def levels(a):   # one level (dB) for every 50 ms
        out, n = [], 400
        for i in range(0, len(a) - n + 1, n):
            s = sum(x * x for x in a[i:i + n]) / n
            out.append(10 * math.log10(s / (32768.0 ** 2) + 1e-12))
        return out
    with ramp_sem:
        if vid in _ramp:
            return _ramp[vid]
        head = levels(pcm(0, 20))
        long_song = dur and dur > 50
        tail_ss = max(0, dur - 30) if long_song else 0
        tail = levels(pcm(tail_ss, 30)) if long_song else head
    TH = -48.0   # below this it counts as silence
    lead = next((i * 0.05 for i, v in enumerate(head) if v > TH), 0.0)
    last = next((i for i in range(len(tail) - 1, -1, -1) if tail[i] > TH), len(tail) - 1)
    tail_end = tail_ss + (last + 1) * 0.05 if long_song else dur
    trail = max(0.0, dur - tail_end) if dur else 0.0
    loud = [v for v in head if v > TH]
    body = tail[max(0, last - 160):max(1, last - 80)] if long_song else []   # 8 .. 4 s before the end
    body_db = sum(body) / len(body) if body else None
    quiet_from = None   # where the ending fades away: from here the level stays well under the body of the song
    if long_song and body_db is not None:
        for i in range(max(0, last - 400), last + 1):
            w = tail[i:last + 1]
            if w and sum(w) / len(w) < body_db - 10:
                quiet_from = tail_ss + i * 0.05
                break
    out = {"lead": round(min(lead, 10.0), 2), "trail": round(min(trail, 20.0), 2), "tail_end": round(tail_end, 2), "quiet_from": round(quiet_from, 2) if quiet_from else None,
           "loud": round(sum(loud) / len(loud), 1) if loud else None, "dur": dur}
    _ramp[vid] = out
    if len(_ramp) > 500:
        _ramp.pop(next(iter(_ramp)), None)
    return out


@app.get("/api/ramp/<vid>")
def ramp_route(vid):
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    try:
        dur = float(request.args.get("dur") or 0)
    except ValueError:
        dur = 0.0
    try:
        return jsonify(analyze_ramp(vid, dur))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


# ---------- loudness of a whole song (EBU R128: integrated LUFS + true peak), for the volume leveling ----------
LOUD_FILE = APP_DIR / "loudness.json"
_loud_lock = threading.Lock()
_read_sem = threading.Semaphore(2)   # whole songs read at the same time (it downloads the song)
_read_lock = threading.Lock()
_reading = {}   # song -> the lock of the reading that runs now
try:
    _loud = json.loads(LOUD_FILE.read_text(encoding="utf-8")) if LOUD_FILE.exists() else {}
    if not isinstance(_loud, dict):
        _loud = {}
except Exception:  # noqa: BLE001
    _loud = {}


def _loud_save():
    with _loud_lock:
        if len(_loud) > 5000:
            for k in list(_loud)[:1000]:
                _loud.pop(k, None)
        tmp = LOUD_FILE.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(_loud), encoding="utf-8")
            os.replace(tmp, LOUD_FILE)
        except OSError:
            pass


def _ebur128(inputs, timeout):
    """inputs: a list of ffmpeg input arguments (each a list). Returns (integrated LUFS, true peak dBTP) of all of them together."""
    args = [FFMPEG, "-hide_banner", "-nostats"]
    for a in inputs:
        args += a
    n = len(inputs)
    chain = ("".join(f"[{i}:a]" for i in range(n)) + f"concat=n={n}:v=0:a=1," if n > 1 else "") + "ebur128=peak=true:framelog=verbose"
    args += (["-filter_complex", chain] if n > 1 else ["-vn", "-af", chain]) + ["-f", "null", "-"]
    p = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    return _ebur_result(p.stderr.decode("utf-8", "replace"))


def _ebur_result(err):
    i = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", err)
    pk = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
    if not i or i[-1] == "-inf":
        raise RuntimeError("could not measure the loudness")
    tp = float(pk[-1]) if pk and pk[-1] != "-inf" else -60.0
    return float(i[-1]), tp


def _loud_src(key):
    """The ffmpeg input for a song: a YouTube id or 'local:<file>' (a saved MP3)."""
    if key.startswith("local:"):
        f = (MUSIC_DIR / key[6:]).resolve()
        if MUSIC_DIR.resolve() not in f.parents or not f.is_file():
            raise RuntimeError("no such file")
        return [], str(f)
    url, hdrs = resolve_stream(key)
    return ["-headers", "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())], url


def _loud_ok(key):
    """Measured, and it is still the same upload (an age-restricted song is played from another one, which can change)."""
    c = _loud.get(key)
    return bool(c and c.get("full") and c.get("v", "") == str(alt_cache.get(key) or ""))


def _song_read(key):
    """Reads the whole song ONE time and keeps both results: the loudness (loudness.json) and the shape for the player (peaks2.json).
    Two askers for the same song share one reading."""
    with _read_lock:
        lock = _reading.setdefault(key, threading.Lock())
    try:
        with lock:
            if key in _peaks and _loud_ok(key):
                return
            old = bool(_loud.get(key, {}).get("full"))   # (measured before, from another upload: the shape is not right any more either)
            with _read_sem:
                pre, src = _loud_src(key)
                p = subprocess.run([FFMPEG, "-hide_banner", "-nostats", *pre, "-i", src, "-vn", "-af", "ebur128=peak=true:framelog=verbose", "-ac", "1", "-ar", "11025", "-f", "s16le", "pipe:1"],
                                   capture_output=True, timeout=300, creationflags=(subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS) if os.name == "nt" else 0)
                log = p.stderr.decode("utf-8", "replace")
                want = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
                want = int(want[1]) * 3600 + int(want[2]) * 60 + float(want[3]) if want else 0
                if want and len(p.stdout) / 22050 < want * .9:   # (the connection broke: half a song says nothing about the whole one)
                    raise RuntimeError("the song could not be read to its end")
                try:
                    i, tp = _ebur_result(log)
                    _loud[key] = {**_loud.get(key, {}), "i": round(i, 1), "tp": round(tp, 1), "full": True, "v": str(alt_cache.get(key) or "")}
                    _loud_save()
                finally:
                    _peaks_make(key, p.stdout, old)
    finally:
        with _read_lock:
            _reading.pop(key, None)


def _loud_full(key):
    try:
        _song_read(key)
    except Exception as e:  # noqa: BLE001
        print("loudness:", key, str(e)[:120])


def loudness_of(key, dur, ahead=False):
    """The song's loudness. A song measured before: at once (from loudness.json). A new one that is playing: a quick estimate from three
    pieces of it, and the whole song is measured in the background (the page asks again). ahead: the song is only next in the queue, or a
    file on this PC, so there is time for the whole song and the estimate (extra requests) is left out."""
    c = _loud.get(key)
    if _loud_ok(key):
        return c
    if not FFMPEG:
        raise RuntimeError("no ffmpeg")
    if ahead or key.startswith("local:"):
        _song_read(key)
        if not _loud_ok(key):
            raise RuntimeError("could not measure the loudness")
        return _loud[key]
    if key not in _reading:
        threading.Thread(target=_loud_full, args=(key,), daemon=True).start()
    if c and not c.get("full"):
        return c
    pre, src = _loud_src(key)
    if dur and dur > 40:   # three pieces from the body of the song (not the intro and not the ending)
        ins = [pre + ["-ss", str(int(dur * f)), "-t", "7", "-i", src] for f in (0.3, 0.5, 0.7)]
    else:
        ins = [pre + ["-t", "25", "-i", src]]
    i, tp = _ebur128(ins, 60)
    if not _loud_ok(key):
        _loud[key] = {"i": round(i, 1), "tp": round(tp, 1), "full": False}
    return _loud[key]


@app.get("/api/loud/<path:key>")
def loud_route(key):
    if not (VID_RE.match(key) or (key.startswith("local:") and len(key) < 400)):
        return jsonify(error="bad id"), 400
    try:
        dur = float(request.args.get("dur") or 0)
    except ValueError:
        dur = 0.0
    try:
        r = loudness_of(key, dur, request.args.get("ahead") == "1")
        ch = request.args.get("ch", "").strip().lower()[:80]
        if ch and r.get("full") and r.get("a") != ch:   # (the author: a new song of the same author starts near the level of the others)
            r = _loud[key] = {**r, "a": ch}
            _loud_save()
        return jsonify(r)
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


@app.get("/api/loudmem")
def loudmem_route():
    """Every song measured so far: {id: [LUFS, true peak, author]}, so the page knows the level of a song before it starts."""
    return jsonify({k: [v["i"], v["tp"], v.get("a", "")] for k, v in list(_loud.items())[-3000:] if _loud_ok(k)})


# ---------- the shape of a song: how loud it is from the start to the end (drawn in the player instead of a plain slider) ----------
PEAKS_FILE = APP_DIR / "peaks2.json"
PEAKS_N = 1600
try:
    _peaks = json.loads(PEAKS_FILE.read_text(encoding="utf-8")) if PEAKS_FILE.exists() else {}
    if not isinstance(_peaks, dict):
        _peaks = {}
except Exception:  # noqa: BLE001
    _peaks = {}


def song_peaks(key):
    """The shape of the whole song in PEAKS_N slices: "peaks" = the loudest moments of a slice, "rms" = its body (both 0..100,
    on the same scale, so quiet parts look quiet and every hit stands where it is heard)."""
    if key in _peaks:
        return _peaks[key]
    if not FFMPEG:
        raise RuntimeError("no ffmpeg")
    if key not in _peaks:
        _song_read(key)
    if key not in _peaks:
        raise RuntimeError("could not read the song")
    return _peaks[key]


def _peaks_make(key, pcm, again=False):
    """The shape from 11025 Hz mono samples of the whole song."""
    if key in _peaks and not again:
        return
    import numpy as np
    a = np.abs(np.frombuffer(pcm[: len(pcm) // 2 * 2], dtype=np.int16).astype(np.float32))
    if a.size < 11025 * 5:
        return
    parts = np.array_split(a, PEAKS_N)
    top_v = np.array([np.percentile(q, 98) for q in parts])
    body = np.array([np.sqrt(np.mean(q * q)) for q in parts])
    ref = float(np.percentile(top_v, 99.5)) or 1.0
    low = float(np.percentile(body, 1))

    def scale(v, gamma):   # (the gamma opens up the differences of a loud master, which would be one flat block without it)
        s = np.clip((v - low * 0.5) / max(1.0, ref - low * 0.5), 0, 1) ** gamma
        return [int(round(2 + 98 * float(q))) for q in s]
    _peaks[key] = {"peaks": scale(top_v, 1.6), "rms": scale(body, 1.25)}
    while len(_peaks) > 250:
        _peaks.pop(next(iter(_peaks)), None)
    try:
        tmp = PEAKS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(_peaks, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, PEAKS_FILE)
    except OSError:
        pass


@app.get("/api/peaks/<path:key>")
def peaks_route(key):
    if not (VID_RE.match(key) or (key.startswith("local:") and len(key) < 400)):
        return jsonify(error="bad id"), 400
    try:
        return jsonify(song_peaks(key))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


_mash = {}
def analyze_mash(vid, dur):
    """What a mashup needs to know about a song: tempo, the time of a downbeat, the key and how loud it is (from a minute of the song, see mashdsp.py)."""
    if vid in _mash:
        return _mash[vid]
    if not FFMPEG:
        raise RuntimeError("no ffmpeg")
    import numpy as np
    import mashdsp
    url, hdrs = resolve_stream(vid)
    hh = "".join(f"{k}: {v}\r\n" for k, v in hdrs.items())
    ss = int(min(max(0.0, dur * 0.25), max(0.0, dur - 65))) if dur > 75 else 0
    with bpm_sem:
        if vid in _mash:
            return _mash[vid]
        p = subprocess.run([FFMPEG, "-v", "error", "-headers", hh, "-ss", str(ss), "-t", "60", "-i", url, "-vn", "-ac", "1", "-ar", str(mashdsp.SR), "-f", "f32le", "pipe:1"],
                           capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        x = np.frombuffer(p.stdout[: len(p.stdout) // 4 * 4], dtype=np.float32)
        res = mashdsp.analyze(x)
    if not res:
        raise RuntimeError("the song is too short to measure")
    out = {**res, "t0": round(ss + res["t0"], 3), "p0": round(ss + res.get("p0", res["t0"]), 3), "dur": dur}
    _mash[vid] = out
    if len(_mash) > 300:
        _mash.pop(next(iter(_mash)), None)
    return out

_mash_parts = {}


@app.get("/api/mash/<vid>/parts")
def mash_parts(vid):
    """What only the separated song can tell: where somebody sings ([from, to] of every phrase) and how the beat wanders from an even grid."""
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    if vid in _mash_parts:
        return jsonify(_mash_parts[vid])
    import numpy as np
    import mashdsp
    voc, inst = sep_files(vid)
    if not voc.is_file() or not inst.is_file():
        return jsonify(error="not separated"), 409
    try:
        bpm, t0 = float(request.args.get("bpm") or 0), float(request.args.get("t0") or 0)
    except ValueError:
        return jsonify(error="bad numbers"), 400

    def load(f):
        p = subprocess.run([FFMPEG, "-v", "error", "-nostdin", "-i", str(f), "-ac", "1", "-ar", str(mashdsp.SR), "-f", "f32le", "pipe:1"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        return np.frombuffer(p.stdout[: len(p.stdout) // 4 * 4], dtype=np.float32)
    try:
        said = [a["lines"] for k, a in list(LYAL_CACHE.items()) if k.startswith(vid + "|") and a.get("ok") and a.get("text") and a.get("way") == "song"]
        lines = [[o["w"][0][0], o["e"]] for o in (said[-1] if said else []) if o and o.get("w") and o.get("e")]   # (the words of the lyrics, placed on the voice)
        out = {"sung": mashdsp.phrases(load(voc), lines), "drift": mashdsp.drift(load(inst), bpm, t0) if 40 < bpm < 260 else []}
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502
    _mash_parts[vid] = out
    while len(_mash_parts) > 60:
        _mash_parts.pop(next(iter(_mash_parts)))
    return jsonify(out)


@app.get("/api/mash/<vid>")
def mash_route(vid):
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    try:
        dur = float(request.args.get("dur") or 0)
    except ValueError:
        dur = 0.0
    try:
        return jsonify(analyze_mash(vid, dur))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


@app.get("/api/jam/g/bpm/<vid>")
def jam_g_bpm(vid):
    ok = jam_rule(request.args.get("c", ""), "video")
    if ok is None:
        return jsonify(error="nojam"), 404
    if not ok:
        return jsonify(error="The host turned this off"), 403
    return bpm_route(vid)


_stats = {}


def video_stats(vid):
    """How many views and likes the video has on YouTube (kept for 30 minutes)."""
    c = _stats.get(vid)
    if c and time.time() - c[1] < 1800:
        return c[0]
    yt_gate()
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, "socket_timeout": 12}) as ydl:
        info = ydl.extract_info("https://www.youtube.com/watch?v=" + vid, download=False, process=False)
    def num(k):
        v = info.get(k)
        return int(v) if isinstance(v, (int, float)) and v >= 0 else None
    out = {"views": num("view_count"), "likes": num("like_count")}
    _stats[vid] = (out, time.time())
    if len(_stats) > 300:
        _stats.pop(next(iter(_stats)), None)
    return out


@app.get("/api/stats/<vid>")
def stats_route(vid):
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    try:
        return jsonify(video_stats(vid))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


AUTHOR = "Renderr"   # who made this app (kept in the code on purpose)
_WATERMARK = base64.b16encode(hmac.new(b"MsCH.\x43OM", AUTHOR.encode(), "sha256").digest()[:8]).decode()   # a fingerprint of the maker: shown in the hidden admin window
START_TS = time.time()
_sinfo, _ainfo = {}, {}
MV_YES = re.compile(r"official (music )?video|music video|\(video\)|\[mv\]|\bm/v\b|official clip|videoclip|clip officiel", re.I)
MV_NO = re.compile(r"lyric|audio|visuali[sz]er|slowed|reverb|sped up|nightcore|full album|8d|karaoke", re.I)
WIKI_MUSIC = re.compile(r"\b(band|singer|musician|rapper|duo|group|DJ|composer|songwriter|producer|vocalist|guitarist|album|music)\b", re.I)


def song_info(vid):
    """What the Now playing panel shows about a song: views, likes, date, channel size, tags, a short description, and whether it is a music video."""
    c = _sinfo.get(vid)
    if c and time.time() - c[1] < 1800:
        return c[0]
    yt_gate()
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, "socket_timeout": 12}) as ydl:
        info = ydl.extract_info("https://www.youtube.com/watch?v=" + vid, download=False, process=False)
    def num(k):
        v = info.get(k)
        return int(v) if isinstance(v, (int, float)) and v >= 0 else None
    title = str(info.get("title") or "")
    channel = str(info.get("uploader") or info.get("channel") or "")
    up = str(info.get("upload_date") or "")
    desc = re.sub(r"https?://\S+", "", str(info.get("description") or ""))
    desc = re.sub(r"\s+", " ", desc).strip()[:420]
    dur = int(info.get("duration") or 0)
    video = not channel.endswith(" - Topic") and not MV_NO.search(title) and 0 < dur <= 900
    if MV_YES.search(title) and dur > 0:
        video = True
    out = {"views": num("view_count"), "likes": num("like_count"), "followers": num("channel_follower_count"),
           "upload": f"{up[:4]}-{up[4:6]}-{up[6:8]}" if len(up) == 8 else "", "channel": channel[:100], "duration": dur,
           "tags": [str(x)[:30] for x in (info.get("tags") or [])[:8]], "desc": desc, "video": bool(video)}
    _sinfo[vid] = (out, time.time())
    if len(_sinfo) > 300:
        _sinfo.pop(next(iter(_sinfo)), None)
    return out


@app.get("/api/songinfo/<vid>")
def songinfo_route(vid):
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    try:
        return jsonify(song_info(vid))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502


def artist_info(name):
    """A short biography and a picture from Wikipedia (only the artist's name is sent). Empty when nothing fits."""
    name = re.sub(r"\s*-\s*Topic$|VEVO$", "", name.strip(), flags=re.I).strip()[:80]
    key = name.lower()
    if key in _ainfo:
        return _ainfo[key]
    out = {"name": name, "bio": "", "img": "", "url": ""}
    def get(u):
        req = urllib.request.Request(u, headers={"User-Agent": "MsCH.mp3/1.0 (music player)", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=6) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    norm = lambda x: re.sub(r"[^a-z0-9]", "", re.sub(r"\s*[&+]\s*", " and ", x.lower()))   # ("Florence + The Machine" is "Florence and the Machine")
    want = norm(name)
    titles = []
    try:
        try:
            s = get("https://en.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit=6&srsearch=" + quote_plus(name + " musician band singer"))
            titles += [h.get("title") or "" for h in (s.get("query") or {}).get("search") or []]   # (the most fitting page first)
        except Exception:  # noqa: BLE001
            pass
        titles += [name, name + " (band)", name + " (musician)", name + " (singer)", name + " (musical project)", name + " (rapper)"]
        for title in titles:
            if norm(re.sub(r"\s*\(.*?\)\s*$", "", title)) != want:   # the page must be about the artist itself (not a song or an album of theirs)
                continue
            try:
                p = get("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_"), safe=""))
            except Exception:  # noqa: BLE001
                continue
            ex = str(p.get("extract") or "")
            if p.get("type") == "disambiguation" or not WIKI_MUSIC.search(ex):
                continue
            if norm(re.sub(r"\s*\(.*?\)\s*$", "", str(p.get("title") or ""))) != want:   # (a redirect to a song or an album is not the artist)
                continue
            bio = ex[:420]
            if len(ex) > 420 and "." in bio:
                bio = bio[:bio.rfind(".") + 1] or bio
            out.update(bio=bio, img=str((p.get("thumbnail") or {}).get("source") or ""), url=str(((p.get("content_urls") or {}).get("desktop") or {}).get("page") or ""))
            break
    except Exception:  # noqa: BLE001
        return out   # (not cached: it may be the connection)
    _ainfo[key] = out
    if len(_ainfo) > 200:
        _ainfo.pop(next(iter(_ainfo)), None)
    return out


# ---------- more facts about a song: the open Deezer catalogue (no account, no key; only the artist and the song name are sent) ----------
_dz_song = {}
_SONG_JUNK = re.compile(r"[\(\[].*?[\)\]]|\b(official|video|audio|lyrics?|visuali[sz]er|hd|4k|mv)\b|\b(feat|ft)\.? .*$", re.I)


_FEAT_TAIL = re.compile(r"\s*[(\[]?\s*\b(?:feat\.?|ft\.?|featuring)\s.*$", re.I)   # ("SEE YOU AGAIN featuring Kali Uchis" is "See You Again")


def song_facts(title, channel):
    """Album, release date, label, genres, tempo and popularity of a song, when Deezer has exactly this song. Empty otherwise."""
    artist = artist_of({"title": title, "channel": channel})
    name = title.split(" - ", 1)[1] if " - " in title else title
    name = _FEAT_TAIL.sub("", _SONG_JUNK.sub(" ", name).split("|")[0]).strip(" -\"'")
    key = _nrm(artist) + "|" + _nrm(name)
    if not _nrm(name) or not _nrm(artist):
        return {}
    if key in _dz_song:
        return _dz_song[key]
    out = {}
    try:
        res = (_dz_get("search?limit=15&q=" + quote_plus(f"{artist} {name}")) or {}).get("data") or []
        want, who = _nrm(name), _nrm(artist)
        same = [t for t in res if _nrm(_FEAT_TAIL.sub("", _SONG_JUNK.sub(" ", str(t.get("title") or "")))) == want
                and (who in _nrm((t.get("artist") or {}).get("name")) or _nrm((t.get("artist") or {}).get("name")) in who)]
        if same:
            t = max(same, key=lambda t: t.get("rank") or 0)
            full = _dz_get(f"track/{int(t['id'])}") or {}
            alb = _dz_get(f"album/{int((t.get('album') or {}).get('id') or 0)}") or {}
            out = {"album": str(alb.get("title") or "")[:120], "kind": str(alb.get("record_type") or "")[:12],
                   "released": str(full.get("release_date") or alb.get("release_date") or "")[:10], "label": str(alb.get("label") or "")[:80],
                   "genres": [str(g.get("name") or "")[:30] for g in ((alb.get("genres") or {}).get("data") or [])[:3]],
                   "bpm": round(full.get("bpm") or 0), "rank": int(t.get("rank") or 0), "explicit": bool(t.get("explicit_lyrics")),
                   "track": int(full.get("track_position") or 0), "tracks": int(alb.get("nb_tracks") or 0),
                   "dur": int(full.get("duration") or t.get("duration") or 0)}
    except Exception:  # noqa: BLE001
        return {}   # (not cached: it may be the connection)
    _dz_song[key] = out
    if len(_dz_song) > 300:
        _dz_song.pop(next(iter(_dz_song)), None)
    return out


@app.get("/api/songfacts")
def songfacts_route():
    return jsonify(song_facts(request.args.get("title", "")[:200], request.args.get("channel", "")[:120]))


_cover_img = {}


@app.get("/api/coverimg/<vid>")
def cover_img(vid):
    """The picture of a YouTube song through the app itself, so that the 3D scenes may draw it (only that one picture address)."""
    if not re.fullmatch(r"[\w-]{11}", vid):
        abort(404)
    if vid not in _cover_img:
        try:
            req = urllib.request.Request(f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", headers={"User-Agent": "MsCH.mp3/1.0 (music player)"})
            with urllib.request.urlopen(req, timeout=6) as r:
                _cover_img[vid] = r.read(600_000)
        except Exception:  # noqa: BLE001
            abort(404)
        if len(_cover_img) > 40:
            _cover_img.pop(next(iter(_cover_img)), None)
    return Response(_cover_img[vid], mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.get("/api/artist-info")
def artist_info_route():
    name = request.args.get("name", "")
    if not name.strip():
        return jsonify(name="", bio="", img="", url="")
    return jsonify(artist_info(name))


# ---------- the author page: what the open catalogues know about an artist, following, and links ----------
# Deezer (open, no account) gives the fans, the popular songs and the releases; Wikidata knows the artist's Spotify page.
# Spotify itself gives its "verified" tick and listener numbers to nobody without an account of the app's owner, so they are not shown.

# What the catalogues answered is kept on this PC (catalog.json), so a page that was opened once is there at once, also after a restart.
# An old answer is shown straight away and renewed in the background.
CAT_FILE = APP_DIR / "catalog.json"
try:
    _cat = json.loads(CAT_FILE.read_text(encoding="utf-8"))
    if not isinstance(_cat, dict):
        _cat = {}
except (OSError, ValueError):
    _cat = {}
_cat_lock = threading.Lock()
_cat_busy = {}   # key -> the lock of whoever is fetching it right now
_cat_timer = [None]
_cat_renew = set()   # answers being renewed in the background


def _cat_save():
    with _cat_lock:
        _cat_timer[0] = None
        while len(_cat) > 2500:
            _cat.pop(min(_cat, key=lambda k: _cat[k][0]), None)
        try:
            tmp = CAT_FILE.with_name("catalog.tmp")
            tmp.write_text(json.dumps(_cat, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, CAT_FILE)
        except OSError:
            pass


def cached(key, ttl, build, keep=bool):
    """The kept answer for `key`, or what build() gives. keep(answer) says whether it is worth keeping (not when the internet failed)."""
    def run():
        with _cat_lock:
            lock = _cat_busy.setdefault(key, threading.RLock())
        got = lock.acquire(timeout=20)   # two askers at once: one fetches, the other gets the same answer (RLock + a limit: a lookup that used the same key inside itself once waited forever and blocked every other request)
        try:
            hit = _cat.get(key)
            if hit and time.time() - hit[0] < ttl:
                return hit[1]
            val = build()
            if keep(val):
                with _cat_lock:
                    _cat[key] = [time.time(), val]
                    if _cat_timer[0] is None:
                        _cat_timer[0] = threading.Timer(1.5, _cat_save)
                        _cat_timer[0].daemon = True
                        _cat_timer[0].start()
            return val
        finally:
            if got:
                lock.release()
    hit = _cat.get(key)
    if hit:
        age = time.time() - hit[0]
        if age < ttl:
            return hit[1]
        if age < 30 * 86400:   # old, but good enough to show while it is renewed
            if key not in _cat_renew:
                _cat_renew.add(key)

                def again():
                    try:
                        run()
                    except Exception:  # noqa: BLE001
                        pass
                    finally:
                        _cat_renew.discard(key)
                threading.Thread(target=again, daemon=True).start()
            return hit[1]
    return run()


def kept(key):
    hit = _cat.get(key)
    return hit[1] if hit and time.time() - hit[0] < 30 * 86400 else None


def _web_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MsCH.mp3/1.0 (music player)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=7) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def spotify_id(name):
    """The id of the artist's Spotify page as Wikidata lists it ('' when it does not)."""
    try:
        found = _web_json("https://www.wikidata.org/w/api.php?action=wbsearchentities&format=json&language=en&type=item&limit=7&search=" + quote_plus(name))
        ids = [h.get("id") for h in found.get("search") or [] if _nrm(h.get("label")) == _nrm(name) or _nrm((h.get("match") or {}).get("text")) == _nrm(name)]
        if not ids:
            return ""
        ent = _web_json("https://www.wikidata.org/w/api.php?action=wbgetentities&format=json&props=claims&ids=" + "|".join(ids[:7])).get("entities") or {}
        for i in ids:
            for claim in ((ent.get(i) or {}).get("claims") or {}).get("P1902") or []:
                v = str((((claim.get("mainsnak") or {}).get("datavalue")) or {}).get("value") or "")
                if re.fullmatch(r"[A-Za-z0-9]{22}", v):
                    return v
    except Exception:  # noqa: BLE001
        pass
    return ""


def yt_verified(name):
    """True when YouTube shows the verified tick on the artist's own channel, False when it was found without it, None when unknown."""
    if bot_wait():
        return None
    own = {_nrm(name) + tail for tail in ("", "vevo", "official", "music", "officialmusic")}
    try:
        with yt_dlp.YoutubeDL({**FLAT, "playlistend": 12}) as ydl:
            res = ydl.extract_info("ytsearch12:" + name, download=False)
        mine = [e for e in res.get("entries") or [] if e and _nrm(e.get("channel") or e.get("uploader")) in own]
        return any(e.get("channel_is_verified") for e in mine) if mine else None
    except Exception:  # noqa: BLE001
        return None


def _page(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; MsCH.mp3 music player)", "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return r.read(1_500_000).decode("utf-8", "replace")


def spotify_public(sid):
    """What Spotify shows to anyone about an artist: monthly listeners and photo (from the page's link preview) and the top songs
    (from the page of its embeddable player). No account, no key; only the artist's id is asked for. {} when it does not answer."""
    out = {}
    if not re.fullmatch(r"[A-Za-z0-9]{22}", sid or ""):
        return out

    def preview():
        try:
            h = _page("https://open.spotify.com/artist/" + sid)
            meta = dict(re.findall(r'<meta (?:property|name)="(og:title|og:description|og:image)" content="([^"]*)"', h))
            m = re.search(r"([\d.,]+\s?[KMB]?) monthly listeners", meta.get("og:description", ""))
            if m:
                out["listeners"] = m.group(1).replace(" ", "")
            if str(meta.get("og:image", "")).startswith("https://i.scdn.co/"):
                out["img"] = meta["og:image"][:300]
        except Exception:  # noqa: BLE001
            pass

    def player():
        try:
            h = _page("https://open.spotify.com/embed/artist/" + sid)
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
            ent = json.loads(m.group(1))["props"]["pageProps"]["state"]["data"]["entity"]
            out["top"] = [{"title": str(t.get("title") or "")[:90], "artist": str(t.get("subtitle") or "").replace("\xa0", " ")[:80],
                           "album": "", "cover": "", "dur": int(t.get("duration") or 0) // 1000, "uri": str(t.get("uri") or "")}
                          for t in (ent.get("trackList") or [])[:10] if t.get("title")]
        except Exception:  # noqa: BLE001
            pass
    both = [threading.Thread(target=preview), threading.Thread(target=player)]
    for t in both:
        t.start()
    for t in both:
        t.join()
    return out


def spotify_cover(uri):
    """The picture Spotify itself gives to anyone who shows a link to this song ('' when it does not answer)."""
    m = re.fullmatch(r"spotify:track:([A-Za-z0-9]{22})", uri or "")
    if not m:
        return ""
    try:
        u = str(json.loads(_page("https://open.spotify.com/oembed?url=https://open.spotify.com/track/" + m.group(1))).get("thumbnail_url") or "")
        return u[:300] if re.match(r"https://[a-z0-9.-]+\.(scdn\.co|spotifycdn\.com)/", u) else ""
    except Exception:  # noqa: BLE001
        return ""


def dz_top(aid):
    out = []
    try:
        for t in (_dz_get(f"artist/{int(aid)}/top?limit=10") or {}).get("data") or []:
            al = t.get("album") or {}
            out.append({"title": str(t.get("title") or "")[:90], "artist": str((t.get("artist") or {}).get("name") or "")[:80], "album": str(al.get("title") or "")[:90],
                        "cover": str(al.get("cover_medium") or al.get("cover") or ""), "dur": int(t.get("duration") or 0)})
    except Exception:  # noqa: BLE001
        pass
    return out


def dz_releases(aid):
    """Albums, EPs and singles, newest first, each once: of several editions the plain one, under the date it first came out."""
    out, seen, extra = [], {}, re.compile(r"\b(deluxe|remaster\w*|edition|anniversary|expanded|bonus|mix(es)?|vault|version|commentary|instrumentals?)\b|\s/\s", re.I)
    try:
        rows = []
        for page in range(4):   # (Prince has more than a hundred: the old ones were missing)
            got = _dz_get(f"artist/{int(aid)}/albums?limit=100" + (f"&index={page * 100}" if page else "")) or {}
            rows += got.get("data") or []
            if not got.get("next") or not got.get("data"):
                break
        for a in sorted(rows, key=lambda a: (bool(extra.search(str(a.get("title") or ""))), str(a.get("release_date") or ""))):
            kind = str(a.get("record_type") or "")
            k = (kind == "single", _nrm(re.sub(r"[\(\[].*?[\)\]]", "", str(a.get("title") or ""))))
            if kind not in ("album", "ep", "single") or not k[1] or re.search(r"\b(karaoke|commentary)\b", str(a.get("title") or ""), re.I):
                continue
            date = str(a.get("release_date") or "")[:10]
            if k in seen:
                if date[:4] > "1900" and date < seen[k]["date"]:
                    seen[k]["date"] = date
                continue
            name = re.sub(r"\s*[\(\[][^\)\]]*\bremaster\w*[^\)\]]*[\)\]]", "", str(a.get("title") or ""), flags=re.I).strip()
            seen[k] = {"id": a.get("id"), "title": (name or str(a.get("title") or ""))[:90], "date": date, "type": kind, "cover": str(a.get("cover_medium") or a.get("cover") or "")}
            out.append(seen[k])
    except Exception:  # noqa: BLE001
        return []
    out.sort(key=lambda r: r["date"], reverse=True)
    small = [r["id"] for r in out if r["type"] == "single"][:60]   # (every album, and the newest singles)
    return [r for r in out if r["type"] != "single" or r["id"] in small][:200]


def _it_get(path):
    req = urllib.request.Request("https://itunes.apple.com/" + path, headers={"User-Agent": "MsCH.mp3/1.0 (music player)"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8", "replace")).get("results") or []


def it_releases(name):
    """The releases of an author in Apple's open catalogue (ids are "it<number>"): the artist is found first, then everything he made."""
    out, seen = [], set()
    try:
        shop = "&country=UA" if re.search("[а-яіїєґё]", name.lower()) else ""
        who = [a for a in _it_get("search?entity=musicArtist&limit=8&term=" + quote_plus(name) + shop) if songid.by(name, a.get("artistName")) >= .92 and a.get("artistId")]
        rows = []
        for a in who[:2]:
            rows = [x for x in _it_get(f"lookup?id={int(a['artistId'])}&entity=album&limit=200" + shop) if x.get("collectionId")]
            if rows:
                break
        rows = rows or [a for a in _it_get("search?entity=album&limit=100&term=" + quote_plus(name) + shop) if songid.alike(name, a.get("artistName")) >= .92]
        for a in sorted(rows, key=lambda a: str(a.get("releaseDate") or ""), reverse=True):
            full = str(a.get("collectionName") or "")
            title = re.sub(r"\s+-\s+(Single|EP)$", "", full)
            kind = "single" if full.endswith("- Single") else "ep" if full.endswith("- EP") else "album"
            if not a.get("collectionId") or (kind, title.casefold()) in seen:
                continue
            seen.add((kind, title.casefold()))
            out.append({"id": f"it{int(a['collectionId'])}", "title": title[:90], "date": str(a.get("releaseDate") or "")[:10], "type": kind,
                        "cover": str(a.get("artworkUrl100") or "").replace("100x100", "300x300"), "genre": str(a.get("primaryGenreName") or "")})
    except Exception:  # noqa: BLE001
        _dz_fails[0] += 1   # (refused or no internet: not "nothing there", so it is not remembered)
        return []
    return out[:80]


def all_releases(a, b):
    """Two discographies as one, newest first, every record once."""
    out, seen = [], set()
    for r in list(a) + list(b):
        k = (r["type"] == "single", _nrm(re.sub(r"[\(\[].*?[\)\]]", "", r["title"])))
        if k[1] and k not in seen:
            seen.add(k)
            out.append(r)
    return sorted(out, key=lambda r: r.get("date") or "", reverse=True)[:80]


def it_album(cid):
    def build():
        try:
            rows = _it_get(f"lookup?entity=song&limit=200&id={int(cid)}")
            a = next(r for r in rows if r.get("wrapperType") == "collection")
            rows.sort(key=lambda r: (int(r.get("discNumber") or 0), int(r.get("trackNumber") or 0)))
            tr = [{"title": str(r.get("trackName") or "")[:110], "artist": str(r.get("artistName") or "")[:80], "dur": int((r.get("trackTimeMillis") or 0) / 1000)} for r in rows if r.get("wrapperType") == "track"]
            if not tr:
                return {}
            full = str(a.get("collectionName") or "")
            return {"id": f"it{int(cid)}", "title": re.sub(r"\s+-\s+(Single|EP)$", "", full)[:110], "artist": str(a.get("artistName") or "")[:80], "cover": str(a.get("artworkUrl100") or "").replace("100x100", "600x600"),
                    "date": str(a.get("releaseDate") or "")[:10], "type": "single" if full.endswith("- Single") else "ep" if full.endswith("- EP") else "album", "fans": 0, "genre": str(a.get("primaryGenreName") or ""), "tracks": tr[:100]}
        except Exception:  # noqa: BLE001
            return {}
    return cached(f"italb|{int(cid)}", 7 * 86400, build)


def dz_album(aid):
    """One album of the open catalogue with its songs, genre and fans: {} when it cannot be had."""
    def build():
        try:
            a = _dz_get(f"album/{int(aid)}") or {}
            rows = ((a.get("tracks") or {}).get("data")) or []
            if int(a.get("nb_tracks") or 0) > len(rows):
                rows = ((_dz_get(f"album/{int(aid)}/tracks?limit=200") or {}).get("data")) or rows
            who = str((a.get("artist") or {}).get("name") or "")[:80]
            tracks = [{"title": str(t.get("title") or "")[:110], "artist": str((t.get("artist") or {}).get("name") or who)[:80], "dur": int(t.get("duration") or 0)}
                      for t in rows[:200] if t.get("title")]
            if not tracks:
                return {}
            return {"id": int(a.get("id")), "title": str(a.get("title") or "")[:110], "artist": who,
                    "cover": str(a.get("cover_big") or a.get("cover_medium") or ""), "date": str(a.get("release_date") or "")[:10],
                    "type": str(a.get("record_type") or "album"), "fans": int(a.get("fans") or 0),
                    "genre": ", ".join(str(g.get("name")) for g in (((a.get("genres") or {}).get("data")) or [])[:2] if g.get("name")), "tracks": tracks}
        except Exception:  # noqa: BLE001
            return {}
    return cached(f"alb|{int(aid)}", 7 * 86400, build)


def _dz_find(path, field, artist, name, limit):
    """A search in the catalogue by artist and name. Its exact form (artist:"" album:"") often answers with nothing, so the two are
    then asked as plain words. The caller must check the answers itself."""
    a, n = (artist or "").replace('"', " "), (name or "").replace('"', " ")
    rows = []
    for q in ([f'artist:"{a}" {field}:"{n}"', f"{a} {n}"] if a else [n]):
        rows = (_dz_get(f"{path}?limit={limit}&q=" + quote_plus(q)) or {}).get("data") or []
        if rows:
            break
    return rows


def dz_album_find(artist, title):
    """The id of an album by its artist and name (0 when the catalogue does not have exactly that)."""
    plain = lambda x: _nrm(re.sub(r"[\(\[].*?[\)\]]|\b(full album|official|deluxe|remaster\w*)\b", " ", x or "", flags=re.I))
    name = re.sub(r"(?i)\s*[\(\[]?\b(full album|official album)\b[\)\]]?", " ", title or "").strip()
    if " - " in name:   # "Artist - Album" as videos are named
        left, right = name.split(" - ", 1)
        if not artist or _nrm(left) in _nrm(artist) or _nrm(artist) in _nrm(left):
            artist, name = left, right
    artist = re.sub(r"(?i)\s*-\s*topic$|vevo$", "", artist or "").strip()
    if not plain(name):
        return 0

    def build():
        try:
            rows = _dz_find("search/album", "album", artist, name, 15)
            for a in rows:
                got, who = plain(a.get("title")), _nrm((a.get("artist") or {}).get("name"))
                if got == plain(name) and (not artist or who in _nrm(artist) or _nrm(artist) in who):
                    return int(a["id"])
        except Exception:  # noqa: BLE001
            pass
        return 0
    return cached("albid2|" + _nrm(artist) + "|" + plain(name), 7 * 86400, build)


def prof_fast(name):
    """The quick half of the author page (one catalogue): photo, fans, genre, popular songs, releases."""
    def build():
        fails = _dz_fails[0]
        out = dz_first(build1)()
        if _dz_fails[0] != fails:
            out["partial"] = True
        return out

    def build1():
        from concurrent.futures import ThreadPoolExecutor
        dz_artist_by_songs(name)
        dz = dz_artist(name) or {}
        out = {"name": dz.get("name") or plain_artist(name), "img": dz.get("img") or "", "fans": dz.get("fans") or 0, "genre": "", "top": [], "releases": [], "topFrom": "deezer",
               "deezer": f"https://www.deezer.com/artist/{int(dz['id'])}" if dz.get("id") else ""}
        if not dz.get("id"):
            out["releases"] = it_releases(plain_artist(name))
            out["genre"] = next((r["genre"] for r in out["releases"] if r.get("genre")), "")
            return out
        with ThreadPoolExecutor(max_workers=2) as ex:
            top, rel = ex.submit(dz_first(dz_top), dz["id"]), ex.submit(dz_first(dz_releases), dz["id"])
            out["top"], out["releases"] = top.result(), rel.result()
        if sum(1 for r in out["releases"] if r["type"] != "single") < 2:   # (known there, but its records are missing: the other catalogue fills them in)
            out["releases"] = all_releases(out["releases"], it_releases(out["name"]) or (it_releases(name) if _nrm(name) != _nrm(out["name"]) else []))
        if not any(str(r.get("id")).isdigit() for r in out["releases"]):
            out["genre"] = next((r["genre"] for r in out["releases"] if r.get("genre")), "")
            return out
        full = [r for r in out["releases"] if r["type"] == "album"] or out["releases"]
        picks = list({r["id"]: r for r in out["releases"][:1] + full[:1] if str(r.get("id") or "").isdigit()}.values())
        with ThreadPoolExecutor(max_workers=2) as ex:
            got = list(ex.map(dz_first(lambda r: dz_album(r["id"])), picks))
        for r, a in zip(picks, got):
            if a:
                r["genre"], r["fans"], r["n"] = a.get("genre", ""), a.get("fans", 0), len(a["tracks"])
        out["genre"] = next((a["genre"] for a in reversed(got) if a and a.get("genre")), "")
        return out
    return cached("fast4|" + _nrm(name), 86400, build, keep=lambda v: bool(v.get("top") or v.get("releases")) and not v.get("partial"))


def adb_wide(name):
    """A wide photo of the author (16:9 'fanart' or wide thumb) from TheAudioDB, for the head of the author page; '' when it has none."""
    try:
        req = urllib.request.Request("https://www.theaudiodb.com/api/v1/json/123/search.php?s=" + quote_plus(name), headers={"User-Agent": "MsCH.mp3/1.0 (music player)", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=8) as f:
            r = json.loads(f.read().decode("utf-8", "replace"))
        for a in (r or {}).get("artists") or []:
            if _nrm(a.get("strArtist")) != _nrm(name):
                continue
            for k in ("strArtistFanart", "strArtistFanart2", "strArtistWideThumb"):
                u = str(a.get(k) or "")
                if u.startswith("https://"):
                    return u[:300]
    except Exception:  # noqa: BLE001
        pass
    return ""


def wiki_wide(name):
    """The Wikipedia picture of the author when it is a wide photo (a stage or press shot), else ''."""
    try:
        u = ("https://en.wikipedia.org/w/api.php?action=query&format=json&prop=pageimages&piprop=original%7Cthumbnail&pithumbsize=1400&redirects=1&titles=" + quote_plus(name))
        req = urllib.request.Request(u, headers={"User-Agent": "MsCH.mp3/1.0 (music player)"})
        with urllib.request.urlopen(req, timeout=7) as f:
            pages = (json.loads(f.read().decode("utf-8", "replace")).get("query") or {}).get("pages") or {}
        for pg in pages.values():
            o = pg.get("original") or {}
            w, h = int(o.get("width") or 0), int(o.get("height") or 1)
            if w >= 900 and w / h >= 1.3 and str(o.get("source", "")).startswith("https://") and not str(o.get("source")).lower().endswith(".svg"):
                return str((pg.get("thumbnail") or {}).get("source") or o["source"])[:400]   # (not the original: it can weigh 20 MB)
    except Exception:  # noqa: BLE001
        pass
    return ""


def face_box(url):
    """The biggest face on a photo, by Windows' own face detector (Windows.Media.FaceAnalysis): (cx, cy, h) as parts of the
    picture, and the picture's width/height; None when there is no face or no detector."""
    try:
        import asyncio
        from winrt.windows.media.faceanalysis import FaceDetector
        from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
        from winrt.windows.storage.streams import DataWriter
    except Exception:  # noqa: BLE001
        return None
    r = subprocess.run([FFMPEG, "-v", "error", "-protocol_whitelist", "https,tls,tcp,crypto,httpproxy", "-i", url, "-vf", "scale=480:-2", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"],
                       capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    px, w = r.stdout, 480
    h = len(px) // w
    if h < 40:
        return None

    async def run():
        dw = DataWriter()
        dw.write_bytes(bytearray(px[:w * h]))
        bmp = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.GRAY8, w, h)
        det = await FaceDetector.create_async()
        return [(f.face_box.x, f.face_box.y, f.face_box.width, f.face_box.height) for f in await det.detect_faces_async(bmp)]
    try:
        fs = asyncio.run(run())
    except Exception:  # noqa: BLE001
        return None
    if not fs:
        return {"ar": round(w / h, 3)}
    x, y, fw, fh = max(fs, key=lambda b: b[2] * b[3])
    return {"cx": round((x + fw / 2) / w, 3), "cy": round((y + fh / 2) / h, 3), "fh": round(fh / h, 3), "ar": round(w / h, 3)}


def img_focus(url):
    """Where the face is in a photo, roughly: (x, y) in percent, for background-position. Skin-coloured pixels are found
    (YCbCr range), weighted to the upper part of the picture where faces are; (50, 30) when nothing is found."""
    import numpy as np
    url = re.sub(r"/1\d00x1\d00-", "/500x500-", url) if "dzcdn.net" in url else url   # (the small copy of the same photo: it is here three times sooner)
    def build():
        f = face_box(url)
        if f and f.get("cx") is not None:
            return {"x": round(f["cx"] * 100), "y": round(f["cy"] * 100), "fh": f["fh"], "ar": f["ar"], "face": True}
        try:
            r = subprocess.run([FFMPEG, "-v", "error", "-protocol_whitelist", "https,tls,tcp,crypto,httpproxy", "-i", url, "-vf", "scale=96:-2", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
                               capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            px = np.frombuffer(r.stdout, np.uint8)
            if px.size < 96 * 20 * 3:
                return {"x": 50, "y": 30}
            h = px.size // (96 * 3)
            im = px[:96 * h * 3].reshape(h, 96, 3).astype(np.float32)
            R, G, B = im[..., 0], im[..., 1], im[..., 2]
            Y = .299 * R + .587 * G + .114 * B
            cb = 128 - .168736 * R - .331264 * G + .5 * B
            cr = 128 + .5 * R - .418688 * G - .081312 * B
            skin = (cr > 135) & (cr < 175) & (cb > 85) & (cb < 135) & (Y > 50)
            if skin.sum() < 0.01 * skin.size or float(np.std(cr)) < 2:   # (no colour, e.g. a black and white photo: where the detail is, faces and eyes carry the most)
                gy, gx = np.abs(np.diff(Y, axis=0))[:, :-1], np.abs(np.diff(Y, axis=1))[:-1, :]
                e = (gx + gy) * (1.3 - np.arange(h - 1)[:, None] / h)
                e = np.where(e > np.percentile(e, 85), e, 0)
                if e.sum() <= 0:
                    return {"x": 50, "y": 30}
                yy, xx = np.indices(e.shape)
                return {"x": round(min(85, max(15, float((xx * e).sum() / e.sum()) / 96 * 100))), "y": round(min(70, max(10, float((yy * e).sum() / e.sum()) / h * 100 - 8)))}
            ys, xs = np.nonzero(skin)
            wgt = 1.4 - ys / h   # (faces sit high; hands and arms lower)
            # the biggest skin area: the densest column band and row band
            x = float(np.average(xs, weights=wgt)) / 96 * 100
            y = float(np.percentile(ys, 30)) / h * 100
            return {"x": round(min(90, max(10, x))), "y": round(min(80, max(5, y)))}
        except Exception:  # noqa: BLE001
            return None
    return cached("focus3|" + url[:300], 90 * 86400, build, keep=lambda v: v is not None) or {"x": 50, "y": 30}


@app.get("/api/imgfocus")
def img_focus_route():
    u = request.args.get("u", "")[:400]
    if not u.startswith("https://"):
        abort(400)
    return jsonify(img_focus(u))


def focus_ahead(u):
    """Where the face is on a photo is found while the photo itself is still on its way to the page."""
    if u:
        threading.Thread(target=lambda: img_focus(re.sub(r"/(\d{3})x\1-", "/1400x1400-", u)), daemon=True).start()


def prof_more(name):
    """What takes longer: the biography, and what Spotify shows to anyone (listeners, photo, its own top songs)."""
    def build():
        from concurrent.futures import ThreadPoolExecutor
        fast = prof_fast(name)
        real = fast.get("name") or name
        with ThreadPoolExecutor(max_workers=2) as ex:
            wk, sid = ex.submit(artist_info, real), ex.submit(spotify_id, real)
            wk, sid = wk.result(), sid.result()
        sp = spotify_public(sid) if sid else {}
        out = {"bio": wk.get("bio") or "", "wiki": wk.get("url") or "", "spotify": sid, "listeners": sp.get("listeners", "")}
        w = adb_wide(real) or wiki_wide(real)
        if w:
            out["wide"] = w
        if sp.get("img"):
            out["img"] = sp["img"]
        elif not fast.get("img") and wk.get("img"):
            out["img"] = wk["img"]
        focus_ahead(out.get("wide") or out.get("img"))
        if sp.get("top"):   # Spotify's own order; the pictures and album names are filled in from the other catalogue
            known = {_nrm(t["title"]): t for t in fast.get("top") or []}
            albums = {_nrm(a["title"]): a for a in fast.get("releases") or []}
            for t in sp["top"]:
                old = known.get(_nrm(t["title"])) or albums.get(_nrm(t["title"])) or {}
                t["cover"], t["album"] = old.get("cover", ""), old.get("album", "")

            def find(t):
                try:
                    rows = [r for r in _dz_find("search", "track", real, t["title"], 6) if _nrm((r.get("artist") or {}).get("name")) == _nrm(real)]
                    al = (rows[0].get("album") or {}) if rows else {}
                    t["cover"], t["album"] = str(al.get("cover_medium") or ""), str(al.get("title") or "")[:90]
                except Exception:  # noqa: BLE001
                    pass
                if not t["cover"]:
                    t["cover"] = spotify_cover(t.get("uri"))
            with ThreadPoolExecutor(max_workers=6) as ex:
                list(ex.map(find, [t for t in sp["top"] if not t["cover"]]))
            for t in sp["top"]:
                t.pop("uri", None)
            out["top"], out["topFrom"] = sp["top"], "spotify"
        return out
    return cached("more5|" + _nrm(name), 86400, build, keep=lambda v: bool(v.get("bio") or v.get("spotify")))


def prof_tick(name):
    def build():
        return {"verified": yt_verified((kept("fast4|" + _nrm(name)) or {}).get("name") or name)}
    return cached("tick|" + _nrm(name), 3 * 86400, build, keep=lambda v: v.get("verified") is not None)


def artist_profile(name):
    """Everything of the author page at once."""
    from concurrent.futures import ThreadPoolExecutor
    out = dict(prof_fast(name))
    with ThreadPoolExecutor(max_workers=2) as ex:
        for part in ex.map(lambda f: f(name), (prof_more, prof_tick)):
            out.update(part)
    return out


def artist_feats(name):
    """Who the artist made songs with: the guests on the hundred best known songs, those with the most songs together first (one question to the catalogue)."""
    def build():
        a = kept("fast4|" + _nrm(name)) or {}
        aid = (dz_artist(a.get("name") or name) or {}).get("id")
        if not aid:
            return {"feats": []}
        r = _dz_get(f"artist/{aid}/top?limit=100") or {}
        who, seen = {}, set()
        for t in r.get("data") or []:
            k = _nrm(re.sub(r"[(\[].*$", "", str(t.get("title") or "")))
            for c in t.get("contributors") or []:
                n = str(c.get("name") or "")[:80]
                if not n or c.get("id") == aid or _nrm(n) == _nrm(name) or (_nrm(n), k) in seen:   # (one song on three records is one song)
                    continue
                seen.add((_nrm(n), k))
                w = who.setdefault(_nrm(n), {"name": n, "img": "", "n": 0, "song": str(t.get("title_short") or t.get("title") or "")[:80]})
                w["n"] += 1
                pic = str(c.get("picture_medium") or "")
                w["img"] = w["img"] or ("" if "/artist//" in pic else pic)
        return {"feats": sorted(who.values(), key=lambda w: -w["n"])[:24]}
    return cached("feats1|" + _nrm(name), 3 * 86400, build, keep=lambda v: bool(v.get("feats")))


@app.get("/api/artist-feats")
def artist_feats_route():
    name = request.args.get("name", "").strip()[:80]
    try:
        return jsonify(artist_feats(name) if name else {"feats": []})
    except Exception:  # noqa: BLE001  (a bonus: the page does without it)
        return jsonify(feats=[])


@app.get("/api/artist-profile")
def artist_profile_route():
    name = request.args.get("name", "").strip()[:80]
    if not name:
        return jsonify(error="no artist"), 400
    part = request.args.get("part", "")
    if part == "face":   # only the photo, one question (about 0.2 s): it is fetched and placed while the rest of the page is gathered
        a = kept("fast4|" + _nrm(name)) or dz_first(dz_artist)(name) or {}
        w = (kept("more5|" + _nrm(name)) or {}).get("wide") or ""
        focus_ahead(w or a.get("img"))
        return jsonify(img=a.get("img") or "", wide=w)
    if part == "more":
        return jsonify(prof_more(name))
    if part == "tick":
        return jsonify(prof_tick(name))
    if part != "fast":
        return jsonify(artist_profile(name))
    out = dict(prof_fast(name))
    more, tick = kept("more5|" + _nrm(name)), kept("tick|" + _nrm(name))
    if more is not None:   # already known: it all comes at once
        out.update(prof_more(name))
        out["hasMore"] = True
    if tick is not None:
        out.update(tick)
        out["hasTick"] = True
    return jsonify(out)


@app.get("/api/dzalbum")
def dzalbum_route():
    """An album for the album page: by its catalogue id, or by artist and name."""
    aid = request.args.get("id", "")
    if re.fullmatch(r"it\d{3,14}", aid):
        a = it_album(aid[2:])
        return jsonify(a) if a else (jsonify(error="not in the catalogue"), 404)
    if not aid.isdigit():
        aid = dz_album_find(request.args.get("artist", "")[:80], request.args.get("title", "")[:120])
    a = dz_album(int(aid)) if aid and int(aid) > 0 else {}
    return jsonify(a) if a else (jsonify(error="not in the catalogue"), 404)


_word = lambda x: re.sub(r"[\W_]+", "", (x or "").lower())   # letters of every alphabet (Japanese titles too)
_OTHER = re.compile(r"\b(live|cover|karaoke|instrumental|remix|slowed|reverb|sped up|speed up|nightcore|8d|reaction|tutorial|lesson|full album|1 hour|mashup|teaser|trailer)\b", re.I)


def _album_core(title):
    """A song name without what the catalogue adds to it: (feat. X), [Remastered], " - 2011 Remaster"."""
    t = re.sub(r"[\(\[].*?[\)\]]", " ", title or "")
    t = re.sub(r"(?i)\s+-\s+[^-]*\b(remaster\w*|version|edit|mix|mono|stereo)\b.*$", " ", t)
    t = re.sub(r"(?i)\b(feat|ft)\.?\s.*$", " ", t)
    return re.sub(r"\s+", " ", t).strip() or (title or "").strip()


def _album_fit(c, title, who, dur, album):
    """How well a video fits a line of an album, or None when it is a different thing."""
    name, chan = c["title"], c.get("channel") or ""
    core, have = _word(_album_core(title)), _word(name)
    words = [w for w in re.findall(r"\w+", _album_core(title).lower()) if len(w) > 1]
    share = sum(1 for w in words if w in name.lower()) / len(words) if words else 0
    if not core or (core not in have and share < .7):
        return None
    side = [x for x in songid.SPLIT.split(name) if x and x.strip()]
    by = _word(who) in _word(chan) or _word(who) in have or songid.by(who, clean_channel(chan)) >= .9 or any(songid.by(who, x) >= .9 for x in side)   # ("Океан Ельзи" is Okean Elzy)
    off = abs((c.get("duration") or 0) - dur) if dur else None
    if not by and (off is None or off > 6):
        return None   # (neither the artist nor the length agrees)
    if off is not None and off > (90 if by else 6):
        return None
    score = (4 if core in have else 4 * share - 1) + (4 if by else 0)
    score += 3 if re.search(r"(?i)-\s*topic$", chan) else 2 if _word(chan) in (_word(who), _word(who) + "vevo", _word(who) + "official") else 0
    if off is not None:
        score += 4 - min(6, off / 4)
    if album and _word(album) in have:
        score += .5
    if any(quickfind.words(songid.core(x)) == quickfind.words(songid.core(title)) for x in side):   # (exactly this name, not one that only holds it: "Без бою" is not "Я не здамся без бою")
        score += 2
    else:
        score -= 1.5
    if is_clip(name):   # (a music video is not the song of an album)
        score -= 6
    for m in _OTHER.finditer(name):
        if m.group(0).lower() not in (title + " " + album).lower():
            score -= 6
    return score if score > 2 else None


@app.post("/api/dzmatch")
def dzmatch_route():
    """The YouTube song for each line of a catalogue album (a few at a time, remembered for the next time)."""
    from concurrent.futures import ThreadPoolExecutor
    rows = ((request.get_json(force=True, silent=True) or {}).get("tracks") or [])[:4]

    def one(r):
        if not isinstance(r, dict):
            return None
        title, who = str(r.get("title") or "").strip()[:110], str(r.get("artist") or "").strip()[:80]
        album = str(r.get("album") or "").strip()[:100]
        try:
            dur = float(r.get("dur") or 0)
        except (TypeError, ValueError):
            dur = 0
        if not title:
            return None
        short = _album_core(title)

        def build():
            asks = [f"ytsearch8:{who} - {short}", f"ytsearch8:{who} {title} audio"]
            if album:
                asks.append(f"ytsearch6:{who} {short} {album}")
            asks.append(f"ytsearch8:{short} {who} lyrics")
            seen, best, top = set(), None, 0
            songs = _sc_pool.submit(no_queue(ytm_songs), f"{who} {short}", 8)   # (YouTube Music lists only records, never videos)
            for n, ask in enumerate(asks):
                try:
                    with yt_dlp.YoutubeDL(FLAT) as ydl:
                        res = {"entries": list(ydl.extract_info(ask, download=False).get("entries") or [])}
                except Exception:  # noqa: BLE001
                    res = {"entries": []}
                if not n:
                    try:
                        res["entries"] = [{**x, "duration": x.get("duration") or dur} for x in songs.result(timeout=2)] + res["entries"]
                    except Exception:  # noqa: BLE001
                        pass
                for e in res["entries"]:
                    c = e and clean_track({"id": e.get("id"), "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
                    if not c or c["id"] in seen or not 30 <= (c["duration"] or 0) <= 900:
                        continue
                    seen.add(c["id"])
                    s = _album_fit(c, title, who, dur, album)
                    if s is not None and s > top:
                        best, top = c, s
                if top >= 11:   # the artist, the name and the length all agree: no need to ask again
                    break
            return best
        return cached("ytline3|" + _word(who) + "|" + _word(title) + "|" + str(int(dur // 5)), 30 * 86400, build)
    with ThreadPoolExecutor(max_workers=4) as ex:
        return jsonify(tracks=list(ex.map(no_queue(one) if len(rows) == 1 else one, rows)))   # (one song: it was clicked, it does not stand behind mixes)


@app.get("/api/artist-pics")
def artist_pics_route():
    """The real photos of the artists shown on the home page and in My Music."""
    from concurrent.futures import ThreadPoolExecutor
    names = [n.strip()[:80] for n in request.args.getlist("n") if n.strip()][:20]

    def one(n):
        got = kept("fast4|" + _nrm(n))
        if got and got.get("img"):
            return got["img"]
        return cached("pic|" + _nrm(n), 7 * 86400, lambda: (dz_artist(n) or {}).get("img") or "")
    with ThreadPoolExecutor(max_workers=8) as ex:
        return jsonify({n: u for n, u in zip(names, ex.map(one, names)) if u})


@app.post("/api/follow")
def follow_route():
    b = request.get_json(force=True, silent=True) or {}
    name = str(b.get("name") or "").strip()[:80]
    if not name:
        return jsonify(error="no artist"), 400
    img = str(b.get("img") or "")[:300]
    with data_lock:
        d = load_data()
        rest = [f for f in d["follows"] if str(f.get("name", "")).lower() != name.lower()]
        if b.get("on"):
            rest.insert(0, {"name": name, "img": img if img.startswith("https://") else "", "at": int(time.time())})
        d["follows"] = rest[:200]
        save_data(d)
    return jsonify(follows=d["follows"])


LINK_OK = re.compile(r"^https://(open\.spotify\.com/(artist|search)/|www\.deezer\.com/artist/|en\.wikipedia\.org/wiki/|genius\.com/search\?q=)[^\s\"'<>\\]{1,200}$")


@app.post("/api/openurl")
def openurl_route():
    url = str((request.get_json(force=True, silent=True) or {}).get("url") or "")
    if not LINK_OK.match(url):
        return jsonify(error="not allowed"), 400
    webbrowser.open(url)
    return jsonify(ok=True)


# ---------- every artist of a song (main + feat. + "A & B"), each with a picture, fans and albums ----------
# The open Deezer catalogue (no account, no key; only the artist's name is sent) knows nearly every artist: their real name,
# a photo and the albums. Wikipedia adds the short biography.
_dz_art, _dz_alb = {}, {}
_who_id = {}   # author -> the artist of the catalogue that made your songs of that name


def dz_artist_by_songs(name):
    """Several artists share a name: your own songs say which one is meant."""
    k = _nrm(name)
    if k in _who_id:
        return
    d, n = load_data(), {}
    for t in (d.get("favorites") or []) + (d.get("history") or []) + [t for p in d.get("playlists") or [] for t in p.get("tracks") or []]:
        p = _pass.get(pass_key(t.get("title") or "", t.get("channel") or ""))
        if p and p.get("aid") and _nrm(p["artist"]) == k:
            n[p["aid"]] = n.get(p["aid"], 0) + 1
    if not n:
        return
    try:
        a = _dz_get(f"artist/{int(max(n, key=n.get))}") or {}
        img = str(a.get("picture_big") or "")
        if a.get("id") and _nrm(a.get("name")) == k:
            _who_id[k] = {"id": a["id"], "name": str(a["name"])[:80], "img": "" if "/artist//" in img else img, "fans": int(a.get("nb_fan") or 0), "albums": int(a.get("nb_album") or 0)}
    except Exception:  # noqa: BLE001
        pass


_nrm = songid.key   # (every alphabet: Japanese names used to become "", Beyoncé became "beyonc")


_dz_times, _dz_gate, _dz_fails, _dz_me = [], threading.Lock(), [0], threading.local()


def dz_first(f):
    """The author page that is open: its questions to the catalogue go before the others."""
    def run(*a, **k):
        old = getattr(_dz_me, "first", False)
        _dz_me.first = True
        try:
            return f(*a, **k)
        finally:
            _dz_me.first = old
    return run


def _dz_get(path):
    """One question to the catalogue. It takes about 50 in 5 s and answers more with "Quota limit exceeded": so we wait our turn, and a refusal is asked
    again (it used to be read as "no such artist", and that empty answer was remembered)."""
    req = urllib.request.Request("https://api.deezer.com/" + path, headers={"User-Agent": "MsCH.mp3/1.0 (music player)", "Accept": "application/json"})
    for go in range(4):
        while True:
            with _dz_gate:
                now = time.time()
                _dz_times[:] = [x for x in _dz_times if now - x < 5.2]
                if len(_dz_times) < (47 if getattr(_dz_me, "first", False) else 24):   # (an open author page goes before covers and small photos)
                    _dz_times.append(now)
                    break
                wait = 5.2 - (now - _dz_times[0])
            time.sleep(max(.03, min(wait, 1.0)))
        try:
            with urllib.request.urlopen(req, timeout=6) as r:
                out = json.loads(r.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            if go >= 1:
                _dz_fails[0] += 1
                raise
            time.sleep(.4)
            continue
        if isinstance(out, dict) and isinstance(out.get("error"), dict) and out["error"].get("code") in (4, 700):
            time.sleep(1.2 + go)
            continue
        return out
    _dz_fails[0] += 1
    raise OSError("the catalogue is busy")


PASS_FILE = APP_DIR / "passports.json"   # "title|channel" -> what the catalogue knows about the song (only sure answers and "not there")
PASS_FMT = 1   # (raise it when songid.py gets better: all are asked anew)
_pass, _pass_timer, _pass_lock = {}, [None], threading.Lock()
try:
    _p = json.loads(PASS_FILE.read_text(encoding="utf-8"))
    if _p.get("v") == PASS_FMT:
        _pass.update(_p["songs"])
except (OSError, ValueError, TypeError, KeyError, AttributeError):
    pass


def _pass_save():
    with _pass_lock:
        _pass_timer[0] = None
        while len(_pass) > 12000:
            _pass.pop(next(iter(_pass)))
        try:
            tmp = PASS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"v": PASS_FMT, "songs": dict(_pass)}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            tmp.replace(PASS_FILE)
        except (OSError, RuntimeError):
            pass


def _pass_put(k, val):
    with _pass_lock:
        _pass.pop(k, None)
        _pass[k] = val
        if _pass_timer[0] is None:
            _pass_timer[0] = threading.Timer(3, _pass_save)
            _pass_timer[0].daemon = True
            _pass_timer[0].start()


def pass_key(title, channel):
    return songid.key(title) + "|" + songid.key(channel)


def dz_rows(q, limit=15):
    out = []
    for t in (_dz_get(f"search?limit={limit}&q=" + quote_plus(q[:120])) or {}).get("data") or []:
        al, ar = t.get("album") or {}, t.get("artist") or {}
        if t.get("title") and ar.get("name"):
            out.append({"title": str(t["title"])[:120], "artist": str(ar["name"])[:80], "aid": ar.get("id"), "dur": int(t.get("duration") or 0), "rank": int(t.get("rank") or 0),
                        "album": str(al.get("title") or "")[:120], "alb": al.get("id"), "md5": str(al.get("md5_image") or ""), "pic": str(ar.get("picture_medium") or "")})
    return out


def it_rows(q, limit=12):
    out = []
    for t in _it_get(f"search?media=music&entity=song&limit={limit}&term=" + quote_plus(q[:120]) + ("&country=UA" if re.search("[а-яіїєґё]", q.lower()) else "")):
        u = str(t.get("artworkUrl100") or "")
        if t.get("trackName") and u:
            out.append({"title": str(t["trackName"])[:120], "artist": str(t.get("artistName") or "")[:80], "dur": int((t.get("trackTimeMillis") or 0) / 1000), "rank": 0,
                        "album": re.sub(r"\s+-\s+(Single|EP)$", "", str(t.get("collectionName") or ""))[:120], "art": u})
    return out


def row_art(p, size=500):
    """The cover of a passport in the asked size."""
    if not p:
        return ""
    if p.get("md5"):
        return "https://cdn-images.dzcdn.net/images/cover/%s/%dx%d-000000-80-0-0.jpg" % (p["md5"], size, size)
    return re.sub(r"/\d+x\d+bb", "/%dx%dbb" % (size, size), p.get("art") or "")


def passport(title, channel, dur=0):
    """The song of the catalogues that this video is (see songid.py): {title, artist, album, alb, dur, md5/art, pts}, {} when it is not there,
    None when the internet failed. Kept for good; what was not there is asked again after five days."""
    k = pass_key(title, channel)
    hit = _pass.get(k)
    if hit is not None and (hit.get("artist") or time.time() - hit.get("no", 0) < 5 * 86400):
        return hit if hit.get("artist") else {}
    chan = clean_channel(channel)
    guess = artist_guess({"title": title, "channel": channel})
    reads = songid.readings(title, chan, guess)
    asks = list(dict.fromkeys([f"{a} {s}" for a, s, _ in reads if songid.key(a) == songid.key(guess)][:1] + [f"{a} {s}" for a, s, _ in reads[:2]] + ([f"{chan} {songid.core(title)}"] if chan and not AU_UPLOADER.search(chan) else []) + [songid.core(title)]))[:4]   # (last the words of the title alone: "Kerosene Crystal Castles slowed" on somebody's channel)
    failed, seen = False, set()
    for source, qs in ((dz_rows, asks), (it_rows, asks[:1])):
        for q in qs:
            if songid.key(q) in seen and source is dz_rows:
                continue
            seen.add(songid.key(q))
            try:
                got = songid.judge(title, chan, guess, dur, source(q))
            except Exception:  # noqa: BLE001
                failed = True
                continue
            if got:
                got.pop("rank", None)
                _pass_put(k, got)
                return got
    if failed:
        return None
    _pass_put(k, {"no": int(time.time())})
    return {}


def known_song(t):
    """What is already known about a song, without asking anybody (microseconds): (cover, author or "", name or ""); None when it was never looked up."""
    p = _pass.get(pass_key(t.get("title") or "", t.get("channel") or ""))
    if p is None:
        return None
    if not p.get("artist"):
        return "", "", ""
    sure = bool(p.get("certain"))
    g = artist_guess(t) if sure else ""
    a = songid.official(g, p["artist"], clean_channel(t.get("channel"))) if sure else ""
    return row_art(p), (a if a != g else ""), (songid.pretty(t.get("title") or "", p) if sure else "")


def known_of(tracks):
    out = {"art": {}, "who": {}, "name": {}, "ok": []}   # ok: everything about these songs is known, also that a catalogue does not have them
    for t in tracks:
        k = known_song(t) if isinstance(t, dict) and t.get("id") and t.get("title") and not t.get("local") else None
        if k:
            out["ok"].append(t["id"])
            for part, v in zip(("art", "who", "name"), k):
                if v:
                    out[part][t["id"]] = v
    return out


def own_tracks():
    d = load_data()
    return [t for t in (d.get("favorites") or []) + (d.get("history") or []) + [t for p in d.get("playlists") or [] for t in p.get("tracks") or []] + [t for v in rec_result.values() for t in v[1].get("tracks") or []] if isinstance(t, dict)]


@app.get("/api/known")
def known_route():
    """Names, authors and covers of all your songs that are known already: the page has them before it draws the first list."""
    return jsonify(known_of(own_tracks()))


KNOWN_PATHS = re.compile(r"^/api/(recommend|mixes/|mix\b|discover|artist-page|artist-mix|artist-all|blend|genre|radio|similar|dzmatch)")


@app.after_request
def add_known(resp):
    """Every list of songs leaves with the names and covers that are known, so nothing in it changes in front of you."""
    try:
        if KNOWN_PATHS.match(request.path) and resp.is_json and resp.status_code == 200:
            d = resp.get_json(silent=True)
            if isinstance(d, dict) and isinstance(d.get("tracks"), list) and d["tracks"]:
                d["known"] = known_of(d["tracks"])
                resp.set_data(json.dumps(d, ensure_ascii=False))
                pass_ahead(d["tracks"])
    except Exception as e:  # noqa: BLE001
        print("known:", e)
    return resp


_ahead, _ahead_on, _ahead_lock = [], [False], threading.Lock()


def pass_ahead(tracks):
    """Songs whose passport is missing are looked up quietly, one after another, before anybody looks at them."""
    todo = [t for t in tracks if isinstance(t, dict) and t.get("title") and VID_RE.match(str(t.get("id") or "")) and pass_key(t["title"], t.get("channel") or "") not in _pass]
    with _ahead_lock:
        have = {t["id"] for t in _ahead}
        _ahead.extend(t for t in todo if t["id"] not in have)
        del _ahead[:-1500]
        if _ahead_on[0] or not _ahead:
            return
        _ahead_on[0] = True

    def go():
        bad = 0
        while True:
            with _ahead_lock:
                if not _ahead or bad > 6:
                    _ahead_on[0] = False
                    return
                t = _ahead.pop(0)
            if passport(str(t["title"])[:200], str(t.get("channel") or "")[:120], t.get("duration") or 0) is None:
                bad += 1
                time.sleep(3)
            time.sleep(.12)
    threading.Thread(target=no_queue(go), daemon=True).start()


def _pass_start():
    time.sleep(9)   # (first the page itself)
    try:
        pass_ahead(own_tracks())
    except Exception as e:  # noqa: BLE001
        print("passports:", e)


threading.Thread(target=_pass_start, daemon=True).start()


def song_art(title, channel, big=False, dur=0):
    """The album cover of exactly this song: '' when the catalogues do not have it, None when the internet failed."""
    p = passport(title, channel, dur)
    return None if p is None else row_art(p, 1000 if big else 500)


def song_album(title, channel):
    """The album (or single) this song belongs to in Deezer: {id, title, artist, cover} or {} (None when the internet failed). Same strict match as song_art."""
    artist = artist_of({"title": title, "channel": channel}) or ""
    artist = re.sub(r"(?i)\s*-\s*topic$|vevo$", "", artist).strip()
    name = title.split(" - ", 1)[1] if " - " in title else title
    plain = lambda x: _nrm(re.sub(r"[\(\[\{].*?[\)\]\}]|\b(feat|ft)\.?\s.*$|\|.*$|\b(official|music video|video|audio|lyrics?|visuali[sz]er|remaster\w*|hd|4k)\b", " ", x or "", flags=re.I))
    want, who = plain(name), _nrm(artist)
    if not want or not who:
        return {}
    short = re.sub(r"[\(\[\{].*?[\)\]\}]|\|.*$", " ", name).replace('"', " ").strip()

    def build():
        try:
            rows = _dz_find("search/track", "track", artist, short, 15)
        except Exception:  # noqa: BLE001
            return None
        hits = []
        for r in rows:
            by = _nrm((r.get("artist") or {}).get("name"))
            al = r.get("album") or {}
            if by and (by in who or who in by) and want in (plain(r.get("title")), plain(r.get("title_short"))) and al.get("id"):
                hits.append({"id": al.get("id"), "title": str(al.get("title") or "")[:120], "artist": str((r.get("artist") or {}).get("name") or artist)[:80],
                             "cover": str(al.get("cover_big") or al.get("cover_medium") or "")})
        if not hits:
            return {}
        # an album where the song's own name is not the album's name beats the single of the same song
        hits.sort(key=lambda h: plain(h["title"]) == want)
        return hits[0]
    return cached("songalb1:" + who + "|" + want, 30 * 86400, build, keep=lambda v: v is not None)


@app.get("/api/song-album")
def song_album_route():
    title, channel = request.args.get("title", "")[:200], request.args.get("channel", "")[:120]
    a = song_album(title, channel) if title else {}
    return jsonify(album=a or None, error=None if a is not None else "net")


@app.post("/api/song-art")
def song_art_route():
    d = request.get_json(force=True, silent=True) or {}
    big = bool(d.get("big"))
    songs = [s for s in (d.get("songs") or [])[:8] if isinstance(s, dict) and re.fullmatch(r"[\w-]{11}", str(s.get("id") or ""))]
    out, who, name = {}, {}, {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        def ask(s):
            try:
                dur = float(s.get("dur") or 0)
            except (TypeError, ValueError):
                dur = 0
            return passport(str(s.get("title") or "")[:200], str(s.get("channel") or "")[:120], dur)
        for s, p in zip(songs, pool.map(ask, songs)):
            if p is not None:
                out[s["id"]] = row_art(p, 1000 if big else 500)
                if p.get("certain"):
                    name[s["id"]] = songid.pretty(str(s.get("title") or ""), p)
                    g = artist_guess({"title": s.get("title"), "channel": s.get("channel")})
                    a = songid.official(g, p["artist"], clean_channel(str(s.get("channel") or "")))
                    if a != g:
                        who[s["id"]] = a
    return jsonify(art=out, who=who, name=name)


OFFICIAL = re.compile(r"(?i)^\s*(?:the\s+)?official\s+(?=\S)|\s*[\(\[]?\s*official(?:\s+(?:channel|music|band|artist|audio|videos?|tv|page|account))?\s*[\)\]]?\s*$|\s+(?:music\s+)?(?:channel|канал)\s*$|vevo\s*$|\s*-\s*topic\s*$")


def plain_artist(name):
    """'Official Arctic Monkeys', 'The Handsome Family Official', 'Ice Cube / Cubevision' -> the name itself."""
    s = str(name or "").strip()
    for _ in range(3):
        n = OFFICIAL.sub("", s).strip(" -|·")
        if not n or n == s:
            break
        s = n
    return re.split(r"\s+/\s+", s)[0].strip() or s


def dz_artist(name):
    """The artist in the catalogue for a name as channels and titles write it."""
    hit = _who_id.get(_nrm(name))
    if hit:   # (several artists with one name: the one whose songs you have)
        return hit
    tries, s = [], plain_artist(name)
    first = ART_SPLIT.split(s)[0].strip()
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)   # ("JackStauber")
    for x in (name, s, spaced, re.sub(r"(?i)(?<=\w)(music|band|world|tv|hq)$", "", s).strip() if " " not in s else re.sub(r"(?i)\s+(music|band)$", "", s), first if len(first) > 2 else ""):
        if x and _nrm(x) not in [_nrm(y) for y in tries]:
            tries.append(x)
    if re.search("[а-яіїєґё]", s.lower()):   # ("Океан Ельзи" is only "Okean Elzy" there, and a search in Cyrillic finds nothing)
        lat = "".join(songid._LAT.get(ch, ch) for ch in s.lower())
        ukr = "".join("y" if ch == "и" else songid._LAT.get(ch, ch) for ch in s.lower())
        tries += list(dict.fromkeys([re.sub("i(?= |$)", "y", lat), ukr, lat, ukr.replace("ks", "x")]))
    if not s.lower().startswith("the "):
        tries.append("The " + s)   # ("stranglers")
    empty = None
    for x in tries:
        a = _dz_artist1(x)
        if a and a.get("albums", 1):
            return a
        empty = empty or a
    return empty   # (known there, but without records)


_LAT = dict(zip("абвгґдеёжзиіїйклмнопрстуфхцчшщъыьэєюя", "a b v g g d e e zh z i i i y k l m n o p r s t u f kh ts ch sh shch  y  e e yu ya".split(" ")))


def _translit(s):
    return _nrm("".join(_LAT.get(ch, ch) for ch in str(s).lower()))


def _dz_artist1(name):
    """The artist on Deezer whose name is exactly this one (or None): {id, name, img, fans}."""
    key = _nrm(name)
    if not key:
        return None
    if key in _dz_art:
        return _dz_art[key]
    out = None
    try:
        res = (_dz_get("search/artist?limit=8&q=" + quote_plus(name)) or {}).get("data") or []
        same = [a for a in res if _nrm(a.get("name")) == key]
        if not same:   # (a letter off, or another alphabet: only a known author)
            same = [a for a in res[:4] if songid.by(name, a.get("name")) >= .9 and (a.get("nb_fan") or 0) > 200]
        if not same and re.search("[а-яіїєґё]", name.lower()):   # ("Мумий Тролль" is "Mumiy Troll" there)
            lat = _translit(name)
            same = [a for a in res[:4] if difflib.SequenceMatcher(None, lat, _nrm(a.get("name"))).ratio() >= .8]
        if same:
            a = max(same, key=lambda a: (bool(a.get("nb_album")), a.get("nb_fan") or 0))   # (several with the same name: the known one)
            out = {"id": a.get("id"), "name": str(a.get("name") or name)[:80], "img": str(a.get("picture_big") or a.get("picture_medium") or ""),
                   "fans": int(a.get("nb_fan") or 0), "albums": int(a.get("nb_album") or 0)}
            if "/artist//" in out["img"] or out["img"].endswith("/artist/"):   # Deezer's empty picture
                out["img"] = ""
    except Exception:  # noqa: BLE001
        return None   # (not cached: it may be the connection)
    _dz_art[key] = out
    if len(_dz_art) > 1200:
        _dz_art.pop(next(iter(_dz_art)), None)
    return out


def dz_albums(aid):
    """Albums and EPs of a Deezer artist, newest first (singles and compilations left out)."""
    if aid in _dz_alb:
        return _dz_alb[aid]
    out = []
    try:
        for a in (_dz_get(f"artist/{int(aid)}/albums?limit=60") or {}).get("data") or []:
            if a.get("record_type") not in ("album", "ep") or re.search(r"\b(karaoke|instrumentals?|remixes|live at|commentary)\b", str(a.get("title") or ""), re.I):
                continue
            out.append({"title": str(a.get("title") or "")[:90], "year": str(a.get("release_date") or "")[:4], "type": a.get("record_type"),
                        "cover": str(a.get("cover_medium") or a.get("cover") or "")})
    except Exception:  # noqa: BLE001
        return []
    seen, uniq = set(), []
    for a in sorted(out, key=lambda a: a["year"], reverse=True):   # "Album" and "Album (Deluxe)": once
        k = _nrm(re.sub(r"[\(\[].*?[\)\]]", "", a["title"]))
        if k and k not in seen:
            seen.add(k)
            uniq.append(a)
    _dz_alb[aid] = uniq[:12]
    if len(_dz_alb) > 200:
        _dz_alb.pop(next(iter(_dz_alb)), None)
    return _dz_alb[aid]


ART_SPLIT = re.compile(r"\s*(?:,|;|/|\s&\s|\s\+\s|\sx\s|\sX\s|\s×\s|\band\b|\bwith\b|\bvs\.?\s)\s*", re.I)
ART_FEAT = re.compile(r"[\(\[]?\b(?:feat\.?|ft\.?|featuring|prod\.?(?= by))\s+([^\)\]\-–|]+)", re.I)


def song_artists(title, channel):
    """Who made the song, each one by itself: "A & B - Song (feat. C, D)" gives A, B, C, D. A name with "&" in it that is one artist
    (Simon & Garfunkel, Florence + The Machine) stays whole when Deezer knows it like that."""
    main = artist_of({"title": title, "channel": channel})
    feats = []
    rest = title.split(" - ", 1)[1] if " - " in title else title
    for m in ART_FEAT.finditer((title.split(" - ", 1)[0] if " - " in title else "") + " | " + rest):
        if not re.match(r"prod", m.group(0).strip("([ "), re.I):
            feats.append(m.group(1))
    names = []
    for n, chunk in enumerate([main] + feats):
        chunk = re.sub(r"\s*\b(official|video|audio|lyrics?|music)\b.*$", "", chunk.strip(), flags=re.I).strip(" .-")
        if not chunk:
            continue
        parts = [p.strip(" .-") for p in ART_SPLIT.split(chunk) if p and p.strip(" .-")]
        if len(parts) > 1 and _nrm((dz_artist(chunk) or {}).get("name") or "") == _nrm(chunk):   # the whole thing is one artist
            parts = [chunk]
        for p in parts:
            if n and not dz_artist(p):   # a guest name must be a real artist (not "the orchestra", "remix" …)
                continue
            if 1 < len(p) <= 60 and _nrm(p) not in {_nrm(x) for x in names}:
                names.append(p)
    return names[:5]


def artist_card(name):
    """Everything the Now playing panel shows about one artist."""
    dz = dz_artist(name) or {}
    wk = artist_info(dz.get("name") or name)
    return {"name": dz.get("name") or wk.get("name") or name, "img": dz.get("img") or wk.get("img") or "", "wimg": wk.get("img") or "",
            "fans": dz.get("fans") or 0, "bio": wk.get("bio") or "", "url": wk.get("url") or "", "albums": dz_albums(dz["id"]) if dz.get("id") else []}


@app.get("/api/song-artists")
def song_artists_route():
    title, channel = request.args.get("title", "")[:200], request.args.get("channel", "")[:120]
    names = song_artists(title, channel) if (title or channel) else []
    if not names:
        return jsonify(artists=[])
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=4) as ex:
        cards = list(ex.map(artist_card, names))
    return jsonify(artists=cards)






@app.get("/api/jam/g/stats/<vid>")
def jam_g_stats(vid):
    ok = jam_rule(request.args.get("c", ""), "stats")
    if ok is None:
        return jsonify(error="nojam"), 404
    if not ok:
        return jsonify(error="The host turned this off"), 403
    return stats_route(vid)


@app.get("/overlay")
def overlay_page():
    return send_from_directory(RES_DIR, "overlay.html", max_age=0)


@app.get("/overlaydim")
def overlay_dim():
    return Response("<!doctype html><meta charset=utf-8><body style='margin:0;background:#000;height:100vh;cursor:default'><script>document.body.onclick=()=>{try{pywebview.api.overlay_close()}catch(e){}}</script>", mimetype="text/html")


@app.post("/api/settings")
def set_settings():
    body = request.get_json(force=True, silent=True) or {}
    with data_lock:
        d = load_data()
        if body.get("style") in ("flap", "win95", "win7", "cyber", "metro", "deck", "forge", "lounge", "aurora", "aero", "aeros", "minimal", "bite", "solar", "liner", "liquid", "orbit", "persona", "desk", "modern", "y2k", "crt"):
            d["settings"]["style"] = body["style"]
        if body.get("theme") in ("light", "dark"):
            d["settings"]["theme"] = body["theme"]
        if isinstance(body.get("update_feed"), str):   # where updates come from (Settings > App > Updates)
            uf = body["update_feed"].strip()[:200]
            if uf == "" or re.fullmatch(r"github:[\w.-]+/[\w.-]+", uf) or uf.startswith("https://"):
                d["settings"]["update_feed"] = uf
                UPD.update(checked=0, info=None)
        def clean_colors(c):
            return {k: v.lower() for k, v in (c or {}).items()
                    if k in COLOR_PARTS and isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v)}
        if isinstance(body.get("colors"), dict):  # the whole set at once: a missing part means "default colour"
            d["settings"]["colors"] = clean_colors(body["colors"])
        if isinstance(body.get("presets"), list):  # your own saved colour presets
            d["settings"]["presets"] = [{"name": str(p.get("name") or "Preset").strip()[:24] or "Preset", "colors": clean_colors(p.get("colors"))}
                                        for p in body["presets"][:20] if isinstance(p, dict)]
        marks = body.get("ccMarks")  # which parts are painted on top of the style (picked by hand, or a whole ready set)
        if isinstance(marks, dict) and isinstance(marks.get("hand"), list):
            d["settings"]["ccMarks"] = {"hand": [k for k in marks["hand"] if isinstance(k, str) and k in COLOR_PARTS], "set": bool(marks.get("set"))}
        if isinstance(body.get("ccRecent"), list):  # the last colour sets you used (Color Studio > Recent colors)
            d["settings"]["ccRecent"] = [c for c in (clean_colors(x) for x in body["ccRecent"][:8] if isinstance(x, dict)) if c]
        lay = body.get("layout")
        if isinstance(lay, dict):
            cur = dict(d["settings"].get("layout", {}))
            for k in ("wl", "wr", "hp"):  # panel sizes in pixels; 0 = back to the default size
                try:
                    v = int(lay[k])
                except (KeyError, TypeError, ValueError):
                    continue
                if v <= 0:
                    cur.pop(k, None)
                else:
                    cur[k] = max(100, min(1600, v))
            order = lay.get("order")  # which window sits in the left / middle / right column
            if isinstance(order, list):
                if sorted(order) == ["mid", "queue", "side"]:
                    cur["order"] = order
                elif not order:
                    cur.pop("order", None)
            fr = lay.get("free")  # free layout: every window's x, y, width, height as a fraction of the app area
            if isinstance(fr, dict):
                out = {}
                for k in ("side", "mid", "queue", "player"):
                    r = fr.get(k)
                    try:
                        x, y, w, h = (float(r[c]) for c in "xywh")
                    except (TypeError, KeyError, ValueError):
                        continue
                    w, h = max(.08, min(1.0, w)), max(.08, min(1.0, h))
                    out[k] = {"x": round(max(0.0, min(1 - w, x)), 4), "y": round(max(0.0, min(1 - h, y)), 4),
                              "w": round(w, 4), "h": round(h, 4)}
                if len(out) == 4:
                    cur["free"] = out
                elif not fr:
                    cur.pop("free", None)
            if lay.get("skin") in PLAYER_SKINS:  # the player's design
                cur["skin"] = lay["skin"]
            elif lay.get("skin") == "":
                cur.pop("skin", None)
            if lay.get("cside") in ("left", "right"):  # which side the cover is on in the designs that can switch it
                cur["cside"] = lay["cside"]
            elif lay.get("cside") == "":
                cur.pop("cside", None)
            looks = lay.get("looks")  # a look for one window: {"side": "glass", ...}
            if isinstance(looks, dict):
                cur["looks"] = {k: v for k, v in looks.items() if k in ("side", "mid", "queue", "player") and v in WINDOW_LOOKS}
                if not cur["looks"]:
                    cur.pop("looks")
            ps = lay.get("pslot")  # where the player sits
            if ps in ("col1", "col2", "col3", "full"):
                cur["pslot"] = ps
            elif ps == "":
                cur.pop("pslot", None)
            d["settings"]["layout"] = cur
        it = body.get("intro")
        if isinstance(it, dict):
            clean = {k: bool(it[k]) for k in ("enabled", "dur", "queue", "liked", "next", "sound", "onlyLooking") if k in it}
            for k, lo, hi in (("every", 1, 20), ("secs", 3, 15), ("size", 60, 160)):
                try:
                    clean[k] = max(lo, min(hi, int(it[k])))
                except (KeyError, TypeError, ValueError):
                    pass
            if it.get("style") in ("boss", "arcade", "anime", "neon", "broadcast"):
                clean["style"] = it["style"]
            if it.get("where") in ("app", "desktop", "both"):
                clean["where"] = it["where"]
            if it.get("pos") in ("top", "middle", "bottom"):
                clean["pos"] = it["pos"]
            d["settings"]["intro"] = {**d["settings"].get("intro", {}), **clean}
        s = body.get("sound")
        if isinstance(s, dict):
            clean = {}
            if "night" in s:
                clean["night"] = bool(s["night"])   # (the even loudness itself: ui.xf.level / ui.xf.target / ui.lvEx)
            if isinstance(s.get("speed"), (int, float)) and not isinstance(s.get("speed"), bool):
                clean["speed"] = max(1, min(10, int(s["speed"])))
            if "seekMute" in s:
                clean["seekMute"] = bool(s["seekMute"])
            if "genreOnly" in s:
                clean["genreOnly"] = bool(s["genreOnly"])
            if s.get("eq") in EQ_PRESETS:
                clean["eq"] = s["eq"]
            if isinstance(s.get("eqc"), list) and len(s["eqc"]) == 6:
                try:
                    clean["eqc"] = [max(-24.0, min(24.0, float(x))) for x in s["eqc"]]
                except (TypeError, ValueError):
                    pass
            if isinstance(s.get("fade"), (int, float)) and not isinstance(s.get("fade"), bool):
                clean["fade"] = max(0, min(12, int(s["fade"])))
            d["settings"]["sound"] = {**d["settings"].get("sound", {}), **clean}
        if isinstance(body.get("layers"), list):  # photos put on parts of the app in Color mode
            keep = []
            for l in body["layers"][:8]:
                src = l.get("src") if isinstance(l, dict) else None
                if not (isinstance(src, str) and len(src) <= 1_400_000 and re.fullmatch(r"data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+", src)):
                    continue
                def num(k, lo, hi, dflt):
                    try:
                        return max(lo, min(hi, float(l.get(k, dflt))))
                    except (TypeError, ValueError):
                        return dflt
                mask = l.get("mask")
                keep.append({"id": re.sub(r"\W", "", str(l.get("id") or ""))[:12] or "x",
                             "x": num("x", -1, 2, .2), "y": num("y", -1, 2, .2), "w": num("w", .03, 1.5, .3),
                             "op": int(num("op", 5, 100, 100)), "ms": int(num("ms", 0, 100, 0)),
                             "mask": mask if isinstance(mask, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", mask) else "#ff4fa3",
                             "z": "back" if l.get("z") == "back" else "front", "src": src})
            d["settings"]["layers"] = keep
        pr = body.get("priority")
        if isinstance(pr, dict):
            d["settings"]["priority"] = {"level": pr.get("level") if pr.get("level") in PRIORITY_CLASSES else "normal",
                                         "auto": bool(pr.get("auto", True)), "eco": bool(pr.get("eco", False))}
            threading.Thread(target=apply_priority, daemon=True).start()
        if isinstance(body.get("widgets"), list):  # extra windows: visualizer, videos, preset videos
            keep = []
            for w in body["widgets"][:12]:
                if not isinstance(w, dict) or w.get("type") not in ("viz", "video", "preset1", "preset2", "posters"):
                    continue

                def num(k, lo, hi, dflt, w=w):
                    try:
                        return max(lo, min(hi, float(w.get(k, dflt))))
                    except (TypeError, ValueError):
                        return dflt
                f = w.get("file") if isinstance(w.get("file"), str) and WIDGET_FILE.match(w["file"]) else ""
                keep.append({"id": re.sub(r"\W", "", str(w.get("id") or ""))[:12] or uuid.uuid4().hex[:8], "type": w["type"],
                             "x": num("x", -.5, 1.5, .5), "y": num("y", -.5, 1.5, .12), "w": num("w", .04, 1.5, .24), "h": num("h", .04, 1.5, .24),
                             "dw": int(num("dw", 140, 520, 230)), "wm": int(num("wm", 9, 26, 14)), "dock": w.get("dock") if w.get("dock") in ("left", "right", "qtop", "stop") else "", "dh": int(num("dh", 100, 600, 220)),
                             "loop": bool(w.get("loop", True)), "fit": "contain" if w.get("fit") == "contain" else "fill",
                             "vs": w.get("vs") if w.get("vs") in ("bars", "wave", "ring", "dots") else "bars",
                             "sp": int(num("sp", 4, 160, 30)), "pause": bool(w.get("pause", False)),
                             "bpm": bool(w.get("bpm", True)), "feel": bool(w.get("feel", True)), "bpmk": int(num("bpmk", 0, 200, 100)),
                             "file": f, "name": str(w.get("name") or "")[:30]})
            d["settings"]["widgets"] = keep
        pc = body.get("playcounts")
        if isinstance(pc, dict):   # where the play counts show (Settings > Configuration)
            d["settings"]["playcounts"] = {"rows": bool(pc.get("rows")), "player": bool(pc.get("player")),
                                           "min": max(1, min(999, int(pc.get("min") or 1))) if isinstance(pc.get("min"), (int, float)) else 1}
        if isinstance(body.get("pbtns"), list):  # which quick buttons the player shows (Settings > Player buttons)
            d["settings"]["pbtns"] = [x for x in body["pbtns"][:12] if x in PLAYER_BUTTONS]
            d["settings"]["pbVer"] = 2
        if isinstance(body.get("autoLyrics"), bool):
            d["settings"]["autoLyrics"] = body["autoLyrics"]
        ui = body.get("ui")
        if isinstance(ui, dict):  # small UI choices: panel sides, previews, repeat filter, challenges, coins ...
            try:
                raw = json.dumps(ui)
                if len(raw) < 80000:
                    d["settings"]["ui"] = json.loads(raw)
            except (TypeError, ValueError):
                pass
        sh = body.get("shapes")
        if isinstance(sh, dict):   # the shape of the covers: playlists, albums, authors, mixes (Settings > Appearance)
            ok = ("default", "square", "round", "circle")
            d["settings"]["shapes"] = {k: (sh[k] if sh.get(k) in ok else "default") for k in ("pl", "al", "ar", "mx")}
            try:
                d["settings"]["shapes"]["r"] = max(0, min(50, int(sh.get("r", 16))))
            except (TypeError, ValueError):
                d["settings"]["shapes"]["r"] = 16
        if isinstance(body.get("pbLabels"), bool):
            d["settings"]["pbLabels"] = body["pbLabels"]
        if isinstance(body.get("lite"), bool):  # Lite mode: every add-on off (remembered, so turning Lite off brings the same ones back)
            st = d["settings"]
            ids = [p.parent.name for p in DLC_DIR.glob("*/dlc.json") if DLC_ID.match(p.parent.name)][:20]
            if body["lite"] and not st.get("lite"):
                st["liteWas"] = [i for i in ids if i not in (st.get("dlcOff") or [])]
                st["dlcOff"] = ids
            elif not body["lite"] and st.get("lite"):
                st["dlcOff"] = [i for i in (st.get("dlcOff") or []) if i not in (st.get("liteWas") or [])]
                st["liteWas"] = []
            st["lite"] = body["lite"]
        if isinstance(body.get("dlcOff"), list):  # add-ons switched off
            d["settings"]["dlcOff"] = [x for x in body["dlcOff"][:20] if isinstance(x, str) and DLC_ID.match(x)]
        v = body.get("visual")
        if isinstance(v, dict):
            clean = {k: bool(v[k]) for k in ("bigviz", "smallviz", "ticker", "icons", "banner", "status", "poster", "notes",
                                             "frameLists", "framePlayer", "frameTiles", "pol", "polGlow", "polAnim", "polAurora", "polGlass", "blurOn") if k in v}   # (the polished look used to be forgotten at every start: these were missing)
            if str(v.get("polR")) in ("0", "1", "2"):
                clean["polR"] = int(v["polR"])
            for k, low, high in (("blurN", 1, 30), ("wash", 0, 95), ("dim", 0, 90), ("tone", 0, 9)):   # the glass of the windows: blur strength and color layer
                if isinstance(v.get(k), (int, float)) and not isinstance(v.get(k), bool):
                    clean[k] = int(max(low, min(high, v[k])))
            if v.get("polV") == 2:
                clean["polV"] = 2
            if v.get("frame") in ("none", "gold", "polaroid", "film", "neon", "wood", "poster"):
                clean["frame"] = v["frame"]
            if v.get("titlePic") in ("classic", "glossy"):
                clean["titlePic"] = v["titlePic"]
            if v.get("posterPos") in ("right", "left"):
                clean["posterPos"] = v["posterPos"]
            if v.get("posterMode") in ("beside", "front", "behind"):
                clean["posterMode"] = v["posterMode"]
            for k, lo, hi in (("bigvizH", 15, 80), ("bigvizO", 10, 100), ("bigvizN", 12, 96), ("posterS", 20, 80),
                              ("posterO", 20, 100), ("notesN", 3, 60)):
                try:
                    clean[k] = max(lo, min(hi, int(v[k])))
                except (KeyError, TypeError, ValueError):
                    pass
            if v.get("bigvizC") in ("classic", "accent", "mono"):
                clean["bigvizC"] = v["bigvizC"]
            d["settings"]["visual"] = {**d["settings"].get("visual", {}), **clean}
        save_data(d)
        return jsonify(d)


@app.post("/api/friends")
def add_friend():
    name = str((request.get_json(force=True, silent=True) or {}).get("name") or "").strip()[:24]
    if not name:
        return jsonify(error="empty name"), 400
    with data_lock:
        d = load_data()
        if not any(f["name"].lower() == name.lower() for f in d["friends"]) and len(d["friends"]) < 100:
            d["friends"].append({"id": uuid.uuid4().hex[:8], "name": name})
        save_data(d)
        return jsonify(d)


@app.delete("/api/friends/<fid>")
def remove_friend(fid):
    with data_lock:
        d = load_data()
        d["friends"] = [f for f in d["friends"] if f["id"] != fid]
        save_data(d)
        return jsonify(d)


@app.post("/api/playlist/<pid>/add")
def playlist_add(pid):
    t = clean_track(request.get_json(force=True))
    if not t:
        return jsonify(error="bad track"), 400
    with data_lock:
        d = load_data()
        p = find_playlist(d, pid)
        if not p:
            return jsonify(error="not found"), 404
        if not any(x["id"] == t["id"] for x in p["tracks"]):
            p["tracks"].append(t)
        save_data(d)
        return jsonify(d)


@app.post("/api/playlist/<pid>/remove")
def playlist_remove(pid):
    vid = str(request.get_json(force=True).get("id") or "")
    with data_lock:
        d = load_data()
        p = find_playlist(d, pid)
        if not p:
            return jsonify(error="not found"), 404
        p["tracks"] = [x for x in p["tracks"] if x["id"] != vid]
        save_data(d)
        return jsonify(d)


@app.post("/api/playlist/<pid>/addmany")
def playlist_addmany(pid):
    """Several songs at once (a saved queue, an imported M3U file)."""
    items = (request.get_json(force=True, silent=True) or {}).get("tracks") or []
    with data_lock:
        d = load_data()
        p = find_playlist(d, pid)
        if not p:
            return jsonify(error="not found"), 404
        have = {x["id"] for x in p["tracks"]}
        added = 0
        for it in items[:500]:
            t = clean_track(it)
            if t and t["id"] not in have:
                p["tracks"].append(t)
                have.add(t["id"])
                added += 1
        save_data(d)
        return jsonify({**d, "added": added})


@app.get("/api/backup")
def backup_data():
    """Everything you made (likes, playlists, albums, friends, settings, rules) as one file."""
    with data_lock:
        text = json.dumps(load_data(), ensure_ascii=False, indent=1)
    return Response(text, mimetype="application/json")


def tame(v, key=""):
    """Clean a backup before it is used: ids, picture addresses and colors lose the characters page code is made of."""
    if isinstance(v, dict):
        return {re.sub(r'[<>"]', "", str(k)): tame(x, str(k)) for k, x in v.items()}
    if isinstance(v, list):
        return [tame(x, key) for x in v]
    if isinstance(v, str) and key in ("id", "pid", "children", "thumb", "color", "style", "theme"):
        return re.sub(r'[<>"`]', "", v)
    return v


@app.post("/api/restore")
def restore_data():
    body = request.get_json(force=True, silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("playlists"), list) or not isinstance(body.get("favorites"), list):
        return jsonify(error="This is not a MsCH.mp3 backup file"), 400
    with data_lock:
        try:
            if DATA_FILE.exists():   # (the data you have now is kept next to it, just in case)
                shutil.copyfile(DATA_FILE, DATA_FILE.with_name("mymusic.before-restore.json"))
        except OSError:
            pass
        save_data(tame(body))
        return jsonify(load_data())

@app.post("/api/playlist/<pid>/reorder")
def playlist_reorder(pid):
    """Drag and drop in a playlist: the page sends the song ids in their new order."""
    ids = [str(x) for x in (request.get_json(force=True, silent=True) or {}).get("ids") or []]
    with data_lock:
        d = load_data()
        p = find_playlist(d, pid)
        if not p:
            return jsonify(error="not found"), 404
        pos = {vid: i for i, vid in enumerate(ids)}
        old = p["tracks"]
        p["tracks"] = [t for _, t in sorted(enumerate(old), key=lambda x: (pos.get(x[1]["id"], len(ids) + x[0]), x[0]))]
        save_data(d)
        return jsonify(d)


@app.post("/api/album/toggle")
def album_toggle():
    a = clean_album(request.get_json(force=True))
    if not a:
        return jsonify(error="bad album"), 400
    with data_lock:
        d = load_data()
        if any(x["id"] == a["id"] for x in d["albums"]):
            d["albums"] = [x for x in d["albums"] if x["id"] != a["id"]]
        else:
            d["albums"].insert(0, a)
        save_data(d)
        return jsonify(d)


# ---------- search, albums, streaming ----------
FLAT = {"quiet": True, "extract_flat": True, "skip_download": True, "no_warnings": True}


_Q_SMALL = {"the", "a", "an", "of", "in", "on", "to", "and", "or", "by", "feat", "ft", "official", "audio", "video", "song", "lyrics", "и", "в", "на", "с", "по", "о", "та", "і", "у", "з", "песня", "пісня", "трек"}


def _q_words(s):
    return [w for w in re.sub(r"[\W_]+", " ", (s or "").lower().replace("ё", "е").replace("$", "s")).split() if w]


def words_fit(q, t):
    """Most of the words that were typed are in the title or the author (one or two words: all of them)."""
    want = [w for w in _q_words(q) if w not in _Q_SMALL]
    if not want:
        return True
    have = " ".join(_q_words((t.get("title") or "") + " " + (t.get("channel") or "")))
    tight = have.replace(" ", "")
    n = sum(1 for w in want if w in have or w in tight)
    return n >= (len(want) if len(want) <= 2 else -(-len(want) * 3 // 4))


@app.get("/api/search")
@no_queue
def search():
    q = request.args.get("q", "").strip()
    kind = request.args.get("type", "songs")
    if not q:
        return jsonify([])
    out = []
    link = YT_LINK.search(q) if kind != "albums" else None
    if link:   # a pasted YouTube link (any video, a song or not): it is shown as the one result, ready to play
        try:
            t = resolve_track(link.group(1))
            track_meta[t["id"]] = (t["title"], t["duration"])
            return jsonify([t])
        except Exception as e:  # noqa: BLE001
            return jsonify(error=str(e)[:200]), 502
    if request.args.get("sc") == "only":   # (SoundCloud is the slow one, 2-3 s: the page shows YouTube's songs at once and adds these when they come)
        got = [x for x in sc_search(q) if not not_song(x.get("title"), x.get("channel")) or not_song(q) or LIVE_Q.search(q)] if kind == "songs" else []
        return jsonify([x for x in got if not SEARCH_BAD.search(x.get("title") or "") and (SEARCH_COPY.search(q) or not SEARCH_COPY.search(tidy_title(x.get("title"))))])
    sc = request.args.get("sc", "1") != "0"
    ck = (q.lower(), kind, sc)
    hit = _search_cache.get(ck)
    if hit and time.time() - hit[0] < 600:   # (the same words give the same answer for 10 minutes: YouTube shuffles its order a little every time)
        return jsonify(only_songs(q, hit[1]) if kind == "songs" else hit[1])
    keep = kind + ("+sc" if sc and kind == "songs" else "")   # (with and without SoundCloud are two answers)
    old = asked_before(q, keep)
    if old:   # asked on another day: the kept answer at once, a new one is fetched behind it when it is older than a day
        _search_cache[ck] = (time.time(), old[1])
        if time.time() - old[0] > 86400:
            _sc_pool.submit(no_queue(search_again), q, kind, sc)
        return jsonify(sound_ahead(only_songs(q, old[1])) if kind == "songs" else old[1])
    try:
        out = search_build(q, kind, sc)
        _search_cache[ck] = (time.time(), out)
        if len(_search_cache) > 300:
            _search_cache.pop(next(iter(_search_cache)), None)
        asked_keep(q, keep, out)
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 500
    return jsonify(sound_ahead(only_songs(q, out)) if kind == "songs" else out)


def only_songs(q, rows):
    """Songs without their music videos (those have the Videos tab): what calls itself one goes, and so does an upload that does not say what it is
    when the record itself is in the list and is clearly shorter. A song that has nothing but its video keeps one row."""
    if CLIP_RE.search(q) or not rows:
        return rows
    topic = lambda x: bool(x.get("ytm") or re.search(r"-\s*Topic$", x.get("channel") or "", re.I) or AUDIO_MARK.search(x.get("title") or ""))
    name = lambda x: x.get("k") or songid.key(songid.core(x.get("name") or (x.get("title") or "").split(" - ", 1)[-1]))
    have, sure, out = {name(x) for x in rows if not is_clip(x.get("title"))}, {}, []
    for x in rows:
        if topic(x):
            sure.setdefault(name(x), []).append(float(x.get("duration") or 0))
    for x in rows:
        n = name(x)
        if is_clip(x.get("title")):
            if n in have or out:
                continue
            have.add(n)
        elif not topic(x) and x.get("src") != "sc" and any(d and (x.get("duration") or 0) - d > 6 for d in sure.get(n, ())):
            continue
        out.append(x)
    return out


def sound_ahead(rows):
    """The sound of the first two songs is looked up while the list is still on its way to the page."""
    for x in [x for x in rows if VID_RE.match(str(x.get("id") or "")) and len(str(x["id"])) == 11][:2]:
        if x["id"] not in stream_cache:
            _sc_pool.submit(no_queue(quiet_stream), x["id"])
    return rows


def quiet_stream(vid):
    try:
        resolve_stream(vid)
    except Exception:  # noqa: BLE001  (only a head start: pressing Play asks again)
        pass


def search_again(q, kind, sc):
    try:
        out = search_build(q, kind, sc)
        if out:
            _search_cache[(q.lower(), kind, sc)] = (time.time(), out)
            asked_keep(q, kind + ("+sc" if sc and kind == "songs" else ""), out)
    except Exception:  # noqa: BLE001
        pass   # (the kept answer stays)


def search_build(q, kind, sc):
    """The answer of a search: what YouTube has, put in the order of the real songs of the catalogue (found_rows: the same order the page showed at once)."""
    out = []
    dzj = _sc_pool.submit(no_queue(found_rows), q) if kind == "songs" else None   # the real songs the catalogue has for these words
    alj = _sc_pool.submit(no_queue(found_albums), q) if kind == "albums" else None
    views = {}
    ymj = _sc_pool.submit(no_queue(ytm_songs), q, 20, dzj) if kind == "songs" else None   # YouTube Music's own song search: only real songs (Topic uploads)
    scj = _sc_pool.submit(no_queue(sc_search), q) if kind == "songs" and sc else None   # (SoundCloud is asked at the same time as YouTube)
    if True:   # (one step in, as before)
        if kind == "albums":
            url = ("https://www.youtube.com/results?search_query="
                   + quote_plus(q + " album") + "&sp=EgIQAw%253D%253D")
            with yt_dlp.YoutubeDL({**FLAT, "playlistend": 15}) as ydl:
                res = ydl.extract_info(url, download=False)
            for e in (res.get("entries") or []):
                if not e:
                    continue
                thumbs = e.get("thumbnails") or []
                a = clean_album({
                    "id": e.get("id"), "title": e.get("title"),
                    "channel": e.get("channel") or e.get("uploader"),
                    "thumb": thumbs[-1].get("url") if thumbs else "",
                })
                if a:
                    out.append(a)
            try:
                real = alj.result(timeout=4)
            except Exception:  # noqa: BLE001
                real = []
            have = {(songid.key(songid.core(a["title"])), songid.key(songid.bare(a["channel"]))) for a in real}   # (the album itself with its author, cover and songs in order; then the uploads, without a second copy of it)
            twin = lambda a: any(t and t in songid.key(a["title"]) and w and (w in songid.key(a["title"]) or w in songid.key(a["channel"])) for t, w in have)
            out = real + [a for a in out if not twin(a)]
        elif kind == "videos":   # music videos only (the Videos tab): songs never mix in here, videos never in Songs
            seen = set()
            with yt_dlp.YoutubeDL(FLAT) as ydl:
                for qq in (q + " official music video", q + " music video"):
                    res = ydl.extract_info(f"ytsearch12:{qq}", download=False)
                    for e in (res.get("entries") or []):
                        if not e or e.get("id") in seen or not is_clip(e.get("title")):
                            continue
                        tr = clean_track({"id": e.get("id"), "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
                        if tr:
                            seen.add(tr["id"])
                            out.append(tr)
                    if len(out) >= 8:
                        break
        else:
            with yt_dlp.YoutubeDL(FLAT) as ydl:
                res = ydl.extract_info(f"ytsearch15:{q}", download=False)
                if len(res.get("entries") or []) < 3:   # (nothing for the words as typed: the words that were meant)
                    try:
                        meant = dzj.result(timeout=2).get("said") or q
                    except Exception:  # noqa: BLE001
                        meant = q
                    if meant.lower() != q.lower():
                        res = ydl.extract_info(f"ytsearch15:{meant}", download=False)
            for e in (res.get("entries") or []):
                if not e:
                    continue
                if (e.get("duration") or 0) > 600 or ALBUM_T.search(e.get("title") or ""):
                    continue   # (owner: no long videos and no whole albums among songs; albums have their own tab)
                t = clean_track({
                    "id": e.get("id"), "title": e.get("title"),
                    "channel": e.get("channel") or e.get("uploader"),
                    "duration": e.get("duration"),
                })
                if t:
                    views[t["id"]] = int(e.get("view_count") or 0)
                    out.append(t)
        if kind == "songs":
            out = [x for x in out if not SEARCH_BAD.search(x.get("title") or "") and not SEARCH_BAD.search(x.get("channel") or "")]   # (reactions, streams, reviews, podcasts: not songs)
            try:
                found = dzj.result(timeout=2)
            except Exception:  # noqa: BLE001
                found = {}
            typed, q = q, found.get("said") or q   # (q: the words that were meant, "ишддшу" is "billie")
            rows = found.get("rows") or []
            try:
                every = rows + search_rows(q)   # (asked a moment ago: at hand)
            except Exception:  # noqa: BLE001
                every = rows
            if ymj is not None:
                try:
                    ym = ymj.result(timeout=.8)
                except Exception:  # noqa: BLE001
                    ym = []
                have = {x["id"] for x in out}
                def asked(x):   # (YouTube Music also lists other songs of the author: only the ones the words ask for come first; letters compared, so a typo still fits)
                    import difflib
                    sq = lambda s: re.sub(r"\W+|_", "", s.lower())
                    song = sq(re.sub(r"\s*[\(\[].*?[\)\]]", "", x["title"].split(" - ", 1)[-1]))
                    art = sq(re.sub(r"\s*-\s*Topic$", "", x.get("channel") or "", flags=re.I))
                    qq = sq(q); q2 = qq.replace(art, "") if art else qq
                    return bool(song) and (song in qq or max(difflib.SequenceMatcher(None, song, qq).ratio(), difflib.SequenceMatcher(None, song, q2).ratio()) >= .75)
                pick = [x for x in ym if x["id"] not in have and asked(x)]
                sq2 = lambda s: re.sub(r"\W+|_", "", s.lower())
                mine = [x for x in pick if sq2(re.sub(r"\s*-\s*Topic$", "", x.get("channel") or "", flags=re.I)) in sq2(q)]
                real = {quickfind.one(r["title"], r["artist"]) for r in rows[:8]}
                known = [x for x in ym if x["id"] not in have and quickfind.one(x["title"].split(" - ", 1)[-1], re.sub(r"\s*-\s*Topic$", "", x.get("channel") or "", flags=re.I)) in real]   # (the uploads of the very songs the page shows)
                first = known + [x for x in (mine or pick)[:3] if x not in known]
                out = first + out   # (the songs YouTube Music knows come first; when the words name the author, only that author's)
        if scj is not None:
            out += scj.result()
        if kind == "songs":   # results that hold the words that were typed come first; videos that are not songs only when they were asked for
            if not not_song(q) and not LIVE_Q.search(q):
                out = [x for x in out if not not_song(x.get("title"), x.get("channel"))]
            if not SEARCH_COPY.search(q):
                out = [x for x in out if not SEARCH_COPY.search(tidy_title(x.get("title"))) and not re.search("karaoke|караоке|カラオケ", x.get("channel") or "", re.I)]
            late = lambda x: (not words_fit(q, x) and not words_fit(typed, x)) + (2 if SEARCH_COVER.search(x.get("title") or "") and not SEARCH_COVER.search(q) else 0)
            place = {(songid.key(r["title"]), songid.key(r["artist"])): i for i, r in enumerate(rows[:8])}
            worth, at = {}, {}
            for i, x in enumerate(out):   # (nothing is asked here: every answer is held against the catalogue's rows, a few microseconds each)
                g = artist_guess(x)
                m = songid.judge(x.get("title") or "", clean_channel(x.get("channel")), g, x.get("duration") or 0, every)
                worth[x["id"]] = songid.value(q, x, views.get(x["id"], 0), i, m) + (2 if re.search(r"-\s*Topic$", x.get("channel") or "") else 0) - (3 if is_clip(x.get("title")) or m and m.get("dur") and x.get("duration") and x["duration"] - m["dur"] > 12 and not re.search(r"-\s*Topic$", x.get("channel") or "") else 0)   # (the record before its music video; much longer than the record: a clip that does not say so)
                if m:
                    at[x["id"]] = place.get((songid.key(m["title"]), songid.key(m["artist"])), 99) if not songid.versions(x.get("title")) - songid.versions(q) else 99
                    if at[x["id"]] < 99:
                        x["k"] = quickfind.one(m["title"], m["artist"])   # (the page finds the row it already shows by this)
                    x["art"] = row_art(m)
                    if m["certain"]:
                        x["name"] = songid.pretty(x.get("title") or "", m)
                    if m["certain"] and songid.official(g, m["artist"], clean_channel(x.get("channel"))) != g:
                        x["who"] = songid.official(g, m["artist"], clean_channel(x.get("channel")))
                    _pass_put(pass_key(x.get("title") or "", x.get("channel") or ""), {k: v for k, v in m.items() if k not in ("rank", "fit", "tpart", "apart", "pic", "at")})
            out.sort(key=lambda x: -worth[x["id"]])
            out = sorted(out, key=lambda x: (0, at[x["id"]]) if at.get(x["id"], 99) < 99 else (1 + late(x), 0))   # (the songs shown while YouTube was asked keep their order; sorted keeps the order inside each group)
    return out


def who_named(q):
    """Which author the searched words name: the whole name, a slip in it, or the name with a song after it. {} when they name none."""
    q = re.sub(r"\s+", " ", q).strip()
    want = _nrm(q)
    if len(want) < 3:
        return {}
    rows = (_dz_get("search/artist?limit=12&q=" + quote_plus(q)) or {}).get("data") or []
    words, best, top = q.lower().split(), None, 0
    if len(words) > 2:   # ("charlie haden my funny valentine")
        for k in (2, 1):
            rows += (_dz_get("search/artist?limit=4&q=" + quote_plus(" ".join(words[:k]))) or {}).get("data") or []
    lat = _translit(q) if re.search("[а-яіїєґё]", q.lower()) else want
    for a in rows:
        n, fans = _nrm(a.get("name")), int(a.get("nb_fan") or 0)
        if len(n) < 2 or not a.get("nb_album"):
            continue
        like = max(difflib.SequenceMatcher(None, x, n).ratio() for x in {want, lat})
        if n == want:
            s = 3 if fans > 50 else 0
        elif like >= .84 and fans > 300:
            s = 1.5 + like
        elif want.startswith(n) and len(n) >= 5 and len(words) > 1 and re.match(re.escape(str(a.get("name") or "").lower()) + r"\b", q.lower()) and fans > 1000:
            s = 1.2
        else:
            continue
        s += min(.45, fans / 2e6) + (.3 if fans > 5000 else 0)
        if s > top:
            best, top = a, s
    if not best:   # (another alphabet: "Мумий Тролль" is "Mumiy Troll" there)
        a = dz_artist(q) if len(words) < 5 else None
        return {"name": a["name"], "img": a["img"].replace("500x500", "250x250"), "fans": a["fans"]} if a and a.get("albums") and a.get("fans", 0) > 1000 else {}
    if int(best.get("nb_fan") or 0) < 150000:   # ("see you again" is a song, though somebody is called that too)
        for t in (_dz_get("search?limit=6&q=" + quote_plus(q)) or {}).get("data") or []:
            if _nrm(re.sub(r"[(\[].*$", "", str(t.get("title") or ""))) == want and _nrm((t.get("artist") or {}).get("name")) != want and (t.get("rank") or 0) > 300000:
                return {}
    pic = str(best.get("picture_medium") or "")
    return {"name": str(best.get("name"))[:80], "img": "" if "/artist//" in pic else pic, "fans": int(best.get("nb_fan") or 0)}


@app.get("/api/who")
def who_route():
    q = request.args.get("q", "").strip()[:80]
    try:
        return jsonify(cached("who2|" + q.lower(), 7 * 86400, lambda: dz_first(who_named)(q), keep=lambda v: v is not None) if q else {})
    except Exception:  # noqa: BLE001  (the songs are found without it)
        return jsonify({})


@app.get("/api/suggest")
def suggest():
    """The songs of the catalogue for the words that are typed, with their covers: there in about 0.2 s, long before YouTube has answered.
    With type=albums: the albums."""
    q = request.args.get("q", "").strip()[:100]
    if len(q) < 2 and not quickfind.CJK.search(q):
        return jsonify([])
    try:
        if request.args.get("type") == "albums":
            return jsonify(found_albums(q))
        rows = found_rows(q)["rows"]
    except Exception:  # noqa: BLE001
        return jsonify([])
    return jsonify([find_row(r) for r in rows[:8]])


def find_row(r):
    """A catalogue row as the search list draws it."""
    return {"title": songid.pretty(r["title"], r) or r["title"], "full": r["title"], "artist": r["artist"], "dur": r.get("dur") or 0, "album": r.get("album", ""),
            "cover": row_art(r), "k": quickfind.one(r["title"], r["artist"])}


def search_rows(q):
    """What the catalogues have for exactly these words. Cyrillic and Japanese words often find nothing (or only strangers) in the first one: then the second is asked too."""
    def build():
        rows = dz_first(dz_rows)(q, 25)
        if re.search("[а-яіїєґё]", q.lower()) or quickfind.CJK.search(q):
            if not rows or not good_fit(quickfind.order(q, rows)):
                rows = rows + it_rows(q, 20)
        return rows
    return cached("dzq3|" + q.lower(), 7 * 86400, build)


def good_fit(rows):
    """Do the ordered rows really answer the words? A song nobody knows with a misspelled name does not count as one ("Bohemian Rapsody" by Vocal Six)."""
    r = rows[0] if rows else None
    if not r or r["fit"] < .84:
        return False
    return "aid" not in r or r["rank"] >= 250000 or r["apart"] >= .95 and r["fit"] >= .95 or r["tpart"] >= .8 and r["apart"] >= .8


YT_SAYS_OFF = re.compile(r"\b(караоке|текст|слова|минус|мінус|переклад|перевод|скачать|скачати|слушать|слухати|музика|музыка|на гитаре|на гітарі)\b|(?<=\s)(lyrics|karaoke|download|mp3|remix|cover|live|tutorial|reaction|instrumental|slowed|sped up)$", re.I)   # (English ones only at the end: "Live Forever")


def yt_says(q):
    """How YouTube's own search box completes these words (open, no key; only the words are sent). It knows slips, other keyboards and other alphabets."""
    def build():
        req = urllib.request.Request("https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&q=" + quote_plus(q[:100]), headers={"User-Agent": "MsCH.mp3/1.0 (music player)"})
        with urllib.request.urlopen(req, timeout=3) as r:
            raw = r.read(60000)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("cp1251", "replace")
        out = []
        for s in (json.loads(text)[1] or [])[:8]:
            s = str(s) if YT_SAYS_OFF.search(q) else re.sub(r"\s+", " ", YT_SAYS_OFF.sub(" ", str(s))).strip()
            if s and s not in out:
                out.append(s)
        return out
    return cached("said|" + q.lower(), 30 * 86400, build, keep=lambda v: v is not None)


def found_rows(q):
    """{"rows": the real songs for the typed words in their right order, "said": the words that were meant}. The words as they are first; only when no
    known song answers them: what this PC knows, the other keyboard layout, and YouTube's own completion."""
    q = re.sub(r"\s+", " ", q).strip()[:100]

    def build():
        first = quickfind.order(q, search_rows(q))
        if good_fit(first):
            who = first[0]["artist"]
            if first[0]["apart"] >= .95 and first[0]["tpart"] < .5 and first[0]["fit"] >= .95 and who.isascii() and re.search("[а-яіїєґё]", q.lower()):   # ("океан ельзи" is Okean Elzy there: under that name his songs come in the order people play them)
                try:
                    more = quickfind.order(who, search_rows(who))
                except Exception:  # noqa: BLE001
                    more = []
                if more and more[0]["apart"] >= .95 and len(more) >= 3:
                    first = more
            return {"rows": first, "said": q}
        here = quick_find(q)
        asks = [here["said"]] if here["sure"] and here["said"] != q else []
        flips = sorted(((quick_like(x), x) for x in quickfind.layouts(q)), reverse=True)
        flip = flips[0][1] if flips and flips[0][0] > quick_like(q) + .12 else ""
        if flip:
            asks.append(flip)

        def ask(x):
            try:
                rows = search_rows(x)
            except Exception:  # noqa: BLE001
                return x, []
            mine, its = quickfind.order(q, rows), quickfind.order(x, rows)
            return x, mine if mine and mine[0]["fit"] >= .84 else its
        value = lambda rows: rows[0]["fit"] * 10 + min(3.0, rows[0].get("rank", 0) / 300000.0) if rows else 0
        best, seen = [value(first), first, q], {q.lower()}

        def go(asks, most):
            todo = [x for i, x in enumerate(asks) if x.lower() not in seen and x not in asks[:i]][:most]
            seen.update(x.lower() for x in todo)
            if todo:
                with ThreadPoolExecutor(max_workers=4) as ex:
                    for n, (x, use) in enumerate(ex.map(no_queue(ask), todo)):
                        if value(use) - .2 * n > best[0]:
                            best[:] = [value(use) - .2 * n, use, x]
        go(asks, 2)
        if not asks or not good_fit(best[1]):
            try:
                near = lambda x: max(quickfind.match(quickfind.words(w), quickfind.words(x), ())[0] for w in (q, flip) if w)
                more = [x for x in yt_says(q)[:6] if quickfind.CJK.search(q) or near(x) >= .45][:4]   # (a completion that has little to do with the words is a guess)
            except Exception:  # noqa: BLE001
                more = []
            if not first and re.fullmatch(r"[a-z0-9 '.-]+", q.lower()) and len(quickfind.words(q)) > 1 and not here["sure"]:   # (nothing at all in Latin letters: maybe Cyrillic words written with them)
                more[1:1] = quickfind.cyrillic(q)
            go(more, 4 - min(2, len(asks)))   # (four more questions at most, side by side)
        rows, said = best[1], best[2]
        if flip and not rows:
            said = flip
        if here["sure"] and not good_fit(rows):   # (the catalogues do not have it, this PC does)
            own = [{"title": x.get("full") or x["title"], "artist": x["artist"], "dur": int(x.get("dur") or 0), "album": x.get("album", ""), "rank": 0, "art": x.get("cover", ""), "fit": x["fit"], "tpart": x["tpart"], "apart": x["apart"]}
                   for x in here["songs"][:3] if x["sure"] and x["fit"] >= .84]
            if own:
                rows, said = own + rows, here["said"]
        return {"rows": rows, "said": said}
    return cached("foundb|" + q.lower(), 7 * 86400, build, keep=lambda v: bool(v["rows"]) or v["said"] != q)


def found_albums(q):
    """The albums of the catalogue for the typed words, the known one first: they open with their songs in the right order."""
    q = re.sub(r"\s+", " ", re.sub(r"(?i)\b(full album|album|альбом)\b", " ", q)).strip()[:100]

    def ask(x):
        rows, ask = [], quickfind.words(x)
        got = (dz_first(_dz_get)("search/album?limit=20&q=" + quote_plus(x)) or {}).get("data") or []
        known = {}
        for r in search_rows(x):   # (how known an album is: its most played song)
            known[r.get("alb")] = max(known.get(r.get("alb"), 0), r.get("rank") or 0)
        for i, a in enumerate(got):
            title, who = str(a.get("title") or ""), str((a.get("artist") or {}).get("name") or "")
            if not title or not who or not a.get("id"):
                continue
            short = re.sub(r"\s*[\(\[][^\)\]]*(remaster|deluxe|edition|version|anniversary|expanded|bonus)[^\)\]]*[\)\]]", "", title, flags=re.I)
            c, t, p = quickfind.match(ask, quickfind.words(short), quickfind.words(songid.bare(who)))
            if c < .7:
                continue
            v = 10 * c + 2.5 * t + 1.5 * p + 3 * min(1.0, known.get(a["id"], 0) / 700000.0) - .08 * i - (0 if a.get("record_type") == "album" else 1.5)
            if quickfind.UNWANTED.search(title + " " + who) or songid.COMPILATION.search(title) and not songid.COMPILATION.search(x):
                v -= 5
            rows.append((v, c, {"id": "dz%d" % int(a["id"]), "title": title[:110], "channel": who[:80], "thumb": str(a.get("cover_medium") or ""), "cat": int(a["id"]), "n": int(a.get("nb_tracks") or 0),
                                "type": str(a.get("record_type") or "album"), "k": songid.key(short) + "|" + songid.key(who)}))
        rows.sort(key=lambda r: -r[0])
        same = [r for r in rows[:8] if r[0] > rows[0][0] - 4 and r[2]["k"].split("|")[0] == rows[0][2]["k"].split("|")[0]][:4]
        if len({r[2]["k"] for r in same}) > 1:   # several albums of one name: the one more people like (their pages are ready then, too)
            with ThreadPoolExecutor(max_workers=4) as ex:
                fans = list(ex.map(dz_first(lambda r: (dz_album(r[2]["cat"]) or {}).get("fans") or 0), same))
            like = {id(r): 4 * f / max(max(fans), 1) for r, f in zip(same, fans)}
            rows.sort(key=lambda r: -(r[0] + like.get(id(r), 0)))
        return rows

    def build():
        rows = ask(q)
        if not rows or rows[0][1] < .84:
            flips = sorted(((quick_like(x), x) for x in quickfind.layouts(q)), reverse=True)
            try:
                says = yt_says(q)[:1]
            except Exception:  # noqa: BLE001
                says = []
            for x in ([flips[0][1]] if flips and flips[0][0] > quick_like(q) + .12 else []) + says:
                more = ask(x) if quickfind.words(x) != quickfind.words(q) else []
                if more and (not rows or more[0][0] > rows[0][0]):
                    rows = more
                    break
        out, seen = [], set()
        for _, _, a in rows:
            k = a.pop("k")
            if k not in seen:
                seen.add(k)
                out.append(a)
        return out[:8]
    return cached("albq2|" + q.lower(), 7 * 86400, build)


# ---------- quick find: what this PC knows answers while you type, in a few milliseconds (quickfind.py) ----------
ASKED_FILE = APP_DIR / "searches.json"   # earlier searches with their answers; stays on this PC
_asked, _asked_timer, _asked_lock = {}, [None], threading.Lock()
try:
    _a = json.loads(ASKED_FILE.read_text(encoding="utf-8"))
    if _a.get("v") == 1:
        _asked.update({k: v for k, v in _a["q"].items() if isinstance(v, list) and len(v) == 2 and isinstance(v[1], list)})
except (OSError, ValueError, TypeError, KeyError, AttributeError):
    pass
_qf, _qf_lock = {"ix": None, "sig": None, "at": 0.0}, threading.Lock()


def asked_before(q, kind):
    hit = _asked.get(kind + "|" + re.sub(r"\s+", " ", q.lower()).strip())
    return (hit[0], [dict(x) for x in hit[1]]) if hit and time.time() - hit[0] < 30 * 86400 else None


def asked_keep(q, kind, out):
    if not out or kind == "videos" and len(out) < 2:
        return
    with _asked_lock:
        k = kind + "|" + re.sub(r"\s+", " ", q.lower()).strip()
        _asked.pop(k, None)
        _asked[k] = [int(time.time()), [dict(x) for x in out[:24]]]
        while len(_asked) > 300:
            _asked.pop(next(iter(_asked)))
        if _asked_timer[0] is None:
            _asked_timer[0] = threading.Timer(4, _asked_save)
            _asked_timer[0].daemon = True
            _asked_timer[0].start()


def _asked_save():
    with _asked_lock:
        _asked_timer[0] = None
        try:
            tmp = ASKED_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"v": 1, "q": _asked}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            tmp.replace(ASKED_FILE)
        except (OSError, RuntimeError):
            pass


def quick_build():
    """Your songs, the songs that ship with the app, every song looked up before, authors and albums seen: one index (about 0.1 s for 5000 songs)."""
    ix, d, people = quickfind.Index(), load_data(), {}
    art = lambda t: "https://i.ytimg.com/vi/%s/mqdefault.jpg" % t["id"] if not str(t["id"]).startswith("sc") else str(t.get("thumb") or "")

    def person(name, w, **more):
        k = songid.key(songid.bare(name))
        if k and len(name) < 60:
            p = people.setdefault(k, {"title": name, "w": 0.0, "n": 0})
            p["w"], p["n"] = max(p["w"], w), p["n"] + 1
            for f, v in more.items():
                if v and not p.get(f):
                    p[f] = v
    plays = d.get("plays") or {}
    own = [(t, 1.0) for t in d["favorites"]] + [(t, .8) for p in d["playlists"] for t in p.get("tracks") or []] + [(t, .6) for t in d["history"]]
    own += [(t, .2) for v in list(_asked.values()) for t in v[1][:4] if VID_RE.match(str(t.get("id") or ""))]
    for t, w in own:
        if not isinstance(t, dict) or not t.get("id") or not t.get("title") or t.get("local"):
            continue
        cover, who, name = known_song(t) or ("", "", "")
        who = who or t.get("who") or artist_guess(t)
        ix.add("song", name or t.get("name") or songid.core(tidy_title(t["title"]).split(" - ", 1)[-1] if songid.key(who) in songid.key(t["title"].split(" - ", 1)[0]) else t["title"]), who, full=t["title"],
               w=min(1.0, w + .04 * int(plays.get(t["id"]) or 0)) if w > .2 else w, id=t["id"], vt=t["title"], ch=t.get("channel") or "", dur=t.get("duration") or 0, cover=cover or t.get("art") or art(t))
        person(who, w)
    for r in list(_pass.values()):
        if r.get("certain") and r.get("artist"):
            ix.add("song", songid.pretty(r["title"], r) or r["title"], r["artist"], full=r["title"], album=r.get("album") or "", dur=r.get("dur") or 0, cover=row_art(r), w=.1)
            person(r["artist"], .1)
            if r.get("alb") and not songid.COMPILATION.search(r.get("album") or ""):
                ix.add("album", r["album"], r["artist"], cat=r["alb"], cover=row_art(r), w=.1)
    for line, t in list(line_cache.items()):
        who, _, name = line.partition(" - ")
        if name:
            cover = (known_song(t) or ("",))[0]
            ix.add("song", name, who, full=name, id=t["id"], vt=t["title"], ch=t.get("channel") or "", dur=t.get("duration") or 0, cover=cover or art(t), seed=1)
            person(who, .05)
    for k, v in list(_cat.items()):
        try:
            v = v[1]
            if k.startswith("dzq3|"):
                for r in v:
                    if (r.get("rank") or 0) > 150000 and not quickfind.UNWANTED.search(r["title"] + " " + r["artist"] + " " + (r.get("album") or "")):
                        ix.add("song", songid.pretty(r["title"], r) or r["title"], r["artist"], full=r["title"], album=r.get("album") or "", dur=r.get("dur") or 0, cover=row_art(r), rank=r["rank"])
                        person(r["artist"], 0, img=r.get("pic"))
            elif k.startswith("fast4|") and v.get("name"):
                person(v["name"], .3, img=v.get("img"))
                for r in v.get("top") or []:
                    ix.add("song", r["title"], r.get("artist") or v["name"], full=r["title"], album=r.get("album") or "", dur=r.get("dur") or 0, cover=r.get("cover") or "", rank=500000)
                for r in v.get("releases") or []:
                    if r.get("type") != "single":
                        ix.add("album", r["title"], v["name"], cat=r["id"], cover=r.get("cover") or "", w=.2, date=r.get("date") or "")
            elif k.startswith("albq2|"):
                for a in v[:4]:
                    ix.add("album", a["title"], a["channel"], cat=a["cat"], cover=a.get("thumb") or "", w=.1)
        except (AttributeError, KeyError, TypeError, IndexError):
            continue
    for f in d["follows"]:
        person(str(f.get("name") or ""), 1.0, img=f.get("img"))
    for p in people.values():
        ix.add("artist", p["title"], "", w=min(1.0, p["w"] + .03 * p["n"]), img=p.get("img") or "", n=p["n"])
    return ix.seal()


def quick_index():
    """The index; a changed library or new finds are taken in quietly, never while somebody waits (only the very first time)."""
    try:
        sig = (DATA_FILE.stat().st_mtime if DATA_FILE.exists() else 0, len(_pass) // 25, len(_cat) // 5, len(_asked), len(line_cache))
    except OSError:
        sig = _qf["sig"]
    if _qf["ix"] is None:
        with _qf_lock:
            if _qf["ix"] is None:
                _qf.update(ix=quick_build(), sig=sig, at=time.time())
    elif sig != _qf["sig"] and time.time() - _qf["at"] > 20 and _qf_lock.acquire(blocking=False):
        _qf["at"] = time.time()

        def go():
            try:
                _qf.update(ix=quick_build(), sig=sig, at=time.time())
            except Exception as e:  # noqa: BLE001
                print("quick find:", e)
            finally:
                _qf_lock.release()
        threading.Thread(target=go, daemon=True).start()
    return _qf["ix"]


def quick_find(q):
    return quick_index().find(q)


def quick_like(text):
    """0..1: how much a text looks like words this PC knows (pairs of letters). Tells "bohemian" from "ищруьшфт"."""
    ix, g = quick_index(), [x for w in quickfind.words(text) for x in songid._grams(w)]
    long = [w for w in re.findall(r"[a-z;',.\[\]]{4,}", text.lower())]
    dumb = sum(1 for w in long if not re.search("[aeiou]", w)) / len(long) if long else 0   # ("rfyjt" has no vowel: typed with another layout)
    return sum(min(1.0, len(ix.grams.get(x, ())) / 20.0) for x in g) / len(g) - .5 * dumb if g else 0.0


threading.Thread(target=lambda: (time.sleep(3), quick_index()), daemon=True).start()


@app.get("/api/quick")
def quick_route():
    """Every key you press: songs, authors and albums known on this PC. Nothing leaves the PC. "done": the same words were searched before, this is their answer."""
    q = request.args.get("q", "").strip()[:100]
    if not q or YT_LINK.search(q):
        return jsonify(songs=[], artists=[], albums=[], sure=False)
    r = quick_find(q)
    out = []
    for x in r["songs"]:
        out.append({"title": x["title"], "full": x.get("full") or x["title"], "artist": x["artist"], "album": x.get("album", ""), "dur": x.get("dur", 0), "cover": x.get("cover", ""), "sure": x["sure"], "fit": x["fit"], "k": quickfind.one(x.get("full") or x["title"], x["artist"]),
                    **({"id": x["id"], "track": {"id": x["id"], "title": x["vt"], "channel": x["ch"], "duration": x["dur"], "thumb": "https://i.ytimg.com/vi/%s/mqdefault.jpg" % x["id"]}} if x.get("id") else {})})
    return jsonify(songs=out, artists=[{"name": a["title"], "img": a.get("img", "")} for a in r["artists"]],
                   albums=[{"id": a["cat"], "title": a["title"], "artist": a["artist"], "cover": a.get("cover", "")} for a in r["albums"] if a.get("cat")], sure=r["sure"], said=r["said"])


_search_cache = {}
# copies of a song that are not the song: out of a search unless its words ask for them; covers by others go to the end
SEARCH_COPY = re.compile(r"\bkaraoke\b|караоке|\binstrumental\b|\b(piano|guitar|drum|bass|violin|ukulele)\s+(cover|version|tutorial|lesson)\b|\bfan\s*-?\s*(made|animat\w*)\b|\banimat(ed|ion)\s+(music\s+)?(video|meme)\b|\b(amv|gmv|edit audio)\b|\b(sped|speed)\s*up\b|\bslowed\b|\bnightcore\b|\b8d\b|\blooped\b|\b\d+\s*(hours?|hrs?)\b|\bai\s+cover\b|\btype\s+beat\b|\bmashup\b|\bминус(овка)?\b|\bмінус(івка)?\b|ускорен|замедлен|скорочен|カラオケ|弾いてみた|オルゴール", re.I)
SEARCH_COVER = re.compile(r"\bcover(ed)?\b|кавер|\bcover by\b|歌ってみた", re.I)
SEARCH_BAD = re.compile(r"\b(react(s|ion|ing)?|reaction video|podcast|interview|review|behind the scenes|vlog|livestream|stream highlights|#shorts|tiktok compilation|trailer|gameplay)\b|"
                        r"смотрит|реакци|стрим|нарезк|подкаст|интервью|обзор|разбор|влог|прохожден|трейлер|дивиться|реагу", re.I)


def ytm_songs(q, n=20, rows=None):
    """YouTube Music's song search (only songs, the official audio uploads): ids and titles from yt-dlp, the uploader (the
    artist's '- Topic' channel) from YouTube's oEmbed, all at once. [] when it does not answer. rows: the catalogue's answer on its way;
    only the songs it knows too are asked about."""
    try:
        with yt_dlp.YoutubeDL({**FLAT, "playlistend": n}) as ydl:
            res = ydl.extract_info("https://music.youtube.com/search?q=" + quote_plus(q) + "#songs", download=False)
    except Exception:  # noqa: BLE001
        return []
    es = [e for e in (res.get("entries") or []) if e and VID_RE.match(str(e.get("id") or ""))][:n]
    try:
        real = {"".join(quickfind.words(songid.core(r["title"]))) for r in rows.result(timeout=1)["rows"][:8]} if rows else set()
    except Exception:  # noqa: BLE001
        real = set()
    hits, per = [], {}
    for e in es:   # (two uploads a title are enough)
        k = "".join(quickfind.words(songid.core(str(e.get("title") or ""))))
        per[k] = per.get(k, 0) + 1
        if k in real and per[k] <= (2 if len(real) > 2 else 4):
            hits.append(e)
    es = hits[:9] or es[:4]
    def who(e):
        try:
            req = urllib.request.Request("https://www.youtube.com/oembed?format=json&url=" + quote_plus("https://www.youtube.com/watch?v=" + e["id"]), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=4) as f:
                return json.loads(f.read().decode("utf-8", "replace")).get("author_name") or ""
        except Exception:  # noqa: BLE001
            return ""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex:
        chans = list(ex.map(who, es))
    out = []
    for e, ch in zip(es, chans):
        if not ch:
            continue
        artist = re.sub(r"\s*-\s*Topic$", "", ch, flags=re.I)
        t = clean_track({"id": e["id"], "title": artist + " - " + str(e.get("title") or ""), "channel": ch, "duration": e.get("duration")})
        if t:
            t["ytm"] = True
            out.append(t)
    return out


# ---------- SoundCloud: a second place songs come from (search + play; yt-dlp reads SoundCloud too) ----------
SC_DIR = APP_DIR / "sc_cache"
from concurrent.futures import ThreadPoolExecutor as _TPE
_sc_pool = _TPE(max_workers=12)
_sc_lock = threading.Lock()


def sc_search(q, n=8):
    """SoundCloud tracks for a search, as tracks of this app (id "sc" + the track number). [] when SoundCloud does not answer."""
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "extract_flat": True, "noprogress": True}) as ydl:
            res = ydl.extract_info(f"scsearch{n}:{q}", download=False)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for e in (res.get("entries") or []):
        if not e or not str(e.get("id") or "").isdigit():
            continue
        dur = e.get("duration") or 0
        if dur and not 45 <= dur <= 600 or ALBUM_T.search(str(e.get("title") or "")):
            continue
        who, title = str(e.get("uploader") or "").strip(), str(e.get("title") or "").strip()
        th = e.get("thumbnails") or []
        t = {"id": "sc" + str(e["id"]), "title": title if " - " in title or not who else who + " - " + title, "channel": who,
             "duration": int(dur or 0), "thumb": (th[-1].get("url") if th else "") or "", "src": "sc"}
        track_meta[t["id"]] = (t["title"], t["duration"])
        out.append(t)
    return out


def sc_fetch(vid):
    """The SoundCloud song as a local file (SoundCloud only streams in pieces, HLS, which the player cannot play): copied once, kept."""
    SC_DIR.mkdir(exist_ok=True)
    f = SC_DIR / (vid + ".m4a")
    if f.is_file() and f.stat().st_size > 50_000:
        return f
    with _sc_lock:
        if f.is_file() and f.stat().st_size > 50_000:
            return f
        url = "https://api.soundcloud.com/tracks/soundcloud%3Atracks%3A" + vid[2:]
        with yt_dlp.YoutubeDL({"quiet": True, "noprogress": True, "format": "bestaudio"}) as ydl:
            info = ydl.extract_info(url, download=False)
        fm = info.get("url") or (info.get("requested_formats") or [{}])[0].get("url")
        if not fm:
            raise RuntimeError("SoundCloud gave no audio for this song")
        tmp = f.with_suffix(".part.m4a")
        hdr = "".join(f"{k}: {v}\r\n" for k, v in (info.get("http_headers") or {}).items())
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-headers", hdr, "-i", fm, "-vn", "-c", "copy", "-movflags", "+faststart", str(tmp)],
                           capture_output=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if r.returncode != 0 or not tmp.is_file():
            raise RuntimeError("Could not load this SoundCloud song: " + r.stderr.decode("utf-8", "ignore")[-160:])
        tmp.replace(f)
        olds = sorted(SC_DIR.glob("*.m4a"), key=lambda x: x.stat().st_mtime)
        for o in olds[:-300]:   # (the last 300 songs are kept)
            try:
                o.unlink()
            except OSError:
                pass
        return f


@app.get("/api/scfile/<vid>")
def sc_file(vid):
    if not re.fullmatch(r"sc\d{4,15}", vid):
        abort(404)
    try:
        f = sc_fetch(vid)
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502
    return send_from_directory(SC_DIR, f.name, mimetype="audio/mp4", conditional=True, max_age=3600)


ALBUM_T = re.compile(r"(full\s+album|\balbum\b|full\s+ep\b|\(full\s+ep\)|\bdeluxe\s+edition\b|\bmixtape\b|álbum|albüm|альбом|альбоми|альбомы|アルバム|专辑|full\s+tape|complete\s+(album|collection)|all\s+songs|greatest\s+hits\s+(full|album|playlist))", re.I)
CLIP_RE = re.compile(r"(official\s+((music|hd|4k|uhd|hq)\s+)*video|music\s+video|official\s+(mv|clip)|\bm/?v\b|video\s*oficial|clip\s+officiel|videoclip|official\s+visual\b|кліп|клип)", re.I)
NOT_CLIP = re.compile(r"\b(lyrics?|lyric\s+video|visuali[sz]er|audio|reaction|reacts?|cover|karaoke|instrumental|behind\s+the\s+scenes|making\s+of|teaser|trailer|tutorial|slowed|sped\s+up|nightcore|8d|remix|1\s+hour|full\s+album)\b", re.I)


def is_clip(title):
    """A real music video (the song with its own film), not an audio upload, a lyric video or a reaction."""
    return bool(CLIP_RE.search(title or "")) and not NOT_CLIP.search(title or "")


def clips_of(artist):
    """Music videos of one author, from a YouTube search (kept 6 hours)."""
    def build():
        try:
            with yt_dlp.YoutubeDL(FLAT) as ydl:
                res = ydl.extract_info(f"ytsearch14:{artist} official music video", download=False)
        except Exception:  # noqa: BLE001
            return None
        an, out = _nrm(artist), []
        for e in (res.get("entries") or []):
            t = clean_track({"id": e and e.get("id"), "title": e and e.get("title"), "channel": e and (e.get("channel") or e.get("uploader")), "duration": e and e.get("duration")}) if e else None
            if not t or not is_clip(t["title"]) or not (60 <= (t.get("duration") or 0) <= 720):
                continue
            if an and an not in _nrm(t["title"] + " " + (t.get("channel") or "")):
                continue   # (someone else's video)
            out.append(t)
        return out[:8]
    return cached("clips|" + _nrm(artist), 6 * 3600, build) or []


TWIN_BAD = re.compile(r"\b(live|remix|acoustic|cover|karaoke|instrumental|slowed|sped\s*up|nightcore|8d|reverb|1\s+hour|extended|edit|reaction|clean|mashup)\b", re.I)


AUDIO_MARK = re.compile(r"\b(audio|lyrics?|visuali[sz]er|аудио|аудіо|текст)\b", re.I)


def audio_twin(vid, title, channel, dur):
    """A music video often sounds different from the song (a skit before it, a cut, other mix), and then the timed lyrics
    of the record do not fit. When this upload is a video, or its length is not the record's, find the record itself
    on YouTube: the same title, the author's channel (or its "- Topic"), length within 3 s of the catalogue's. None = keep it."""
    facts = song_facts(title, channel) or {}
    want = int(facts.get("dur") or 0)
    clip = is_clip(title)
    ch0 = channel or ""
    plain = not clip and not re.search(r"-\s*Topic$", ch0, re.I) and not AUDIO_MARK.search(title or "")   # (an upload that does not say what it is: often the clip itself, "SEE YOU AGAIN featuring Kali Uchis")
    if not clip and not plain and (not want or not dur or abs(want - dur) <= 4):
        return None
    if plain and not want:
        return None   # (nothing to hold the found record against)
    artist = artist_of({"title": title, "channel": channel})
    bits = [x.strip() for x in re.split(r"\s+[-\u2013\u2014|]\s+", title) if x.strip()]
    rest = [x for x in bits if songid.by(_SONG_JUNK.sub(" ", x), artist) < .8]
    name = rest[0] if len(bits) > 1 and rest else title   # (also with a long dash, also "Song - Author")
    name = _FEAT_TAIL.sub("", _SONG_JUNK.sub(" ", name).split("|")[0]).strip(" -\"'")
    nn, an = _nrm(name), _nrm(artist)
    if not nn or not an:
        return None

    def build():
        best, bs = None, -1e9
        core, mine = songid.core(name), songid.versions(title)
        try:   # first the official audio uploads (YouTube Music's songs): the same name, author and version, nothing instrumental, karaoke, live or sped up
            for e in ytm_songs(f"{artist} {re.sub(r'[(].*', '', name)}".strip(), 8) or []:
                t = clean_track(e)
                if not t or t["id"] == vid or is_clip(t["title"]) or TWIN_BAD.search(t["title"]) and not TWIN_BAD.search(title) or songid.versions(t["title"]) ^ mine:
                    continue
                d, who = float(t.get("duration") or 0), re.sub(r"\s*-\s*Topic$", "", t.get("channel") or "")
                if songid.alike(songid.core(t["title"].split(" - ", 1)[-1]), core) < .86 or max(songid.by(who, artist), songid.by(t["title"].split(" - ", 1)[0], artist)) < .8:
                    continue
                if want and d and abs(d - want) > 6:
                    continue
                k = 20 - (abs(d - want) if want and d else 3) + (2 if (t.get("channel") or "").endswith("- Topic") else 0)
                if k > bs:
                    best, bs = t, k
        except Exception:  # noqa: BLE001
            pass
        if best:
            return best
        for q in (f"{artist} {name} audio", f"{artist} - {name}") if want and (clip or not dur or abs(want - dur) > 4) else ():
            try:
                with yt_dlp.YoutubeDL(FLAT) as ydl:
                    res = ydl.extract_info(f"ytsearch8:{q}", download=False)
            except Exception:  # noqa: BLE001
                continue
            for e in (res.get("entries") or []):
                t = clean_track({"id": e and e.get("id"), "title": e and e.get("title"), "channel": e and (e.get("channel") or e.get("uploader")),
                                 "duration": e and e.get("duration")}) if e else None
                if not t or t["id"] == vid or is_clip(t["title"]) or TWIN_BAD.search(t["title"]) and not TWIN_BAD.search(title):
                    continue
                d = t.get("duration") or 0
                if not d or abs(d - want) > 3 or nn not in _nrm(t["title"]):
                    continue
                ch = _nrm(t.get("channel") or "")
                if an not in ch:
                    continue   # (someone else's upload: a re-upload with the author's name in the title is not the record)
                s = 10 - abs(d - want) + (6 if (t.get("channel") or "").endswith("- Topic") else 0) + (3 if an in ch else 0)
                if s > bs:
                    best, bs = t, s
            if best and bs >= 12:
                break
        return best or {}
    r = cached("twin5|" + vid, 7 * 86400, build)
    return r or None


@app.get("/api/twin/<vid>")
def twin_route(vid):
    """The record version of a music video (see audio_twin): {id, title, channel, duration} or {}."""
    if not VID_RE.match(vid):
        abort(404)
    try:
        dur = float(request.args.get("dur", "0"))
    except ValueError:
        dur = 0
    try:
        ti, ch = request.args.get("title", "")[:200], request.args.get("channel", "")[:120]
        got = cached("twinr5|" + vid, 30 * 86400, lambda: audio_twin(vid, ti, ch, dur) or {}, keep=lambda v: v is not None)
        if got.get("id") and got["id"] not in stream_cache:
            _sc_pool.submit(no_queue(quiet_stream), got["id"])
        return jsonify(got)   # (kept: the second time a song plays it starts at once)
    except Exception:  # noqa: BLE001
        return jsonify({})


@app.get("/api/clipfor/<vid>")
def clip_for(vid):
    """The music video of the song that plays, for the Now playing panel: {id, dur, same} (same: as long as the song, so it can run in time) or {}.
    One quick search, kept for 30 days."""
    if not VID_RE.match(vid):
        abort(404)
    title, channel = request.args.get("title", "")[:200], request.args.get("channel", "")[:120]
    try:
        dur = float(request.args.get("dur", "0"))
    except ValueError:
        dur = 0

    def build():
        artist = artist_of({"title": title, "channel": channel})
        name = _FEAT_TAIL.sub("", _SONG_JUNK.sub(" ", title.split(" - ", 1)[-1]).split("|")[0]).strip(" -\"'")
        core, an = songid.key(songid.core(name)), _nrm(artist)
        if not core or not an:
            return {}
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            res = ydl.extract_info(f"ytsearch8:{artist} {name} official music video", download=False)
        best, top = {}, 0
        for i, e in enumerate(res.get("entries") or []):
            t, d = str(e.get("title") or ""), float(e.get("duration") or 0)
            if not e.get("id") or not 45 <= d <= 720 or NOT_CLIP.search(t) or TWIN_BAD.search(t) and not TWIN_BAD.search(title) or gig_upload(t, e.get("channel")):
                continue
            ch = _nrm(e.get("channel") or e.get("uploader") or "")
            own = bool(ch) and (an in ch or ch in an)
            if core not in songid.key(t) or not (own or an in _nrm(t)) or not (is_clip(t) or own and not AUDIO_MARK.search(t) and not re.search(r"-\s*Topic$", e.get("channel") or "", re.I) and dur and abs(d - dur) > 4):   # (an upload of the author that is not as long as the record is his video too)
                continue
            s = 4 * is_clip(t) + 3 * own + (2 if dur and abs(d - dur) <= 4 else 0) - i * .2
            if s > top:
                best, top = {"id": e["id"], "dur": d, "same": bool(dur and abs(d - dur) <= 4)}, s
        return best
    try:
        got = cached("clipfor2|" + vid, 30 * 86400, build, keep=lambda v: v is not None)
        if got.get("id"):   # (its address is asked for at once: the picture is there when the window opens)
            threading.Thread(target=no_queue(video_ahead), args=(got["id"],), daemon=True).start()
        return jsonify(got)
    except Exception:  # noqa: BLE001
        return jsonify({})


PAL_HUES = {"sunset": (330, 18, 44), "ocean": (214, 188, 158), "neon": (305, 186, 268), "fire": (356, 20, 46), "team": (0, 50, 128), "ice": (200, 198, 222)}   # (the same sets as PAL_STOPS in the page)


@app.get("/api/coverpal")
def cover_pal():
    """Which of the colour sets fits a cover best, and its strongest colour: {pal, hex}."""
    u = request.args.get("u", "")[:400]
    if not u.startswith("https://"):
        abort(400)
    import colorsys
    import numpy as np

    def build():
        r = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-protocol_whitelist", "https,tls,tcp,crypto,httpproxy", "-i", u, "-vf", "scale=40:40", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=12, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        px = np.frombuffer(r.stdout, np.uint8)
        if px.size != 4800:
            return None
        c = np.array([colorsys.rgb_to_hsv(*(p / 255.0)) for p in px.reshape(-1, 3)])
        w = c[:, 1] ** 1.3 * c[:, 2] * ((c[:, 1] > .18) & (c[:, 2] > .14))
        if w.sum() < .035 * len(w):   # (grey, black and white)
            return {"pal": "ice", "hex": "#dfe7f2"}
        hue = c[:, 0] * 360
        hist = np.histogram(hue, 36, (0, 360), weights=w)[0]
        main = int(np.argmax(hist + .5 * np.roll(hist, 1) + .5 * np.roll(hist, -1))) * 10 + 5
        near = lambda h, x: np.abs((h - x + 180) % 360 - 180)
        fit = {}
        for k, hs in PAL_HUES.items():   # (every colour of the cover to the nearest colour of the set, and no colour of the set that the cover does not have)
            fit[k] = float((np.min([near(hue, h) for h in hs], axis=0) * w).sum() / w.sum() + .30 * np.mean([near(np.array([h]), hue[w > 0]).min() for h in hs]) + .5 * min(near(np.array([h]), main)[0] for h in hs))
        fit["ice"] += 14
        m = near(hue, main) < 18
        sat = float(np.average(c[m, 1], weights=w[m] + 1e-6))
        rgb = colorsys.hsv_to_rgb(main / 360, min(1, max(.55, sat)), 1)
        return {"pal": min(fit, key=fit.get), "hex": "#%02x%02x%02x" % tuple(round(x * 255) for x in rgb)}
    return jsonify(cached("coverpal1|" + u, 90 * 86400, build, keep=lambda v: v is not None) or {})


@app.post("/api/clips")
def clips_route():
    """A feed of music videos: of the authors sent (yours), mixed so that one author never comes twice in a row."""
    d = request.get_json(force=True, silent=True) or {}
    names = [str(x)[:80] for x in (d.get("artists") or []) if str(x).strip()][:8]
    with ThreadPoolExecutor(max_workers=4) as pool:
        lists = list(pool.map(clips_of, names))
    out, seen = [], set(str(x) for x in (d.get("skip") or [])[:200])
    for k in range(8):
        for L in lists:
            if k < len(L) and L[k]["id"] not in seen:
                seen.add(L[k]["id"])
                out.append(L[k])
    return jsonify(clips=out[:60])


@app.get("/api/album/<aid>")
def album(aid):
    if not ALB_RE.match(aid):
        abort(404)
    try:
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/playlist?list={aid}", download=False)
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 502
    channel = info.get("channel") or info.get("uploader") or ""
    tracks = []
    for e in (info.get("entries") or [])[:200]:
        if not e:
            continue
        t = clean_track({
            "id": e.get("id"), "title": e.get("title"),
            "channel": e.get("channel") or e.get("uploader") or channel,
            "duration": e.get("duration"),
        })
        if t:
            tracks.append(t)
    return jsonify(id=aid, title=info.get("title") or "", channel=channel, tracks=tracks)


# ---------- Mix: related songs that keep the music going ----------
# Uses YouTube's own "radio" list for the current song, then throws away anything
# that is not a song (podcasts, interviews, long compilations, live streams...).
MIX_BAD = re.compile(
    r"podcast|interview|full album|compilation|live ?stream|24/7|"
    r"\b\d+\s*(hours?|hrs?)\b|tutorial|trailer|gameplay|\bnews\b|episode|\breview\b|"
    r"vlog|lesson|asmr|karaoke|#shorts|\bshorts\b|\bnightcore\b|slowed|sped up|8d audio|"
    r"реакци|реакці|реакшн|реагиру|реагую|подкаст|интервью|інтерв.ю|обзор|огляд|стрим|стрім|влог|трейлер|геймплей|"
    r"новости|новини|выпуск|випуск|серия|серія|урок|караоке|скорость|ускорен|замедлен|разбор|розбір|топ ?\d+|\btop ?\d+\b|"
    r"сборник|збірка|нарезка|нарізка|в\s*первый\s*раз|вперше|first time hearing|listening to|hear for the first|"
    r"sound ?(effects?|fx)\b|\bsfx\b|\befx\b|efectos? de sonido|ringtone|\bfoley\b|green ?screen|(white|brown|pink) noise|"
    r"walkthrough|unboxing|let'?s play|how to (make|change|fix|install|build|draw|get|use|clean|repair)|official trailer|"
    r"звук\w* ?эффект|звуков\w* ефект|рингтон|летсплей|прохождени|проходженн|распаковка",
    re.I)
mix_cache = {}  # seed id -> (time, entries)


def looks_like_song(title, dur, channel=""):
    try:
        dur = float(dur or 0)
    except (TypeError, ValueError):
        return False
    return 60 <= dur <= 600 and not MIX_BAD.search(title or "") and not not_song(title, channel, dur)


# Things that are not one song: lists of songs, whole concerts and films, and videos that talk ABOUT music.
# NOT_SONG: always out. ABOUT_HARD: out unless the artist's own channel or an "official audio" mark says it is a song ("Chain Reaction").
# ABOUT_SOFT: words that real songs use too ("Breakdown", "Music For a Sushi Restaurant", "The Story of O.J."): a plain "Artist - Title" is enough.
NOT_SONG = re.compile(
    r"\bblind\s+auditions?\b|\bgot\s+talent\b|\bthe\s+voice\s+(kids?|usa|uk|of)\b|\bx\s+factor\b|\bnever\s+heard\s+before\b|неудачны\w+\s+кадр|\bкадры\s+\d+\s*$|\bнов(ый|ая)\s+(рэп|музыка)\s+и\b|\bпремьера\s+нового\b|\bшоу\s*[.:]\s|\bбез\s+музыки\b|\bкак\s+(сделать|создать|написать)\s+(трек|песн|бит|музык)|\bfull\s+ep\b|\bpt\.?\s*\d+\s+of\s+\d+\b|"
    r"\b(songs|hits|music|playlist|mix|chart)\s*(of\s*)?[\[(|:,-]*\s*20[12]\d\b|\b20[12]\d\s+(songs|hits|music mix|playlist|charts?)\b|"
    r"\b(top|best)\s+\d+\b|\b\d+\s+(best|greatest|most|top|biggest)\s+(\w+\s+){0,2}(songs|albums|tracks|hits|artists|bands)\b|\b(best|greatest)\s+(songs|albums|hits)\s+(of|ever)\b|"
    r"\b(study|chill|gym|workout|sad|lofi|lo-fi|phonk|party|sleep|relaxing|gaming|rock|pop|rap|love)\s+(songs\s+)?(playlist|mix)\b|\bplaylist\s*(\(|\[|\||to|for|20)|non-?stop|mega\s?mix|\bdj\s+set\b|"
    r"\bfull\s+(concert|show|set|movie|film|performance|documentary|discography|interview|episode|podcast)\b|\bconcert\s+film\b|"
    r"\bvideo\s+essay\b|\b(dies|dead)\s+at\s+\d+\b|\bbande[- ]annonce\b|\bсмотрит\s*:|\b(short|official|full|mini|music)\s+documentary\b|\bdocuseries\b|\blyrics?\s+explained\b|\breally\s+means?\??\b|\b(funniest|best|cutest)\s+moments\b|\bspotify\b.{0,4}\bwrapped\b|\b(reveals|explains|inducts|reacts|confirms|responds)\s+(\w+\s+)?(what|why|how|he|she|they|the|to|his|her|into|\w+\s+into)\b|\btalks\s+with\b|\bfull\s+performance\b|\blyrics\s*(&|and)\s*meaning\b|\bgenius\s+verified\b|\bfirst\s+time\s+(hearing|listening|reaction|watching)\b|\b(song|album|music|video|first)\s+reaction\b|\breact(s|ing|ion)?\s+to\b|"
    r"\banswers?\s+(\w+\s+){0,3}questions\b|\binterview\s+with\b|\b(talks|speaks|opens\s+up)\s+(about|on)\b|\bhow\s+(to|i|we|he|she|they)\s+(make|made|makes|play|sing|produce|produced|write|wrote|record|recorded|mix|mixed)\b|\badvice\s+(for|to)\b|"
    r"\blearn\s+(guitar|piano|drums|bass|to\s+play)\b|\b(guitar|piano|drum|bass)\s+(lesson|tutorial|tabs?|chords)\b|\btype\s+beat\b|\bguess\s+the\s+(song|artist|lyrics?)\b|"
    r"\b(album|song|track|gear|book|movie|concert)\s+review\b|\branking\s+(every|all|the)\b|\bevery\s+[\w'’&. -]{2,40}\s+(song|album|video)s?\b|\btier\s?list\b|\biceberg\s+(explained|video)\b|\bunreleased\s+(songs|leaks)\b|"
    r"\b(ep|episode)\.?\s*\d+\s*[:|-]|\bpodcast\s*(\||#|ep|\d)|\bofficial\s+(teaser\s+)?trailer\b|\bteaser\s+trailer\b|\bbehind\s+the\s+scenes\b|"
    r"песни\s+20[12]\d|пісні\s+20[12]\d|новинки\s+(музыки|музики)?\s*20[12]\d|хиты\s+20[12]\d|хіти\s+20[12]\d|лучшие\s+(песни|хиты|треки)|найкращі\s+(пісні|хіти|треки)|плейлист|плейліст|"
    r"полный\s+(концерт|альбом|фильм)|повний\s+(концерт|альбом|фільм)|документальн|интервью|інтерв.ю|реакция\s+на|реакція\s+на|обзор\s+(альбома|песни)|огляд\s+(альбому|пісні)", re.I)
# a recording from a concert, put up by somebody in the crowd: a day with a city, "@ place", the words for a concert
GIG = re.compile(
    r"[(\[][^)\]]*\b\d{1,2}[./]\d{1,2}[./](20)?\d\d\b[^)\]]*[)\]]|\b\d{1,2}[./]\d{1,2}[./]20\d\d\b|\blive\s+(at|from|in|on)\b|\bconcert\b|\bfestival\b|\bfancam\b|\bfest\b.*\b20\d\d\b|"
    r"\bконцерт\w*|\bвыступлени\w*|\bвиступ\w*|\bфестивал\w*|\bс\s+концерта\b|\bвживую\b|\bнаживо\b|\bлайв\b|\bvk\s+(fest|музыка\s+летом)|\bвк\s+фест", re.I)


LIVE_Q = re.compile(r"\blive\b|\blive\s+at\b|" + GIG.pattern, re.I)   # (a search that asks for a concert)


def gig_upload(title, channel):
    """True for a concert recording that is not the author's own upload: the sound is a phone in a crowd."""
    s, ch = title or "", re.sub(r"(vevo|\s-\s*topic|official|music)\s*$", "", (channel or "").strip(), flags=re.I)
    if not GIG.search(s) or not ch or re.search(r"-\s*Topic$|VEVO$", channel or "", re.I):
        return False
    k = lambda x: re.sub(r"[\W_]+", "", x.lower())
    return not (len(k(ch)) > 2 and k(ch) in k(s))


ABOUT_HARD = re.compile(
    r"\binterview\b|(?<!chain )\breactions?\b|\breact(s|ing|ors?)?\b|\bpodcast\b|\btrailer\b|\btutorial\b|\breview(ed)?\b|\bvlog\b|\bunboxing\b|\bgameplay\b|\bessay\b|\bplaylist\b|\bconcert\b.*\bfull\b|\branked\b|\branking\b|\bsnippets?\b|"
    r"\banaly[sz](is|ed|ing)\b|\b(best|top|new|popular|trending|viral|latest)\s+([\w'&-]+\s+){0,3}(songs|hits|tracks)\b|\bjust\s+(destroyed|exposed|announced)\b|\bfull\s+video\b|\bmix\s*#?\d+\b|\bdj\s+mix\b|"
    r"\bwhy\s+(is|are|does|do|did|was|everyone)\b.*\b(song|album|music|artist|band|fans?)\b|\bin\s+\d+\s+(minutes|days|seconds)\b|\bstudio\s+(tour|video|session\s+with)\b|новая\s+песня\s+20[12]\d\s*\|.*\|", re.I)
ABOUT_SOFT = re.compile(
    r"\bbreakdown\b|\bdocumentary\b|\bhow\s+to\b|\bexplained\b|\bmeaning\s+of\b|\bmaking\s+of\b|\biceberg\b|\bsongs\s+(to|for|that|you)\b|\bmusic\s+(to|for)\s+\w+|\bbehind\s+the\s+(song|lyrics|band|music)\b|"
    r"\bthe\s+(story|history|rise|fall|downfall|problem|truth)\s+(of|with|behind|about)\b|\bwhy\s+i\b.*\b(song|album|music|artist|band|fans?)\b|\bjust\s+(released|dropped)\b", re.I)
# channels that talk about music and never post a song of their own
TALK_CH = re.compile(r"^(genius|gq|talent recap|vanity fair|60 minutes|djvlad|family feud|cbs (mornings|news|sunday morning)|nbc news|abc news|bbc news|cnn|fox news|livenow from fox|entertainment tonight|access hollywood|e! news|tmz|wired|complex|hot ones|first we feast|theneedledrop|fantano|rick beato|polyphonic|trash theory|middle 8|professor of rock|watchmojo\.com|msmojo|loudwire|singeo|drumeo|pianote|guitareo|breakfast club power.*|netflix( family| music)?|the pop song professor|nardwuar.*)$", re.I)
_SONG_MARK = re.compile(r"\bofficial\s+(\w+\s+){0,2}(audio|video|visuali[sz]er|lyrics?)\b|\bofficial\s+lyric\s+video\b|\(\s*(audio|visuali[sz]er|lyrics?|lyric\s+video|live[^)]*|demo|remaster[^)]*)\s*\)|\blyrics?\s*[\])]?\s*$|\bacoustic\b|\blive\s+(at|from|on|in)\b", re.I)


def not_song(title, channel="", dur=0):
    """True when a title is clearly not one song. The channel helps with the doubtful ones."""
    s, ch = title or "", channel or ""
    if NOT_SONG.search(s) or TALK_CH.search(ch.strip()) or gig_upload(s, ch):
        return True
    hard, soft = ABOUT_HARD.findall(s), ABOUT_SOFT.findall(s)
    if not hard and not soft:
        return False
    k = lambda x: re.sub(r"[\W_]+", "", re.sub(r"(vevo|\s-\stopic|official)\s*$", "", x.strip(), flags=re.I).lower())
    parts = re.split(r"\s+[-–—|]\s+", s, maxsplit=1)
    own = bool(re.search(r"(\s-\stopic|vevo)\s*$", ch, re.I)) or (len(parts) == 2 and len(k(ch)) > 2 and (k(ch) in k(parts[0]) or k(parts[0]) in k(ch) and len(k(parts[0])) > 2))
    if own and len(hard) + len(soft) < 3:
        return False
    if hard:
        return not (_SONG_MARK.search(s) and len(hard) == 1 and not soft)
    if len(soft) > 1:
        return True
    return not (_SONG_MARK.search(s) or len(s.split()) <= 6 or (len(parts) == 2 and len(s.split()) <= 11))

def verify_music(vid):
    """True unless YouTube itself says this video is not in the Music category."""
    try:
        yt_gate()
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True,
                               "noplaylist": True}) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False, process=False)
        if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
            return False
        cats = info.get("categories")
        if cats:
            return "Music" in cats
        return True
    except Exception:  # noqa: BLE001
        return True  # could not check: the title and length filters already passed


def mix_candidates(vid, channel):
    c = mix_cache.get(vid)
    if c and time.time() - c[0] < 3 * 3600:
        return list(c[1])
    out = []
    try:
        with yt_dlp.YoutubeDL({**FLAT, "playlistend": 50}) as ydl:
            for kind in ("RDAMVM", "RD"):   # YouTube Music's radio stays closer to the author; the ordinary one when it has none
                try:
                    res = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}&list={kind}{vid}", download=False)
                except Exception:  # noqa: BLE001
                    continue
                out = [e for e in (res.get("entries") or []) if e]
                if kind == "RDAMVM":
                    for e in out:
                        e["ytm"] = True   # (YouTube Music lists only music: no need to ask about each song)
                if len(out) >= 10:
                    break
    except Exception:  # noqa: BLE001
        pass
    artist = re.sub(r"\s*-\s*Topic$", "", channel or "", flags=re.I).strip()
    if len(out) < 10 and artist:  # fallback: more songs by the same artist
        try:
            with yt_dlp.YoutubeDL(FLAT) as ydl:
                res = ydl.extract_info(f"ytsearch20:{artist} official audio", download=False)
            out += [e for e in (res.get("entries") or []) if e]
        except Exception:  # noqa: BLE001
            pass
    if out:
        mix_cache[vid] = (time.time(), out)
    if len(mix_cache) > 120:
        mix_cache.pop(next(iter(mix_cache)), None)
    return list(out)


# Fallback / "Surprise me": songs from songs.txt ("Artist - Title" per line), each looked up
# on YouTube and the first result that looks like a real song is used.
def load_song_list():
    try:
        lines = (RES_DIR / "songs.txt").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [l.strip() for l in lines if l.strip() and not l.lstrip().startswith("#")]


SONG_LIST = load_song_list()


LINE_FILE = APP_DIR / "linecache.json"   # "Artist - Title" -> the YouTube song found for it, remembered so a mix opens at once the next time
line_cache = {}
line_seed = {}   # songseed.json comes with the app: the songs of songs.txt and mixes.txt already found, so a mix opens at once on a new PC too
try:
    for _l, _v in json.loads((RES_DIR / "songseed.json").read_text(encoding="utf-8")).items():
        _t = clean_track({"id": _v[0], "title": _v[1], "channel": _v[2], "duration": _v[3]})
        if _t:
            line_seed[_l] = _t
except (OSError, ValueError, IndexError, TypeError):
    pass
line_cache.update(line_seed)
try:
    line_cache.update(json.loads(LINE_FILE.read_text(encoding="utf-8")))
except (OSError, ValueError):
    pass
line_dirty = [0]


def find_listed_song(line, exclude):
    t = line_cache.get(line)
    if t is None:
        try:
            with yt_dlp.YoutubeDL(FLAT) as ydl:
                res = ydl.extract_info(f"ytsearch3:{line} official audio", download=False)
        except Exception:  # noqa: BLE001
            return None
        for e in (res.get("entries") or []):
            if not e:
                continue
            c = clean_track({"id": e.get("id"), "title": e.get("title"),
                             "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
            if c and looks_like_song(c["title"], c["duration"], c.get("channel")):
                t = c
                break
        if t:
            line_cache[line] = t
            line_dirty[0] += 1
            if line_dirty[0] >= 8:
                line_dirty[0] = 0
                try:
                    own = {k: v for k, v in dict(line_cache).items() if line_seed.get(k) is not v}
                    LINE_FILE.write_text(json.dumps(own, ensure_ascii=False), encoding="utf-8")
                except OSError:
                    pass
    return t if t and t["id"] not in exclude else None


def lines_to_tracks(lines, n, exclude):
    """The first n different songs, in the order of the lines. The ones already known need no internet: only when they are too few
    the others are looked up, all at once."""
    picked, ids = [], set(exclude)
    for l in lines:
        t = line_cache.get(l)
        if t and t["id"] not in ids:
            ids.add(t["id"])
            picked.append(t)
    if len(picked) >= min(n, round(len(lines) * .75)):   # (a short section, "Sleep", has fewer songs than were asked for)
        return picked[:n]
    picked, ids = [], set(exclude)
    with ThreadPoolExecutor(16) as pool:
        for t in pool.map(carry(lambda l: find_listed_song(l, ids)), lines):
            if t and t["id"] not in ids:
                ids.add(t["id"])
                picked.append(t)
    return picked[:n]


def surprise_picks(n, exclude):
    """n random songs from songs.txt (empty list if the file is missing)."""
    if not SONG_LIST:
        return []
    return lines_to_tracks(random.sample(SONG_LIST, min(len(SONG_LIST), n + 8)), n, exclude)


@app.post("/api/mix")
def mix():
    d = request.get_json(force=True, silent=True) or {}
    vid = str(d.get("id") or "")
    try:
        n = max(1, min(int(d.get("n") or 3), 20))
    except (TypeError, ValueError):
        n = 3
    close, same = {"close": 1.6, "far": -.5}.get(d.get("near"), .35), d.get("who") == "same"   # (Mix's own settings: how close to the song, how often the same author)
    exclude = {str(x) for x in (d.get("exclude") or [])[:300]} | {vid}
    if not VID_RE.match(vid):  # nothing to base the mix on: surprise me
        return jsonify(drop_disliked(surprise_picks(n, exclude)))
    cands, seen, sure = [], set(), set()
    for e in mix_candidates(vid, str(d.get("channel") or "")):
        t = clean_track({"id": e.get("id"), "title": e.get("title"),
                         "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
        if not t or t["id"] in exclude or t["id"] in seen:
            continue
        if not looks_like_song(t["title"], t["duration"], t.get("channel")):
            continue
        seen.add(t["id"])
        if e.get("ytm"):
            sure.add(t["id"])
        cands.append(t)
    mine = artist_key({"title": track_meta.get(vid, ("",))[0], "channel": str(d.get("channel") or "")}) if same else ""
    like, was = taste(), {song_key({"title": track_meta[x][0], "channel": ""}) for x in exclude if x in track_meta}
    most, uniq, per = max(like["artists"].values(), default=1) or 1, [], {}
    near = {t["id"]: i / max(1, len(cands)) for i, t in enumerate(cands)}   # (the start of the radio list is the closest to the song)
    luck = {t["id"]: random.random() + close * near[t["id"]] - (.9 if same and mine and artist_key(t) == mine else 0) - .3 * max(-1.0, min(1.0, like["artists"].get(artist_key(t), 0) / most)) + .25 * int(like["skips"].get(t["id"]) or 0) for t in cands}
    for t in sorted(drop_disliked(cands), key=lambda t: luck[t["id"]]):
        k, a = song_key(t), artist_key(t)
        if k in was or not mix_fit(t):
            continue
        was.add(k)   # (one song in several uploads: once)
        per[a] = per.get(a, 0) + 1
        uniq.append((0 if same else per[a], len(uniq), t))
    cands = [t for _, _, t in sorted(uniq, key=lambda x: x[:2])]   # (another author each time, while there are others)
    picked = []
    with ThreadPoolExecutor(5) as pool:
        for i in range(0, min(len(cands), max(20, n + 5)), 5):
            batch = cands[i:i + 5]
            for t, ok in zip(batch, pool.map(lambda x: x["id"] in sure or verify_music(x["id"]), batch)):
                if ok:
                    picked.append(t)
            if len(picked) >= n:
                break
    picked = picked[:n]
    if len(picked) < n:  # YouTube's radio had too little: top up from songs.txt
        picked += surprise_picks(n - len(picked), exclude | {t["id"] for t in picked})
    return jsonify(drop_disliked(picked))


# ---------- Mixes: genre and mood playlists made on demand ----------
# Songs come from the "# ---- section ----" lists in songs.txt (genres) and mixes.txt (moods).
# A mix is only built when you open it (about 20 songs, cached for 15 minutes), so it stays light on YouTube.
def load_sections(path):
    out, cur = {}, None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        s = line.strip()
        m = re.match(r"^#\s*-{2,}\s*(.+?)\s*-{2,}\s*$", s)
        if m:
            cur = m.group(1).strip().lower()
            out[cur] = []
        elif s and not s.startswith("#") and cur is not None:
            out[cur].append(s)
    return out


SECTIONS = {**load_sections(RES_DIR / "songs.txt"), **load_sections(RES_DIR / "mixes.txt")}
MIX_SECTION = {"pop": "pop", "rap": "hip hop / r&b", "rock": "rock / alternative / metal", "indie": "indie / folk / chill",
               "electro": "electronic / dance", "classics": "classics / soundtracks / misc", "east": "ukrainian / eastern european",
               "happy": "happy mix", "sad": "sad mix", "chill": "chill mix", "workout": "workout mix", "party": "party mix",
               "focus": "focus mix", "romance": "romance mix", "night": "night drive mix", "morning": "morning mix",
               "gaming": "gaming mix", "rainy": "rainy day mix", "throwback": "throwback mix", "summer": "summer mix",
               "sleep": "sleep mix"}
mix_pick_cache = {}  # mix key -> (time, tracks)


mix_last = []   # lines given lately


def picks_from_lines(pool, n, exclude):
    if not pool:
        return []
    like = taste()["artists"]
    most = max(like.values(), default=1) or 1
    def pull(line):   # (chance, tipped towards authors you like; the ones of the last mix wait)
        w = 1 + 2 * max(0.0, like.get(line.split(" - ", 1)[0].lower(), 0) / most)
        return random.random() ** (1 / w) - (.6 if line in mix_last else 0)
    lines, per = [], {}
    for line in sorted(pool, key=pull, reverse=True):
        a = songid.key(line.split(" - ", 1)[0])
        per[a] = per.get(a, 0) + 1
        if per[a] <= 2:
            lines.append(line)
        if len(lines) >= n + 6:
            break
    mix_last.extend(lines[:n])
    del mix_last[:-120]
    return spread(lines_to_tracks(lines, n, exclude))


@app.post("/api/mixes/<key>")
@person_waits
def make_mix(key):
    body = request.get_json(force=True, silent=True) or {}
    if key in ("your", "discover"):  # your own mix = recommendations from your likes, playlists and plays (discover: new authors only)
        return recommend()
    sec = MIX_SECTION.get(key)
    if not sec or not SECTIONS.get(sec):
        return jsonify(error="unknown mix"), 404
    n = max(20, min(120, int(body.get("n") or 20))) if str(body.get("n") or "20").isdigit() else 20
    c = mix_pick_cache.get(key)
    if c and not body.get("fresh") and time.time() - c[0] < 900 and len(c[1]) >= n * .6:
        return jsonify(tracks=drop_disliked(c[1]))
    tracks = drop_disliked(picks_from_lines(SECTIONS[sec], n, set()))
    if tracks:
        mix_pick_cache[key] = (time.time(), tracks)
    return jsonify(tracks=tracks)


@app.post("/api/playlist/import")
def playlist_import():
    body = request.get_json(force=True, silent=True) or {}
    name = str(body.get("name") or "").strip()[:60] or "New playlist"
    tracks, seen = [], set()
    for t in (body.get("tracks") or [])[:100]:
        t = clean_track(t)
        if t and t["id"] not in seen:
            seen.add(t["id"])
            tracks.append(t)
    with data_lock:
        d = load_data()
        pid = uuid.uuid4().hex[:8]
        d["playlists"].append({"id": pid, "name": name, "tracks": tracks})
        save_data(d)
        return jsonify({**d, "created": pid})


# ---------- Recommendations: the Mix algorithm run on your taste ----------
# Seeds = a few recent likes / plays (one per artist). Each seed's YouTube radio list is filtered
# like Mix does; songs that show up in several radio lists rank higher. New people (almost no
# likes or plays yet) get popular songs from songs.txt instead.
rec_cache = {}  # "popular" -> (time, tracks)


# ---- who made a song. The page has the same rules (artistName in index.html): change both.
AU_NOISE = re.compile(r"^(?:(?:official|music|lyrics?|lyric|audio|video|visuali[sz]er|clip|hd|hq|4k|mv|m/v|extended|looped|perfectly|full|song|version|remaster(?:ed)?|live|slowed|reverb|sped up|nightcore|текст|кліп|клип|премьера|премʼєра|трека|(?:19|20)\d\d)[\s/,&+.!]*)+$", re.I)
AU_UPLOADER = re.compile(r"songs?\b|music|lyrics?|lyricz|текст|slowed|sped|channel|records?\b|recordings?\b|tracks\b|entertainment|official|sounds?\b|audio|archives?\b|tv\b|\d{3,}|[_.]|lyri[cxk]|letras?\b|vibes?\b|fans?\b|hype\b|песен|песни|п[іi]сн[іi]|пісень|nightcore|reverb|playlists?\b|karaoke|mashups?\b|soundtracks?\b", re.I)
AU_OST = re.compile(r"\b(?:o\.?s\.?t\.?|soundtrack)$", re.I)   # ("... OST" is a film or a game, not who made the song)
AU_VER = re.compile(r"[\(\[][^\)\]]*\b(?:clean|explicit|remix|remaster(?:ed)?|version|slowed|sped up|soundtrack|ost|lyrics?|acoustic|demo|instrumental|extended|official (?:audio|video|music video))\b[^\)\]]*[\)\]]", re.I)   # (said about a song, never about an author)
AU_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
AU_FEAT = re.compile(r"\s*[\(\[]?\b(feat\.?|ft\.?|featuring)(?=\s).*$", re.I)


def tidy_title(s):
    """Fancy letters become plain ones ("𝗲𝘅𝘁𝗲𝗻𝗱𝗲𝗱"), "[MV]" and the like in front go away."""
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"^\s*(?:[\[\(【](?:mv|m/v|pv|official[^\]\)】]*|клип|кліп|премьера[^\]\)】]*)[\]\)】]\s*)+", "", s, flags=re.I)
    return re.sub(r"^\s*прем(?:ьера|['ʼ’]?[єе]ра)\s+(?:клипа|кліпу|трека|треку|песни|пісні|сингла|синглу)(?:\s*,?\s*(?:19|20)\d\d)?[\s!:,.|–—-]+(?=\S)", "", s, flags=re.I).strip()   # ("Премьера клипа! Author - Song")


def clean_channel(c):
    """"Official Arctic Monkeys", "KaliUchisVEVO", "X - Topic" -> the name itself."""
    s = unicodedata.normalize("NFKC", c or "").strip()
    if re.search(r"VEVO$", s, re.I):
        s = re.sub(r"\s*VEVO$", "", s, flags=re.I)
        s = "".join(" " + ch if i and ch.isupper() and s[i - 1].islower() else ch for i, ch in enumerate(s))
    for _ in range(3):
        n = re.sub(r"\s*-\s*Topic$", "", s, flags=re.I)
        n = re.sub(r"^(the\s+)?official\s+(?=\S)", "", n, flags=re.I)
        n = re.sub(r"\s*[\(\[]?\s*(official|offiziell)(\s+(channel|music|band|artist|audio|videos?|tv|page|account))?\s*[\)\]]?$", "", n, flags=re.I)
        n = re.sub(r"\s+(music\s+)?(channel|канал)$", "", n, flags=re.I)
        n = re.split(r"\s+/\s+", n)[0].strip()
        if not n or n == s:
            break
        s = n
    return s


_known_au = [0.0, frozenset()]


def known_authors():
    """Authors that are sure in your own songs: an official "- Topic" / VEVO channel, or a channel the title names too."""
    if time.time() - _known_au[0] > 120:
        _known_au[0] = time.time()
        d, got, nrm, met = load_data(), set(), lambda s: re.sub(r"[\W_]+", "", s.lower()), {}
        for t in (d.get("history") or []) + [t for p in d.get("playlists") or [] for t in p.get("tracks") or []]:
            raw = str(t.get("channel") or "")
            k = nrm(clean_channel(raw))
            if len(k) > 2 and k != "release" and (re.search(r"-\s*Topic$|VEVO$", raw, re.I) or k == nrm(str(t.get("title") or "").split(" - ")[0])):
                got.add(k)
            two = re.sub(r"\s*[\(\[【][^\)\]】]*[\)\]】]", "", tidy_title(t.get("title"))).split(" - ")   # a name that stands before two different songs is an author, whoever uploaded them
            if len(two) == 2 and not any(AU_NOISE.match(x.strip()) for x in two):
                a, b = (nrm(AU_FEAT.sub("", x)) for x in two)
                if len(a) > 2 and b and not a.isdigit():
                    met.setdefault(a, set()).add(b)
        got.update(k for k, v in met.items() if len(v) > 1)
        _known_au[1] = frozenset(got)
    return _known_au[1]


def artist_of(t):
    """Who made the song: the catalogue's word when the song is known there for certain, else the best guess from the title."""
    g = artist_guess(t)
    p = _pass.get(pass_key(t.get("title") or "", t.get("channel") or ""))
    return songid.official(g, p["artist"], clean_channel(t.get("channel"))) if p and p.get("certain") else g


def artist_guess(t):
    """Best guess of who made the song. The channel, when the title names it too (or it is the artist's own "- Topic" one); else the side of the title that is the author."""
    title, raw = tidy_title(t.get("title")), t.get("channel") or ""
    ch, nrm = clean_channel(raw), lambda s: re.sub(r"[\W_]+", "", s.lower())
    fin = lambda s: re.sub(r"\s*[&,]\s*@.*$", "", AU_FEAT.sub("", s)).strip(" \t\"'«»“”-–—|")[:80].strip()
    kc = nrm(ch)
    if re.search(r"-\s*Topic$|VEVO$", raw, re.I) and not re.search(r"records?|recordings", ch, re.I) and kc != "release":
        return fin(ch) or ch
    who = [w for w in ([ch] + re.split(r"\s+(?:and|и|та|&|x)\s+|\s*,\s*", ch)) if nrm(w)]
    bare = re.sub(r"\s*[\(\[【][^\)\]】]*[\)\]】]", "", title).strip()
    sides = [x.strip() for x in re.split(r"\s*(?:[–—]|//)\s*|\s+\|\s*|\s*\|\s+|(?<=\w{3})\|(?=\w{2})|\s+-\s+|(?<=\S):\s+", bare) if x.strip()]
    dash = " - " in title
    kn = known_authors()
    clear = [x for x in sides if not AU_NOISE.match(x) and not AU_OST.search(x)] or sides
    sides = sides if len(clear) == 1 and len(sides) == 2 and re.fullmatch(r"\d+", sides[0]) and clear[0] == sides[1] and kc not in kn else clear   # ("1979 - The Smashing Pumpkins": a year can be a song)
    for x in sides if len(sides) > 1 else []:   # a side that is the channel itself, wherever it stands: "Song - Toby Fox & Someone", "twenty one pilots: Heathens"
        for w in who:
            n, k = nrm(AU_FEAT.sub("", x)), nrm(w)
            if n == k or (len(k) >= 3 and n.startswith(k) and re.match(r"\s*(,|&|x\b|х\b|and\b|\+)", x[len(w):], re.I)):
                return fin(x)
    if kc and len(sides) > 1 and len(kc) >= 3 and any(kc in nrm(x) for x in sides[:2]):
        k0 = nrm(sides[0])
        return fin(sides[0]) if dash and kc in k0 and re.search(r",|&|\s[xх]\s|\band\b", sides[0]) else fin(ch)
    if len(sides) > 1:   # "Song - Gotye" on "gotyemusic", "snowstrippers fan": the channel is called after one side
        near = [x for x in sides[:2] if len(nrm(AU_FEAT.sub("", x))) >= 5 and (kc.startswith(nrm(AU_FEAT.sub("", x))) or kc.endswith(nrm(AU_FEAT.sub("", x))))]
        if len(near) == 1:
            return fin(near[0])
    uploader = not ch or bool(AU_UPLOADER.search(ch))
    by = re.match(r"^(.{2,}?)\s+by\.?\s+(\S.{1,40}?)(?:\s+lyrics?)?$", bare, re.I)
    if by and (uploader or " " not in ch) and len(sides) < 2 and not re.match(r"(me|you|my|your|now|side|the way|night|day)\b", by.group(2), re.I):
        return fin(by.group(2))
    if len(sides) < 2 and re.fullmatch(r"[^-]*[^\W\d_][^-]*-[^-]*", bare) and not re.search(r"\d-\d", bare):
        sides = [x.strip() for x in bare.split("-") if x.strip()]
        if len(sides) == 2 and not (uploader or re.search(r"\s&\s|,", bare)):   # ("Lo-Fi" on an artist's own channel is a word, not a dash)
            sides = [bare]
    if len(sides) < 2 and uploader and not dash:
        two = [x for x in re.split(r"\s{2,}", bare) if x]
        sides = two if len(two) == 2 else sides
    if len(sides) < 2 and kc not in kn:
        m = re.match(r"^([^\"“”«»「」『』]{2,40}?)\s*(?:\"[^\"]{2,}\"|“[^”]{2,}”|«[^»]{2,}»|「[^」]+」|『[^』]+』)\s*(?:(?:official|music|video|audio|lyrics?|mv|pv|hd|hq|4k)\s*)*$", bare, re.I)
        if m:   # Dr. Dog "Where'd All The Time Go?"
            return fin(m.group(1))
        two = re.split(r"\s+/\s+", bare)
        if len(two) == 2 and not dash and AU_CJK.search(bare):   # the Japanese way: "Song / Author feat. Singer"
            return fin(re.sub(r"\s*(?:\b(?:official|music video|mv|pv)\b\s*)+$", "", two[1], flags=re.I))
        words = [w for w in AU_FEAT.sub("", bare).split() if nrm(w)]
        for i in range(len(words) - 1, 0, -1):   # nothing between the author and the song, but an author of yours: "Gorillaz 19-2000", "Kerosene Crystal Castles"
            for one in (words[:i], words[-i:]):
                k = nrm("".join(one))
                if k in kn and (i > 1 or len(k) >= 8):
                    return fin(" ".join(one))
    if len(sides) < 2:
        return fin(ch)
    left, right = sides[0], sides[1]
    if re.fullmatch(r"(mix|track|трек)?[\s.#№\d]*", left, re.I) and re.search(r"[^\W\d_]", right):   # "505 - Arctic Monkeys" on a stranger's channel, "MIX. 02 - Song" on the author's own
        return fin(ch) if re.match(r"(mix|track|трек)", left, re.I) or len(sides) > 2 else fin(right)
    if any(re.fullmatch(r"\d{1,3}", x) for x in sides[1:-1]) and ch:   # "Album - 6 - Song"
        return fin(ch)
    if re.match(r"\d{1,3}\.\s+\S", left) and ch:   # "30. Song (Soundtrack) - ..."
        return fin(ch)
    named = lambda s: any(nrm(p) in kn for p in re.split(r"\s*(?:,|&|\s[xх]\s)\s*", AU_FEAT.sub("", s)))
    if named(right) and not named(left):   # "Young - Vacations", "Song - Kanye West": an author of your other songs
        return fin(right)
    if named(left) and not named(right):
        return fin(left)
    full = title.split(" - ")
    if len(full) == 2 and AU_VER.search(full[0]) and not AU_VER.search(full[1]):   # "Song (Clean) - Author"
        return fin(right)
    if not dash and "|" not in title and re.search(r"\S:\s", bare):   # "Author: Song ft. Somebody"
        return fin(left)
    if not dash and not uploader and re.search(r"\|", title) and not re.search(r"official\s+(audio|video|music)", title, re.I):   # "Song | something" on a channel that is not an uploader's
        return fin(ch)
    many = lambda s: bool(re.search(r"\s&\s|,|\s[xх]\s|\bfeat\.?|\bft\.?|/|^dj\s", s, re.I))
    if (not dash and many(right) and not many(left)) or (re.match(r"dj\s", right, re.I) and not re.match(r"dj\s", left, re.I)):
        return fin(right)
    return fin(left) or fin(ch)


def artist_key(t):
    return artist_of(t).lower()


# ---------- "I do not like this": songs and authors you turned away from are left out of every mix and recommendation ----------
def dislikes():
    """(ids of disliked songs, disliked authors in lower case, {author: how many of their songs you disliked})"""
    d = load_data().get("dislikes") or {}
    songs = {s["id"] for s in d.get("songs", []) if isinstance(s, dict) and s.get("id")}
    artists = {str(a).lower() for a in d.get("artists", [])}
    soft = {}
    for s in d.get("songs", []):
        k = str(s.get("artist") or "").lower() if isinstance(s, dict) else ""
        if k:
            soft[k] = soft.get(k, 0) + 1
    return songs, artists, soft


def drop_disliked(tracks):
    songs, artists, _ = dislikes()
    if not songs and not artists:
        return [t for t in tracks if t and not not_song(t.get("title"), t.get("channel"))]
    return [t for t in tracks if t and t["id"] not in songs and artist_key(t) not in artists and not not_song(t.get("title"), t.get("channel"))]


@app.post("/api/dislike")
def dislike_api():
    b = request.get_json(force=True, silent=True) or {}
    on = b.get("on", True) is not False
    with data_lock:
        d = load_data()
        dl = d["dislikes"]
        if b.get("kind") == "artist":
            name = str(b.get("artist") or "").strip()[:80]
            if not name:
                return jsonify(error="no author"), 400
            dl["artists"] = [a for a in dl["artists"] if str(a).lower() != name.lower()]
            if on:
                dl["artists"].append(name)
        elif b.get("kind") == "song":
            t = clean_track(b.get("track"))
            if not t:
                return jsonify(error="bad song"), 400
            dl["songs"] = [s for s in dl["songs"] if s.get("id") != t["id"]]
            if on:
                dl["songs"].append({"id": t["id"], "title": t["title"], "channel": t["channel"], "artist": artist_of(t)})
                d["favorites"] = [x for x in d["favorites"] if x["id"] != t["id"]]   # a song you dislike is no longer a favorite
        else:
            return jsonify(error="bad request"), 400
        save_data(d)
    mix_pick_cache.clear()   # (the kept recommendations are filtered when they are shown)
    page_cache.clear()
    return jsonify(d)   # (the whole data, like the other save routes: the page takes it over)


artist_cache = {}  # artist (lower) -> (time, entries)


def artist_songs(name):
    """More songs by one author: a YouTube search, keeping results that really mention the name."""
    key = name.lower().strip()
    c = artist_cache.get(key)
    if c and time.time() - c[0] < 600:
        return list(c[1])
    out = []
    try:
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            res = ydl.extract_info(f"ytsearch20:{name} official audio", download=False)
        for e in (res.get("entries") or []):
            if e and key in f"{e.get('title') or ''} {e.get('channel') or e.get('uploader') or ''}".lower():
                out.append(e)
    except Exception:  # noqa: BLE001
        pass
    artist_cache[key] = (time.time(), out)
    if len(artist_cache) > 40:
        artist_cache.pop(next(iter(artist_cache)), None)
    return list(out)


@app.post("/api/artist-mix")
@person_waits
def artist_mix():
    """'Author song mixing': songs by the same author as the one you right-clicked."""
    d = request.get_json(force=True, silent=True) or {}
    name = str(d.get("artist") or "").strip()[:80]
    if not name:
        return jsonify(error="no artist"), 400
    try:
        n = max(1, min(int(d.get("n") or 8), 15))
    except (TypeError, ValueError):
        n = 8
    exclude = {str(x) for x in (d.get("exclude") or [])[:300]}
    cands, seen = [], set()
    for e in artist_songs(name):
        t = clean_track({"id": e.get("id"), "title": e.get("title"),
                         "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
        if t and t["id"] not in exclude and t["id"] not in seen and looks_like_song(t["title"], t["duration"], t.get("channel")):
            seen.add(t["id"])
            cands.append(t)
    random.shuffle(cands)
    return jsonify(drop_disliked(cands)[:n])


def style_of(t, online=False):
    try:
        return (predict_song(t, online=online, web=False) or {}).get("top") or {}
    except Exception:  # noqa: BLE001
        return {}


def style_fit(seed, t):
    """0..5: the same genre (+3) and the same sub-genre (+2) as the seed style."""
    if not seed or not seed.get("g"):
        return 0.0
    p = style_of(t)
    return (3.0 if p.get("g") == seed["g"] else 0.0) + (2.0 if seed.get("sub") and p.get("sub") == seed["sub"] else 0.0)


def style_search(seed, n=25):
    """Songs found by searching the seed's sub-genre (or genre) by name: the style itself, not just YouTube's neighbours."""
    name = (seed or {}).get("sub") or (seed or {}).get("g")
    if not name:
        return []
    try:
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            res = ydl.extract_info(f"ytsearch{n}:{name} songs", download=False)
        return [e for e in (res.get("entries") or []) if e]
    except Exception:  # noqa: BLE001
        return []


@app.post("/api/genre-mix")
@person_waits
def genre_mix():
    """Songs of OTHER authors in the same style as this song: YouTube's radio list for it (similar songs), without the author itself,
    at most two songs per author, nothing you disliked."""
    d = request.get_json(force=True, silent=True) or {}
    vid = str(d.get("id") or "")
    if not VID_RE.match(vid):
        return jsonify(error="bad song"), 400
    me = str(d.get("artist") or "").strip().lower()[:80]
    try:
        n = max(1, min(int(d.get("n") or 8), 20))
    except (TypeError, ValueError):
        n = 8
    exclude = {str(x) for x in (d.get("exclude") or [])[:300]} | {vid}
    base = re.sub(r"[\(\[].*?[\)\]]|[^a-z0-9]+", "", str(d.get("title") or "").lower().split(" - ")[-1])   # the song itself, uploaded again by someone else

    def usable(entries):
        out = []
        for e in entries:
            t = clean_track({"id": e.get("id"), "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
            if not t or t["id"] in exclude or not looks_like_song(t["title"], t["duration"], t.get("channel")):
                continue
            a = artist_key(t)
            if a and me and (a == me or me in a or a in me):   # the same author: not what was asked
                continue
            if me and me in t["title"].lower():   # a remix or cover of this author
                continue
            if base and re.sub(r"[\(\[].*?[\)\]]|[^a-z0-9]+", "", t["title"].lower().split(" - ")[-1]) == base:
                continue
            out.append(t)
        return drop_disliked(out)
    radio = mix_candidates(vid, str(d.get("channel") or ""))
    cands = usable(radio)
    near = {}
    for place, e in enumerate(radio):
        if e.get("id") and e["id"] not in near:
            near[e["id"]] = max(0.0, 1 - place / 45)
    if len({artist_key(t) for t in cands}) < 4:   # the radio list was thin: look at a few authors from it and take their songs
        names = []
        for t in cands:
            if artist_of(t) and artist_of(t) not in names:
                names.append(artist_of(t))
        with ThreadPoolExecutor(3) as pool:
            for more in pool.map(lambda a: usable(artist_songs(a)), names[:3]):
                cands += more
    # rank: close in YouTube's radio list (0..4), the same genre (+3) and sub-genre (+2), a little chance so it is not always the same
    sp = style_of({"id": vid, "title": str(d.get("title") or ""), "channel": str(d.get("channel") or "")}, online=True)
    fits = {t["id"]: style_fit(sp, t) for t in cands}
    if sp.get("g") and sum(1 for t in cands if fits[t["id"]] >= 3) < n:   # too few of the same style: the style's own songs join in
        for t in usable(style_search(sp)):
            if t["id"] not in fits:
                fits[t["id"]] = max(3.0, style_fit(sp, t))
                near[t["id"]] = .35
                cands.append(t)
    cands.sort(key=lambda t: 4 * near.get(t["id"], .3) + fits.get(t["id"], 0) + random.random() * .9, reverse=True)
    picked, per, seen = [], {}, set()
    for t in cands:
        k = artist_key(t)
        if t["id"] in seen or per.get(k, 0) >= 2:
            continue
        seen.add(t["id"])
        per[k] = per.get(k, 0) + 1
        picked.append(t)
        if len(picked) >= n:
            break
    return jsonify(picked)


# ---------- Spotify playlist import ----------
# A public Spotify playlist (or album) page is read from Spotify's embed page (no account, no key; it lists up to 100 songs).
# Each song is then looked up on YouTube and the matches become a playlist here. Runs in the background, two searches at a time.
SPOTIFY_ID = re.compile(r"(?:open\.spotify\.com/(?:intl-[a-z]+/)?|spotify:)(playlist|album)[/:]([A-Za-z0-9]{22})")
spotify_jobs = {}   # job id -> state
spotify_lock = threading.Lock()


def _spotify_entity(o):
    if isinstance(o, dict):
        if isinstance(o.get("trackList"), list):
            return o
        for v in o.values():
            r = _spotify_entity(v)
            if r:
                return r
    elif isinstance(o, list):
        for v in o:
            r = _spotify_entity(v)
            if r:
                return r
    return None


def spotify_read(kind, sid):
    req = urllib.request.Request(f"https://open.spotify.com/embed/{kind}/{sid}",
                                 headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                                          "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=15, context=genreweb._ssl_ctx()) as r:
        html = r.read().decode("utf-8", "replace")
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("Spotify did not give the list (is the playlist public?)")
    ent = _spotify_entity(json.loads(m.group(1)))
    if not ent:
        raise ValueError("Could not find the songs on that Spotify page")
    tracks = []
    for x in ent.get("trackList") or []:
        title = str(x.get("title") or "").strip()
        if not title:
            continue
        try:
            dur = float(x.get("duration") or 0) / 1000.0
        except (TypeError, ValueError):
            dur = 0.0
        tracks.append({"title": title[:150], "artist": re.sub(r"\s+", " ", str(x.get("subtitle") or "")).strip()[:150], "duration": round(dur)})
    return {"name": str(ent.get("name") or ent.get("title") or "Spotify playlist")[:60], "tracks": tracks}


@app.post("/api/spotify/fetch")
def spotify_fetch():
    d = request.get_json(force=True, silent=True) or {}
    m = SPOTIFY_ID.search(str(d.get("url") or ""))
    if not m:
        return jsonify(error="That is not a Spotify playlist or album link."), 400
    try:
        return jsonify(spotify_read(m.group(1), m.group(2)))
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e) if isinstance(e, ValueError) else "Could not reach Spotify (" + type(e).__name__ + ")."), 502


SP_BAD = re.compile(r"\b(live|cover|karaoke|remix|slowed|sped ?up|nightcore|8d|instrumental|reverb|tribute|mashup)\b", re.I)


def spotify_match(artist, title, dur):
    """The YouTube song that is most likely this Spotify song (or None)."""
    q = f"{artist} {title}".strip()
    try:
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            res = ydl.extract_info(f"ytsearch6:{q} audio", download=False)
    except Exception:  # noqa: BLE001
        return None
    words = lambda s: [w for w in re.findall(r"[a-z0-9Ѐ-ӿ]{3,}", (s or "").lower())]
    tw, aw = words(re.sub(r"[\(\[].*?[\)\]]", "", title)), words(artist)
    best = None
    for e in res.get("entries") or []:
        if not e:
            continue
        t = clean_track({"id": e.get("id"), "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
        if not t:
            continue
        try:
            d = float(e.get("duration") or 0)
        except (TypeError, ValueError):
            d = 0.0
        if not looks_like_song(t["title"], d, t.get("channel")):
            continue
        low = f'{t["title"]} {t["channel"]}'.lower()
        sc = 0.0
        if dur:
            gap = abs(d - dur)
            sc += 4 if gap <= 8 else 2 if gap <= 20 else -2
        if tw:
            sc += 3.0 * sum(1 for w in tw if w in low) / len(tw)
        if aw:
            sc += 2.0 * sum(1 for w in aw if w in low) / len(aw)
        if t["channel"].lower().endswith("- topic"):
            sc += 1.5
        for bad in SP_BAD.findall(low):
            if bad.lower() not in (title + " " + artist).lower():
                sc -= 3
        if best is None or sc > best[0]:
            best = (sc, t)
    return best[1] if best and best[0] >= 2.5 else None


def spotify_run(jid):
    job = spotify_jobs[jid]

    def one(i):
        x = job["tracks"][i]
        t = spotify_match(x.get("artist") or "", x.get("title") or "", x.get("duration") or 0)
        with spotify_lock:
            job["done"] += 1
            job["results"][i] = t
            if not t:
                job["missing"].append(f'{x.get("artist") or ""} - {x.get("title") or ""}'.strip(" -"))
    try:
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(one, range(len(job["tracks"]))))
        found, seen = [], set()
        for t in job["results"]:
            if t and t["id"] not in seen:
                seen.add(t["id"])
                found.append(t)
        if found:
            with data_lock:
                d = load_data()
                pid = uuid.uuid4().hex[:8]
                d["playlists"].append({"id": pid, "name": job["name"], "tracks": found})
                save_data(d)
            job["pid"] = pid
        job["found"] = len(found)
        job["state"] = "done"
    except Exception as e:  # noqa: BLE001
        job["state"] = "error"
        job["error"] = type(e).__name__


@app.post("/api/spotify/import")
def spotify_import():
    d = request.get_json(force=True, silent=True) or {}
    tracks = []
    for x in (d.get("tracks") or [])[:300]:
        if isinstance(x, dict) and str(x.get("title") or "").strip():
            try:
                dur = int(float(x.get("duration") or 0))
            except (TypeError, ValueError):
                dur = 0
            tracks.append({"title": str(x["title"])[:150], "artist": str(x.get("artist") or "")[:150], "duration": dur})
    if not tracks:
        return jsonify(error="No songs to import."), 400
    jid = uuid.uuid4().hex[:8]
    with spotify_lock:
        if any(j["state"] == "running" for j in spotify_jobs.values()):
            return jsonify(error="Another import is still running. Wait for it to finish."), 409
        spotify_jobs[jid] = {"state": "running", "name": (str(d.get("name") or "").strip()[:60] or "Spotify playlist"), "tracks": tracks, "results": [None] * len(tracks),
                             "done": 0, "total": len(tracks), "missing": [], "found": 0, "pid": ""}
        while len(spotify_jobs) > 5:
            spotify_jobs.pop(next(iter(spotify_jobs)), None)
    threading.Thread(target=spotify_run, args=(jid,), daemon=True).start()
    return jsonify(job=jid, total=len(tracks))


@app.get("/api/spotify/job/<jid>")
def spotify_job(jid):
    j = spotify_jobs.get(jid)
    if not j:
        return jsonify(error="unknown job"), 404
    return jsonify(state=j["state"], done=j["done"], total=j["total"], found=j["found"], pid=j["pid"], name=j["name"], missing=j["missing"][:30], missing_n=len(j["missing"]), error=j.get("error", ""))


# ---------- Genres: the catalog, search, a guess of the genre of a song, suggestions and genre mixes ----------
import genres as genre_db
import genreweb

SECTION_GENRE = {"pop": "Pop", "hip hop / r&b": "Hip-Hop", "rock / alternative / metal": "Rock", "indie / folk / chill": "Alternative & Indie",
                 "electronic / dance": "Electronic", "ukrainian / eastern european": "Slavic & Eastern European"}
genre_pred_cache = {}    # song id -> guess made with the YouTube tags
genre_off_cache = {}     # song id -> guess made from the title and the author only
genre_songs_cache = {}   # (genre, sub) -> (time, tracks)


def section_prior(artist):
    """A weak hint: the section of songs.txt that lists this author."""
    a = (artist or "").strip().lower()
    if not a:
        return {}
    for sec, lines in SECTIONS.items():
        g = SECTION_GENRE.get(sec)
        if g and any(x.lower().startswith(a + " - ") for x in lines):
            return {g: 2.0}
    return {}


def song_meta(vid):
    """Tags and description of a YouTube video (None when it could not be read)."""
    try:
        yt_gate()
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True, "socket_timeout": 10}) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False, process=False)
        return {"tags": info.get("tags") or [], "description": info.get("description") or ""}
    except Exception:  # noqa: BLE001
        return None


GENRE_LEARN_FILE = APP_DIR / "genre_learned.json"
genre_learned = {"artists": {}, "songs": {}}   # what you corrected (user=True) and what was recognised for sure about an author
genre_lock = threading.Lock()


def genre_learn_load():
    try:
        d = json.loads(GENRE_LEARN_FILE.read_text(encoding="utf-8"))
        genre_learned["artists"] = {str(k): v for k, v in (d.get("artists") or {}).items() if isinstance(v, dict)}
        genre_learned["songs"] = {str(k): v for k, v in (d.get("songs") or {}).items() if isinstance(v, dict)}
    except (OSError, ValueError):
        pass


def genre_learn_save():
    try:
        GENRE_LEARN_FILE.write_text(json.dumps(genre_learned, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


genre_learn_load()


def itunes_label(artist, title):
    """The genre Apple's iTunes catalog gives this song (a free lookup, it only gets the song name), or None."""
    a, ti = re.sub(r"[^a-z0-9]+", "", (artist or "").lower()), re.sub(r"[^a-z0-9]+", "", (title or "").lower())
    q = f"{artist} {title.split(' - ', 1)[-1]}".strip()[:120]
    if not q or not a:
        return None
    try:
        url = "https://itunes.apple.com/search?" + urllib.parse.urlencode({"term": q, "entity": "song", "limit": 5})
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MsCH.mp3"}), timeout=6) as r:
            js = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None
    for it in js.get("results") or []:
        an = re.sub(r"[^a-z0-9]+", "", str(it.get("artistName") or "").lower())
        tn = re.sub(r"[^a-z0-9]+", "", str(it.get("trackName") or "").lower())
        if an and (an in a or a in an) and tn and (tn in ti or ti in tn):
            return str(it.get("primaryGenreName") or "") or None
    return None


def predict_song(t, online=True, web=True):
    vid = t.get("id") or ""
    ov = genre_learned["songs"].get(vid)
    if ov and ov.get("g") in genre_db.GENRE_NAMES:
        return {"top": {"g": ov["g"], "sub": ov.get("sub") or None, "conf": 1.0, "user": True}, "alts": []}
    c = genre_pred_cache.get(vid) or (None if online else genre_off_cache.get(vid))
    if c:
        return c
    a = artist_of(t)
    ak = a.lower()
    hints = []
    lr = genre_learned["artists"].get(ak)
    if lr and lr.get("g") in genre_db.GENRE_NAMES:
        hints.append((lr["g"], lr.get("sub") or None, 14 if lr.get("user") else 6))
    names = []
    try:
        for p in load_data().get("playlists") or []:
            if any(x.get("id") == vid for x in (p.get("tracks") or [])):
                names.append(str(p.get("name") or ""))
    except Exception:  # noqa: BLE001
        pass
    tags, desc, ok, src = [], "", False, {}
    if online and VID_RE.match(vid):
        meta = song_meta(vid)
        if meta is not None:
            tags, desc, ok = meta["tags"], meta["description"], True
        src["youtube"] = meta is not None
        if web:
            info = genreweb.lookup(a, t.get("title") or "")
            labels = [(info["itunes"], 7), (info["deezer"], 5)]
            for lab, w in labels:
                m = genre_db.from_label(lab) if lab else None
                if m:
                    hints.append((m[0], m[1], w))
            for tg in info["mb"]:   # tags of the author: the best source of subgenres
                m = genre_db.from_label(tg)
                if m:
                    hints.append((m[0], m[1], 2.0))
            tags = list(info["mb"]) + list(tags)
            if info["itunes"] or info["deezer"] or info["mb"]:
                ok = True
            src.update({"itunes": info["itunes"], "deezer": info["deezer"], "musicbrainz": info["mb"][:6], "errors": info["err"], "asked": f'{info["artist"]} - {info["title"]}'})
    r = genre_db.predict(t.get("title") or "", t.get("channel") or "", tags, desc, a, section_prior(a), " , ".join(names), hints)
    if src:
        r = {**r, "src": src}
    top = r.get("top")
    sure = 0.7 if (src.get("itunes") or src.get("deezer") or src.get("musicbrainz")) else 0.9   # an answer from outside is enough to remember an author
    if online and top and top.get("conf", 0) >= sure and ak and not (lr or {}).get("user") and ak not in genre_learned["artists"]:
        with genre_lock:   # sure enough to remember it for this author's other songs
            genre_learned["artists"][ak] = {"g": top["g"], "sub": top.get("sub") or "", "user": False}
            genre_learn_save()
    cache = genre_pred_cache if ok else genre_off_cache
    if online and not ok:
        return r   # no internet right now: do not remember a weak guess as the final one
    cache[vid] = r
    if len(cache) > 3000:
        cache.pop(next(iter(cache)), None)
    return r


@app.post("/api/genre-set")
def genre_set():
    """You say what the genre of a song really is: remembered for the song and for its author."""
    d = request.get_json(force=True, silent=True) or {}
    vid, g, sub = str(d.get("id") or ""), str(d.get("g") or ""), str(d.get("sub") or "")
    if not VID_RE.match(vid) or g not in genre_db.GENRE_NAMES:
        return jsonify(error="bad genre"), 400
    if sub and genre_db.SUB_GENRE.get(sub.lower()) != g:
        sub = ""
    ak = artist_of({"title": str(d.get("title") or "")[:200], "channel": str(d.get("channel") or "")[:100]}).lower()
    with genre_lock:
        genre_learned["songs"][vid] = {"g": g, "sub": sub}
        if ak:
            genre_learned["artists"][ak] = {"g": g, "sub": sub, "user": True}
        genre_learn_save()
    genre_pred_cache.pop(vid, None)
    genre_off_cache.pop(vid, None)
    return jsonify(top={"g": g, "sub": sub or None, "conf": 1.0, "user": True}, alts=[])


@app.get("/api/genres")
def genres_catalog():
    return jsonify(genres=genre_db.catalog(), subs=genre_db.SUB_COUNT)


@app.get("/api/genre-search")
def genres_search():
    return jsonify(results=genre_db.search(request.args.get("q", "")[:60]))


@app.post("/api/genre-predict")
def genre_predict():
    d = request.get_json(force=True, silent=True) or {}
    vid = str(d.get("id") or "")
    if not VID_RE.match(vid):
        return jsonify(top=None, alts=[])
    return jsonify(predict_song({"id": vid, "title": str(d.get("title") or "")[:200], "channel": str(d.get("channel") or "")[:100]}, web=not d.get("noweb")))


@app.post("/api/genre-suggest")
def genre_suggest():
    """Genres and subgenres that fit what you like (guessed from your likes, plays and playlists), plus a few to try."""
    d = load_data()
    pool, seen = [], set()
    for src, w, lim in ((d.get("favorites") or [], 3.0, 60), ((d.get("history") or []), 1.0, 60)):
        for t in src[:lim]:
            if isinstance(t, dict) and t.get("id") and t["id"] not in seen:
                seen.add(t["id"])
                pool.append((t, w))
    for p in d.get("playlists") or []:
        for t in (p.get("tracks") or [])[:25]:
            if isinstance(t, dict) and t.get("id") and t["id"] not in seen:
                seen.add(t["id"])
                pool.append((t, 2.0))
    noisy = {"Dance & Party", "Easy Listening & Oldies", "Moods & Occasions", "Comedy & Novelty", "Kids & Family", "Instrumental & Beats"}
    gw, sw = {}, {}
    for t, w in pool[:160]:
        r = predict_song(t, online=False)
        top = r.get("top") if r else None
        # only sure guesses (a known author, your own correction, a clear tag): weak text matches made the suggestions off-topic
        if not top or top.get("conf", 0) < 0.7 or top["g"] in noisy:
            continue
        gw[top["g"]] = gw.get(top["g"], 0) + w
        if top.get("sub"):
            sw[(top["g"], top["sub"])] = sw.get((top["g"], top["sub"]), 0) + w
    genres = [{"g": g, "w": round(w, 1)} for g, w in sorted(gw.items(), key=lambda x: -x[1])[:6]]
    top_g = {x["g"] for x in genres}
    subs = [{"g": g, "sub": s, "w": round(w, 1)} for (g, s), w in sorted(sw.items(), key=lambda x: -x[1]) if g in top_g][:10]
    taken = {(x["g"], x["sub"]) for x in subs}
    explore = []   # more subgenres of the genres you like most
    for x in genres[:3]:
        pick = [s for s in dict(genre_db.GENRES).get(x["g"], []) if (x["g"], s) not in taken]
        random.shuffle(pick)
        explore += [{"g": x["g"], "sub": s} for s in pick[:4]]
    if len(genres) < 3:   # not enough is known yet: start with the big, popular genres
        have = {x["g"] for x in genres}
        genres += [{"g": g, "w": 0} for g in ("Pop", "Hip-Hop", "Rock", "Electronic", "Lo-fi & Study", "Latin", "Phonk & Drift", "Metal") if g not in have][:6 - len(genres)]
    return jsonify(genres=genres, subs=subs, explore=explore, popular=not sw)


@app.post("/api/genre-songs")
def genre_songs():
    """A mix of one genre or subgenre: a YouTube search for it, real songs only, at most two per author."""
    d = request.get_json(force=True, silent=True) or {}
    g = str(d.get("g") or "")
    sub = str(d.get("sub") or "")
    mood = g == "__mood"
    if g == "__mood":   # a mood or a "-core" (breakcore, dreamcore ...): a free search, no genre list needed
        sub = re.sub(r"[^\w &'+\-]", "", sub).strip()[:40]
        if len(sub) < 2:
            return jsonify(error="unknown mood"), 404
    else:
        if g not in genre_db.GENRE_NAMES:
            return jsonify(error="unknown genre"), 404
        if sub and genre_db.SUB_GENRE.get(sub.lower()) != g:
            sub = ""
    key = (g, sub)
    exclude = {str(x) for x in (d.get("exclude") or [])[:400]}
    try:
        page = max(0, min(int(d.get("page") or 0), 40))
    except (TypeError, ValueError):
        page = 0
    c = genre_songs_cache.get(key)
    if c and not page and not exclude and not d.get("fresh") and time.time() - c[0] < 900:
        return jsonify(tracks=drop_disliked(c[1]))
    name = sub or g
    forms = ["{n} music", "{n} songs", "best {n} songs", "{n} playlist", "top {n}", "{n} classics", "new {n} songs", "popular {n}", "{n} mix", "{n} hits"]
    q = forms[page % len(forms)].format(n=name)
    if page >= len(forms):
        q += " " + random.choice(["2020s", "2010s", "2000s", "90s", "underground", "essentials"])
    if d.get("fresh"):
        q = random.choice(forms).format(n=name)
    queries = [q] + ([f"{name} songs", f"best {name}", f"{name} playlist"] if mood else [])   # (a mood has fewer clean songs: look in more searches, accept short and long tracks)
    entries = []
    try:
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            for qq in queries:
                try:
                    entries += ydl.extract_info(f"ytsearch30:{qq}", download=False).get("entries") or []
                except Exception:  # noqa: BLE001
                    if qq == q and not mood:
                        raise
    except Exception:  # noqa: BLE001
        return jsonify(error="search failed"), 502
    song_ok = (lambda title, dur: 40 <= float(dur or 0) <= 900 and not MIX_BAD.search(title or "") and not re.search(r"explained|aesthetics?\b|documentary|tutorial|how to|edit audios|history of|what is", title or "", re.I)) if mood else looks_like_song
    cands, seen = [], set()
    for e in entries:
        if not e:
            continue
        t = clean_track({"id": e.get("id"), "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
        if t and t["id"] not in seen and t["id"] not in exclude and song_ok(t["title"], t["duration"]):
            seen.add(t["id"])
            cands.append(t)
    random.shuffle(cands)
    out, per = [], {}
    for t in cands:
        k = artist_key(t)
        if per.get(k, 0) >= (3 if mood else 2):
            continue
        per[k] = per.get(k, 0) + 1
        out.append(t)
        if len(out) >= 24:
            break
    if out and not page and not exclude:
        genre_songs_cache[key] = (time.time(), out)
    return jsonify(tracks=drop_disliked(out))


song_views = {}


def artist_candidates(name, exclude):
    """Songs that look like real songs by one author, in random order."""
    out, seen = [], set()
    for e in artist_songs(name):
        t = clean_track({"id": e.get("id"), "title": e.get("title"),
                         "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
        if t:
            song_views[t["id"]] = int(e.get("view_count") or 0)
        if t and t["id"] not in exclude and t["id"] not in seen and looks_like_song(t["title"], t["duration"], t.get("channel")):
            seen.add(t["id"])
            out.append(t)
    random.shuffle(out)
    return drop_disliked(out)


def blend_order(pools, mode):
    """Decide which author each place in the list comes from.
    mixed  = the authors take turns; only = just the first author;
    random = every place is a coin toss with weights drawn fresh each time (sometimes lopsided, sometimes even)."""
    pools = [p for p in pools if p]
    if not pools:
        return []
    if mode == "only":
        return list(pools[0])
    if mode == "mixed":
        out, i = [], 0
        while any(pools):
            p = pools[i % len(pools)]
            if p:
                out.append(p.pop(0))
            i += 1
        return out
    weights = [random.random() ** 1.5 + .15 for _ in pools]
    out = []
    while any(pools):
        live = [i for i, p in enumerate(pools) if p]
        i = random.choices(live, weights=[weights[k] for k in live])[0]
        out.append(pools[i].pop(0))
    return out


@app.post("/api/blend-mix")
@person_waits
def blend_mix():
    """Author mixes: songs of one author, or of two or three authors blended (taking turns or at random)."""
    d = request.get_json(force=True, silent=True) or {}
    names = []
    for a in (d.get("artists") or [])[:3]:
        a = str(a or "").strip()[:80]
        if a and a.lower() not in [x.lower() for x in names]:
            names.append(a)
    if not names:
        return jsonify(error="no artist"), 400
    mode = d.get("mode") if d.get("mode") in ("mixed", "only", "random") else "random"
    try:
        n = max(1, min(int(d.get("n") or 20), 40))
    except (TypeError, ValueError):
        n = 20
    exclude = {str(x) for x in (d.get("exclude") or [])[:300]}
    with ThreadPoolExecutor(3) as pool:
        pools = list(pool.map(lambda a: artist_candidates(a, exclude), names))
    order, same = [], set()
    for t in blend_order(pools, mode):  # the same song uploaded twice (lyric video, remaster...) only once
        k = song_key(t)
        if k not in same:
            same.add(k)
            order.append(t)
    return jsonify(tracks=order[:n], artists=names, mode=mode)


page_cache = {}  # author (lower) -> (time, answer)

# The experimental "everything" page of an author: his songs from every channel, found variant by variant (official audio, lyrics, live, ...)
# and handed over page by page while you scroll.
ALL_VARIANTS = ("", " official audio", " lyrics", " live", " acoustic", " feat", " remix", " full song", " music video", " 2018", " 2020", " 2022", " 2024", " new song")
ALL_JUNK = re.compile(r"\b(cover|reaction|react|tutorial|lesson|how to|karaoke|nightcore|8d audio|piano version|guitar tutorial|fan ?made|type beat)\b", re.I)


def upload_key(title, author):
    s = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", title.lower()).replace(author.lower(), " ")
    s = re.sub(r"\b(official|audio|video|lyrics?|lyric|hd|hq|4k|music|visuali[sz]er|feat|ft|explicit)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


@app.post("/api/artist-all")
def artist_all():
    d = request.get_json(force=True, silent=True) or {}
    name = str(d.get("artist") or "").strip()[:80]
    if not name:
        return jsonify(error="no artist"), 400
    try:
        page = max(0, int(d.get("page") or 0))
    except (TypeError, ValueError):
        page = 0
    if page >= len(ALL_VARIANTS):
        return jsonify(tracks=[], next=None)
    seen_ids = {str(x) for x in (d.get("exclude") or [])[:1500]}
    seen_keys = {str(x) for x in (d.get("keys") or [])[:1500]}
    key = re.sub(r"[^a-z0-9]+", "", name.lower())
    entries = []
    try:
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            res = ydl.extract_info(f"ytsearch40:{name}{ALL_VARIANTS[page]}", download=False)
        entries = [e for e in (res.get("entries") or []) if e]
    except Exception:  # noqa: BLE001
        pass
    out = []
    for e in entries:
        t = clean_track({"id": e.get("id"), "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
        if not t or t["id"] in seen_ids or not looks_like_song(t["title"], t["duration"], t.get("channel")) or ALL_JUNK.search(t["title"]):
            continue
        if not names_author(name, t["title"], t["channel"]):   # it must be his
            continue
        k = upload_key(t["title"], name)
        if len(k) < 2 or k in seen_keys:   # the same song uploaded again (another channel, lyric video...): once is enough
            continue
        seen_keys.add(k); seen_ids.add(t["id"])
        t["k"] = k
        out.append(t)
    return jsonify(tracks=drop_disliked(out)[:40], next=page + 1 if page + 1 < len(ALL_VARIANTS) else None)


@app.post("/api/artist-page")
def artist_page():
    """Everything for an author's page in one go: their songs, a picture, and authors that sound similar."""
    d = request.get_json(force=True, silent=True) or {}
    name = str(d.get("artist") or "").strip()[:80]
    if not name:
        return jsonify(error="no artist"), 400
    key = name.lower()
    part = d.get("part")   # "songs" = just the songs (fast, the page opens with them); "related" = similar authors (slower, arrives after); none = both
    c = page_cache.get(key) or {}
    fresh = bool(d.get("fresh"))
    def build():
        tracks = artist_candidates(name, set())
        tracks.sort(key=lambda t: (songid.key(name) not in songid.key(t["channel"]), -song_views.get(t["id"], 0)))   # their own channel first, the most played on top
        once = {}
        for t in tracks:   # (one row a song: the best upload; no covers and karaoke by others)
            if not songid.versions(t["title"]) & {"cover", "instr"}:
                once.setdefault(song_key(t), t)
        tracks = (list(once.values()) or tracks)[:30]
        return {"artist": name, "thumb": tracks[0]["thumb"] if tracks else "", "tracks": tracks}
    if fresh:
        _cat.pop("songs|" + key, None)
    songs = dict(cached("songs|" + key, 6 * 3600, no_queue(build) if part == "songs" else build, keep=lambda v: bool(v.get("tracks"))))
    songs["tracks"] = drop_disliked(songs["tracks"])
    if key not in page_cache:
        page_cache[key] = c
        if len(page_cache) > 40:
            page_cache.pop(next(iter(page_cache)), None)
    if part == "songs":
        return jsonify(songs)
    if "related" not in c:
        related, seen = [], {key}
        for first in songs["tracks"][:3]:   # the radio list of the first song; if it is full of the same author, the next songs' lists are tried
            for e in mix_candidates(first["id"], first.get("channel") or "")[:50]:
                t = clean_track({"id": e.get("id"), "title": e.get("title"),
                                 "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
                a = artist_of(t) if t and looks_like_song(t["title"], t["duration"], t.get("channel")) else ""
                if a and a.lower() not in seen and key not in a.lower() and a.lower() not in key and len(a) < 40:
                    seen.add(a.lower())
                    related.append({"name": a, "thumb": t["thumb"]})
                if len(related) >= 8:
                    break
            if len(related) >= 5:
                break
        c["related"] = related
    if part == "related":
        return jsonify(related=c["related"])
    if part == "albums":
        if "albums" not in c:
            c["albums"] = cached("albs|" + key, 86400, lambda: artist_albums(name))
        return jsonify(albums=c["albums"])
    return jsonify({**songs, "related": c["related"], "albums": c.get("albums", [])})


ALB_JUNK = re.compile(r"\b(all (his |her |their )?(songs|music|albums)|best of|greatest hits|compilation|mixtape|megamix|playlist|official videos?|music videos?|top \d+|hits|discography|karaoke|reaction|tutorial|nightcore|8d|slowed|sped up|concert|tour|every song|ultimate|in order|fan ?made|unofficial|samples?|being played|lyrics|mix|best|bunch|fav(ou?rites?)?|only|related|loudest|albums|sad songs|sleep|presenting|of the \d0s|all .{0,40}(songs|albums|tracks|music))\b", re.I)
ALB_PROOF = re.compile(r"\b(album|ep|lp|disc \d|deluxe|act \d|vol(ume)?\.? ?\d)\b", re.I)   # words that say "this is one album"
def names_author(name, title, channel):
    """The author's name is a whole word of the title (so "A COLD PLAY" is not Coldplay), or the channel is theirs (ImagineDragonsVEVO)."""
    n = name.lower().strip()
    if re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", title.lower()):
        return True
    return re.sub(r"[^a-z0-9]+", "", n) in re.sub(r"[^a-z0-9]+", "", channel.lower())


ALB_FILLER = re.compile(r"\b(full|album|official|hd|hq|4k|cd|deluxe|expanded|edition|remaster(ed)?|version|ep|the|audio|new|stream|complete|vinyl|lp|\d{4})\b", re.I)


def album_key(title, author):
    """What an album is called, with the author, brackets and filler words taken away: the same album uploaded twice has the same key."""
    s = re.sub(r"[\(\[\{].*?[\)\]\}]", " ", title.lower())
    s = s.replace(author.lower(), " ")
    s = ALB_FILLER.sub(" ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def artist_albums(name):
    """The albums of one author: a YouTube search for album playlists. Only the ones that name the author, without compilations and
    "all songs" lists, and each album once (the version from the author's own channel is preferred)."""
    key = re.sub(r"[^a-z0-9]+", "", name.lower())
    best = {}
    try:
        url = "https://www.youtube.com/results?search_query=" + quote_plus(name + " album") + "&sp=EgIQAw%253D%253D"
        with yt_dlp.YoutubeDL({**FLAT, "playlistend": 40}) as ydl:
            res = ydl.extract_info(url, download=False)
        for e in (res.get("entries") or []):
            if not e:
                continue
            thumbs = e.get("thumbnails") or []
            a = clean_album({"id": e.get("id"), "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"),
                             "thumb": thumbs[-1].get("url") if thumbs else ""})
            if not a or ALB_JUNK.search(a["title"]):
                continue
            if not names_author(name, a["title"], a["channel"]):   # it must say who made it
                continue
            k = album_key(a["title"], name)
            if len(k) < 3:   # nothing left but the author's name: a list of everything
                continue
            own = key in re.sub(r"[^a-z0-9]+", "", a["channel"].lower()) or a["channel"].lower().endswith("- topic")
            if not own and not ALB_PROOF.search(a["title"]):   # somebody else's upload that does not even say "album": a list of songs
                continue
            score = (2 if own else 0) + (1 if re.search(r"\bfull album\b|\balbum\b", a["title"], re.I) else 0)
            same = next((x for x in best if x == k or (len(k) > 5 and (k in x or x in k))), None)   # "parachutes" and "parachutescd"
            if same is None:
                best[k] = (score, a)
            elif score > best[same][0]:
                best[same] = (score, a)
    except Exception:  # noqa: BLE001
        pass
    return [a for _, a in sorted(best.values(), key=lambda v: -v[0])][:12]

# ---------- Lyrics (experimental): the video's own captions, shown in time with the song ----------
# ---------- lyrics: only what is sung ----------
LY_ONLY_NOTE = re.compile(r"^[\s♪♫♬♩*~·•\-–—_.…>]*([\[\(\{（【][^\]\)\}）】]*[\]\)\}）】][\s♪♫♬♩*~·•\-–—_.…>]*)*$")
LY_BRACKET = re.compile(r"[\[\{【][^\]\}】]{0,60}[\]\}】]|\*[^*]{1,40}\*")
LY_SOUND = r"music|applause|cheer\w*|laugh\w*|instrumental|intro|outro|verse( \d)?|chorus|pre-?chorus|bridge|hook|refrain|solo|interlude|silence|noise|sound\w*|sigh\w*|scream\w*|cough\w*|crowd|clapping|beat drops?|музика|музыка|аплодисменты|оплески|смех|сміх|инструментал|інструментал|припев|приспів|куплет( \d)?"
LY_PAREN = re.compile(r"[\(（]\s*(?:" + LY_SOUND + r")\b[^\)）]{0,30}[\)）]", re.I)
LY_ALONE = re.compile(r"^\W*(?:" + LY_SOUND + r")\W*$", re.I)
LY_JUNK = re.compile(r"https?://|www\.|\.com\b|\bsubscribe\b|thanks? (you )?for watching|like and (share|comment)|follow (me|us) on|\b(subtitles?|captions?|lyrics|transcri\w+|synced|translat\w+) (by|provided)\b|^\s*(translator|editor|subtitles?|субтитры|субтитри|перевод|переклад|редактор|корректор)\s*[:：]|amara\.org|rentanadviser|\bQQ音乐|酷狗|网易云|未经.*许可|纯音乐", re.I)
LY_LABEL = re.compile(r"^\s*(?:>>+\s*)?(?:(?:verse|chorus|singer|speaker|male|female|both|rap|v)\s*\d*|[A-Z][A-Z .'&]{1,24})\s*[:：]\s*")
LY_GAP = "• • •"


def clean_lyric(text):
    """One line of words with everything that is not sung taken out ('' when nothing is left)."""
    s = str(text or "").replace("\u200b", "")
    s = re.sub(r"<\d+:\d+(?:\.\d+)?>", "", s)
    if LY_JUNK.search(s) or LRC_CREDIT.match(s):
        return ""
    s = LY_PAREN.sub(" ", LY_BRACKET.sub(" ", s))
    s = LY_LABEL.sub("", s)
    s = re.sub(r"^\s*(>>+|-\s)", "", s)
    s = re.sub(r"[♪♫♬♩]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" |~")
    if not s or LY_ONLY_NOTE.match(s) or LY_ALONE.match(s) or not re.search(r"\w", s):
        return ""
    return s[:240]


def sung_only(lines, timed=True):
    """The whole text cleaned; a long stretch without singing becomes a '• • •' pause."""
    out = []
    for ln in lines:
        x = clean_lyric(ln.get("x"))
        if x:
            out.append({"t": ln["t"], "x": x, **({"w": ln["w"]} if ln.get("w") and len(ln["w"]) == len(x.split()) else {})})
        elif timed and out and out[-1]["x"] != LY_GAP:
            out.append({"t": ln["t"], "x": LY_GAP, "gap": True})
    keep = []
    for i, ln in enumerate(out):   # a pause is shown only when it is long enough to notice
        if ln.get("gap") and (i + 1 >= len(out) or out[i + 1]["t"] - ln["t"] < 6):
            continue
        keep.append(ln)
    if timed and keep and keep[0]["t"] > 9:
        keep.insert(0, {"t": 0.0, "x": LY_GAP, "gap": True})
    return keep


def lrc_words(text, scale=1.0):
    """The time of every word, when an enhanced .lrc line carries them (<mm:ss.xx>word)."""
    bits = re.split(r"<(\d+):(\d+(?:\.\d+)?)>", text or "")
    out = [[round((int(bits[i]) * 60 + float(bits[i + 1])) * scale, 2), bits[i + 2].strip()] for i in range(1, len(bits) - 2, 3) if bits[i + 2].strip()]
    return out if len(out) > 1 else None


def parse_json3(raw):
    lines, last, timed = [], "", {}
    for ev in (raw.get("events") or []):
        segs = ev.get("segs")
        if not segs or ev.get("tStartMs") is None:
            continue
        text = re.sub(r"\s+", " ", "".join(s.get("utf8", "") for s in segs).replace("\n", " ")).strip()
        if not text or re.fullmatch(r"[\[\(\{♪♫\s]*(music|musik|музыка|музика|applause|laughter|instrumental)?[\]\)\}♪♫\s]*", text, re.I):
            continue
        text = re.sub(r"\s*[♪♫]+\s*", " ", text).strip()   # the music notes some uploaders put around every line
        if text.isupper() and len(text) > 3:   # CAPITAL LETTERS only: make it readable
            text = re.sub(r"\bi\b", "I", re.sub(r"\bi(?=\x27)", "I", text.lower()))
            text = text[:1].upper() + text[1:]
        if not text or text == last:
            continue
        last = text
        lines.append({"t": round(ev["tStartMs"] / 1000, 2), "x": text})
        parts = [(sg.get("tOffsetMs"), str(sg.get("utf8", "")).strip()) for sg in segs if str(sg.get("utf8", "")).strip()]
        if len(parts) > 1 and sum(1 for o, _ in parts if o) >= len(parts) - 1:   # automatic captions: YouTube heard every word by itself
            timed[(lines[-1]["t"], _norm_name(text))] = [[round((ev["tStartMs"] + (o or 0)) / 1000, 2), w] for o, w in parts]
    # automatic captions repeat the same words in rolling windows: drop a line that only extends the previous one
    out = []
    for ln in lines:
        if out and ln["x"].startswith(out[-1]["x"]) and ln["t"] - out[-1]["t"] < 4:
            out[-1] = ln
        elif out and out[-1]["x"].startswith(ln["x"]):
            continue
        else:
            out.append(ln)
    done = sung_only(out)
    for ln in done:
        w = timed.get((ln["t"], _norm_name(ln["x"])))
        if w and len(w) == len(ln["x"].split()):
            ln["w"] = [[t, x] for (t, _), x in zip(w, ln["x"].split())]
    return done


def clean_song_title(title, artist):
    """'Mitski - Washing Machine Heart (Official Video) [HD]' -> ('Mitski', 'Washing Machine Heart')"""
    title = tidy_title(title)
    t = re.sub(r"[\(\[][^\)\]]*(official|video|audio|lyrics?|hd|hq|4k|visuali[sz]er|remaster\w*|live|mv|m/v)[^\)\]]*[\)\]]", " ", title, flags=re.I)
    t = re.sub(r"\b(official|music video|lyric video|lyrics|audio|video|visuali[sz]er|hd|hq|4k)\b", " ", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip(" -|~")
    a = artist or ""
    if " - " in t:
        left, right = t.split(" - ", 1)
        a, t = (left.strip() or a), right.strip()
    t = re.sub(r"\s*(ft\.?|feat\.?|featuring)\s.*$", "", t, flags=re.I).strip()
    return a, t


INSTR_RE = re.compile(r"\b(o\.?s\.?t\.?|soundtracks?|original score|game music|video game music|instrumental|bgm|no vocals|sound team|game audio|film score|movie score)\b", re.I)


def is_instrumental(vid, title, artist):
    """Game music, soundtracks and instrumentals have no words: an auto-matched text for them would be nonsense."""
    if INSTR_RE.search((title or "") + " " + (artist or "")):
        return True
    try:
        si = _sinfo.get(vid)
        si = si[0] if si else song_info(vid)
        return bool(INSTR_RE.search(" ".join([si.get("channel", ""), " ".join(si.get("tags") or []), (si.get("desc") or "")[:300]])))
    except Exception:  # noqa: BLE001
        return False


LY_VERSION = re.compile(r"\b(remix|live|acoustic|unplugged|demo|instrumental|karaoke|extended|club mix|sped up|slowed|a cappella|acapella)\b", re.I)


def _lrclib_try(title, artist, dur, mode=0):
    """One search in LRCLIB (a free public lyrics database): synced if it has them, otherwise plain words spread over the song. mode 0 = title + artist, 1 = both as free words, 2 = the title only."""
    a, t = clean_song_title(title, artist)
    if not t:
        return None
    try:
        qs = {"track_name": t, "artist_name": a} if (a and mode == 0) else {"q": ((a + " " + t) if (a and mode == 1) else t)}
        url = "https://lrclib.net/api/search?" + urllib.parse.urlencode(qs)
        req = urllib.request.Request(url, headers={"User-Agent": "MsCH.mp3 personal player"})
        with urllib.request.urlopen(req, timeout=8) as r:
            res = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(res, list):
        return None
    an, tn = _norm_name(a), _norm_name(re.sub(r"[\(\[].*?[\)\]]", " ", t))
    if mode == 1 and " - " in title and an and tn:   # (free words find "Song - Author" titles too: the library knows which side is the author)
        for it in res[:20]:
            i1, i2 = _norm_name(re.sub(r"[\(\[].*?[\)\]]", " ", str(it.get("trackName") or ""))), _norm_name(it.get("artistName"))
            if i1 == an and len(i2) > 2 and (i2 in tn or tn in i2) and it.get("syncedLyrics"):
                an, tn = tn, an
                break
    sped = bool(re.search(r"\b(sped ?up|speed ?up|slowed|nightcore|reverb)\b", title, re.I))
    best, bs, quiet = None, -99.0, False
    for it in res[:20]:
        if it.get("instrumental"):   # (the library knows this very song has no words: nothing else is guessed for it)
            if an and tn and _norm_name(it.get("artistName")) == an and _norm_name(it.get("trackName") or it.get("name")) == tn and (not dur or abs(float(it.get("duration") or 0) - dur) <= 4):
                quiet = True
            continue
        s = 0.0
        if it.get("syncedLyrics"):
            s += 3
        elif it.get("plainLyrics"):
            s += 1
        else:
            continue
        itn = _norm_name(re.sub(r"[\(\[].*?[\)\]]", " ", str(it.get("trackName") or it.get("name") or "")))
        if tn and itn and not (itn == tn or (min(len(itn), len(tn)) >= 4 and (itn in tn or tn in itn))):
            continue   # (another song: its words would be nonsense here)
        if itn == tn:
            s += 2
        ia = _norm_name(it.get("artistName"))
        if an and ia and (an in ia or ia in an or any(len(p) > 2 and p in ia for p in map(_norm_name, re.split(r"\s*(?:,|&|\s[x\u0445]\s)\s*", a)))):
            s += 4
        elif an:
            continue   # (the artist is known and it is not this one: another song with the same name)
        raw_name = str(it.get("trackName") or it.get("name") or "") + " " + str(it.get("albumName") or "")
        if LY_VERSION.search(raw_name) and not LY_VERSION.search(title):
            continue   # (a remix, live or acoustic take: other words, other timing)
        idur = float(it.get("duration") or 0)
        if dur and idur and not sped:
            off = abs(idur - dur)
            if off > 25:
                continue   # (another version of the song: a radio edit against the album take, an extended mix... its times are useless here)
            s += 4 - off / 1.5 if off <= 6 else -1
        if s > bs:
            best, bs = it, s
    if not best or bs < 4:
        return {"kind": "none", "lines": [], "instrumental": True} if quiet else None
    if best.get("syncedLyrics"):
        stamped = []
        stretch = dur / float(best["duration"]) if sped and dur and best.get("duration") else 1.0   # a sped up or slowed copy: the times stretch with it
        if not .6 <= stretch <= 1.7:
            stretch = 1.0
        for ln in best["syncedLyrics"].splitlines():
            m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)", ln)
            if m:
                w = lrc_words(m.group(3), stretch)
                stamped.append({"t": round((int(m.group(1)) * 60 + float(m.group(2))) * stretch, 2), "x": re.sub(r"<\d+:\d+(?:\.\d+)?>", "", m.group(3)).strip(), **({"w": w} if w else {})})
        lines = sung_only(stamped)
        if len([l for l in lines if not l.get("gap")]) >= 4:
            return {"kind": "synced", "lines": lines[:500], "ldur": float(best.get("duration") or 0)}
    if dur and best.get("duration") and not sped and abs(float(best["duration"]) - dur) > 20:
        return None   # untimed words of a song of another length: a different version, or another song
    words = [w for w in (clean_lyric(l) for l in (best.get("plainLyrics") or "").splitlines()) if w]
    if len(words) >= 4:
        total = float(best.get("duration") or dur or 200)
        start, span = total * .06, total * .86   # (a guess: the singing fills most of the song)
        return {"kind": "plain", "lines": [{"t": round(start + span * i / len(words), 2), "x": w} for i, w in enumerate(words[:500])]}
    return None


def lrclib_lyrics(title, artist, dur, first=None):
    """LRCLIB, asked two ways at the same time (exact fields, free words), then by the title alone; a timed copy wins over a plain one, the closest length wins between two.
    first: called with a good timed copy the moment there is one."""
    from concurrent.futures import as_completed
    got = []
    for f in as_completed([LY_POOL.submit(_lrclib_try, title, artist, dur, m) for m in (0, 1)]):
        r = f.result()
        if r:
            got.append(r)
            if r["kind"] == "synced" and first and (not dur or not r.get("ldur") or abs(r["ldur"] - dur) <= 3):
                first(r)
    if not got:
        r = _lrclib_try(title, artist, dur, 2)
        got = [r] if r else []
    rank = {"synced": 0, "plain": 1, "none": 2}
    return min(got, key=lambda r: (rank[r["kind"]], abs((r.get("ldur") or dur or 0) - (dur or 0)))) if got else None


def ovh_lyrics(title, artist, dur):
    """Last resort: plain words from lyrics.ovh (no timing; the page spreads them over the song)."""
    a, t = clean_song_title(title, artist)
    if not a or not t:
        return None
    try:
        req = urllib.request.Request("https://api.lyrics.ovh/v1/%s/%s" % (urllib.parse.quote(a, safe=""), urllib.parse.quote(t, safe="")), headers={"User-Agent": "MsCH.mp3 personal player"})
        with urllib.request.urlopen(req, timeout=8) as r:
            txt = (json.loads(r.read().decode("utf-8", "replace")).get("lyrics") or "")
    except Exception:  # noqa: BLE001
        return None
    words = [w for w in (clean_lyric(l) for l in txt.splitlines()) if w]
    if len(words) < 4:
        return None
    total = float(dur or 200)
    start, span = total * .06, total * .86
    return {"kind": "plain", "lines": [{"t": round(start + span * i / len(words), 2), "x": w} for i, w in enumerate(words[:500])], "src": "lyrics.ovh"}


# ---- more lyrics libraries: NetEase and Kugou (both free, no account), tried when LRCLIB has no timed words ----
LRC_CREDIT = re.compile(r"^\s*(作词|作曲|编曲|制作人?|混音|词|曲|合声|和声|合唱|吉他|贝斯|鼓|键盘|弦乐|录音|母带|监制|出品|发行|企划|OP|SP|ISRC|lyrics?( by)?|music( by)?|composer|composed( by)?|written( by)?|arranged( by)?|producer|produced( by)?|mixed( by)?|mix|mixing|mastering|recorded( by)?|vocals?|guitar|bass|drums|keyboards?|strings|backing vocals?|publisher|label|by)\s*[:：]", re.I)


def parse_lrc(text, artist="", title=""):
    """[mm:ss.xx]words -> [{t, x}], without the credit lines some databases put in front."""
    out = []
    for ln in (text or "").splitlines():
        stamps = re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", ln)
        words = re.sub(r"\[[^\]]*\]", "", ln).strip()
        if not stamps or not words or LRC_CREDIT.match(words):
            continue
        t0 = int(stamps[0][0]) * 60 + float(stamps[0][1])
        if re.search(r"[:：]\s*$", words) and len(words) <= 40:   # a singer label ("Dan Reynolds:")
            continue
        if t0 < 30 and re.search(r"[:：]", words) and len(words) <= 50:   # the credits at the start ("录音助理：…")
            continue
        w = lrc_words(words)
        words = re.sub(r"<\d+:\d+(?:\.\d+)?>", "", words).strip()   # word-by-word stamps of enhanced lrc
        for m, s in stamps:
            out.append({"t": round(int(m) * 60 + float(s), 2), "x": words, **({"w": w} if w and len(stamps) == 1 else {})})
    out.sort(key=lambda z: z["t"])
    out = sung_only(out)
    if out and out[0].get("gap"):
        out = out[1:]
    if out and out[0]["t"] < 2 and (" - " in out[0]["x"]) and (not artist or re.sub(r"[^a-z0-9]", "", artist.lower())[:6] in re.sub(r"[^a-z0-9]", "", out[0]["x"].lower())):
        out = out[1:]   # a "Artist - Title" banner line
    if out and out[0]["t"] < 15 and " - " in out[0]["x"] and len(_norm_name(title)) > 3 and _norm_name(title) in _norm_name(out[0]["x"]):
        out = out[1:]
    return out


def _fetch(url, data=None, headers=None, timeout=8):
    h = {"User-Agent": "Mozilla/5.0"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _norm_name(s):
    return re.sub(r"[^\w]+", "", (s or "").lower(), flags=re.U)


def parse_yrc(text):
    """NetEase word-by-word lyrics (plain text, not protected): [start,len](wordStart,wordLen,0)word... in ms -> [{t, x, w, e}]."""
    out = []
    for ln in (text or "").splitlines():
        m = re.match(r"\[(\d+),(\d+)\](.*)", ln)
        if not m:
            continue
        parts = re.findall(r"\((\d+),(\d+),\d+\)([^(]*)", m.group(3))
        words = [[round(int(s) / 1000, 2), w.strip()] for s, _, w in parts if w.strip()]
        x = re.sub(r"\s+", " ", "".join(w for _, _, w in parts)).strip()
        if not words or not x or LRC_CREDIT.match(x) or (re.search(r"[:：]", x[:14]) and int(m.group(1)) < 40000):
            continue
        out.append({"t": round(int(m.group(1)) / 1000, 2), "x": x, "w": words if len(words) > 1 else None, "e": round((int(m.group(1)) + int(m.group(2))) / 1000, 2)})
    for l in out:
        if not l["w"]:
            l.pop("w")
    out.sort(key=lambda z: z["t"])
    out = sung_only(out)
    if out and out[0].get("gap"):
        out = out[1:]
    return out


def _same_title(tn, sn):
    if not tn or not sn:
        return False
    if tn == sn or (min(len(tn), len(sn)) >= 4 and (tn in sn or sn in tn)):
        return True
    return difflib.SequenceMatcher(None, tn, sn).ratio() > .8


def _lib_fit(a, t, dur, title, name, singer, d):
    """How well a song of a lyrics library fits the asked one: None = another song or another version. The author has to be the same;
    where it is written in another way (another alphabet), only an exact title of the very same length will do."""
    an, tn = _norm_name(a), _norm_name(re.sub(r"[\(\[].*?[\)\]]", " ", t))
    sn, sa = _norm_name(re.sub(r"[\(\[\uff08].*?[\)\]\uff09]", " ", name or "")), _norm_name(singer)
    if not _same_title(tn, sn) or (LY_VERSION.search(name or "") and not LY_VERSION.search(title)):
        return None
    off = abs(d - dur) if dur and d else None
    names = [x for x in (_norm_name(p) for p in re.split(r"\s*(?:,|&|\bx\b|\bfeat\.?|\bft\.?|\band\b)\s*", a or "", flags=re.I)) if len(x) >= 2]
    who = bool(an and sa and (an in sa or sa in an or any(x in sa for x in names)))
    if not who and not (tn == sn and len(tn) >= 5 and off is not None and off <= 2 and (not an or an.isascii() != sa.isascii())):
        return None
    if off is not None and off > 12:
        return None
    return (3 if who else 0) + (2 if tn == sn else 0) + (3 - off / 2 if off is not None else 0)


def netease_lyrics(title, artist, dur, words_only=False):
    """words_only: only an answer with real word-by-word times (NetEase "yrc"); None otherwise."""
    a, t = clean_song_title(title, artist)
    if not t:
        return None
    try:
        def find(q):
            try:
                res = json.loads(_fetch("https://music.163.com/api/search/get", urllib.parse.urlencode({"s": q, "type": 1, "offset": 0, "limit": 10}).encode(),
                                        {"Referer": "https://music.163.com/", "Content-Type": "application/x-www-form-urlencoded"}, timeout=6))
                return (res.get("result") or {}).get("songs") or []
            except Exception:  # noqa: BLE001
                return []
        def words_of(x):
            try:
                return json.loads(_fetch("https://music.163.com/api/song/lyric/v1?id=%d&lv=0&kv=0&tv=0&rv=0&yv=0&ytv=0&yrv=0" % x["id"], headers={"Referer": "https://music.163.com/"}, timeout=6))
            except Exception:  # noqa: BLE001
                return {}
        by = {}
        for songs in LY_POOL.map(find, list(dict.fromkeys([(a + " " + t).strip(), t]))):   # artist + title and the title alone, both at once
            for x in songs:
                fit = _lib_fit(a, t, dur, title, x.get("name"), " ".join(str(p.get("name") or "") for p in (x.get("artists") or [])), (x.get("duration") or 0) / 1000.0)
                if fit is not None and x.get("id"):
                    by[x["id"]] = (fit, x)
        fits = [x for _, x in sorted(by.values(), key=lambda p: -p[0])[:3]]   # the same song is often there in several uploads: one of them may have word times
        plain = None
        for x, lr in zip(fits, LY_POOL.map(words_of, fits)):
            ld = (x.get("duration") or 0) / 1000.0
            yl = parse_yrc((lr.get("yrc") or {}).get("lyric", ""))
            if len(yl) >= 6 and sum(1 for l in yl if l.get("w")) >= .7 * len(yl):
                return {"kind": "synced", "lines": yl[:500], "src": "NetEase (words)", "words": True, "ldur": ld}
            if not plain and not words_only:
                lines = parse_lrc((lr.get("lrc") or {}).get("lyric", ""), a, t)
                if len(lines) >= 6:
                    plain = {"kind": "synced", "lines": lines[:500], "src": "NetEase", "ldur": ld}
        return plain
    except Exception:  # noqa: BLE001
        return None


def kugou_lyrics(title, artist, dur):
    a, t = clean_song_title(title, artist)
    if not t:
        return None
    try:
        q = (a + " " + t).strip()
        res = json.loads(_fetch("https://mobileservice.kugou.com/api/v3/search/song?format=json&page=1&pagesize=8&keyword=" + urllib.parse.quote(q)))
        info = ((res.get("data") or {}).get("info")) or []
        best, bs = None, -99
        for s in info:
            sc = _lib_fit(a, t, dur, title, s.get("songname"), s.get("singername"), float(s.get("duration") or 0))
            if sc is not None and sc > bs:
                best, bs = s, sc
        if not best:
            return None
        c = json.loads(_fetch("https://lyrics.kugou.com/search?ver=1&man=yes&client=pc&keyword=%s&duration=%d&hash=%s" % (urllib.parse.quote(q), int(float(best.get("duration") or 0) * 1000), best["hash"])))
        cand = (c.get("candidates") or [None])[0]
        if not cand:
            return None
        d = json.loads(_fetch("https://lyrics.kugou.com/download?ver=1&client=pc&id=%s&accesskey=%s&fmt=lrc&charset=utf8" % (cand["id"], cand["accesskey"])))
        raw = base64.b64decode(d.get("content") or "").decode("utf-8", "replace").lstrip("\ufeff")
        lines = parse_lrc(raw, a, t)
        if len(lines) >= 6:
            return {"kind": "synced", "lines": lines[:500], "src": "Kugou", "ldur": float(best.get("duration") or 0)}
    except Exception:  # noqa: BLE001
        return None
    return None


LY_POOL = ThreadPoolExecutor(max_workers=16)   # (only short questions to the libraries; the jobs that wait for them have their own threads)


def _words(s):
    return set(w for w in re.findall(r"\w+", (s or "").lower(), flags=re.U) if len(w) > 1)


def caption_words(lines, caps):
    """Automatic captions hear every word by itself: lines of the database that match them borrow those moments."""
    import difflib
    flat = [(float(t), _norm_name(x)) for c in caps for t, x in (c.get("w") or [])]
    flat = [f for f in flat if f[1]]
    if len(flat) < 20:
        return lines
    for i, ln in enumerate(lines):
        words = ln["x"].split()
        if ln.get("gap") or ln.get("w") or len(words) < 2:
            continue
        end = lines[i + 1]["t"] if i + 1 < len(lines) else ln["t"] + 8
        near = [f for f in flat if ln["t"] - 1.0 <= f[0] < end + .6]
        if not near:
            continue
        got = {}
        for m in difflib.SequenceMatcher(None, [_norm_name(w) for w in words], [f[1] for f in near], autojunk=False).get_matching_blocks():
            for k in range(m.size):
                got[m.a + k] = near[m.b + k][0]
        if len(got) < max(2, .6 * len(words)):
            continue
        keys = sorted(got)
        times = []
        for j in range(len(words)):
            if j in got:
                t = got[j]
            else:
                lo = max((k for k in keys if k < j), default=None)
                hi = min((k for k in keys if k > j), default=None)
                if lo is None:
                    t = got[hi] - .3 * (hi - j)
                elif hi is None:
                    t = got[lo] + .3 * (j - lo)
                else:
                    t = got[lo] + (got[hi] - got[lo]) * (j - lo) / (hi - lo)
            times.append(round(max(t, (times[-1] + .07) if times else 0.0), 2))
        ln["w"] = [[t, w] for t, w in zip(times, words)]
    return lines


caps_seen = {}


def video_caps(vid):
    """The timed lines of the video's own captions, for fitting (the automatic ones first: they are made from the sound itself). [] = none."""
    if vid in caps_seen:
        return caps_seen[vid]
    caps = []
    try:
        if vid not in caption_cache:
            resolve_stream(vid)
        src = caption_cache.get(vid) or {}
        for kind in ("auto", "manual"):
            if src.get(kind):
                caps = parse_json3(json.loads(_fetch(src[kind]["url"], timeout=8)))
                if len(caps) >= 4:
                    break
    except Exception:  # noqa: BLE001
        return caps   # (a passing failure is not remembered)
    caps_seen[vid] = caps
    while len(caps_seen) > 60:
        caps_seen.pop(next(iter(caps_seen)), None)
    return caps


def align_lines(lines, vid):
    """Some videos are not the same version as the database (a longer intro, a cut). The video's own captions have the real timing:
    match the database lines to caption lines by their words, and move all the lines by the typical difference."""
    try:
        caps = video_caps(vid)
        if len(caps) < 4:
            return lines, 0.0
        cw = [(c["t"], _words(c["x"])) for c in caps]
        diffs = []
        for ln in lines:
            w = _words(ln["x"])
            if len(w) < 2:
                continue
            best, bj = None, 0.0
            for ct, cws in cw:
                if abs(ct - ln["t"]) > 45 or not cws:
                    continue
                j = len(w & cws) / float(len(w | cws))
                if j > bj:
                    best, bj = ct, j
            if best is not None and bj >= 0.5:
                diffs.append(best - ln["t"])
        if len(diffs) < 4:
            return [dict(l) for l in lines], 0.0
        diffs.sort()
        med = diffs[len(diffs) // 2]
        mad = sorted(abs(x - med) for x in diffs)[len(diffs) // 2]
        if abs(med) > 60 or mad > 1.3:
            return lines, 0.0
        med = 0.0 if abs(med) < 0.45 else round(med, 1)
        moved = [{**l, "t": round(max(0.0, l["t"] + med), 2), **({"w": [[round(max(0.0, t + med), 2), x] for t, x in l["w"]]} if l.get("w") else {})} for l in lines]
        return caption_words(moved, caps), med
    except Exception:  # noqa: BLE001
        return lines, 0.0

@app.get("/api/lyrics-search")
def lyrics_search():
    """Lyrics for a song that has no video (a saved song): found by its title and author in the lyrics libraries."""
    title, artist = request.args.get("title", "")[:200], request.args.get("artist", "")[:100]
    try:
        dur = float(request.args.get("dur", "0"))
    except ValueError:
        dur = 0
    if not title:
        return jsonify({"kind": "none", "lines": []})
    key = "s|" + title.lower() + "|" + artist.lower()
    if key in lyrics_cache:
        return jsonify(lyrics_cache[key])
    if INSTR_RE.search(title + " " + artist):
        return jsonify({"kind": "none", "lines": [], "instrumental": True})
    f_ext = LY_POOL.submit(netease_lyrics, title, artist, dur)
    lr = lrclib_lyrics(title, artist, dur)
    if lr and lr["kind"] == "none":
        return jsonify(lr)
    if lr and lr["kind"] == "synced":
        lr["src"] = "LRCLIB"
    else:
        try:
            ext = f_ext.result(timeout=14)
        except Exception:  # noqa: BLE001
            ext = None
        ext = ext or kugou_lyrics(title, artist, dur)
        if ext and (not lr or ly_agree(lr["lines"], ext["lines"])[0] >= .5):
            lr = ext
    if not lr:
        lr = ovh_lyrics(title, artist, dur)
    out = lr or {"kind": "none", "lines": []}
    lyrics_cache[key] = out
    return jsonify(out)

LYMINE_FILE = APP_DIR / "lymine.json"   # the owner's own text for a song: {song: {"text", "title", "at"}}
_lymine_lock = threading.Lock()


def ly_mine_all():
    try:
        d = json.loads(LYMINE_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ly_mine_get(vid):
    return ly_mine_all().get(vid)


def ly_mine_lines(text, total):
    """Pasted words as lines without times (spread over the song); the voice timing then finds where they are sung."""
    out = []
    for x in str(text).replace("\r", "").split("\n"):
        x = re.sub(r"\s+", " ", x).strip()
        if not x or re.fullmatch(r"[\[(][^\])]{1,80}[\])]:?", x) or re.fullmatch(r"\d*\s*Embed|\d+ Contributors?.*|You might also like|See .{1,60} Live|Translations", x, re.I):
            continue
        out.append(x[:240])
    n = max(1, len(out))
    return {"kind": "manual" if len(out) > 3 else "none", "src": "your text", "mine": True, "lines": [{"t": round(total * (.05 + .88 * i / n), 2), "x": x} for i, x in enumerate(out[:500])]}




@app.get("/api/lyrics/<vid>")
def lyrics(vid):
    if not VID_RE.match(vid):
        abort(404)
    want = request.args.get("src", "")
    want = want if want in ("netease", "lrclib", "other", "captions") else ""   # (a source picked by hand in the lyrics window)
    if not want:
        own = ly_mine_get(vid)
        if own:
            try:
                total = float(request.args.get("dur", "0")) or 200.0
            except ValueError:
                total = 200.0
            return jsonify(ly_mine_lines(own["text"], total))
    ck = vid + ("|" + want if want else "")
    c = lyrics_cache.get(ck)
    if c:
        return jsonify(c)
    title, artist = request.args.get("title", "")[:200], request.args.get("artist", "")[:100]
    try:
        dur = float(request.args.get("dur", "0"))
    except ValueError:
        dur = 0
    if not want:   # the whole search runs once per song in the background; the page gets the first sure answer at once and asks again (full=1) for the finished one
        if INSTR_RE.search(tidy_title(title) + " " + artist) and not re.search(r"\bfrom\s+[\"\u201c\u00ab']", title, re.I):
            return jsonify({"kind": "none", "lines": [], "instrumental": True})
        job = ly_job(vid, title, artist, dur)
        full = request.args.get("full") == "1"
        (job["done"] if full else job["some"]).wait(24 if full else 16)
        if job["out"] is not None:
            return jsonify(job["out"])
        if job["quick"] is not None and not full:
            return jsonify({**job["quick"], "more": True})
        return jsonify(job["quick"] or {"kind": "none", "lines": []})
    lr = None
    if want != "captions":
        try:
            lr = netease_lyrics(title, artist, dur) if want == "netease" else lrclib_lyrics(title, artist, dur) if want == "lrclib" else kugou_lyrics(title, artist, dur)
        except Exception:  # noqa: BLE001
            lr = None
        if not lr or lr["kind"] != "synced":   # (the picked library has nothing timed for this song)
            return jsonify({**(lr if lr and lr["kind"] == "plain" else {"kind": "none", "lines": []}), "pick": want})
        lr.setdefault("src", "LRCLIB")
        out = ly_fit(lr, vid, dur)
    else:
        out = ly_captions(vid)
    out["pick"] = want
    if out["kind"] != "none":
        ly_keep(ck, out)
    return jsonify(out)


def ly_fit(lr, vid, dur):
    """The timing of a library's lines is fitted to this video by its own captions."""
    had = sum(1 for l in lr["lines"] if l.get("w"))
    lines, shift = align_lines(lr["lines"], vid)
    out = {**lr, "lines": lines, "shift": shift}
    out["aligned"] = bool(shift) or sum(1 for l in lines if l.get("w")) > had + 2
    if dur and lr.get("ldur") and abs(lr["ldur"] - dur) > 3 and not out["aligned"]:
        out["vmis"] = True   # (this upload is not the length of the timed record: the page fits the lines to the voice it hears)
    return out


def ly_captions(vid):
    """The words of the video's own captions: the author's subtitles, else the automatic ones (only when there is a real text in them:
    instrumental music gives a few stray words)."""
    try:
        if vid not in caption_cache:
            resolve_stream(vid)
    except Exception:  # noqa: BLE001
        pass
    src = caption_cache.get(vid) or {}
    for kind in ("manual", "auto"):
        c = src.get(kind)
        if not c:
            continue
        try:
            lines = parse_json3(json.loads(_fetch(c["url"], timeout=10)))
        except Exception:  # noqa: BLE001
            continue
        real = [l for l in lines if not l.get("gap")]
        if len(real) >= (4 if kind == "manual" else 8) and (kind == "manual" or len(_words(" ".join(l["x"] for l in real))) >= 20):
            return {"kind": kind, "lang": c["lang"], "lines": lines[:400]}
    return {"kind": "none", "lines": []}


def ly_agree(a, b):
    """(share of common words, how much later b is than a) of two copies of the lyrics."""
    wa, wb = [_words(" ".join(l["x"] for l in x if not l.get("gap"))) for x in (a, b)]
    same = len(wa & wb) / float(max(1, min(len(wa), len(wb))))
    at = {}
    for l in b:
        if not l.get("gap") and len(_words(l["x"])) > 1:
            at.setdefault(_norm_name(l["x"]), []).append(l["t"])
    d = []
    for l in a:
        ts = at.get(_norm_name(l["x"])) if not l.get("gap") else None
        if ts:
            d.append(min((x - l["t"] for x in ts), key=abs))
    d.sort()
    return same, (d[len(d) // 2] if len(d) >= 4 and sorted(abs(x - d[len(d) // 2]) for x in d)[len(d) // 2] < .6 else 0.0)


def ly_moved(lines, by):
    return [{**l, "t": round(max(0.0, l["t"] + by), 2), **({"w": [[round(max(0.0, t + by), 2), x] for t, x in l["w"]]} if l.get("w") else {}), **({"e": round(l["e"] + by, 2)} if l.get("e") else {})} for l in lines]


LY_JOBS = {}
ly_lock = threading.Lock()


def ly_job(vid, title, artist, dur):
    with ly_lock:
        job = LY_JOBS.get(vid)
        if job and (not job["done"].is_set() or time.time() - job["at"] < 600):
            return job
        job = LY_JOBS[vid] = {"quick": None, "out": None, "some": threading.Event(), "done": threading.Event(), "at": time.time()}
        while len(LY_JOBS) > 80:
            LY_JOBS.pop(next(iter(LY_JOBS)))
    def first(r):
        if job["quick"] is None:
            job["quick"] = {**r, "src": r.get("src") or "LRCLIB"}
            job["some"].set()
    def work():
        try:
            out = ly_find(vid, title, artist, dur, first)
        except Exception as e:  # noqa: BLE001
            print("lyrics:", e)
            out = job["quick"] or {"kind": "none", "lines": []}
        out["pick"] = ""
        job["out"] = out
        job["some"].set()
        job["done"].set()
        if out["kind"] != "none":   # (an empty answer may be a passing failure: asked again after ten minutes)
            ly_keep(vid, out)
    threading.Thread(target=no_queue(work), daemon=True).start()
    return job


def ly_find(vid, title, artist, dur, first):
    """All the libraries at once. LRCLIB answers first (its copy is shown at once); NetEase may add the time of every word; the captions of
    the video fit it all to this upload. A copy whose words do not agree with LRCLIB's is another song and is left out."""
    f_ne = LY_POOL.submit(netease_lyrics, title, artist, dur)
    side = ThreadPoolExecutor(max_workers=2)
    f_cap = side.submit(no_queue(video_caps), vid)   # (made ready while the libraries answer)
    f_tag = side.submit(no_queue(is_instrumental), vid, title, artist)
    side.shutdown(wait=False)
    def got(f, wait):
        try:
            return f.result(timeout=wait)
        except Exception:  # noqa: BLE001
            return None
    lr = lrclib_lyrics(title, artist, dur, first)
    if lr and lr["kind"] == "none":
        return lr   # (LRCLIB says: an instrumental)
    if lr and lr["kind"] == "synced":
        lr["src"] = "LRCLIB"
        first(lr)
    ne = got(f_ne, 14)
    if ne and lr:
        same, late = ly_agree(lr["lines"], ne["lines"])
        if same < .5:
            ne = None
        elif lr["kind"] == "synced":
            if not ne.get("words"):
                ne = None
            elif .3 < abs(late) < 20 and dur and lr.get("ldur") and ne.get("ldur") and abs(lr["ldur"] - dur) + .5 < abs(ne["ldur"] - dur):
                ne["lines"], ne["ldur"] = ly_moved(ne["lines"], -late), lr["ldur"]   # (the same words, cut differently: the copy of the right length sets the time)
    best = ne or (lr if lr and lr["kind"] == "synced" else None)
    if not best:
        kg = kugou_lyrics(title, artist, dur)
        if kg and (not lr or ly_agree(lr["lines"], kg["lines"])[0] >= .5):
            best = kg
    if best:
        got(f_cap, 10)
        return ly_fit(best, vid, dur)
    if got(f_tag, 8):
        return {"kind": "none", "lines": [], "instrumental": True}
    out = ly_captions(vid)
    if out["kind"] == "none":
        out = lr or ovh_lyrics(title, artist, dur) or out
    return out


# lyrics and voice timing stay on this PC: a song played again has them at once, also after a restart
LY_FILE = APP_DIR / "lyrics.json"
LY_FMT = 6   # (raise it when the search or the timing gets better: old answers are asked anew)
ly_flock, ly_saver = threading.Lock(), [None]


def ly_save():
    with ly_flock:
        ly_saver[0] = None
        try:
            txt = json.dumps({"v": LY_FMT, "ly": {k: v for k, v in list(lyrics_cache.items()) if not k.startswith("s|")}, "al": dict(list(LYAL_CACHE.items()))}, ensure_ascii=False)
            tmp = LY_FILE.with_suffix(".tmp")
            tmp.write_text(txt, encoding="utf-8")
            tmp.replace(LY_FILE)
        except (OSError, RuntimeError):
            pass


def ly_keep(key, out, store=None, most=300):
    store = lyrics_cache if store is None else store
    store.pop(key, None)
    store[key] = out
    while len(store) > most:
        store.pop(next(iter(store)), None)
    if ly_saver[0] is None:
        ly_saver[0] = threading.Timer(3, ly_save)
        ly_saver[0].daemon = True
        ly_saver[0].start()


# ---------- Discover Weekly: a new list of authors you have not heard, once a week ----------
@app.get("/api/discover-weekly")
def discover_weekly():
    import datetime
    week = "%d-W%02d" % datetime.date.today().isocalendar()[:2]
    with data_lock:
        d = load_data()
    w = d.get("weekly") or {}
    if w.get("week") == week and w.get("tracks") and not request.args.get("fresh"):
        return jsonify(w)
    r = recommend_build({"fresh": True, "n": 30}, True)
    tracks = r.get("tracks") or []
    if not tracks:
        return jsonify(week=week, tracks=[], error="Could not build it right now")
    w = {"week": week, "tracks": tracks[:30], "built": int(time.time())}
    with data_lock:
        d = load_data()
        d["weekly"] = w
        save_data(d)
    return jsonify(w)


# ---------- Taste blend: your taste and a friend's, mixed. The friend sends a short code (no account, nothing is uploaded). ----------
def taste_profile(d):
    weight, by = {}, {}
    for t in d["favorites"]:
        weight[t["id"]] = weight.get(t["id"], 0) + 3
        by[t["id"]] = t
    for p in d["playlists"]:
        for t in p["tracks"]:
            weight[t["id"]] = weight.get(t["id"], 0) + 2
            by[t["id"]] = t
    for t in d["history"][:40]:
        weight[t["id"]] = weight.get(t["id"], 0) + 1
        by[t["id"]] = t
    for vid, n in (d.get("plays") or {}).items():
        if vid in by:
            weight[vid] += min(6, n // 2)
    songs = sorted(by.values(), key=lambda t: -weight[t["id"]])
    songs = [t for t in songs if t["id"] not in dislikes()[0] and artist_key(t) not in dislikes()[1]]
    artists = {}
    for t in songs:
        a = artist_of(t)
        if a:
            artists[a] = artists.get(a, 0) + weight[t["id"]]
    return {"artists": [a for a, _ in sorted(artists.items(), key=lambda kv: -kv[1])[:25]],
            "songs": [{"id": t["id"], "title": t["title"][:70], "channel": t["channel"][:30]} for t in songs[:24]]}


@app.get("/api/taste")
def taste_code():
    import base64
    import zlib
    with data_lock:
        d = load_data()
    prof = taste_profile(d)
    if not prof["songs"]:
        return jsonify(error="Like or play some songs first, then your taste can be shared."), 400
    raw = zlib.compress(json.dumps(prof, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    return jsonify(code="MM1-" + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("="), songs=len(prof["songs"]), artists=len(prof["artists"]))


@app.post("/api/taste-blend")
def taste_blend():
    import base64
    import zlib
    code = str((request.get_json(force=True, silent=True) or {}).get("code") or "").strip()
    if not code.startswith("MM1-") or len(code) > 20000:
        return jsonify(error="That is not a taste code. Ask your friend for theirs (Share my taste)."), 400
    try:
        raw = code[4:] + "=" * (-len(code[4:]) % 4)
        friend = json.loads(zlib.decompress(base64.urlsafe_b64decode(raw), 0, 60000).decode("utf-8"))
        fsongs = [s for s in friend.get("songs", [])[:30] if isinstance(s, dict) and VID_RE.match(str(s.get("id") or ""))]
        fart = [str(a)[:80] for a in friend.get("artists", [])[:30]]
    except Exception:  # noqa: BLE001
        return jsonify(error="That code is damaged. Ask your friend to copy it again."), 400
    with data_lock:
        d = load_data()
    mine = taste_profile(d)
    mine_art = {a.lower() for a in mine["artists"]}
    both = [a for a in fart if a.lower() in mine_art]
    mt = [clean_track({**s, "duration": 0}) for s in mine["songs"]]
    ft = [clean_track({**s, "duration": 0}) for s in fsongs]
    mt, ft = [t for t in mt if t], [t for t in ft if t]
    out, seen = [], set()
    for i in range(max(len(mt), len(ft))):   # taking turns: yours, theirs
        for lst in (mt, ft):
            if i < len(lst) and lst[i]["id"] not in seen:
                seen.add(lst[i]["id"])
                out.append(lst[i])
    songs_a = {s["id"] for s in mine["songs"]}
    songs_b = {s["id"] for s in fsongs}
    total = len(set(a.lower() for a in mine["artists"]) | {a.lower() for a in fart}) or 1
    return jsonify(tracks=drop_disliked(out)[:40], both=both[:8], match=round(100 * len(both) / total), shared_songs=len(songs_a & songs_b),
                   friend_artists=fart[:12])


@app.post("/api/taste-more")
def taste_more():
    """More songs for a blend: other songs by the authors you both like (and by each one's top authors), looked up in parallel."""
    b = request.get_json(force=True, silent=True) or {}
    names = [str(a)[:80] for a in (b.get("artists") or [])[:10]]
    exclude = {str(x) for x in (b.get("exclude") or [])[:200]}
    with ThreadPoolExecutor(8) as pool:
        pools = list(pool.map(lambda a: artist_candidates(a, exclude), names))
    out, seen = [], set()
    for i in range(6):
        for p in pools:
            if i < len(p) and p[i]["id"] not in seen:
                seen.add(p[i]["id"])
                out.append(p[i])
    return jsonify(out[:30])



def popular_picks(n, exclude, fresh):
    c = rec_cache.get("popular")
    if c and not fresh and time.time() - c[0] < 600:
        picks = [t for t in c[1] if t["id"] not in exclude]
        if len(picks) >= n:
            return picks[:n]
    picks = surprise_picks(n, exclude)
    if picks:
        rec_cache["popular"] = (time.time(), picks)
    return picks


rec_result = {}  # "taste" / "taste+" (the long list of the main page) / "discover" -> (time, answer): shown at once next time, rebuilt in the background
REC_FILE = APP_DIR / "recs.json"   # the same after a restart
try:
    rec_result = {k: (float(v[0]), v[1]) for k, v in json.loads(REC_FILE.read_text(encoding="utf-8")).items() if v[1].get("tracks")}
except (OSError, ValueError, TypeError, IndexError, AttributeError, KeyError):
    pass
rec_busy = set()
rec_flock = threading.Lock()


def rec_keep(key, out):
    if not out.get("tracks"):
        return
    with rec_flock:
        rec_result[key] = (time.time(), out)
        try:
            tmp = REC_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(rec_result, ensure_ascii=False), encoding="utf-8")
            tmp.replace(REC_FILE)
        except OSError:
            pass


def rec_refill(key, n, discover):
    """The next set, made quietly behind what is shown."""
    with rec_flock:
        if key in rec_busy:
            return
        rec_busy.add(key)

    def go():
        try:
            rec_keep(key, recommend_build({"n": n}, discover))
        except Exception:  # noqa: BLE001
            pass
        finally:
            rec_busy.discard(key)
    threading.Thread(target=go, daemon=True).start()


def recommend_cached(body, discover):
    try:
        n = max(6, min(120, int(body.get("n") or 24)))
    except (TypeError, ValueError):
        n = 24
    key = "discover" if discover else "taste+" if n > 48 else "taste"
    c = rec_result.get(key)
    if c and not body.get("fresh") and time.time() - c[0] < 7 * 86400:
        skip = {str(x) for x in (body.get("exclude") or [])[:300]}
        left = [t for t in drop_disliked(c[1]["tracks"]) if t["id"] not in skip]
        if len(left) >= 12:
            if time.time() - c[0] > 300:   # a little old: quietly prepare the next set
                rec_refill(key, n, discover)
            return {**c[1], "tracks": left}
    out = recommend_build({**body, "n": n}, discover)
    rec_keep(key, out)
    return out


def rec_warm():
    """"Your mix" and "Discover" are ready before they are opened (once, a while after the start; two lookups at a time)."""
    for key, disc in (("taste", False), ("discover", True)):
        c = rec_result.get(key)
        if not c or time.time() - c[0] > 7 * 86400:
            try:
                rec_keep(key, recommend_build({"n": 24}, disc))
            except Exception:  # noqa: BLE001
                pass


@app.post("/api/recommend")
def recommend():
    body = request.get_json(force=True, silent=True) or {}
    make = recommend_cached if body.get("bg") else person_waits(recommend_cached)
    return jsonify(make(body, request.path.endswith("/discover")))


rec_shown = set()   # ids of songs already recommended (so "New picks" does not repeat itself)
_SONG_NOISE = re.compile(r"\([^)]*\)|\[[^\]]*\]|\b(official|audio|video|music|lyrics?|lyric|visuali[sz]er|hd|4k|clip|feat|ft|prod)\b", re.I)


def song_key(t):
    """The same song uploaded twice ("X (Official Video)" and "Author - X (Lyrics)", also in another alphabet) gets the same key."""
    title, who = tidy_title(t.get("title")), artist_of(t) or ""
    p = _pass.get(pass_key(t.get("title") or "", t.get("channel") or ""))
    if p and p.get("certain"):
        name = p["title"]
    else:
        parts = [x for x in songid.SPLIT.split(title) if x and x.strip()]
        rest = [x for x in parts if songid.by(x, who) < .85 and not any(songid.by(n, who) >= .92 for n in songid.PEOPLE.split(x) if n)]
        name = rest[0] if len(parts) > 1 and rest else title
    return "".join(quickfind.words(songid.core(name))) + "|" + "".join(quickfind.words(songid.bare(songid.PEOPLE.split(who)[0] or who)))   # (a slowed or live take is the same song here: once in a list is enough)


def spread(tracks, gap=3):
    """The same songs in nearly the same order, but one author does not come twice within three songs when it can be helped."""
    left, out = list(tracks), []
    while left:
        near = {artist_key(t) for t in out[-gap:]}
        i = next((i for i, t in enumerate(left[:25]) if artist_key(t) not in near), 0)
        out.append(left.pop(i))
    return out


_taste = [0.0, None]


def taste():
    """What you like, from this PC only: {"weight": {song: points}, "tracks": {song: track}, "artists": {author: points}, "odd": versions you do listen to}.
    Likes 3, songs of playlists 2, recent plays 1, more for songs played often and to the end, less for songs you leave in their first seconds."""
    if _taste[1] and time.time() - _taste[0] < 60:
        return _taste[1]
    with data_lock:
        d = load_data()
    weight, tracks = {}, {}

    def add(t, w):
        tracks[t["id"]] = t
        weight[t["id"]] = weight.get(t["id"], 0) + w
    for t in d["favorites"]:
        add(t, 3)
    for p in d["playlists"]:
        for t in p["tracks"]:
            add(t, 2)
    for t in d["history"][:40]:
        add(t, 1)
    heard = {}
    for e in _listen_read()[-4000:]:
        try:
            if e[1] and e[2] and VID_RE.match(str(e[1])):
                h = heard.setdefault(e[1], [0, 0, e])
                h[0] += 1
                h[1] += int(e[4] or 0) >= 120
        except (IndexError, TypeError, ValueError):
            continue
    for vid, (n, full, e) in heard.items():
        if vid in tracks:
            weight[vid] += min(3.0, .25 * n + .35 * full)
        elif n >= 3 or full >= 2:   # (heard again and again, but in no list)
            t = clean_track({"id": vid, "title": e[2], "channel": e[3], "duration": 0})
            if t:
                add(t, min(4.0, .4 * n + .4 * full))
    for vid, n in (d.get("plays") or {}).items():
        if vid in tracks and vid not in heard:
            weight[vid] += min(3.0, .3 * int(n or 0))
    skips, artists, odd = d.get("skips") or {}, {}, {}
    for vid, t in tracks.items():
        a = artist_key(t)
        if a:
            artists[a] = artists.get(a, 0) + weight[vid] - 1.2 * int(skips.get(vid) or 0)
        for v in songid.versions(t.get("title")):
            odd[v] = odd.get(v, 0) + 1
    out = {"weight": weight, "tracks": tracks, "artists": artists, "skips": skips, "odd": {v for v, n in odd.items() if n >= max(3, len(tracks) * .04)}}
    _taste[:] = [time.time(), out]
    return out


def mix_fit(t):
    """May this upload stand in a mix? Covers, karaoke, sped-up and slowed copies only when you do listen to such."""
    return not (songid.versions(t.get("title")) & {"instr", "cover", "slowed", "sped"}) - taste()["odd"]


def recommend_build(body, discover):
    n, fresh = max(6, min(120, int(body.get("n") or 24))), bool(body.get("fresh"))
    with data_lock:
        d = load_data()
    known = {t["id"] for t in d["favorites"] + d["history"]} | {t["id"] for p in d["playlists"] for t in p["tracks"]}
    known |= {str(x) for x in (body.get("exclude") or [])[:300]}
    d_songs, d_artists, d_soft = dislikes()
    known |= d_songs
    known |= rec_shown   # what you were already shown does not come back again and again
    mine = taste()
    weight, tracks, skips = mine["weight"], mine["tracks"], mine["skips"]
    if len(tracks) < 3:  # new here: just popular, good songs
        return dict(mode="popular", because=[], tracks=drop_disliked(popular_picks(n, known, fresh)))
    affinity, by_artist = {}, {}  # how much you like each artist
    for vid, t in tracks.items():
        a = artist_key(t)
        if a:
            affinity[a] = affinity.get(a, 0) + weight[vid] - 1.2 * int(skips.get(vid) or 0)
            by_artist.setdefault(a, []).append(t)
    for a, k in d_soft.items():   # every song of an author you disliked lowers how much that author counts
        if a in affinity:
            affinity[a] -= 4 * k
    left, seeds = [a for a in affinity if affinity[a] > 0 and a not in d_artists], []
    while left and len(seeds) < (9 if n > 48 else 5):  # favourite artists come up more often, but not always the same ones
        a = random.choices(left, weights=[affinity[x] for x in left])[0]
        left.remove(a)
        seeds.append(random.choices(by_artist[a], weights=[weight[x["id"]] for x in by_artist[a]])[0])
    seed_artists = {artist_key(s) for s in seeds}
    loved = sorted((a for a in affinity if affinity[a] > 0 and a not in d_artists), key=lambda a: -affinity[a])
    top = loved[:6]
    if len(loved) > 6:   # a few of the others take turns, so the list does not stand still
        top += random.sample(loved[6:20], min(2, len(loved[6:20])))
    names = [artist_of(by_artist[a][0]) for a in top]
    fol = [str(f.get("name")).strip() for f in (d.get("follows") or []) if f.get("name")]   # artists you follow count too: their songs are suggested
    fol = [x for x in fol if x.lower() not in d_artists and x not in names]
    random.shuffle(fol)
    names += fol[:4]
    score, info, heard, fitv = {}, {}, {}, {}   # heard: in how many radio lists an artist turns up; fitv: best style fit to a seed
    with ThreadPoolExecutor(8) as pool:
        radio = list(pool.map(carry(lambda s: mix_candidates(s["id"], s.get("channel") or "")), seeds))
        own = [] if discover else list(pool.map(carry(artist_songs), [x for x in names[:3] if x]))   # a few more by the artists you listen to most
        styles = list(pool.map(style_of, seeds))
    for n_list, cand in enumerate(radio + own):
        here = set()
        for place, e in enumerate(cand):
            t = clean_track({"id": e.get("id"), "title": e.get("title"),
                             "channel": e.get("channel") or e.get("uploader"), "duration": e.get("duration")})
            if not t or t["id"] in known or not looks_like_song(t["title"], t["duration"], t.get("channel")) or not mix_fit(t):
                continue
            a = artist_key(t)
            if a in d_artists:
                continue
            if discover and a in affinity:  # Discover = authors you have not listened to yet
                continue
            if a not in here:
                here.add(a)
                heard[a] = heard.get(a, 0) + 1
            near = max(0.0, 1 - place / 40) if n_list < len(radio) else .3   # the start of a radio list is the closest to its song
            score[t["id"]] = score.get(t["id"], 0) + 1 + 2 * near
            if n_list < len(radio) and t["id"] not in fitv:
                fitv[t["id"]] = style_fit(styles[n_list], t)
            info[t["id"]] = t
    most = max(affinity.values(), default=1) or 1
    for vid, t in info.items():
        a = artist_key(t)
        if a in affinity:
            score[vid] += .8 + 1.2 * max(0, affinity[a]) / most
        score[vid] += (.5 if a in seed_artists else 0) + .8 * min(3, heard.get(a, 1) - 1) - 1.5 * d_soft.get(a, 0) + .7 * fitv.get(vid, 0)
    ranked = sorted(info.values(), key=lambda t: (-(score[t["id"]] + random.random() * .8), t["id"]))
    owned = {song_key(t) for t in tracks.values()}   # the same song as one you already have, uploaded again
    per_artist, seen_song = {}, set()
    familiar, near_new, far = [], [], []
    for t in ranked:
        k = artist_key(t)
        sk = song_key(t)
        if sk in seen_song or sk in owned:
            continue
        if per_artist.get(k, 0) >= (3 if n > 48 else 2):
            continue
        per_artist[k] = per_artist.get(k, 0) + 1
        seen_song.add(sk)
        (familiar if k in affinity else near_new if heard.get(k, 0) > 1 else far).append(t)
    if discover:
        turn, first, later = set(), [], []
        for t in near_new + far:   # (every new author once before anybody comes a second time)
            (later if artist_key(t) in turn else first).append(t)
            turn.add(artist_key(t))
        picked = (first + later)[:n]
    else:   # about one song in four by an artist you know; the new ones come first from those that several radio lists agree on
        new = near_new + far
        picked, i, j = [], 0, 0
        while len(picked) < n and (i < len(familiar) or j < len(new)):
            if i < len(familiar) and (len(picked) % 4 == 3 or j >= len(new)):
                picked.append(familiar[i])
                i += 1
            else:
                picked.append(new[j])
                j += 1
    picked = spread(picked)
    for t in picked:
        rec_shown.add(t["id"])
    if len(rec_shown) > 500:
        rec_shown.clear()
    if len(picked) < n:  # radio lists had too little: top up with popular songs
        picked += [t for t in drop_disliked(popular_picks(n - len(picked), known | {t["id"] for t in picked}, True)) if song_key(t) not in seen_song | owned]
    return dict(mode="taste", because=[artist_of(s) for s in seeds], tracks=picked)


# ---------- mini player window ----------
# The music plays in the main window. It posts what is playing every half second; the little window
# (/mini) shows that and sends back button presses, which the main window picks up on its next post.
mini = {"state": None, "cmds": [], "seen": 0.0, "ver": 0, "watchers": 0}
phone_live = {"n": 0, "t": 0.0}   # phone pages listening now (n) and the last time one asked for anything (t)
mini_cv = threading.Condition()   # wakes whoever waits for a new state (the mini window) or a new button press (the main window)
MINI_CMDS = ("hello", "toggle", "prev", "next", "seek", "vol", "shuffle", "repeat", "mix", "author", "fav", "quick",
             "play", "enqueue", "playnext", "playat", "playall", "speed", "unqueue", "shuffleq", "dislike", "genre")   # (the last ones come from the phone)


@app.get("/mini")
def mini_page():
    return send_from_directory(RES_DIR, "index.html")


@app.get("/api/build")
def build_id():
    """Which copy of the program this is (changes when it is installed again)."""
    try:
        p = Path(__file__)
        return jsonify(id=str(int(p.stat().st_ctime)))
    except OSError:
        return jsonify(id="")


# ======================================================================
#  Add-ons (DLC): optional packs in <app folder>\dlc\<id>\ with a dlc.json. The base app works without them.
#  Everything that is not the core player (song intro, visual extras, more styles, color studio, layout studio, video) is an add-on.
# ======================================================================
try:
    APP_VERSION = (RES_DIR / "version.txt").read_text(encoding="utf-8").strip() or "dev"
except OSError:
    APP_VERSION = "dev"


@app.get("/api/version")
def version_api():
    return jsonify(version=APP_VERSION)


# ---------- Auto-update: a feed says the newest version; MsCH.mp3-Setup.exe is downloaded, checked and started, then the app closes ----------
# The feed is "github:owner/repo" (its latest release, an asset named MsCH.mp3-Setup.exe, optional MsCH.mp3-Setup.exe.sha256) or an https URL of a JSON
# {"version": "1.15.0", "url": "https://…/MsCH.mp3-Setup.exe", "sha256": "…", "notes": ["…"]}. Set it in UPDATE_FEED (or env MM_UPDATE_FEED).
UPDATE_FEED = os.environ.get("MM_UPDATE_FEED", "")
UPD = {"checked": 0, "info": None, "state": "idle", "got": 0, "size": 0, "error": "", "path": ""}


def _ver_tuple(s):
    return tuple(int(x) for x in re.findall(r"\d+", str(s or "0"))[:4]) or (0,)


def _http_json(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "MsCH.mp3-updater", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read(2_000_000).decode("utf-8"))


def update_info(force=False):
    feed = (load_data().get("settings", {}).get("update_feed") or UPDATE_FEED or "").strip()
    if not feed:
        return {"feed": False}
    if not force and UPD["info"] and time.time() - UPD["checked"] < 6 * 3600:
        return UPD["info"]
    info = {"feed": True, "current": APP_VERSION}
    try:
        if feed.startswith("github:"):
            rel = _http_json(f"https://api.github.com/repos/{feed[7:]}/releases/latest")
            assets = {a.get("name"): a.get("browser_download_url") for a in rel.get("assets") or []}
            info["sha256"] = next((str(a.get("digest") or "")[7:] for a in rel.get("assets") or [] if a.get("name") == "MsCH.mp3-Setup.exe" and str(a.get("digest") or "").startswith("sha256:")), "")
            info.update(version=str(rel.get("tag_name") or "").lstrip("vV"), url=assets.get("MsCH.mp3-Setup.exe") or "",
                        notes=[x.strip("-* ").strip() for x in str(rel.get("body") or "").splitlines() if x.strip()][:8], sha_url=assets.get("MsCH.mp3-Setup.exe.sha256") or "")
        elif feed.startswith("https://"):
            j = _http_json(feed)
            info.update(version=str(j.get("version") or ""), url=str(j.get("url") or ""), sha256=str(j.get("sha256") or ""), notes=[str(x)[:200] for x in (j.get("notes") or [])][:8])
        else:
            return {"feed": False}
        info["newer"] = bool(info.get("version")) and APP_VERSION != "dev" and _ver_tuple(info["version"]) > _ver_tuple(APP_VERSION) and str(info.get("url", "")).startswith("https://")
    except Exception as e:  # noqa: BLE001
        info["error"] = str(e)[:200]
    UPD.update(checked=time.time(), info=info)
    return info


@app.get("/api/update/check")
def update_check():
    return jsonify(update_info(request.args.get("force") == "1"))


def _update_download(info):
    import hashlib
    try:
        UPD.update(state="downloading", got=0, size=0, error="")
        want = (info.get("sha256") or "").lower()
        if not want and info.get("sha_url"):
            with urllib.request.urlopen(urllib.request.Request(info["sha_url"], headers={"User-Agent": "MsCH.mp3-updater"}), timeout=15) as r:
                want = r.read(400).decode("utf-8", "ignore").split()[0].lower()
        if not re.fullmatch(r"[0-9a-f]{64}", want):
            raise ValueError("the update has no checksum, so it is not used")
        d = APP_DIR / "update_tmp"
        d.mkdir(exist_ok=True)
        path = d / "MsCH.mp3-Setup.exe"
        h = hashlib.sha256()
        with urllib.request.urlopen(urllib.request.Request(info["url"], headers={"User-Agent": "MsCH.mp3-updater"}), timeout=30) as r, open(path, "wb") as f:
            UPD["size"] = int(r.headers.get("Content-Length") or 0)
            while True:
                b = r.read(1 << 16)
                if not b:
                    break
                f.write(b)
                h.update(b)
                UPD["got"] += len(b)
        if not hmac.compare_digest(h.hexdigest(), want):
            path.unlink(missing_ok=True)
            raise ValueError("the file did not match its checksum")
        UPD.update(state="ready", path=str(path))
    except Exception as e:  # noqa: BLE001
        UPD.update(state="error", error=str(e)[:200])


@app.post("/api/update/get")
def update_get():
    info = update_info()
    if not info.get("newer"):
        return jsonify(error="no newer version"), 400
    if UPD["state"] != "downloading":
        threading.Thread(target=_update_download, args=(info,), daemon=True).start()
    return jsonify(ok=True)


@app.get("/api/update/state")
def update_state():
    return jsonify({k: UPD[k] for k in ("state", "got", "size", "error")})


@app.post("/api/update/run")
def update_run():
    """Start the downloaded MsCH.mp3-Setup.exe (it updates this folder and opens the app again); this app then closes."""
    if UPD["state"] != "ready" or not Path(UPD["path"]).exists():
        return jsonify(error="nothing downloaded"), 400
    subprocess.Popen(f'"{UPD["path"]}" /S /OPEN /D={APP_DIR}', cwd=str(APP_DIR), creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    hook = APP_HOOKS.get("quit") if isinstance(globals().get("APP_HOOKS"), dict) else None
    threading.Timer(1.0, hook if hook else (lambda: os._exit(0))).start()
    return jsonify(ok=True)


DLC_DIR = APP_DIR / "dlc"
DLC_CATALOG = {
    "visuals": {"name": "Visual extras", "description": "Every visual choice in one tab: styles, brightness, player designs and the look of each window, plus the big equalizer, song frames, a poster, floating notes and switches for the left panel decorations."},
    "styles": {"name": "More styles", "description": "Cyberpunk, Metalheart, Frutiger Metro, Cassette Futurism, and Frutiger Aero (the app itself has Windows 95 and 7). Every style follows the colors you pick in Color Studio."},
    "colors": {"name": "Color Studio", "description": "Color mode with a color wheel for every part of the app, presets (including White, Dark, Not white and Not dark made from your own colors), and your own photos as free layers."},
    "layout": {"name": "Layout Studio", "description": "Layout mode: drag and resize the windows, give each window its own look, and pick one of seven player designs."},
    "karaoke": {"name": "Karaoke", "experimental": True, "description": "Takes the singer out of the song (AI voice separation on this PC, installed with it, or a studio instrumental from YouTube) and lets you sing over it with the words on screen. Your version is saved as an MP3."},
    "video": {"name": "Video player", "description": "The Play video button: watch the song's music video right in My Music."},
}
DLC_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,29}$")


def dlc_pack(pid, info=None):
    """Which pack an add-on is in: "visual" (Visual+, how the app looks) or "mechanics" (Mechanics+, what it does with the music)."""
    p = str((info or {}).get("pack") or "").lower()
    return p if p in ("visual", "mechanics") else ("mechanics" if pid in ("fx", "mashup", "karaoke", "rules") else "visual")


OBSOLETE_DLC = ("fx", "monster", "mascot", "visuals3", "daily", "intro", "presets", "config", "youtube", "clip", "beatlab")   # these are gone for good (Beat Lab was cut in 1.14.125, its source is in archive\beatlab) (the music clip is built into the app now): an old copy that is still installed is removed at start and never loaded


_dlc_size = {}   # (add-on, time of its dlc.json) -> bytes: counted once, not at every question


def dlc_size(mf, engine):
    if engine:
        return 0   # (thousands of files, and its size is shown nowhere: counting them held up every start for two seconds)
    key = (str(mf), mf.stat().st_mtime_ns)
    if key not in _dlc_size:
        _dlc_size[key] = sum(f.stat().st_size for f in mf.parent.rglob("*") if f.is_file())
    return _dlc_size[key]


def dlc_installed():
    off = set((load_data().get("settings") or {}).get("dlcOff") or [])
    out = []
    for mf in sorted(DLC_DIR.glob("*/dlc.json")):
        try:
            info = json.loads(mf.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        pid = mf.parent.name
        if not DLC_ID.match(pid) or pid in OBSOLETE_DLC:
            continue
        size = dlc_size(mf, bool(info.get("engine")))
        entry = str(info.get("entry") or "")
        style = str(info.get("style") or "")
        out.append({"id": pid, "name": str(info.get("name") or pid)[:40], "version": str(info.get("version") or "")[:12], "requires": dlc_requires_of(pid, info),
                    "experimental": bool(info.get("experimental")), "hidden": bool(info.get("hidden") or info.get("engine")), "pack": dlc_pack(pid, info),
                    "description": str(info.get("description") or "")[:300], "entry": entry if re.fullmatch(r"[\w.-]+\.js", entry) else "", "style": style if re.fullmatch(r"[\w.-]+\.css", style) else "",
                    "size": size, "enabled": pid not in off, "thumb": DLC_CATALOG.get(pid, {}).get("thumb", "")})
    return out


@app.get("/api/dlc")
def dlc_api():
    have = dlc_installed()
    ids = {p["id"] for p in have}
    bundle = bundled_addons()
    infos = bundled_info()
    names = {"voice": "AI voice separation", **{k: v["name"] for k, v in DLC_CATALOG.items()}, **{k: v["name"] for k, v in infos.items()}, **{p["id"]: p["name"] for p in have}}
    for p in have:   # what an installed add-on needs that is not here (it normally gets installed on its own)
        p["missing"] = [names.get(r, r) for r in p["requires"] if r not in ids]
    cat = {**{k: {"name": v["name"], "description": v["description"], "experimental": v["experimental"]} for k, v in infos.items() if not v["hidden"]}, **DLC_CATALOG}
    avail = [{"id": k, **v, "pack": dlc_pack(k, infos.get(k)), "bundled": k in bundle, "requires": [names.get(r, r) for r in (infos.get(k, {}).get("requires") or DLC_REQUIRES.get(k, [])) if not infos.get(r, {}).get("hidden")]}
             for k, v in cat.items() if k not in ids]
    return jsonify(installed=[p for p in have if not p["hidden"]], available=avail)


def bundled_info():
    """name / description / flags of every add-on file that came with Setup (so experimental ones can be installed here, not in Setup)."""
    import zipfile
    out = {}
    for pid, f in bundled_addons().items():
        try:
            with zipfile.ZipFile(f) as z:
                i = json.loads(z.read("dlc.json").decode("utf-8"))
        except Exception:  # noqa: BLE001
            continue
        out[pid] = {"name": str(i.get("name") or pid)[:40], "description": str(i.get("description") or "")[:300], "experimental": bool(i.get("experimental")), "pack": dlc_pack(pid, i),
                    "hidden": bool(i.get("hidden") or i.get("engine")), "optional": bool(i.get("optional")), "pack": dlc_pack(pid, i), "requires": [str(x) for x in (i.get("requires") or []) if isinstance(x, str)]}
    return out


@app.get("/dlc/<pid>/<path:name>")
def dlc_file(pid, name):
    if not DLC_ID.match(pid) or pid in OBSOLETE_DLC:
        abort(404)
    return send_from_directory(DLC_DIR / pid, name, max_age=0)


DLC_REQUIRES = {"visuals": ["layout"]} # add-ons that do not say what they need in their dlc.json (older copies)


def dlc_unpack(data):
    """Unpack the bytes of a .mmdlc file into <app folder>\\dlc\\<id>. Returns (id, requires, error, status)."""
    import io
    import zipfile
    if not isinstance(data, Path) and (not data or len(data) > 400 * 1024 * 1024):   # (a Path: a file that came with Setup, read from the disk; the voice engine is 1 GB)
        return None, [], "That file is empty or too big", 400
    try:
        z = zipfile.ZipFile(data if isinstance(data, Path) else io.BytesIO(data))
        info = json.loads(z.read("dlc.json").decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None, [], "That is not an add-on file", 400
    pid = str(info.get("id") or "")
    if not DLC_ID.match(pid):
        return None, [], "That add-on has a bad id", 400
    target = DLC_DIR / pid
    tmp = DLC_DIR / (pid + ".installing")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    root = tmp.resolve()
    if len(z.infolist()) > 5000 or sum(m.file_size for m in z.infolist()) > 4 * 1024 ** 3:
        shutil.rmtree(tmp, ignore_errors=True)
        return None, [], "That add-on is not safe", 400
    for m in z.infolist():
        dest = (tmp / m.filename).resolve()
        if root != dest and root not in dest.parents:  # a file that tries to leave the add-on's folder
            shutil.rmtree(tmp, ignore_errors=True)
            return None, [], "That add-on is not safe", 400
    z.extractall(tmp)
    if _rm(target):
        tmp.rename(target)
    else:  # something inside is in use: copy over what we can
        for f in sorted(tmp.rglob("*")):
            if f.is_dir():
                continue
            dest = target / f.relative_to(tmp)
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(f, dest)
            except OSError:
                if not (dest.exists() and dest.stat().st_size == f.stat().st_size):  # a locked file that is the same one: fine
                    _rm(tmp)
                    return None, [], "That add-on is in use right now. Restart the app and try again.", 409
        _rm(tmp)
    dlc_pending_set(pid, False)
    return pid, dlc_requires_of(pid, info), "", 200


def dlc_requires_of(pid, info=None):
    if info is None:
        try:
            info = json.loads((DLC_DIR / pid / "dlc.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            info = {}
    asked = [str(x) for x in (info.get("requires") or []) if isinstance(x, str)] + DLC_REQUIRES.get(pid, [])
    out = []
    for r in asked:
        if DLC_ID.match(r) and r != pid and r not in OBSOLETE_DLC and r not in out:
            out.append(r)
    return out


def bundled_addons():
    """Add-on files that came with Setup (kept in <app folder>\\add-ons): id -> path. These can be installed without asking for a file."""
    import zipfile
    found = {}
    for d in (APP_DIR / "add-ons", RES_DIR / "add-ons", APP_DIR / "release" / "add-ons"):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.mmdlc")):
            if f.name == "AI-Voice-engine.mmdlc":   # (1 GB with thousands of files: what it is, is known without opening it)
                found.setdefault("voice", f)
                continue
            try:
                with zipfile.ZipFile(f) as z:
                    pid = str(json.loads(z.read("dlc.json").decode("utf-8")).get("id") or "")
            except Exception:  # noqa: BLE001
                continue
            if pid in OBSOLETE_DLC:   # an old add-on file (Config, Daily challenges, Mascot, YouTube …): its parts are built in now, or it is gone
                if d == APP_DIR / "add-ons":
                    try:
                        f.unlink()
                    except OSError:
                        pass
                continue
            if DLC_ID.match(pid) and pid not in found:
                found[pid] = f
    return found


def dlc_ensure(pid, done=None):
    """Whatever this add-on needs and is missing gets installed from the bundled files. Returns (ids installed now, ids that could not be found)."""
    done = done if done is not None else set()
    if pid in done:
        return [], []
    done.add(pid)
    got, lost = [], []
    for need in dlc_requires_of(pid):
        have = need in {p["id"] for p in dlc_installed()}
        g, miss = dlc_ensure(need, done) if have else dlc_get(need, done)
        got += g          # (dlc_get lists the add-on itself, then whatever that one needed)
        lost += miss
    return got, lost


def dlc_get(pid, done):
    """Install one add-on from the bundled files (and what it needs). Returns (ids installed now, ids not found)."""
    bundle = bundled_addons()
    if pid not in bundle:
        if pid == "voice":
            voice_fetch()   # (it is not in Setup: 1 GB. It comes from the release page in the background and switches itself on)
        return [], [pid]
    try:
        new, _need, err, _st = dlc_unpack(bundle[pid].read_bytes())
    except OSError:
        return [], [pid]
    if err:
        return [], [pid]
    got, lost = [new], []
    g, m = dlc_ensure(new, done)
    return got + g, lost + m


_voice_get = {"on": False, "p": 0.0, "err": ""}


def voice_fetch():
    """Download the voice engine of this version (voice.json: name, size, checksum, address) and install it. Goes on where a broken download stopped."""
    try:
        info = json.loads((RES_DIR / "voice.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if _voice_get["on"]:
        return True
    _voice_get.update(on=True, p=0.0, err="")

    def run():
        import hashlib
        folder = APP_DIR / "add-ons"
        path, part = folder / Path(info["file"]).name, folder / (Path(info["file"]).name + ".part")
        try:
            folder.mkdir(exist_ok=True)
            if path.is_file() and path.stat().st_size == info["size"] and not part.exists():   # Setup copied it from the folder it was in: no download
                os.replace(path, part)
            for turn in range(5):
                have = part.stat().st_size if part.exists() else 0
                try:
                    if have < info["size"]:
                        q = urllib.request.Request(info["url"], headers={"User-Agent": "MsCH.mp3", **({"Range": f"bytes={have}-"} if have else {})})
                        with urllib.request.urlopen(q, timeout=30) as r, open(part, "ab" if have and r.status == 206 else "wb") as f:
                            have = f.tell()
                            for b in iter(lambda: r.read(1 << 20), b""):
                                f.write(b)
                                have += len(b)
                                _voice_get["p"] = round(have / info["size"], 3)
                except OSError:
                    if turn == 4:
                        raise
                    time.sleep(3)
                    continue
                h = hashlib.sha256()
                with open(part, "rb") as f:
                    for b in iter(lambda: f.read(1 << 22), b""):
                        h.update(b)
                if h.hexdigest() == info["sha256"]:
                    os.replace(part, path)
                    break
                part.unlink()   # (not the exact file: nothing of it is used)
            else:
                raise OSError("wrong checksum")
            err = dlc_unpack(path)[2]   # (read from the disk: it is 1 GB)
            _voice_get["err"] = str(err or "")
        except Exception as e:  # noqa: BLE001
            _voice_get["err"] = str(e)[:200] or "failed"
        finally:
            _voice_get["on"] = False
    threading.Thread(target=run, daemon=True).start()
    return True


def first_addons():
    """The very first start after the Windows installer: the add-ons that belong to the player (styles, colours, layout, video) are put in.
    Only once: one that is removed later does not come back."""
    mark = DLC_DIR / ".given_defaults"
    try:
        if mark.exists() or any(DLC_DIR.glob("*/dlc.json")) or not (APP_DIR / "add-ons").is_dir():
            return
        DLC_DIR.mkdir(parents=True, exist_ok=True)
        mark.write_text("layout\nvisuals", encoding="utf-8")
        for pid, i in bundled_info().items():
            if not i["hidden"] and i["pack"] == "visual":
                dlc_get(pid, set())
    except Exception as e:  # noqa: BLE001
        print("first add-ons:", e)


def voice_wanted():
    """After the start: Karaoke or Mashup is installed but the voice engine is not there (its download was cut off): go on with it."""
    try:
        have = dlc_installed()
        if any("voice" in p["requires"] for p in have) and "voice" not in {p["id"] for p in have}:
            if "voice" in bundled_addons():
                dlc_get("voice", set())
            else:
                voice_fetch()
    except Exception:  # noqa: BLE001
        pass


@app.route("/api/voice/get", methods=["GET", "POST"])
def voice_get():
    """POST: fetch the voice engine; GET: how far it is."""
    if request.method == "POST":   # with the add-ons that use it
        for pid in ("karaoke", "mashup"):
            if pid not in {p["id"] for p in dlc_installed()}:
                dlc_get(pid, set())
        if not sep_available():
            voice_fetch()
    return jsonify(on=_voice_get["on"], can=(RES_DIR / "voice.json").is_file(), p=_voice_get["p"], err=_voice_get["err"], have=sep_available())


@app.post("/api/dlc/install")
def dlc_install():
    """Install an add-on from a .mmdlc file (a zip with dlc.json inside). The file's content runs inside the app: only add-ons you trust.
    What it needs (other add-ons) is installed with it, from the files that came with Setup."""
    pid, _need, err, status = dlc_unpack(request.get_data(cache=False))
    if err:
        return jsonify(error=err), status
    also, missing = dlc_ensure(pid)
    return jsonify(ok=True, installed=[p for p in dlc_installed() if not p["hidden"]], also=also, missing=missing, restart=True)


@app.post("/api/dlc/install-bundled")
def dlc_install_bundled():
    pid = str((request.get_json(force=True, silent=True) or {}).get("id") or "")
    if not DLC_ID.match(pid) or pid in OBSOLETE_DLC:
        return jsonify(error="Unknown add-on"), 400
    got, lost = dlc_get(pid, set())
    if pid in lost:
        return jsonify(error="The file for that add-on is not here. Run Setup again, or use Install add-on file."), 404
    return jsonify(ok=True, installed=[p for p in dlc_installed() if not p["hidden"]], also=[g for g in got if g != pid], missing=lost, restart=True)


@app.post("/api/dlc/remove")
def dlc_remove():
    pid = str((request.get_json(force=True, silent=True) or {}).get("id") or "")
    if DLC_ID.match(pid):
        folder = DLC_DIR / pid
        try:
            (folder / "dlc.json").unlink()  # first: it no longer counts as installed, whatever happens next
        except OSError:
            pass
        if not _rm(folder):
            dlc_pending_set(pid, True)  # a file is in use: it is deleted the next time the app starts
        dlc_drop_engines()
    return jsonify(ok=True, installed=[p for p in dlc_installed() if not p["hidden"]])


def dlc_drop_engines():
    """An engine add-on (the "voice" AI separation, 175 MB) that no installed add-on needs any more is removed too."""
    have = dlc_installed()
    needed = {r for p in have if not p["hidden"] for r in p["requires"]}
    for p in have:
        if p["hidden"] and p["id"] not in needed:
            if p["id"] == "voice":
                sep_stop()
            try:
                (DLC_DIR / p["id"] / "dlc.json").unlink()
            except OSError:
                pass
            if not _rm(DLC_DIR / p["id"]):
                dlc_pending_set(p["id"], True)


def _rm(path):
    """Delete a folder; True if it is really gone."""
    shutil.rmtree(path, ignore_errors=True)
    return not Path(path).exists()


DLC_PENDING = DLC_DIR / ".pending_remove"


def dlc_pending_set(pid, on):
    try:
        ids = set(DLC_PENDING.read_text(encoding="utf-8").split()) if DLC_PENDING.exists() else set()
        ids = (ids | {pid}) if on else (ids - {pid})
        DLC_DIR.mkdir(parents=True, exist_ok=True)
        DLC_PENDING.write_text("\n".join(sorted(ids)), encoding="utf-8")
    except OSError:
        pass


def dlc_cleanup():
    """At start (nothing is loaded yet): remove half-finished installs and add-ons that could not be deleted while in use."""
    for p in DLC_DIR.glob("*.installing"):
        _rm(p)
    moved = [new for old, new in (("intro", "visuals"), ("presets", "layout")) if (DLC_DIR / old).exists()]   # merged into another add-on: that one takes over
    for pid in OBSOLETE_DLC:
        if (DLC_DIR / pid).exists():
            _rm(DLC_DIR / pid)
    for pid in moved:
        if not (DLC_DIR / pid / "dlc.json").exists():
            try:
                dlc_get(pid, set())
            except Exception as e:  # noqa: BLE001
                print("add-on move:", e)
    try:
        ids = DLC_PENDING.read_text(encoding="utf-8").split() if DLC_PENDING.exists() else []
    except OSError:
        ids = []
    for pid in ids:
        if not DLC_ID.match(pid):
            continue
        if not (DLC_DIR / pid / "dlc.json").exists():  # still removed (not installed again meanwhile)
            _rm(DLC_DIR / pid)
        if not (DLC_DIR / pid).exists() or (DLC_DIR / pid / "dlc.json").exists():
            dlc_pending_set(pid, False)  # done (or it was installed again: leave it alone)


dlc_cleanup()


def dlc_ensure_all():
    """At start: an add-on that needs another one (and does not have it) gets it installed, so it just works."""
    try:
        for p in dlc_installed():
            dlc_ensure(p["id"])
    except Exception as e:  # noqa: BLE001
        print("add-on needs:", e)


dlc_ensure_all()


def dlc_autoupdate():
    """At start: an installed add-on whose newer version came with Setup (in <app folder>\\add-ons) is updated by itself."""
    import zipfile

    def ver(s):
        return tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", str(s or "0")))
    try:
        have = {p["id"]: p["version"] for p in dlc_installed()}
        seen_f = APP_DIR / "dlc_seen.json"   # new styles that came with an update are added once by themselves (removed later: they stay removed)
        try:
            seen = set(json.loads(seen_f.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            seen = set()
        for pid, path in bundled_addons().items():
            if pid not in have and pid in ("workshop",) and pid not in seen and "styles" in have:
                if not dlc_unpack(Path(path))[2]:
                    seen.add(pid)
                    seen_f.write_text(json.dumps(sorted(seen)), encoding="utf-8")
                    print("add-on added:", pid)
                continue
            if pid not in have:
                continue
            with zipfile.ZipFile(path) as z:
                new = json.loads(z.read("dlc.json").decode("utf-8")).get("version")
            if ver(new) > ver(have[pid]):
                err = dlc_unpack(Path(path))[2]
                print("add-on updated:" if not err else "add-on NOT updated (" + err + "):", pid, have[pid], "->", new)
    except Exception as e:  # noqa: BLE001
        print("add-on update:", e)


dlc_autoupdate()



# ======================================================================
#  Karaoke add-on: the singer is taken out of a song by AI models (UVR MDX-Net, run on this PC with sherpa-onnx; nothing is sent anywhere)
# ======================================================================
KAR_DIR = APP_DIR / "karaoke_cache"
kar_jobs = {}
kar_lock = threading.Lock()
KAR_MINUS_OK = re.compile(r"instrumental|karaoke|minus ?one|backing track|no vocals?|without vocals?|off vocal|vocals? (removed|off)", re.I)
KAR_MINUS_BAD = re.compile(r"cover|live|remix|piano|guitar|nightcore|8d|slowed|sped|reverb|acoustic|tutorial|lesson|reaction|medley|mashup|extended|1 hour|loop", re.I)
KAR_SR = 11025


def kar_find_minus(title, artist, dur):
    """YouTube videos that are the same song without the singer (instrumental / karaoke / minus one), best guesses first."""
    a, t = clean_song_title(title, artist)
    if not t:
        return []
    words = [w for w in re.findall(r"[\w']+", t.lower()) if len(w) > 2]
    seen, found = set(), []
    for q in (f"{a} {t} instrumental", f"{a} {t} karaoke version", f"{t} {a} no vocals", f"{t} instrumental", f"{a} {t} minus one", f"{a} {t} backing track"):
        try:
            with yt_dlp.YoutubeDL(FLAT) as ydl:
                res = ydl.extract_info(f"ytsearch10:{q}", download=False)
        except Exception:  # noqa: BLE001
            continue
        for e in (res.get("entries") or []):
            if not e or not e.get("id") or e["id"] in seen:
                continue
            seen.add(e["id"])
            ti = e.get("title") or ""
            d = e.get("duration") or 0
            if not KAR_MINUS_OK.search(ti) or KAR_MINUS_BAD.search(re.sub(KAR_MINUS_OK, " ", ti)):
                continue
            if d and dur and not (dur * .5 < d < dur * 1.4):   # (a music video often has an intro, the instrumental is then shorter)
                continue
            tl = ti.lower()
            hit = sum(1 for w in words if w in tl)
            if words and hit < max(1, int(len(words) * .5)):
                continue
            score = hit / max(1, len(words)) * 2 + (1 if re.search(r"instrumental", ti, re.I) else 0) \
                - (abs(d - dur) / max(dur, 1) * .3 if d and dur else .1) - (.5 if re.search(r"karaoke", ti, re.I) else 0) \
                - (1 if re.search(r"vocals", re.sub(r"no vocals?|without vocals?|vocals? (removed|off)", "", ti, flags=re.I), re.I) else 0)
            found.append((score, e["id"], ti))
    found.sort(reverse=True)
    return found[:10]


def kar_mono(np, path):
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(KAR_SR), "-f", "f32le", "pipe:1"],
                       capture_output=True, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    return np.frombuffer(p.stdout, dtype=np.float32)


def kar_flux(np, x):
    """How loud each part of the sound is over time (24 bands), with the slow changes taken out: a fingerprint of the rhythm and notes
    that survives a different mix and EQ."""
    n, hop = 1024, 512
    m = (len(x) - n) // hop
    if m < 100:
        return np.zeros((1, 1), dtype=np.float32)
    idx = np.arange(n)[None, :] + hop * np.arange(m)[:, None]
    S = np.abs(np.fft.rfft(x[idx] * np.hanning(n).astype(np.float32), axis=1)) ** 2
    edges = np.unique(np.geomspace(6, 330, 25).astype(int))
    L = np.log(np.stack([S[:, a:b].sum(1) for a, b in zip(edges[:-1], edges[1:])], 1) + 1e-6)
    k = np.ones(40) / 40
    L = L - np.stack([np.convolve(L[:, j], k, "same") for j in range(L.shape[1])], 1)
    return (L / (L.std(0) + 1e-9)).astype(np.float32)


def kar_xcorr(np, a, b):
    """c[k] = sum a[i] * b[i + k] for every shift k (a, b real arrays); k runs from -(len(a)-1) to len(b)-1."""
    n = len(a) + len(b) - 1
    N = 1 << (n - 1).bit_length()
    c = np.fft.irfft(np.conj(np.fft.rfft(a, N)) * np.fft.rfft(b, N), N)
    return np.concatenate([c[N - (len(a) - 1):], c[:len(b)]]), -(len(a) - 1)


def kar_align(np, o, i):
    """Where the instrumental sits against the song. Returns (offset_seconds, drift, quality, gain, covered_from, covered_to) or a text saying why not.
    orig[t] ~ inst[t*(1+drift) + offset]. Coarse by a fingerprint of the whole song (the best few guesses), fine by the low part of the waveform in
    many short windows. Some videos have an intro or a different ending: then only the part that really matches counts."""
    sr = KAR_SR
    fo, fi = kar_flux(np, o), kar_flux(np, i)
    if fo.shape[0] < 100 or fi.shape[0] < 100:
        return "too short"
    c = None
    for j in range(fo.shape[1]):
        cj, k0 = kar_xcorr(np, fo[:, j], fi[:, j])
        c = cj if c is None else c + cj
    mid = -k0   # (anywhere in the whole video: no limit on how far the instrumental is shifted)
    lo, hi = 0, len(c)
    seg = c[lo:hi].copy()
    conf = float(seg.max() / (seg.std() + 1e-9))
    guesses = []   # the three best, at least 2 s apart (a loop-based song matches itself at many shifts)
    for _ in range(6):
        pk = int(np.argmax(seg))
        guesses.append((lo + pk - mid) * 512 / sr)
        seg[max(0, pk - 43):pk + 44] = -1e9
    def lp(x):
        return np.convolve(x, np.ones(16, dtype=np.float32) / 16, mode="same")
    ol, il = lp(o), lp(i)
    W = 4 * sr
    M = int(.5 * sr)
    e = np.concatenate([[0], np.cumsum(il.astype(np.float64) ** 2)])
    wins = [int(s_ * sr) for s_ in np.arange(1, len(o) / sr - 5, 5)]
    best = None
    for g0 in guesses:
        last, pts = g0, []
        for a0 in wins:
            b0 = int(a0 + last * sr) - M
            if b0 < 0 or b0 + W + 2 * M > len(il):
                continue
            a = ol[a0:a0 + W]
            bb = il[b0:b0 + W + 2 * M]
            cc, kk0 = kar_xcorr(np, a, bb)
            cc = cc[-kk0:-kk0 + 2 * M + 1]
            eng = np.sqrt(np.maximum(e[b0 + W:b0 + W + 2 * M + 1] - e[b0:b0 + 2 * M + 1], 1e-9)) * (np.linalg.norm(a) + 1e-9)
            nc = cc / eng
            j = int(np.argmax(nc))
            if nc[j] < .25:
                continue
            last = (b0 + j - a0) / sr
            bs = bb[j:j + W]
            pts.append((a0 / sr, last, float(nc[j]), float(np.dot(a, bs) / (np.dot(bs, bs) + 1e-9))))
        if len(pts) >= 3:
            ts = np.array([p[0] for p in pts]); offs = np.array([p[1] for p in pts])
            for _ in range(2):
                bq, aq = np.polyfit(ts, offs, 1)
                keep = np.abs(offs - (aq + bq * ts)) < .04
                if keep.sum() < 3:
                    break
                pts = [p for p, k_ in zip(pts, keep) if k_]
                ts, offs = ts[keep], offs[keep]
            else:
                pass
            if len(pts) >= 3:
                tot = sum(p[2] for p in pts) / (1 + abs(g0) / 30)   # (a song made of loops fits itself at many shifts: the smallest shift is the likely one)
                if not best or tot > best[0]:
                    best = (tot, pts)
    if not best:
        return "no steady match (coarse %.1f)" % conf
    pts = best[1]
    need = max(3, int(len(wins) * .12))
    if len(pts) < need:
        return "only %d of %d parts match" % (len(pts), len(wins))
    ts = np.array([p[0] for p in pts]); offs = np.array([p[1] for p in pts])
    b, a = np.polyfit(ts, offs, 1)
    if abs(b) > .04:
        return "tempo differs too much"
    if abs(b) * len(o) / sr < .02:   # too small to matter: one shift
        b, a = 0.0, float(np.median(offs))
    q = float(np.median([p[2] for p in pts]))
    if q < .25:
        return "a different recording (match %.2f)" % q
    gain = float(np.clip(np.median([p[3] for p in pts]), .5, 2.0))
    return a, b, q, gain, float(ts.min()), float(ts.max() + 4)


def kar_try_minus(np, job, root, x, title, artist):
    """The 'minus' way: find an instrumental of this song on YouTube, line it up with the song. Returns the aligned stereo (like x) or None."""
    dur = x.shape[1] / 44100
    job["step"] = "Looking for an instrumental version on YouTube…"
    cands = kar_find_minus(title, artist, dur)
    if not cands:
        job["note"] = "no instrumental version found"
        return None
    o = np.ascontiguousarray(x.mean(0)[::4], dtype=np.float32)   # 44100 -> 11025
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    best = None
    why = []
    for n_, (score, vid, ti) in enumerate(cands[:10]):
        tmp = KAR_DIR / (uuid.uuid4().hex[:8] + ".min")
        try:
            job["step"] = f"Trying: {ti[:60]}"
            with urllib.request.urlopen(root + "api/proxy/" + vid, timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            i = kar_mono(np, tmp)
            al = kar_align(np, o, i)
            if isinstance(al, str):
                why.append(ti[:40] + ": " + al)
                continue
            val = al[2] * al[2] * min(1.0, (al[5] - al[4]) / (len(o) / KAR_SR)) / (1 + abs(al[0]) / 30)   # (how well it matches) x (how much of the song it covers), a big shift counts less
            if not best or val > best[3]:
                p = subprocess.run([FFMPEG, "-v", "error", "-i", str(tmp), "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "pipe:1"],
                                   capture_output=True, timeout=300, creationflags=flags)
                s = np.frombuffer(p.stdout, dtype=np.float32)
                s = np.ascontiguousarray(s[:len(s) // 2 * 2].reshape(-1, 2).T)
                best = (s, al, ti, val)
            if val > .3:
                break
        except Exception:  # noqa: BLE001
            continue
        finally:
            tmp.unlink(missing_ok=True)
    if not best:
        job["note"] = "no instrumental version matched the song: " + "; ".join(why)[:600]
        return None
    s, (off, drift, q, gain, c0, c1), ti, _val = best
    n = x.shape[1]
    t = (np.arange(n, dtype=np.float64) * (1 + drift) + off * 44100)   # where in the instrumental each moment of the song is
    ok = (t >= 0) & (t <= s.shape[1] - 1)
    out = np.zeros((2, n), dtype=np.float32)
    i0 = np.floor(np.where(ok, t, 0)).astype(np.int64)
    fr = (np.where(ok, t, 0) - i0).astype(np.float32)
    i1 = np.minimum(i0 + 1, s.shape[1] - 1)
    for ch in range(2):
        v = s[ch if ch < s.shape[0] else 0]
        out[ch] = np.where(ok, v[i0] * (1 - fr) + v[i1] * fr, 0) * gain
    job["note"] = f"Instrumental: {ti[:70]} (match {q:.2f}, shift {off:+.2f}s" + ("" if c1 - c0 > len(o) / KAR_SR * .85 else f", it matches {int(c0 // 60)}:{int(c0 % 60):02d} to {int(c1 // 60)}:{int(c1 % 60):02d} of the video") + ")"
    return out


def _med(np, A, k, axis):
    """Median filter along one axis (frames or bins), a few columns at a time so it stays light on memory."""
    pad = k // 2
    if axis == 0:
        P = np.pad(A, ((pad, pad), (0, 0)), mode="edge")
        out = np.empty_like(A)
        for j in range(0, A.shape[1], 48):
            out[:, j:j + 48] = np.median(np.stack([P[s:s + A.shape[0], j:j + 48] for s in range(k)], 0), axis=0)
        return out
    P = np.pad(A, ((0, 0), (pad, pad)), mode="edge")
    out = np.empty_like(A)
    for i in range(0, A.shape[0], 1024):
        blk = P[i:i + 1024]
        out[i:i + 1024] = np.median(np.stack([blk[:, s:s + A.shape[1]] for s in range(k)], 0), axis=0)
    return out


def kar_dsp(np, x, job=None):
    """The singer taken out by the app itself (no internet, no AI model): a voice is in the middle of the stereo picture, it is made of long held
    sounds (a drum hit is short), and it lives between about 150 Hz and 7 kHz. That part of the middle is taken away from both sides, so the
    drums, the bass and everything panned to the sides stay. It is not a studio instrumental: some echo of the voice can remain."""
    n_fft, hop = 2048, 1024
    n = x.shape[1]
    win = np.sqrt(np.hanning(n_fft + 1)[:-1]).astype(np.float32)   # sqrt-hann: analysis and synthesis windows add up to 1
    pad = n_fft
    xp = np.pad(x, ((0, 0), (pad, pad + n_fft)))
    frames = (xp.shape[1] - n_fft) // hop + 1
    idx = np.arange(n_fft)[None, :] + hop * np.arange(frames)[:, None]
    if job is not None:
        job["step"] = "Listening to the voice…"
    S = [np.fft.rfft(xp[c][idx] * win, axis=1).astype(np.complex64) for c in (0, 1)]
    C = (S[0] + S[1]) * .5
    cm = np.abs(C)
    cen = np.clip(1 - np.abs(S[0] - S[1]) / (np.abs(S[0]) + np.abs(S[1]) + 1e-6), 0, 1)   # 1 = exactly in the middle, 0 = only on one side
    if job is not None:
        job["step"] = "Telling the voice from the drums…"
    H = _med(np, cm, 17, 0)   # long sounds
    Pc = _med(np, cm, 17, 1)   # short hits
    hp = (H * H) / (H * H + Pc * Pc + 1e-9)
    freqs = np.fft.rfftfreq(n_fft, 1 / 44100.0)
    band = np.clip((freqs - 120) / 120, 0, 1) * np.clip((9000 - freqs) / 2500, 0, 1)   # fades in above 120 Hz and out above 6.5 kHz
    mask = (hp ** 1.2) * (cen ** 2) * band[None, :]
    mask = np.clip(mask * 1.15, 0, 1).astype(np.float32)
    if job is not None:
        job["step"] = "Taking the voice out…"
    out = np.zeros((2, xp.shape[1] + n_fft), dtype=np.float32)
    norm = np.zeros(xp.shape[1] + n_fft, dtype=np.float32)
    for c in (0, 1):
        Y = S[c] - mask * C
        y = np.fft.irfft(Y, n_fft, axis=1).astype(np.float32) * win
        for s in range(0, frames, 2048):   # (overlap-add in pieces)
            blk = y[s:s + 2048]
            for k in range(blk.shape[0]):
                a = (s + k) * hop
                out[c, a:a + n_fft] += blk[k]
    w2 = (win ** 2)
    for k in range(frames):
        norm[k * hop:k * hop + n_fft] += w2
    out = out[:, :xp.shape[1]] / np.maximum(norm[:xp.shape[1]], 1e-3)
    return np.ascontiguousarray(out[:, pad:pad + n], dtype=np.float32)

def kar_run(job_id, vid, local, root, title="", artist="", auto=False):
    import wave
    job = kar_jobs[job_id]
    tmp = KAR_DIR / (job_id + ".src")
    try:
        KAR_DIR.mkdir(parents=True, exist_ok=True)
        for old in KAR_DIR.glob("*"):   # yesterday's files
            if time.time() - old.stat().st_mtime > 3600:
                old.unlink(missing_ok=True)
        import numpy as np
        if not FFMPEG:
            raise RuntimeError("ffmpeg is missing")
        if local:
            src = MUSIC_DIR / Path(local).name
            if not src.is_file():
                raise RuntimeError("That saved song was not found")
        else:
            job["step"] = "Loading the song…"
            with urllib.request.urlopen(root + "api/proxy/" + vid, timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            src = tmp
        job["step"] = "Listening to the song…"
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        p = subprocess.run([FFMPEG, "-v", "error", "-i", str(src), "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", "pipe:1"],
                           capture_output=True, timeout=600, creationflags=flags)
        if p.returncode != 0 or len(p.stdout) < 44100 * 8:
            raise RuntimeError("Could not read this song")
        x = np.ascontiguousarray(np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).T)
        sr_out = 44100
        acc = None
        job["eta"] = 60
        job["t0"] = time.time()
        if title and not auto:   # first the best quality: a real instrumental from YouTube
            acc = kar_try_minus(np, job, root, x, title, artist)
        if acc is None and sep_available():   # none found (or you asked for the automatic one): the AI voice separation on this PC
            job["eta"] = 25
            job["t0"] = time.time()
            sp = sep_wait(("local:" + Path(local).name) if local else vid, job)
            if sp is not None:
                acc = sp[1]
                job["note"] = "Made by the AI voice separation on this PC." + ((" " + job["note"]) if job.get("note") and not auto else "")
        if acc is None:   # no AI separation: the app takes the voice out with a simple filter
            job["eta"] = 40
            job["t0"] = time.time()
            acc = kar_dsp(np, x, job)
            job["note"] = "Made automatically from the song itself (not a studio instrumental, so a little of the voice or its echo can remain)." + ((" " + job["note"]) if job.get("note") and not auto else "")
        n = min(acc.shape[1], x.shape[1])
        acc = np.ascontiguousarray(acc[:, :n], dtype=np.float32)
        orig = np.ascontiguousarray(x[:, :n], dtype=np.float32)   # the song as it was, cut the same way: the page can switch between the two without a jump
        peak = max(float(np.abs(acc).max()), float(np.abs(orig).max()), 1e-6)
        g = min(1.0, .9 / peak)   # one level change for both, so they stay equally loud
        f = np.linspace(0, 1, min(441, n // 2), dtype=np.float32)   # a 10 ms fade at both ends (no clicks)
        for arr in (acc, orig):
            arr *= g
            arr[:, :len(f)] *= f
            arr[:, n - len(f):] *= f[::-1]
        for arr, name in ((acc, job_id + ".wav"), (orig, job_id + ".orig.wav")):
            pcm = (np.clip(arr.T, -1, 1) * 32767).astype("<i2").tobytes()
            with wave.open(str(KAR_DIR / name), "wb") as w:
                w.setnchannels(arr.shape[0]); w.setsampwidth(2); w.setframerate(sr_out); w.writeframes(pcm)
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001
        job["status"] = "error"
        job["error"] = str(e)[:700]
    finally:
        tmp.unlink(missing_ok=True)


@app.post("/api/karaoke/separate")
def kar_separate():
    d = request.get_json(force=True, silent=True) or {}
    vid, local = str(d.get("id") or ""), str(d.get("local") or "")
    if not local and not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    job_id = uuid.uuid4().hex[:10]
    with kar_lock:
        kar_jobs[job_id] = {"status": "working", "step": "Starting…", "error": ""}
        while len(kar_jobs) > 20:
            kar_jobs.pop(next(iter(kar_jobs)))
    threading.Thread(target=kar_run, args=(job_id, vid, local, request.url_root, str(d.get("title") or "")[:200], str(d.get("artist") or "")[:100], bool(d.get("auto"))), daemon=True).start()
    return jsonify(id=job_id)


@app.get("/api/karaoke/job/<job_id>")
def kar_job(job_id):
    j = kar_jobs.get(job_id)
    return jsonify(j) if j else (jsonify(status="error", error="unknown job"), 404)


@app.get("/api/karaoke/file/<job_id>")
def kar_file(job_id):
    if not re.fullmatch(r"[0-9a-f]{10}", job_id):
        abort(404)
    name = job_id + (".orig.wav" if request.args.get("orig") else ".wav")
    return send_from_directory(KAR_DIR, name, mimetype="audio/wav", max_age=0)


# ======================================================================
#  Voice separation (UVR MDX-Net vocal model, run on this PC by the "sep" worker: on the graphics card through DirectML when there is one).
#  The worker is a separate program (Python 3.12 + onnxruntime, sepworker.py), started once and kept running. The result of every song,
#  the voice and the music without the voice, is kept in <app folder>\sep_cache (Opus), so the second time is instant.
# ======================================================================
SEP_DIR = APP_DIR / "sep_cache"
SEP_MODEL = "UVR-MDX-NET-Voc_FT.onnx"
sep_jobs = {}          # key -> {"status": "working"|"done"|"error", "p": 0..1, "step", "error"}
sep_lock = threading.Lock()
sep_queue = []         # keys waiting, the first is next
sep_cv = threading.Condition(sep_lock)
_sep_proc = {"p": None, "device": "", "last": 0.0, "align": False}
_sep_lock = threading.Lock()


def sep_name(key):
    if key.startswith("local:"):
        import hashlib
        return "L" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:20]
    return key


def sep_files(key):
    n = sep_name(key)
    return SEP_DIR / (n + ".voc.ogg"), SEP_DIR / (n + ".inst.ogg")


def sep_worker_cmd():
    """How to start the worker of the hidden "voice" add-on (dlc\\voice, installed with Karaoke / Mashup),
    or (from source) sepworker.py with the Python 3.12 environment."""
    d = DLC_DIR / "voice"
    if (d / "py" / "python.exe").is_file() and (d / "dlc.json").is_file():   # the official, signed Python with the readable sepworker.py
        return [str(d / "py" / "python.exe"), "-I", str(d / "sepworker.py")], d
    if (d / "sep.exe").is_file() and (d / "dlc.json").is_file():   # (the engine of versions before 1.14.210)
        return [str(d / "sep.exe")], d
    py = APP_DIR / ".venv312" / "Scripts" / "python.exe"
    if py.is_file() and (APP_DIR / "sepworker.py").is_file():
        return [str(py), "-I", str(APP_DIR / "sepworker.py")], APP_DIR
    return None, None


def sep_model_path(base):
    for d in (base / "models", APP_DIR / "models"):
        if (d / SEP_MODEL).is_file():
            return d / SEP_MODEL
    return None


def sep_available():
    cmd, base = sep_worker_cmd()
    return bool(cmd and sep_model_path(base) and FFMPEG)


def _sep_start_worker():
    p = _sep_proc["p"]
    if p and p.poll() is None:
        return p
    cmd, base = sep_worker_cmd()
    model = sep_model_path(base) if cmd else None
    if not cmd or not model:
        raise RuntimeError("The voice separation is not installed")
    p = subprocess.Popen(cmd + [str(model)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                         bufsize=1, cwd=str(base), creationflags=(subprocess.CREATE_NO_WINDOW | 0x00004000) if os.name == "nt" else 0)   # (below normal priority: the separation never makes the app stutter)
    first = json.loads(p.stdout.readline() or "{}")
    if not first.get("ready"):
        p.kill()
        raise RuntimeError(first.get("error") or "The voice separation did not start")
    _sep_proc.update(p=p, device=first.get("device", ""), align=bool(first.get("align")), hear=bool(first.get("hear")), warm=bool(first.get("warm")), warmed=None, hear_gpu=bool(first.get("hear_gpu")), song=bool(first.get("song")))
    return p


def sep_stop():
    """Close the worker (before its add-on is removed or updated)."""
    p = _sep_proc.get("p")
    _sep_proc["p"] = None
    if p and p.poll() is None:
        try:
            p.kill()
            p.wait(5)
        except Exception:  # noqa: BLE001
            pass


def _sep_idle():   # the worker holds the model in the graphics card's memory: let it go after five quiet minutes (loading it for every song took 4 s)
    while True:
        time.sleep(20)
        p = _sep_proc["p"]
        if p and p.poll() is None and not sep_queue and time.time() - _sep_proc["last"] > 300:
            try:
                p.stdin.close()
                p.wait(5)
            except Exception:  # noqa: BLE001
                p.kill()
            _sep_proc["p"] = None


def sep_run(key):
    job = sep_jobs[key]
    tmp_in = SEP_DIR / (sep_name(key) + ".in.f32")
    tmp_v = SEP_DIR / (sep_name(key) + ".v.f32")
    tmp_i = SEP_DIR / (sep_name(key) + ".i.f32")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        job.update(step="Loading the song…", p=0.02)
        for go in (0, 1):
            pre, src = _loud_src(key)
            r = subprocess.run([FFMPEG, "-nostdin", "-v", "error", "-y"] + pre + ["-i", src, "-vn", "-ac", "2", "-ar", "44100", "-f", "f32le", str(tmp_in)],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=300, creationflags=flags)
            if r.returncode == 0 or go or key.startswith("local:"):
                break
            stream_cache.pop(key, None)   # (the kept link is no longer good: a new one is asked for, once)
        if r.returncode != 0 or not tmp_in.is_file() or tmp_in.stat().st_size < 44100 * 8 * 3:
            raise RuntimeError("Could not load this song")
        job.update(step="Starting the voice separation…", p=0.15)
        p = _sep_start_worker()
        job["device"] = _sep_proc["device"]
        job["step"] = "Separating the voice on the graphics card" if job["device"] == "gpu" else "Separating the voice on the processor (no graphics card found, this is slower)"
        sep_warm([])   # (the big speech model is read from the disk meanwhile)
        ly_mix_turn(key, tmp_in)
        with _sep_lock:   # (one job at a time talks to the worker: separation or word alignment)
            p.stdin.write(json.dumps({"in": str(tmp_in), "out": str(tmp_v)}) + "\n")
            p.stdin.flush()
            while True:
                line = p.stdout.readline()
                if not line:
                    _sep_proc["p"] = None
                    raise RuntimeError("The voice separation stopped")
                m = json.loads(line)
                if "p" in m:
                    job["p"] = 0.15 + 0.75 * float(m["p"])
                elif m.get("ok"):
                    break
                else:
                    raise RuntimeError(m.get("error") or "The voice separation failed")
        _sep_proc["last"] = time.time()
        job.update(step="Saving…", p=0.92)
        import numpy as np
        x = np.fromfile(tmp_in, dtype=np.float32)
        v = np.fromfile(tmp_v, dtype=np.float32)
        n = min(len(x), len(v))
        (x[:n] - v[:n]).tofile(tmp_i)
        del x, v
        voc, inst = sep_files(key)
        encs = [subprocess.Popen([FFMPEG, "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", "44100", "-ac", "2", "-i", str(a), "-c:a", "libopus", "-b:a", "160k", "-compression_level", "4", str(b) + ".part.ogg"],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags) for a, b in ((tmp_v, voc), (tmp_i, inst))]
        for e in encs:
            if e.wait(60) != 0:
                raise RuntimeError("Could not save the result")
        for b in (voc, inst):
            os.replace(str(b) + ".part.ogg", b)
        job.update(status="done", p=1.0, step="Ready")
    except Exception as e:  # noqa: BLE001
        job.update(status="error", error=str(e)[:300])
    finally:
        for f in (tmp_in, tmp_v, tmp_i, Path(str(tmp_in) + ".ask")):
            try:
                f.unlink(missing_ok=True)
            except OSError:   # (still being read)
                pass


def _sep_loop():
    while True:
        with sep_cv:
            while not sep_queue:
                sep_cv.wait()
            key = sep_queue.pop(0)
        sep_run(key)
        ly_turn(key)
        try:   # which recording this voice is from
            if sep_files(key)[0].is_file():
                (SEP_DIR / (sep_name(key) + ".src.json")).write_text(json.dumps({"src": alt_cache.get(key, key)}), encoding="utf-8")
        except OSError:
            pass
        try:   # keep the cache at about 60 songs
            files = sorted(SEP_DIR.glob("*.ogg"), key=lambda f: f.stat().st_mtime)
            for f in files[:-120]:
                f.unlink(missing_ok=True)
        except OSError:
            pass


_al_now = {"n": 0, "keys": {}}   # how many songs are having their words placed, and when each one last was


def ly_turn(key):
    """A song is ready: its words are placed before the next song in the queue takes the graphics card (it used to be the other way round:
    the lyrics stood at 92 % for as long as the next song took)."""
    t0 = time.time()
    while sep_queue and time.time() - t0 < 45 and (_al_now["n"] > 0 or time.time() - t0 < 1.5 and _al_now["keys"].get(key, 0) < t0):
        time.sleep(.05)


def sep_drop(key):
    """The separated voice and everything timed with it are of another recording than the one that plays: gone, to be made anew."""
    for ext in (".voc.ogg", ".inst.ogg", ".hear.json", ".src.json"):
        try:
            (SEP_DIR / (sep_name(key) + ext)).unlink(missing_ok=True)
        except OSError:
            pass
    sep_jobs.pop(key, None)
    _ly_voice.pop(key, None)
    for k in [k for k in list(LYAL_CACHE) if k.startswith(key + "|")]:
        LYAL_CACHE.pop(k, None)


def sep_check(key):
    if key not in alt_cache or not sep_files(key)[0].is_file():
        return
    try:
        src = json.loads((SEP_DIR / (sep_name(key) + ".src.json")).read_text(encoding="utf-8")).get("src")
    except (OSError, ValueError, AttributeError):
        src = ""
    if src != alt_cache[key]:
        sep_drop(key)


@app.get("/api/sepenv/<path:key>")
def sep_env(key):
    """The loudness of the recording the voice was taken from, every 0.02 s: the page holds it against what it hears itself playing."""
    if not _sep_key_ok(key):
        abort(404)
    voc, inst = sep_files(key)
    if not voc.is_file() or not inst.is_file():
        return jsonify(ok=False)
    import numpy as np
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(voc), "-i", str(inst), "-filter_complex", "amix=inputs=2:normalize=0", "-ac", "1", "-ar", "8000", "-f", "f32le", "pipe:1"],
                       capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    x = np.frombuffer(p.stdout, dtype=np.float32)
    x = x[: len(x) // 160 * 160].reshape(-1, 160)
    e = np.clip(20 * np.log10(np.sqrt(np.mean(x * x, axis=1)) + 1e-5) + 100, 0, 110).astype(np.uint8)
    return jsonify(ok=True, hop=.02, env=base64.b64encode(e.tobytes()).decode("ascii"))




_redone = set()


@app.post("/api/sepredo/<path:key>")
def sep_redo(key):
    """The page heard that another recording plays than the one the voice is from: it is separated again, once."""
    if not _sep_key_ok(key):
        return jsonify(error="bad id"), 400
    if key in _redone:
        return jsonify(ok=False, done=True)
    _redone.add(key)
    sep_drop(key)
    return jsonify(ok=True, **sep_request(key, first=True))


def sep_request(key, first=False):
    """The state of a song's separation; starts it when it is not done yet (first=True: before the others waiting)."""
    sep_check(key)
    voc, inst = sep_files(key)
    if voc.is_file() and inst.is_file():
        return {"status": "done", "p": 1.0}
    with sep_cv:
        j = sep_jobs.get(key)
        if j and j["status"] == "working":
            if first and key in sep_queue and sep_queue[0] != key:
                sep_queue.remove(key)
                sep_queue.insert(0, key)
            return dict(j)
        if not sep_available():
            return {"status": "error", "error": "The voice separation is not installed"}
        SEP_DIR.mkdir(parents=True, exist_ok=True)
        sep_jobs[key] = {"status": "working", "p": 0.0, "step": "Waiting…", "error": ""}
        if first:
            sep_queue.insert(0, key)
        else:
            sep_queue.append(key)
        if not _sep_proc.get("thread"):
            _sep_proc["thread"] = True
            threading.Thread(target=_sep_loop, daemon=True).start()
            threading.Thread(target=_sep_idle, daemon=True).start()
        sep_cv.notify()
        return dict(sep_jobs[key])


def _sep_key_ok(key):
    return bool(VID_RE.match(key) or (key.startswith("local:") and len(key) < 400 and "/" not in key[6:] and "\\" not in key[6:]))


@app.route("/api/sep/<path:key>", methods=["GET", "POST"])
def sep_route(key):
    part = None
    for p_ in ("/voc", "/inst"):
        if key.endswith(p_):
            key, part = key[: -len(p_)], p_[1:]
    if not _sep_key_ok(key):
        return jsonify(error="bad id"), 400
    if part:
        f = sep_files(key)[0 if part == "voc" else 1]
        if not f.is_file():
            abort(404)
        return send_from_directory(SEP_DIR, f.name, mimetype="audio/ogg", conditional=True)
    if request.method == "POST":
        return jsonify(sep_request(key, first=bool(request.args.get("now"))))
    sep_check(key)
    voc, inst = sep_files(key)
    if voc.is_file() and inst.is_file():
        return jsonify(status="done", p=1.0)
    j = sep_jobs.get(key)
    return jsonify(dict(j) if j else {"status": "none", "available": sep_available()})


# ---------- lyrics timing from the voice itself: when the voice of a song has been separated, the words are placed where it is sung ----------
LY_VOWELS = re.compile(r"[aeiouyàáâäãåèéêëìíîïòóôöõùúûüаеєиіїоуюяыэё]+", re.I)
LY_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")


def ly_units(text):
    """The pieces of a line that light up one by one: words, or single signs where a script is written without spaces."""
    if " " not in text.strip() and LY_CJK.search(text):
        return [ch for ch in text.strip() if ch.strip()], True
    return text.split(), False


def ly_weight(word):
    return max(1, len(LY_VOWELS.findall(word)) + len(LY_CJK.findall(word))) + .35


def line_shift(db, lines, hop=.02, reach=6.0, prob=None):
    """How far the whole text is off this recording (another version, a longer intro): where the singing the lines
    describe (each line sung for about its syllables) overlaps best with where the separated voice is heard.
    Tested on 58 songs against YouTube's own word stamps: right within 0.3 s for 76% of them (50% without it)."""
    import numpy as np
    db = np.asarray(db, dtype=np.float32)
    n = len(db)
    if n < 500:
        return 0.0
    v = (db > float(np.percentile(db, 95)) - 18).astype(np.float32)
    v -= v.mean()
    rr = []
    for i, l in enumerate(lines[:-1]):
        if l.get("gap"):
            continue
        room, s = float(lines[i + 1]["t"]) - float(l["t"]), sum(ly_weight(w) - .35 for w in ly_units(l.get("x", ""))[0])
        if .4 < room < 7 and s > 1:
            rr.append(room / s)
    rr.sort()
    pace = max(.14, min(.45, rr[int(len(rr) * .35)])) if len(rr) > 3 else .28
    s = np.zeros(n, np.float32)
    for i, l in enumerate(lines):
        if l.get("gap"):
            continue
        t0 = float(l["t"])
        nx = float(lines[i + 1]["t"]) if i + 1 < len(lines) else t0 + 6
        dur = min(nx - t0, sum(ly_weight(w) - .35 for w in ly_units(l.get("x", ""))[0]) * pace * 1.1 + .2)
        a, b = int(t0 / hop), int((t0 + dur) / hop)
        if b > 0 and a < n:
            s[max(0, a):min(n, b)] = 1
    s -= s.mean()
    K = int(reach / hop)
    sc = np.array([float(np.dot(s[:n - k], v[k:])) if k >= 0 else float(np.dot(s[-k:], v[:n + k])) for k in range(-K, K + 1)])
    # Lines come every few seconds, so the overlap alone can lock onto the next line (See You Again: +2.48 s, truth -1.2 s).
    # A second clue: a line begins where the voice comes in after a rest. Both curves, scaled alike, plus a small pull
    # towards no move. On 54 songs + See You Again: right within 0.3 s for 82% (overlap alone 67%), within 0.6 s for 91%.
    grid = (np.arange(-K, K + 1) * hop)
    ent = _entry_refine(db, lines, 0.0, hop, win=reach, curve=True)
    if ent is None:
        ent = np.zeros(len(grid))

    def scaled(x):
        m = float(np.median(x))
        return (x - m) / (float(x.max()) - m + 1e-9)
    tot = .5 * scaled(sc) + .5 * scaled(ent[:len(grid)]) - .3 * np.abs(grid) / reach
    if prob is not None and len(prob) >= n:   # the word-start model: lines begin on word starts
        pm = np.maximum.reduce([np.roll(np.asarray(prob[:n], dtype=np.float32), k) for k in (-2, -1, 0, 1, 2)])
        ks = np.array([int(round(float(l["t"]) / hop)) for l in lines if not l.get("gap")])
        cp = np.array([float(pm[np.clip(ks + k, 0, n - 1)][(ks + k >= 0) & (ks + k < n)].sum()) for k in range(-K, K + 1)])
        tot = tot + float(os.environ.get('MM_LSW', '1')) * scaled(cp)
    k = int(np.argmax(tot))
    return 0.0 if abs(k - K) * hop < .04 else round(float(grid[k]), 2)


def _entry_refine(db, lines, around, hop=.02, win=.9, curve=False):
    """A line begins where the voice comes in after a rest, so every line votes for the nearest such entries within
    `win` of `around`. Returns the best move, or with curve=True the votes for every move (step `hop`)."""
    import numpy as np
    top = float(np.percentile(db, 95))
    on = db > min(top - 12, max(top - 26, float(np.percentile(db, 10)) + 10))

    def runs(m):
        d = np.diff(np.concatenate(([0], m.astype(np.int8), [0])))
        return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))
    for a, b in runs(~on):   # (a breath is not a rest, a click is not a voice)
        if b - a < 8 and a and b < len(on):
            on[a:b] = True
    for a, b in runs(on):
        if b - a < 4:
            on[a:b] = False
    ent, prev = [], -9
    for a, b in runs(on):
        if (a - prev) * hop >= .12:
            ent.append(a * hop)
        prev = b
    if not ent:
        return None if curve else round(around, 2)
    ent = np.array(ent)
    w = int(round(win / hop))
    grid = around + np.arange(-w, w + 1) * hop
    sc = np.zeros(len(grid))
    for l in lines:
        if l.get("gap"):
            continue
        t = float(l["t"])
        d = ent[(ent > t + around - win - .3) & (ent < t + around + win + .3)] - t
        if len(d):
            sc += np.exp(-((grid[:, None] - d[None, :]) / .09) ** 2).max(1)
    if curve:
        return sc
    if not sc.any():
        return round(around, 2)
    return round(float(grid[int(np.argmax(sc))]), 2)


def _snap_words(est, ons, reach=.32, keep=.11):
    """Words after the first go to voice onsets all together, in order (each onset at most once), not one by one to the nearest:
    a word whose nearest onset was taken by its neighbour no longer lands on the same spot. Cost = distance to the estimate;
    a word may also stay where it was estimated (cost `keep`). Dynamic programming over (word, onset)."""
    m, K = len(est), len(ons)
    if m < 2 or not K:
        return list(est)
    INF = 1e9
    # best[k]: lowest cost so far with the last placed word on onset k-1 (k = 0: no onset used yet)
    best = [0.0] + [INF] * K
    back = []
    for j in range(1, m):
        e, nb, bk = est[j], [INF] * (K + 1), [None] * (K + 1)
        run_min, run_arg = INF, 0
        for k in range(K + 1):   # stay at the estimate: the last used onset stays k
            if best[k] + keep < nb[k]:
                nb[k], bk[k] = best[k] + keep, (k, False)
        for k in range(1, K + 1):   # take onset k-1: any earlier state with a smaller onset index
            if best[k - 1] < run_min:
                run_min, run_arg = best[k - 1], k - 1
            d = abs(float(ons[k - 1]) - e)
            if d <= reach and run_min + d < nb[k]:
                nb[k], bk[k] = run_min + d, (run_arg, True)
        best = nb
        back.append(bk)
    k = min(range(K + 1), key=lambda i: best[i])
    out = list(est)
    for j in range(m - 1, 0, -1):
        prev, took = back[j - 1][k]
        if took:
            out[j] = float(ons[k - 1])
        k = prev
    return out


WORDNET = {}


def word_prob(voc_path, n_frames):
    """Our own small word-start model (assets/wordnet.json, trained on 50 songs whose word times are known): for every 20 ms of the
    separated voice, how likely a word begins there. None when the model or the file is missing."""
    import numpy as np
    try:
        if not WORDNET:
            j = json.loads((RES_DIR / "assets" / "wordnet.json").read_text(encoding="utf-8"))
            WORDNET.update({k: (np.asarray(v, dtype=np.float32) if isinstance(v, list) else v) for k, v in j.items() if k != "test"})
        m = WORDNET
        sr, hop, win, nm, cx = m["sr"], m["hop"], m["win"], m["nm"], m["ctx"]
        x = np.frombuffer(subprocess.run([FFMPEG, "-v", "error", "-i", str(voc_path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "pipe:1"], capture_output=True, timeout=120).stdout, np.float32)
        n = 1 + (len(x) - win) // hop
        if n < 50:
            return None
        if "fb" not in m:
            f = np.fft.rfftfreq(win, 1 / sr)
            mel = lambda h: 2595 * np.log10(1 + h / 700)
            imel = lambda q: 700 * (10 ** (q / 2595) - 1)
            pts = imel(np.linspace(mel(60), mel(7600), nm + 2))
            fb = np.zeros((nm, len(f)), np.float32)
            for i in range(nm):
                a, c, b = pts[i], pts[i + 1], pts[i + 2]
                fb[i] = np.clip(np.minimum((f - a) / (c - a), (b - f) / (b - c)), 0, None)
            m["fb"] = fb
        out = np.zeros(n, np.float32)
        hann = np.hanning(win).astype(np.float32)
        mels = []
        for s in range(0, n, 4000):   # (in pieces: a long song would need a lot of memory at once)
            idx = np.arange(win)[None, :] + hop * np.arange(s, min(n, s + 4000))[:, None]
            mels.append(np.log((np.abs(np.fft.rfft(x[idx] * hann, axis=1)) ** 2) @ m["fb"].T + 1e-8).astype(np.float32))
        M = np.vstack(mels)
        M = (M - M.mean(0)) / (M.std(0) + 1e-5)
        F = np.hstack([M, np.vstack([np.zeros((1, nm), np.float32), np.diff(M, axis=0)])])
        P = np.pad(F, ((cx, cx), (0, 0)), mode="edge")
        for s in range(0, n, 4000):
            e = min(n, s + 4000)
            X = (np.hstack([P[s + i:e + i] for i in range(2 * cx + 1)]) - m["mu"]) / m["sd"]
            h = np.maximum(0, X @ m["W1"] + m["b1"])
            out[s:e] = 1 / (1 + np.exp(-(h @ m["W2"] + m["b2"])))
        return out[:n_frames] if n >= n_frames else np.concatenate([out, np.zeros(n_frames - n, np.float32)])
    except Exception as e:  # noqa: BLE001
        print('word_prob:', e)
        return None


def voice_times(db, lines, hop=.02, shift=None, prob=None):
    """db: the loudness of the separated voice, one value every `hop` seconds. lines: [{t, x, gap?, w?}].
    Returns (shift, [None or {t, w, e, j?} for every line]), or None when the voice tells nothing.
    shift: the move of the whole text, when it is already known (None: found here)."""
    import numpy as np
    db = np.asarray(db, dtype=np.float32)
    if len(db) < 500:
        return None
    top = float(np.percentile(db, 95))
    if top < -50:
        return None
    thr = min(top - 12, max(top - 26, float(np.percentile(db, 10)) + 10))
    on = db > thr

    def runs_of(mask):
        d = np.diff(np.concatenate(([0], mask.astype(np.int8), [0])))
        return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))

    for a, b in runs_of(~on):   # a breath inside a word is not a pause
        if b - a < 8 and a and b < len(on):
            on[a:b] = True
    for a, b in runs_of(on):    # a click is not singing
        if b - a < 4:
            on[a:b] = False
    total = np.concatenate(([0], np.cumsum(on)))
    n = len(on)

    def share(a, b):
        i, k = max(0, min(n, int(round(a / hop)))), max(0, min(n, int(round(b / hop))))
        return float(total[k] - total[i]) / (k - i) if k > i else 0.0

    starts = [float(l["t"]) for l in lines if not l.get("gap")]
    if len(starts) < 3:
        return None

    def fits(d):   # lines should begin where silence turns into voice
        return sum(share(t + d, t + d + .5) - share(t + d - .5, t + d - .06) for t in starts) / len(starts)

    pm = None
    if prob is not None and len(prob) >= n:   # the word-start model votes too: a line begins on a word start
        pr0 = np.asarray(prob[:n], dtype=np.float32)
        pm = np.maximum.reduce([np.roll(pr0, k) for k in (-2, -1, 0, 1, 2)])

    def fits_p(d):
        if pm is None:
            return 0.0
        ks = [int(round((t + d) / hop)) for t in starts]
        return sum(float(pm[k]) for k in ks if 0 <= k < n) / len(starts)

    if shift is None:
        tries = [i * .04 for i in range(-75, 76)]
        scores = [fits(d) + float(os.environ.get('MM_WPW', '0.5')) * fits_p(d) for d in tries]
        k = int(np.argmax(scores))
        shift = round(tries[k], 2) if scores[k] > .2 and scores[k] - fits(0.0) > .1 and abs(tries[k]) > .12 else 0.0
    sm = np.convolve(db, np.ones(3) / 3, mode="same")
    rise = np.concatenate(([0, 0], sm[2:] - sm[:-2]))
    peaks = [i for i in range(2, n - 1) if on[i] and rise[i] > 3 and rise[i] >= rise[i - 1] and rise[i] >= rise[i + 1]]
    if prob is not None and len(prob) >= n:   # the word-start model: its peaks are where words begin (better than loudness rises)
        pr = np.asarray(prob[:n], dtype=np.float32)
        peaks = [i for i in range(1, n - 1) if pr[i] > .45 and pr[i] >= pr[i - 1] and pr[i] >= pr[i + 1]]
    onsets = sorted(set(peaks) | {a for a, _ in runs_of(on)})
    onsets = np.array(onsets, dtype=np.float64) * hop
    out, last = [], -1.0
    for i, l in enumerate(lines):
        out.append(None)
        if l.get("gap"):
            continue
        s = max(0.0, float(l["t"]) + shift)
        nxt = float(lines[i + 1]["t"]) + shift if i + 1 < len(lines) else s + 9
        a, b = max(0.0, s - .25), min(n * hop, nxt - .04, s + 14)
        words, joined = ly_units(l.get("x", ""))
        if not words or b - a < .3:
            continue
        ia, ib = int(a / hop), int(b / hop)
        segs = [(x * hop + ia * hop, y * hop + ia * hop) for x, y in runs_of(on[ia:ib])]
        if not segs:
            continue
        begin = next((x for x, _ in segs if s - .22 <= x <= s + .7 and x > a + .001), s)   # a fresh entry of the voice near the stamp
        segs = [(max(x, begin), y) for x, y in segs if y > begin + .03]
        kept, got = [], 0.0
        for x, y in segs:
            if kept and x - kept[-1][1] > 1.4 and got >= .12 * len(words) and sum(q - p for p, q in segs if p >= x) < .3 * got:
                break   # (a lonely noise long after the line)
            kept.append((x, y))
            got += y - x
        if got < max(.3, .09 * len(words)):
            continue
        real = l.get("w")
        if real and len(real) == len(words):   # real word stamps stay, moved with the song
            times = [round(float(t) + shift, 2) for t, _ in real]
        else:
            weights = [ly_weight(w) for w in words]
            run, times = 0.0, []
            for j, w in enumerate(words):
                pos = run / sum(weights) * got * .85   # (a line's last vowel is held: spread over all the voiced time the words came 0.24 s late; on 65 songs .85 gives 54% of words within 0.3 s instead of 47%)
                run += weights[j]
                t = kept[-1][1]
                for x, y in kept:
                    if pos < y - x - 1e-6:
                        t = x + pos
                        break
                    pos -= y - x
                times.append(t)
            times = _snap_words(times, onsets[(onsets > times[0] + .05) & (onsets < kept[-1][1])] if len(onsets) else onsets)
        for j in range(len(times)):
            times[j] = round(max(times[j], (times[j - 1] + .07) if j else max(last + .05, 0.0)), 2)
        end = round(max(kept[-1][1], times[-1] + .18), 2)
        last = times[-1]
        out[-1] = {"t": times[0], "w": [[t, w] for t, w in zip(times, words)], "e": end, **({"j": True} if joined else {})}
    return shift, out


W2V_EARLY = float(os.environ.get('MM_W2V_EARLY', '0.05'))
W2V_SURE = float(os.environ.get('MM_W2V_SURE', '-99'))   # (off: spreading the unsure words measured slightly worse)   # (a word's mean letter score below this, against the model's own best guess, is not trusted)


def w2v_hear(key, voc, lines):
    """What the speech recogniser (Whisper, in the voice worker) heard in the separated voice: [[start, end, word]], kept in sep_cache.
    The lyrics are given to it as a hint, so it writes the words the same way. None when the engine cannot do it."""
    f = SEP_DIR / (sep_name(key) + ".hear.json")
    if f.is_file():
        try:
            got = json.loads(f.read_text(encoding="utf-8"))
            nw = sum(len(str(l.get("x") or "").split()) for l in lines if not l.get("gap"))
            if f.stat().st_mtime > 1797724800 or len(got) >= .3 * nw:   # (answers of 1.14.151-155 that heard almost nothing are asked again)
                return got
        except (OSError, ValueError):
            pass
    p = _sep_start_worker()
    if not _sep_proc.get("hear"):
        return None
    tmp = SEP_DIR / (sep_name(key) + f".{threading.get_ident():x}.hr16.f32")
    r2 = subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(voc), "-ac", "1", "-ar", "16000", "-f", "f32le", str(tmp)],
                        capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    if r2.returncode != 0:
        return None
    try:
        prompt = " ".join(l.get("x", "") for l in lines if not l.get("gap"))
        with _sep_lock:
            p.stdin.write(json.dumps({"hear": str(tmp), "prompt": prompt, "out": str(f), "nw": sum(len(str(l.get("x") or "").split()) for l in lines if not l.get("gap"))}) + "\n")
            p.stdin.flush()
            m = json.loads(p.stdout.readline() or "{}")
        _sep_proc["last"] = time.time()
        return json.loads(f.read_text(encoding="utf-8")) if m.get("ok") and f.is_file() else None
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def heard_near(words, W, reach=3.0):
    """Which heard word is which word of the lyrics: the longest run of equal words in order, but only where the two times lie within `reach` seconds.
    (Without the time a first chorus was matched to the last one, a minute later: "так похуй".) words: [(time, word)] -> {index: heard time}."""
    nm = lambda w: re.sub(r"[^\w]|_", "", (w or "").lower()).replace("ё", "е")
    a, b = [(t, nm(w)) for t, w in words], [(float(h[0]), nm(h[2])) for h in W if nm(h[2])]
    if not a or not b:
        return {}
    import bisect
    ts = [t for t, _ in b]
    ends = []   # [(place in b, score, node)] kept as a rising staircase
    for i, (t, w) in enumerate(a):
        if not w:
            continue
        new = []
        for j in range(bisect.bisect_left(ts, t - reach), bisect.bisect_right(ts, t + reach)):
            x = b[j][1]
            if x != w and not (len(w) > 4 and len(x) > 4 and difflib.SequenceMatcher(None, x, w).ratio() >= .78):
                continue
            k = -1
            for q in range(len(ends) - 1, -1, -1):
                if ends[q][0] < j:
                    k = q
                    break
            base = ends[k] if k >= 0 else (-1, 0.0, None)
            new.append((j, base[1] + (1.0 if x == w else .7) - .12 * abs(ts[j] - t) / reach, (i, j, base[2])))
        for e in new:   # keep only ends that no earlier end beats
            if any(q[0] <= e[0] and q[1] >= e[1] for q in ends):
                continue
            ends = sorted([q for q in ends if not (q[0] >= e[0] and q[1] <= e[1])] + [e], key=lambda q: q[0])
    got, n = {}, max(ends, key=lambda q: q[1])[2] if ends else None
    while n:
        got[n[0]] = ts[n[1]]
        n = n[2]
    return got


def whisper_anchor(out, W, early=-0.1):
    """Where each line is really sung, from the words a speech recogniser (Whisper) heard: the whole text is matched to what was
    heard in order, and a line with 2 or more heard words is moved there (a missing repeat or an extra line then no longer
    drags the lines after it). W: [[start, end, word]]. Lines without enough heard words keep their place."""
    import difflib
    nm = lambda w: re.sub(r"[^\w']|_", "", (w or "").lower())
    hw = [(float(s) - early, nm(w)) for s, _, w in W if nm(w)]
    lw = [(i, k, nm(w)) for i, o in enumerate(out) if o for k, ((_, w), ad) in enumerate(zip(o["w"], _adlib_mask([x for _, x in o["w"]]))) if nm(w) and not ad]
    if len(hw) < 10 or len(lw) < 10:
        return out
    got, far = {}, float(os.environ.get("MM_WA_REACH", "3"))
    for n, tt in heard_near([(out[i]["w"][k][0], w) for i, k, w in lw], [[t, 0, w] for t, w in hw], far).items():
        i, k, _ = lw[n]
        got.setdefault(i, []).append((k, tt))
    moves = {}
    for i, pairs in got.items():
        o = out[i]
        if len(pairs) >= 2:
            moves[i] = sorted(tt - (o["w"][k][0] - o["w"][0][0]) - o["t"] for k, tt in pairs)[len(pairs) // 2]
    if not moves:
        return out
    mid = sorted(moves.values())[len(moves) // 2]
    done = set()
    letters = "".join(w for o in out if o for _, w in o["w"])
    nonlatin = os.environ.get("MM_WA_SURE", "auto") == "1" or (os.environ.get("MM_WA_SURE", "auto") == "auto" and sum(1 for ch in letters if ch.isalpha() and ord(ch) > 591) > .5 * max(1, sum(1 for ch in letters if ch.isalpha())))   # (only where the speech model cannot help: Cyrillic, Greek, Asian scripts; on English songs it was worse)
    sure = {i for i, pairs in got.items() if i in moves and len(pairs) >= 4 and len(pairs) >= .6 * len(out[i]["w"])}   # most of the line heard in order: a real place, also far from the others
    last = -1e9
    for i in sorted(moves):
        d = moves[i]
        if abs(d - mid) > float(os.environ.get("MM_WA_TOL", "1.2")) and not (nonlatin and i in sure and abs(d - mid) < 2.5 and out[i]["t"] + d > last + .3):
            continue   # (a chorus matched to another time it is sung (Down Under: +44 s): not this line's place; a well heard line may move when the order stays: another cut of the song)
        last = out[i]["t"] + d
        o = out[i]
        ws = [[round(t0 + d, 2), w] for t0, w in o["w"]]
        if os.environ.get("MM_WA_WORDS", "1") == "1":   # the words Whisper heard keep the time it heard them (the speech model knows only English: Russian, Ukrainian... songs had line times only)
            for k, tt in got.get(i, []):
                if 0 <= k < len(ws) and abs(tt - ws[k][0]) < 1.5:
                    ws[k][0] = round(tt + early + float(os.environ.get("MM_WA_WOFF", ".03")), 2)   # (Whisper starts a word ~0.03 s before the speech model does: same scale as the English words)
            for k in range(1, len(ws)):
                if ws[k][0] < ws[k - 1][0] + .05:
                    ws[k][0] = round(ws[k - 1][0] + .05, 2)
        out[i] = {**o, "t": ws[0][0] if ws else round(o["t"] + d, 2), "w": ws, "e": round(o["e"] + d, 2), "hw": 1}
        done.add(i)
    have = sum(1 for o in out if o)
    if abs(mid) > .4 and len(done) >= max(5, .25 * have):   # the heard words say the whole song sits elsewhere (the voice guess was off: DK - Не сей любовь, -1.6 s): the other lines follow
        for i, o in enumerate(out):
            if o and i not in done:
                out[i] = {**o, "t": round(o["t"] + mid, 2), "w": [[round(t0 + mid, 2), w] for t0, w in o["w"]], "e": round(o["e"] + mid, 2)}
    return out


_ADLIB = re.compile(r"^\(|\)$")


def _adlib_mask(ws, most=int(os.environ.get("MM_ADLIB_MAX", "2"))):
    """True for the words of a short group in (brackets): ad-libs said over the main words ("(yeah)", "(uh, yeah)").
    Longer bracketed parts ("(I been so in love)") are a backing line sung on its own, and stay with the main words."""
    out, grp = [False] * len(ws), None
    for k, w in enumerate(ws):
        s = w.strip()
        if s.startswith("(") and grp is None:
            grp = k
        if grp is not None and s.endswith(")"):
            if k - grp + 1 <= most:
                for j in range(grp, k + 1):
                    out[j] = True
            grp = None
    return out


_ROMAN = {"а": "a", "б": "b", "в": "v", "г": "g", "ґ": "g", "д": "d", "е": "e", "є": "ye", "ё": "yo", "ж": "zh", "з": "z", "и": "i", "і": "i", "ї": "yi", "й": "y", "к": "k", "л": "l", "м": "m",
          "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya"}


def _align_model(want):
    """Which word model: "mms" (1100 languages) when the lyrics are not English, else "w2v" (fine-tuned on English songs). MM_ALIGN_MODEL forces one."""
    f = os.environ.get("MM_ALIGN_MODEL", "auto")
    if f in ("w2v", "mms"):
        return f
    ws = [re.sub(r"[^\w']", "", w.lower()) for x in want for w in x[2].split()]
    en = {"the", "you", "i", "to", "and", "it", "me", "my", "is", "that", "on", "your", "we", "for", "all", "just", "like", "with", "but", "what", "love", "know", "this", "don't", "i'm", "be", "in", "of", "so", "got"}
    letters = "".join(ws)
    if sum(1 for ch in letters if ch.isalpha() and ord(ch) > 591) > .3 * max(1, sum(1 for ch in letters if ch.isalpha())):
        return "w2v"   # (Cyrillic, Asian scripts: measured worse with MMS (Баста 43% -> 20%); there the heard words place them)
    return "w2v" if sum(1 for w in ws if w in en) >= .1 * max(1, len(ws)) else "mms"   # (Spanish, French, German, Portuguese...: MMS, measured better)


def _roman(text):
    """Russian / Ukrainian words in Latin letters, word for word (the number of words stays): what the English speech model can follow."""
    if not re.search(r"[\u0400-\u04ff]", text or ""):
        return text
    out = []
    for w in text.split(" "):
        r = "".join(_ROMAN.get(ch, _ROMAN.get(ch.lower(), ch)) for ch in w)
        out.append(r if re.search(r"[A-Za-z0-9]", r) else (w or "x"))
    return " ".join(out)


def w2v_words(key, voc, lines, r):
    """The speech model places only the main words; ad-libs in brackets are said over them (rap), forcing them in order
    broke the timing of the words around them. They get a time next to the main word before them."""
    shift, out = r
    # voice_times can push a single line seconds away (no voice where it expected it): the model then searched in the wrong place
    # (ARE WE STILL FRIENDS?: +9.7 s). Every line starts its search where the lyrics put it, moved by the song's shift.
    out = list(out)
    for i, (l, o) in enumerate(zip(lines, out)):
        if o and not l.get("gap") and o.get("w"):
            d = float(l["t"]) + float(shift or 0) - o["t"]
            if abs(d) > float(os.environ.get("MM_EST_TOL", "99")):   # (off: measured worse, 83.3% -> 80.0%)
                out[i] = {**o, "t": round(o["t"] + d, 2), "w": [[round(a + d, 2), w] for a, w in o["w"]], "e": round(o["e"] + d, 2)}
    r = (shift, out)
    if os.environ.get('MM_NOADLIB'):
        return _w2v_words(key, voc, lines, r)
    full = {}
    for i, o in enumerate(out):
        if o and o.get("w"):
            mk = _adlib_mask([w for _, w in o["w"]])
            if any(mk) and not all(mk):
                full[i] = (o, mk)
                out[i] = {**o, "w": [x for x, m in zip(o["w"], mk) if not m]}
    out = _w2v_words(key, voc, lines, (shift, out))
    for i, (o0, mk) in full.items():
        o = out[i]
        if not o:
            continue
        main = iter(o["w"])
        merged, last = [], None
        for (t0, w), m in zip(o0["w"], mk):
            if not m:
                tw, _ = next(main)
                merged.append([tw, w])
                last = tw
            else:
                merged.append([None, w])
        nxt = None
        for k in range(len(merged) - 1, -1, -1):   # ad-libs before the first main word: just before it
            if merged[k][0] is None:
                merged[k][0] = None if nxt is None else round(nxt - .2, 2)
            else:
                nxt = merged[k][0]
        prev, n = None, 0
        for k, x in enumerate(merged):
            if mk[k] and prev is not None:
                n += 1
                x[0] = round(prev + .14 * n, 2)
            elif not mk[k]:
                prev, n = x[0], 0
        for x in merged:
            if x[0] is None:
                x[0] = o["t"]
        out[i] = {**o, "w": merged, "t": min(x[0] for x in merged)}
    return out


def _w2v_words(key, voc, lines, r):
    """Word times from the speech model in the voice worker (w2valign.py, models\\w2v_align.onnx): each line's own words, spelled out
    on its separated voice. 75% of words within 0.3 s on 65 songs, against 38% by loudness alone. Lines that already have real
    word stamps (NetEase) or that the model cannot spell (no Latin letters) keep the times voice_times gave them."""
    shift, out = r
    p = _sep_start_worker()
    if not _sep_proc.get("align"):
        return out
    # Two answers per line, both in one worker job: the line aligned together with its neighbours (a word can then belong to one
    # line only: alone, a repeated "for real" was claimed by the line before or after it), and the line alone. The joint answer
    # wins unless it pulled the line far from where the lyrics put it (choruses can drag a whole piece), then the single one.
    CH, PRE, TOL = 22.0, 1.0, float(os.environ.get("MM_W2V_TOL", "4"))
    nxt_of = lambda i: next((out[j]["t"] for j in range(i + 1, len(out)) if out[j]), None)
    want, groups, singles, cur = [], [], [], []
    def flush():
        if cur:
            last, nx = out[cur[-1]], nxt_of(cur[-1])
            b0 = min(nx + .3, last["t"] + 14) if nx is not None else max(last["e"], last["t"]) + .8
            want.append([round(out[cur[0]]["t"] - PRE, 2), round(b0, 2), " ".join(w for i in cur for _, w in out[i]["w"])])
            groups.append(list(cur))
            cur.clear()
    todo, real = [], set()
    for i, (l, o) in enumerate(zip(lines, out)):
        if not o or l.get("gap"):
            flush()
            continue
        if l.get("w") and len(l["w"]) == len(o["w"]):
            real.add(i)   # real word stamps (NetEase): their own times stay, the model only tells how far the whole song is off
        if cur and (o["t"] - out[cur[-1]]["e"] > 4 or o["t"] - out[cur[0]]["t"] > CH):
            flush()
        cur.append(i)
        todo.append(i)
    flush()
    for i in todo:
        o, nx = out[i], nxt_of(i)
        want.append([round(o["t"] - .5, 2), round(min(nx + .3, o["t"] + 14) if nx is not None else max(o["e"], o["t"]) + .5, 2), " ".join(w for _, w in o["w"])])
        singles.append(i)
    if not want:
        return out
    one = f"{threading.get_ident():x}"
    tmp = SEP_DIR / (sep_name(key) + f".{one}.al16.f32")
    res_f = SEP_DIR / (sep_name(key) + f".{one}.al.json")
    r2 = subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(voc), "-ac", "1", "-ar", "16000", "-f", "f32le", str(tmp)],
                        capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    if r2.returncode != 0:
        return out
    try:
        with _sep_lock:
            p.stdin.write(json.dumps({"align": str(tmp), "lines": [[x[0], x[1], _roman(x[2]) if os.environ.get("MM_ROMAN") == "1" else x[2]] for x in want], "out": str(res_f), "model": getattr(_al_way, "model", "") or _align_model(want)}) + "\n")   # (Cyrillic in Latin letters: measured worse on real word times (Баста 43% -> 20%), off)
            p.stdin.flush()
            m = json.loads(p.stdout.readline() or "{}")
        _sep_proc["last"] = time.time()
        if not m.get("ok"):
            return out
        got = json.loads(res_f.read_text(encoding="utf-8"))
    finally:
        for f in (tmp, res_f):
            try:
                f.unlink()
            except OSError:
                pass
    # each answer: {"t": word starts, "c": how sure the model is of each word} (older engines: a plain list of starts)
    CONF = {}
    def split(ans):
        if isinstance(ans, dict):
            return ans.get("t") or [], ans.get("c") or [0.0] * len(ans.get("t") or [])
        return ans or [], [0.0] * len(ans or [])
    joint, jconf = {}, {}
    for grp, ans in zip(groups, got[:len(groups)]):
        ts_all, cs_all = split(ans)
        if not ts_all:
            continue
        k0 = 0
        for i in grp:
            joint[i] = ts_all[k0:k0 + len(out[i]["w"])]
            jconf[i] = cs_all[k0:k0 + len(out[i]["w"])]
            k0 += len(out[i]["w"])
    single, sconf = {}, {}
    for i, ans in zip(singles, got[len(groups):]):
        single[i], sconf[i] = split(ans)
    # the whole song moves by one amount (another version, a longer intro): what most lines agree on is the truth, a line far
    # from it was dragged (a chorus pulled a few seconds off)
    offs = sorted(ts[0] - out[i]["t"] for i in todo for ts in (joint.get(i),) if ts and len(ts) == len(out[i]["w"]))
    mid = offs[len(offs) // 2] if offs else 0.0
    SPAN = float(os.environ.get("MM_W2V_SPAN", "1.5"))
    if real:   # the library's word times are exact among themselves, but can be for another cut: move them all by what the voice says
        ds = sorted(ts[0] - out[i]["t"] for i in real for ts in (joint.get(i),) if ts and len(ts) == len(out[i]["w"]))
        if len(ds) >= 3:
            dd = ds[len(ds) // 2]
            dd = dd if abs(dd) > .12 else 0.0
            for i in real:   # (followed by the voice: they count as heard)
                o = out[i]
                out[i] = {**o, "t": round(o["t"] + dd, 2), "w": [[round(a + dd, 2), w] for a, w in o["w"]], "e": round(o["e"] + dd, 2), "m": 1}
    EN_W = {"the", "you", "i", "to", "and", "it", "me", "my", "is", "that", "on", "your", "we", "for", "all", "just", "like", "with", "but", "what", "love", "know", "this", "don't", "i'm", "be", "in", "of"}
    lw = [re.sub(r"[^\w']", "", w.lower()) for o in out if o for _, w in o["w"]]
    english = sum(1 for ch in "".join(lw) if ch.isalpha() and ord(ch) > 591) < .5 * max(1, sum(1 for ch in "".join(lw) if ch.isalpha()))   # (measured on 9 songs: the word model is better in Spanish, French, German; only for non-Latin scripts the heard words stay)
    if getattr(_al_way, "all", False): english = True   # (the many-language model reads every script: its words count too, ly_best measures the result)
    if os.environ.get("MM_W2V_EN") in ("0", "1"): english = os.environ["MM_W2V_EN"] == "1"
    for i in todo:
        if i in real or (not english and out[i].get("hw")):
            continue
        o = out[i]
        pick = None
        for ts, cs in ((joint.get(i), jconf.get(i)), (single.get(i), sconf.get(i))):
            if ts and len(ts) == len(o["w"]) and abs(ts[0] - o["t"]) <= TOL and abs(ts[0] - o["t"] - mid) <= SPAN:
                pick = list(ts)
                CONF[i] = cs or [0.0] * len(ts)
                break
        if pick and i and out[i - 1] and out[i - 1].get("m") and pick[0] < out[i - 1]["w"][-1][0]:   # (lines never overlap: a line that starts inside the one before takes its single answer)
            sg = single.get(i)
            pick = sg if sg and len(sg) == len(o["w"]) and sg[0] >= out[i - 1]["w"][-1][0] else None
        if pick:
            pick = [x - W2V_EARLY for x in pick]   # (the model hears a word ~0.05 s after it begins: measured on 15 unseen songs)
            for k in range(1, len(pick)):   # a word seconds after the one before it in the same line was pulled into the quiet after the line (ARE WE STILL FRIENDS?: 9 s): it follows the word before
                if pick[k] - pick[k - 1] > 3.0:
                    pick[k] = pick[k - 1] + .25 + .06 * len(o["w"][k - 1][1])
            if len(pick) > 1 and 1.0 < pick[1] - pick[0] <= 3.0:   # a line's first word heard far before the second: it was taken from the tail of the line before (the lyrics then waited on it)
                pick[0] = pick[1] - min(.5, .12 + .06 * len(o["w"][0][1]))
            # words the model did not really hear there (sung differently, missing, or added by the text) are not trusted: they are
            # spread between the sure words around them by their letters, so nothing jumps ahead or hangs back
            cs = CONF.get(i) or []
            if len(cs) == len(pick) and len(pick) > 2:
                sure = [k for k, c in enumerate(cs) if c >= W2V_SURE]
                if len(sure) >= 2:
                    for a, b in zip(sure, sure[1:]):
                        if b - a > 1:
                            ln = [max(1, len(o["w"][k][1])) for k in range(a, b)]
                            tot, run = float(sum(ln)), 0.0
                            for k in range(a + 1, b):
                                run += ln[k - a - 1]
                                pick[k] = pick[a] + (pick[b] - pick[a]) * run / tot
            ts = [round(max(t, (pick[k - 1] + .05) if k else 0), 2) for k, t in enumerate(pick)]
            out[i] = {**o, "t": ts[0], "w": [[t, w] for t, (_, w) in zip(ts, o["w"])], "e": round(max(o["e"], ts[-1] + .18), 2), "m": 1}
        elif abs(mid) > .12 and not (o.get("hw") and os.environ.get("MM_WA_HWKEEP", "1") == "1"):   # (a line the model could not place still moves with the whole song; a line placed by the heard words stays)
            out[i] = {**o, "t": round(o["t"] + mid, 2), "w": [[round(a + mid, 2), w] for a, w in o["w"]], "e": round(o["e"] + mid, 2)}
    return out


@app.post("/api/lyalign/<path:key>")
def lyalign(key):
    """Place the lines and words of the lyrics by the separated voice of the song (which must be ready: /api/sep)."""
    if not _sep_key_ok(key):
        return jsonify(error="bad id"), 400
    body = request.get_json(silent=True) or {}
    ck = key + "|" + hashlib.sha1(json.dumps(body.get("lines") or [], sort_keys=True).encode()).hexdigest() + "|" + str(bool(body.get("aligned"))) + "|e25|" + str(bool(body.get("quick")))   # (e25: made by this engine; what older ones placed is placed again)
    if ck in LYAL_CACHE:   # (made ahead while the song before was playing: /api/lyprep)
        return jsonify(LYAL_CACHE[ck])
    if body.get("peek"):   # only what is ready
        return jsonify(ok=False, miss=True)
    if body.get("mix"):   # before the voice is separated
        return jsonify(ly_mix_ask(key, body))
    done = ck.rsplit("|", 1)[0] + "|False"
    with _ly_glock:
        lock = _ly_locks.setdefault(key, threading.Lock())
        while len(_ly_locks) > 60:
            _ly_locks.pop(next(iter(_ly_locks)))
    _al_now["n"] += 1
    try:
        return _lyalign_turn(key, body, ck, done, lock)
    finally:
        _al_now["n"] -= 1
        _al_now["keys"][key] = time.time()


def _lyalign_turn(key, body, ck, done, lock):
    with lock:   # one song at a time: the page and the preparation used to time the same song together, took each other's files away, and the broken answer (no word heard) could win
        if ck in LYAL_CACHE or done in LYAL_CACHE:
            return jsonify(LYAL_CACHE.get(done) or LYAL_CACHE[ck])
        res = _lyalign(key, body)
        if res.get("ok") and res.pop("whole", True):
            ly_keep(done if res.get("way") == "song" else ck, res, LYAL_CACHE, 120)   # (the finished answer serves both questions)
    return jsonify(res)


_ly_locks, _ly_glock = {}, threading.Lock()


LYAL_CACHE = {}


def ly_foreign(text):
    return bool(re.search(r"[\u0400-\u04ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", text))


def sep_warm(lines):
    """The model that places the words of this language is loaded beside the separation (its first start takes seconds)."""
    try:
        texts = [str(l.get("x") or "") for l in lines if not l.get("gap")]
        p = _sep_start_worker()
        want = "mms" if _sep_proc.get("song") or ly_foreign(" ".join(texts)) else _align_model([[0, 0, x] for x in texts])   # (ly_song needs both models, the big one first)
        if not _sep_proc.get("warm") or _sep_proc.get("warmed") == (id(p), want):
            return
        with _sep_lock:
            p.stdin.write(json.dumps({"warm": want}) + "\n")
            p.stdin.flush()
            p.stdout.readline()
        _sep_proc["warmed"] = (id(p), want)
    except Exception as e:  # noqa: BLE001  (only a head start)
        print("sep_warm:", e)


LYTAPS_FILE = APP_DIR / "lytaps.json"   # words you timed yourself by tapping: {song: {"title", "at", "words": [[line, word, time, text]]}}
LYTAPS_OLD = APP_DIR / "lytaps_old.json"
_lytap_lock = threading.Lock()




@app.post("/api/lyprep/<path:key>")
def lyprep(key):
    """The next song in the queue: separate its voice and time its words now, in the background, so the lyrics are exact the moment it starts."""
    if not _sep_key_ok(key):
        return jsonify(error="bad id"), 400
    body = request.get_json(silent=True) or {}
    def work():
        if not sep_files(key)[0].is_file():
            sep_warm(body.get("lines") or [])
        st, t0 = sep_request(key), time.time()
        while st.get("status") == "working" and time.time() - t0 < 900:
            time.sleep(.4)
            st = sep_request(key)
        if st.get("status") == "done":
            with app.test_request_context(json=body):
                lyalign(key)
    threading.Thread(target=work, daemon=True).start()
    return jsonify(ok=True)


def heard_fix(out, W):
    """The last check: a line whose words all sit the same distance away from where Whisper heard them (three or more of its words, in order, agreeing
    with each other) is moved there. Only big misses are touched: small ones are better left to the forced alignment."""
    lim = float(os.environ.get("MM_HEARD_FIX", "0"))   # (off: measured on 24 songs, it made the timing 0.4 % worse)
    nm = lambda w: re.sub(r"[^\w]|_", "", (w or "").lower())
    H = [(float(h[0]), nm(h[2])) for h in W if nm(h[2])]
    if lim <= 0 or len(H) < 8:
        return out
    seen = [i for i, o in enumerate(out) if o and o.get("w")]
    P = [(i, k, t, nm(w)) for i in seen for k, (t, w) in enumerate(out[i]["w"]) if nm(w)]
    by = {}
    sm = difflib.SequenceMatcher(None, [w for _, w in H], [p[3] for p in P], autojunk=False)   # the whole song in order: a repeated chorus cannot be mixed up with another one
    for m in sm.get_matching_blocks():
        for j in range(m.size):
            i, _, t, _ = P[m.b + j]
            by.setdefault(i, []).append(H[m.a + j][0] - t)
    moved = {}
    for i, d in by.items():
        n = sum(1 for _, w in out[i]["w"] if nm(w))
        d = sorted(d)
        med = d[len(d) // 2]
        if len(d) >= 3 and len(d) >= .6 * n and lim < abs(med) < 6 and sum(1 for x in d if abs(x - med) < .3) >= .75 * len(d):
            moved[i] = med
    new = list(out)
    for i, med in moved.items():
        o = dict(out[i])
        o["w"] = [[round(t + med, 3), w] for t, w in o["w"]]
        o["t"] = round(o["t"] + med, 3)
        if o.get("e") is not None:
            o["e"] = round(o["e"] + med, 3)
        new[i] = o
    for i in list(moved):   # never past a neighbour
        k = seen.index(i)
        a = new[seen[k - 1]]["t"] if k else -1
        b = new[seen[k + 1]]["t"] if k + 1 < len(seen) else 1e9
        if not a < new[i]["t"] < b:
            new[i] = out[i]
    return new


LY_NOWORD = re.compile(r"^[\W_]+$")   # a dash, dots, a note sign: written, not sung


def ly_song(key, voc, lines, db, quick=False, mix=False, side=None):
    """All the words of the song placed at once by both speech models (w2valign.song_align): 1 to 2 s, no Whisper needed, any language the models can spell.
    Where the text is not what is sung, or a line could not be made out, the line is given as a whole ("weak") instead of guessed words.
    None: the voice engine is too old for it, or it failed (then the ways of ly_best are tried)."""
    p = _sep_start_worker()
    if not _sep_proc.get("song"):
        return None
    at, texts, unit = [], [], {}
    for i, l in enumerate(lines):
        if l.get("gap"):
            continue
        ws, joined = ly_units(l.get("x", ""))
        sung = [k for k, w in enumerate(ws) if not LY_NOWORD.match(w)]
        if sung:
            unit[i] = (ws, joined, sung)
            at.append(l["t"])
            texts.append(" ".join(ws[k] for k in sung))
    if len(texts) < 4:
        return None
    one = f"{threading.get_ident():x}"
    tmp, res_f = SEP_DIR / (sep_name(key) + f".{one}.sg16.f32"), SEP_DIR / (sep_name(key) + f".{one}.sg.json")
    try:
        how = ["-f", "f32le", "-ar", "44100", "-ac", "2", "-i", str(voc), "-af", "pan=mono|c0=.5*c0+.5*c1,highpass=150,lowpass=5000,dynaudnorm=f=200:g=9"] if mix else ["-i", str(voc)]
        r = subprocess.run([FFMPEG, "-v", "error", "-nostdin", "-y", *how, *(["-t", str(mix)] if mix and mix is not True else []), "-ac", "1", "-ar", "16000", "-f", "f32le", str(tmp)],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if r.returncode != 0:
            return None
        if side:   # (the worker is separating: it finds the question in a file between two pieces)
            ask = Path(str(voc) + ".ask")
            part = Path(str(ask) + ".part")
            part.write_text(json.dumps({"song": str(tmp), "texts": texts, "at": at, "out": str(res_f)}), encoding="utf-8")
            os.replace(part, ask)
            while not res_f.is_file():
                if not side() and ask.is_file():
                    ask.unlink(missing_ok=True)
                    return None
                if p.poll() is not None:
                    return None
                time.sleep(.04)
            m = {"ok": bool(json.loads(res_f.read_text(encoding="utf-8")))}
        else:
          with _sep_lock:
            p.stdin.write(json.dumps({"song": str(tmp), "texts": texts, "at": at, "out": str(res_f), "quick": bool(quick)}) + "\n")
            p.stdin.flush()
            m = json.loads(p.stdout.readline() or "{}")
        _sep_proc["last"] = time.time()
        if not m.get("ok"):
            print("ly_song:", m.get("error"))
            return None
        got = json.loads(res_f.read_text(encoding="utf-8"))
    finally:
        for f in (tmp, res_f):
            try:
                f.unlink()
            except OSError:
                pass
    if mix and not (got["lines"] and got["over"] >= .2 and (got["near"] + got["over"] >= .9 if mix is True else got["near"] >= .8)):   # (32 texts of other songs on the whole sound: over .11 at most)
        return None
    import numpy as np
    db = np.asarray(db if db is not None else [0.0] * int(got["lines"][-1]["e"][-1] * 50 + 400), dtype=np.float32)
    top = float(np.percentile(db, 95))
    on = db > min(top - 12, max(top - 26, float(np.percentile(db, 10)) + 10))
    if mix:   # (nobody knows here where the voice rests)
        on[:] = False
    known = bool(got["lines"]) and got.get("sure", got["near"] + got["over"] >= LY_SURE)   # (is it this song's text?)
    out, idx = [None] * len(lines), list(unit)
    score = {i: sum(g["c"]) / len(g["c"]) for i, g in zip(idx, got["lines"])}
    off = []   # how far the word times of the library (NetEase, captions) are off this recording
    for i, g in zip(idx, got["lines"]):
        if lines[i].get("w") and len(lines[i]["w"]) == len(unit[i][0]):
            off += [t - lines[i]["w"][k][0] for t, k, c in zip(g["t"], unit[i][2], g["c"]) if c > -.7]
    by = float(np.median(off)) if len(off) >= 12 else None
    for n, (i, g) in enumerate(zip(idx, got["lines"])):
        ws, joined, sung = unit[i]
        nxt = got["lines"][n + 1]["t"][0] if n + 1 < len(idx) else len(db) * .02
        ts, weak = g["t"], score[i] < (-2.2 if "sure" in got else LY_WEAK) and not g.get("g")   # ("g": laid over the voice of its place)
        if (weak or g.get("g")) and by is not None and lines[i].get("w") and len(lines[i]["w"]) == len(ws):   # (the models could not make this line out: the library's own word times, moved to this recording)
            ts, weak = [max(0.0, lines[i]["w"][k][0] + by) for k in sung], False
        end = max(g["e"][-1], ts[-1] + .18)
        k = int(end / .02)
        while k < len(on) and k * .02 < min(nxt, end + 6) and on[k:k + 8].any():   # (the last vowel is held: until the voice rests)
            k += 1
        end = max(end, min(k * .02, max(nxt, ts[-1] + .1)))
        w, q = [None] * len(ws), dict(zip(sung, ts))
        t = end
        for k in range(len(ws) - 1, -1, -1):   # a dash has no time of its own: it goes with the word after it
            t = q.get(k, t)
            w[k] = [round(t, 2), ws[k]]
        out[i] = {"t": round(ts[0], 2), "w": w, "e": round(end, 2), "m": 0 if weak or g.get("g") else 1, **({"j": True} if joined else {}), **({"weak": 1} if weak else {})}
    if not known and "sure" not in got:   # another text, or a voice nobody can make out: the lines stay where the library has them, each lit as a whole
        for i in idx:
            l, nx = lines[i], next((q["t"] for q in lines[i + 1:] if q["t"] > lines[i]["t"]), lines[i]["t"] + 5)
            ws, joined = ly_units(l["x"])
            out[i] = {"t": l["t"], "w": [[l["t"], w] for w in ws], "e": round(min(nx, l["t"] + 8), 2), "m": 0, "weak": 1, **({"j": True} if joined else {})}
    heard = sum(1 for i in idx if out[i]["m"]) / max(1, len(idx))
    moved = sorted(out[i]["t"] - lines[i]["t"] for i in idx)
    return {"ok": True, "shift": round(moved[len(moved) // 2], 2) if known else 0.0, "lines": out, "heard": round(heard, 2), "whole": True, "way": "mix" if mix else "quick" if quick else "song", "text": bool(known), "score": got["mean"], "fits": round(got["near"] + got["over"], 2)}


LY_SURE = .68         # (the lines agree about their place + the words score better than mixed up. 23 right texts: .74 to 2.1; 39 texts of other songs: at most .61)
LY_WEAK = -2.0        # (a line's mean letter score; below it only half of the words were within 0.3 s)


_ly_mix = {}   # song -> {"lines", "ev", "res"}: words that are wanted before the voice is separated


def ly_mix_turn(key, raw, side=None):
    """The words are first placed on the whole sound (voice raised, bass cut), before the separation: about 3 s instead of 13. Measured on the songs
    timed by hand: as good as on the voice in 5 of 7; where the models are not sure (the text barely beats mixed up words), nothing is given."""
    j = _ly_mix.get(key)
    if not j or j["ev"].is_set():
        return
    try:
        head = [l if l["t"] < 50 else {**l, "gap": True} for l in j["lines"]]   # (the first minute first: that is what is sung now)
        if any(l["t"] >= 50 for l in j["lines"]):
            j["head"] = ly_song(key, raw, head, None, mix=58, side=side)
        j["ev1"].set()
        if not j["head"] and sum(1 for l in head if not l["gap"]) > 5 and len(head) > sum(1 for l in head if not l["gap"]):
            return   # (the first minute could not be made out on the whole sound: the voice is not kept waiting)
        j["res"] = ly_song(key, raw, j["lines"], None, mix=True, side=side)
    except Exception as e:  # noqa: BLE001  (only a head start)
        print("ly_mix:", e)
    finally:
        j["ev1"].set()
        j["ev"].set()


def ly_mix_ask(key, body):
    """The page asks for the words before the separation has begun: they are placed as soon as the sound is loaded."""
    ev, j = "ev1" if body.get("head") else "ev", _ly_mix.get(key)
    if j and j["sig"] == body.get("lines") and (j["res"] or not j["ev"].is_set() or time.time() - j["t0"] < 60):   # (the second question about the same song: the rest of it)
        j[ev].wait(40)
        return (j["head"] if ev == "ev1" else j["res"]) or {"ok": False}
    job = sep_jobs.get(key) or {}
    late = job.get("status") == "working" and (job.get("p") or 0) > .1   # (the separation has begun: the words are placed between two of its pieces)
    if sep_files(key)[0].is_file() or late and job["p"] > .8:
        return {"ok": False, "late": True}
    lines = [{"t": float(l.get("t", 0)), "x": str(l.get("x", ""))[:240], "gap": bool(l.get("gap")), "w": None} for l in (body.get("lines") or [])[:500]]
    j = _ly_mix[key] = {"lines": lines, "ev": threading.Event(), "ev1": threading.Event(), "res": None, "head": None, "sig": body.get("lines"), "t0": time.time()}
    while len(_ly_mix) > 12:
        _ly_mix.pop(next(iter(_ly_mix)))
    if late:
        threading.Thread(target=ly_mix_turn, args=(key, SEP_DIR / (sep_name(key) + ".in.f32"), lambda: job.get("status") == "working" and (job.get("p") or 0) < .9), daemon=True).start()
    else:
        sep_request(key, True)
    t0 = time.time()
    while not j[ev].wait(.3):
        if time.time() - t0 > 40 or (sep_jobs.get(key) or {}).get("status") in ("error", "done", None):
            break
    else:
        return (j["head"] if ev == "ev1" else j["res"]) or {"ok": False}
    j["ev1"].set()
    j["ev"].set()   # (too late now: the separation is not kept waiting for it)
    return {"ok": False}


def _lyalign(key, body):
    voc = sep_files(key)[0]
    if not voc.is_file():
        return {"ok": False, "error": "The voice is not separated yet"}
    try:
        lines = [{"t": float(l.get("t", 0)), "x": str(l.get("x", ""))[:240], "gap": bool(l.get("gap")),
                  "w": [[float(t), str(x)] for t, x in l["w"]] if l.get("w") else None} for l in (body.get("lines") or [])[:500]]
        import numpy as np
        p = subprocess.run([FFMPEG, "-v", "error", "-i", str(voc), "-ac", "1", "-ar", "8000", "-f", "f32le", "pipe:1"],
                           capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        x = np.frombuffer(p.stdout, dtype=np.float32)
        x = x[: len(x) // 160 * 160].reshape(-1, 160)
        db = 10 * np.log10(np.mean(x * x, axis=1) + 1e-12)
        try:
            whole = ly_song(key, voc, lines, db, bool(body.get("quick")))
        except Exception as e:  # noqa: BLE001  (the older ways still work)
            print("ly_song:", e)
            whole = None
        if whole:
            c = ly_measure(key, lines, whole["lines"]) if whole["text"] and not body.get("quick") else None
            if c:
                whole["sync"] = {k: c[k] for k in ("off", "sure", "hit", "chance", "inVoice", "words") if k in c}
            return whole
        fixed = bool(body.get("aligned"))   # (the lines were already fitted to this video by its own captions: they stay where they are)
        base = voice_times(db, lines, shift=0.0 if fixed else line_shift(db, lines))
        out = ly_best(key, voc, lines, base, bool(body.get("quick")), lambda by: voice_times(db, lines, shift=by)) if base else None
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)[:200]}
    if not out:
        return {"ok": False, "error": "The voice could not be followed in this song"}
    try:   # the result is measured against the sound itself (lysync.py), and moved when it is surely off
        c = ly_measure(key, lines, out["lines"])
        if c and c["sure"] >= lysync.SURE and .08 <= abs(c["off"]) <= 1.9:
            d = c["off"]
            moved = [o and {**o, "t": round(max(0, o["t"] + d), 2), "e": round(o["e"] + d, 2), "w": [[round(max(0, a + d), 2), w] for a, w in o["w"]]} for o in out["lines"]]
            c2 = ly_measure(key, lines, moved)
            if c2 and abs(c2["off"]) < abs(d) and c2["sure"] >= c["sure"] - .5:
                out["lines"], out["shift"], c = moved, round((out["shift"] or 0) + d, 2), {**c2, "fixed": d}
        if c:
            out["sync"] = {k: c[k] for k in ("off", "sure", "hit", "chance", "inVoice", "words", "fixed") if k in c}
    except Exception as e:  # noqa: BLE001
        print("lysync:", e)
    return out


def shift_by_heard(lines, W, base):
    """How far the whole text is off, by vote: every heard word votes for each distance to the same word of the lyrics (up to 45 s), rare words count more.
    Only the true distance collects votes from the whole song. None = no clear winner, or the same place as `base`."""
    nm = lambda w: re.sub(r"[^\w]|_", "", (w or "").lower()).replace("ё", "е")
    a = []
    for i, l in enumerate(lines):
        ws = [] if l.get("gap") else [w for w in (nm(x) for x in l["x"].split()) if len(w) > 2]
        nxt = next((q["t"] for q in lines[i + 1:] if not q.get("gap")), l["t"] + 4)
        a += [(l["t"] + min(6.0, nxt - l["t"]) * .85 * k / max(1, len(ws)), w) for k, w in enumerate(ws)]   # (about where in its line the word is sung)
    b = [(float(h[0]), nm(h[2])) for h in W]
    n = {}
    for _, w in a:
        n[w] = n.get(w, 0) + 1
    by, votes = {}, {}
    for t, w in a:
        by.setdefault(w, []).append(t)
    for t, w in b:
        for u in by.get(w, ()):
            d = t - u
            if abs(d) <= 45:
                for q in (-1, 0, 1):
                    votes[round(d / .5) + q] = votes.get(round(d / .5) + q, 0) + (1 if q == 0 else .6) / n[w]
    if not votes or len(b) < 25:
        return None
    top = max(votes, key=votes.get)
    rest = max((v for k, v in votes.items() if abs(k - top) > 3), default=0)
    here = max(votes.get(round(base / .5) + q, 0) for q in (-1, 0, 1))
    return top * .5 if abs(top * .5 - base) > 1.2 and votes[top] >= 1.35 * max(rest, .01) and votes[top] >= 1.6 * max(here, .01) and votes[top] >= 4 else None


def ly_best(key, voc, lines, base, quick, place=None):
    """No way of placing the words is the best one for every song (measured: in one Russian song Whisper helps, in the next it drags the lines away).
    So the ways are tried one after another, each answer is measured on the voice, and the best one is kept. A clear winner ends the search at once."""
    text = " ".join(l["x"] for l in lines if not l.get("gap"))
    foreign = bool(re.search(r"[\u0400-\u04ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", text))
    first = "mms" if foreign else _align_model([[0, 0, l["x"]] for l in lines if not l.get("gap")])
    ways = [(first, False)] if quick else [(first, True), (first, False), ("w2v" if first == "mms" else "mms", True)] if foreign else [(first, first == "mms" or bool(_sep_proc.get("hear_gpu"))), (first, False), ("w2v" if first == "mms" else "mms", False)]
    n_all, W, best, seen, broke = sum(1 for l in lines if not l.get("gap")) or 1, None, None, set(), False
    if not quick and any(w for _, w in ways):
        try:
            W = w2v_hear(key, voc, lines)
        except Exception as e:  # noqa: BLE001
            print("w2v_hear:", e)
    if W and place:
        by = shift_by_heard(lines, W, base[0] or 0)
        if by is not None:
            base = place(by) or base
    for model, use in ways:
        use = bool(use and W)
        if (model, use) in seen:
            continue
        seen.add((model, use))
        r = (base[0], [dict(o) if o else o for o in base[1]])
        try:
            if use:
                r = (r[0], whisper_anchor(r[1], W))
            _al_way.model, _al_way.all = model, foreign
            for go in (0, 1):   # (the worker may have been busy or just gone: once more)
                try:
                    r = (r[0], w2v_words(key, voc, lines, r))
                    break
                except Exception:  # noqa: BLE001
                    if go:
                        broke = True
                        raise
                    time.sleep(.6)
            if use:
                r = (r[0], heard_fix(r[1], W))
        except Exception as e:  # noqa: BLE001  (the speech model is a bonus: without it the voice timing stays)
            print("w2v_words:", e)
        finally:
            _al_way.model, _al_way.all = "", False
        far, fixed = ly_strays(lines, r[1])
        r = (r[0], fixed)
        heard = sum(1 for o in r[1] if o and o.get("m")) / n_all   # (how many lines the speech model could really follow: low in breakcore, gabber, screamed or heavily distorted vocals)
        try:
            c = ly_measure(key, lines, r[1])
        except Exception:  # noqa: BLE001
            c = None
        mark = 4 * heard + 5 * ly_heard_same(r[1], W) - 8 * far + (min(6 if heard >= .3 else 2, c["sure"]) - 10 * max(0, abs(c["off"]) - .12) if c else 0)
        if best is None or mark > best[0]:
            best = (mark, {"ok": True, "shift": r[0], "lines": r[1], "heard": round(heard, 2), "whole": True, "way": model + ("+whisper" if use else "")})
        if c and c["sure"] >= 4.5 and heard >= .7 and abs(c["off"]) <= .12 and far < .05 and (not W or ly_heard_same(r[1], W) >= .75):
            break
    best[1]["whole"] = not (broke and best[1]["heard"] < .3)   # (a failed run is not kept: it is tried again next time)
    return best[1]


def ly_heard_same(out, W):
    """The share of words that stand within 0.3 s of where another ear (Whisper) heard the same word near that place."""
    if not W:
        return 0.0
    ws = [(t, w) for o in out if o for t, w in o["w"]]
    got = heard_near(ws, W, 4.0)
    return sum(1 for i, t in got.items() if abs(ws[i][0] - t) < .3) / len(got) if len(got) >= 12 else 0.0


def ly_strays(lines, out):
    """(the share of lines that stand far from where the database has them, the answer with those lines brought back). A person timed the lines of the
    database: the whole song may sit elsewhere, one line of it may not (except by a second or so)."""
    at = [i for i, (l, o) in enumerate(zip(lines, out)) if o and not l.get("gap")]
    if len(at) < 6:
        return 0.0, out
    d = {i: out[i]["t"] - lines[i]["t"] for i in at}
    out, bad = list(out), []
    for n, i in enumerate(at):
        near = sorted(d[k] for k in at[max(0, n - 6):n + 7] if k != i)
        mid = near[len(near) // 2]
        if abs(d[i] - mid) > 1.6:
            bad.append((i, mid))
    for i, mid in bad:
        o, by = out[i], mid - d[i]
        out[i] = {**o, "t": round(max(0, o["t"] + by), 2), "e": round(o["e"] + by, 2), "w": [[round(max(0, a + by), 2), w] for a, w in o["w"]], "m": 0}
    return len(bad) / len(at), out


_al_way = threading.local()


def ly_measure(key, lines, placed):
    """How far these words are from the beginnings of sound in the separated voice (see lysync.py)."""
    if key not in _ly_voice:
        _ly_voice[key] = lysync.listen(sep_files(key)[0], FFMPEG)
        while len(_ly_voice) > 3:
            _ly_voice.pop(next(iter(_ly_voice)), None)
    return lysync.check(_ly_voice[key], [{**l, **(o or {})} for l, o in zip(lines, placed) if not l.get("gap") and (o or not placed)])


_ly_voice = {}


@app.get("/api/lycheck/<vid>")
def lycheck(vid):
    """Are the lyrics of this song in time with its voice? The database's times and the ones placed by the voice, both measured."""
    d = lyrics_cache.get(vid)
    if not VID_RE.match(vid) or not d or not sep_files(vid)[0].is_file():
        return jsonify(error="no lyrics or no separated voice yet"), 404
    lines = [l for l in d["lines"] if not l.get("gap")]
    out = {"database": ly_measure(vid, lines, lines)}
    fit = [a for k, a in list(LYAL_CACHE.items()) if k.startswith(vid + "|") and a.get("ok")]
    if fit:
        out["voice"] = ly_measure(vid, fit[-1]["lines"], fit[-1]["lines"])
    for c in out.values():
        if c:
            c["says"] = lysync.verdict(c)
            c.pop("lines", None)
    return jsonify(out)


_fast_db = {}


def fast_voice_db(key):
    """A quick (a few seconds) guess of where the voice is sung, without the AI separation: the voice sits in the middle of the stereo picture
    and is tonal, drums and hiss are not. Returns the loudness of that 'voice' every 0.02 s (the same kind of curve voice_times reads)."""
    import numpy as np
    if key in _fast_db:
        return _fast_db[key]
    pre, src = _loud_src(key)
    p = subprocess.run([FFMPEG, "-v", "error"] + pre + ["-i", src, "-vn", "-ac", "2", "-ar", "16000", "-f", "f32le", "pipe:1"],
                       capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    x = np.frombuffer(p.stdout, dtype=np.float32)
    x = x[: len(x) // 2 * 2].reshape(-1, 2)
    if len(x) < 16000 * 20:
        return None
    mid, side = (x[:, 0] + x[:, 1]) * .5, (x[:, 0] - x[:, 1]) * .5
    N, H = 512, 320
    n = (len(mid) - N) // H
    if n < 500:
        return None
    win = np.hanning(N).astype(np.float32)
    idx = np.arange(N)[None, :] + H * np.arange(n)[:, None]
    M = np.fft.rfft(mid[idx] * win, axis=1)
    S = np.fft.rfft(side[idx] * win, axis=1)
    lo, hi = 6, 122   # about 190 Hz - 3.8 kHz: where a voice lives
    pm, ps = (np.abs(M[:, lo:hi]) ** 2), (np.abs(S[:, lo:hi]) ** 2)
    mask = pm / (pm + 3.0 * ps + 1e-12)   # how much of each bin sits in the middle
    pw = mask * pm + 1e-12
    flat = np.exp(np.mean(np.log(pw), axis=1)) / np.mean(pw, axis=1)   # 1 = hiss, 0 = pure tones
    tonal = np.clip(1.0 - flat * 3.0, 0.05, 1.0)
    # smooth the loudness over a few frames and keep what rises above the steady background of the song
    e = np.sum(pw, axis=1) * (.25 + tonal)
    db = 10 * np.log10(e + 1e-12)
    db = np.convolve(db, np.ones(3) / 3, mode="same")
    blk = 50   # what the song does all the time (beat, pads) is the floor; the voice is what rises above it
    nb = len(db) // blk
    if nb >= 4:
        low = np.array([np.percentile(db[i * blk:(i + 1) * blk], 15) for i in range(nb)])
        low = np.convolve(np.pad(low, 2, mode="edge"), np.ones(5) / 5, mode="valid")
        floor = np.interp(np.arange(len(db)), (np.arange(nb) + .5) * blk, low)
        db = db - floor + 20.0
    db = db.astype(np.float32)
    if len(_fast_db) > 20:
        _fast_db.clear()
    _fast_db[key] = db
    return db


@app.post("/api/lyfast/<path:key>")
def lyfast(key):
    """The same answer as /api/lyalign, but in a few seconds and from the stereo picture, so it works before (or without) the AI separation."""
    if not _sep_key_ok(key):
        return jsonify(error="bad id"), 400
    try:
        body = request.get_json(silent=True) or {}
        lines = [{"t": float(l.get("t", 0)), "x": str(l.get("x", ""))[:240], "gap": bool(l.get("gap")),
                  "w": [[float(t), str(x)] for t, x in l["w"]] if l.get("w") else None} for l in (body.get("lines") or [])[:500]]
        db = fast_voice_db(key)
        if db is None:
            return jsonify(ok=False, error="Could not listen to this song")
        r = voice_times(db, lines)
    except Exception as e:  # noqa: BLE001
        return jsonify(ok=False, error=str(e)[:200])
    if not r:
        return jsonify(ok=False, error="The voice could not be followed in this song")
    return jsonify(ok=True, shift=r[0], lines=r[1])



def sep_wait(key, job=None, timeout=600):
    """For the karaoke: separate a song and wait. Returns (voice, music without voice) as (2, n) float32 arrays, or None."""
    import numpy as np
    st = sep_request(key, first=True)
    t0 = time.time()
    while st.get("status") == "working" and time.time() - t0 < timeout:
        if job is not None:
            job["step"] = st.get("step") or "Separating the voice…"
        time.sleep(0.4)
        st = sep_request(key)
    if st.get("status") != "done":
        return None
    out = []
    for f in sep_files(key):
        p = subprocess.run([FFMPEG, "-v", "error", "-i", str(f), "-ac", "2", "-ar", "44100", "-f", "f32le", "pipe:1"],
                           capture_output=True, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        a = np.frombuffer(p.stdout, dtype=np.float32)
        out.append(np.ascontiguousarray(a[: len(a) // 2 * 2].reshape(-1, 2).T))
    return tuple(out)


# ======================================================================
#  Widgets (Layout Studio): your own videos are converted once to a small, safe mp4 and kept in <app folder>\widgets
# ======================================================================
WIDGET_DIR = APP_DIR / "widgets"
WIDGET_FILE = re.compile(r"^w[a-z0-9]{6,16}\.mp4$")


@app.post("/api/widget/upload")
def widget_upload():
    data = request.get_data(cache=False)
    if not data or len(data) > 600 * 1024 * 1024:
        return jsonify(error="That video is empty or too big (600 MB at most)"), 400
    if not FFMPEG:
        return jsonify(error="The video converter (ffmpeg) is missing"), 500
    WIDGET_DIR.mkdir(parents=True, exist_ok=True)
    wid = "w" + uuid.uuid4().hex[:10]
    src, out = WIDGET_DIR / (wid + ".src"), WIDGET_DIR / (wid + ".mp4")
    src.write_bytes(data)
    try:
        r = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-t", "900", "-vf", "scale='min(1280,iw)':-2",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(out)],
                           capture_output=True, timeout=600, creationflags=0x08000000 if os.name == "nt" else 0)
    except Exception:  # noqa: BLE001
        r = None
    finally:
        try:
            src.unlink()
        except OSError:
            pass
    if r is None or r.returncode != 0 or not out.exists():
        out.unlink(missing_ok=True)
        return jsonify(error="Could not read that video"), 400
    return jsonify(file=out.name, mb=round(out.stat().st_size / 1048576, 1))


@app.get("/widget/<name>")
def widget_file(name):
    if not WIDGET_FILE.match(name):
        abort(404)
    return send_from_directory(WIDGET_DIR, name, conditional=True, max_age=0)


@app.post("/api/widget/delete")
def widget_delete():
    name = str((request.get_json(force=True, silent=True) or {}).get("file") or "")
    if WIDGET_FILE.match(name):
        (WIDGET_DIR / name).unlink(missing_ok=True)
    return jsonify(ok=True)


TV_PAGE = """<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/dlc/visuals/tv.css">
<style>html,body{margin:0;height:100%;overflow:hidden;background:#101010}</style></head><body><script src="/dlc/visuals/tv.js"></script><script>
let scene = null;
function tvPlay(p){
  const r = document.documentElement.style; r.setProperty('--sel', p.sel || '#5566cc'); r.setProperty('--sel2', p.sel2 || '#33aaaa');
  if(scene) scene.stop();
  const mine = scene = MsTV.show(p.kind, p.song || {}, {w: innerWidth, h: innerHeight, mount: document.body, px: +p.px, py: +p.py, desk: true,
    shape: polys => pywebview.api.tv_shape(polys), done: () => { if(scene === mine) pywebview.api.tv_done(); }});
}
</script></body></html>"""


@app.get("/tvwin")
def tv_window_page():   # the own window of the new-song television / gramophone on the desktop (Visual extras add-on)
    return TV_PAGE


@app.get("/introwin")
def intro_page():  # the song intro's own see-through window on the desktop
    return send_from_directory(RES_DIR, "index.html")


@app.post("/api/mini/sync")
def mini_sync():
    state = request.get_json(force=True, silent=True)
    with mini_cv:
        if isinstance(state, dict) and len(json.dumps(state)) < 60000:
            mini["state"] = state
            mini["ver"] += 1
            mini_cv.notify_all()
        cmds, mini["cmds"] = mini["cmds"], []
        watching = mini["watchers"] > 0 or time.time() - mini["seen"] < 3
    return jsonify(cmds=cmds, watching=watching)


@app.get("/api/mini/events")
def mini_events(phone=False):
    """The mini window listens here: every change of state arrives at once (server-sent events)."""
    def gen():
        last = -1
        with mini_cv:
            mini["watchers"] += 1
        if phone:
            phone_live["n"] += 1
        try:
            while True:
                with mini_cv:
                    woke = True
                    if mini["ver"] == last:
                        woke = mini_cv.wait(timeout=15)
                    ver, st = mini["ver"], mini["state"]
                if ver != last:
                    last = ver
                    yield f"data: {json.dumps(st)}\n\n"
                elif not woke:
                    yield ": still here\n\n"
        finally:
            with mini_cv:
                mini["watchers"] -= 1
            if phone:
                phone_live["n"] = max(0, phone_live["n"] - 1)
    return Response(gen(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/mini/cmdwait")
def mini_cmdwait():
    """The main window waits here for a press in the mini window: it is handed over the moment it happens."""
    with mini_cv:
        if not mini["cmds"]:
            mini_cv.wait(timeout=20)
        cmds, mini["cmds"] = mini["cmds"], []
    return jsonify(cmds=cmds)


@app.get("/api/mini/state")
def mini_state():
    mini["seen"] = time.time()
    return jsonify(mini["state"])


def push_cmd(c):
    """A button press from the mini window or the phone, handed to the main window."""
    if not isinstance(c, dict) or c.get("cmd") not in MINI_CMDS:
        return
    item = {"cmd": c["cmd"], "v": c.get("v") if isinstance(c.get("v"), (int, float)) and not isinstance(c.get("v"), bool) else 0, "k": str(c.get("k") or "")[:40]}
    def one(t):
        if not (isinstance(t, dict) and (VID_RE.match(str(t.get("id") or "")) or str(t.get("id") or "").startswith("local:"))):
            return None
        o = {k: str(t.get(k) or "")[:300] for k in ("id", "title", "channel", "thumb")}
        o["duration"] = t["duration"] if isinstance(t.get("duration"), (int, float)) and not isinstance(t.get("duration"), bool) else 0
        return o
    if one(c.get("t")):
        item["t"] = one(c["t"])
    if isinstance(c.get("ts"), list):   # a whole list (a playlist or mix opened on the phone): it replaces the queue
        item["ts"] = [x for x in (one(t) for t in c["ts"][:60]) if x]
    if isinstance(c.get("i"), int) and 0 <= c["i"] < 5000:
        item["i"] = c["i"]
    with mini_cv:
        if len(mini["cmds"]) < 50:
            mini["cmds"].append(item)
            mini_cv.notify_all()


@app.post("/api/mini/cmd")
def mini_cmd():
    push_cmd(request.get_json(force=True, silent=True))
    return jsonify(ok=True)


# ======================================================================
#  Phone: use the player of this PC from a phone on the same Wi-Fi (/phone). Off until you switch it on in Settings > Phone.
#  The phone enters a 6-digit PIN shown on the PC once; after that it is remembered (a cookie). Only addresses of your own network
#  are accepted, and never anything that comes through a tunnel.
# ======================================================================
PHONE_FILE = APP_DIR / "phone.json"
phone = {"on": False, "pin": "", "tokens": {}, "fails": {}}
phone_lock = threading.Lock()
PHONE_PREFIXES = ("/api/phone/", "/api/search", "/api/proxy/", "/api/recommend", "/api/mixes/", "/api/mix", "/api/artist-page", "/api/blend-mix",
                  "/api/album/", "/api/data", "/assets/")


def phone_load():
    try:
        d = json.loads(PHONE_FILE.read_text(encoding="utf-8"))
        phone["on"] = bool(d.get("on"))
        phone["tokens"] = {str(k): str(v)[:40] for k, v in (d.get("tokens") or {}).items()}
    except (OSError, ValueError):
        pass


def phone_save():
    try:
        PHONE_FILE.write_text(json.dumps({"on": phone["on"], "tokens": phone["tokens"]}), encoding="utf-8")
    except OSError:
        pass


phone_load()


def lan_request():
    """True for a request from a device on this PC's own network (not the PC itself, not through a tunnel)."""
    import ipaddress
    if any(h in request.headers for h in FORWARD_HEADERS):
        return False
    try:
        ip = ipaddress.ip_address((request.remote_addr or "").split("%")[0])
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return (ip.is_private or ip.is_link_local) and not ip.is_loopback


def is_phone():
    return phone["on"] and lan_request() and request.cookies.get("mm_phone", "") in phone["tokens"]


def phone_urls():
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if a[4][0] not in ips and not a[4][0].startswith(("127.", "169.254.")):
                ips.append(a[4][0])
    except OSError:
        pass
    return [f"http://{ip}:{PORT}/phone" for ip in ips if not ip.startswith("127.")]


# ---------- Phone: take the music with you (download the saved MP3s and the liked songs to the phone, play them later with no PC and no Wi-Fi) ----------
# A web page cannot keep a music library for offline use over plain http, so the phone saves real MP3 files (Files app) that any player can play.
offline_prep = {"state": "idle", "done": 0, "total": 0, "current": "", "failed": 0, "saved": 0, "pct": 0, "errors": [], "cancel": False}
offline_lock = threading.Lock()
offline_fail = {}   # YouTube id -> why the last download of it failed


def _tkey(s):
    return re.sub(r"[\W_]+", "", (s or "").lower())   # letters and digits of every language (Japanese, Korean, accents...)


SAVED_MAP_FILE = APP_DIR / "saved_map.json"
saved_map = {}   # YouTube id -> the MP3 file name it was saved as (exact: no guessing from the title)
saved_map_lock = threading.Lock()
try:
    saved_map.update({str(k): str(v) for k, v in json.loads(SAVED_MAP_FILE.read_text(encoding="utf-8")).items()})
except (OSError, ValueError):
    pass


def saved_map_set(vid, name):
    with saved_map_lock:
        saved_map[vid] = name
        try:
            SAVED_MAP_FILE.write_text(json.dumps(saved_map, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


def _match_file(title, keys, vid=None, names=None):
    if vid and names is not None and saved_map.get(vid) in names:
        return saved_map[vid]
    tk = _tkey(title)
    def same(k):
        if not tk or not k:
            return False
        if k == tk:
            return True
        lo, hi = sorted((len(k), len(tk)))
        return lo >= 10 and lo / hi >= 0.7 and (tk in k or k in tk)   # a clear match, never a short name inside a long one
    return next((n for k, n in keys if same(k)), None)


def playlist_songs(pid):
    d = load_data()
    if pid == "liked":
        return [t for t in (d.get("favorites") or []) if isinstance(t, dict)]
    p = find_playlist(d, pid)
    return [t for t in (p.get("tracks") if p else []) or [] if isinstance(t, dict)]


def offline_listing(pid=None):
    files = sorted(MUSIC_DIR.glob("*.mp3"), key=lambda p: -p.stat().st_mtime)
    saved = [{"name": p.name, "size": p.stat().st_size} for p in files]
    keys = [(_tkey(p.stem), p.name) for p in files]
    names = {p.name for p in files}
    liked = []
    for t in playlist_songs(pid or "liked"):
        liked.append({"id": t.get("id"), "title": t.get("title"), "channel": t.get("channel"), "file": _match_file(t.get("title"), keys, t.get("id"), names)})
    return saved, liked


def mp3_problem(path, expected=0):
    """None when the MP3 plays through, else a short reason (cut short, damaged...). Decodes the whole file with the bundled ffmpeg."""
    if not FFMPEG:
        return None
    try:
        p = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path), "-f", "null", "-"], capture_output=True, text=True, timeout=180,
                           creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    except Exception:  # noqa: BLE001
        return None
    times = re.findall(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr or "")
    dec = (int(times[-1][0]) * 3600 + int(times[-1][1]) * 60 + float(times[-1][2])) if times else 0
    if p.returncode != 0 or dec < 3:
        return "damaged or empty file"
    if expected and expected >= 10 and dec < 0.88 * expected:
        return "cut short (%d:%02d of %d:%02d): the download was interrupted" % (dec // 60, dec % 60, expected // 60, expected % 60)
    return None


def check_playlist(pid, deep=True):
    """Every song of a playlist: ok / missing (with the reason of the last failure) / damaged / double (two songs share one file)."""
    _, rows = offline_listing(pid)
    dur = {t.get("id"): t.get("duration") or 0 for t in playlist_songs(pid)}
    seen, out = {}, []
    for r in rows:
        st = {"id": r["id"], "title": r["title"], "file": r["file"], "state": "ok", "why": ""}
        if not r["file"]:
            st["state"], st["why"] = "missing", offline_fail.get(r["id"], "not downloaded yet")
        elif r["file"] in seen and seen[r["file"]] != r["id"]:
            st["state"], st["why"] = "double", "the same file as another song of this playlist"
        else:
            seen[r["file"]] = r["id"]
        out.append(st)
    if deep:
        todo = [st for st in out if st["state"] == "ok"][:400]
        with ThreadPoolExecutor(2) as pool:
            res = list(pool.map(lambda st: mp3_problem(MUSIC_DIR / st["file"], dur.get(st["id"], 0)), todo))
        for st, why in zip(todo, res):
            if why:
                st["state"], st["why"] = "damaged", why
    return out


@app.get("/api/playlist/<pid>/check")
def playlist_check(pid):
    songs = check_playlist(pid, deep=True)
    counts = {k: sum(1 for s in songs if s["state"] == k) for k in ("ok", "missing", "damaged", "double")}
    return jsonify(songs=songs, counts=counts, total=len(songs))


@app.post("/api/playlist/<pid>/fix")
def playlist_fix(pid):
    """Deletes the damaged MP3 files of a playlist and downloads everything that is missing or damaged again."""
    with offline_lock:
        if offline_prep["state"] == "running":
            return jsonify(dict(offline_prep))
    songs = check_playlist(pid, deep=True)
    redo = []
    for s in songs:
        if s["state"] == "damaged" and s["file"]:
            try:
                (MUSIC_DIR / s["file"]).unlink()
            except OSError:
                pass
            with saved_map_lock:
                saved_map.pop(s["id"], None)
        if s["state"] in ("damaged", "missing") and VID_RE.match(s.get("id") or ""):
            redo.append({"id": s["id"], "title": s["title"]})
    if not redo:
        return jsonify(state="done", done=0, total=0, current="", failed=0)
    with offline_lock:
        offline_prep.update(state="running", done=0, total=len(redo), current="", failed=0, saved=0, pct=0, errors=[], cancel=False)
    threading.Thread(target=offline_prepare_run, args=(redo[:300],), daemon=True).start()
    return jsonify(dict(offline_prep))


@app.get("/api/phone/offline")
def phone_offline():
    saved, liked = offline_listing()
    return jsonify(saved=saved, liked=liked, mb=round(sum(x["size"] for x in saved) / 1e6, 1), prep=dict(offline_prep))


def friendly_error(msg):
    m = (msg or "").lower()
    if "confirm your age" in m or "sign in" in m or ("age" in m and "restrict" in m):
        return "age-restricted: YouTube wants a login"
    if "private" in m:
        return "private video"
    if "country" in m or "geo" in m:
        return "blocked in your country"
    if "unavailable" in m or "removed" in m or "does not exist" in m or "no longer available" in m:
        return "removed or unavailable on YouTube"
    if "429" in m or "too many requests" in m:
        return "YouTube is limiting downloads: wait a few minutes, then try again"
    if "403" in m or "forbidden" in m:
        return "YouTube refused (403): try again later"
    if "ffmpeg" in m or "postprocess" in m:
        return "could not make the MP3 (ffmpeg)"
    if "timed out" in m or "urlopen" in m or "getaddrinfo" in m or "network" in m:
        return "network problem"
    return (re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?(\S+:\s*)?", "", msg or "")[:100]) or "failed"


def offline_prepare_run(todo):
    try:
        for t in todo:
            with offline_lock:
                if offline_prep.get("cancel"):
                    break
                offline_prep["current"] = str(t.get("title") or "")[:80]
                offline_prep["pct"] = 0
            ok, err = False, ""
            for attempt in (1, 2):   # a song that fails gets one more try after a short pause
                jid = uuid.uuid4().hex[:8]
                with jobs_lock:
                    jobs[jid] = {"id": jid, "title": str(t.get("title") or t["id"])[:200], "status": "working", "error": ""}
                run_save(jid, t["id"], on_pct=lambda p: offline_prep.__setitem__("pct", max(0, min(100, p))))   # one song at a time: light on the PC
                st = jobs.get(jid, {})
                if st.get("status") == "done":
                    ok = True
                    break
                err = st.get("error") or ""
                if offline_prep.get("cancel") or "unavailable" in err.lower() or "private" in err.lower():
                    break   # no use trying again
                if attempt == 1:
                    time.sleep(3)
            with offline_lock:
                offline_prep["done"] += 1
                if ok:
                    offline_prep["saved"] += 1
                else:
                    offline_prep["failed"] += 1
                    offline_fail[t.get("id")] = friendly_error(err)
                    if len(offline_prep["errors"]) < 150:
                        offline_prep["errors"].append({"t": str(t.get("title") or "")[:90], "why": friendly_error(err), "raw": err[:160]})
            time.sleep(0.4)   # gentle with YouTube
    finally:
        with offline_lock:
            offline_prep["state"] = "done"
            offline_prep["current"] = ""


@app.post("/api/phone/offline/prepare")
def phone_offline_prepare():
    """Saves the liked songs that are not MP3 files on the PC yet (so the phone can download them)."""
    with offline_lock:
        if offline_prep["state"] == "running":
            return jsonify(dict(offline_prep))
    pid = str((request.get_json(force=True, silent=True) or {}).get("playlist") or "liked")
    _, liked = offline_listing(pid)
    todo = [t for t in liked if not t["file"] and VID_RE.match(t.get("id") or "")][:300]
    if not todo:
        return jsonify(state="done", done=0, total=0, current="", failed=0)
    with offline_lock:
        offline_prep.update(state="running", done=0, total=len(todo), current="", failed=0, saved=0, pct=0, errors=[], cancel=False)
    threading.Thread(target=offline_prepare_run, args=(todo,), daemon=True).start()
    return jsonify(dict(offline_prep))


# ---------- Send songs to iTunes / Apple Music (then the iPhone gets them by cable sync, in its own Music app, no Files app) ----------
ITUNES_MEDIA = Path.home() / "Music" / "iTunes" / "iTunes Media"


def itunes_autoadd():
    """iTunes' own "Automatically Add to iTunes" folder (its name depends on the language), or None."""
    try:
        if ITUNES_MEDIA.is_dir():
            for d in ITUNES_MEDIA.iterdir():
                if d.is_dir() and (d.name.lower().startswith("automatically add") or "itunes" in d.name.lower()) and d.name.lower() not in ("itunes media",):
                    return d
    except OSError:
        pass
    return None


def export_name(t, stem):
    """A short, clean file name: 'Artist - Title.mp3' (long or odd names make iTunes / Apple Music skip files)."""
    title = str(t.get("title") or stem)
    a = artist_of(t) if t.get("channel") is not None else ""
    name = title.split(" - ", 1)[1] if a and " - " in title else title
    base = f"{a} - {name}" if a else name
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", base)
    base = re.sub(r"\s+", " ", base).strip(" .")[:90]
    return (base or stem[:90] or "song") + ".mp3"


def export_mp3(src, dst, t, album):
    """Writes a clean copy for iTunes / Apple Music: audio only, no chapters, no odd tags, plain ID3 title / artist / album (bundled ffmpeg). Plain copy if that fails."""
    import shutil
    title = str(t.get("title") or src.stem)
    a = artist_of(t) if t.get("channel") is not None else ""
    name = (title.split(" - ", 1)[1] if a and " - " in title else title)[:120] or src.stem
    if FFMPEG:
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", str(src), "-map", "0:a:0", "-map_metadata", "-1", "-map_chapters", "-1", "-c:a", "copy",
               "-id3v2_version", "3", "-write_id3v1", "1", "-metadata", f"title={name}", "-metadata", f"album={album[:80]}"]
        if a:
            cmd += ["-metadata", f"artist={a}"]
        try:
            subprocess.run(cmd + [str(dst)], capture_output=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            if dst.exists() and dst.stat().st_size > 1000:
                return True
        except Exception:  # noqa: BLE001
            pass
        try:
            dst.unlink()
        except OSError:
            pass
    try:
        shutil.copy2(src, dst)
        return True
    except OSError:
        return False


@app.get("/api/itunes/status")
def itunes_status():
    """Live checks for the guide: is iTunes open, does Windows see the iPhone, how many songs iTunes holds, how big is my export copy."""
    def run(cmd):
        try:
            return (subprocess.run(cmd, capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0).stdout or b"").decode("utf-8", "ignore")   # bytes: the tasklist text is in the local code page
        except Exception:  # noqa: BLE001
            return ""
    out = {"installed": itunes_installed(), "running": False, "phone": False, "library": 0, "export_mb": 0}
    if os.name == "nt":
        with ThreadPoolExecutor(2) as pool:
            f1 = pool.submit(run, ["tasklist", "/FI", "IMAGENAME eq iTunes.exe", "/NH"])
            f2 = pool.submit(run, ["powershell", "-NoProfile", "-Command", "(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match 'iPhone' } | Measure-Object).Count"])
            out["running"] = "itunes.exe" in f1.result().lower()
            try:
                out["phone"] = int((f2.result() or "0").strip() or 0) > 0
            except ValueError:
                pass
    try:
        out["library"] = sum(1 for p in (ITUNES_MEDIA / "Music").rglob("*") if p.suffix.lower() in (".mp3", ".m4a"))
        out["export_mb"] = round(dir_size(MUSIC_DIR / "For iTunes") / 1e6)
    except OSError:
        pass
    return jsonify(out)


@app.post("/api/itunes/cleanup")
def itunes_cleanup():
    """Deletes my export copies (Music\\MsCH.mp3\\For iTunes). iTunes keeps its own copy of every song."""
    f = MUSIC_DIR / "For iTunes"
    mb = round(dir_size(f) / 1e6) if f.exists() else 0
    shutil.rmtree(f, ignore_errors=True)
    return jsonify(ok=True, freed_mb=mb)


def itunes_installed():
    cands = [Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "iTunes" / "iTunes.exe",
             Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WindowsApps" / "iTunes.exe"]
    try:
        return any(p.exists() for p in cands)
    except OSError:
        return False


@app.post("/api/itunes/open")
def itunes_open():
    """what = 'itunes' (start iTunes, or open its Microsoft Store page) or 'folder' (the For iTunes folder)."""
    what = str((request.get_json(force=True, silent=True) or {}).get("what") or "itunes")
    try:
        if what == "autoadd":
            f = itunes_autoadd()
            if f:
                os.startfile(f)  # type: ignore[attr-defined]
                return jsonify(ok=True)
            return jsonify(error="none"), 404
        if what == "folder":
            f = MUSIC_DIR / "For iTunes"
            f.mkdir(parents=True, exist_ok=True)
            os.startfile(f)  # type: ignore[attr-defined]
            return jsonify(ok=True)
        for p in (Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "iTunes" / "iTunes.exe",
                  Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WindowsApps" / "iTunes.exe"):
            if p.exists():
                os.startfile(p)  # type: ignore[attr-defined]
                return jsonify(ok=True, opened="itunes")
        try:
            os.startfile("shell:AppsFolder\\AppleInc.iTunes_nzyj5cx40ttqa!iTunes")  # type: ignore[attr-defined]
            return jsonify(ok=True, opened="itunes")
        except OSError:
            os.startfile("ms-windows-store://pdp/?productid=9PB2MZ1ZMB1S")  # type: ignore[attr-defined]
            return jsonify(ok=True, opened="store")
    except Exception as e:  # noqa: BLE001
        return jsonify(error=type(e).__name__), 500


@app.post("/api/itunes/send")
def itunes_send():
    """Copies the MP3 files of a playlist (or all saved MP3s) to iTunes' auto-add folder; without iTunes, to a folder that is opened, with a playlist file."""
    import shutil
    d = request.get_json(force=True, silent=True) or {}
    pid = str(d.get("playlist") or "liked")
    if pid == "all":
        saved, _ = offline_listing()
        rows, name, missing = [{"file": x["name"], "title": Path(x["name"]).stem, "channel": ""} for x in saved], "MsCH.mp3", 0
    else:
        _, rows = offline_listing(pid)
        pl = find_playlist(load_data(), pid) if pid != "liked" else None
        name = "Liked songs" if pid == "liked" else str((pl or {}).get("name") or "Playlist")
        missing = sum(1 for r in rows if not r["file"])
        rows = [r for r in rows if r["file"]]
    total = len(rows) + missing
    dur = {t.get("id"): t.get("duration") or 0 for t in playlist_songs(pid)} if pid != "all" else {}
    with ThreadPoolExecutor(2) as pool:   # a cut-short or broken file would make iTunes skip the song: check them first
        probs = list(pool.map(lambda r: mp3_problem(MUSIC_DIR / r["file"], dur.get(r.get("id"), 0)), rows[:400]))
    damaged = [{"t": r["title"], "why": w} for r, w in zip(rows, probs) if w]
    rows = [r for r, w in zip(rows, probs) if not w] + rows[400:]
    if not rows:
        return jsonify(error="none", missing=missing, damaged=len(damaged)), 404
    auto = itunes_autoadd()
    safe = re.sub(r'[\\/:*?"<>|]+', " ", name).strip()[:60] or "MsCH"
    target = auto or (MUSIC_DIR / "For iTunes" / safe)
    target.mkdir(parents=True, exist_ok=True)
    if not auto:   # our own export folder: start clean, so an older export never leaves duplicates behind
        for old in list(target.glob("*.mp3")) + list(target.glob("*.m3u8")):
            try:
                old.unlink()
            except OSError:
                pass
    sent, names, failed, used = 0, [], [], set()
    for r in rows:
        src = MUSIC_DIR / r["file"]
        base = export_name(r, Path(r["file"]).stem)
        dst, n = target / base, 2
        while base.lower() in used:   # two songs with the same name
            base = f"{Path(export_name(r, Path(r['file']).stem)).stem} ({n}).mp3"
            dst, n = target / base, n + 1
        used.add(base.lower())
        if dst.exists() or export_mp3(src, dst, r, name):
            sent += 1
            names.append(base)
        else:
            failed.append(r["file"])
    if not auto:
        try:
            (target / f"{safe}.m3u8").write_text("#EXTM3U\n" + "\n".join(names) + "\n", encoding="utf-8")
        except OSError:
            pass
        try:
            if os.name == "nt":
                os.startfile(target)  # type: ignore[attr-defined]
        except OSError:
            pass
    return jsonify(ok=True, sent=sent, total=total, missing=missing, damaged=len(damaged), damaged_list=damaged[:30], failed=failed[:20], auto=bool(auto), folder=str(target), installed=itunes_installed())


@app.post("/api/playlist/<pid>/download")
def playlist_download(pid):
    """Saves every song of a playlist as an MP3 in the music folder (one at a time, songs that are already there are skipped)."""
    with offline_lock:
        if offline_prep["state"] == "running":
            return jsonify(dict(offline_prep))
    songs = playlist_songs(pid)
    if not songs:
        return jsonify(error="no songs"), 404
    _, rows = offline_listing(pid)
    todo = [t for t in rows if not t["file"] and VID_RE.match(t.get("id") or "")][:300]
    if not todo:
        return jsonify(state="done", done=0, total=0, current="", failed=0, have=len(rows))
    with offline_lock:
        offline_prep.update(state="running", done=0, total=len(todo), current="", failed=0, saved=0, pct=0, errors=[], cancel=False)
    threading.Thread(target=offline_prepare_run, args=(todo,), daemon=True).start()
    return jsonify({**offline_prep, "have": len(rows) - len(todo)})


@app.post("/api/phone/offline/cancel")
def phone_offline_cancel():
    with offline_lock:
        offline_prep["cancel"] = True
    return jsonify(dict(offline_prep))


@app.get("/api/phone/offline/status")
def phone_offline_status():
    return jsonify(dict(offline_prep))


@app.get("/api/phone/offline/file/<path:name>")
def phone_offline_file(name):
    if not name.lower().endswith(".mp3"):
        abort(404)
    return send_from_directory(MUSIC_DIR, name, as_attachment=True, conditional=True)


@app.get("/api/phone/offline/zip")
def phone_offline_zip():
    """All saved MP3s (or only the liked songs' files with ?only=liked) in one zip (no compression: MP3 is compressed already)."""
    import tempfile
    import zipfile
    tmpdir = Path(tempfile.gettempdir())
    for old in tmpdir.glob("msch_music_*.zip"):   # leftovers of earlier downloads
        try:
            if time.time() - old.stat().st_mtime > 3600:
                old.unlink()
        except OSError:
            pass
    pl = request.args.get("playlist")
    saved, liked = offline_listing(pl)
    names = [x["file"] for x in liked if x["file"]] if (pl or request.args.get("only") == "liked") else [x["name"] for x in saved]
    names = list(dict.fromkeys(names))[:1500]
    if not names:
        return jsonify(error="nothing to download yet"), 404
    fd, tmp = tempfile.mkstemp(prefix="msch_music_", suffix=".zip")
    os.close(fd)
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for n in names:
            z.write(MUSIC_DIR / n, n)
    from flask import send_file
    resp = send_file(tmp, as_attachment=True, download_name="MsCH music.zip", mimetype="application/zip")

    def clean():
        try:
            os.remove(tmp)
        except OSError:
            pass
    resp.call_on_close(clean)
    return resp


@app.get("/phone.webmanifest")
def phone_manifest():
    """Makes the phone page installable (Add to Home Screen): it then opens like an app, full screen."""
    if not is_local() and not (phone["on"] and lan_request()):
        abort(403)
    m = {"name": "MsCH.mp3", "short_name": "MsCH", "start_url": "/phone", "scope": "/", "display": "standalone", "orientation": "any",
         "background_color": "#0e1015", "theme_color": "#101218", "icons": [{"src": "/assets/logo.png", "sizes": "256x256", "type": "image/png", "purpose": "any"}]}
    return app.response_class(json.dumps(m), mimetype="application/manifest+json")


@app.get("/phone")
def phone_page():
    if not is_local() and not (phone["on"] and lan_request()):
        abort(403)
    return send_from_directory(RES_DIR, "phone.html", max_age=0)


@app.get("/api/phone/info")
def phone_info():
    if not is_local():
        abort(403)
    return jsonify(on=phone["on"], pin=phone["pin"] if phone["on"] else "", urls=phone_urls(), devices=len(phone["tokens"]),
                   names=list(phone["tokens"].values())[-6:], live=phone_live["n"] > 0 or time.time() - phone_live["t"] < 10)


@app.post("/api/phone/set")
def phone_set():
    if not is_local():
        abort(403)
    b = request.get_json(force=True, silent=True) or {}
    with phone_lock:
        if "on" in b:
            phone["on"] = bool(b["on"])
            phone["pin"] = f"{secrets.randbelow(10**6):06d}" if phone["on"] else ""
            phone["fails"].clear()
        if b.get("newpin") and phone["on"]:
            phone["pin"] = f"{secrets.randbelow(10**6):06d}"
        if b.get("forget"):
            phone["tokens"].clear()
        phone_save()
    return phone_info()


@app.post("/api/phone/pair")
def phone_pair():
    if is_local() or not (phone["on"] and lan_request()):
        abort(403)
    b = request.get_json(force=True, silent=True) or {}
    ip = request.remote_addr or ""
    now = time.time()
    with phone_lock:
        tries = [t for t in phone["fails"].get(ip, []) if now - t < 600]
        phone["fails"][ip] = tries
        every = sum(1 for v in phone["fails"].values() for t in v if now - t < 600)
        if len(tries) >= 5 or every >= 20:
            return jsonify(error="Too many tries. Wait a few minutes."), 429
        if not phone["pin"] or not hmac.compare_digest(str(b.get("pin") or ""), phone["pin"]):
            tries.append(now)
            return jsonify(error="That PIN is not right"), 403
        tok = secrets.token_urlsafe(24)
        phone["tokens"][tok] = (str(b.get("name") or "Phone")[:20] or "Phone")
        phone["pin"] = f"{secrets.randbelow(10**6):06d}"   # a PIN works once
        phone_save()
    r = jsonify(ok=True)
    r.set_cookie("mm_phone", tok, max_age=60 * 60 * 24 * 90, httponly=True, samesite="Lax")
    return r


@app.get("/api/phone/me")
def phone_me():
    phone_live["t"] = time.time()
    return jsonify(ok=True, state=mini["state"], home=bool(is_local()))


@app.get("/api/phone/state")
def phone_state():
    mini["seen"] = time.time()
    phone_live["t"] = time.time()
    return jsonify(mini["state"])


@app.get("/api/phone/events")
def phone_events():
    phone_live["t"] = time.time()
    return mini_events(True)


@app.post("/api/phone/cmd")
def phone_cmd():
    phone_live["t"] = time.time()
    push_cmd(request.get_json(force=True, silent=True))
    return jsonify(ok=True)


LOG_FILE = APP_DIR / "mishamp3.log"
WEB_CACHE_DIRS = ("Cache", "Code Cache", "GPUCache", "DawnGraphiteCache", "DawnWebGPUCache")  # inside webview_data
WEB_CACHE_TOP = ("ShaderCache", "GrShaderCache", "GPUPersistentCache", "component_crx_cache")
CLEAR_FLAG = APP_DIR / "clear-web-cache.flag"


def web_cache_paths():
    root = APP_DIR / "webview_data" / "EBWebView"
    return [root / "Default" / n for n in WEB_CACHE_DIRS] + [root / n for n in WEB_CACHE_TOP]


def dir_size(p):
    try:
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    except OSError:
        return 0


@app.get("/api/cache")
def cache_info():
    return jsonify(links=len(stream_cache), lists=len(mix_cache) + len(artist_cache) + len(rec_cache),
                   log=LOG_FILE.stat().st_size if LOG_FILE.exists() else 0,
                   web=sum(dir_size(p) for p in web_cache_paths()), flagged=CLEAR_FLAG.exists())


# ---------- Troubleshooting: one check of the whole app (Settings > App > Something wrong?) ----------
def _doc_net(url, timeout=6):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MsCH.mp3/1.0 (music player)"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return 200 <= r.status < 400
    except Exception:  # noqa: BLE001
        return False


@app.get("/api/doctor")
def doctor():
    """Every part the app needs, each with ok / warn / bad, a line for people and, when the app can fix it, a fix key."""
    from concurrent.futures import ThreadPoolExecutor
    out = []
    def add(part, state, say, fix=""):
        out.append({"part": part, "state": state, "say": say, "fix": fix})
    add("App", "ok", "Version " + APP_VERSION + ", running")
    try:
        ok = Path(FFMPEG).is_file()
        add("Audio tools (ffmpeg)", "ok" if ok else "bad", "Found" if ok else "Missing: saving MP3s, volume leveling and lyrics timing cannot work. Reinstall the app.")
    except Exception:  # noqa: BLE001
        add("Audio tools (ffmpeg)", "bad", "Missing. Reinstall the app.")
    add("Song finder (yt-dlp)", "ok", "Version " + str(getattr(yt_dlp.version, "__version__", "?")))
    w = bot_wait()
    if w:
        add("YouTube", "warn", f"YouTube asked to confirm you are not a bot; the app waits {w // 60 + 1} min before asking again. Songs play in YouTube's own player meanwhile.", "ytgate")
    with ThreadPoolExecutor(max_workers=6) as ex:
        nets = dict(zip(("yt", "sc", "lrclib", "netease", "deezer", "wiki"), ex.map(_doc_net, (
            "https://www.youtube.com/generate_204", "https://soundcloud.com/", "https://lrclib.net/api/search?q=test",
            "https://music.163.com/", "https://api.deezer.com/search?q=test&limit=1", "https://en.wikipedia.org/"))))
    if not nets["yt"]:
        add("Internet / YouTube", "bad", "YouTube does not answer: check the internet connection, a VPN or a firewall.")
    elif not w:
        add("Internet / YouTube", "ok", "Reachable")
    add("SoundCloud", "ok" if nets["sc"] else "warn", "Reachable" if nets["sc"] else "Does not answer: SoundCloud results are left out of search.")
    lyr = [n for n, k in (("LRCLIB", "lrclib"), ("NetEase", "netease")) if nets[k]]
    add("Lyrics sources", "ok" if len(lyr) == 2 else "warn" if lyr else "bad", ("Reachable: " + ", ".join(lyr)) if lyr else "None answers: lyrics cannot be found right now.")
    add("Author pages", "ok" if nets["deezer"] and nets["wiki"] else "warn", "Reachable" if nets["deezer"] and nets["wiki"] else "Deezer or Wikipedia does not answer: author pages stay short.")
    if sep_available():
        st = "ok"
        say = "Installed"
        try:
            if _sep_proc.get("p") is not None and _sep_proc["p"].poll() is not None:
                st, say = "warn", "Installed, but it stopped. Restart it."
        except Exception:  # noqa: BLE001
            pass
        add("Voice engine (lyrics timing, karaoke)", st, say, "seprestart" if st != "ok" else "")
    else:
        add("Voice engine (lyrics timing, karaoke)", "warn", "Not installed: lyrics are timed only roughly. Settings > Add-ons > AI voice separation.")
    fails = [v for v in list(fail_why.values()) if time.time() - v[2] < 600]
    if len(fails) >= 3:
        add("Recent songs", "warn", f"{len(fails)} songs failed to play in the last 10 minutes. Forgetting old links often helps.", "links")
    else:
        add("Recent songs", "ok", "Playing normally")
    try:
        free = shutil.disk_usage(str(APP_DIR)).free
        add("Disk space", "ok" if free > 2e9 else "warn" if free > 3e8 else "bad", f"{free / 1e9:.1f} GB free" + ("" if free > 2e9 else ": deleting the cache below frees some."), "" if free > 2e9 else "cache")
    except Exception:  # noqa: BLE001
        pass
    return jsonify(checks=out)


@app.post("/api/doctor/fix/<what>")
def doctor_fix(what):
    if what == "links":
        stream_cache.clear()
        fail_why.clear()
    elif what == "ytgate":
        bot_over()
    elif what == "seprestart":
        try:
            sep_stop()
        except Exception:  # noqa: BLE001
            pass
    elif what == "lyrics":
        LYAL_CACHE.clear()
    else:
        abort(404)
    return jsonify(ok=True)


@app.post("/api/cache/clear")
def cache_clear():
    """Forgets song links, mix / recommendation lists and the log. The window's own cache is deleted
    the next time the app starts (it is in use now). Playlists, likes and settings are never touched."""
    stream_cache.clear(); video_cache.clear(); mix_cache.clear(); artist_cache.clear(); rec_cache.clear()
    try:
        if LOG_FILE.exists():
            LOG_FILE.write_text("", encoding="utf-8")
    except OSError:
        pass
    if (APP_DIR / "webview_data").exists():
        try:
            CLEAR_FLAG.write_text("1")
        except OSError:
            pass
    return cache_info()


AGE_RE = re.compile(r"confirm your age|age[- ]restrict|inappropriate for some users", re.I)
ALTS_FILE = APP_DIR / "alts.json"


class _Alts(dict):
    """Which other upload plays for an age-restricted video. Chosen once and kept: it used to be chosen anew after every start, and another
    recording played than the one whose voice had been listened to ("так похуй": 120 s played, 108 s timed)."""
    def __setitem__(self, k, v):
        super().__setitem__(k, v)
        try:
            tmp = ALTS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(list(self.items())[-800:])), encoding="utf-8")
            tmp.replace(ALTS_FILE)
        except (OSError, RuntimeError):
            pass


try:
    alt_cache = _Alts({k: v for k, v in json.loads(ALTS_FILE.read_text(encoding="utf-8")).items() if VID_RE.match(k) and VID_RE.match(str(v))})
except (OSError, ValueError, AttributeError):
    alt_cache = _Alts()
_alt_old = {}  # age-restricted video id -> id of another upload of the same song that plays


caption_cache = {}   # video id -> where its captions are (found for free while the audio link is resolved)
lyrics_cache = {}    # video id -> the lyrics lines
try:   # (kept from before, see ly_save)
    _k = json.loads(LY_FILE.read_text(encoding="utf-8"))
    if _k.get("v") == LY_FMT:
        lyrics_cache.update(_k["ly"])
        LYAL_CACHE.update(_k["al"])
except (OSError, ValueError, TypeError, KeyError, AttributeError):
    pass


def captions_from_info(info):
    """The best caption files of a video: the uploader's own subtitles, and the automatic (speech recognition) ones."""
    lang = str(info.get("language") or "").split("-")[0].lower()

    def best(d, order):
        d = d or {}
        for k in order(list(d)):
            for f in d.get(k) or []:
                if f.get("ext") == "json3" and f.get("url"):
                    return {"lang": k, "url": f["url"]}
        return None
    manual = best(info.get("subtitles"), lambda ks: [k for k in ([lang, "en"] + ks) if k in ks and k != "live_chat"])
    auto = best(info.get("automatic_captions"), lambda ks: [k for k in ks if k.endswith("-orig")] + [k for k in (lang, "en") if k in ks])
    return {"manual": manual, "auto": auto}


CLIENT_TRIES = (None, ["tv", "mweb"], ["android_vr"])   # when YouTube refuses the usual way, other kinds of player are tried (the songs that "do not want to play")


# When YouTube asks "confirm you're not a bot" it is NOT worked around: the app stops asking for a while (asking again and again only
# makes the pause longer), says so in plain words, and the page can play the song in YouTube's own player instead.
BOT_RE = re.compile(r"not a bot|HTTP Error 429|too many requests", re.I)
BOT_MSG = "YouTube asks to confirm you are not a bot"
yt_block = {"until": 0.0, "hits": 0}


def bot_wait():
    """Seconds left of the pause (0: YouTube can be asked)."""
    return max(0, int(yt_block["until"] - time.time()))


def bot_seen():
    if not bot_wait():   # (several songs failing at the same moment count once)
        yt_block["hits"] += 1
        yt_block["until"] = time.time() + min(1800, 300 * 2 ** (yt_block["hits"] - 1))   # 5, 10, 20, then 30 minutes


def bot_over():
    yt_block["until"], yt_block["hits"] = 0.0, 0
    for k in [k for k, v in list(fail_why.items()) if BOT_RE.search(v[0])]:
        fail_why.pop(k, None)


def yt_gate():
    if bot_wait():
        raise RuntimeError(BOT_MSG)


def resolve_direct(vid, force=False):
    if not force:
        yt_gate()
    base = {
        "quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 15,
        "format": "bestaudio[ext=m4a]/bestaudio/best",
    }
    info, last = None, None
    for clients in CLIENT_TRIES:
        opts = dict(base)
        if clients:
            opts["extractor_args"] = {"youtube": {"player_client": clients}}
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)
            if info and info.get("url"):
                bot_over()
                break
            info = None
        except Exception as e:  # noqa: BLE001
            last = e
            if BOT_RE.search(str(e)):
                bot_seen()
                raise
            if AGE_RE.search(str(e)) or HARD_RE.search(str(e)):
                raise   # (an age check is handled by the other-upload search; a removed or private video cannot be helped: no more tries)
    if info is None:
        if last:
            raise last
        raise RuntimeError("no audio stream found")
    url = info.get("url")
    if not url:
        raise RuntimeError("no audio stream found")
    try:
        caption_cache[vid] = captions_from_info(info)
        if len(caption_cache) > 300:
            caption_cache.pop(next(iter(caption_cache)), None)
    except Exception:  # noqa: BLE001
        pass
    return url, {k: v for k, v in (info.get("http_headers") or {}).items() if k.lower() != "range"}


def title_of(vid):
    """(title, length) of a song the app has not listed in this session: from your library, or from YouTube's public card (oEmbed, no sign-in)."""
    try:
        d = load_data()
        for t in list(d.get("history") or []) + list(d.get("favorites") or []) + [x for p in d.get("playlists") or [] for x in p.get("tracks") or []]:
            if t.get("id") == vid and t.get("title"):
                return f'{t.get("channel") or ""} {t["title"]}'.strip() if t.get("channel", "").endswith("- Topic") is False else t["title"], t.get("duration") or 0
    except Exception:  # noqa: BLE001
        pass
    try:
        u = "https://www.youtube.com/oembed?format=json&url=" + quote_plus("https://www.youtube.com/watch?v=" + vid)
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r:
            return str(json.loads(r.read().decode("utf-8", "replace")).get("title") or ""), 0
    except Exception:  # noqa: BLE001
        return "", 0


def other_uploads(vid):
    """Ids of other uploads of the same song, plain audio ("- Topic") first."""
    title, dur = track_meta.get(vid, ("", 0))  # the video page itself will not talk to us without a sign-in
    if not title:   # (right after a start the song was never listed in this session: its name is looked up in your library, then asked from YouTube's public card)
        title, dur = title_of(vid)
    try:
        dur = float(dur or 0)
    except (TypeError, ValueError):
        dur = 0.0
    q = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", title)
    q = re.sub(r"\b(official|music|video|audio|explicit|lyrics?|hd|4k|visuali[sz]er)\b", " ", q, flags=re.I)
    q = re.sub(r"\s+", " ", q).strip()
    if len(q) < 3:
        return []
    words = [w for w in re.findall(r"\w+", q.lower()) if len(w) > 1]
    try:
        with yt_dlp.YoutubeDL(FLAT) as ydl:
            res = ydl.extract_info(f"ytsearch12:{q} audio", download=False)
    except Exception:  # noqa: BLE001
        return []
    cands = []
    for e in (res.get("entries") or []):
        if not e or e.get("id") == vid:
            continue
        hay = f"{e.get('title') or ''} {e.get('channel') or e.get('uploader') or ''}".lower()
        if words and sum(1 for w in words if w in hay) < max(1, int(len(words) * .7)):
            continue
        if not looks_like_song(e.get("title"), e.get("duration")):
            continue
        if dur and e.get("duration") and abs(float(e["duration"]) - dur) > max(20, dur * .2):
            continue
        chan = e.get("channel") or e.get("uploader") or ""
        off = abs(float(e["duration"]) - dur) if dur and e.get("duration") else 6.0
        other = songid.versions(e.get("title")) ^ songid.versions(title)   # (slowed, live, remix ...: another recording)
        cands.append((3 * len(other) + min(8, off / 1.5) + (0 if chan.endswith("- Topic") else .8), e["id"]))   # the same length counts most: then it is the same recording
    return [cid for _, cid in sorted(cands)[:4]]


def find_alternative(vid):
    """YouTube hides many explicit videos behind a sign-in (age check). The same song is usually also
    uploaded as plain audio (often by the "- Topic" channel); find that one and return its id."""
    for cid in other_uploads(vid):
        try:
            return cid, *resolve_direct(cid)
        except Exception:  # noqa: BLE001
            continue
    return None


_res_locks = {}   # one lookup per song at a time (the player asks twice at once: the second waits for the first)
fail_why = {}   # song id -> (reason in plain words, permanent?, when): the player skips a song that will never play, at once
PERM_RE = re.compile(r"confirm your age|age.restricted|video unavailable|private video|has been removed|account.{0,40}terminated|not available in your country|blocked it|copyright|members.only|premieres in|live event will begin", re.I)
HARD_RE = re.compile(r"video unavailable|private video|has been removed|account.{0,40}terminated|not available in your country|members.only", re.I)   # (another kind of player will not help either)
WHY = ((r"not a bot|429|too many", BOT_MSG), (r"confirm your age|age.restricted", "it is age-restricted and there is no other upload of it"), (r"private video", "the video is private"), (r"in your country", "it is blocked in your country"),
       (r"copyright|blocked it", "it is blocked because of copyright"), (r"members.only", "it is only for members of that channel"), (r"premieres in|live event", "it is not out yet"),
       (r"unavailable|removed|terminated|not available", "the video was removed or is unavailable"))
PLAYFAIL_LOG = APP_DIR / "playfail.log"


def note_fail(vid, err):
    msg = str(err)
    why = next((w for p, w in WHY if re.search(p, msg, re.I)), "YouTube did not give the sound (it may be the internet)")
    fail_why[vid] = (why, bool(PERM_RE.search(msg)), time.time())
    if len(fail_why) > 500:
        fail_why.pop(next(iter(fail_why)), None)
    try:
        if PLAYFAIL_LOG.exists() and PLAYFAIL_LOG.stat().st_size > 200_000:
            PLAYFAIL_LOG.write_text(PLAYFAIL_LOG.read_text(encoding="utf-8")[-80_000:], encoding="utf-8")
        with PLAYFAIL_LOG.open("a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {vid}  {track_meta.get(vid, ('', 0))[0][:70]}  |  {msg[:300]}\n")
    except OSError:
        pass


@app.get("/api/why/<vid>")
def why_route(vid):
    f = fail_why.get(vid)
    if bot_wait() and not (f and f[1]):
        return jsonify(reason=BOT_MSG, permanent=False, bot=True, wait=bot_wait())
    return jsonify(reason=f[0] if f else "", permanent=bool(f and f[1]), bot=False, wait=0)


YT_FRAME = """<!doctype html><meta charset="utf-8"><style>html,body{margin:0;height:100%;background:#000}iframe{border:0;width:100%;height:100%;display:block}</style>
<iframe id="y" title="YouTube player" allow="autoplay; encrypted-media" referrerpolicy="strict-origin-when-cross-origin" src="https://www.youtube.com/embed/__ID__?autoplay=1&enablejsapi=1&rel=0&playsinline=1__MUTE__&origin=http://localhost:__PORT__"></iframe>
<script>
const y = document.getElementById('y'), APP = ['http://127.0.0.1:__PORT__', 'http://localhost:__PORT__'], YT = 'https://www.youtube.com';
let app = '';
addEventListener('message', e => {
  if(e.source === parent && APP.includes(e.origin)){ app = e.origin; y.contentWindow.postMessage(e.data, YT); }
  else if(e.source === y.contentWindow && e.origin === YT && app) parent.postMessage(e.data, app);
});
</script>"""


@app.get("/ytframe")
def yt_frame():
    """YouTube's own embedded player, on a page of its own at "localhost": YouTube refuses many songs to a page whose address is bare numbers
    (127.0.0.1). The page only passes the player's messages on to the app."""
    vid = request.args.get("id", "")
    if not VID_RE.match(vid):
        abort(404)
    return YT_FRAME.replace("__ID__", vid).replace("__MUTE__", "&mute=1" if request.args.get("mute") else "").replace("__PORT__", str(PORT))


@app.get("/api/otheruploads/<vid>")
def other_uploads_route(vid):   # (for YouTube's own player, when the owner of one upload does not allow it outside youtube.com)
    if not VID_RE.match(vid):
        return jsonify(ids=[])
    return jsonify(ids=other_uploads(vid))


# ---------- playback check (the "Check playback" window): one step at a time, only when you ask ----------
@app.post("/api/ytcheck/<step>")
def yt_check(step):
    def out(ok, text, fix=""):
        return jsonify(ok=ok, text=text, fix=fix, wait=bot_wait())
    try:
        if step == "net":
            with urllib.request.urlopen(urllib.request.Request("https://www.youtube.com/generate_204", headers={"User-Agent": "Mozilla/5.0"}), timeout=8):
                pass
            return out(True, "YouTube can be reached")
        if step == "search":
            with yt_dlp.YoutubeDL(FLAT) as ydl:
                res = ydl.extract_info("ytsearch1:never gonna give you up", download=False)
            return out(True, "Search works") if res.get("entries") else out(False, "Search gives nothing", "Wait a few minutes and check again.")
        if step == "sound":
            vid = str((request.get_json(silent=True) or {}).get("id") or "")
            vid = vid if VID_RE.match(vid) else "dQw4w9WgXcQ"
            url, hdrs = resolve_direct(vid, force=True)
            with urllib.request.urlopen(urllib.request.Request(url, headers={**hdrs, "Range": "bytes=0-2047"}), timeout=12) as r:
                got = len(r.read(2048))
            stream_cache[vid] = (url, hdrs, time.time())
            fail_why.pop(vid, None)
            return out(True, "The sound of a song arrives") if got else out(False, "YouTube sends an empty sound", "Delete the cache and try again.")
        if step == "tool":
            ver = str(getattr(yt_dlp.version, "__version__", "?"))
            try:
                y, m, d = (int(x) for x in ver.split(".")[:3])
                age = int((time.time() - time.mktime((y, m, d, 12, 0, 0, 0, 0, -1))) // 86400)
            except Exception:  # noqa: BLE001
                age = 0
            if age > 45:
                return out(False, f"The song downloader (yt-dlp {ver}) is {age} days old", "A newer build of MsCH.mp3 brings a newer one.")
            return out(True, f"The song downloader (yt-dlp {ver}) is fresh")
        if step == "ffmpeg":
            import imageio_ffmpeg
            ok = Path(imageio_ffmpeg.get_ffmpeg_exe()).exists()
            return out(ok, "The sound tools are in place" if ok else "The sound tools are missing", "" if ok else "Run Update again.")
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if BOT_RE.search(msg):
            return out(False, "YouTube asks to confirm you are not a bot, so it does not give the sound to the app right now",
                       "This is a block on YouTube's side, usually for your internet address. It goes away by itself after a while; another network (for example a phone hotspot) is often not blocked. Until then songs can play in YouTube's own player, and your saved MP3s always play.")
        why = next((w for p, w in WHY if re.search(p, msg, re.I)), "")
        return out(False, why or msg[:160] or "No answer", "Check your internet connection (or VPN / firewall) and try again.")
    return jsonify(error="unknown step"), 404


LINKS_FILE = APP_DIR / "links.json"   # (play links found earlier: after a restart the usual songs still start at once)
_links_t = [None]
try:
    _dur = {t.get("id"): float(t.get("duration") or 0) for t in own_tracks() if isinstance(t.get("duration") or 0, (int, float))}
except Exception:  # noqa: BLE001
    _dur = {}


def link_other(vid, url):
    """A kept link whose sound is not as long as the song: another recording was chosen for it once (age-restricted songs). It is looked for again."""
    m = re.search(r"[?&]dur=([\d.]+)", str(url))
    return bool(m and _dur.get(vid) and abs(float(m.group(1)) - _dur[vid]) > 4)


try:
    for _k, _v in json.loads(LINKS_FILE.read_text(encoding="utf-8")).items():
        if not link_other(_k, _v[0]) and link_ok(_v) and str(_v[0]).startswith("https://"):
            stream_cache[_k] = tuple(_v)
except (OSError, ValueError, TypeError, IndexError, AttributeError):
    pass


def links_save():
    def do():
        _links_t[0] = None
        try:
            keep = {k: v for k, v in list(stream_cache.items()) if link_ok(v, 1800) and str(v[0]).startswith("https://")}
            tmp = LINKS_FILE.with_name("links.tmp")
            tmp.write_text(json.dumps(dict(list(keep.items())[-400:])), encoding="utf-8")
            os.replace(tmp, LINKS_FILE)
        except (OSError, TypeError, ValueError):
            pass
    if _links_t[0] is None:
        _links_t[0] = threading.Timer(4, do)
        _links_t[0].daemon = True
        _links_t[0].start()


def resolve_stream(vid):
    """Returns (direct audio url, headers). Kept while the link is valid."""
    c = stream_cache.get(vid)
    if link_ok(c):
        return c[0], c[1]
    f = fail_why.get(vid)
    if f and f[1] and time.time() - f[2] < 1800:
        raise RuntimeError(f[0])   # (known to be impossible: answered at once)
    yt_gate()   # (during a pause nothing is asked and nothing is written to the log)
    if len(_res_locks) > 400:
        _res_locks.clear()
    lock = _res_locks.setdefault(vid, threading.Lock())
    with lock:
        c = stream_cache.get(vid)
        if link_ok(c):
            return c[0], c[1]
        try:
            r = _resolve_stream_locked(vid)
            links_save()
        except Exception as e:  # noqa: BLE001
            note_fail(vid, e)
            raise
        fail_why.pop(vid, None)
        return r


def _resolve_stream_locked(vid):
    if vid.startswith("sc"):   # SoundCloud: played from the local copy (sc_fetch), by the app's own address
        sc_fetch(vid)
        url, hdrs = f"http://127.0.0.1:{PORT}/api/scfile/{vid}", {}
        stream_cache[vid] = (url, hdrs, time.time())
        return url, hdrs
    try:
        if vid in alt_cache:   # (known to be age-restricted: the asking that always fails is skipped)
            try:
                url, hdrs = resolve_direct(alt_cache[vid])
                stream_cache[vid] = (url, hdrs, time.time())
                return url, hdrs
            except Exception:  # noqa: BLE001
                pass
        url, hdrs = resolve_direct(vid)
    except Exception as e:  # noqa: BLE001
        if not AGE_RE.search(str(e)):
            raise
        if vid in alt_cache:
            try:
                url, hdrs = resolve_direct(alt_cache[vid])  # same song, another upload
            except Exception:  # noqa: BLE001  (gone since: another one is chosen, and the voice is listened to again)
                found = find_alternative(vid)
                if not found:
                    raise
                alt_cache[vid], url, hdrs = found
        else:
            found = find_alternative(vid)
            if not found:
                print(f"[stream] {vid}: age check and no other upload found", flush=True)
                raise
            alt_cache[vid], url, hdrs = found
            print(f"[stream] {vid}: age check, playing the other upload {found[0]} ({track_meta.get(vid, ('', 0))[0][:60]})", flush=True)
    stream_cache[vid] = (url, hdrs, time.time())
    return url, hdrs


@app.get("/api/stream/<vid>")
def stream(vid):
    if not VID_RE.match(vid):
        abort(404)
    try:
        with play_first():
            url, _ = resolve_stream(vid)
    except Exception as e:  # noqa: BLE001
        print(f"[stream] {vid}: failed: {str(e)[:160]}", flush=True)
        return jsonify(error=str(e)[:200]), 502
    return redirect(url, code=302)


# ======================================================================
#  Who is asking?  Only the PC itself may use the private parts of the app.
#  Friends joining a Jam (from other devices) can only reach the Jam pages.
# ======================================================================
FORWARD_HEADERS = ("X-Forwarded-For", "X-Forwarded-Host", "Forwarded", "X-Real-Ip",
                   "Cf-Connecting-Ip", "Cf-Ray", "Cdn-Loop", "X-Forwarded-Proto", "Via")
GUEST_PREFIXES = ("/join/", "/api/jam/g/", "/api/proxy/", "/assets/")


def is_local():
    if (request.remote_addr or "") not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
        return False
    # tunnels (Cloudflare, ngrok...) connect from 127.0.0.1 but add these headers
    return not any(h in request.headers for h in FORWARD_HEADERS)


GUEST_BODY_MAX = 256 * 1024      # nothing a friend or a phone sends is bigger than this
CODE_TRIES, CODE_WINDOW = 40, 300   # wrong Jam codes one device may send in five minutes
_code_fails = {}                    # device -> times of its wrong Jam codes


def client_key():
    """Which device is asking (only for counting). A tunnel connects from this PC and says who is behind it."""
    ip = request.remote_addr or "?"
    if ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
        ip = request.headers.get("Cf-Connecting-Ip") or request.headers.get("X-Forwarded-For") or ip
    return ip[:64]


def code_blocked():
    now = time.time()
    return sum(1 for t in list(_code_fails.get(client_key(), ())) if now - t < CODE_WINDOW) >= CODE_TRIES


def code_failed():
    """A wrong Jam code from another device (once for each request): too many and it has to wait, so codes cannot be guessed."""
    if not has_request_context() or is_local() or g.get("code_failed"):
        return
    g.code_failed = True
    now = time.time()
    if len(_code_fails) > 500:
        _code_fails.clear()
    key = client_key()
    _code_fails[key] = [t for t in _code_fails.get(key, []) if now - t < CODE_WINDOW][-CODE_TRIES:] + [now]


# Even if a strange song title or add-on got a script into the page, it could not send anything to another server ('unsafe-eval': the window's own bridge needs it).
CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:; worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' https: data: blob:; "
       "media-src 'self' https: blob: data:; font-src 'self' data:; connect-src 'self' data: blob:; frame-src 'self' https://www.youtube.com https://www.youtube-nocookie.com; "
       "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")


@app.after_request
def safe_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    if request.path != "/ytframe":   # no other website may put the app inside its own page and trick clicks out of you
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin" if request.path.startswith("/api/") and is_local() else "cross-origin")
    if (resp.mimetype or "") == "text/html" and request.path != "/ytframe":
        resp.headers.setdefault("Content-Security-Policy", CSP)
    return resp


@app.before_request
def guard():
    if is_local():
        allowed = {f"127.0.0.1:{PORT}", f"localhost:{PORT}", "127.0.0.1", "localhost"}
        if (request.host or "").lower() not in allowed:
            return "Forbidden", 403
        # a web page in the owner's browser must not talk to this app: browsers say themselves where a request comes from
        site = (request.headers.get("Sec-Fetch-Site") or "none").lower()
        if site not in ("none", "same-origin") and not (request.method == "GET" and request.path == "/" and request.headers.get("Sec-Fetch-Mode") == "navigate"):
            return "Forbidden", 403
        origin = request.headers.get("Origin")
        if origin and request.method not in ("GET", "HEAD", "OPTIONS"):
            if urlparse(origin).netloc.lower() not in allowed:
                return "Forbidden", 403
        return None
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.content_length is None and request.headers.get("Transfer-Encoding"):
            return "Length required", 411
        if (request.content_length or 0) > GUEST_BODY_MAX:
            return "Too big", 413
    if request.path.startswith(("/api/jam/g/", "/api/proxy/")) and not is_phone() and code_blocked():
        return jsonify(error="Too many wrong codes. Wait a few minutes."), 429
    if request.path.startswith(GUEST_PREFIXES):
        return None
    if request.path in ("/phone", "/phone.webmanifest", "/api/phone/pair"):   # the phone page and its PIN check (they test for themselves)
        return None
    if request.path.startswith(PHONE_PREFIXES) and is_phone():
        return None
    return "This part of MsCH.mp3 is private.", 403


# ======================================================================
#  Audio proxy: lets friends hear the song through your PC
#  (YouTube links only work for the computer that asked for them)
# ======================================================================
PROXY_CHUNK = 4 * 1024 * 1024
_retry_seen = set()


def upstream_open(vid, rng):
    """The sound itself. YouTube's sound server now and then refuses a good link for a moment: the same link is asked again first, then a new one."""
    last = None
    for n in range(4):
        with play_first():
            url, hdrs = resolve_stream(vid)
        req = urllib.request.Request(url, headers={**hdrs, "Range": rng})
        try:
            return urllib.request.urlopen(req, timeout=8)
        except urllib.error.HTTPError as e:
            if e.code == 416:
                raise
            last = e
        except Exception as e:  # noqa: BLE001
            last = e
        print(f"[proxy] {vid}: try {n + 1}: {type(last).__name__} {str(last)[:90]}", flush=True)
        if isinstance(last, urllib.error.HTTPError) and last.code in (403, 404, 410):
            stream_cache.pop(vid, None)   # (refused: a new link at once)
        elif n % 2 == 0:
            time.sleep(.25)
        else:
            stream_cache.pop(vid, None)   # (the link may have expired: a new one)
    try:
        note_fail(vid, last)
    except Exception:  # noqa: BLE001
        pass
    raise last


_warm_pool = None


@app.post("/api/warm")
def warm():
    """Songs that may be played next (the next in the queue, a row under the pointer, the top of an opened playlist):
    their play links are fetched now, so a click starts at once instead of after 1-2 s."""
    global _warm_pool
    from concurrent.futures import ThreadPoolExecutor
    if _warm_pool is None:
        _warm_pool = ThreadPoolExecutor(max_workers=1)   # (one at a time: several yt-dlp lookups at once slowed the song that was starting)
    ids = [v for v in ((request.get_json(silent=True) or {}).get("ids") or [])[:6] if isinstance(v, str) and VID_RE.match(v) and not v.startswith("sc")]
    for v in ids:
        c = stream_cache.get(v)
        if link_ok(c, 1800):
            continue
        _warm_pool.submit(lambda x: (lambda: None) if bot_wait() else _try(resolve_stream, x), v)
    return jsonify(ok=True, n=len(ids))


def _try(f, *a):
    try:
        return f(*a)
    except Exception:  # noqa: BLE001
        return None


@app.get("/api/proxy/<path:vid>")
def proxy(vid):
    if not is_local() and not is_phone():
        with jam_lock:
            j = jam_for(request.args.get("c", ""))
            ok = bool(j and vid in jam_ids(j))
        if not ok:
            abort(403)
    if vid.startswith("local:"):
        name = vid[6:]
        t = (MUSIC_DIR / name).resolve()
        if MUSIC_DIR.resolve() not in t.parents or t.suffix.lower() != ".mp3" or not t.exists():
            abort(404)
        return send_from_directory(MUSIC_DIR, name, conditional=True)
    if not VID_RE.match(vid):
        abort(404)
    rt = request.args.get("r")
    if rt and (vid, rt) not in _retry_seen:   # the page is trying again after an error: the old link is thrown away (once for each try)
        if len(_retry_seen) > 200:
            _retry_seen.clear()
        _retry_seen.add((vid, rt))
        stream_cache.pop(vid, None)
    m = re.match(r"^bytes=(\d*)-(\d*)$", (request.headers.get("Range") or "").strip())
    if m and m.group(1) == "" and m.group(2) != "":
        rng = f"bytes=-{int(m.group(2))}"
    else:
        start = int(m.group(1)) if m and m.group(1) else 0
        end = int(m.group(2)) if m and m.group(2) else None
        end = start + PROXY_CHUNK - 1 if end is None else min(end, start + PROXY_CHUNK - 1)
        rng = f"bytes={start}-{end}"
    try:
        up = upstream_open(vid, rng)
    except urllib.error.HTTPError as e:
        return Response(status=416 if e.code == 416 else 502)
    except Exception:  # noqa: BLE001
        return Response("Could not reach the audio", status=502)
    out = {"Content-Type": up.headers.get("Content-Type", "audio/mp4"),
           "Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    for h in ("Content-Range", "Content-Length"):
        if up.headers.get(h):
            out[h] = up.headers[h]

    def gen():
        try:
            while True:
                chunk = up.read(65536)
                if not chunk:
                    break
                yield chunk
        except Exception:  # noqa: BLE001
            pass
        finally:
            up.close()

    return Response(gen(), status=up.status, headers=out)


# ======================================================================
#  Video: the "Play video" window shows the song's music video (picture only, the sound stays
#  with the normal player), so we hand it a small picture-only file through this PC.
# ======================================================================
video_cache = {}  # video id -> (every picture YouTube offers, time)


VIDEO_QUALITIES = (360, 480, 720, 1080, 1440, 2160)   # the heights the Play video window can ask for


def video_format(h):
    """The picture (the sound comes from the player) at `h` pixels high or the best that is a little lower: plain https files, H.264 first
    (every window plays it), then other kinds; at the end whatever exists (a brand new video may not have the choice yet)."""
    return (f"bestvideo[height<={h}][protocol=https][vcodec^=avc1]/bestvideo[height<={h}][protocol=https][ext=mp4]/"
            f"bestvideo[height<={h}][protocol=https]/best[height<={h}][protocol=https]/worst[protocol=https]")


def resolve_video(vid, h=480):
    h = h if h in VIDEO_QUALITIES else 480
    c = video_cache.get(vid)
    if c and time.time() - c[1] < 1800:
        return video_pick(c[0], h)
    with _vid_glock:
        lock = _vid_locks.setdefault(vid, threading.Lock())
        while len(_vid_locks) > 80:
            _vid_locks.pop(next(iter(_vid_locks)))
    with lock:   # (the small clip of Now playing and the big window ask at the same time: one question serves both)
        c = video_cache.get(vid)
        if c and time.time() - c[1] < 1800:
            return video_pick(c[0], h)
        return _resolve_video_new(vid, h)


_vid_locks, _vid_glock = {}, threading.Lock()


def video_ahead(vid):
    try:
        resolve_video(vid)
    except Exception:  # noqa: BLE001  (only a head start)
        pass


def video_pick(formats, h):
    """The best picture that is at most h high among what YouTube offers: H.264 first (every window plays it), then other kinds."""
    ok = [f for f in formats if (f["h"] or 0) <= h] or sorted(formats, key=lambda f: f["h"] or 0)[:1]
    if not ok:
        raise RuntimeError("no video found")
    top = max(f["h"] or 0 for f in ok)
    best = max(ok, key=lambda f: ((f["h"] or 0) >= min(top, 1080) if h > 1080 else (f["h"] or 0) == top, f["avc"] if h <= 1080 else (f["h"] or 0), f["mp4"], f["br"]))
    return best["url"], best["hdrs"]


def _resolve_video_new(vid, h):
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True,
            # the picture only (the sound comes from the player), small, and a plain https file the browser can play
            "format": video_format(h)}
    def grab(v, o):
        yt_gate()
        with yt_dlp.YoutubeDL(o) as ydl:
            return ydl.extract_info(f"https://www.youtube.com/watch?v={v}", download=False)
    try:
        info = grab(vid, opts)
    except Exception as e:  # noqa: BLE001
        if not AGE_RE.search(str(e)):
            raise
        # explicit song = age check (YouTube wants a sign-in). 1) the player types that are made for embedding do not ask for it
        info = None
        for clients in (["tv_embedded"], ["web_embedded"], ["tv", "mweb"]):
            try:
                info = grab(vid, {**opts, "extractor_args": {"youtube": {"player_client": clients}}})
                break
            except Exception:  # noqa: BLE001
                continue
        if info is None:   # 2) another upload of the same song (the one the sound plays from, or a new search)
            alt = alt_cache.get(vid)
            if not alt:
                found = find_alternative(vid)
                alt = found[0] if found else None
                if alt:
                    alt_cache[vid] = alt
            if not alt:
                raise
            info = grab(alt, opts)
    usable = [f for f in (info.get("formats") or [info]) if f.get("url") and (f.get("protocol") or "https") == "https" and f.get("vcodec") not in (None, "none")]
    only = [f for f in usable if f.get("acodec") in (None, "none")] or usable or ([info] if info.get("url") else [])
    formats = [{"url": f["url"], "h": int(f.get("height") or 0), "avc": str(f.get("vcodec") or "").startswith("avc1"), "mp4": f.get("ext") == "mp4", "br": float(f.get("tbr") or 0),
                "hdrs": {k: v for k, v in (f.get("http_headers") or info.get("http_headers") or {}).items() if k.lower() != "range"}} for f in only]
    if not formats:
        raise RuntimeError("no video found")
    video_cache[vid] = (formats, time.time())
    if len(video_cache) > 120:
        video_cache.pop(next(iter(video_cache)), None)
    return video_pick(formats, h)


@app.get("/api/video/<vid>")
def video(vid):
    if not VID_RE.match(vid):
        abort(404)
    try:
        h = int(request.args.get("h", 480))
    except ValueError:
        h = 480
    h = h if h in VIDEO_QUALITIES else 480
    m = re.match(r"^bytes=(\d*)-(\d*)$", (request.headers.get("Range") or "").strip())
    start = int(m.group(1)) if m and m.group(1) else 0
    end = int(m.group(2)) if m and m.group(2) else None
    end = start + PROXY_CHUNK - 1 if end is None else min(end, start + PROXY_CHUNK - 1)
    up = None
    for _ in range(2):
        try:
            url, hdrs = resolve_video(vid, h)
            up = urllib.request.urlopen(urllib.request.Request(url, headers={**hdrs, "Range": f"bytes={start}-{end}"}), timeout=20)
            break
        except urllib.error.HTTPError as e:
            if e.code == 416:
                return Response(status=416)
            video_cache.pop(vid, None)
        except Exception:  # noqa: BLE001
            video_cache.pop(vid, None)
    if up is None:
        return Response("Could not load the video", status=502)
    out = {"Content-Type": up.headers.get("Content-Type", "video/mp4"), "Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    for h in ("Content-Range", "Content-Length"):
        if up.headers.get(h):
            out[h] = up.headers[h]

    def gen():
        try:
            while True:
                chunk = up.read(65536)
                if not chunk:
                    break
                yield chunk
        except Exception:  # noqa: BLE001
            pass
        finally:
            up.close()

    return Response(gen(), status=up.status, headers=out)


# ======================================================================
#  Jam: listen together.  The host's page is the "brain": it publishes what
#  is playing; friends' pages follow it and can add songs to the queue.
# ======================================================================
JAM_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
GUEST_TTL = 8  # seconds without a poll before a guest counts as gone
jam = None
jam_lock = threading.Lock()
jam_cv = threading.Condition()   # one more wake-up channel: guests wait for a new state, the host waits for a friend's button or song
jam_ver = [0]


def jam_for(code):
    """Return the active jam if `code` matches (caller holds jam_lock)."""
    if jam and code:
        try:
            if hmac.compare_digest(str(code).strip().upper().encode(), jam["code"].encode()):
                return jam
        except Exception:  # noqa: BLE001
            return None
        code_failed()
    return None


def jam_ids(j):
    st = j.get("state") or {}
    ids = set()
    if st.get("track"):
        ids.add(st["track"]["id"])
    for u in st.get("upcoming") or []:
        ids.add(u["id"])
    return ids


def guest_names(j):
    now = time.time()
    for k in [k for k, v in j["guests"].items() if now - v["seen"] > GUEST_TTL]:
        del j["guests"][k]
    return [v["name"] for v in j["guests"].values()]


def clean_jam_track(t):
    if not isinstance(t, dict):
        return None
    tid = str(t.get("id") or "")
    if tid.startswith("local:"):
        if len(tid) < 8 or len(tid) > 300:
            return None
        return {"id": tid, "title": str(t.get("title") or "")[:200], "channel": "Saved on host's PC",
                "duration": 0, "thumb": "", "local": True}
    return clean_track(t)


_lan_cache = {"at": 0.0, "ips": []}


def lan_urls(code):
    now = time.time()
    if now - _lan_cache["at"] < 30 and _lan_cache["ips"]:
        ips = list(_lan_cache["ips"])
        return _lan_build(ips, code)
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
        s.close()
    except Exception:  # noqa: BLE001
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except Exception:  # noqa: BLE001
        pass
    _lan_cache["at"], _lan_cache["ips"] = now, list(ips)
    return _lan_build(ips, code)


def _lan_build(ips, code):
    out, seen = [], set()
    for ip in ips:
        if ip in seen or ip.startswith("127.") or ip.startswith("169.254."):
            continue
        seen.add(ip)
        parts = ip.split(".")
        tail = len(parts) == 4 and parts[0] == "100" and 64 <= int(parts[1]) <= 127
        out.append({"label": "Tailscale (from anywhere)" if tail else "Same Wi-Fi",
                    "url": f"http://{ip}:{PORT}/join/{code}"})
    return out[:4]


def jam_votes(j):
    """(votes for skipping the song that plays now, votes needed = most of the friends who are here)."""
    now = time.time()
    here = [g for g, v in j["guests"].items() if now - v.get("seen", 0) < 25]
    tid = ((j.get("state") or {}).get("track") or {}).get("id")
    n = sum(1 for g in here if j["votes"].get(g) == tid and tid)
    return n, max(1, len(here) // 2 + 1)


def vote_on(j):
    """Voting only exists when the host switched it on AND there are at least 2 friends (with only one friend it is just the two of you)."""
    now = time.time()
    return bool(j.get("vote", True)) and sum(1 for v in j["guests"].values() if now - v.get("seen", 0) < 25) >= 2


RULE_DEFAULTS = {"control": True, "ask": True, "ask_toggle": True, "ask_next": True, "ask_prev": True, "ask_seek": True, "share": True, "stats": True, "allow_add": True, "vote": True, "seek": True, "video": False, "lyrics": True, "sing": True, "chat": True, "like": True}


def jam_rules(j):
    """Every rule the host can switch for the friends (the Settings > Jam tab)."""
    out = {k: bool(j.get(k, v)) for k, v in RULE_DEFAULTS.items()}
    out["ask_who"] = j.get("ask_who") if j.get("ask_who") in ASK_WHO else "anyone"
    return out


ASK_WHO = ("anyone", "majority", "host")   # who has to say yes to a friend's pause / skip / jump
REQ_KINDS = ("toggle", "next", "prev", "seek")


def reqs_prune(j):
    now = time.time()
    for r in j.setdefault("reqs", []):
        if r["status"] == "wait" and now - r["ts"] > 30:
            r["status"], r["done"] = "no", now
    j["reqs"] = [r for r in j["reqs"] if r["status"] == "wait" or now - r.get("done", now) < 8][-12:]


def req_others(j, r):
    """The people who may answer: the host and every other friend who is here."""
    now = time.time()
    here = {k for k, v in j["guests"].items() if now - v.get("seen", 0) < 25 and k != r["by"]}
    return here | {"host"}


def req_decide(j, r):
    who = j.get("ask_who") if j.get("ask_who") in ASK_WHO else "anyone"
    others = req_others(j, r)
    if who == "host":
        yes, no = "host" in r["yes"], "host" in r["no"]
    else:
        need = 1 if who == "anyone" else len(others) // 2 + 1
        yes = len(r["yes"] & others) >= need
        no = len(r["no"] & others) > len(others) - need
    if yes:
        r["status"], r["done"] = "yes", time.time()
        if r["kind"] == "seek":
            j["cmds"] = [c for c in j["cmds"] if not str(c).startswith("seek:")][:19]
            j["cmds"].append("seek:%.2f" % r["pos"])
        elif len(j["cmds"]) < 20:
            j["cmds"].append(r["kind"])
    elif no:
        r["status"], r["done"] = "no", time.time()
    j["reqdirty"] = True


def req_new(j, gid, name, kind, pos=0.0):
    """A friend asks to pause / skip / jump. Returns the request (None when too many are waiting)."""
    reqs_prune(j)
    j["reqs"] = [r for r in j["reqs"] if not (r["by"] == gid and r["kind"] == kind and r["status"] == "wait")]
    if sum(1 for r in j["reqs"] if r["status"] == "wait") >= 8:
        return None
    r = {"id": secrets.token_hex(4), "by": gid, "name": name, "kind": kind, "pos": pos, "ts": time.time(), "yes": set(), "no": set(), "status": "wait"}
    j["reqs"].append(r)
    req_decide(j, r)   # (nobody can answer a request when ask_who needs a friend and there is none: it simply waits for the host)
    return r


def reqs_public(j):
    reqs_prune(j)
    out = []
    for r in j["reqs"]:
        others = req_others(j, r)
        who = j.get("ask_who") if j.get("ask_who") in ASK_WHO else "anyone"
        need = 1 if who in ("anyone", "host") else len(others) // 2 + 1
        out.append({"id": r["id"], "by": r["by"][:8], "name": r["name"], "kind": r["kind"], "pos": r["pos"], "status": r["status"],
                    "yes": len(r["yes"] & others), "need": need, "who": who,
                    "voted": [x[:8] for x in (r["yes"] | r["no"])], "host_voted": ("host" in r["yes"] or "host" in r["no"])})
    return out


def req_vote(j, rid, voter, yes):
    reqs_prune(j)
    for r in j["reqs"]:
        if r["id"] == rid and r["status"] == "wait" and voter != r["by"]:
            (r["yes"] if yes else r["no"]).add(voter)
            (r["no"] if yes else r["yes"]).discard(voter)
            req_decide(j, r)
            return True
    return False


def jam_rule(code, rule):
    """None = there is no such Jam, otherwise whether the host allows this to the friends."""
    with jam_lock:
        j = jam_for(str(code or ""))
        return None if j is None else bool(j.get(rule, RULE_DEFAULTS.get(rule, False)))


def jam_extra(j):
    """What the friends' pages also get: the likes of the song that plays and the host's shared week."""
    tid = ((j.get("state") or {}).get("track") or {}).get("id")
    return {"likes": len(j.get("likes", {}).get(tid, ())) if tid else 0, "share": j.get("host_week"), "rules": jam_rules(j), "reqs": reqs_public(j),
            "shares": [{"by": k[:8], **v} for k, v in j.get("shares", {}).items()]}


def jam_info(j):
    return {"active": True, "code": j["code"], "urls": lan_urls(j["code"]),
            "control": j["control"], "allow_add": j["allow_add"], "vote": j.get("vote", True), "seek": bool(j.get("seek")),
            "guests": guest_names(j), "tunnel": tunnel_state(), "rules": jam_rules(j), "kicked": len(j.get("banned", ()))}


# ---- host side (only reachable from this PC) ----
@app.get("/api/jam/info")
def jam_info_route():
    with jam_lock:
        return jsonify(jam_info(jam) if jam else {"active": False})


@app.post("/api/jam/start")
def jam_start():
    global jam
    with jam_lock:
        if not jam:
            code = "".join(secrets.choice(JAM_ALPHABET) for _ in range(6))
            jam = {"code": code, "state": None, "guests": {}, "adds": [], "cmds": [], "control": True,
                   "allow_add": True, "vote": True, "seek": True, "video": False, "lyrics": True, "sing": True, "chat": True, "like": True, "votes": {}, "ask": True, "ask_who": "anyone", "reqs": []}
        return jsonify(jam_info(jam))


def jam_end():
    global jam
    with jam_lock:
        jam = None
    tunnel_stop()  # no public link stays open without a Jam


@app.post("/api/jam/stop")
def jam_stop():
    jam_end()
    return jsonify(active=False)


@app.post("/api/jam/settings")
def jam_settings():
    d = request.get_json(force=True, silent=True) or {}
    with jam_lock:
        if not jam:
            return jsonify(active=False)
        for k in RULE_DEFAULTS:
            if k in d:
                jam[k] = bool(d[k])
        if d.get("ask_who") in ASK_WHO:
            jam["ask_who"] = d["ask_who"]
        if "vote" in d:
            jam["votes"] = {}
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    with jam_lock:
        return jsonify(jam_info(jam) if jam else {"active": False})


@app.post("/api/jam/kick")
def jam_kick():
    """The host removes a friend (by name): that device cannot follow the Jam any more."""
    d = request.get_json(force=True, silent=True) or {}
    name = str(d.get("name") or "").strip()
    with jam_lock:
        if not jam:
            return jsonify(active=False)
        ids = [k for k, v in jam["guests"].items() if v.get("name") == name]
        for k in ids:
            jam.setdefault("banned", set()).add(k)
            jam["guests"].pop(k, None)
        return jsonify(ok=True, removed=len(ids))


@app.post("/api/jam/host-sync")
def jam_host_sync():
    d = request.get_json(force=True, silent=True) or {}
    with jam_lock:
        if not jam:
            return jsonify(ended=True)
        try:
            pos = float(d.get("pos") or 0)
        except (TypeError, ValueError):
            pos = 0.0
        if not math.isfinite(pos) or pos < 0:
            pos = 0.0
        jam["host"] = str(d.get("host") or "").strip()[:24]
        ups = [clean_jam_track(t) for t in (d.get("upcoming") or [])[:20]]
        old_id = ((jam.get("state") or {}).get("track") or {}).get("id")
        jam["state"] = {"track": clean_jam_track(d.get("track")), "playing": bool(d.get("playing")),
                        "pos": pos, "ts": time.time(), "upcoming": [u for u in ups if u]}
        if ((jam["state"].get("track") or {}).get("id")) != old_id:
            jam["votes"] = {}   # a new song: the votes start again
        adds, cmds, msgs = jam["adds"], jam["cmds"], jam.get("msgs", [])
        jam["adds"], jam["cmds"], jam["msgs"] = [], [], []
        jam["reqdirty"] = False
        reqs = reqs_public(jam)
        out = jsonify(guests=guest_names(jam), control=jam["control"], allow_add=jam["allow_add"], adds=adds, cmds=cmds, msgs=msgs,
                      tunnel=tunnel_state(), vote=jam.get("vote", True), seek=bool(jam.get("seek")), rules=jam_rules(jam), reqs=reqs)
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()   # friends' pages are told right now
    return out


@app.get("/api/jam/host-wait")
def jam_host_wait():
    """The host's page waits here; it is answered the moment a friend presses a button or adds a song."""
    with jam_cv:
        def pending():
            with jam_lock:
                return bool(jam and (jam["adds"] or jam["cmds"] or jam.get("reqdirty")))
        if not pending():
            jam_cv.wait(timeout=20)
    return jsonify(pending=pending())


@app.get("/api/jam/g/stream")
def jam_g_stream():
    """A friend's page listens here: every change the host makes arrives at once (server-sent events)."""
    code = request.args.get("c", "")
    gid = request.args.get("id", "")[:40]
    name = (request.args.get("name") or "Guest").strip()[:24] or "Guest"

    def snapshot():
        with jam_lock:
            j = jam_for(code)
            if not j:
                return None
            if gid in j.get("banned", ()):
                return None
            if gid:
                j["guests"][gid] = {"name": name, "seen": time.time()}
            vn, need = jam_votes(j)
            return {"server_now": time.time(), "state": j["state"], "host": j.get("host", ""), "guests": guest_names(j), "control": j["control"], "allow_add": j["allow_add"], "seek": bool(j.get("seek")),
                    "vote": vote_on(j), "votes": vn, "need": need, **jam_extra(j)}

    def gen():
        last = -1
        while True:
            with jam_cv:
                woke = True
                if jam_ver[0] == last:
                    woke = jam_cv.wait(timeout=12)
                ver = jam_ver[0]
            snap = snapshot()
            if snap is None:
                yield "event: over\ndata: {}\n\n"
                return
            if ver != last or not woke:
                last = ver
                yield f"data: {json.dumps(snap)}\n\n"
    return Response(gen(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---- guest side (friends' devices; every call needs the Jam code) ----
@app.get("/api/jam/g/state")
def jam_g_state():
    gid = request.args.get("id", "")[:40]
    name = (request.args.get("name") or "Guest").strip()[:24] or "Guest"
    with jam_lock:
        j = jam_for(request.args.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if gid in j.get("banned", ()):
            return jsonify(error="kicked"), 403
        if gid:
            j["guests"][gid] = {"name": name, "seen": time.time()}
        vn, need = jam_votes(j)
        return jsonify(server_now=time.time(), state=j["state"], host=j.get("host", ""),
                       guests=guest_names(j), control=j["control"], allow_add=j["allow_add"], seek=bool(j.get("seek")), vote=vote_on(j), votes=vn, need=need, **jam_extra(j))


@app.post("/api/jam/g/add")
def jam_g_add():
    d = request.get_json(force=True, silent=True) or {}
    t = clean_track(d.get("track"))
    if not t:
        return jsonify(error="bad track"), 400
    with jam_lock:
        j = jam_for(d.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if not j["allow_add"]:
            return jsonify(error="The host turned off adding songs"), 403
        if len(j["adds"]) >= 30:
            return jsonify(error="busy"), 429
        j["adds"].append({"name": (str(d.get("name") or "A friend").strip()[:24] or "A friend"), "track": t, "next": bool(d.get("next"))})
    with jam_cv:
        jam_cv.notify_all()
    return jsonify(ok=True)


@app.post("/api/jam/g/cmd")
def jam_g_cmd():
    d = request.get_json(force=True, silent=True) or {}
    cmd = d.get("cmd")
    if cmd not in ("toggle", "next", "prev"):
        return jsonify(error="bad command"), 400
    with jam_lock:
        j = jam_for(d.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if not j["control"]:
            return jsonify(error="The host hasn't allowed this"), 403
        asked = False
        if j.get("ask", True) and j.get("ask_" + cmd, True):
            gid = str(d.get("id") or "")[:40]
            if not gid or gid not in j["guests"]:
                return jsonify(error="join the Jam first"), 400
            r = req_new(j, gid, j["guests"][gid].get("name", "A friend"), cmd)
            if r is None:
                return jsonify(error="Too many questions are waiting"), 429
            asked = r["status"] == "wait"
        elif len(j["cmds"]) < 20:
            j["cmds"].append(cmd)
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    return jsonify(ok=True, asked=asked)


@app.post("/api/jam/g/seek")
def jam_g_seek():
    """A friend jumps to a second of the song (only when the host allowed it). The host's player jumps, so everyone follows."""
    d = request.get_json(force=True, silent=True) or {}
    try:
        pos = float(d.get("pos"))
    except (TypeError, ValueError):
        return jsonify(error="bad time"), 400
    if not math.isfinite(pos) or pos < 0 or pos > 36000:
        return jsonify(error="bad time"), 400
    with jam_lock:
        j = jam_for(d.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if not j.get("seek"):
            return jsonify(error="The host hasn't allowed jumping in the song"), 403
        asked = False
        if j.get("ask", True) and j.get("ask_seek", True):
            gid = str(d.get("id") or "")[:40]
            if not gid or gid not in j["guests"]:
                return jsonify(error="join the Jam first"), 400
            r = req_new(j, gid, j["guests"][gid].get("name", "A friend"), "seek", pos)
            if r is None:
                return jsonify(error="Too many questions are waiting"), 429
            asked = r["status"] == "wait"
        else:
            j["cmds"] = [c for c in j["cmds"] if not str(c).startswith("seek:")][:19]
            j["cmds"].append("seek:%.2f" % pos)
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    return jsonify(ok=True, asked=asked)


@app.post("/api/jam/g/react")
def jam_g_react():
    """A friend likes the song that plays, or sends the host a short message. The host sees it as a note."""
    d = request.get_json(force=True, silent=True) or {}
    gid = str(d.get("id") or "")[:40]
    name = (str(d.get("name") or "A friend").strip()[:24] or "A friend")
    kind = d.get("kind")
    with jam_lock:
        j = jam_for(d.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if not gid or gid not in j["guests"]:
            return jsonify(error="join the Jam first"), 400
        if not j.get("chat" if kind == "say" else "like", True):
            return jsonify(error="The host turned this off"), 403
        now = time.time()
        last = j.setdefault("last_react", {})
        if now - last.get(gid, 0) < 1.5:
            return jsonify(error="slow down"), 429
        last[gid] = now
        st_track = (j.get("state") or {}).get("track") or {}
        msgs = j.setdefault("msgs", [])
        if len(msgs) >= 30:
            return jsonify(error="busy"), 429
        if kind == "like":
            tid = st_track.get("id")
            if not tid:
                return jsonify(error="nothing is playing"), 400
            j.setdefault("likes", {}).setdefault(tid, set()).add(gid)
            if len(j["likes"]) > 50:
                j["likes"].pop(next(iter(j["likes"])), None)
            msgs.append({"name": name, "text": "likes “" + str(st_track.get("title") or "this song")[:60] + "”"})
        elif kind == "say":
            text = re.sub(r"\s+", " ", str(d.get("text") or "")).strip()[:80]
            if not text:
                return jsonify(error="empty"), 400
            msgs.append({"name": name, "text": text})
        else:
            return jsonify(error="bad kind"), 400
        likes = len(j.get("likes", {}).get(st_track.get("id"), ()))
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    return jsonify(ok=True, likes=likes)


@app.post("/api/jam/share")
def jam_share():
    """The host shares a list of songs (for example the week's most played) with everyone in the Jam; friends can add them to the queue."""
    d = request.get_json(force=True, silent=True) or {}
    with jam_lock:
        if not jam:
            return jsonify(active=False)
        sh = d.get("share")
        if not sh:
            jam["host_week"] = None
        else:
            items = []
            for t in (sh.get("items") or [])[:8]:
                c = clean_track(t)
                if c:
                    try:
                        c["n"] = max(0, min(999, int(t.get("n") or 0)))
                    except (TypeError, ValueError):
                        c["n"] = 0
                    items.append(c)
            try:
                hours = round(max(0.0, min(999.0, float(sh.get("hours") or 0))), 1)
            except (TypeError, ValueError):
                hours = 0.0
            jam["host_week"] = {"title": str(sh.get("title") or "My week in music")[:40], "hours": hours, "count": max(0, min(99999, int(sh.get("count") or 0))) if str(sh.get("count") or "0").isdigit() else 0, "items": items} if items else None
        out = jam["host_week"]
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    return jsonify(ok=True, share=out)


@app.post("/api/jam/g/share")
def jam_g_share():
    """A friend shares their own most played songs of the week with everyone in the Jam (or stops sharing)."""
    d = request.get_json(force=True, silent=True) or {}
    gid = str(d.get("id") or "")[:40]
    with jam_lock:
        j = jam_for(d.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if not jam_rules(j)["share"]:
            return jsonify(error="The host turned off sharing"), 403
        if not gid or gid not in j["guests"] or gid in j.get("banned", ()):
            return jsonify(error="join the Jam first"), 400
        sh = d.get("share")
        shares = j.setdefault("shares", {})
        if not sh:
            shares.pop(gid, None)
        else:
            items = []
            for t in (sh.get("items") or [])[:8]:
                c = clean_track(t)
                if c:
                    try:
                        c["n"] = max(0, min(999, int(t.get("n") or 0)))
                    except (TypeError, ValueError):
                        c["n"] = 0
                    items.append(c)
            if not items:
                return jsonify(error="You haven't listened to enough songs yet"), 400
            try:
                hours = round(max(0.0, min(999.0, float(sh.get("hours") or 0))), 1)
            except (TypeError, ValueError):
                hours = 0.0
            try:
                count = max(0, min(99999, int(sh.get("count") or 0)))
            except (TypeError, ValueError):
                count = 0
            if gid not in shares and len(shares) >= 8:
                return jsonify(error="busy"), 429
            name = (str(d.get("name") or "A friend").strip()[:24] or "A friend")
            shares[gid] = {"name": name, "title": "My week in music", "hours": hours, "count": count, "items": items}
            j.setdefault("msgs", []).append({"name": name, "text": "shared their week in music"})
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    return jsonify(ok=True)


@app.post("/api/jam/g/req-vote")
def jam_g_req_vote():
    """A friend answers another person's question (allow / deny)."""
    d = request.get_json(force=True, silent=True) or {}
    gid = str(d.get("id") or "")[:40]
    with jam_lock:
        j = jam_for(d.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if not gid or gid not in j["guests"] or gid in j.get("banned", ()):
            return jsonify(error="join the Jam first"), 400
        ok = req_vote(j, str(d.get("req") or ""), gid, bool(d.get("yes")))
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    return jsonify(ok=ok)


@app.post("/api/jam/req-vote")
def jam_req_vote():
    """The host answers a friend's question (allow / deny)."""
    d = request.get_json(force=True, silent=True) or {}
    with jam_lock:
        if not jam:
            return jsonify(active=False)
        ok = req_vote(jam, str(d.get("req") or ""), "host", bool(d.get("yes")))
        cmds = list(jam["cmds"])
    with jam_cv:
        jam_ver[0] += 1
        jam_cv.notify_all()
    return jsonify(ok=ok)


@app.post("/api/jam/g/vote")
def jam_g_vote():
    """A friend votes to skip the song that plays now. When most of the friends who are here agree, the host skips it."""
    d = request.get_json(force=True, silent=True) or {}
    gid = str(d.get("id") or "")[:40]
    with jam_lock:
        j = jam_for(d.get("c", ""))
        if not j:
            return jsonify(error="nojam"), 404
        if not vote_on(j):
            return jsonify(error="Voting is off (the host turned it off, or fewer than 2 friends are here)"), 403
        tid = ((j.get("state") or {}).get("track") or {}).get("id")
        if not tid or not gid or gid not in j["guests"]:
            return jsonify(error="nothing to vote on"), 400
        j["votes"][gid] = tid
        n, need = jam_votes(j)
        skipped = n >= need
        if skipped:
            j["votes"] = {}
            if len(j["cmds"]) < 20:
                j["cmds"].append("next")
    with jam_cv:
        jam_cv.notify_all()
    return jsonify(ok=True, votes=0 if skipped else n, need=need, skipped=skipped)


# ---- what the host can do, the guests can do too: the words of the playing song, and the song without its singer ----
kar_guest = {}   # video id -> (job id, time): one instrumental is made once and shared by every friend


def jam_ok(code):
    with jam_lock:
        return jam_for(str(code or "")) is not None


@app.get("/api/jam/g/lyrics/<vid>")
def jam_g_lyrics(vid):
    ok = jam_rule(request.args.get("c", ""), "lyrics")
    if ok is None:
        return jsonify(error="nojam"), 404
    if not ok:
        return jsonify(error="The host turned off lyrics", kind="none", lines=[]), 403
    return lyrics(vid)


@app.post("/api/jam/g/kar")
def jam_g_kar():
    d = request.get_json(force=True, silent=True) or {}
    ok = jam_rule(d.get("c"), "sing")
    if ok is None:
        return jsonify(error="nojam"), 404
    if not ok:
        return jsonify(error="The host turned off taking the singer out"), 403
    vid = str(d.get("id") or "")
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    c = kar_guest.get(vid)
    if c and time.time() - c[1] < 3000 and kar_jobs.get(c[0]) and kar_jobs[c[0]].get("status") in ("working", "done"):
        return jsonify(id=c[0])
    with kar_lock:
        if sum(1 for j in kar_jobs.values() if j.get("status") == "working") >= 2:
            return jsonify(error="The host's computer is busy, try again in a moment"), 429
        job_id = uuid.uuid4().hex[:10]
        kar_jobs[job_id] = {"status": "working", "step": "Starting…", "error": ""}
        while len(kar_jobs) > 20:
            kar_jobs.pop(next(iter(kar_jobs)))
    kar_guest[vid] = (job_id, time.time())
    threading.Thread(target=kar_run, args=(job_id, vid, "", f"http://127.0.0.1:{PORT}/", str(d.get("title") or "")[:200], str(d.get("artist") or "")[:100], True), daemon=True).start()
    return jsonify(id=job_id)


@app.get("/api/jam/g/kar/job/<job_id>")
def jam_g_kar_job(job_id):
    if not jam_ok(request.args.get("c", "")):
        return jsonify(error="nojam"), 404
    return kar_job(job_id)


@app.get("/api/jam/g/kar/file/<job_id>")
def jam_g_kar_file(job_id):
    if not jam_ok(request.args.get("c", "")):
        abort(404)
    if not re.fullmatch(r"[0-9a-f]{10}", job_id):
        abort(404)
    return send_from_directory(KAR_DIR, job_id + ".wav", mimetype="audio/wav", max_age=0)

@app.get("/api/jam/g/video/<vid>")
def jam_g_video(vid):
    """The picture of the song's music video for the friends (only when the host switched it on). The sound still comes from the normal stream."""
    ok = jam_rule(request.args.get("c", ""), "video")
    if ok is None:
        abort(404)
    if not ok:
        abort(403)
    return video(vid)


@app.get("/api/jam/g/search")
def jam_g_search():
    with jam_lock:
        j = jam_for(request.args.get("c", ""))
        ok, allowed = j is not None, bool(j and j["allow_add"])
    if not ok:
        return jsonify(error="nojam"), 404
    if not allowed:
        return jsonify(error="The host turned off adding songs"), 403
    return search()


# ======================================================================
#  Public link (Cloudflare "quick tunnel"): lets friends on other networks join.
#  The helper program (cloudflared) is downloaded the first time you click the button.
#  Only the Jam pages are reachable through it (see guard() above).
# ======================================================================
CF_BASE = os.environ.get("TV_CF_BASE", "https://github.com/cloudflare/cloudflared/releases/latest/download/")
CF_MIN_SIZE = int(os.environ.get("TV_CF_MIN", 5_000_000))
CF_URL_WAIT = int(os.environ.get("TV_CF_URL_WAIT", 45))     # seconds to wait for the link
CF_REACH_WAIT = int(os.environ.get("TV_CF_REACH_WAIT", 40))  # seconds to wait until it answers
tunnel = {"status": "off", "url": "", "progress": 0, "error": "", "reachable": False}
tunnel_lock = threading.Lock()
tunnel_proc = None
tunnel_gen = 0


def tunnel_state():
    with tunnel_lock:
        return dict(tunnel)


def set_tunnel(gen, **kw):
    with tunnel_lock:
        if gen == tunnel_gen:
            tunnel.update(kw)


def cf_asset():
    """(download file name, local file name) for this computer, or (None, None)."""
    if os.name == "nt":
        return "cloudflared-windows-amd64.exe", "cloudflared.exe"
    if sys.platform.startswith("linux"):
        arch = "arm64" if os.uname().machine.lower() in ("aarch64", "arm64") else "amd64"
        return f"cloudflared-linux-{arch}", "cloudflared"
    return None, None


def tunnel_stop():
    global tunnel_proc, tunnel_gen
    with tunnel_lock:
        tunnel_gen += 1
        p, tunnel_proc = tunnel_proc, None
        tunnel.update(status="off", url="", progress=0, error="", reachable=False)
    if p and p.poll() is None:
        try:
            p.terminate()
            p.wait(timeout=5)
        except Exception:  # noqa: BLE001
            try:
                p.kill()
            except Exception:  # noqa: BLE001
                pass


atexit.register(tunnel_stop)


def tunnel_download(gen, exe, asset):
    set_tunnel(gen, status="downloading", progress=0, error="")
    part = exe.with_name(exe.name + ".part")
    try:
        req = urllib.request.Request(CF_BASE + asset, headers={"User-Agent": "MishaMP3"})
        with urllib.request.urlopen(req, timeout=30) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if total:
                    set_tunnel(gen, progress=min(99, int(done * 100 / total)))
        if part.stat().st_size < CF_MIN_SIZE:
            raise RuntimeError("The download was incomplete.")
        rel = _http_json("https://api.github.com/repos/cloudflare/cloudflared/releases/latest")   # (Cloudflare's own release says what the file must be)
        want = next((str(a.get("digest") or "") for a in rel.get("assets") or [] if a.get("name") == asset), "")
        with open(part, "rb") as f:
            have = "sha256:" + hashlib.file_digest(f, "sha256").hexdigest()
        if have != want:
            raise RuntimeError("The downloaded program did not match its checksum, so it was not started.")
        os.replace(part, exe)
        if os.name != "nt":
            os.chmod(exe, 0o755)
    finally:
        try:
            if part.exists():
                part.unlink()
        except OSError:
            pass


def tunnel_worker(gen):
    global tunnel_proc
    try:
        asset, local = cf_asset()
        exe = Path(os.environ["TV_CLOUDFLARED"]) if os.environ.get("TV_CLOUDFLARED") else (APP_DIR / local if local else None)
        if exe is None:
            set_tunnel(gen, status="error", error="Public links are only built in for Windows.")
            return
        if not exe.exists():
            tunnel_download(gen, exe, asset)
        if gen != tunnel_gen:
            return
        set_tunnel(gen, status="starting", progress=100, url="", reachable=False)
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        proc = subprocess.Popen(
            [str(exe), "tunnel", "--url", f"http://127.0.0.1:{PORT}", "--no-autoupdate"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", bufsize=1, creationflags=flags)
        with tunnel_lock:
            if gen != tunnel_gen:
                proc.terminate()
                return
            tunnel_proc = proc
        found = {"url": ""}
        got = threading.Event()

        def reader():
            for line in proc.stdout:  # keep reading so the helper never blocks
                if not found["url"]:
                    for m in re.finditer(r"https://([a-z0-9-]+)\.trycloudflare\.com", line):
                        if m.group(1) != "api":
                            found["url"] = m.group(0)
                            got.set()
                            break
            got.set()

        threading.Thread(target=reader, daemon=True).start()
        got.wait(CF_URL_WAIT)
        if not found["url"]:
            if gen == tunnel_gen:
                set_tunnel(gen, status="error", error="Could not create the link. Check your internet and try again.")
                tunnel_kill(proc)
            return
        url = found["url"]
        set_tunnel(gen, status="on", url=url, reachable=False)   # the link shows at once; it is checked in the background

        def check():
            end = time.time() + CF_REACH_WAIT
            while time.time() < end and gen == tunnel_gen and proc.poll() is None:
                try:
                    with urllib.request.urlopen(url + "/join/ping", timeout=4) as r:
                        if r.status == 200:
                            set_tunnel(gen, reachable=True)
                            return
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(1)
        threading.Thread(target=check, daemon=True).start()
        proc.wait()  # stays here while the helper runs
        if gen == tunnel_gen:
            set_tunnel(gen, status="error", url="", error="The public link stopped. Click the button to make a new one.")
    except OSError as e:
        msg = "Not enough free space on your drive (about 100 MB needed)." if e.errno == 28 else \
              "Could not download the helper: " + str(e)[:150]
        set_tunnel(gen, status="error", error=msg)
    except Exception as e:  # noqa: BLE001
        set_tunnel(gen, status="error", error=str(e)[:200] or "Something went wrong.")


def tunnel_kill(p):
    try:
        p.terminate()
    except Exception:  # noqa: BLE001
        pass


@app.get("/api/tunnel")
def tunnel_get():
    return jsonify(tunnel_state())


@app.post("/api/tunnel/start")
def tunnel_start():
    global tunnel_gen
    with jam_lock:
        if not jam:
            return jsonify(error="Start a Jam first"), 400
    with tunnel_lock:
        if tunnel["status"] in ("downloading", "starting", "on"):
            return jsonify(dict(tunnel))
        tunnel_gen += 1
        gen = tunnel_gen
        tunnel.update(status="starting", url="", progress=0, error="", reachable=False)
    threading.Thread(target=tunnel_worker, args=(gen,), daemon=True).start()
    return jsonify(tunnel_state())


@app.post("/api/tunnel/stop")
def tunnel_off():
    tunnel_stop()
    return jsonify(tunnel_state())


# ---------- pictures (logo, title, background) ----------
ASSETS_DIR = RES_DIR / "assets"
PUBLIC_ASSETS = {"logo.png", "title.png"}  # the only pictures friends in a Jam may load


@app.get("/assets/<name>")
def asset(name):
    if not is_local() and not is_phone() and name not in PUBLIC_ASSETS:
        abort(403)
    return send_from_directory(ASSETS_DIR, name, max_age=0)  # always re-check: a changed picture must show up at once


@app.route("/join/<code>")
def join_page(code):
    f = RES_DIR / "guest.html"
    if not f.exists():
        return "guest.html is missing - put it next to app.py", 404
    return send_from_directory(RES_DIR, "guest.html")


# ---------- optional: save as MP3 ----------
def run_save(job_id, vid, on_pct=None):
    job = jobs[job_id]
    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(MUSIC_DIR / "%(title)s.%(ext)s"),
        "noplaylist": True, "quiet": True, "no_warnings": True,
        "windowsfilenames": True,
        "progress_hooks": [lambda d: on_pct and d.get("status") == "downloading" and on_pct(int(100 * (d.get("downloaded_bytes") or 0) / (d.get("total_bytes") or d.get("total_bytes_estimate") or 1)))],
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"},
            {"key": "FFmpegMetadata", "add_metadata": True},
        ],
    }
    if FFMPEG:
        opts["ffmpeg_location"] = FFMPEG
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={vid}", download=True)
        try:   # remember exactly which file this song became
            fp = ((info or {}).get("requested_downloads") or [{}])[0].get("filepath") or ""
            if fp.lower().endswith(".mp3") and Path(fp).exists():
                saved_map_set(vid, Path(fp).name)
        except Exception:  # noqa: BLE001
            pass
        with jobs_lock:
            job["status"] = "done"
    except Exception as e:  # noqa: BLE001
        msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
        with jobs_lock:
            job["status"] = "error"
            job["error"] = msg[:200]


@app.post("/api/save")
def save_mp3():
    d = request.get_json(force=True)
    vid = str(d.get("id", ""))
    if not VID_RE.match(vid):
        return jsonify(error="bad id"), 400
    job_id = uuid.uuid4().hex[:8]
    with jobs_lock:
        jobs[job_id] = {"id": job_id, "title": str(d.get("title") or vid)[:200],
                        "status": "working", "error": ""}
    threading.Thread(target=run_save, args=(job_id, vid), daemon=True).start()
    return jsonify(id=job_id)


@app.post("/api/save-mix")
def save_mix():
    """A WAV the page made (the Karaoke add-on's mix) -> an MP3 in the music folder."""
    if not FFMPEG:
        return jsonify(error="ffmpeg is missing, cannot make the MP3"), 500
    wav = request.get_data()
    if len(wav) < 1000 or wav[:4] != b"RIFF":
        return jsonify(error="no sound received"), 400
    title = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", request.args.get("title", "Karaoke")).strip()[:120] or "Karaoke"
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    out = MUSIC_DIR / f"{title} (karaoke).mp3"
    n = 2
    while out.exists():
        out = MUSIC_DIR / f"{title} (karaoke {n}).mp3"
        n += 1
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        p = subprocess.run([FFMPEG, "-y", "-i", "pipe:0", "-vn", "-codec:a", "libmp3lame", "-b:a", "256k",
                            "-metadata", f"title={title} (karaoke)", str(out)],
                           input=wav, capture_output=True, timeout=300, creationflags=flags)
    except Exception as e:  # noqa: BLE001
        return jsonify(error=str(e)[:200]), 500
    if p.returncode != 0 or not out.exists():
        return jsonify(error="could not make the MP3"), 500
    return jsonify(ok=True, file=out.name)


@app.get("/api/jobs")
def list_jobs():
    with jobs_lock:
        return jsonify(list(jobs.values()))


@app.get("/api/saved")
def saved():
    files = sorted(MUSIC_DIR.glob("*.mp3"), key=lambda p: -p.stat().st_mtime)
    return jsonify([{"file": p.name, "title": p.stem} for p in files])


@app.get("/music/<path:name>")
def serve_music(name):
    return send_from_directory(MUSIC_DIR, name, conditional=True)


@app.post("/api/open-folder")
def open_folder():
    try:
        if os.name == "nt":
            os.startfile(MUSIC_DIR)  # type: ignore[attr-defined]
        elif shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", str(MUSIC_DIR)])
        else:
            subprocess.Popen(["open", str(MUSIC_DIR)])
    except Exception:
        pass
    return jsonify(ok=True)


_warm_once = []


@app.route("/")
def index():
    if not _warm_once:
        _warm_once.append(1)
        tm = threading.Timer(25, rec_warm)
        tm.daemon = True
        tm.start()
    for folder in (RES_DIR, RES_DIR / "static"):
        if (folder / "index.html").exists():
            return send_from_directory(folder, "index.html")
    return "index.html not found - put it in the same folder as app.py", 404


# ---------------------------------------------------------------------------
# Start with Windows and wait in the background (the desktop app only), so it opens at once. Setup asks; Settings > Performance changes it.
# The Windows "Run" key is the one truth. desktop.py fills APP_HOOKS with show() and quit().
# ---------------------------------------------------------------------------
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "MsCH.mp3"
BG_ASKED = APP_DIR / ".bg_asked"     # the question was answered (in Setup or in the app)
APP_HOOKS = {}


BG_REMOVED = True   # 1.14.111: no more waiting in the background / starting with Windows (it worked badly): closing the window quits the app


def bg_possible():
    if BG_REMOVED:
        return False
    return os.name == "nt" and bool(APP_HOOKS) and (bool(getattr(sys, "frozen", False)) or bool(os.environ.get("MM_BG_TEST")))


def bg_enabled():
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return getattr(sys, "msch_open", str(sys.executable)).lower() in str(winreg.QueryValueEx(k, RUN_NAME)[0]).lower()
    except OSError:
        return False


def bg_set(on):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, getattr(sys, "msch_open", f'"{sys.executable}"') + " --background")
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except OSError:
                pass


def bg_state():
    possible = bg_possible()
    return {"possible": possible, "on": possible and bg_enabled(), "asked": BG_ASKED.exists()}


@app.get("/api/background")
def background_get():
    return jsonify(bg_state())


@app.post("/api/background")
def background_set():
    d = request.get_json(force=True, silent=True) or {}
    if not bg_possible():
        return jsonify(bg_state())
    try:
        bg_set(bool(d.get("on")))
        BG_ASKED.write_text("1")
    except OSError as e:
        return jsonify(error=str(e)), 500
    return jsonify(bg_state())


@app.post("/api/app/show")
def app_show():
    """A second start of the app: the one that is already running brings its window out."""
    show = APP_HOOKS.get("show")
    return jsonify(ok=bool(show and show()))


@app.post("/api/app/quit")
def app_quit():
    quit_ = APP_HOOKS.get("quit")
    if quit_:
        threading.Timer(.3, quit_).start()
    return jsonify(ok=bool(quit_))


def already_running():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            return True
    except OSError:
        return False


if __name__ == "__main__":
    if already_running():  # a second click on the icon just reopens the app
        webbrowser.open(f"http://127.0.0.1:{PORT}")
        sys.exit(0)
    (APP_DIR / "mishamp3.pid").write_text(str(os.getpid()))
    first_addons()
    threading.Timer(25, voice_wanted).start()
    print(f"MsCH.mp3 running at http://127.0.0.1:{PORT}")
    print(f"Saved MP3s go to: {MUSIC_DIR}")
    print("Jam: friends on your network can join while a Jam is running.")
    threading.Timer(1.0, lambda: os.environ.get("TV_NO_BROWSER") or webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    threading.Thread(target=priority_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=PORT, debug=False, threaded=True)
