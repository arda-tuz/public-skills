"""Everything that touches ffmpeg and yt-dlp: probing, decoding, frame export, downloading."""

from __future__ import annotations

import ctypes
import hashlib
import json
import math
import shutil
import signal
import subprocess
import sys
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error"]
NVDEC_CODECS = {"h264", "hevc", "vp9", "vp8", "mpeg2video", "mpeg4", "vc1"}


class MediaError(RuntimeError):
    pass


def die_with_parent() -> None:
    """For worker processes on Linux: end when the main process ends, however it ends."""
    if sys.platform == "linux":
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)


@dataclass
class Video:
    path: Path
    duration: float
    width: int
    height: int
    fps: float
    codec: str
    audio: list[str]  # language tag of every audio track
    title: str = ""
    chapters: list[dict] = field(default_factory=list)


def _ratio(text: str) -> float:
    num, _, den = text.partition("/")
    return float(num) / float(den or 1) if float(den or 1) else 0.0


def probe(path: Path) -> Video:
    cmd = ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-show_chapters", "-of", "json", str(path)]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise MediaError(f"cannot read {path}: {done.stderr.strip()[-300:]}")
    data = json.loads(done.stdout)
    pictures = [s for s in data["streams"] if s["codec_type"] == "video" and not s["disposition"].get("attached_pic")]
    v = pictures[0] if pictures else {}
    chapters = [
        dict(start=float(c["start_time"]), title=c.get("tags", {}).get("title", "")) for c in data.get("chapters", [])
    ]
    width, height = v.get("width", 0), v.get("height", 0)
    if any(abs(s.get("rotation", 0)) % 180 == 90 for s in v.get("side_data_list", [])):
        width, height = height, width
    return Video(
        path=path,
        duration=float(data["format"].get("duration") or v.get("duration") or 0),
        width=width,
        height=height,
        fps=_ratio(v.get("avg_frame_rate", "0/1")),
        codec=v.get("codec_name", ""),
        audio=[s.get("tags", {}).get("language", "und") for s in data["streams"] if s["codec_type"] == "audio"],
        title=data["format"].get("tags", {}).get("title", ""),
        chapters=chapters,
    )


def dubbed(video: Video) -> bool:
    """Several audio tracks with different languages are translations of each other, not parts of one recording."""
    return len(set(video.audio) - {"und"}) > 1


def audio_pcm(video: Video, rate: int = 16_000) -> np.ndarray:
    """The sound as mono samples that start at time 0 of the video.

    Tracks may begin late, and screen recorders put microphone and computer sound on separate ones; these are mixed.
    """
    tracks = 1 if dubbed(video) else len(video.audio)
    chains = [
        f"[0:a:{i}]aresample={rate}:async=1:first_pts=0,aformat=channel_layouts=mono[a{i}]" for i in range(tracks)
    ]
    joined = "".join(f"[a{i}]" for i in range(tracks))
    graph = ";".join([*chains, f"{joined}amix=inputs={tracks}:duration=longest:normalize=0[out]"])
    cmd = [*FFMPEG, "-i", str(video.path), "-filter_complex", graph, "-map", "[out]", "-f", "f32le", "-"]
    done = subprocess.run(cmd, capture_output=True)
    if done.returncode and not done.stdout:
        raise MediaError(f"cannot decode the audio of {video.path}: {done.stderr.decode()[-300:]}")
    return np.frombuffer(done.stdout, np.float32)


def gray_size(video: Video, width: int) -> tuple[int, int]:
    width = min(width, video.width) // 2 * 2
    return width, round(video.height * width / video.width / 2) * 2


def _seek(t: float) -> list[str]:
    """Start decoding at the key frame before t. The time stamps stay relative to t, so earlier frames are negative."""
    return ["-noaccurate_seek", "-ss", f"{t:.3f}"] if t >= 0.05 else []


def _on_screen(rate: float) -> str:
    """Filter that gives at every tick the frame that is on the screen then: the latest one that has begun.

    The default rounding shows frames up to half a tick early, and in recordings with a variable frame rate the next
    frame may come minutes later.
    """
    return f"fps={rate}:round=up:start_time=0"


def gray_frames(
    video: Video,
    fps: float,
    width: int,
    start: float = 0.0,
    length: float | None = None,
    gpu: bool = True,
    threads: int = 0,
) -> Iterator[tuple[float, np.ndarray]]:
    """(time, gray image) at a constant rate, decoded once and streamed. NVDEC when the codec allows it, else the CPU.

    Gray is an even mix of the colors and not the usual luma, in which a yellow marker on white is invisible.
    """
    w, h = gray_size(video, width)
    total = max(1, math.ceil((length or video.duration - start) * fps - 1e-6))
    # Dropping non-reference frames before decoding halves the work and never costs a sample more than 1/30 s.
    skip = ["-skip_frame", "noref"] if video.fps >= 20 else []
    gray = "format=gbrp,colorchannelmixer=rr=0:gg=.3:gr=.3:gb=.4:bb=0,extractplanes=g"

    def cuda(at: float) -> list[str]:
        # One decoder thread: ffmpeg reserves surfaces per thread and NVDEC refuses more than 32.
        return [
            *FFMPEG, "-hwaccel", "cuda", "-hwaccel_output_format", "cuda", "-threads", "1", *skip, *_seek(at),
            "-i", str(video.path), "-an", "-sn",
            "-vf", f"{_on_screen(fps)},scale_cuda={w}:{h}:format=nv12,hwdownload,format=nv12,{gray}",
        ]  # fmt: skip

    def cpu(at: float) -> list[str]:
        # The last frame stays on the screen when the picture ends before the sound does.
        return [
            *FFMPEG, "-threads", str(threads), *skip, "-skip_loop_filter", "all", *_seek(at),
            "-i", str(video.path), "-an", "-sn",
            "-vf", f"tpad=stop=-1:stop_mode=clone,{_on_screen(fps)},scale={w}:{h}:flags=area,{gray}",
        ]  # fmt: skip

    n, error, last = 0, "", None
    for decoder in [cuda, cpu] if gpu and video.codec in NVDEC_CODECS else [cpu]:
        cmd = [*decoder(start + n / fps), "-frames:v", str(total - n), "-f", "rawvideo", "-"]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=w * h * 4) as proc:
            try:
                while n < total and len(raw := proc.stdout.read(w * h)) == w * h:
                    last = np.frombuffer(raw, np.uint8).reshape(h, w)
                    yield start + n / fps, last
                    n += 1
            finally:
                proc.stdout.close()
                error = proc.stderr.read().decode(errors="replace").strip()[-300:]
        if n >= total:
            return
    if last is None:
        raise MediaError(f"cannot decode the pictures of {video.path} at {start:.0f} s: {error}")
    print(f"warning: the pictures of {video.path} end or break at {start + n / fps:.0f} s", file=sys.stderr)


def fit(width: int, height: int, scale: float, longest: int = 1960) -> tuple[int, int]:
    """Output size; images above 2000 px are shrunk by the reader anyway."""
    scale = min(scale, longest / max(width, height))
    return max(2, round(width * scale / 2) * 2), max(2, round(height * scale / 2) * 2)


def output_size(video: Video, box: tuple[float, float, float, float] | None, scale: float) -> tuple[int, int]:
    _, _, w, h = box or (0.0, 0.0, 1.0, 1.0)
    return fit(int(w * video.width) // 2 * 2, int(h * video.height) // 2 * 2, scale)


def tokens(width: int, height: int) -> int:
    """What Claude pays to look at an image."""
    return -(-width // 28) * -(-height // 28)


def grab(video: Video, jobs: list[tuple[float, Path, tuple[float, float, float, float] | None, float]]) -> list[Path]:
    """Save what is on screen at each time as a high quality image.

    A job is the time, the file, the box (x, y, w, h as shares of the frame, or None) and the scale.
    """

    def one(job) -> Path | None:
        t, out, box, scale = job
        x, y, w, h = box or (0.0, 0.0, 1.0, 1.0)
        w, h = int(w * video.width) // 2 * 2, int(h * video.height) // 2 * 2
        out_w, out_h = output_size(video, box, scale)
        chain = ["tpad=stop=-1:stop_mode=clone", _on_screen(1)]
        chain += [f"crop={w}:{h}:{int(x * video.width)}:{int(y * video.height)}"] if box else []
        chain.append(f"scale={out_w}:{out_h}:flags=lanczos")
        for back in (0.0, 0.5, 5.0):  # a damaged place in the file
            cmd = [
                *FFMPEG, "-y", "-threads", "2", *_seek(max(0.0, t - back)), "-i", str(video.path), "-an",
                "-vf", ",".join(chain), "-frames:v", "1", "-update", "1", "-q:v", "2", "-pix_fmt", "yuvj444p", str(out),
            ]  # fmt: skip
            subprocess.run(cmd, capture_output=True)
            if out.exists() and out.stat().st_size:
                return out
        return None

    with ThreadPoolExecutor(6) as pool:
        done = list(pool.map(one, jobs))
    missing = [t for (t, *_), p in zip(jobs, done, strict=True) if p is None]
    if missing:
        raise MediaError(f"no frame could be read at {missing[:5]} s of {video.path}")
    return done


def download(url: str, folder: Path) -> Path:
    """Fetch a web video at up to 1080p, preferring codecs that this GPU decodes (H.264, then VP9, then AV1)."""
    folder.mkdir(parents=True, exist_ok=True)
    which = hashlib.sha256(url.encode()).hexdigest()[:8]  # many sites give every video the same name
    cmd = [
        sys.executable, "-m", "yt_dlp", "--no-playlist", "--quiet", "--no-warnings", "--no-simulate",
        "-S", "res:1080,vcodec:h264,acodec", "--merge-output-format", "mkv", "--embed-metadata", "--embed-chapters",
        "-o", str(folder / f"%(id)s-{which}.%(ext)s"), "--print", "after_move:filepath",
    ]  # fmt: skip
    for runtime in ("deno", "node", "bun"):
        if shutil.which(runtime):
            cmd += ["--js-runtimes", runtime]
            break
    done = subprocess.run([*cmd, "--", url], capture_output=True, text=True)
    lines = done.stdout.strip().splitlines()
    if done.returncode or not lines:
        raise MediaError(f"download failed: {done.stderr.strip()[-500:]}")
    return Path(lines[-1])
