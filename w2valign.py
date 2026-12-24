"""Word-by-word lyric timing with a speech model (made by Renderr).

wav2vec2 (CTC, letters), exported to ONNX and made smaller (int8), listens to the separated voice of a line and is forced to
spell exactly the line's words in order (CTC Viterbi). Where each word's first letter is heard = when the word is sung.
Only numpy + onnxruntime: it runs inside the voice separation worker (sepworker.py), not in the app.
Measured on 65 songs (word times known): 75% of words within 0.3 s, median error 0.09 s (the old voice method: 38%).
"""
import json
import os
import re

import time
import numpy as np

SR = 16000
FRAME = 0.02   # the model gives one letter guess every 20 ms


_rom = []


def romanizer():
    """Writes any script in Latin letters; made once (reading its tables takes a while)."""
    if not _rom:
        try:
            import uroman
            _rom.append(uroman.Uroman())
        except Exception:  # noqa: BLE001
            _rom.append(None)
    return _rom[0]


class Aligner:
    def __init__(self, folder, name="w2v"):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.log_severity_level = 3
        so.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
        prov = [p for p in ("DmlExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]   # (graphics card: ~40x faster)
        try:
            self.sess = ort.InferenceSession(os.path.join(folder, name + "_align.onnx"), so, providers=prov)
        except Exception:  # noqa: BLE001
            self.sess = ort.InferenceSession(os.path.join(folder, name + "_align.onnx"), so, providers=["CPUExecutionProvider"])
        v = json.load(open(os.path.join(folder, name + "_vocab.json"), encoding="utf-8"))
        self.vocab, self.blank, self.sep = v["vocab"], int(v["blank"]), int(v["sep"])
        self.lower, self.roman = v.get("case") == "lower", bool(v.get("roman"))   # (MMS: 1100 languages, lower-case letters, any script written in Latin letters first)
        self.kept = {}

    def words_of(self, text):
        """The line's words as the model can spell them (A-Z and '), or None when a word has nothing it can spell."""
        out = []
        for w in text.split():
            if self.roman and re.search(r"[^\x00-\x7f]", w) and romanizer() is not None:   # (its tables are read only when a word needs them)
                try:
                    w = romanizer().romanize_string(w)
                except Exception:  # noqa: BLE001
                    pass
            c = re.sub(r"[^a-z']", "", w.lower()) if self.lower else re.sub(r"[^A-Z']", "", w.upper())
            if not c:
                return None
            out.append(c)
        return out

    def logp(self, seg):
        y = self.sess.run(None, {"audio": seg[None, :].astype(np.float32)})[0][0]   # (T, letters)
        time.sleep(0.01)   # (lets the graphics card draw the app between pieces)
        return y

    STEP = 4   # seconds: a piece is made longer to the next multiple of this (with the sound that follows)

    def piece(self, wav, key, a, n):
        """The letters heard in n samples from a, one row per 20 ms. Only a few lengths exist, so the graphics card does not prepare itself anew for every
        line (that was most of the time), and a piece asked for again (another way of placing the words) is remembered.
        One long piece for the whole song is faster still, but the model hears it worse (measured: 91 % instead of 94 %)."""
        full = -(-n // (self.STEP * SR)) * self.STEP * SR
        k = (key, a, full)
        lp = self.kept.get(k)
        if lp is None:
            x = wav[a:a + full]
            if len(x) < full:
                x = np.concatenate([x, np.zeros(full - len(x), np.float32)])
            lp = self.kept[k] = self.logp(x)
            while len(self.kept) > 600:
                self.kept.pop(next(iter(self.kept)))
        return lp[:max(1, round(n / full * lp.shape[0]))], full / SR / lp.shape[0]

    def force(self, lp, words):
        """CTC Viterbi: the frame where each word's first letter starts (None when it does not fit)."""
        toks, first, lastt = [], [], []
        for i, w in enumerate(words):
            if i and self.sep >= 0:
                toks.append(self.sep)
            first.append(len(toks))
            toks += [self.vocab[c] for c in w if c in self.vocab]
            lastt.append(len(toks) - 1)
        T, L = lp.shape[0], len(toks)
        if L == 0 or L > T:
            return None
        ext = [self.blank]
        for t in toks:
            ext += [t, self.blank]
        S = len(ext)
        ext = np.array(ext)
        NEG = -1e9
        dp = np.full(S, NEG, np.float32)
        dp[0], dp[1] = lp[0, ext[0]], lp[0, ext[1]]
        back = np.zeros((T, S), np.int8)   # 0 stay, 1 from s-1, 2 from s-2
        skip = np.zeros(S, bool)
        skip[2:] = (ext[2:] != self.blank) & (ext[2:] != ext[:-2])
        for t in range(1, T):
            a = dp
            b = np.concatenate(([NEG], dp[:-1]))
            c = np.where(skip, np.concatenate(([NEG, NEG], dp[:-2])), NEG)
            stack = np.stack([a, b, c])
            k = np.argmax(stack, axis=0)
            dp = stack[k, np.arange(S)] + lp[t, ext]
            back[t] = k
        s = S - 1 if dp[S - 1] >= dp[S - 2] else S - 2
        if dp[s] < NEG / 2:
            return None
        start, endf = [None] * S, [None] * S
        best = lp.max(axis=1)
        gap = np.zeros(S, np.float64)   # how much worse than the model's own best guess the forced letters are, summed per state
        cnt = np.zeros(S, np.int32)
        for t in range(T - 1, -1, -1):
            start[s] = t   # (walking back: the last write is the earliest frame in that state)
            if endf[s] is None:
                endf[s] = t   # (and the first write the latest)
            if s % 2 == 1:
                gap[s] += float(lp[t, ext[s]] - best[t])
                cnt[s] += 1
            s -= int(back[t, s])
            if s < 0:
                break
        frames = []
        for k, f in enumerate(first):
            st, en = start[2 * f + 1], endf[2 * lastt[k] + 1]
            if st is None:
                return None
            # A word's first letter can be "heard" too early, in the tail of the word before (a line's first word sticks to the end
            # of the line before and then waits): when a word stretches far longer than its letters need, it begins near its end.
            need = 4 + 4 * len(words[k])   # frames of 20 ms: ~0.08 s a letter + a little
            if en is not None and en - st > max(45, 2 * need):
                st = max(st, en - need)
            frames.append(st)
        # how sure the model is of each word: 0 = it hears exactly these letters there, very negative = they were forced in
        conf = []
        for k, f in enumerate(first):
            a, b = 2 * f + 1, 2 * lastt[k] + 1
            n = int(cnt[a:b + 1:2].sum())
            conf.append(round(float(gap[a:b + 1:2].sum()) / max(1, n), 2))
        self.last_conf = conf
        return frames

    def align(self, wav, lines):
        """wav: mono float32 16 kHz voice. lines: [[from s, to s, "words"]]. Returns, per line, the start time of every word or None."""
        out, key = [], (len(wav), hash(wav[::97].tobytes()))
        for a, b, text in lines:
            words = self.words_of(text)
            seg = wav[int(max(0, a) * SR):int(b * SR)]
            if not words or len(seg) < SR // 2:
                out.append(None)
                continue
            lp, scale = self.piece(wav, key, int(max(0, a) * SR), len(seg))
            fr = self.force(lp, words)
            out.append(None if fr is None else {"t": [round(max(0, a) + f * scale, 3) for f in fr], "c": self.last_conf})
        return out


# ---------- the whole song at once ----------
ABC = "abcdefghijklmnopqrstuvwxyz'"
STAR = 28   # a sound the text does not have (ad-libs, other voices, a number nobody can spell): fits everything, a little worse than the right letter
_ONES = {"en": "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
         "ru": "nol odin dva tri chetyre pyat shest sem vosem devyat desyat odinnadtsat dvenadtsat trinadtsat chetyrnadtsat pyatnadtsat shestnadtsat semnadtsat vosemnadtsat devyatnadtsat".split(),
         "uk": "nul odyn dva try chotyry pyat shist sim visim devyat desyat odynadtsyat dvanadtsyat trynadtsyat chotyrnadtsyat pyatnadtsyat shistnadtsyat simnadtsyat visimnadtsyat devyatnadtsyat".split()}
_TENS = {"en": "twenty thirty forty fifty sixty seventy eighty ninety".split(), "ru": "dvadtsat tridtsat sorok pyatdesyat shestdesyat semdesyat vosemdesyat devyanosto".split(),
         "uk": "dvadtsyat trydtsyat sorok pyatdesyat shistdesyat simdesyat visimdesyat devyanosto".split()}
_HUND = {"ru": "sto dvesti trista chetyresta pyatsot shestsot semsot vosemsot devyatsot".split(), "uk": "sto dvisti trysta chotyrysta pyatsot shistsot simsot visimsot devyatsot".split()}


def spell_number(digits, lang):
    """How a number is sung, in Latin letters; "*" = any sound (a language or a number not in the tables)."""
    if lang not in _ONES or len(digits) > 4 or (digits[0] == "0" and len(digits) > 1):
        return "*"
    n, one, ten = int(digits), _ONES[lang], _TENS[lang]
    two = lambda k: one[k] if k < 20 else ten[k // 10 - 2] + (one[k % 10] if k % 10 else "")
    if n < 100:
        return two(n)
    if lang == "en":
        if n < 1000:   # (505 = five oh five, 911 = nine eleven)
            return one[n // 100] + ("hundred" if n % 100 == 0 else "oh" + one[n % 100] if n % 100 < 10 else two(n % 100))
        return "*" if n % 1000 == 0 or n % 100 < 10 else two(n // 100) + two(n % 100)
    return "*" if n > 999 else _HUND[lang][n // 100 - 1] + (two(n % 100) if n % 100 else "")


def text_lang(text):
    return "uk" if re.search("[\u0456\u0457\u0454\u0491]", text, re.I) else "ru" if re.search("[\u0430-\u044f\u0451]", text, re.I) else "en" if len(re.findall(r"\b(the|you|and|i|to|it|me|my|is|that|on|your|we|for|all|just|like|with|what)\b", text, re.I)) >= .1 * max(1, len(text.split())) else ""


def letters_of(word, lang=""):
    word = re.sub(r"(?<=\d)[.,](?=\d)", "", word)
    word = re.sub(r"\d+", lambda m: spell_number(m[0], lang) if m[0].isascii() else "*", word)
    if re.search(r"[^\x00-\x7f]", word) and romanizer():
        try:
            word = romanizer().romanize_string(word)
        except Exception:  # noqa: BLE001
            pass
    return re.sub(r"\*+", "*", re.sub(r"[^a-z'*]", "", word.lower())) or "*"


def heard_letters(al, wav, win=16, ctx=2, kept={}):
    """The chances of the 27 letters (column 0: none of them) every 20 ms of the whole song. Listened to in overlapping pieces of one length:
    each part is heard with 2 s of sound around it. The last song is remembered."""
    key = (id(al), len(wav), hash(wav[::97].tobytes()))
    if key in kept:
        return kept[key]
    step, n = win - 2 * ctx, len(wav)
    y = np.concatenate([np.zeros(ctx * SR, np.float32), wav, np.zeros((win + ctx) * SR, np.float32)])
    cols = [al.vocab[c if al.lower else c.upper()] for c in ABC]
    rows = []
    for a in range(0, n, step * SR):
        bit = (id(al), hash(y[a:a + win * SR].tobytes()))   # (the first minute is asked for alone first: its pieces are not heard twice)
        lp = kept.get(bit)
        if lp is None:
            lp = al.logp(y[a:a + win * SR])
            time.sleep(.012)   # (the graphics card draws the app in between: the window does not stutter)
            if n < 70 * SR:
                kept[bit] = lp
        t = np.minimum(len(lp) - 1, np.round((ctx + np.arange(step * 50) * FRAME) * len(lp) / win).astype(int))
        p = np.exp(np.minimum(0, lp[t][:, cols]))
        rows.append(np.concatenate([np.maximum(1e-9, 1 - p.sum(1, keepdims=True)), np.maximum(p, 1e-9)], 1))
    while len(kept) > 14:
        kept.pop(next(iter(kept)))
    kept[key] = np.concatenate(rows)[:max(1, n // 320)].astype(np.float32)
    return kept[key]


def song_path(lp, lines, at, end=None, near=6.0, pull=3.0, free=.3, most=12.0, late=2.0, wait=.02):
    """One Viterbi through the whole song: all the lines in their order, between them any other sound. lines: [[letters of a word]]; at: where the
    lyrics expect each line (s); a line may start `near` seconds from there and pays `pull` a second for it (after `free`, at most `most`);
    a word after the line's `end` pays `late` a second. -> per line (first frames, last frames, scores of the words), or None."""
    T, cols, line_of, F, E = len(lp), [STAR], [0], [], []
    for l, ws in enumerate(lines):
        if l:
            cols.append(STAR); line_of.append(l)
        f, e = [], []
        for w in ws:
            cols.append(0); line_of.append(l)
            f.append(len(cols))
            for c in w:
                cols += [STAR if c == "*" else ABC.index(c) + 1, 0]
                line_of += [l, l]
            cols.pop(); line_of.pop()
            e.append(len(cols) - 1)
        cols.append(0); line_of.append(l)
        F.append(f); E.append(e)
    cols.append(STAR); line_of.append(len(lines) - 1)
    X, own = np.array(cols), np.array(line_of)
    S, best = len(X), lp.max(1)
    em = np.concatenate([lp, (best - 1.0)[:, None]], 1)
    skip = np.zeros(S, bool)
    skip[2:] = ((X[1:-1] == 0) & (X[2:] != X[:-2])) | ((X[1:-1] == STAR) & (X[2:] == 0) & (X[:-2] == 0))   # (a blank between two letters, or the other sound between two lines, may be left out)
    n = np.arange(len(lines))
    a, b = np.searchsorted(own, n, "left"), np.searchsorted(own, n, "right")
    lt = np.asarray(at, float) * 50
    lo = np.maximum.accumulate(np.concatenate([lt[1:], [T]]) + near * 50)
    hi = np.maximum.accumulate(lt - near * 50)
    wf, wl = np.array([x for f in F for x in f]), np.array([l for l, f in enumerate(F) for _ in f])
    w1 = np.array([j == 0 for f in F for j in range(len(f))])
    le = np.full(len(lines), 1e9) if end is None else np.asarray(end, float) * 50
    bias = np.zeros(S, np.float32)
    bias[wf[~w1] - 1] = -wait   # (waiting inside a line costs a little: one second = 50 times this)
    pulls = np.where(np.asarray(at, float) < .3, .2, 1.0)   # (a line at 0:00 was not timed by anybody: it goes where it is heard)
    NEG = -1e9
    dp, back = np.full(S + 2, NEG, np.float32), np.zeros((T, S), np.int8)
    dp[2:5] = em[0, X[:3]]
    for t in range(1, T):
        l0 = min(int(np.searchsorted(lo, t)), len(lines) - 1)
        l1 = max(int(np.searchsorted(hi, t, "right")), l0 + 1)
        i0, i1 = a[l0], min(S, b[l1 - 1] + 1)
        stay, one, two = dp[i0 + 2:i1 + 2], dp[i0 + 1:i1 + 1], np.where(skip[i0:i1], dp[i0:i1], NEG)
        k, v = np.zeros(i1 - i0, np.int8), stay.copy()
        m = one > v; v[m] = one[m]; k[m] = 1
        m = two > v; v[m] = two[m]; k[m] = 2
        q0, q1 = np.searchsorted(wf, i0), np.searchsorted(wf, i1)
        if q1 > q0:   # beginning a word: the price of the place is paid here
            s, l = wf[q0:q1] - i0, wl[q0:q1]
            cost = np.where(w1[q0:q1], np.minimum(most, pull * pulls[l] * np.maximum(0, np.abs(t - lt[l]) / 50 - free)), 0) + np.minimum(12, late * np.maximum(0, (t - le[l]) / 50 - .3))
            go = np.maximum(one[s], two[s]) - cost
            here = stay[s] >= go
            v[s] = np.where(here, stay[s], go)
            k[s] = np.where(here, 0, np.where(one[s] >= two[s], 1, 2))
        dp = np.full(S + 2, NEG, np.float32)
        dp[i0 + 2:i1 + 2] = v + em[t, X[i0:i1]] + bias[i0:i1]
        back[t, i0:i1] = k
    s = S - 1 - int(np.argmax(dp[2:][::-1][:3]))
    if dp[s + 2] < NEG / 2:
        return None
    path = np.empty(T, int)
    for t in range(T - 1, -1, -1):
        path[t] = s
        s = max(0, s - int(back[t, s]))
    st, en = np.searchsorted(path, np.arange(S), "left"), np.searchsorted(path, np.arange(S), "right")
    run = np.concatenate([[0], np.cumsum(em[np.arange(T), X[path]] - best)])
    return [([int(st[x]) for x in f], [int(en[x]) for x in e], [float((run[en[y]] - run[st[x]]) / max(1, en[y] - st[x])) for x, y in zip(f, e)]) for f, e in zip(F, E)]


def quiet_of(wav):
    """Where the voice rests, one answer every 20 ms."""
    x = wav[:len(wav) // 320 * 320].reshape(-1, 320)
    db = 10 * np.log10(np.mean(x * x, axis=1) + 1e-9)
    return db < np.percentile(db, 95) - 30


def spread_words(ws, a, b, quiet, T):
    """The words of a line nobody can make out (screamed, distorted, cut to pieces): laid over the moments between a and b (s) in which there is a voice,
    long words longer. On songs timed by hand this is nearer than the guess of the models where they hear nothing."""
    size = [(len(w) if w != "*" else 3) + 1.5 for w in ws]
    b = min(b, a + max(1.2, .1 * sum(size) + .8))
    fr = np.arange(int(a * 50), max(int(a * 50) + 5, int(b * 50)))
    fr = fr[fr < T]
    v = fr[~quiet[np.minimum(fr, len(quiet) - 1)]] if quiet is not None and len(fr) else fr
    v = v if len(v) > 5 else fr
    at = [float(v[min(len(v) - 1, int(q * len(v)))]) * FRAME if len(v) else a for q in np.cumsum([0] + size)[:-1] / sum(size)]
    for j in range(1, len(at)):
        at[j] = max(at[j], at[j - 1] + .05)
    return at + [max(at[-1] + .15, float(v[-1]) * FRAME if len(v) else b)]


def song_align(lp, texts, at, quiet=None):
    """texts: one line of the lyrics each (its words apart by spaces), at: the line times of the library.
    First the text may move freely (another cut of the song, a longer intro: up to 45 s); what the lines around agree on is then the place each
    line is looked for at. Is it the text of this song? `near` = the share of lines that agree with their neighbours about the place, `over` =
    how much better the words score than the same words mixed up. -> {"lines": [{"t", "c", "e"}], "near", "over", "mean"}; no lines: the text does not fit in."""
    lang = text_lang(" ".join(texts))
    W = [[letters_of(w, lang) for w in x.split()] for x in texts]
    at = np.asarray(at, float)
    r = song_path(lp, W, at, near=45.0, pull=.6, free=1.0, most=6.0)
    if r is None:
        return {"lines": [], "near": 0.0, "over": 0.0, "mean": -9.0}
    d = np.array([x[0][0] * FRAME for x in r]) - at
    said, all_ = np.array([float(np.mean(x[2])) for x in r]), float(np.median(d))

    def moved(j):   # what the well heard lines around agree on; when they do not agree, what most of the song says (a few lost lines used to pull their neighbours away with them)
        i = np.arange(max(0, j - 6), min(len(d), j + 7))
        i = i[said[i] > -1.1] if np.sum(said[i] > -1.1) >= 4 else i
        m = float(np.median(d[i]))
        return m if abs(m - all_) < 1 or np.mean(np.abs(d[i] - m) < .5) >= .5 else all_
    place = at + np.array([moved(j) for j in range(len(d))])
    near = float(np.mean(np.abs(at + d - place) < .5))
    # An ending that repeats one chorus fits just as well one chorus earlier: the last lines then piled up there, 20 s too soon (the lines have an order,
    # not a place). When most of the song agrees about one shift, those lines are also tried where that shift puts them, and stay there unless they are heard much worse.
    mid = float(np.median(d))
    astray = np.abs(place - at - mid) > 3
    if astray.any() and np.mean(np.abs(d - mid) < 1.0) >= .5:
        n = int(np.sum(at + mid < len(lp) * FRAME - 1.5))
        if len(at) * .5 < n < len(at):   # (the text is of a longer cut: this recording ends before its last lines, which only pushed the others out of their places)
            r = song_align(lp, texts[:n], at[:n], quiet)
            for t, x in zip(at[n:] + mid, texts[n:]):
                k = len(x.split())
                r["lines"].append({"t": [round(float(t) + .3 * j, 3) for j in range(k)], "c": [-9.0] * k, "e": [round(float(t) + .3 * j + .25, 2) for j in range(k)]})
            return r
        r2 = song_path(lp, W, at + mid)
        if r2 is not None:
            fit = lambda r: float(np.mean([c for x, far in zip(r, astray) if far for c in x[2]]))
            if fit(r2) >= fit(r) - .35:
                place = at + mid
    long = np.array([sum(len(w) * .11 + .12 for w in ws) for ws in W])
    r = song_path(lp, W, place, np.minimum(np.concatenate([place[1:], [1e9]]), np.where(at < .3, 1e9, place + 1.4 * long + 1))) or r
    flat = [w for ws in W for w in ws]
    mixed = iter([flat[k] for k in np.random.default_rng(1).permutation(len(flat))])
    no = song_path(lp, [[next(mixed) for _ in ws] for ws in W], place)
    q = lambda r: float(np.mean([c for x in r for c in x[2]]))
    over = q(r) - q(no) if no else 1.0
    sure = near + over >= .68 or over >= .25   # (39 texts of other songs: near + over .61 at most, over .15 at most. The second one: right words with careless line times, e.g. YouTube's captions)
    if not sure:   # the models are lost in this sound (breakcore, gabber, screams): the lines stay where the library has them and only look around there, so nothing jumps
        place = at.copy()
        r = song_path(lp, W, place, near=1.0, pull=6.0, free=.4, most=30.0) or r
    out = []
    for ws, (f, e, c) in zip(W, r):
        ts = []
        for j, w in enumerate(ws):
            if quiet is not None and e[j] - f[j] > 45 and j + 1 < len(ws):   # (a rest of half a second inside a word: its first letter was found in some noise before, the word begins after the rest. Not the last word: there the end is found in an echo. A long word without a rest is a held note)
                run = 0
                for k in range(f[j], min(e[j], len(quiet))):
                    run = run + 1 if quiet[k] else 0
                    if run >= 25:
                        f[j] = k + 1
            t = f[j] * FRAME + (-.04 if w[0] in "aeiou" else .045 if w[0] in "szfhxc" else .025)   # (the models name a vowel later than a consonant, a hiss earlier: fitted to 8 songs whose words the owner timed by hand; before, every one of them came .06 s or more too early)
            if w[0] == "*":   # (nothing to spell: right after the word before, not somewhere in the rest)
                t = e[j - 1] * FRAME + .02 if j else min(t, f[j + 1] * FRAME - .3) if len(ws) > 1 else t
            ts.append(max(0.0, t if not ts else max(t, ts[-1] + .04)))
        out.append({"t": [round(float(t), 3) for t in ts], "c": [round(x, 2) for x in c], "e": [round(x * FRAME, 2) for x in e]})
    for j, (ws, l) in enumerate(zip(W, out)):   # a line that ran away from its neighbours without being heard well, or that was not heard at all, goes back to its place
        c = float(np.mean(l["c"]))
        if c < -2.2 or c < (-1.0 if sure else -.7) and abs(l["t"][0] - place[j]) > (1.5 if sure else .8):
            nx = min([x["t"][0] for x in out[j + 1:j + 2]] + [place[j + 1] if j + 1 < len(place) else len(lp) * FRAME])
            a = max(0.0, float(place[j]), out[j - 1]["t"][0] + .3 if j else 0.0)
            if a < len(lp) * FRAME - .3:
                ts = spread_words(ws, a, nx if nx > a + .5 else a + 3, quiet, len(lp))
                out[j] = {"t": [round(t, 3) for t in ts[:-1]], "c": l["c"], "e": [round(t, 2) for t in ts[1:]], "g": 1}
    return {"lines": out, "near": round(near, 2), "over": round(over, 2), "mean": round(q(r), 2), "sure": bool(sure)}
