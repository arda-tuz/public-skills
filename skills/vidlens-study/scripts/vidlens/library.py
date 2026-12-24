"""Where results live, and the one job that produces them."""

from __future__ import annotations

import fcntl
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from . import asr, media, ocr, report, visual

HOME = Path(os.environ.get("VIDLENS_HOME", Path.home() / ".local/share/vidlens"))
MODEL = HOME / "models" / "thewhisper-large-v3-turbo-ct2"
VERSION = 7  # raise it when results change, so that old ones are made again
WHOLE = (0.0, 0.0, 1.0, 1.0)
PAGE = 400  # letters that make a shot a page to read
PARTS = ("meta.json", "index.md", "timeline.md", "screen.md", "words.json", "frames.json", "frames")

unfinished: list[Path] = []  # folders to remove when the program is stopped


def say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _key(path: Path) -> str:
    """Name plus a fingerprint of the content: size, first, middle and last megabyte."""
    size = path.stat().st_size
    digest = hashlib.sha256(str(size).encode())
    with path.open("rb") as f:
        for at in (0, size // 2, max(0, size - 2**20)):
            f.seek(at)
            digest.update(f.read(2**20))
    name = re.sub(r"[^a-z0-9]+", "-", report.fold(path.stem)).strip("-")[:50] or "video"
    return f"{name}-{digest.hexdigest()[:8]}"


def find(target: str, need_result: bool = True) -> tuple[Path, dict]:
    """The result folder for a folder, a video file or a URL that was indexed before.

    Without `need_result` a video file that is not indexed is fine too: its pictures can be looked at anyway.
    """
    path = Path(target).expanduser()
    if result(path):
        folder = path
    elif path.is_file():
        folder = HOME / "library" / _key(path)
    else:
        known = _urls().get(target)
        folder = HOME / "library" / _key(Path(known)) if known and Path(known).exists() else path
    meta = result(folder)
    if not meta and path.is_file() and not need_result:
        meta = {}
    if meta is None:
        raise media.MediaError(f"{target} is not indexed yet; run: vidlens index {shlex.quote(target)}")
    if path.is_file():  # it may have been moved since
        meta["file"] = str(path.resolve())
    return folder.resolve(), meta


def _urls() -> dict[str, str]:
    file = HOME / "urls.json"
    return json.loads(file.read_text()) if file.exists() else {}


def _source(target: str) -> tuple[Path, str]:
    if not re.match(r"https?://", target):
        path = Path(target).expanduser().resolve()
        if known := result(path):  # a result folder stands for its video
            path = Path(known["file"])
        if not path.is_file():
            raise media.MediaError(f"no such file: {path}")
        return path, known["source"] if known else str(path)
    urls = _urls()
    if target in urls and Path(urls[target]).exists():
        return Path(urls[target]), target
    say("downloading ...")
    path = media.download(target, HOME / "downloads")
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / "urls.json").write_text(json.dumps(_urls() | {target: str(path)}, indent=1))
    return path, target


def _speech(video: media.Video, language: str | None, terms: str) -> dict:
    if not (MODEL / "model.bin").exists():
        raise media.MediaError("the speech model is missing; run: vidlens setup")
    started = time.time()
    audio = media.audio_pcm(video)
    heard = asr.Transcriber(str(MODEL)).transcribe(audio, language, terms)
    words = asr.words_to_dicts(heard["words"])
    say(f"speech: {len(words)} words in {time.time() - started:.0f} s")
    total = sum(heard["languages"].values()) or 1
    return dict(words=words, languages={k: round(v / total, 2) for k, v in heard["languages"].items()})


def _read(frames: list[dict], jobs: list[tuple]) -> None:
    pages = ocr.read_frames([j[1] for j in jobs])
    marks = ocr.unread_images(pages, [f["kind"] == "shot" for f in frames])
    for f, page, look in zip(frames, pages, marks, strict=True):
        f["lines"], f["look"] = page.lines, look


def _pictures(video: media.Video, folder: Path) -> list[dict]:
    started = time.time()
    picks = visual.select(video)
    say(f"frames: {len(picks)} chosen in {time.time() - started:.0f} s")
    (folder / "frames").mkdir()
    frames, jobs = [], []
    names = {id(p): f"{i:03d}" for i, p in enumerate(picks, 1)}
    for i, p in enumerate(picks, 1):
        name = f"frames/{i:03d}.jpg"
        scale = visual.scale_for(p, video)
        jobs.append((p.t, folder / name, p.crop, scale))
        frames.append(
            dict(
                id=f"{i:03d}", file=name, t=round(p.t, 2), start=round(p.start, 2), end=round(p.end, 2), kind=p.kind,
                again=[(round(a, 1), round(b, 1)) for a, b in p.again], crop=p.crop and [round(c, 4) for c in p.crop],
                part_of=p.part_of and names[id(p.part_of)], size=media.output_size(video, p.crop, scale),
            )
        )  # fmt: skip
    media.grab(video, jobs)
    started = time.time()
    _read(frames, jobs)
    # Footage is saved small, but a shot full of print, such as code in an edited video, has to be readable.
    letters = [sum(len(line.text) for line in f["lines"]) for f in frames]
    pages = [i for i, f in enumerate(frames) if f["kind"] == "shot" and letters[i] >= PAGE]
    if pages:
        for i in pages:
            jobs[i] = (*jobs[i][:3], min(1.0, 1280 / video.width))
            frames[i]["size"] = media.output_size(video, None, jobs[i][3])
        media.grab(video, [jobs[i] for i in pages])
        _read([frames[i] for i in pages], [jobs[i] for i in pages])
    marked = sum(f["look"] for f in frames)
    say(f"screen text: {time.time() - started:.0f} s, {marked} frames with writing that only the image shows")
    return frames


def result(folder: Path) -> dict | None:
    """The meta data of a result folder, or None when the folder is something else."""
    try:
        meta = json.loads((folder / "meta.json").read_text())
    except (OSError, ValueError):
        return None
    return meta if isinstance(meta, dict) and {"version", "source", "file", "key"} <= meta.keys() else None


def _clear_leftovers(folder: Path) -> None:
    """Remove the working folders of runs that were killed."""
    for old in folder.parent.glob(glob.escape(folder.name) + ".tmp*"):
        pid = old.name.rpartition(".tmp")[2]
        if pid.isdigit() and not Path(f"/proc/{pid}").exists():
            shutil.rmtree(old, ignore_errors=True)


def index(
    target: str, language: str | None = None, terms: str = "", out: str | None = None, force: bool = False
) -> Path:
    path, source = _source(target)
    if result(Path(target).expanduser()):
        out = out or target
    if language:
        language = ",".join(asr.languages(language))
    key = _key(path)
    folder = Path(out).expanduser().resolve() if out else HOME / "library" / key
    old = result(folder)
    if out and not old and folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise media.MediaError(f"{folder} exists and is not a vidlens result; choose another --out")
    if out and old and old["key"] != key and not force:
        raise media.MediaError(f"{folder} holds the result of {old['file']}; choose another --out, or add --force")
    if old and old["key"] == key:  # what was once found out about the speech stays when the video is processed again
        language, terms = language or old["language"], terms or old["terms"]
    current = old and old["version"] == VERSION and old["key"] == key and not force
    if current and (not language or old["language"] == language) and (not terms or old["terms"] == terms):
        return folder
    video = media.probe(path)
    if not video.audio and not video.width:
        raise media.MediaError(f"{path} has neither audio nor video")
    _clear_leftovers(folder)
    work = folder.with_name(folder.name + f".tmp{os.getpid()}")
    work.mkdir(parents=True)
    unfinished.append(work)
    started = time.time()
    try:
        # The speech model works on the GPU and the frame selection on the CPU, so they do not wait for each other.
        with ThreadPoolExecutor(2) as pool:
            speech = pool.submit(_speech, video, language, terms) if video.audio else None
            if current:  # only the speech options are new
                shutil.copytree(folder / "frames", work / "frames")
                frames = json.loads((folder / "frames.json").read_text())
            else:
                pictures = pool.submit(_pictures, video, work) if video.width else None
            heard = speech.result() if speech else dict(words=[], languages={})
            problem = ""
            if not current:
                try:
                    frames = pictures.result() if pictures else []
                except media.MediaError as e:
                    if not heard["words"]:
                        raise
                    frames, problem = [], str(e)
                    say(f"warning: no frames: {problem}")
                report.screen_text(frames)
        meta = dict(
            version=VERSION, key=key, title=video.title or path.stem, source=source, file=str(path),
            seconds=round(video.duration, 1), language=language, terms=terms, languages=heard["languages"],
            problem=problem, took=round(time.time() - started, 1), video=asdict(video) | dict(path=str(path)),
        )  # fmt: skip
        (work / "frames").mkdir(exist_ok=True)
        (work / "words.json").write_text(json.dumps(heard["words"], ensure_ascii=False))
        (work / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
        folder.mkdir(exist_ok=True)
        with _only_one(folder):  # an agent may have added notes in the meantime
            _keep_notes(folder, key, frames)
            (work / "frames.json").write_text(json.dumps(frames, ensure_ascii=False, indent=1))
            _write_pages(work, meta, heard["words"], frames)
            # Only what an earlier run made is replaced; meta.json goes first and comes last, so a result is never
            # half new.
            for name in PARTS:
                shutil.rmtree(folder / name) if (folder / name).is_dir() else (folder / name).unlink(missing_ok=True)
            for name in reversed(PARTS):
                (work / name).rename(folder / name)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        unfinished.remove(work)
    say(f"done in {meta['took']:.0f} s ({video.duration / max(meta['took'], 0.1):.0f}x real time)")
    return folder


def _write_pages(folder: Path, meta: dict, words: list[dict], frames: list[dict]) -> None:
    """The files an agent reads, made from the data files alone."""
    video = media.Video(**meta["video"])
    body = report.timeline(video, words, frames)
    pages = {
        "timeline.md": body,
        "screen.md": report.screen(frames),
        "index.md": report.index(video, meta, words, frames, body),
    }
    for name, text in pages.items():
        new = folder / f".{name}.new"
        new.write_text(text)
        new.replace(folder / name)


@contextmanager
def _only_one(folder: Path) -> Iterator[None]:
    """Several agents may add their notes at the same time, also while the video is processed again."""
    with (folder / ".lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def frames_of(folder: Path) -> list[dict]:
    return json.loads((folder / "frames.json").read_text())


def _apart(a: list[float] | None, b: list[float] | None) -> float:
    return max(abs(x - y) for x, y in zip(a or WHOLE, b or WHOLE, strict=True))


def _keep_notes(folder: Path, key: str, frames: list[dict]) -> None:
    """What an agent has read from an image stays when the video is processed again and yields the same image."""
    old = result(folder)
    if not old or old["key"] != key:
        return
    before = frames_of(folder)
    now = {}  # the old number of a frame and its new one
    for f in frames:
        same = [g for g in before if abs(g["t"] - f["t"]) <= 1 and _apart(g["crop"], f["crop"]) < 0.05]
        if same:
            now[min(same, key=lambda g: abs(g["t"] - f["t"]))["id"]] = f["id"]
    new = {f["id"]: f for f in frames}
    known = {g["id"] for g in before}
    for g in before:
        # Notes name other frames ("same as 053"). When such a number stands for another image now, or only seems to
        # be one ("100 times"), it is safer to have the image read again than to mend the text.
        named = set(re.findall(r"(?<!\d)\d{3}(?!\d)", g.get("note", ""))) & known
        if g.get("note") and g["id"] in now and all(now.get(i) == i for i in named):
            new[now[g["id"]]]["note"] = g["note"]


def add_notes(folder: Path, notes: list[tuple[str, str, str]]) -> list[dict]:
    """Store what an agent has read from images and make the pages again; returns all frames.

    A note is the first and the last frame it is for, and the text.
    """
    with _only_one(folder):
        frames = frames_of(folder)
        known = {f["id"]: f for f in frames}
        if wrong := [i for first, last, _ in notes for i in dict.fromkeys((first, last)) if i not in known]:
            raise media.MediaError(f"no such frame: {', '.join(wrong)} (frames are 001 to {frames[-1]['id']})")
        for first, last, text in notes:
            for f in frames[int(first) - 1 : int(last)]:
                # "Nothing on 010-030" was said after a look at an overview, which is not enough for handwriting.
                if first == last or not (f["look"] or f.get("note")):
                    f["note"] = text.strip()
        new = folder / ".frames.json.new"
        new.write_text(json.dumps(frames, ensure_ascii=False, indent=1))
        new.replace(folder / "frames.json")
        _write_pages(folder, result(folder), json.loads((folder / "words.json").read_text()), frames)
    return frames
