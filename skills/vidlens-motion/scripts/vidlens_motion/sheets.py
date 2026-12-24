"""Pictures for the model to look at: whole frames or crops with their frame number, never enlarged beyond need, never shrunk unseen."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .clip import Clip, ClipError, Frames, load, probe

LONG = 1560  # longest side of a sheet that the model still sees without shrinking


def tokens(w: int, h: int) -> int:
    return -(-w // 28) * -(-h // 28)


def _label(im: np.ndarray, text: str) -> np.ndarray:
    im = im.copy()
    size = 0.5
    (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, size, 1)
    cv2.rectangle(im, (0, 0), (w + 8, h + 9), (0, 0, 0), -1)
    cv2.putText(im, text, (4, h + 4), cv2.FONT_HERSHEY_SIMPLEX, size, (255, 255, 255), 1, cv2.LINE_AA)
    return im


def grid(cells: list[np.ndarray], labels: list[str], cols: int | None = None) -> np.ndarray:
    h, w = (max(c.shape[k] for c in cells) for k in (0, 1))
    if cols is None:
        cols = min(range(1, len(cells) + 1), key=lambda c: max(c * w, -(-len(cells) // c) * h * 1.3))
    rows = -(-len(cells) // cols)
    out = np.full((rows * (h + 4) - 4, cols * (w + 4) - 4, 3), 40, np.uint8)
    for k, (c, t) in enumerate(zip(cells, labels, strict=True)):
        y, x = k // cols * (h + 4), k % cols * (w + 4)
        out[y : y + c.shape[0], x : x + c.shape[1]] = _label(c, t)
    return out


def pages(cells: list[np.ndarray], labels: list[str]) -> list[np.ndarray]:
    """As many sheets as it takes to show every cell at its own size."""
    h, w = (max(c.shape[k] for c in cells) for k in (0, 1))
    cols, rows = max(1, (LONG + 4) // (w + 4)), max(1, (LONG + 4) // (h + 4))
    step = cols * rows
    return [
        grid(
            cells[i : i + step],
            labels[i : i + step],
            min(cols, len(cells[i : i + step])) if len(cells) > step else None,
        )
        for i in range(0, len(cells), step)
    ]


def write(path: Path, im: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), im):
        raise ClipError(f"cannot write {path}")


def save(path: Path, im: np.ndarray) -> str:
    long = max(im.shape[:2])
    note = ""
    if long > LONG:
        im = cv2.resize(im, None, fx=LONG / long, fy=LONG / long, interpolation=cv2.INTER_AREA)
        note = f", shrunk to {LONG / long:.0%}"
    write(path, im)
    return f"{path} ({im.shape[1]}x{im.shape[0]}, ~{tokens(im.shape[1], im.shape[0])} tokens{note})"


def pick(clip: Clip, numbers: list[int], width: int, box=None) -> list[np.ndarray]:
    """The frames with these numbers, never another one in their place. Near ones are read together."""
    out: dict[int, np.ndarray] = {}
    todo = sorted(set(numbers))
    while todo:
        group = [n for n in todo if n - todo[0] < 90]
        todo = todo[len(group) :]
        fr = load(clip, group[0], group[-1] + 1, width, box)
        at = {int(n): i for i, n in enumerate(fr.numbers)}
        if lost := [n for n in group if n not in at]:
            raise ClipError(f"frame {', '.join(map(str, lost))} cannot be read; the file may be damaged")
        out |= {n: fr.images[at[n]].copy() for n in group}
    return [out[n] for n in numbers]


def view(clip: Clip, numbers: list[int], box, width: int | None, lines: int | None, size=None) -> list[np.ndarray]:
    """One part of these frames. `size` is the picture that box belongs to, when that is another video than this one."""
    part = _part(box, (clip.width, clip.height), size)
    ims = pick(
        clip, numbers, int(min(part[2], width or box[2])), None if part == [0, 0, clip.width, clip.height] else part
    )
    return [_fit(im, box, width, lines) for im in ims]


def _part(box, own, size=None) -> list[float]:
    k = (own[0] / size[0], own[1] / size[1]) if size else (1, 1)
    return [box[0] * k[0], box[1] * k[1], box[2] * k[0], box[3] * k[1]]


def _fit(im: np.ndarray, box, width: int | None, lines: int | None) -> np.ndarray:
    x, y, w, h = box
    out = width or round(w)
    shape = (out, round(h * out / w))
    if im.shape[1::-1] != shape:
        less = shape[0] < im.shape[1]
        im = cv2.resize(im, shape, interpolation=cv2.INTER_AREA if less else cv2.INTER_CUBIC)
    return _ruled(im, x, y, out / w, lines) if lines else im


def beside(other: Path, clip: Clip, numbers: list[int], begins: int, box, width: int | None, lines: int | None):
    """The same moments of a rebuild with their names, and the size of its picture."""
    size = (clip.width, clip.height)
    if "%" in other.name:
        out = []
        for n in numbers:
            try:
                file = other.with_name(other.name % (n - begins))
            except (TypeError, ValueError):
                raise ClipError(f"{other.name}: write the number of the frame as %d or %03d") from None
            im = cv2.imread(str(file)) if file.is_file() else None
            if im is None:
                raise ClipError(f"there is no picture {file}")
            own = im.shape[1::-1]
            x, y, w, h = (round(v) for v in _part(box, own, size))
            out.append((_fit(im[max(0, y) : y + h, max(0, x) : x + w], box, width, lines), file.stem))
        return out, own
    video = probe(other)
    at = [clip.time(n) - clip.time(begins) for n in numbers]
    if late := [n for n, t in zip(numbers, at, strict=True) if not 0 <= t <= video.duration]:
        raise ClipError(f"{other} does not reach frame {', '.join(map(str, late))} of the clip; see --begins")
    same = [video.frame(t) for t in at]
    ims = view(video, same, box, width, lines, size)
    return [(im, f"{m} {other.stem}") for im, m in zip(ims, same, strict=True)], (video.width, video.height)


def _ruled(im: np.ndarray, x: float, y: float, scale: float, step: int) -> np.ndarray:
    """Thin lines over the picture, named with the pixel of the clip they stand on."""
    h, w = im.shape[:2]
    over = im.copy()
    down = [(v, round((v - x) * scale)) for v in range(int(-(-x // step) * step), int(x + w / scale) + 1, step)]
    across = [(v, round((v - y) * scale)) for v in range(int(-(-y // step) * step), int(y + h / scale) + 1, step)]
    for _, p in down:
        cv2.line(over, (p, 0), (p, h), (255, 255, 0), 1)
    for _, p in across:
        cv2.line(over, (0, p), (w, p), (255, 255, 0), 1)
    im = cv2.addWeighted(over, 0.45, im, 0.55, 0)
    marks = [(str(v), p + 2, h - 4) for v, p in down] + [(str(v), 2, p - 3) for v, p in across if 30 < p < h - 16]
    last = -99
    for text, px, py in marks:
        if py == h - 4:
            if px < last or px > w - 24:
                continue
            last = px + 9 * len(text) + 4
        for colour, thick in (((0, 0, 0), 3), ((255, 255, 0), 1)):
            cv2.putText(im, text, (px, py), cv2.FONT_HERSHEY_SIMPLEX, 0.4, colour, thick, cv2.LINE_AA)
    return im


def pair(a: np.ndarray, b: np.ndarray, name: str) -> np.ndarray:
    """The same moment of two videos next to each other, or one above the other where the picture is wide."""
    b = _label(b, name)
    gap = np.full((a.shape[0], 2, 3) if a.shape[1] < 1.3 * a.shape[0] else (2, a.shape[1], 3), 255, np.uint8)
    return np.concatenate([a, gap, b], axis=1 if gap.shape[1] == 2 else 0)


def moments(fr: Frames, events, count: int = 12) -> list[int]:
    """Half of the frames around the strongest events, half spread evenly (indices into fr)."""
    n = len(fr)
    out: set[int] = set()
    for e in sorted(events, key=lambda e: -e.weight):
        if len(out) >= count // 2:
            break
        out |= {max(0, e.start - 1), min(n - 1, e.start + 1)}
    for i in np.linspace(0, n - 1, count - len(out) + 2).round().astype(int):
        if len(out) >= count:
            break
        if all(abs(i - o) > 1 for o in out):
            out.add(int(i))
    return sorted(out)
