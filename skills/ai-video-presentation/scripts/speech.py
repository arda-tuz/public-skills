"""Speech recognition on this computer: the words of a recording with a time for each.

Run with the Python of the recognition environment ($VIDEO_TOOLS/venv, made by setup.sh). The language, the
model and the names the model should know come from video.json (`language`, `model`, `hints`)."""
import ctypes
import glob
import os
import re
import site

import numpy as np

import common as C


def preload_nvidia():
    """Loads the CUDA libraries that came as Python wheels, so that the recogniser finds them by name."""
    for root in site.getsitepackages():
        for name in ("cublas", "cudnn"):
            for so in sorted(glob.glob(os.path.join(root, "nvidia", name, "lib", "*.so*"))):
                try:
                    ctypes.CDLL(so, mode=ctypes.RTLD_GLOBAL)
                except OSError:
                    pass


def model():
    """The recogniser: on the graphics card where there is one, else on the processor (slower, same words).
    VIDEO_DEVICE=cpu asks for the processor. A model that is not on this computer yet is downloaded once."""
    import faster_whisper
    name = C.config().get("model", "large-v3")
    tries = [("cuda", "float16"), ("cpu", "int8")]
    if os.environ.get("VIDEO_DEVICE", "") == "cpu":
        tries = tries[1:]
    else:
        preload_nvidia()
    last = None
    for device, kind in tries:
        for local in (True, False):
            try:
                m = faster_whisper.WhisperModel(name, device=device, compute_type=kind, local_files_only=local)
                # A graphics card that cannot be used shows only when it is asked to work.
                list(m.transcribe(np.zeros(C.RATE, np.float32), language="en")[0])
                return m, "%s on %s" % (name, device)
            except Exception as e:      # no card, no library for it, or the model is not here yet
                last = e
    raise SystemExit("the speech recogniser could not be started: %s" % last)


# Sentences recognisers are known to write over sound they cannot read: the endings of the videos they learned from.
INVENTED = ("izlediğiniz için teşekkür", "altyazı m.k", "abone olmayı unutmayın", "thanks for watching", "thank you for watching",
            "subtitles by", "please subscribe", "untertitel der amara", "vielen dank fürs zuschauen", "sous-titres réalisés")


def lines_of(words, gap=1.0):
    """Words as lines of a transcript: a new line after a pause."""
    out = []
    for w in words:
        if out and w["s"] - out[-1]["e"] <= gap:
            out[-1]["e"], out[-1]["text"] = w["e"], out[-1]["text"] + " " + w["w"]
        else:
            out.append({"s": w["s"], "e": w["e"], "text": w["w"]})
    return out


def write_transcript(who, lines):
    with open(C.work(who, "transcript.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join("[%7.2f - %7.2f] %s" % (l["s"], l["e"], l["text"]) for l in lines) + "\n")


def read_transcript(who):
    """The lines of transcript.txt, for a words.json that was written before it kept them itself."""
    out = []
    with open(C.work(who, "transcript.txt"), encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"\[\s*([\d.]+) -\s*([\d.]+)\] (.*)", line)
            if m:
                out.append({"s": float(m.group(1)), "e": float(m.group(2)), "text": m.group(3).strip()})
    return out


def doubts(who, words, lines, lo=0.0, hi=None):
    """Places where the words may not be what was said. A recogniser reads sound; where it cannot, it leaves the
    stretch empty or writes a sentence nobody said, and nothing in its result shows that. So the words are held
    against the level of the recording: sound without a word, a line with far too few words for its length, and
    the sentences recognisers are known to invent."""
    import cut as X
    audio = np.load(C.work(who, "audio16k.npy"))
    hi = len(audio) / C.RATE if hi is None else hi
    quiet = X.silences(audio)[2]

    def loud(a, b):
        return (b - a) - sum(max(0.0, min(b, q[1]) - max(a, q[0])) for q in quiet)

    out = []
    inside = sorted((w for w in words if w["e"] > lo and w["s"] < hi), key=lambda w: w["s"])
    edges = [lo] + [t for w in inside for t in (w["s"], w["e"])] + [hi]
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a >= 1.5 and loud(a, b) >= 1.2:
            out.append((a, "%.1f to %.1f s: %.1f s of sound and no word" % (a, b, loud(a, b))))
    for l in lines:
        if l["e"] <= lo or l["s"] >= hi:
            continue
        n, d = len(l["text"].split()), l["e"] - l["s"]
        if any(x in l["text"].lower().replace("i\u0307", "i") for x in INVENTED):
            out.append((l["s"], "%.1f to %.1f s: \"%s\" is a sentence recognisers write over sound they cannot read" % (l["s"], l["e"], l["text"])))
        elif d >= 4.0 and n / d < 1.0:
            out.append((l["s"], "%.1f to %.1f s: only %d word%s in %.1f s (\"%s\")" % (l["s"], l["e"], n, "" if n == 1 else "s", d, l["text"][:60])))
    return [text for _, text in sorted(out)]


def sound(who):
    audio = np.load(C.work(who, "audio16k.npy"))
    return np.clip(audio / max(1.0, float(np.abs(audio).max())), -1, 1).astype(np.float32)


def listen(m, audio, lo=0.0, hi=None, careful=False):
    """Segments of the stretch [lo, hi] of a recording, with words; times count from the start of the recording.
    `careful` keeps stretches the recogniser would drop as silence (for a second pass over a hesitation)."""
    cfg = C.config()
    piece = audio[int(lo * C.RATE):int(hi * C.RATE) if hi is not None else None]
    more = {"no_speech_threshold": 0.95, "log_prob_threshold": -2.0} if careful else {}
    segs, _ = m.transcribe(piece, language=cfg.get("language", "en"), word_timestamps=True, vad_filter=False, beam_size=5,
                           condition_on_previous_text=False, hotwords=cfg.get("hints") or None, temperature=0.0, **more)
    out = []
    for s in segs:
        out.append({"s": lo + float(s.start), "e": lo + float(s.end), "text": s.text.strip(),
                    "words": [{"w": w.word.strip(), "s": round(lo + float(w.start), 3), "e": round(lo + float(w.end), 3), "p": round(float(w.probability), 3)}
                              for w in (s.words or [])]})
    return out
