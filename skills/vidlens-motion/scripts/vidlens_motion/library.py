"""One folder per clip that keeps what was measured, always tied to the video: the video itself is never copied, changed or deleted."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

from .clip import Clip, ClipError, probe, replace_file

HOME = Path(os.environ.get("VIDLENS_MOTION_HOME", Path.home() / ".local/share/vidlens-motion"))
STUDY = Path(os.environ.get("VIDLENS_HOME", Path.home() / ".local/share/vidlens"))


@contextlib.contextmanager
def alone(folder: Path):
    """Commands on the same clip may run at the same time: only one of them changes the kept results at a time."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _urls(home: Path) -> dict[str, str]:
    file = home / "urls.json"
    return json.loads(file.read_text()) if file.exists() else {}


def locate(target: str) -> tuple[Path, str]:
    """The video file and what the user calls it: a path, a web address (fetched once and kept) or a result folder."""
    if re.match(r"https?://", target):
        for home in (HOME, STUDY):  # vidlens-study may have fetched it already
            if (known := _urls(home).get(target)) and Path(known).exists():
                return Path(known), target
        folder = HOME / "downloads"
        folder.mkdir(parents=True, exist_ok=True)
        print("downloading ...", file=sys.stderr)
        # YouTube answers 403 when yt-dlp has no JavaScript runtime to solve its riddle
        runtimes = [v for r in ("deno", "node", "bun") if shutil.which(r) for v in ("--js-runtimes", r)]
        done = subprocess.run(
            [
                sys.executable, "-m", "yt_dlp", *runtimes, "--no-playlist", "--quiet", "--no-warnings", "--no-simulate", "-S", "res:2160,fps,vcodec:h264",
                "--merge-output-format", "mp4", "-o", str(folder / f"%(id)s-{hashlib.sha256(target.encode()).hexdigest()[:8]}.%(ext)s"), "--print", "after_move:filepath", "--", target,
            ], capture_output=True, text=True,
        )  # fmt: skip
        lines = done.stdout.strip().splitlines()
        if done.returncode or not lines:
            raise ClipError(f"download failed: {done.stderr.strip()[-400:]}")
        with alone(HOME):
            replace_file(HOME / "urls.json", json.dumps(_urls(HOME) | {target: lines[-1]}, indent=1).encode())
        return Path(lines[-1]), target
    path = Path(target).expanduser().resolve()
    if (path / "motion.json").is_file():
        known = json.loads((path / "motion.json").read_text())
        if not Path(known["file"]).is_file():
            raise ClipError(f"the video of these results is no longer at {known['file']}; give its new path instead")
        return Path(known["file"]), known["source"]
    if not path.is_file():
        raise ClipError(f"no such file: {path}")
    return path, str(path)


def _key(path: Path) -> str:
    """Name and content, so that a moved video finds its results again."""
    size = path.stat().st_size
    digest = hashlib.sha256(str(size).encode())
    with path.open("rb") as f:
        for at in (0, size // 2, max(0, size - 2**20)):
            f.seek(at)
            digest.update(f.read(2**20))
    plain = unicodedata.normalize("NFKD", path.stem.replace("\u0131", "i")).encode("ascii", "ignore").decode().lower()
    return f"{re.sub(r'[^a-z0-9]+', '-', plain).strip('-')[:50] or 'clip'}-{digest.hexdigest()[:8]}"


class Record:
    """motion.md for reading, motion.json for programs, pictures and tables beside them."""

    def __init__(self, target: str, out: Path | None = None):
        path, self.source = locate(target)
        self.clip: Clip = probe(path)
        self.key = _key(path)
        self.folder = out.expanduser().resolve() if out else HOME / "library" / self.key
        self.file = self.folder / "motion.json"
        old = self._old()
        if old and old.get("key", self.key) != self.key:
            raise ClipError(f"{self.folder} holds the results of another video ({old['file']}); choose another folder")
        self.results: dict[str, dict] = old.get("results", {})

    def _old(self) -> dict:
        return json.loads(self.file.read_text()) if self.file.is_file() else {}

    def path(self, name: str) -> Path:
        if not self.file.is_file():  # from the first picture on, the folder says which video it belongs to
            with alone(self.folder):
                if not self.file.is_file():
                    self._write()
        return self.folder / name

    def keep(self, title: str, lines: list[str], data: dict | None = None) -> None:
        with alone(self.folder):
            # another command may have added something since this one began
            self.results = self._old().get("results", {}) | {title: dict(text=lines, data=data or {})}
            self._write()

    def _write(self) -> None:
        c = self.clip
        head = dict(
            source=self.source, file=str(c.path), key=self.key, width=c.width, height=c.height, fps=c.fps,
            uneven=c.uneven, seconds=c.duration, frames=len(c),
        )  # fmt: skip
        when = (
            "frame times are UNEVEN, so take the seconds from the lines below and not from the frame number"
            if c.uneven
            else f"frame n is shown at n / {c.fps:.4g} s"
        )
        text = [
            f"# {c.path.name}",
            "",
            f"- source video: `{self.source}`" + ("" if self.source == str(c.path) else f", file `{c.path}`"),
            f"- {c.width}x{c.height}, {c.fps:.4g} fps, {c.duration:.2f} s, frames 0-{len(c) - 1}; {when}; positions are pixels of the video, y points down",
            "- the video stays the reference: anything not found here is one command away (`vidlens-motion frames | track | measure | slice`)",
            f"- the same results for programs: `{self.folder / 'motion.json'}`",
        ]
        for name, r in self.results.items():
            text += ["", f"## {name}", "", "```text", *r["text"], "```"]
        full = json.dumps(head | dict(results=self.results), indent=1, default=float)
        replace_file(self.file, full.encode())
        replace_file(self.folder / "motion.md", ("\n".join(text) + "\n").encode())
