"""Reading a clip: exact frame numbers and times, small pictures for measuring, full pictures for looking."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "vidlens-motion"


class ClipError(RuntimeError):
    pass


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL)


def replace_file(path: Path, data: bytes) -> None:
    """Whole or not at all, also when two commands write at the same time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}-")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(name, 0o644)
    os.replace(name, path)


@dataclass
class Clip:
    path: Path
    width: int
    height: int
    fps: float  # on average
    duration: float
    sound: bool
    times: np.ndarray = field(repr=False)  # when each frame is shown, in seconds from the start of the file
    uneven: bool = False
    lost: float = 0.0  # seconds that the file promises but does not hold

    def __len__(self) -> int:
        return len(self.times)

    def frame(self, seconds: float) -> int:
        """Number of the frame whose time is nearest."""
        k = int(np.clip(np.searchsorted(self.times, seconds), 1, max(1, len(self) - 1)))
        return k - int(k >= len(self) or seconds - self.times[k - 1] <= self.times[k] - seconds)

    def time(self, number: int) -> float:
        return float(self.times[min(max(number, 0), len(self) - 1)])

    def range(self, start: float, end: float) -> tuple[int, int]:
        """The frames of [start, end), half a frame of tolerance, as first and last + 1."""
        a, b = np.searchsorted(self.times, (start - 0.5 / self.fps, end - 0.5 / self.fps))
        return int(a), int(b)


@dataclass
class Frames:
    clip: Clip
    first: int  # number of the first frame in the file
    times: np.ndarray
    images: np.ndarray  # n, h, w, 3 (BGR)
    scale: float  # source pixels per picture pixel
    numbers: np.ndarray  # number of every frame in the file

    def __len__(self) -> int:
        return len(self.images)


def _times(path: Path, origin: float) -> np.ndarray:
    """The time of every frame. Frame numbers are places in this list, so they hold for uneven frame times too."""
    state = path.stat()
    key = hashlib.sha1(f"times|{path}|{state.st_size}|{state.st_mtime_ns}".encode()).hexdigest()[:16]
    kept = CACHE / f"{key}.times"
    if kept.is_file():
        return np.frombuffer(kept.read_bytes(), float)
    done = run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries", "packet=pts_time,dts_time,flags",
                "-of", "compact=p=0", str(path)])  # fmt: skip
    out = []
    for row in done.stdout.decode(errors="replace").splitlines():
        v = dict(part.split("=", 1) for part in row.split("|") if "=" in part)
        at = v.get("pts_time", "N/A")
        at = v.get("dts_time", "N/A") if at == "N/A" else at
        if at != "N/A" and not {"D", "C"} & set(v.get("flags", "")):  # cut away by the file itself, or damaged
            out.append(float(at))
    times = np.unique(np.array(out, float)) - origin
    replace_file(kept, times.tobytes())
    return times


def probe(path: str | Path) -> Clip:
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise ClipError(f"no such file: {path}")
    done = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height,avg_frame_rate,r_frame_rate,duration:stream_disposition=attached_pic"
            ":stream_side_data=rotation:format=duration,start_time",
            "-of",
            "json",
            str(path),
        ]
    )
    data = json.loads(done.stdout or b"{}")
    video = next(
        (
            s
            for s in data.get("streams", [])
            if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
        ),
        None,
    )
    if video is None:
        raise ClipError(f"no picture in {path.name}")
    w, h = video["width"], video["height"]
    if any(abs(int(s.get("rotation", 0))) % 180 == 90 for s in video.get("side_data_list", [])):
        w, h = h, w
    sound = any(s.get("codec_type") == "audio" for s in data["streams"])
    times = _times(path, float(data["format"].get("start_time", 0)))
    if not len(times):
        raise ClipError(
            f"{path.name} says nothing about the time of its frames; put it into a container first: ffmpeg -i IN -c copy OUT.mp4"
        )
    rate = [int(a) / max(1, int(b)) for a, b in (video[k].split("/") for k in ("avg_frame_rate", "r_frame_rate"))]
    gaps = np.diff(times)
    fps = 1 / float(gaps.mean()) if len(gaps) else rate[0] or rate[1] or 25.0
    if rate[0] and len(gaps) and abs(float(np.median(gaps)) * rate[0] - 1) < 0.05:
        fps = rate[0]  # the exact fraction, free of rounded times
    end = float(times[-1]) + 1 / fps
    promised = float(video.get("duration", 0) or 0) + float(times[0])
    lost = promised - end if promised - end > max(0.1, 3 / fps) else 0.0
    uneven = len(gaps) > 2 and float((np.abs(gaps * fps - 1) > 0.3).mean()) > 0.02
    return Clip(path, w, h, fps, end, sound, times, uneven, lost)


_SYNC = ["-fps_mode"]  # its name before ffmpeg 5.1 was -vsync


def decode(clip: Clip, first: int, last: int, width: int, box, take: Callable[[int, np.ndarray], None]):
    """Hands the frames first..last-1 to `take` one by one, exactly as the file holds them. Returns their numbers and the scale."""
    x, y, w, h = box or (0, 0, clip.width, clip.height)
    right, bottom = min(int(x + w), clip.width), min(int(y + h), clip.height)
    x, y = max(0, int(x)), max(0, int(y))
    w, h = (right - x) // 2 * 2, (bottom - y) // 2 * 2
    if w < 8 or h < 8:
        raise ClipError(f"the box is outside the picture ({clip.width}x{clip.height}) or too small")
    ow = max(2, min(width, w) // 2 * 2)
    oh = max(2, round(h * ow / w / 2) * 2)
    t, half = clip.times, 0.5 / clip.fps
    lead = max(0.0, (t[first - 1] + t[first]) / 2 if first else t[0] - half)
    stop = (t[last - 1] + t[last]) / 2 if last < len(t) else t[last - 1] + half
    crop = f"crop={w}:{h}:{x}:{y},scale={ow}:{oh}:flags=area,showinfo"
    for seek in dict.fromkeys((lead, max(0.0, lead - 15), 0.0)):  # some files (.ts) jump too far when asked for a time
        shown = _run_decoder(clip.path, seek, lead, stop, crop, (oh, ow, 3), last - first, take)
        numbers = np.array([clip.frame(v) for v in shown], int)
        if len(numbers) and numbers[0] == first:
            break
    if not len(numbers):
        raise ClipError(f"frames {first}-{last - 1} cannot be read; the file may be damaged")
    if numbers[0] != first or (np.diff(numbers) != 1).any():
        print(
            "warning: some frames in this span cannot be read; frame numbers after the gap may be off", file=sys.stderr
        )
    return numbers, w / ow


def _run_decoder(path: Path, seek: float, lead: float, stop: float, crop: str, shape, most: int, take) -> list[float]:
    """One run of ffmpeg from `seek` on, keeping what is shown in [lead, stop). Returns the times of the frames."""
    size, count = int(np.prod(shape)), 0
    trim = f"trim=start={lead - seek:.6f}," if lead > seek else ""
    with tempfile.TemporaryFile() as log:
        job = subprocess.Popen([
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "info", "-ss", f"{seek:.6f}", "-t", f"{stop - seek:.6f}", "-i", str(path),
            "-map", "0:V:0", "-an", "-vf", trim + crop, *_SYNC, "passthrough", "-pix_fmt", "bgr24", "-f", "rawvideo", "-",
        ], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=log)  # fmt: skip
        try:
            while len(data := job.stdout.read(size)) == size:
                if count < most:
                    take(count, np.frombuffer(data, np.uint8).reshape(shape))
                    count += 1
        finally:
            job.stdout.close()
            job.wait()
        log.seek(0)
        said = log.read().decode(errors="replace")
    if not count and _SYNC == ["-fps_mode"] and "fps_mode" in said:
        _SYNC[:] = ["-vsync"]
        return _run_decoder(path, seek, lead, stop, crop, shape, most, take)
    times = [float(s.split("pts_time:")[1].split()[0]) + seek for s in said.splitlines() if "pts_time:" in s]
    return times[:count]


def load(clip: Clip, first: int, last: int, width: int, box=None) -> Frames:
    """The frames first..last-1."""
    kept: list[np.ndarray] = []
    count = 0

    def take(i: int, im: np.ndarray) -> None:
        nonlocal count
        if not kept:
            kept.append(np.empty((last - first, *im.shape), np.uint8))
        kept[0][i] = im
        count = i + 1

    numbers, scale = decode(clip, first, last, width, box, take)
    return Frames(clip, int(numbers[0]), clip.times[numbers], kept[0][:count], scale, numbers)


def read(clip: Clip, start: float, end: float, width: int, box=None) -> Frames:
    """Every frame of [start, end) as the file holds it: nothing is dropped, doubled or resampled in time."""
    first, last = clip.range(start, end)
    if last <= first:
        raise ClipError(f"no frames between {start:.2f} s and {end:.2f} s")
    return load(clip, first, last, width, box)


def sound(clip: Clip, start: float, end: float, rate: int = 22050) -> np.ndarray:
    done = run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-ss",
            f"{start:.6f}",
            "-t",
            f"{end - start:.6f}",
            "-i",
            str(clip.path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(rate),
            "-f",
            "f32le",
            "-",
        ]
    )
    return np.frombuffer(done.stdout, np.float32)
