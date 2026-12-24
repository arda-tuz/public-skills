"""Command line. Results go to stdout and are short; progress goes to stderr."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import textwrap
from pathlib import Path

from . import closeup, library, media, report, search

SPEECH_REPO = "TheStageAI/thewhisper-large-v3-turbo"
PART = 40_000  # tokens of images that one agent reads; it opens some of those on the overviews too
RULES = """
Every image needs a note. Store about 15 at a time, blocks that start with the number of the frame:
  vidlens note {video} <<'EOF'
  012: ...
  014-020: -
  EOF
- Marked image: open it. Handwriting is copied in full, not summarised: every word, number and formula in its own
  language, formulas as LaTeX, and what is circled, underlined, crossed out or pointed at. (?) after what is unclear.
- Overview: open every image on it with a diagram, chart, table or code that belongs to the content. A photo or a scene
  can be described from the overview. The menus of a program, meeting tiles or plain text get "-".
- What is not plain writing starts with its kind and one sentence on what it shows, in the language spoken in the
  video, so that a search finds it, then follows as code:
  [diagram]  boxes and arrows, trees, circuits: Mermaid, with every box, arrow and label
  [chart]    a plot or a curve: axes with unit and range, then a Markdown table of the values; those read off with ≈.
             A sketch without values: the formula of each curve, its shape and the marked points, no invented numbers
  [table]    Markdown, every cell
  [code]     commands or source code, character by character
  [picture]  the sentence is enough
- Seen before: "[diagram] same as 053", and what is new. A diagram that grows over several frames gets its code once,
  complete, at its fullest frame; the others name that frame. A detail (cut-out): only what its frame lacks.
- Writing that is on the image but not in your note needs the number of the frame that has it: "rest as in 038". Without
  it a reader takes the page for complete. If no other frame has it, it belongs in this note.
- An unclear word is often spoken at that moment: look at the lines around the frame in {video}/timeline.md.
- Too small or unclear: vidlens look {video} f012 --scale 3 shows frame 012 enlarged from the video itself, with
  --crop x,y,w,h a part of the screen, and with a time instead of f012 any other moment, for example when a hand or
  a menu covers the writing. (?) is only for what stays unclear after that.
- Compare every number, sign, exponent and arrow with the image once more before you store it. Never guess.
  A remark of your own, such as a slip of the teacher, goes into (reader: ...).
"""


def _box(text: str) -> closeup.Box:
    try:
        x, y, w, h = (float(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("a crop is x,y,w,h as shares of the frame, e.g. 0.5,0,0.5,0.5") from None
    if min(x, y) < 0 or min(w, h) <= 0 or x + w > 1.001 or y + h > 1.001:
        raise argparse.ArgumentTypeError("crop values are shares between 0 and 1 and must stay inside the frame")
    return x, y, w, h


def _scale(text: str) -> float:
    if not re.fullmatch(r"\d*\.?\d+", text) or not 0.05 <= float(text) <= 8:
        raise argparse.ArgumentTypeError("a scale is a number from 0.05 to 8")
    return float(text)


def _time(text: str) -> float:
    try:
        return report.seconds(text)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from None


def _moment(text: str) -> float | str:
    return text[1:].zfill(3) if re.fullmatch(r"[fF]\d+", text) else _time(text)


def _span(video: media.Video, start: float, end: float) -> None:
    if not 0 <= start < end or start >= video.duration:
        raise media.MediaError(f"the span must lie inside 0 to {report.clock(video.duration)}")


def _probe(meta: dict) -> media.Video:
    if not Path(meta["file"]).exists():
        raise media.MediaError(f"{meta['file']} is gone; if it was moved, name the video by its new path")
    video = media.probe(Path(meta["file"]))
    if not video.width:
        raise media.MediaError("this recording has no picture")
    return video


def _stop(number: int, _) -> None:
    """Leave at once: worker threads and processes would otherwise finish their work first."""
    for folder in library.unfinished:
        shutil.rmtree(folder, ignore_errors=True)
    os._exit(128 + number)


def cmd_index(a) -> None:
    folder = library.index(a.video, a.lang, a.terms, a.out, a.force)
    print(f"{folder}\n")
    print((folder / "index.md").read_text())
    if left := [f for f in library.frames_of(folder) if not f.get("note")]:
        parts = -(-_cost(left) // PART)
        print(
            f"\nNOT FINISHED: {len(left)} images have to be read, one agent for each of these commands (see the skill):"
        )
        print("\n".join(f"  vidlens unread {shlex.quote(str(folder))} --part {i}/{parts}" for i in range(1, parts + 1)))


def cmd_look(a) -> None:
    folder, meta = library.find(a.video, need_result=False)
    video = _probe(meta)
    known = {f["id"]: f for f in library.frames_of(folder)} if library.result(folder) else {}
    for t in a.time:
        box = a.crop
        if isinstance(t, str):  # a frame stands for its exact moment and its part of the screen
            if t not in known:
                raise media.MediaError(f"there is no frame {t}")
            t, box = known[t]["t"], a.crop or known[t]["crop"]
        if t > video.duration:
            raise media.MediaError(f"{report.clock(t)} is after the end ({report.clock(video.duration)})")
        print(*closeup.look(video, folder / "look", [t], box, a.scale))


def cmd_sheet(a) -> None:
    folder, meta = library.find(a.video, need_result=False)
    video = _probe(meta)
    _span(video, a.start, a.end)
    print(closeup.sheet(video, folder / "look", a.start, min(a.end, video.duration), a.count))


def cmd_motion(a) -> None:
    folder, meta = library.find(a.video, need_result=False)
    video = _probe(meta)
    _span(video, a.start, a.end)
    r = closeup.motion(video, folder / "look", a.start, min(a.end, video.duration), a.crop, a.size)
    print(f"{r['folder']}/sprite.png\n{r['folder']}/timing.json")
    print(f"{r['distinct']} distinct of {r['source_frames']} frames at {r['fps']} fps, loop: {r['loop_ms'] or 'none'}"
          + (" ms" if r["loop_ms"] else ""))  # fmt: skip


def cmd_find(a) -> None:
    want = search.words(a.text)
    if not want:
        raise media.MediaError("nothing to look for")
    if a.video != "all":
        folder, meta = library.find(a.video)
        _current(meta)
        search.show(folder, want, a.max)
        return
    current = []
    for folder, meta in _library():
        if meta["version"] == library.VERSION:
            current.append((folder, meta["title"]))
        else:
            print(f"left out, made by an older vidlens: {meta['title']}")
    for close in (False, True):  # similar words only when no video has the words themselves
        if sum(search.show(folder, want, a.max, title, close) for folder, title in current):
            return
    print("nothing found in any video")


def _current(meta: dict) -> None:
    if meta["version"] != library.VERSION:
        raise media.MediaError(
            f"this result was made by an older vidlens; run: vidlens index {shlex.quote(meta['file'])}"
        )


def _cost(frames: list[dict]) -> int:
    """Tokens for reading these frames: the marked ones at full size, the others on overviews."""
    marked = [f for f in frames if f["look"]]
    return sum(media.tokens(*f["size"]) for f in marked) + closeup.overview_tokens(len(frames) - len(marked))


def _part(text: str) -> tuple[int, int]:
    if not (m := re.fullmatch(r"(\d+)/(\d+)", text)) or not 1 <= int(m[1]) <= int(m[2]):
        raise argparse.ArgumentTypeError("a part looks like 2/3")
    return int(m[1]), int(m[2])


def _share(frames: list[dict], part: int, parts: int) -> list[dict]:
    """One of several stretches with about the same cost; the same frames whatever has been read meanwhile."""
    total, done, out = _cost(frames), 0.0, []
    each = closeup.overview_tokens(1000) / 1000
    for f in frames:
        if part - 1 <= done * parts / total < part:
            out.append(f)
        done += media.tokens(*f["size"]) if f["look"] else each
    return out


def cmd_unread(a) -> None:
    folder, meta = library.find(a.video)
    _current(meta)
    frames = library.frames_of(folder)
    if a.part and frames:
        frames = _share(frames, *a.part)
    left = [f for f in frames if not f.get("note") and f["start"] < a.end and f["end"] > a.start]
    marked, others = [f for f in left if f["look"]], [f for f in left if not f["look"]]
    print(f"in {folder}/")
    if marked:
        print(f"open each of these {len(marked)} images; most hold handwriting, formulas or drawings:")
    for f in marked:
        detail = f" detail of {f['part_of']}" if f["part_of"] else ""
        print(f"FRAME {f['id']} [{report.clock(f['start'])}-{report.clock(f['end'])}]{detail} {f['file']}")
    if others:
        print(f"look through these overviews of {len(others)} images for diagrams, charts and pictures:")
    for path, part in closeup.overview(folder, others):
        print(f"{path.relative_to(folder)}: {' '.join(f['id'] for f in part)}")
    print(f"{len(left)} images to read, about {_cost(left)} tokens")
    if left:
        print(RULES.format(video=shlex.quote(str(folder))), end="")
    elif not a.part and json.loads((folder / "words.json").read_text()) and not meta["terms"]:
        print(report.TERMS)


def cmd_note(a) -> None:
    folder, meta = library.find(a.video)
    _current(meta)
    if a.frame:
        blocks = [f"{a.frame}: {a.text or sys.stdin.read()}"]
    else:
        blocks = re.split(r"(?m)^(?=(?:FRAME )?\d{3,}(?:-\d{3,})?:)", sys.stdin.read())
    notes = []
    for block in filter(str.strip, blocks):
        m = re.fullmatch(r"(?:FRAME )?(\d+)(?:-(\d+))?:(.*)", block, re.DOTALL)
        if not m or not m[3].strip():
            raise media.MediaError(f"not a note: {block.strip()[:60]!r}; use blocks '012: text' or '014-020: -'")
        head, _, rest = m[3].strip().partition("\n")
        notes.append((m[1].zfill(3), (m[2] or m[1]).zfill(3), f"{head}\n{textwrap.dedent(rest)}"))
    if not notes:
        raise media.MediaError("no note given; use: vidlens note VIDEO 012 'text', or blocks '012: text' on stdin")
    frames = library.add_notes(folder, notes)
    left = sum(not f.get("note") for f in frames)
    print(f"{len(notes)} notes stored in {folder / 'timeline.md'}; {left} of {len(frames)} images left to read")


def _library() -> list[tuple[Path, dict]]:
    """All results, the latest first."""
    files = sorted((library.HOME / "library").glob("*/meta.json"), key=lambda p: -p.stat().st_mtime)
    return [(p.parent, meta) for p in files if (meta := library.result(p.parent))]


def cmd_list(a) -> None:
    for folder, meta in _library():
        print(f"{report.clock(meta['seconds'])}  {meta['title'][:60]}  {folder}")


def cmd_setup(a) -> None:
    """Download the speech model and convert it for CTranslate2 (needs PyTorch once, in a throwaway environment)."""
    target = library.MODEL
    if (target / "model.bin").exists() and not a.force:
        print(f"ready: {target}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "uv", "run", "--no-project", "--python", "3.12", "--index", "https://download.pytorch.org/whl/cpu",
        "--with", "ctranslate2==4.9.4", "--with", "transformers>=4.50,<5", "--with", "torch==2.8.0+cpu",
        "--with", "numpy",
        "ct2-transformers-converter", "--model", a.source or SPEECH_REPO, "--output_dir", str(target),
        "--quantization", "int8_float16", "--copy_files", "tokenizer.json", "preprocessor_config.json", "--force",
    ]  # fmt: skip
    if subprocess.run(cmd, stdout=sys.stderr).returncode:
        raise media.MediaError("the model could not be converted")
    print(f"ready: {target}")


def main() -> None:
    p = argparse.ArgumentParser(
        prog="vidlens", description="Turn a video into a transcript and the frames that matter."
    )
    sub = p.add_subparsers(dest="command", required=True)

    def add(name: str, run, text: str) -> argparse.ArgumentParser:
        c = sub.add_parser(name, help=text, description=text)
        c.set_defaults(run=run)
        return c

    video = dict(help="video file, URL, or result folder")
    c = add("index", cmd_index, "process a video once; prints the result folder and its index.md")
    c.add_argument("video", help="video file or URL")
    c.add_argument("--lang", help="spoken language(s), e.g. tr or tr,en; detected per half minute when left out")
    c.add_argument("--terms", default="", help="rare spoken terms the model should expect, e.g. 'NOP, BBÇ, facade'")
    c.add_argument("--out", help="result folder (default: the library)")
    c.add_argument("--force", action="store_true", help="process again")
    c = add("look", cmd_look, "save single moments at full resolution")
    c.add_argument("video", **video)
    c.add_argument("time", nargs="+", type=_moment, help="12:34, seconds, or a frame such as f012")
    c.add_argument("--crop", type=_box, help="x,y,w,h as shares of the frame")
    c.add_argument("--scale", type=_scale, default=1.0, help="output size relative to the source; above 1 enlarges")
    c = add("sheet", cmd_sheet, "one contact sheet of a time span")
    c.add_argument("video", **video)
    c.add_argument("start", type=_time)
    c.add_argument("end", type=_time)
    c.add_argument("--count", type=int, default=16, help="number of moments, up to 36")
    c = add("motion", cmd_motion, "every distinct frame of a short span: PNGs, sprite sheet, timing")
    c.add_argument("video", **video)
    c.add_argument("start", type=_time)
    c.add_argument("end", type=_time)
    c.add_argument("--crop", type=_box, help="x,y,w,h as shares of the frame")
    c.add_argument("--size", type=int, default=480, help="longest side of the saved frames")
    c = add("unread", cmd_unread, "images that nobody has read yet: handwriting to open, the rest as overviews")
    c.add_argument("video", **video)
    c.add_argument("start", nargs="?", type=_time, default=0.0)
    c.add_argument("end", nargs="?", type=_time, default=float("inf"))
    c.add_argument("--part", type=_part, help="2/3: the second of three equal shares, for several agents")
    c = add("note", cmd_note, "store what you read from an image, so that it is never opened twice")
    c.add_argument("video", **video)
    c.add_argument("frame", nargs="?", help="012 or 014-020; without it, blocks '012: text' come from stdin")
    c.add_argument("text", nargs="?")
    c = add("find", cmd_find, "search speech, notes and printed screen text for all words, in any order, any case")
    c.add_argument("video", help="video file, URL, result folder, or all for every video processed so far")
    c.add_argument("text")
    c.add_argument("--max", type=int, default=30)
    add("list", cmd_list, "videos processed so far")
    c = add("setup", cmd_setup, "download and convert the speech model")
    c.add_argument("--source", help="local copy of the original model")
    c.add_argument("--force", action="store_true")
    a = p.parse_args()
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    try:
        a.run(a)
    except (media.MediaError, FileNotFoundError) as e:
        sys.exit(f"vidlens: {re.sub(chr(10) + '+', ' ', str(e))}")


if __name__ == "__main__":
    main()
