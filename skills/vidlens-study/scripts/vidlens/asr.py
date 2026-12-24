"""Speech to text: Whisper (CTranslate2, CUDA) over lossless windows.

Whisper pipelines lose speech in three quiet ways: a VAD that deletes audio, a decoder that skips a passage, and a
language token that does not match what is spoken. So here:
  1. There is no VAD. Silero hears nothing in loud, clear speech that was recorded through a laptop speaker (no energy
     below 300 Hz), and that is how lecture recordings often sound. Every sample belongs to exactly one window, cut at
     the quietest point near its end; only true silence is skipped.
  2. The language is chosen per window, among the languages really present in the recording.
  3. After decoding, loud stretches that produced no words are found and decoded again on their own.
"""

from __future__ import annotations

import ctypes
import glob
import importlib.util
import re
import sys
import zlib
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from itertools import pairwise

import numpy as np

from . import media

SR = 16_000
WINDOW_S = 28.0  # Whisper sees 30 s; the margin keeps the last word away from the edge
CUT_SEARCH_S = 6.0
SILENCE_DB = -62.0  # below this nobody speaks
GAP_S = 2.0  # sound this long without a single word is decoded again
NO_SPACES = {"zh", "yue", "ja", "th", "lo", "my"}  # languages written without spaces between words
MAX_RATE = 7.0  # words per second no lecturer reaches: a repetition loop
SPARSE = 0.7  # words per second; a teacher who talks reaches two

LONG_WORD_S = 1.2  # a longer word hides a pause

# Text that Whisper invents on silence or music. A line that is nothing but a credit is never speech; the rest is
# dropped when it is doubtful.
CREDIT = re.compile(r"altyazı ?(m\.? ?k\b|:)|subtitles by\b|subtítulos (realizados )?por\b|字幕由|\S*amara\.org")
STOCK_PHRASES = (
    "izlediğiniz için teşekkür", "abone ol", "bir sonraki videoda görüş", "thanks for watching",
    "thank you for watching", "please subscribe", "gracias por ver", "谢谢观看", "请不吝点赞",
)  # fmt: skip


@dataclass
class Word:
    start: float
    end: float
    text: str  # with its leading space, as Whisper writes it
    p: float  # probability, 0 to 1
    lang: str


@dataclass
class _Result:
    words: list[Word]
    logprob: float
    text: str
    lang: str

    @property
    def looping(self) -> bool:
        raw = self.text.encode()
        return len(raw) > 60 and len(raw) / len(zlib.compress(raw)) > 2.4


def _load_cuda_libs() -> None:
    """CTranslate2 opens these by name, which only works once they are loaded. A system without the package may have
    them in its own library path."""
    package = importlib.util.find_spec("nvidia")
    for root in package.submodule_search_locations or [] if package else []:
        for lib in sorted(glob.glob(f"{root}/cublas/lib/libcublas*.so.12")):
            ctypes.CDLL(lib, mode=ctypes.RTLD_GLOBAL)


def cut_windows(x: np.ndarray, window_s: float = WINDOW_S) -> list[tuple[int, int]]:
    """Consecutive windows that cover every sample once, cut in the middle of the quietest 100 ms near each end."""
    cuts, n, search, hop, span = [0], int(window_s * SR), int(CUT_SEARCH_S * SR), SR // 100, SR // 10
    while len(x) - cuts[-1] > n:
        a = cuts[-1] + n - search
        frames = np.square(x[a : a + search]).reshape(-1, hop).mean(axis=1)
        energy = np.convolve(frames, np.ones(span // hop), "valid")
        cuts.append(a + int(energy.argmin()) * hop + span // 2)
    cuts.append(len(x))
    return list(pairwise(cuts))


def languages(text: str) -> list[str]:
    """The codes in 'tr' or 'tr, en'."""
    from faster_whisper.tokenizer import _LANGUAGE_CODES

    codes = [c.strip().lower() for c in text.split(",") if c.strip()]
    wrong = [c for c in codes if c not in _LANGUAGE_CODES]
    if wrong or not codes:
        raise media.MediaError(f"unknown language {', '.join(wrong) or text!r}; use codes such as tr or tr,en")
    return codes


def loudness(x: np.ndarray, per_second: int = 10) -> np.ndarray:
    """Level in dB of every 100 ms."""
    hop = SR // per_second
    frames = np.square(x[: len(x) // hop * hop]).reshape(-1, hop).mean(axis=1)
    return 10 * np.log10(frames + 1e-10)


def sound_regions(
    level: np.ndarray, floor_db: float, bridge_s: float = 0.6, per_second: int = 10
) -> list[tuple[float, float]]:
    """Stretches louder than the floor; pauses shorter than `bridge_s` do not split them."""
    out: list[tuple[float, float]] = []
    for i in np.flatnonzero(level > floor_db):
        a, b = i / per_second, (i + 1) / per_second
        if out and a - out[-1][1] < bridge_s:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def _overlap(regions: list[tuple[float, float]], a: float, b: float) -> float:
    return sum(max(0.0, min(e, b) - max(s, a)) for s, e in regions)


class Transcriber:
    def __init__(self, model_dir: str, compute_type: str = "int8_float16", batch: int = 8):
        _load_cuda_libs()
        from faster_whisper import WhisperModel

        try:
            self.m = WhisperModel(model_dir, device="cuda", compute_type=compute_type)
        except (RuntimeError, ValueError) as e:
            raise media.MediaError(f"cannot load the speech model on the GPU (it needs about 2 GB free): {e}") from e
        self.batch = batch
        self._tokenizers: dict[str, object] = {}

    def _tokenizer(self, lang: str):
        if lang not in self._tokenizers:
            from faster_whisper.tokenizer import Tokenizer

            self._tokenizers[lang] = Tokenizer(self.m.hf_tokenizer, True, task="transcribe", language=lang)
        return self._tokenizers[lang]

    def _encode(self, clips: list[np.ndarray]):
        from faster_whisper.audio import pad_or_trim

        return self.m.encode(np.stack([pad_or_trim(self.m.feature_extractor(c)[..., :-1]) for c in clips]))

    def _language_probs(self, encoded) -> list[dict[str, float]]:
        return [{t[2:-2]: p for t, p in probs} for probs in self.m.model.detect_language(encoded)]

    def spoken_languages(self, x: np.ndarray, windows: list[tuple[int, int]], samples: int = 24) -> dict[str, float]:
        """Languages of the recording with their share, from windows spread over its whole length."""
        picks = [windows[i] for i in np.unique(np.linspace(0, len(windows) - 1, samples).astype(int))]
        total: dict[str, float] = {}
        for probs in self._in_batches(
            lambda some: self._language_probs(self._encode([x[a:b] for a, b in some])), picks
        ):
            for lang, p in probs.items():
                total[lang] = total.get(lang, 0.0) + p / len(picks)
        best = max(total.values())
        return {k: v for k, v in sorted(total.items(), key=lambda kv: -kv[1]) if v >= max(0.04, 0.05 * best)}

    def _decode(self, clips, offsets, langs: dict[str, float], hint: str, temperature: float = 0.0) -> list[_Result]:
        """Text and word times of every clip."""
        return self._in_batches(
            lambda some: self._decode_together([c for c, _ in some], [o for _, o in some], langs, hint, temperature),
            list(zip(clips, offsets, strict=True)),
        )

    def _in_batches(self, work: Callable[[list], list], items: list) -> list:
        """Run `work` over the items, in smaller batches from the moment other programs have filled the GPU memory.

        A full memory shows up under several names in CTranslate2, so every failure is tried again with less.
        """
        done: list = []
        while len(done) < len(items):
            part = items[len(done) : len(done) + self.batch]
            try:
                done += work(part)
            except RuntimeError as e:
                if len(part) == 1 or "not found or cannot be loaded" in str(e):
                    raise media.MediaError(f"the GPU failed; when its memory is full, close other programs: {e}") from e
                self.batch = len(part) // 2
        return done

    def _decode_together(self, clips, offsets, langs, hint, temperature) -> list[_Result]:
        encoded = self._encode(clips)
        if len(langs) == 1:
            chosen = [next(iter(langs))] * len(clips)
        else:
            chosen = [max(langs, key=lambda k: p.get(k, 0.0)) for p in self._language_probs(encoded)]
        if len({k in NO_SPACES for k in chosen}) > 1:  # word splitting works for only one kind of script at a time
            return [
                self._decode_together([c], [o], {k: 1.0}, hint, temperature)[0]
                for c, o, k in zip(clips, offsets, chosen, strict=True)
            ]
        prompts = [
            self.m.get_prompt(self._tokenizer(k), [], without_timestamps=True, hotwords=hint or None) for k in chosen
        ]
        sampling = (
            dict(beam_size=5)
            if temperature == 0
            else dict(beam_size=1, num_hypotheses=5, sampling_topk=0, sampling_temperature=temperature)
        )
        outs = self.m.model.generate(
            encoded, prompts, max_length=self.m.max_length, return_scores=True, suppress_blank=True,
            suppress_tokens=self._suppressed(), **sampling,
        )  # fmt: skip
        tokens = [
            [t for t in o.sequences_ids[0] if t < self._tokenizer(k).eot] for o, k in zip(outs, chosen, strict=True)
        ]
        frames = [int(np.ceil(len(c) / SR * self.m.frames_per_second)) for c in clips]
        aligned = self.m.find_alignment(self._tokenizer(chosen[0]), tokens, encoded, frames)
        results = []
        for out, toks, lang, words, off, clip in zip(outs, tokens, chosen, aligned, offsets, clips, strict=True):
            end = len(clip) / SR
            ws = [
                Word(off + min(w["start"], end), off + min(w["end"], end), w["word"], float(w["probability"]), lang)
                for w in words if w["word"].strip()
            ]  # fmt: skip
            if ws and lang not in NO_SPACES:
                ws[0].text = " " + ws[0].text.lstrip()
            n = len(out.sequences_ids[0])
            text = self._tokenizer(lang).decode(toks)
            results.append(_Result(_merge_punctuation(ws), out.scores[0] * n / (n + 1), text, lang))
        return results

    def _suppressed(self) -> list[int]:
        from faster_whisper.transcribe import get_suppressed_tokens

        return get_suppressed_tokens(self._tokenizer("en"), [-1])

    def _redo(self, x: np.ndarray, a: int, b: int, langs: dict[str, float], hint: str) -> list[Word]:
        """A window that looped: decode its halves, warmer each time, and keep the first sane version."""
        cuts = cut_windows(x[a:b], max((b - a) / SR / 2 + CUT_SEARCH_S / 2, CUT_SEARCH_S + 1))
        words: list[Word] = []
        for s, e in cuts:
            if e - s < SR // 4:
                continue
            tries = []
            for temperature in (0.0, 0.2, 0.5, 0.8):
                r = self._decode([x[a + s : a + e]], [(a + s) / SR], langs, "" if temperature else hint, temperature)[0]
                tries.append(r)
                if not r.looping and len(r.words) <= MAX_RATE * (e - s) / SR:
                    break
            else:
                r = max(tries, key=lambda t: t.logprob)
                r.words = _collapse_loops(r.words)
            words += r.words
        return words

    def transcribe(self, x: np.ndarray, language: str | None = None, terms: str = "") -> dict:
        level = loudness(x)
        heard = [(a, b) for a, b in cut_windows(x) if (level[a * 10 // SR : b * 10 // SR + 1] > SILENCE_DB).sum() >= 3]
        if not heard:
            return dict(words=[], languages={})
        langs = {k: 1.0 for k in languages(language)} if language else self.spoken_languages(x, heard)
        terms = self._that_fit(terms)
        words: list[Word] = []
        results = self._decode([x[a:b] for a, b in heard], [a / SR for a, _ in heard], langs, terms)
        if terms:
            named = {_bare(w) for w in re.split(r"[\s,]+", terms)}
            again = [i for i, r in enumerate(results) if _echo(r.words, named, (heard[i][1] - heard[i][0]) / SR)]
            clean = self._decode(
                [x[a:b] for a, b in (heard[i] for i in again)], [heard[i][0] / SR for i in again], langs, ""
            )
            for i, r in zip(again, clean, strict=True):
                results[i] = r
        for (a, b), r in zip(heard, results, strict=True):
            bad = r.looping or len(r.words) > MAX_RATE * (b - a) / SR
            words += self._redo(x, a, b, langs, terms) if bad else r.words
        if not words:
            return dict(words=[], languages=langs)
        floor = max(SILENCE_DB, float(np.median([level[min(int(w.start * 10), len(level) - 1)] for w in words])) - 14)
        regions = sound_regions(level, floor)
        words = _drop_invented(_trim_pauses(words, loudness(x, 50), floor), regions)
        return dict(words=self._fill_gaps(x, words, regions, langs), languages=langs)

    def _that_fit(self, terms: str) -> str:
        """The model takes a hint of limited length and would cut the rest off in the middle of a word."""
        fit = [t for t in (t.strip() for t in terms.split(",")) if t]
        room, count = self.m.max_length // 2 - 1, len(fit)
        while fit and len(self.m.hf_tokenizer.encode(" " + ", ".join(fit), add_special_tokens=False).ids) > room:
            fit.pop()
        if len(fit) < count:
            print(f"warning: only the first {len(fit)} of {count} terms fit", file=sys.stderr)
        return ", ".join(fit)

    def _fill_gaps(self, x, words, regions, langs) -> list[Word]:
        """Decode again every stretch as loud as the speech in which the transcript has no word."""
        busy = [(w.start, w.end) for w in words]
        gaps = []
        for s, e in regions:
            t = s
            for a, b in [w for w in busy if w[1] > s and w[0] < e] + [(e, e)]:
                if a - t >= GAP_S:
                    gaps.append((t, a))
                t = max(t, b)
        merged: list[tuple[float, float]] = []
        for a, b in gaps:
            if merged and a - merged[-1][1] < 0.5 and b - merged[-1][0] < WINDOW_S:
                merged[-1] = (merged[-1][0], b)
            else:
                merged.append((a, b))
        jobs = []
        for a, b in merged:
            first = int(max(0, a - 0.2) * SR)
            jobs += [(first + s, first + e) for s, e in cut_windows(x[first : int((b + 0.2) * SR)])]
        found: list[Word] = []
        results = self._decode([x[a:b] for a, b in jobs], [a / SR for a, _ in jobs], langs, "")
        for (a, b), r in zip(jobs, results, strict=True):
            near = {_bare(w.text) for w in words if a / SR - 1.5 < w.end and w.start < b / SR + 1.5}
            new = [w for w in r.words if not any(s < (w.start + w.end) / 2 < e for s, e in busy)]
            while new and _bare(new[0].text) in near:  # the end of the word before the gap, heard a second time
                new.pop(0)
            while new and _bare(new[-1].text) in near:
                new.pop()
            if new and r.logprob > -0.9 and not r.looping and np.mean([w.p for w in new]) > 0.45:
                found += new
        found = _drop_invented(_trim_pauses(found, loudness(x, 50), SILENCE_DB), regions)
        return sorted(words + found, key=lambda w: w.start)


def _echo(words: list[Word], named: set[str], seconds: float) -> bool:
    """Whether a window may hold terms of the hint that nobody said: where little is spoken the model fills the
    silence with them, at a probability near zero. In the middle of speech a doubtful term is mostly right."""

    def alone(i: int) -> bool:
        before = i == 0 or words[i].start - words[i - 1].end >= 1
        return before and (i + 1 == len(words) or words[i + 1].start - words[i].end >= 1)

    said = [i for i, w in enumerate(words) if _bare(w.text) in named]
    return bool(said) and (len(words) < SPARSE * seconds or any(words[i].p < 0.1 and alone(i) for i in said))


def _bare(text: str) -> str:
    return re.sub(r"\W", "", text).lower()


def _trim_pauses(words: list[Word], level: np.ndarray, floor_db: float) -> list[Word]:
    """Whisper's word times follow each other without a break, so a pause, or speech that was skipped, ends up inside
    a word. Such a word is cut back to its longest loud part. `level` has 50 values per second.
    """
    out = []
    for w in words:
        if w.end - w.start > LONG_WORD_S:
            a = int(w.start * 50)
            parts = sound_regions(level[a : int(w.end * 50) + 1], floor_db, bridge_s=0.15, per_second=50)
            s, e = max(parts, key=lambda p: p[1] - p[0], default=(0.0, 0.4))
            w = replace(w, start=w.start + s, end=min(w.end, w.start + min(e, s + LONG_WORD_S)))
        out.append(w)
    return out


def _merge_punctuation(words: list[Word]) -> list[Word]:
    out: list[Word] = []
    for w in words:
        if out and not any(c.isalnum() for c in w.text) and w.text.strip()[0] not in "\"'“¿([{-":
            out[-1].text += w.text.strip()
            out[-1].end = max(out[-1].end, w.end)
        else:
            out.append(w)
    return out


def _collapse_loops(words: list[Word], keep: int = 2) -> list[Word]:
    """Shorten 'a b a b a b a b' to two rounds."""
    key = [w.text.strip().lower() for w in words]
    out, i = [], 0
    while i < len(words):
        for size in range(1, 13):
            n = 1
            while key[i + n * size : i + (n + 1) * size] == key[i : i + size]:
                n += 1
            if n > keep + 1:
                out += words[i : i + keep * size]
                i += n * size
                break
        else:
            out.append(words[i])
            i += 1
    return out


def _drop_invented(words: list[Word], regions: list[tuple[float, float]]) -> list[Word]:
    """Remove subtitle credits, and stock phrases that sit on quiet audio or that the model itself doubts."""

    def ends(j: int) -> bool:
        """Whether a sentence ends with word j."""
        stop = words[j].text.rstrip().endswith((".", "!", "?", "。"))
        return stop or j + 1 == len(words) or words[j + 1].start - words[j].end > 0.5

    out, i = [], 0
    while i < len(words):
        text, hit, credit = "", 0, False
        for j in range(i, min(i + 9, len(words))):
            text = (text + words[j].text.replace("İ", "i").lower()).lstrip()
            stock = text.startswith(STOCK_PHRASES)
            if stock:
                hit = j + 1
            if ends(j) and not text.endswith((" m.", "altyazı.")):
                credit = bool(CREDIT.match(text)) and j - i < 7 and (i == 0 or ends(i - 1))
                hit = j + 1 if stock or credit else hit
                break
        if hit:
            part = words[i:hit]
            quiet = _overlap(regions, part[0].start, part[-1].end) < 0.5 * max(0.2, part[-1].end - part[0].start)
            if credit or quiet or np.mean([w.p for w in part]) < 0.6:
                i = hit
                continue
        out.append(words[i])
        i += 1
    return out


def words_to_dicts(words: list[Word]) -> list[dict]:
    return [{k: round(v, 3) if isinstance(v, float) else v for k, v in asdict(w).items()} for w in words]
