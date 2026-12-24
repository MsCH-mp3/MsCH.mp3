"""Tempo, beats, downbeat and key of a song, for the Mashup add-on (needs numpy).

The method is the classic one (Ellis 2007, "Beat Tracking by Dynamic Programming"; librosa's beat tracker):
  1. an onset strength curve: how much the (log) spectrum grows from one frame to the next (spectral flux), the low band counted twice (kicks);
  2. a first tempo from its autocorrelation, weighted towards usual tempos (which also settles most half / double mistakes);
  3. a precise tempo and the beat phase: the beat-rate Fourier component of the onset curve, searched around the first guess in 0.01 BPM steps;
  4. the downbeat: of the four beats of a bar, the one that carries the most low-band attack;
  5. the key: a chromagram correlated with the Krumhansl-Schmuckler key profiles.
"""
import numpy as np

SR = 22050
HOP = 256
NFFT = 1024
FPS = SR / HOP

KS_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KS_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _frames(x, n, hop):
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    count = 1 + (len(x) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(count)[:, None]
    return x[idx]


def _spectrum(x, n, hop):
    return np.abs(np.fft.rfft(_frames(x, n, hop) * np.hanning(n), axis=1))


def onset_curves(x):
    """(onset strength, low-band onset strength), one value per frame (FPS per second)."""
    mag = _spectrum(x, NFFT, HOP)
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    # 40 bands spaced like pitch (log), so that a loud bass does not hide the snare and the hats
    edges = np.geomspace(40, SR / 2 - 1, 41)
    bands = np.stack([mag[:, (freqs >= lo) & (freqs < max(hi, lo + SR / NFFT))].sum(axis=1) for lo, hi in zip(edges[:-1], edges[1:])], axis=1)
    logb = np.log1p(bands * 10.0)
    flux = np.maximum(0.0, np.diff(logb, axis=0, prepend=logb[:1]))
    full = flux.mean(axis=1)
    low = flux[:, edges[1:] <= 180].mean(axis=1)

    def clean(o):
        win = int(FPS)   # remove the slow level changes
        local = np.convolve(o, np.ones(win) / win, mode="same")
        o = np.maximum(0.0, o - local)
        s = o.std()
        return o / s if s > 0 else o
    return clean(full + low), clean(low)


def first_tempo(odf):
    n = len(odf)
    size = 1 << int(np.ceil(np.log2(2 * n)))
    spec = np.fft.rfft(odf - odf.mean(), size)
    ac = np.fft.irfft(spec * np.conj(spec))[:n]
    ac /= (n - np.arange(n)).clip(1)
    lags = np.arange(int(FPS * 60 / 210), int(FPS * 60 / 55) + 1)

    def at(l):
        return np.interp(l, np.arange(n), ac)
    score = at(lags) + 0.5 * at(2 * lags) + 0.25 * at(3 * lags) + 0.25 * at(4 * lags)
    bpm = 60 * FPS / lags
    prior = np.exp(-0.5 * (np.log2(bpm / 120.0) / 0.85) ** 2)
    score = score * prior
    best = int(np.argmax(score))
    return float(bpm[best])


def refine(odf, low, guess):
    """(precise BPM, time in seconds of the first beat)."""
    t = np.arange(len(odf)) / FPS
    grid = np.arange(guess * 0.96, guess * 1.04, 0.01)
    total = np.zeros(len(grid))
    for harm, weight in ((1, 1.0), (2, 0.5), (4, 0.25)):
        f = grid / 60.0 * harm
        total += weight * np.abs(np.exp(-2j * np.pi * np.outer(f, t)) @ odf)
    bpm = float(grid[int(np.argmax(total))])
    period = 60.0 / bpm
    # the phase: the comb of beats that collects the most onset strength
    phases = np.linspace(0, period, 100, endpoint=False)
    k = np.arange(int(t[-1] / period) + 1)
    times = phases[:, None] + k[None, :] * period
    comb = np.interp(times, t, odf + low, right=0.0).sum(axis=1)
    return bpm, float(phases[int(np.argmax(comb))])


def downbeat(low, bpm, phase):
    """Of the four beats of a bar, the one with the strongest low-band attack (the usual place of the kick that starts the bar)."""
    t = np.arange(len(low)) / FPS
    period = 60.0 / bpm
    sums = []
    for start in range(4):
        times = np.arange(phase + start * period, t[-1], 4 * period)
        sums.append(float(np.interp(times, t, low).mean()) if len(times) else 0.0)
    return phase + int(np.argmax(sums)) * period


def key_of(x):
    """(root with C = 0, "major" or "minor", how clearly)."""
    n = 8192
    mag = _spectrum(x, n, n // 2)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    use = (freqs >= 55) & (freqs <= 2000)
    f = freqs[use]
    m = np.log1p(mag[:, use] * 5.0)
    # only the peaks of each frame count (the notes), not the noise between them
    med = np.median(m, axis=1, keepdims=True)
    m = np.maximum(0.0, m - med * 1.5)
    midi = 69 + 12 * np.log2(f / 440.0)
    off = np.abs(midi - np.round(midi))
    weight = np.clip(1 - off * 2, 0, 1)   # bins close to a real note count more
    pcs = np.round(midi).astype(int) % 12
    chroma = np.zeros(12)
    col = (m * weight[None, :]).sum(axis=0)
    for pc in range(12):
        chroma[pc] = col[pcs == pc].sum()
    if chroma.sum() <= 0:
        return 0, "major", 0.0
    scores = []
    for mode, prof in (("major", KS_MAJOR), ("minor", KS_MINOR)):
        for root in range(12):
            scores.append((float(np.corrcoef(np.roll(prof, root), chroma)[0, 1]), root, mode))
    scores.sort(reverse=True)
    return scores[0][1], scores[0][2], round(scores[0][0] - scores[1][0], 3)


def rhythm_weight(x, low, bpm, t0):
    """(share of the power under 150 Hz, how much stronger the low attacks are on the beats than elsewhere): how heavy the beat of a song is."""
    power = (_spectrum(x, NFFT, NFFT) ** 2).sum(axis=0)
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    share = float(power[(freqs >= 30) & (freqs <= 150)].sum() / (power.sum() + 1e-12))
    t = np.arange(len(low)) / FPS
    beats = np.arange(t0 % (60.0 / bpm), t[-1], 60.0 / bpm)
    near = np.max([np.interp(beats + d, t, low) for d in (-0.02, 0.0, 0.02)], axis=0)
    punch = float(near.mean() / (low.mean() + 1e-9)) if len(beats) else 0.0
    return round(share, 3), round(punch, 2)


def phrase_start(x, bpm, t0):
    """Of the four bars of a phrase, the one where new parts usually begin: where the sound changes most from the bar before."""
    mag = _spectrum(x, NFFT, NFFT)
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    edges = np.geomspace(40, SR / 2 - 1, 13)
    bands = np.log1p(np.stack([mag[:, (freqs >= lo) & (freqs < max(hi, lo + SR / NFFT))].sum(axis=1) for lo, hi in zip(edges[:-1], edges[1:])], axis=1))
    bar = 240.0 / bpm
    first = t0 % bar
    times = (np.arange(len(bands)) + 0.5) * NFFT / SR
    bars = []
    k = 0
    while first + (k + 1) * bar <= times[-1]:
        use = (times >= first + k * bar) & (times < first + (k + 1) * bar)
        bars.append(bands[use].mean(axis=0) if use.any() else bands[0])
        k += 1
    if len(bars) < 9:
        return t0
    change = np.zeros(4)
    count = np.zeros(4)
    for i in range(1, len(bars)):
        change[i % 4] += float(np.abs(bars[i] - bars[i - 1]).sum())
        count[i % 4] += 1
    return first + int(np.argmax(change / count.clip(1))) * bar


def analyze(x):
    """x: mono float samples at 22050 Hz. Returns {bpm, first beat (s from the start of x, a downbeat), p0 (a phrase start), root, mode, conf, loud (dB)}."""
    x = np.asarray(x, dtype=np.float64)
    if len(x) < SR * 8:
        return None
    odf, low = onset_curves(x)
    guess = first_tempo(odf)
    bpm, phase = refine(odf, low, guess)
    t0 = downbeat(low, bpm, phase)
    root, mode, conf = key_of(x)
    rms = float(np.sqrt(np.mean(x ** 2)))
    low_share, punch = rhythm_weight(x, low, bpm, t0)
    return {"low": low_share, "punch": punch, "bpm": round(bpm, 2), "t0": round(t0, 3), "p0": round(phrase_start(x, bpm, t0), 3), "root": int(root), "mode": mode, "conf": conf, "loud": round(20 * np.log10(rms + 1e-6), 1)}


def phrases(v, lines=None):
    """[from, to] (s) of every sung phrase: where the separated voice is loud, joined over breaths; a line of the lyrics that begins inside one splits it."""
    n = SR // 50
    e = 10 * np.log10(np.mean(v[: len(v) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-10)
    on = e > max(np.percentile(e, 95) - 24, -52)
    out, i = [], 0
    while i < len(on):
        if not on[i]:
            i += 1
            continue
        j = last = i
        while j < len(on) and j - last < 25:   # (half a second of rest ends a phrase)
            if on[j]:
                last = j
            j += 1
        if last - i > 12:
            out.append([i / 50, (last + 1) / 50])
        i = j
    for a, _ in sorted(lines or []):
        for p in out:
            if p[0] + .8 < a < p[1] - .8:
                out.append([a, p[1]])
                p[1] = a - .02
                break
    return [[round(float(a), 2), round(float(b), 2)] for a, b in sorted(out)]


def drift(x, bpm, t0):
    """How far the real beats are from the even grid (t0 + k * 60 / bpm), as [[time, seconds late], ...]: people do not play like a clock, and a tempo
    measured on one minute is a little off after four. Found window by window, each one near the one before."""
    odf, _ = onset_curves(np.asarray(x, dtype=np.float64))
    beat, t = 60 / bpm, np.arange(len(odf)) / FPS
    mid = int(np.clip(t0, 0, len(odf) / FPS) * FPS)
    size, hop, tries = int(16 * FPS), int(6 * FPS), np.linspace(-.16, .16, 65) * beat

    def walk(starts):
        at, got = 0.0, []
        for s in starts:
            w = slice(max(0, s), max(0, s) + size)
            if len(odf[w]) < size // 2 or odf[w].std() < .15:
                continue
            d = (t[w][:, None] - t0 - at - tries[None, :] + beat / 2) % beat - beat / 2
            sc = (odf[w][:, None] * np.exp(-.5 * (d / .022) ** 2)).sum(0)
            k = int(np.argmax(sc))
            if sc[k] > 1.25 * np.median(sc) and 0 < k < len(tries) - 1:
                at += float(tries[k]) * .8
            got.append([round(float(s / FPS + 8), 1), round(at, 4)])
        return got
    late = walk(range(mid, len(odf) - size // 2, hop))
    early = walk(range(mid - hop, -size // 2, -hop))
    return sorted(early + late)
