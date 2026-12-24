"""Online genre lookups for MsCH.mp3 (free services, no keys, they only get the author and the song name).

  iTunes search      -> one genre name for the song            (fast, good for popular songs)
  Deezer search      -> the genre of the song's album          (a second opinion)
  MusicBrainz search -> tags of the author ("new wave", "post-punk"...)  (good for subgenres)

lookup() asks all three at the same time and tells which ones answered, so a failure can be seen (and fixed).
"""
import difflib
import json
import re
import ssl
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = "MsCH.mp3/1.4 (personal music player)"
_ctx = None
_mb_cache = {}      # author key -> (time, tags)
_mb_last = [0.0]    # MusicBrainz asks for at most one request per second


def _ssl_ctx():
    global _ctx
    if _ctx is None:
        try:
            import certifi
            _ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:  # noqa: BLE001
            _ctx = ssl.create_default_context()
    return _ctx


def http_json(url, timeout=7):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def clean_title(s):
    s = re.sub(r"\s*[\(\[\{][^\)\]\}]*[\)\]\}]", " ", s or "")
    s = re.sub(r"\b(feat|ft|featuring)\.?\s.*$", "", s, flags=re.I)
    s = re.sub(r"\b(official|video|audio|lyrics?|lyric|hd|hq|4k|remaster(ed)?|visualizer|full song|music|clip|mv)\b", " ", s, flags=re.I)
    s = re.sub(r"[\"“”]", "", s)
    return re.sub(r"\s+", " ", s).strip(" -–—|")


def clean_artist(s):
    s = re.sub(r"\s*-\s*Topic$", "", s or "", flags=re.I)
    s = re.sub(r"VEVO$", "", s.strip(), flags=re.I)
    s = re.sub(r"\b(feat|ft|featuring)\.?\s.*$", "", s, flags=re.I)
    return s.strip()


def _key(s):
    return re.sub(r"[^a-z0-9Ѐ-ӿ]+", "", (s or "").lower())


def sim(a, b):
    a, b = _key(a), _key(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if min(len(a), len(b)) >= 4 and (a in b or b in a):
        return 0.9
    return difflib.SequenceMatcher(None, a, b).ratio()


def _split(artist, title):
    """The author and the song name, as clean as they can be made from a YouTube title."""
    a = clean_artist(artist)
    t = title or ""
    if " - " in t:
        left, right = t.split(" - ", 1)
        if not a or sim(left, a) >= 0.6:
            t = right
    return a, clean_title(t)


def itunes(artist, title):
    best = None
    for q in (f"{artist} {title}".strip(), title):
        if not q:
            continue
        js = http_json("https://itunes.apple.com/search?" + urllib.parse.urlencode({"term": q[:120], "entity": "song", "limit": 10}))
        for it in js.get("results") or []:
            sa, st = sim(artist, it.get("artistName")), sim(title, it.get("trackName"))
            if sa >= 0.6 and st >= 0.7 and it.get("primaryGenreName"):
                sc = sa + st
                if not best or sc > best[0]:
                    best = (sc, it["primaryGenreName"])
        if best:
            break
    return best[1] if best else None


def deezer(artist, title):
    q = f'artist:"{artist}" track:"{title}"'
    js = http_json("https://api.deezer.com/search?" + urllib.parse.urlencode({"q": q, "limit": 5}))
    for it in js.get("data") or []:
        if sim(artist, (it.get("artist") or {}).get("name")) >= 0.6 and sim(title, it.get("title")) >= 0.7:
            alb = (it.get("album") or {}).get("id")
            if not alb:
                continue
            al = http_json(f"https://api.deezer.com/album/{alb}")
            gs = [g.get("name") for g in ((al.get("genres") or {}).get("data") or []) if g.get("name")]
            if gs:
                return gs[0]
    return None


def musicbrainz(artist):
    k = _key(artist)
    c = _mb_cache.get(k)
    if c and time.time() - c[0] < 6 * 3600:
        return c[1]
    wait = 1.1 - (time.time() - _mb_last[0])
    if wait > 0:
        time.sleep(min(wait, 1.1))
    _mb_last[0] = time.time()
    js = http_json("https://musicbrainz.org/ws/2/artist/?" + urllib.parse.urlencode({"query": f'artist:"{artist}"', "fmt": "json", "limit": 3}))
    tags = []
    for a in js.get("artists") or []:
        if sim(artist, a.get("name")) >= 0.85:
            ts = sorted(a.get("tags") or [], key=lambda x: -int(x.get("count") or 0))
            tags = [str(x.get("name")) for x in ts if x.get("name")][:10]
            if tags:
                break
    _mb_cache[k] = (time.time(), tags)
    return tags


def lookup(artist, title):
    """{"itunes": genre or None, "deezer": genre or None, "mb": [tags], "err": {source: why it failed}, "artist": .., "title": ..}"""
    a, t = _split(artist, title)
    out = {"itunes": None, "deezer": None, "mb": [], "err": {}, "artist": a, "title": t}
    if not a:
        out["err"]["all"] = "no author name"
        return out
    jobs = {"itunes": lambda: itunes(a, t), "deezer": lambda: deezer(a, t), "mb": lambda: musicbrainz(a)}
    with ThreadPoolExecutor(3) as pool:
        futs = {k: pool.submit(f) for k, f in jobs.items()}
        for k, f in futs.items():
            try:
                out[k] = f.result(timeout=12)
            except Exception as e:  # noqa: BLE001
                out["err"][k] = type(e).__name__
    if out["mb"] is None:
        out["mb"] = []
    return out
