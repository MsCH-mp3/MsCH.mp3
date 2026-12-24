"""Song passport: which song of the open music catalogues a video really is.

Every sign (title, author, length, version, channel, popularity) is worth some points: log2 of how much more often it is seen on the right
song than on a wrong one (record linkage, Fellegi and Sunter 1969). The points are added up. Both ways to read a title are tried
("505 - Arctic Monkeys": author 505, or author Arctic Monkeys), and the catalogue decides which one is a real song.
Pure functions: no network in here, app.py brings the rows."""
import math
import re
import unicodedata
from functools import lru_cache

SURE = 11.0      # points from which a match is trusted (cover, album)
CERTAIN = 14.0   # points from which it may also correct the author

_LAT = dict(zip("абвгґдеєёжзиіїйклмнопрстуфхцчшщъыьэюя",
                "a b v g g d e e e zh z i i i i k l m n o p r s t u f kh ts ch sh shch  y  e yu ya".split(" ")))
VERSION = {
    "live": r"\blive\b|\bconcert\b|концерт", "remix": r"\bremix\b|\brmx\b|\bbootleg\b|\bmashup\b", "acoustic": r"\bacoustic\b|\bunplugged\b",
    "slowed": r"\bslowed\b|замедл|сповільн", "sped": r"\bsped\s*up\b|\bspeed\s*up\b|\bnightcore\b|ускор|пришвидш", "instr": r"\binstrumental\b|\bkaraoke\b|караоке|минус|мінус",
    "cover": r"\bcover(ed)?\b|\btribute\b|кавер|\bmade famous\b|\bin the style of\b", "demo": r"\bdemo\b", "edit": r"\bextended\b|\bclub mix\b"}
VERSION = {k: re.compile(v, re.I) for k, v in VERSION.items()}
JUNK = re.compile(r"\b(official|music|lyrics?|lyric|audio|video|visuali[sz]er|clip|hd|hq|4k|mv|m/v|remaster(ed)?|explicit|clean|full song|текст|кліп|клип|премьера|прем.єра|слова)\b|\b(19|20)\d\d\b", re.I)
FEAT = re.compile(r"\s*[\(\[]?\b(?:feat\.?|ft\.?|featuring|prod\.?(?:\s+by)?)\s+[^\)\]]*[\)\]]?", re.I)
COMPILATION = re.compile(r"\b(greatest hits|best of|the hits|top \d+|\d{4}s?\s+hits|hits \d|now that'?s|playlist|collection|essentials|party|workout|karaoke|tribute|various)\b", re.I)


@lru_cache(maxsize=20000)
def key(s):
    """Letters and digits of every alphabet, without case and without accents on Latin letters (Beyoncé = beyonce, й stays й)."""
    out = []
    for ch in unicodedata.normalize("NFKC", s or "").casefold():
        if ch == "ё":
            ch = "е"
        elif ch == "$":
            ch = "s"
        elif ord(ch) > 127:
            base = unicodedata.normalize("NFD", ch)[0]
            if base.isascii():
                ch = base
        if ch.isalnum():
            out.append(ch)
    return "".join(out)


@lru_cache(maxsize=20000)
def latin(s):
    return key("".join(_LAT.get(ch, ch) for ch in (s or "").lower())).replace("y", "i")   # ("Ельзи" is Elzy or Elzi)


def bare(name):
    """"The Stranglers" and "stranglers" are one band, "Группа КИНО" and "Кино" too."""
    return re.sub(r"(?i)^(the|группа|гурт)\s+(?=\S)", "", name or "")


def by(a, b):
    """0..1: how alike two authors are."""
    return max(alike(a, b), alike(bare(a), bare(b)))


@lru_cache(maxsize=20000)
def _grams(k):
    k = "^" + k + "$"
    return frozenset(k[i:i + 2] for i in range(len(k) - 1))


def alike(a, b):
    """0..1: how alike two names are (pairs of letters they share; another alphabet is compared by its sound)."""
    x, y = key(a), key(b)
    if not x or not y:
        return 0.0
    if x == y:
        return 1.0
    best = 2.0 * len(_grams(x) & _grams(y)) / (len(_grams(x)) + len(_grams(y)))
    if x.isascii() != y.isascii():
        p, q = (x.replace("kh", "h").replace("ks", "x").replace("oo", "u") for x in (latin(a), latin(b)))   # ("Бумбокс" is "Boombox")
        if p and q:
            best = max(best, .97 if p == q else 2.0 * len(_grams(p) & _grams(q)) / (len(_grams(p)) + len(_grams(q))))
    return best


def versions(s):
    return {k for k, r in VERSION.items() if r.search(s or "")}


def core(title):
    """The name of the song without brackets, "feat.", "official video" and the like."""
    t = FEAT.sub(" ", unicodedata.normalize("NFKC", title or ""))
    t = re.sub(r"[\(\[\{【].*?[\)\]\}】]", " ", t)
    t = re.sub(r"\s+-\s+[^-]*\b(remaster\w*|version|edit|mono|stereo|remix|live)\b.*$", " ", t, flags=re.I)
    t = re.sub(r"\s*\|\s*[^|]*$", " ", t) if JUNK.search(t.split("|")[-1]) and "|" in t else t
    t = JUNK.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip(" -–—|\"'«»“”/,.") or (title or "").strip()


SPLIT = re.compile(r"\s+[-–—|:]\s+|\s*(?://|\|)\s*|(?<=\S)[–—:]\s+|\s+[–—]")
PEOPLE = re.compile(r"\s*(?:,|;|/|&|\+|×|\s[xх]\s|\band\b|\bfeat\.?\s|\bft\.?\s|\bи\b|\bта\b)\s*", re.I)


def readings(title, channel, guess):
    """Every sensible way to read a title: [(author, song, points it starts with)]."""
    t = unicodedata.normalize("NFKC", title or "")
    out, seen = [], set()

    def add(a, s, w):
        a, s = FEAT.sub(" ", a or "").strip(" -–—|\"'"), core(s)
        k = (key(a), key(s))
        if k[0] and k[1] and k[0] != k[1] and k not in seen:
            seen.add(k)
            out.append((a, s, w))
    flat = re.sub(r"[\(\[\{【].*?[\)\]\}】]", " ", t)
    parts = [p.strip() for p in SPLIT.split(flat) if p and p.strip() and key(JUNK.sub(" ", p))]
    if len(parts) >= 2:
        for i, p in enumerate(parts[:3]):
            rest = [q for j, q in enumerate(parts[:4]) if j != i]
            for q in rest:
                w = 0 if (i == 0 and q == parts[1]) else -.5
                if key(p) == key(guess):
                    w += .5
                add(p, q, w)
    add(guess, parts[-1] if len(parts) > 1 and key(parts[0]) == key(guess) else flat, 0)
    add(channel, flat, 0)
    add(re.sub(r"(?i)(?<=\w)\s*(music|world|band|tv|hq)$", "", channel or ""), flat, -.5)   # ("LeTigreWorld")
    m = re.match(r"^([^\"“”«»]{2,40}?)\s*[\"“«]([^\"“”«»]{2,60})[\"”»]", t)   # Dr. Dog "Where'd All The Time Go?"
    if m:
        add(m.group(1), m.group(2), 0)
    m = re.match(r"^(.{2,}?)\s+by\.?\s+(\S.{1,40})$", core(t), re.I)
    if m:
        add(m.group(2), m.group(1), -.5)
    m = re.search(r"[\(\[]([^\)\]]{3,40})[\)\]]", t)
    if m and len(parts) < 2 and not JUNK.search(m.group(1)) and not versions(m.group(1)):
        add(m.group(1), flat, -1.5)
    return out[:9]


def points(read, title, channel, dur, row):
    """How much speaks for: this video is this song of the catalogue."""
    a, s, w = read
    song = max(alike(s, core(row["title"])), alike(s, row["title"]))
    if song < .72:
        return -99.0
    w += 9 if song == 1 else 6 if song >= .9 else 2
    k = key(core(row["title"]))
    if len(k) <= 3 or k.isdigit():   # (a very short name says less by itself)
        w -= 1.5
    names = [n for n in PEOPLE.split(a) if n and key(n)] or [a]
    who = max([by(a, row["artist"])] + [by(n, row["artist"]) for n in names])
    w += 8 if who == 1 else 6 if who >= .92 else 3 if who >= .82 else -9
    if channel and by(channel, row["artist"]) >= .92:
        w += 3
    if dur and row.get("dur"):
        d = abs(float(dur) - row["dur"])
        w += 4 if d <= 2 else 3 if d <= 5 else 1 if d <= 15 else -1 if d <= 45 else -3
    asked = versions(title)
    for v in asked ^ versions(row["title"] + " " + (row.get("album") or "") * (1 if "live" in asked else 0)):
        w -= 3 if v in asked and v in ("slowed", "sped", "edit", "live") else 6   # (a slowed or live take still has this author and this cover; a remix or a cover is another record)
    if COMPILATION.search(row.get("album") or ""):
        w -= 1.5
    odd = key(JUNK.sub(" ", FEAT.sub(" ", " ".join(re.findall(r"[\(\[](.*?)[\)\]]", row["title"])))))
    if odd and odd not in key(title):   # ("(Broadcast Rarities)": the plain record of the same song is the better answer)
        w -= 1
    if row.get("rank"):
        w += min(2.5, math.log10(1 + row["rank"]) / 2.4)
    return w


def judge(title, channel, guess, dur, rows):
    """The best row with its points, or None: {row..., pts, sure, certain}."""
    best, top = None, SURE - 1e-9
    reads = readings(title, channel, guess)
    whole = key(core(title))
    for row in rows:
        mine, a = [], key(bare(row["artist"]))
        if len(a) >= 4 and len(whole) > len(a) + 2 and a != key(guess):   # nothing between the author and the song: "Gorillaz  19-2000 (lyrics)"
            for one in (whole.removeprefix("the"), whole):
                if one.startswith(a):
                    mine.append((row["artist"], one[len(a):], -1.5))
                elif one.endswith(a):
                    mine.append((row["artist"], one[:-len(a)], -1.5))
        for rd in reads + mine[:1]:
            p = points(rd, title, channel, dur, row)
            if p > top:
                best, top = row, p
    if not best:
        return None
    return {**best, "pts": round(top, 1), "certain": top >= CERTAIN}


def official(guess, artist, channel=""):
    """The author to show: the catalogue's name when the guess is another one; "A x B", and a name as its own channel writes it, stay."""
    if not guess:
        return artist
    if key(guess) == key(artist):
        return guess if key(channel) == key(guess) or (artist.isascii() and not guess.isascii()) else artist
    if any(by(n, artist) >= .92 for n in PEOPLE.split(guess) if n) or guess.isascii() != artist.isascii() and by(guess, artist) >= .82:
        return guess
    return artist


def value(q, track, views=0, place=0, match=None):
    """How good a search answer is: the asked words, a real song of the catalogue, the author's own upload, how many have listened."""
    ch, title = track.get("channel") or "", track.get("title") or ""
    v = 0.0
    if match:
        v += 6 + min(4, max(0, match["pts"] - SURE) / 3)
        if match.get("rank"):
            v += min(3, match["rank"] / 330000.0)
        if alike(re.sub(r"(?i)\s*-\s*topic$|vevo$|official", "", ch), match["artist"]) >= .9:
            v += 3
    if re.search(r"(?i)-\s*topic$|vevo$", ch):
        v += 2
    v += min(5, .55 * math.log10(1 + max(0, views or 0)))
    v -= 5 * len(versions(title) - versions(q))
    return v - .18 * place


TAGS = {"live": "Live", "slowed": "Slowed", "sped": "Sped up", "instr": "Instrumental", "acoustic": "Acoustic", "remix": "Remix", "cover": "Cover", "demo": "Demo", "edit": "Extended"}


def pretty(title, match):
    """The name of the song as the catalogue writes it, with what this upload does differently: "505", "Creep (Slowed)". "" = keep the own title."""
    name = re.sub(r"(?i)\s*[(\[]from\s[^)\]]*[)\]]", "", match.get("title") or "")
    name = re.sub(r"(?i)\s*[(\[][^)\]]*\b(?:broadcast|recordings?|rarities|re-?master(?:ed)?)\b[^)\]]*[)\]]", "", name).strip()
    name = re.sub(r"(?i)\s*[-–(\[]\s*(?:\d{4}\s+)?(?:digital\s+|\d{4}\s+)?remaster(?:ed)?(?:\s+\d{4})?(?:\s+version)?\s*[)\]]?\s*$", "", name).strip()
    if not name or bool(re.search("[а-яіїєґё]", name.lower())) != bool(re.search("[а-яіїєґё]", core(title).lower())):
        return ""   # (the catalogue has it in another alphabet: the title you know stays)
    extra = [TAGS[v] for v in ("live", "acoustic", "remix", "slowed", "sped", "edit", "instr", "demo", "cover") if v in versions(title) - versions(name)]
    return name + (" (" + ", ".join(extra) + ")" if extra else "")
