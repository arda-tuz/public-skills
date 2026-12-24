"""On-demand views of an indexed video: single moments, contact sheets, and every frame of an animation."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from . import media
from .report import clock

Box = tuple[float, float, float, float]
OVERVIEW = (5, 6, 376, 212)  # columns, rows, width and height of a picture
MOTION_BYTES = 2e9


def _tag(box: Box | None) -> str:
    return "" if box is None else "_" + "-".join(f"{round(v * 1000)}" for v in box)


def look(video: media.Video, folder: Path, times: list[float], box: Box | None, scale: float) -> list[Path]:
    """Moments at source resolution, optionally one part of the screen; a scale above 1 enlarges small print."""
    folder.mkdir(parents=True, exist_ok=True)
    tag = _tag(box) + (f"_x{scale:g}" if scale != 1 else "")
    jobs = [(t, folder / f"look_{t:09.2f}{tag}.jpg", box, scale) for t in times]
    return media.grab(video, jobs)


def _label(image: np.ndarray, text: str) -> np.ndarray:
    out = cv2.copyMakeBorder(image, 20, 3, 2, 2, cv2.BORDER_CONSTANT, value=(24, 24, 24))
    cv2.putText(out, text, (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 255, 255), 1, cv2.LINE_AA)
    return out


def _grid(cells: list[np.ndarray], columns: int) -> np.ndarray:
    blank = np.zeros_like(cells[0])
    cells = cells + [blank] * (-len(cells) % columns)
    return np.vstack([np.hstack(cells[i : i + columns]) for i in range(0, len(cells), columns)])


def sheet(video: media.Video, folder: Path, start: float, end: float, count: int) -> Path:
    """Evenly spaced moments of a span in one image, to find where to look closer."""
    folder.mkdir(parents=True, exist_ok=True)
    count = max(1, min(count, 36))
    times = [start + (end - start) * (i + 0.5) / count for i in range(count)]
    columns = min(count, 3 if count <= 9 else 4 if count <= 16 else 6)
    width = min(1900 // columns, 640)
    with tempfile.TemporaryDirectory() as temp:
        parts = [Path(temp) / f"{i}.jpg" for i in range(count)]
        media.grab(video, [(t, p, None, min(1.0, width / video.width)) for t, p in zip(times, parts, strict=True)])
        cells = [_label(cv2.imread(str(p)), clock(t)) for t, p in zip(times, parts, strict=True)]
    out = folder / f"sheet_{start:.0f}-{end:.0f}_{count}.jpg"
    cv2.imwrite(str(out), _grid(cells, columns), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out


def overview(folder: Path, frames: list[dict]) -> list[tuple[Path, list[dict]]]:
    """Chosen frames side by side: large enough to tell a diagram, a chart or a scene from mere text."""
    columns, rows, width, height = OVERVIEW
    out = []
    (folder / "look").mkdir(exist_ok=True)
    for k in range(0, len(frames), columns * rows):
        part = frames[k : k + columns * rows]
        cells = []
        for f in part:
            image = cv2.imread(str(folder / f["file"]))
            scale = min(width / image.shape[1], height / image.shape[0])
            size = max(1, round(image.shape[1] * scale)), max(1, round(image.shape[0] * scale))
            cell = np.full((height, width, 3), 24, np.uint8)
            cell[: size[1], : size[0]] = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
            cells.append(_label(cell, f"{f['id']}  {clock(f['start'])}"))
        path = folder / "look" / f"overview_{part[0]['id']}-{part[-1]['id']}_{len(part)}.jpg"
        cv2.imwrite(str(path), _grid(cells, columns), [cv2.IMWRITE_JPEG_QUALITY, 88])
        out.append((path, part))
    return out


def overview_tokens(count: int) -> int:
    columns, rows, width, height = OVERVIEW
    full, rest = divmod(count, columns * rows)
    one = [media.tokens(columns * (width + 4), r * (height + 23)) for r in (rows, -(-rest // columns))]
    return full * one[0] + one[1]


def motion(video: media.Video, folder: Path, start: float, end: float, box: Box | None, longest: int = 480) -> dict:
    """Every distinct frame of a span, with how long it is held, where it moves, and whether it loops."""
    if end - start > 30:
        raise media.MediaError("motion looks at every single frame; choose a span of at most 30 s")
    out = folder / f"motion_{start:.2f}-{end:.2f}{_tag(box)}_{longest}"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    x, y, w, h = box or (0.0, 0.0, 1.0, 1.0)
    cw, ch = int(w * video.width) // 2 * 2, int(h * video.height) // 2 * 2
    ow, oh = media.fit(cw, ch, min(1.0, longest / max(cw, ch)))
    if (end - start) * max(video.fps, 1) * ow * oh * 3 > MOTION_BYTES:
        raise media.MediaError("too many large frames for the memory; choose a shorter span or a smaller --size")
    vf = f"crop={cw}:{ch}:{int(x * video.width)}:{int(y * video.height)},scale={ow}:{oh}:flags=area,showinfo"
    cmd = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "info", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
        "-i", str(video.path), "-an", "-vf", vf, "-fps_mode", "passthrough", "-pix_fmt", "bgr24", "-f", "rawvideo", "-",
    ]  # fmt: skip
    done = subprocess.run(cmd, capture_output=True)
    images = np.frombuffer(done.stdout, np.uint8)
    images = images[: len(images) // (ow * oh * 3) * (ow * oh * 3)].reshape(-1, oh, ow, 3)
    times = [
        start + float(line.split("pts_time:")[1].split()[0])
        for line in done.stderr.decode(errors="replace").splitlines()
        if "pts_time:" in line
    ][: len(images)]
    if len(images) < 2:
        raise media.MediaError("no frames in that span")
    kept: list[dict] = []
    last = None
    for i, (t, image) in enumerate(zip(times, images, strict=True)):
        if last is not None:
            changed = (cv2.absdiff(image, last).max(axis=2) > 12).astype(np.uint8)
            if changed.sum() < max(4, 0.00005 * ow * oh):
                continue
            bx, by, bw, bh = cv2.boundingRect(changed)
            where = [round(v, 3) for v in (bx / ow, by / oh, bw / ow, bh / oh)]
            kept.append(dict(i=i, t=t, changed=round(float(changed.mean()), 4), box=where))
        else:
            kept.append(dict(i=i, t=t, changed=0.0, box=None))
        last = image
    finish = times[-1] + (times[-1] - times[0]) / max(1, len(times) - 1)
    for n, k in enumerate(kept):
        k["file"] = f"{n:03d}.png"
        k["hold_ms"] = round(1000 * ((kept[n + 1]["t"] if n + 1 < len(kept) else finish) - k["t"]))
        k["t"] = round(k["t"], 3)
        cv2.imwrite(str(out / k["file"]), images[k["i"]])
    result = dict(
        folder=str(out), size=[ow, oh], source_frames=len(images), distinct=len(kept),
        fps=round((len(times) - 1) / max(1e-6, times[-1] - times[0]), 2), loop_ms=_loop(images, times),
        frames=[{k: v for k, v in f.items() if k != "i"} for f in kept],
    )  # fmt: skip
    # The strip is for looking, so it stays under 36 cells; the PNG files are the exact material.
    picks = [kept[j] for j in sorted({round(j) for j in np.linspace(0, len(kept) - 1, min(36, len(kept)))})]
    cells = [_label(images[k["i"]], f"{k['file'][:-4]} {k['t'] - start:.2f}s {k['hold_ms']}ms") for k in picks]
    columns = max(1, min(len(cells), 1900 // cells[0].shape[1]))
    cv2.imwrite(str(out / "sprite.png"), _grid(cells, columns))
    (out / "timing.json").write_text(json.dumps(result, indent=1))
    return result


def _loop(images: np.ndarray, times: list[float]) -> int | None:
    """Length of the loop if the span repeats itself."""
    small = np.stack([cv2.resize(i, (48, 27), interpolation=cv2.INTER_AREA) for i in images]).astype(np.float32)
    n = len(small)
    if n < 12 or np.abs(small - small[0]).mean(axis=(1, 2, 3)).max() < 1:
        return None
    error = [np.abs(small[lag:] - small[:-lag]).mean() for lag in range(1, n // 2 + 1)]
    typical = float(np.median(error))
    for lag in range(4, len(error)):
        if error[lag - 1] < 0.12 * typical:
            return round(1000 * (times[lag] - times[0]))
    return None
