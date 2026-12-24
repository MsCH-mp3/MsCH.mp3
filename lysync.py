"""Do the words of the lyrics start where the voice starts? A measurement from the sound alone, without knowing the language.

The separated voice is cut into 10 ms steps; where new sound begins in many pitches at once (spectral flux), a syllable starts.
The start times of the words are then slid over that curve from -2 to +2 s. The slide where most words land on a beginning is how
far the lyrics are off: 0 = in time, +0.30 = the words are shown 0.30 s too early. How far that peak stands above all the
other slides (in standard deviations) says how sure the answer is.

    python lysync.py <data folder> [part of an id]      a table of every song that has lyrics and a separated voice"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HOP = .01
SURE = 4.0   # (measured: exact words of the right song 5.0 to 9.1, words of another song 2.0 to 3.0)


def listen(path, ffmpeg="ffmpeg"):
    """The separated voice -> (beginnings of sound, is there a voice), one value every 10 ms."""
    p = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"], capture_output=True, timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    x = np.frombuffer(p.stdout, dtype=np.float32)
    n = (len(x) - 512) // 160
    if n < 1000:
        return None
    win = np.hanning(512).astype(np.float32)
    bands = np.unique(np.round(np.geomspace(4, 220, 33)).astype(int))   # 125 Hz .. 6.9 kHz
    out = np.empty((n, len(bands) - 1), dtype=np.float32)
    for a in range(0, n, 4000):   # (in pieces: a whole song at once takes half a gigabyte)
        i = np.arange(a, min(n, a + 4000))[:, None] * 160 + np.arange(512)[None, :]
        s = np.abs(np.fft.rfft(x[i] * win, axis=1)) ** 2
        out[a:a + 4000] = np.add.reduceat(s[:, :bands[-1]], bands[:-1], axis=1)
    db = 10 * np.log10(out + 1e-9)
    floor = np.percentile(db, 97, axis=0) - 45
    db = np.maximum(db, floor)
    rise = np.maximum(0, db[3:] - db[:-3]).mean(axis=1)   # (over 30 ms, so a soft beginning counts too)
    rise = np.concatenate([[0, 0], rise, [0]])
    loud = 10 * np.log10(out.sum(axis=1) + 1e-9)
    k = np.ones(9) / 9
    voiced = np.convolve(loud, k, "same") > np.percentile(loud, 95) - 24
    local = np.convolve(rise, np.ones(150) / 150, "same") + .35
    begin = np.clip(rise / local, 0, 6) * (np.convolve(voiced.astype(float), np.ones(15) / 15, "same") > .2)
    g = np.exp(-.5 * (np.arange(-6, 7) / 2.5) ** 2)
    return np.convolve(begin, g / g.sum(), "same"), voiced


def slide(begin, times, reach):
    """The mean of the curve under all the words for every slide -> array over [-reach .. reach]."""
    at = np.round(np.asarray(times) / HOP).astype(int)
    r = int(round(reach / HOP))
    pad = np.pad(begin, (r + 1, r + 1))
    idx = np.clip(at[:, None] + np.arange(-r, r + 1)[None, :] + r + 1, 0, len(pad) - 1)
    return pad[idx]


def check(voice, lines, reach=2.0):
    """voice: listen(...); lines: [{t, x, w?: [[time, word]..]}] as they are shown.
    -> {off, sure, hit, chance, inVoice, lines: [offset of every line or None], words}; None when there is too little to go by."""
    if voice is None:
        return None
    begin, voiced = voice
    songs = [l for l in lines if not l.get("gap") and l.get("x")]
    timed = [[t for t, _ in l["w"]] if l.get("w") else [l["t"]] for l in songs]
    flat = np.array(sorted(t for l in timed for t in l if 0 <= t < len(begin) * HOP))
    if len(flat) < 12:
        return None
    m = slide(begin, flat, reach)
    curve = m.mean(axis=0)
    mid = len(curve) // 2
    prior = np.exp(-.5 * (np.arange(-mid, mid + 1) * HOP / 2.5) ** 2) ** .15   # (of two equal peaks the nearer one)
    top = int(np.argmax((curve - curve.min()) * prior))
    rest = np.delete(curve, np.arange(max(0, top - 12), min(len(curve), top + 13)))
    sure = float((curve[top] - rest.mean()) / (rest.std() + 1e-6))
    strong = begin > 1.6
    near = np.convolve(strong.astype(float), np.ones(17), "same") > 0   # within 80 ms of a beginning
    at = lambda s: np.clip(np.round((flat + s) / HOP).astype(int), 0, len(begin) - 1)
    hit = float(near[at(0)].mean())
    chance = float(np.mean([near[at(s)].mean() for s in (-1.7, -1.3, -.9, .9, 1.3, 1.7)]))
    per, r1 = [], int(.6 / HOP)
    for l in timed:   # every line by itself: only where its own peak is clear
        if len(l) < 3:
            per.append(None)
            continue
        c = slide(begin, l, .6).mean(axis=0)
        j = int(np.argmax(c))
        per.append(round((j - r1) * HOP, 2) if c[j] > c.mean() + 2.6 * c.std() else None)
    return {"off": round((top - mid) * HOP, 2), "sure": round(sure, 1), "hit": round(hit, 2), "chance": round(chance, 2),
            "inVoice": round(float(voiced[np.clip(np.round((flat + .1) / HOP).astype(int), 0, len(voiced) - 1)].mean()), 2), "words": len(flat), "lines": per}


def verdict(c):
    if not c or c["sure"] < SURE:
        return "cannot tell"
    return "in time" if abs(c["off"]) <= .12 else "words %.2f s too %s" % (abs(c["off"]), "early" if c["off"] > 0 else "late")


def main():
    folder = Path(sys.argv[1])
    part = sys.argv[2] if len(sys.argv) > 2 else ""
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        ff = "ffmpeg"
    kept = json.loads((folder / "lyrics.json").read_text(encoding="utf-8"))
    for vid, d in kept.get("ly", {}).items():
        voc = folder / "sep_cache" / (vid.split("|")[0] + ".voc.ogg")
        if part not in vid or not voc.is_file():
            continue
        v = listen(voc, ff)
        fitted = [a for k, a in kept.get("al", {}).items() if k.startswith(vid + "|") and a.get("ok")]
        c = check(v, d["lines"])
        print(vid, d.get("src", d.get("kind")), "|", verdict(c), c and {k: c[k] for k in ("off", "sure", "hit", "chance", "inVoice", "words")}, flush=True)
        if fitted:
            base = [l for l in d["lines"]]
            c = check(v, [{**l, **(a or {})} for l, a in zip(base, fitted[-1]["lines"])])
            print("   after voice timing:", verdict(c), c and {k: c[k] for k in ("off", "sure", "hit", "chance", "inVoice", "words")}, flush=True)


if __name__ == "__main__":
    main()
