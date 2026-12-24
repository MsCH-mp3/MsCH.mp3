"""MsCH.mp3 voice separation worker (made by Renderr).

Runs the UVR MDX-Net vocal model (UVR-MDX-NET-Voc_FT.onnx) with onnxruntime: on the graphics card through DirectML when there is one,
otherwise on the processor. It is a separate program (Python 3.12 + onnxruntime), the main app talks to it through stdin/stdout:

  one line in:   {"in": "<f32le stereo 44100 file>", "out": "<file for the vocals, f32le stereo>"}
  lines out:     {"p": 0.42}  ... progress,   then {"ok": true, "sec": 3.1} or {"error": "..."}

It stays running, so the model is loaded once.
"""
import gc
import json
import os
import sys
import threading
import time

import numpy as np

N_FFT, HOP, DIM_F, DIM_T = 7680, 1024, 3072, 256
CHUNK = HOP * (DIM_T - 1)            # 261120 samples, about 5.9 s
TRIM = N_FFT // 2
GEN = CHUNK - 2 * TRIM               # the useful middle of every chunk
COMP = 1.021                         # the model's level compensation (from UVR's model data)
BATCH = 1                            # (on DirectML a batch of 4 is ~40x slower than 4 single runs)
WIN = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)   # periodic Hann, like torch.hann_window
NB = N_FFT // 2 + 1


def say(**k):
    sys.stdout.write(json.dumps(k) + "\n")
    sys.stdout.flush()


def stft(x):
    """x: (k, CHUNK) -> (k, NB, DIM_T) complex, centered (reflect padding) like torch.stft(center=True)."""
    xp = np.pad(x, ((0, 0), (N_FFT // 2, N_FFT // 2)), mode="reflect")
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(DIM_T)[:, None]
    fr = xp[:, idx] * WIN                                    # (k, T, N_FFT)
    return np.fft.rfft(fr, axis=2).transpose(0, 2, 1)        # (k, NB, T)


_NORM = None


def istft(S):
    """S: (k, NB, DIM_T) complex -> (k, CHUNK), the inverse of stft()."""
    global _NORM
    fr = np.fft.irfft(S.transpose(0, 2, 1), n=N_FFT, axis=2).astype(np.float32) * WIN   # (k, T, N_FFT)
    L = N_FFT + HOP * (DIM_T - 1)
    out = np.zeros((S.shape[0], L), dtype=np.float32)
    for t in range(DIM_T):
        out[:, t * HOP:t * HOP + N_FFT] += fr[:, t]
    if _NORM is None:
        n = np.zeros(L, dtype=np.float32)
        for t in range(DIM_T):
            n[t * HOP:t * HOP + N_FFT] += WIN * WIN
        _NORM = np.maximum(n, 1e-8)
    out /= _NORM
    return out[:, N_FFT // 2:N_FFT // 2 + CHUNK]


YIELD = float(os.environ.get("MM_SEP_YIELD", "0.015"))


def to_input(chunks):
    """chunks: (B, 2, CHUNK) -> (B, 4, DIM_F, DIM_T) float32: left re, left im, right re, right im."""
    B = chunks.shape[0]
    S = stft(chunks.reshape(B * 2, CHUNK))[:, :DIM_F]       # (B*2, F, T)
    S = S.reshape(B, 2, DIM_F, DIM_T)
    return np.stack([S.real, S.imag], axis=2).reshape(B, 4, DIM_F, DIM_T).astype(np.float32)


def from_output(y):
    """(B, 4, DIM_F, DIM_T) -> (B, 2, CHUNK)"""
    B = y.shape[0]
    y = y.reshape(B, 2, 2, DIM_F, DIM_T)
    S = np.zeros((B, 2, NB, DIM_T), dtype=np.complex64)
    S[:, :, :DIM_F] = y[:, :, 0] + 1j * y[:, :, 1]
    return istft(S.reshape(B * 2, NB, DIM_T)).reshape(B, 2, CHUNK)


def load(model):
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.log_severity_level = 3
    prov = [p for p in ("DmlExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
    try:
        s = ort.InferenceSession(model, so, providers=prov)
    except Exception:  # noqa: BLE001  (a broken graphics driver: the processor still works)
        s = ort.InferenceSession(model, so, providers=["CPUExecutionProvider"])
    return s, s.get_providers()[0]


def separate(sess, x, prog=None, between=None):
    """x: (2, n) float32 stereo 44100 -> the vocals, (2, n)."""
    n = x.shape[1]
    pad = GEN - n % GEN
    xp = np.concatenate([np.zeros((2, TRIM), np.float32), x, np.zeros((2, pad + TRIM), np.float32)], axis=1)
    starts = list(range(0, n + pad, GEN))
    out = np.zeros((2, n + pad), dtype=np.float32)
    # the processor's work (the spectrum before, the sound after) runs beside the graphics card's, which only this thread touches
    from concurrent.futures import ThreadPoolExecutor
    pick = lambda b: to_input(np.stack([xp[:, s:s + CHUNK] for s in starts[b:b + BATCH]]))

    def put(b, y):
        w = from_output(y) * COMP
        for k, s in enumerate(starts[b:b + BATCH]):
            out[:, s:s + GEN] = w[k, :, TRIM:TRIM + GEN]
    todo, ahead, left = list(range(0, len(starts), BATCH)), [], []
    with ThreadPoolExecutor(max_workers=3) as ex:
        for i, b in enumerate(todo):
            while len(ahead) < 3 and i + len(ahead) < len(todo):
                ahead.append(ex.submit(pick, todo[i + len(ahead)]))
            y = sess.run(None, {"input": ahead.pop(0).result()})[0]
            left.append(ex.submit(put, b, y))
            if len(left) > 4:
                left.pop(0).result()
            if between:
                between()
            time.sleep(YIELD)   # (a short rest between pieces: the graphics card draws the app's frames in it, so the window does not stutter while a song is separated)
            if prog:
                prog(min(1.0, (b + BATCH) / len(starts)))
        for f in left:
            f.result()
    return out[:, :n]


def cuda_dir(model):
    """Where NVIDIA's math libraries for Whisper are (models/cuda), or "" when this PC cannot use them."""
    d = os.path.join(os.path.dirname(os.path.abspath(model)), "cuda")   # (add_dll_directory wants a full path)
    drv = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvcuda.dll")
    return d if os.path.isfile(os.path.join(d, "cublas64_12.dll")) and os.path.isfile(drv) and os.environ.get("MM_HEAR_CPU") != "1" else ""


def load_hearer(model, gpu=True):
    """Whisper: on an NVIDIA card when it can (~2 s a song), else on the processor (~12 s)."""
    from faster_whisper import BatchedInferencePipeline, WhisperModel
    path, d = os.path.join(os.path.dirname(model), "whisper-small"), cuda_dir(model) if gpu else ""
    if d:
        try:
            os.add_dll_directory(d)
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            return BatchedInferencePipeline(model=WhisperModel(path, device="cuda", compute_type="int8_float16")), True
        except Exception:  # noqa: BLE001
            pass
    return BatchedInferencePipeline(model=WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=max(1, (os.cpu_count() or 4) // 3))), False


def heard_words(hearer, wav, job):
    kw = dict(language=job.get("lang") or None, word_timestamps=True, batch_size=8, beam_size=1, initial_prompt=(job.get("prompt") or "")[:600] or None)
    get = lambda segs: [[round(w.start, 2), round(w.end, 2), w.word.strip()] for s in segs for w in (s.words or [])]
    words, want = get(hearer.transcribe(wav, vad_filter=True, **kw)[0]), int(job.get("nw") or 0)
    if want and len(words) < .3 * want:   # the voice finder skipped most of the singing (gabber, distorted voices): fixed 28 s pieces instead
        dur = len(wav) / 16000
        ct = [{"start": float(s0), "end": float(min(s0 + 28.0, dur))} for s0 in np.arange(0, dur, 28.0)]
        w2 = get(hearer.transcribe(wav, vad_filter=False, clip_timestamps=ct, **kw)[0])
        words = w2 if len(w2) > len(words) else words
    return words


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "models", "UVR-MDX-NET-Voc_FT.onnx")
    try:
        sess, dev = load(model)
    except Exception as e:  # noqa: BLE001
        say(error="could not load the model: " + str(e)[:300])
        return
    say(ready=True, warm=True, device="gpu" if dev == "DmlExecutionProvider" else "cpu", align=os.path.isfile(os.path.join(os.path.dirname(model), "w2v_align.onnx")), hear=os.path.isfile(os.path.join(os.path.dirname(model), "whisper-small", "model.bin")), hear_gpu=bool(cuda_dir(model)), song=True)
    aligner = hearer = None
    warm = {}   # models being loaded beside the separation: only what does not touch the graphics card (two jobs on it at once crash the worker)
    def get_aligner(want):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # (started with -I: its own folder is not on the path)
        import w2valign
        return w2valign.Aligner(os.path.dirname(model), want)
    def warm_up(want, box):
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import w2valign
            if want == "mms":
                w2valign.romanizer()
            with open(os.path.join(os.path.dirname(model), want + "_align.onnx"), "rb") as fh:   # (into the memory of Windows)
                while fh.read(1 << 24):
                    pass
        except Exception:  # noqa: BLE001  (loaded the usual way later)
            pass
    def do_song(job):
        nonlocal aligner
        aligner = aligner if isinstance(aligner, dict) else {}
        folder, wav, lp = os.path.dirname(model), np.fromfile(job["song"], dtype=np.float32), None
        want = [m for m in ("mms", "w2v") if os.path.isfile(os.path.join(folder, m + "_align.onnx"))]
        if job.get("quick"):   # only the model that knows this language best: the answer that is shown while the other one still listens
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import w2valign
            want = [m for m in want if m == ("w2v" if w2valign.text_lang(" ".join(job["texts"])) == "en" else "mms")] or want
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import w2valign
        want.sort(key=lambda m: m != ("w2v" if w2valign.text_lang(" ".join(job["texts"])) == "en" else "mms"))   # (the one that knows the language first)
        for m in want:   # (one model after the other, in this one thread: two on the graphics card at once crash the worker)
            if m not in aligner:
                if m in warm:
                    warm[m][0].join()
                aligner[m] = get_aligner(m)
            import w2valign
            slow = aligner[m].sess.get_providers()[0] == "CPUExecutionProvider"
            if slow and len(want) > 1 and m != ("w2v" if w2valign.text_lang(" ".join(job["texts"])) == "en" else "mms"):
                continue   # (no graphics card: only the model that knows this language best)
            t1 = time.time()
            p = w2valign.heard_letters(aligner[m], wav)
            crowded = time.time() - t1 > .9 * (len(wav) / 16000 / 14 + 1)   # (a game holds the graphics memory: with both models in it every piece took 8 s instead of 0.2)
            lp = p if lp is None else .6 * lp + .4 * p   # (what both hear counts most: measured better than either alone)
            if crowded:
                best = "w2v" if w2valign.text_lang(" ".join(job["texts"])) == "en" else "mms"
                for x in [x for x in aligner if x != m]:
                    del aligner[x]
                gc.collect()
                if m == best or len(want) == 1:
                    break
        r = w2valign.song_align(np.log(lp), job["texts"], job["at"], w2valign.quiet_of(wav))
        with open(job["out"], "w", encoding="utf-8") as fh:
            json.dump(r, fh)
        return r

    def between(path):   # words wanted while a song is being separated: placed between two pieces, in this same thread (the graphics card takes one job at a time)
        if not os.path.isfile(path):
            return
        out = ""
        try:
            with open(path, encoding="utf-8") as fh:
                job = json.load(fh)
            os.unlink(path)
            out = job["out"]
            do_song({**job, "out": out + ".part"})
            os.replace(out + ".part", out)
        except Exception:  # noqa: BLE001  (only a head start: the separation goes on)
            try:
                if out:
                    with open(out, "w", encoding="utf-8") as fh:
                        fh.write("{}")
            except OSError:
                pass

    for line in sys.stdin:
        try:
            job = json.loads(line)
            t0 = time.time()
            if "hear" in job:   # what is really sung, with word times (Whisper small, int8, on the processor): {"hear": <f32le mono 16 kHz>, "prompt": text, "out": json}
                if hearer is None:
                    hearer, hgpu = load_hearer(model)
                wav = np.fromfile(job["hear"], dtype=np.float32)
                try:
                    words = heard_words(hearer, wav, job)
                except Exception:  # noqa: BLE001
                    if not hgpu:
                        raise
                    hearer, hgpu = load_hearer(model, gpu=False)   # (the card's memory is full, e.g. a game is running: the processor does it)
                    words = heard_words(hearer, wav, job)
                with open(job["out"], "w", encoding="utf-8") as fh:
                    json.dump(words, fh)
                say(ok=True, sec=round(time.time() - t0, 2), gpu=hgpu)
                continue
            if "warm" in job:
                want = job["warm"]
                if want not in warm and not (isinstance(aligner, dict) and want in aligner) and os.path.isfile(os.path.join(os.path.dirname(model), want + "_align.onnx")):
                    box = {}
                    th = threading.Thread(target=warm_up, args=(want, box), daemon=True)
                    warm[want] = (th, box)
                    th.start()
                say(ok=True)
                continue
            if "song" in job:   # all the words of a song at once (w2valign.song_align): {"song": <f32le mono 16 kHz voice>, "texts": [a line], "at": [its time], "out": <json>}
                r = do_song(job)
                say(ok=bool(r), sec=round(time.time() - t0, 2))
                continue
            if "align" in job:   # word times of lyric lines (w2valign.py): {"align": <f32le mono 16 kHz voice>, "lines": [[from, to, words]], "out": <json>}
                want = job.get("model") or "w2v"   # "w2v": English speech model; "mms": 1100 languages (written in Latin letters first)
                if not os.path.isfile(os.path.join(os.path.dirname(model), want + "_align.onnx")):
                    want = "w2v"
                aligners = aligner if isinstance(aligner, dict) else {}
                if want not in aligners:
                    if want in warm:
                        warm[want][0].join()
                    aligners[want] = get_aligner(want)
                aligner = aligners
                wav = np.fromfile(job["align"], dtype=np.float32)
                with open(job["out"], "w", encoding="utf-8") as fh:
                    json.dump(aligners[want].align(wav, job["lines"]), fh)
                say(ok=True, sec=round(time.time() - t0, 2))
                continue
            raw = np.fromfile(job["in"], dtype=np.float32)
            x = np.ascontiguousarray(raw[: len(raw) // 2 * 2].reshape(-1, 2).T)
            v = separate(sess, x, lambda p: say(p=round(p, 3)), lambda: between(job["in"] + ".ask"))
            np.ascontiguousarray(v.T).astype(np.float32).tofile(job["out"])
            say(ok=True, sec=round(time.time() - t0, 2))
        except Exception as e:  # noqa: BLE001
            say(error=str(e)[:300])


if __name__ == "__main__":
    main()
