"""Turn words, frames and screen text into the files an agent reads.

index.md is the entry, timeline.md has speech and frames in order, screen.md has all that is on the screen as text.
"""

from __future__ import annotations

import re
import unicodedata
from itertools import groupby

from .media import Video, dubbed, tokens

LOOK = "(!) open the image"  # index.md explains it
NOTHING = "-"  # the note of an image that shows nothing beyond its printed text
KINDS = ("diagram", "chart", "table", "code", "picture")  # a note names them in brackets, so that they can be searched
DOUBT = 0.35  # words below this probability are marked with (?)
CAPTION = 200  # letters of screen text under a frame in the timeline; the rest is in screen.md


def clock(t: float) -> str:
    s = int(t)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60:02d}:{s % 60:02d}"


def seconds(text: str) -> float:
    """'83', '1:23', '1:02:03' or '1:23.5'."""
    if not re.fullmatch(r"(\d+:){0,2}\d+(\.\d+)?", text):
        raise ValueError(f"not a time: {text!r} (use seconds, mm:ss or h:mm:ss)")
    total = 0.0
    for part in text.split(":"):
        total = total * 60 + float(part)
    return total


TERMS = (
    "NOT FINISHED: the speech was recognised without knowing the terms of this video, so rare ones are often wrong; "
    'write 20 to 40 of them, see the skill, and run `vidlens index VIDEO --terms "..."` (repeats only the speech)'
)


def fold(text: str) -> str:
    """Case and accents removed, so that 'İŞLEMCİ', 'islemci' and 'işlemci' are the same."""
    text = text.replace("I", "i").replace("ı", "i").replace("İ", "i").lower()
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def lines_of(words: list[dict]) -> list[dict]:
    """Words joined into sentences."""
    out: list[dict] = []
    line: list[dict] = []

    def close() -> None:
        if line:
            text = "".join(w["text"] + ("(?)" if w["p"] < DOUBT and len(w["text"].strip()) > 2 else "") for w in line)
            out.append(dict(start=line[0]["start"], end=line[-1]["end"], text=text.strip()))
            line.clear()

    for w in words:
        if line:
            size = sum(len(x["text"]) for x in line)
            pause = w["start"] - line[-1]["end"]
            done = line[-1]["text"].rstrip().endswith((".", "?", "!", "…", "。", "？", "！"))
            if pause > 1.5 or (done and size > 60) or (size > 220 and (pause > 0.25 or size > 320)):
                close()
        line.append(w)
    close()
    return out


def note_of(frame: dict) -> str:
    """What an agent has read from the image, empty when it holds nothing new."""
    note = frame.get("note", "")
    return "" if note == NOTHING else note


def screen_text(frames: list[dict]) -> None:
    """Keep, per frame, what no earlier frame had, and the largest lines of that as its caption.

    A row that is mostly new is kept whole, so that the cells of a table stay together.
    """
    seen: set[str] = set()
    for f in frames:
        f["text"], new = [], []
        for _, cells in groupby(f.pop("lines", []), key=lambda line: line.row):
            row = list(cells)
            keys = [re.sub(r"\s", "", fold(line.text)) for line in row]  # `cd ..` is not `cd .`
            fresh = [line for line, key in zip(row, keys, strict=True) if key not in seen]
            seen.update(keys)
            new += [(line.text, line.height) for line in fresh]
            whole = sum(len(line.text) for line in fresh) > 0.3 * sum(len(line.text) for line in row)
            if fresh:
                f["text"].append(" | ".join(line.text for line in (row if whole else fresh)))
        shown, room = set(), CAPTION
        for i in sorted(range(len(new)), key=lambda i: -new[i][1]):  # headings before small print
            if len(new[i][0]) <= room:
                shown.add(i)
                room -= len(new[i][0])
        f["caption"], f["more"] = [new[i][0] for i in sorted(shown)], len(new) - len(shown)


def on_screen(frames: list[dict], t: float) -> dict | None:
    """The frame that shows what was on the screen at a moment; a whole one rather than a detail."""
    showing = [f for f in frames if any(a <= t <= b for a, b in [(f["start"], f["end"]), *f["again"]])]
    return max(showing, key=lambda f: (not f["part_of"], f["start"] <= t <= f["end"], f["start"]), default=None)


def _windows(frame: dict, least: float = 8.0) -> list[tuple[float, float]]:
    """Later or earlier times at which the same content was on screen, short glimpses left out."""
    joined: list[list[float]] = []
    for a, b in frame["again"]:
        if joined and a - joined[-1][1] < 3:
            joined[-1][1] = max(b, joined[-1][1])
        else:
            joined.append([a, b])
    return [(a, b) for a, b in joined if b - a >= least]


def timeline(video: Video, words: list[dict], frames: list[dict]) -> str:
    events: list[tuple[float, int, str]] = []
    for c in video.chapters:
        events.append((c["start"], 0, f"\n## {clock(c['start'])} {c['title']}\n"))
    for f in frames:
        again = _windows(f)
        head = f"\n**[{clock(f['start'])}-{clock(f['end'])}] FRAME {f['id']}** `{f['file']}`"
        if f["part_of"]:
            head += f" (detail: where the screen differs from FRAME {f['part_of']})"
        elif f["kind"] == "glimpse":
            head += " (only passed by)"
        elif f["kind"] == "screen" and f["t"] - f["start"] > 5:
            head += f" (built up on screen, complete at {clock(f['t'])})"
        if f["look"] and not f.get("note"):
            head += f"\n{LOOK}"
        if f["caption"]:
            head += "\n> " + " | ".join(f["caption"]) + (f" (+{f['more']} in screen.md)" if f["more"] else "")
        if note := note_of(f):
            head += "\n" + "\n".join(f"= {line}" for line in note.split("\n"))
        events.append((f["start"], 1, head + "\n"))
        for a, b in again:
            events.append((a, 1, f"\n**[{clock(a)}-{clock(b)}] screen shows FRAME {f['id']}** (in part or in full)\n"))
    # A sentence sorts by its middle, so a frame that appears during a sentence goes to the nearer end of it.
    for line in lines_of(words):
        events.append(((line["start"] + line["end"]) / 2, 2, f"[{clock(line['start'])}] {line['text']}"))
    events.sort(key=lambda e: (e[0], e[1]))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(e[2] for e in events)).strip() + "\n"


def screen(frames: list[dict]) -> str:
    """All printed text, every line at the first frame that shows it, and what was read from the images."""
    out = []
    for f in frames:
        note = note_of(f)
        if f["text"] or note:
            out.append(f"## FRAME {f['id']} [{clock(f['start'])}-{clock(f['end'])}] `{f['file']}`")
            out += [*f["text"], *(f"= {line}" for line in note.split("\n") if note), ""]
    return "\n".join(out)


def index(video: Video, meta: dict, words: list[dict], frames: list[dict], body: str) -> str:
    cost = sum(tokens(*f["size"]) for f in frames)
    text = screen(frames)
    left = [f for f in frames if not f.get("note")]
    if left:
        reading = f"- NOT FINISHED: {len(left)} images are not read yet, {sum(f['look'] for f in left)} of them "
        reading += (
            "marked for handwriting, formulas or drawings; until then no search finds what they show (`vidlens unread`)"
        )
    else:
        kinds = [(sum(f"[{k}]" in note_of(f) for f in frames), k) for k in KINDS]
        reading = "- all images are read; what they show stands after `=` and `vidlens find` searches it"
        if found := [f"{n} [{k}]" for n, k in kinds if n]:
            reading += f"; frames with {', '.join(found)}: `vidlens find VIDEO '[chart]'` lists them"
    doubts = [f["id"] for f in frames if re.search(r"\?\)", note_of(f))]  # also "(2 bit ?)"
    langs = ", ".join(f"{k} {v:.0%}" for k, v in meta["languages"].items()) or "no speech"
    tracks = "only the first is transcribed: " + ", ".join(video.audio) if dubbed(video) else "transcribed together"
    size = f"{video.width}x{video.height}" if video.width else "sound only"
    out = [
        f"# {meta['title']}",
        "",
        f"- source: `{meta['source']}`",
        *([f"- problem: {meta['problem']}"] if meta["problem"] else []),
        *([f"- {len(video.audio)} audio tracks, {tracks}"] if len(video.audio) > 1 else []),
        f"- length {clock(video.duration)}, {size}, languages: {langs}",
        f"- `timeline.md`: {len(words)} spoken words, about {len(body) // 3} tokens, {body.count(chr(10)) + 1} lines",
        f"- `screen.md`: everything on the screen as text, about {len(text) // 3} tokens; to be searched, not read",
        f"- `frames/`: {len(frames)} images, about {cost} tokens if you open all of them",
        *([reading] if frames else []),
        *([f"- {TERMS}"] if words and frames and not left and not meta["terms"] else []),
        *([f"- the reader was unsure of something in frames {' '.join(doubts)}: `(?)` in the note"] if doubts else []),
        "",
        "`timeline.md` holds the transcript with every frame at the moment its content began to appear. A screen",
        "frame is the fullest state of that content, taken just before it was erased, replaced or scrolled away, so",
        "it also shows what was written later in its time span. A detail is a cut-out: a circle around a formula, a",
        "brief note, a chat message; the frame it names shows the rest. `screen shows FRAME X` means that what is on",
        "the screen is in FRAME X, which may come earlier or later here: no other image is needed. `>` is printed",
        "text that is new on this frame, largest letters first when it is cut; `=` is what an agent has read from the",
        "image: handwriting, a [diagram] as Mermaid, a [chart] as a table of its values, a [table], [code], or what a",
        "[picture] shows. `(!) open the image` means that there is handwriting, a formula or a drawing that nobody has",
        "read yet. `only passed by`: a page that was shown for a moment while scrolling; `vidlens sheet` shows what",
        "stood above and below it.",
        "`(?)` marks a word the speech model was unsure of; correct spoken technical terms from the frames. In a `=`",
        "line it is a doubt of the reader; `vidlens look VIDEO f012 --scale 2` enlarges frame 012 from the video.",
        "",
        "## Outline",
        "",
    ]
    rows = body.split("\n")
    marks = [(c["start"], c["title"]) for c in video.chapters]
    if len(marks) < 3:
        step = max(120, round(video.duration / 20 / 60) * 60)
        marks = [(t, "") for t in range(0, int(video.duration), step)]
    for k, (t, title) in enumerate(marks):
        until = marks[k + 1][0] if k + 1 < len(marks) else video.duration + 1
        shown = [f["id"] for f in frames if t <= f["start"] < until]
        first = next(
            (i for i, r in enumerate(rows) if (m := re.match(r"(?:\*\*)?\[([\d:]+)", r)) and seconds(m[1]) >= int(t)),
            None,
        )
        if first is None:
            continue
        if not title:
            spoken = next((r for r in rows[first:] if re.match(r"\[[\d:]+\] ", r)), "")
            title = "..." + spoken.split("] ", 1)[-1][:90]
        span = f", frames {shown[0]}-{shown[-1]}" if len(shown) > 1 else f", frame {shown[0]}" if shown else ""
        out.append(f"- {clock(t)} (line {first + 1}{span}) {title}")
    return "\n".join(out) + "\n"
