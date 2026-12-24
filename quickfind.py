"""Quick find: the songs, authors and albums this PC already knows, found while you type (a few milliseconds, no network in here).

Words are compared by their sound in Latin letters, so "океан ельзи", "okean elzy" and "Okean El'zy" are the same words. A word may be unfinished (the
last one), have a slip or two, or be typed with the wrong keyboard layout. The same rules (match, order) put the catalogue's answers in order."""
import re
import unicodedata
from bisect import bisect_left
from collections import Counter
from functools import lru_cache

import songid

_EN, _UA, _RU = "`qwertyuiop[]asdfghjkl;'zxcvbnm,.", "'йцукенгшщзхїфівапролджєячсмитьбю", "ёйцукенгшщзхъфывапролджэячсмитьбю"
_EN2, _UA2 = '~QWERTYUIOP{}ASDFGHJKL:"ZXCVBNM<>', "ʼЙЦУКЕНГШЩЗХЇФІВАПРОЛДЖЄЯЧСМИТЬБЮ"
_TO_UA, _TO_RU = str.maketrans(_EN + _EN2, _UA + _UA2.lower()), str.maketrans(_EN + _EN2, _RU + _RU)
_FROM = str.maketrans(_UA + _RU, _EN + _EN)
SMALL = {"the", "a", "an", "of", "in", "on", "to", "and", "or", "bi", "feat", "ft", "oficial", "audio", "video", "song", "songs", "lirics", "i", "v", "na", "s", "po", "o", "ta", "u", "z", "pesnia", "pisnia", "trek", "album", "x"}
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


@lru_cache(maxsize=30000)
def sound(w):
    """One word as it sounds: Latin letters: no difference between kh and h, y, i and j, ks and x, double letters ("vakhteram" = "vahteram", "Boombox" = "Бумбокс")."""
    s = songid.latin(w)
    if CJK.search(s):
        return s
    for a, b in (("kh", "h"), ("ks", "x"), ("ck", "k"), ("ph", "f"), ("oo", "u"), ("j", "i"), ("w", "v")):
        s = s.replace(a, b)
    return re.sub(r"([^\d])\1+", r"\1", s)


@lru_cache(maxsize=30000)
def words(s):
    """The words of a text by their sound. Japanese and the like has no spaces: every two neighbouring signs are a "word"."""
    s = re.sub(r"['’`ʼ´]", "", unicodedata.normalize("NFKC", s or "").replace("$", "s"))
    out = []
    for w in re.split(r"[\W_]+", s):
        for part in re.findall(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+|[^\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+", w):
            k = songid.key(part)
            if CJK.search(part):
                out += [k[i:i + 2] for i in range(len(k) - 1)] or [k]
            elif k:
                k = sound(part)
                if k:
                    out.append(k)
    return tuple(out)


def one(title, artist):
    """The same song gets the same key from every source and in every alphabet ("Обійми" = "Obiymy"); a remix or a live take is another one."""
    return "".join(words(songid.core(title))) + "|" + "".join(words(songid.bare(artist))) + "".join("+" + v for v in sorted(songid.versions(title)))


def layouts(q):
    """The same keys on the other keyboards: "ghbdsn" -> "привіт" (Ukrainian and Russian), "ишддшу" -> "billie"."""
    if re.search("[а-яіїєґё]", q.lower()):
        return [q.lower().translate(_FROM)]
    return list(dict.fromkeys([q.translate(_TO_UA), q.translate(_TO_RU)])) if re.search("[a-z]", q.lower()) else []


_CYR = [("shch", "щ"), ("zh", "ж"), ("kh", "х"), ("ch", "ч"), ("sh", "ш"), ("ts", "ц"), ("yu", "ю"), ("ya", "я"), ("ye", "є"), ("yi", "ї"), ("iu", "ю"), ("ia", "я"), ("yo", "ьо"), ("ck", "к"), ("x", "кс")]
_CYR1 = dict(zip("abcdefghijklmnopqrstuvwyz", "абкдефгхійклмнопкрстувви" + "з"))


def cyrillic(q):
    """Latin letters written for Ukrainian or Russian words, back in Cyrillic: "tartak ponad khmaramy" -> both ways of writing it."""
    s = q.lower()
    for a, b in _CYR:
        s = s.replace(a, b)
    ua = "".join(_CYR1.get(ch, ch) for ch in s)
    ru = "".join({"y": "ы", "i": "и", "h": "х"}.get(ch, _CYR1.get(ch, ch)) for ch in s.replace("є", "е").replace("ї", "ы").replace("ьо", "е"))
    return [ua, ru]


def _slip(a, b, most):
    """How many slips turn a into b (a wrong, missing, extra letter, two neighbours swapped); most + 1 when there are more."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    p2, p = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        c = [i]
        for j, y in enumerate(b, 1):
            v = min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (x != y))
            if p2 and i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                v = min(v, p2[j - 2] + 1)
            c.append(v)
        if min(c) > most:
            return most + 1
        p2, p = p, c
    return p[-1]


@lru_cache(maxsize=60000)
def near(a, b, last=False):
    """0..1: is the typed word a the word b? last: it may be unfinished."""
    if a == b:
        return 1.0
    if CJK.search(a) or a.isdigit() or b.isdigit():
        return .8 if last and b.startswith(a) and CJK.search(a) else .7 if last and b.startswith(a) else 0.0
    if b.startswith(a) and (last or len(a) >= 4):
        return (.8 if last else .7) + .2 * len(a) / len(b)
    n = len(a)
    if n < 4 or len(b) < 3:
        return 0.0
    most = 1 if n < 7 else 2
    d = _slip(a, b, most)
    if d <= most:
        return (.86 if d == 1 else .7) - (.1 if a[0] != b[0] else 0)
    if last and n >= 5 and len(b) > n and _slip(a, b[:n], 1) <= 1:
        return .66
    return 0.0


def _w(t):
    return .25 if t in SMALL else 1.0


def match(ask, title, artist, extra=()):
    """(how much of the typed words is there, how much of the title was typed, how much of the author was typed), each 0..1. The three are tuples of words()."""
    if not ask:
        return 0.0, 0.0, 0.0
    got, tw, aw = 0.0, [0.0] * len(title), [0.0] * len(artist)
    for i, a in enumerate(ask):
        last = i == len(ask) - 1
        best, where = 0.0, None
        for kind, side, used in ((0, title, tw), (1, artist, aw)):
            for j, b in enumerate(side):
                v = near(a, b, last)
                if v > 0 and used[j]:
                    v -= .3   # (this word is taken: "one one" needs two)
                if v > best:
                    best, where = v, (used, j)
        if best < .99:
            for b in extra:
                best = max(best, .5 * near(a, b, last))
        if where and best >= .4:
            where[0][where[1]] = max(where[0][where[1]], best)
        got += _w(a) * best
    part = lambda side, used: sum(_w(b) * u for b, u in zip(side, used)) / (sum(_w(b) for b in side) or 1)
    q, t, a = got / sum(_w(x) for x in ask), part(title, tw), part(artist, aw)
    if len(ask) <= 4 and q < .95:   # written together or apart: "aha", "the whitestripes", "ac dc"
        whole = "".join(ask)
        for one, two in ((artist, title), (title, artist)):
            if len(whole) > 2 and whole == "".join(one):
                return 1.0, (0.0 if one is artist else 1.0), (1.0 if one is artist else 0.0)
            if len(whole) > 5 and whole in ("".join(one + two),):
                return 1.0, 1.0, 1.0
    return q, t, a


UNWANTED = re.compile(r"\b(tribute|made famous|in the style of|originally performed|karaoke|lullaby|ringtone|workout|8-?bit|music box|string quartet|piano (version|cover)|orchestral version|cover version)\b|караоке|кавер|カラオケ|オルゴール|原曲歌手|歌っちゃ王", re.I)


def worth(q, ask, r, place=0):
    """How well a catalogue row answers the typed words: (points, part of the words that is there, title part, author part)."""
    full = r.get("full") or r["title"]
    name = songid.core(full)
    here, who = words(name), words(songid.bare(r["artist"]))
    c, t, a = match(ask, here, who, words(full + " " + (r.get("album") or "")))
    if c < .8 and place < 6 and CJK.search(q) and not CJK.search(full + r["artist"]):   # "紅蓮華 LiSA" is "Gurenge" there: the catalogue knows both names, its own order is trusted
        plain = tuple(w for w in ask if not CJK.search(w))
        c2, t, a = match(plain, here, who) if plain else (1.0 if place < 3 else 0.0, 0.0, 0.0)
        c = max(c, .86 * c2)
    pop = min(1.0, (r.get("rank") or 0) / 900000.0)
    v = 10 * c + 2.5 * t + 1.5 * a + 3.2 * pop - .05 * place
    v -= 3.0 * len(songid.versions(full) - songid.versions(q))
    if (UNWANTED.search(full + " " + r["artist"]) or songid.COMPILATION.search(full)) and not UNWANTED.search(q):
        v -= 6
    elif UNWANTED.search(r.get("album") or "") and not UNWANTED.search(q):
        v -= 3
    return v, c, t, a


def order(q, rows, n=12):
    """The catalogue's rows in the order they answer the words, every song once: [{row..., fit, part}]."""
    ask, out, seen = words(q), [], set()
    got = []
    for i, r in enumerate(rows):
        v, c, t, a = worth(q, ask, r, i)
        if c >= (.62 if len(ask) > 2 else .7):
            got.append((v, -i, {**r, "fit": round(c, 2), "tpart": round(t, 2), "apart": round(a, 2)}))
    his = [r for _, _, r in got if r["apart"] >= .95 and r["fit"] >= .95 and r["tpart"] < .5 and not (CJK.search(q) and r["artist"].isascii())]
    named = max((r.get("rank") or 0 for _, _, r in got if r["tpart"] >= .9 and r["apart"] < .5), default=0)
    if len(his) >= 3 and max(r.get("rank") or 0 for r in his) >= named:   # (the words are an author with known songs, not a little known song called like him)
        got = [(v + 3 if r["apart"] >= .95 else v, i, r) for v, i, r in got]
    got.sort(key=lambda x: (-x[0], -x[1]))
    name, others = "", 0
    for v, _, r in got:
        if v < got[0][0] - 5.5:   # (only a chance likeness next to the first ones)
            break
        k = (songid.key(songid.core(r["title"])), songid.key(songid.bare(r["artist"])))
        if out and k[0] == name and k not in seen and (r.get("rank") or 0) < .82 * (out[0].get("rank") or 0):   # (the known song, and at most two far less known ones of its name: mostly covers)
            others += 1
            if others > 2:
                continue
        name = name or k[0]
        if k not in seen:
            seen.add(k)
            out.append(r)
    if out and out[0]["tpart"] >= .9 and out[0]["apart"] >= .9:   # (song and author were both typed: that song, and what is nearly it)
        n = 3
    return out[:n]


class Index:
    """Everything known here. add() rows, then seal(); find() is safe from several threads."""

    def __init__(self):
        self.items, self.at = [], {}
        self.post, self.vocab, self.grams = {}, [], {}

    def add(self, kind, title, artist="", **more):
        """kind: song, artist, album. The same thing twice: what the second one knows better is added to the first."""
        core = songid.core(title) if kind == "song" else title
        k = (kind, "".join(words(core)), "".join(words(songid.bare(artist))), *(sorted(songid.versions(more.get("full") or title)) if kind == "song" else ()))
        if not k[1]:
            return
        i = self.at.get(k)
        if i is None:
            self.at[k] = len(self.items)
            self.items.append({"kind": kind, "title": title, "artist": artist, "w": 0.0, "rank": 0, **more})
            return
        old = self.items[i]
        for f, v in more.items():
            if f in ("w", "rank", "n"):
                old[f] = max(old.get(f) or 0, v)
            elif v and not old.get(f):
                old[f] = v

    def seal(self):
        post = {}
        for i, x in enumerate(self.items):
            t = words(songid.core(x["title"]) if x["kind"] == "song" else x["title"])
            a = words(songid.bare(x["artist"]))
            x["_t"], x["_a"] = t, a
            for w in {*t, *a, "".join(t), "".join(a), "".join(a + t), "".join(t + a)}:
                if w:
                    post.setdefault(w, []).append(i)
        self.post, self.vocab = post, sorted(post)
        for w in self.vocab:
            if len(w) <= 24:
                for g in songid._grams(w):
                    self.grams.setdefault(g, []).append(w)
        self.at = {}
        return self

    def _like(self, a, last):
        """The known words a typed word may be, best first: {word: 0..1}."""
        out = {a: 1.0} if a in self.post else {}
        if last or len(a) >= 4:
            i, n = bisect_left(self.vocab, a), 0
            while i < len(self.vocab) and self.vocab[i].startswith(a) and n < 400:
                out.setdefault(self.vocab[i], near(a, self.vocab[i], last))
                i, n = i + 1, n + 1
        if len(a) >= 4 and a not in self.post and not a.isdigit() and not CJK.search(a):
            c = Counter()
            for g in songid._grams(a):
                c.update(self.grams.get(g, ()))
            need = max(2, len(a) // 2 - 1)
            for w, n in c.most_common(60):
                if n < need:
                    break
                v = near(a, w, last)
                if v and w not in out:
                    out[w] = v
        return out

    def _seek(self, q, ask, minus):
        score = {}
        for i, a in enumerate(ask):
            here = {}
            for w, v in self._like(a, i == len(ask) - 1).items():
                for x in self.post[w]:
                    if v > here.get(x, 0):
                        here[x] = v
            for x, v in here.items():
                score[x] = score.get(x, 0) + v * _w(a)
        if len(ask) > 1:
            for x in self.post.get("".join(ask), ()):
                score[x] = 99
        full, out = sum(_w(x) for x in ask), []
        for i in sorted(score, key=lambda i: -(score[i] + .3 * self.items[i]["w"] + self.items[i]["rank"] / 2e6))[:220]:
            x = self.items[i]
            if score[i] < .6 * full:
                continue
            c, t, a = match(ask, x["_t"], x["_a"])
            if c < (.72 if len(ask) > 2 else .78):
                continue
            pop = max(min(1.0, x["rank"] / 900000.0), .45 if x.get("seed") else 0)
            v = 10 * c + 2.5 * t + 1.5 * a + 2.6 * pop + 1.2 * min(1.0, x["w"]) - minus
            if any(side and side[0].startswith(ask[0]) for side in (x["_t"], x["_a"])):   # ("blin": Blinding Lights before Hotline Bling)
                v += .5
            if x["kind"] == "song":
                v -= 3 * len(songid.versions(x.get("full") or x["title"]) - songid.versions(q))
                if songid.COMPILATION.search(x["title"]):
                    v -= 3
            out.append((v, c, t, a, x))
        return out

    def find(self, q, n=8):
        """{songs, artists, albums, sure, said}: best first. sure: the words are really there (not a chance likeness); said: the words that were meant."""
        reads = [(q, 0.0)] + [(x, 1.0) for x in layouts(q)]
        got, used = [], q
        for text, minus in reads:
            ask = words(text)
            if not ask or len("".join(ask)) < (1 if CJK.search(text) else 2):
                continue
            r = self._seek(q if not minus else text, ask, minus)
            if r and (not got or max(x[0] for x in r) > max(x[0] for x in got)):
                got, used = r, text
        got.sort(key=lambda x: -x[0])
        songs = [x for x in got if x[4]["kind"] == "song"]
        artists = [x for x in got if x[4]["kind"] == "artist" and x[2] >= .55]
        albums = [x for x in got if x[4]["kind"] == "album" and x[2] >= .5]
        ask = words(used)
        big = [w for w in ask if w not in SMALL]
        solid = lambda x: x[1] >= .84 and (x[2] >= .55 or x[3] >= .9 or len(big) >= 2 and x[2] >= .3) and len("".join(ask)) >= 3
        top = max((x[1] for x in got), default=0)
        full = lambda x: solid(x) and x[1] > top - .02   # ("zombie" is Zombie, not Zombies)
        clean = lambda x: {k: v for k, v in x[4].items() if k[0] != "_"}
        return {"songs": [{**clean(x), "sure": full(x), "fit": round(x[1], 2), "tpart": round(x[2], 2), "apart": round(x[3], 2)} for x in songs[:n]], "artists": [clean(x) for x in artists[:3]],
                "albums": [clean(x) for x in albums[:4]], "sure": bool(got) and solid(got[0]), "said": used}
