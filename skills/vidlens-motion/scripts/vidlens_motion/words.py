"""What people say and write about the clip: speech, text on screen, and the page the video comes from.

How something was made, which repository or tool was used, is told there and can not be seen in any frame.
Speech and screen text come from the skill vidlens-study, which keeps them for every video it has processed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from .clip import Clip
from .library import STUDY

MISSING = "SPEECH not read: install the skill vidlens-study (command `vidlens`), it writes down what is said"


def start(clip: Clip) -> subprocess.Popen | None:
    """Runs beside the measuring; a video that was processed before answers at once."""
    if not clip.sound or not shutil.which("vidlens"):
        return None
    return subprocess.Popen(
        ["vidlens", "index", str(clip.path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )


def finish(
    job: subprocess.Popen | None, clip: Clip, start: float, end: float, folder: Path, key: str
) -> tuple[list[str], dict]:
    if not clip.sound:
        return [], {}
    if job is None:
        return [MISSING], {}
    out, problem = job.communicate()
    study = next(
        (STUDY / "library").glob(f"*-{key.rpartition('-')[2]}/words.json"), None
    )  # both skills name by content
    if job.returncode or study is None:
        return [f"SPEECH failed: {(problem or out).strip()[-200:]}"], {}
    study = study.parent
    lines = _lines(json.loads((study / "words.json").read_text()), clip)
    if not lines:
        return ["SPEECH none"], {}
    count = sum(len(o["text"].split()) for o in lines)
    file = folder / "speech.md"
    file.write_text("\n".join(["frames: words", *(f"{o['start']}-{o['end']}: {o['text']}" for o in lines)]) + "\n")
    here = [o for o in lines if o["end"] >= clip.frame(start) and o["start"] <= clip.frame(end)]
    shown = lines if count <= 300 else here
    text = [f"SPEECH in the whole video: {count} words, {file} (text on screen: {study / 'screen.md'})"]
    text += [f"  {o['start']}-{o['end']}: {o['text']}" for o in shown]
    if len(shown) < len(lines):
        text.append(
            f"  ... {'only' if shown else 'nothing in'} this span; read the file for how it was made, names, tools and links"
        )
    return text, dict(speech=here, speech_file=str(file), study=str(study))


def _lines(words: list[dict], clip: Clip) -> list[dict]:
    if len({w["text"].strip(" .,!?").lower() for w in words}) < 3:
        return []  # one word again and again is what the speech model hears in music
    parts: list[list[dict]] = []
    for w in words:
        if not parts or w["start"] - parts[-1][-1]["end"] > 0.7 or len(parts[-1]) >= 14:
            parts.append([])
        parts[-1].append(w)
    return [
        dict(start=clip.frame(p[0]["start"]), end=clip.frame(p[-1]["end"]), text="".join(w["text"] for w in p).strip())
        for p in parts
    ]


def page(url: str, kept: Path) -> dict:
    """Title, author and description of a web video: links to code and tools often stand only there."""
    if kept.is_file():
        return json.loads(kept.read_text())
    done = subprocess.run(
        [
            sys.executable, "-m", "yt_dlp", "--no-playlist", "--quiet", "--no-warnings", "--skip-download",
            "--print", "%(.{title,uploader,upload_date,description,webpage_url})j", "--", url,
        ], capture_output=True, text=True,
    )  # fmt: skip
    if done.returncode or not done.stdout.strip():
        return {}
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(done.stdout.strip().splitlines()[0])
    return json.loads(kept.read_text())
