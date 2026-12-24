"""Finding words in the speech, in the notes and in the printed text of a processed video.

A search that finds nothing is read as "the video does not say it", so it must not miss a word for its ending. Turkish
softens the last consonant (sıklık, sıklığı; kitap, kitabı), and a speech model mishears rare words. The first is always
matched, but only from the start of a word: "sıklık" is not in "kesikliği". Words that are only similar, that hold the
wanted one inside them (MemRegWrite), or that stand in two neighbouring sentences, are shown when nothing else is found.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from difflib import SequenceMatcher
from pathlib import Path

from . import library, report

HITS = 3  # lines of one note that are printed below its first; a diagram may have dozens
CLOSE = 8  # similar places that are printed
SOFT = {"k": "[kg]", "p": "[pb]", "t": "[td]"}  # ç and ğ have lost their marks in `fold`


def words(text: str) -> list[str]:
    return re.sub(r"[-‐-―]", " ", report.fold(text)).split()  # "Rao-Cramer" also finds "Cramér-Rao"


def _pattern(word: str, inside: bool) -> re.Pattern:
    soft = len(word) > 3 and word.isalpha() and word[-1] in SOFT
    start = r"(?<![^\W_])" if word[0].isalnum() and not inside else ""
    return re.compile(start + (re.escape(word[:-1]) + SOFT[word[-1]] if soft else re.escape(word)))


def _similar(want: str, text: str) -> bool:
    """Whether two words differ only in their endings, or by a letter or two in the middle."""
    if len(want) < 5 or len(text) < 5 or not want.isalpha():
        return False
    same = next((i for i, (a, b) in enumerate(zip(want, text, strict=False)) if a != b), min(len(want), len(text)))
    if same >= max(4, 0.65 * len(want)):
        return True
    return want[0] == text[0] and SequenceMatcher(None, want, text, autojunk=False).ratio() >= 0.8


def _matchers(want: list[str], texts: list[str], close: bool) -> list[Callable[[str], bool]]:
    """For every wanted word a test on folded text."""
    known = {t for text in texts for t in re.findall(r"\w+", text)} if close else set()

    def test(word: str) -> Callable[[str], bool]:
        pattern = _pattern(word, inside=close)
        alike = {t for t in known if _similar(word, t)}
        return lambda text: (
            bool(pattern.search(text)) or not alike.isdisjoint(re.findall(r"\w+", text) if alike else ())
        )

    return [test(w) for w in want]


def _shown_at(frames: list[dict], t: float) -> str:
    """Where to see what was on the screen when a sentence was spoken."""
    f = report.on_screen(frames, t)
    if not f:
        return f" {{no frame shows this moment: vidlens look VIDEO {report.clock(t)}}}"
    return f" {{on the screen: FRAME {f['id']}{', detail of ' + f['part_of'] if f['part_of'] else ''}}}"


def _spoken(folder: Path, frames: list[dict], want: list[str], close: bool) -> list[str]:
    said = report.lines_of(json.loads((folder / "words.json").read_text()))
    numbers = {line: n for n, line in enumerate((folder / "timeline.md").read_text().split("\n"), 1)}
    plain = [report.fold(x["text"]) for x in said]
    tests = _matchers(want, plain, close)
    out = []

    def show(x: dict) -> str:
        line = f"[{report.clock(x['start'])}] {x['text']}"
        where = _shown_at(frames, (x["start"] + x["end"]) / 2) if frames else ""
        return f"timeline.md:{numbers.get(line, '?')}: {line}{where}"

    found = [{i for i, test in enumerate(tests) if test(text)} for text in plain]
    for n, x in enumerate(said):
        if len(found[n]) == len(want):
            out.append(show(x))
        elif close and n + 1 < len(said) and len(found[n + 1]) < len(want) == len(found[n] | found[n + 1]):
            out.append(f"{show(x)}\n  {show(said[n + 1])}")
    return out


def _seen(frames: list[dict], want: list[str], close: bool) -> list[str]:
    texts = [report.fold("\n".join([report.note_of(f), *f["text"]])) for f in frames]
    tests = _matchers(want, texts, close)

    def hit(text: str) -> bool:
        plain = report.fold(text)
        return all(test(plain) for test in tests)

    out = []
    for f in frames:
        lines = [line for line in f["text"] if hit(line)]
        if hit(note := report.note_of(f)):  # its words may stand on different lines
            head, *rest = note.split("\n")
            # The note is more exact than the printed lines, which hold the same words.
            rest = [line.strip() for line in rest if any(test(report.fold(line)) for test in tests)]
            more = [f"(+{len(rest) - HITS} lines in screen.md)"] if len(rest) > HITS else []
            lines = [head, *rest[:HITS], *more]
        if lines:
            out.append(f"FRAME {f['id']} [{report.clock(f['start'])}] {f['file']}: {' | '.join(lines)}")
    return out


def show(folder: Path, want: list[str], most: int, title: str = "", close: bool = True) -> int:
    """Print where all the words occur together; with a title nothing is printed for a video without them."""
    frames = library.frames_of(folder)
    left = sum(not f.get("note") for f in frames)
    parts, total = [], 0
    for name, look in (
        ("spoken", lambda close: _spoken(folder, frames, want, close)),
        ("on the screen", lambda close: _seen(frames, want, close)),
    ):
        hits = look(False)
        total += len(hits)
        parts.append(f"{name}: {len(hits)}" + (f", first {most} shown" if len(hits) > most else ""))
        parts += hits[:most]
        if not hits and close and (hits := look(True)):
            total += len(hits)
            parts.append(
                f"  but similar words, inside other words, or in two sentences: {len(hits)}"
                + (f", first {CLOSE} shown" if len(hits) > CLOSE else "")
            )
            parts += hits[:CLOSE]
    if left:
        parts.append(
            f"{left} of {len(frames)} images are not read yet, so something may be missing here: vidlens unread"
        )
    if total or left or not title:
        print("\n".join([f"{title}, in {folder}/" if title else f"in {folder}/", *parts]))
    return total
