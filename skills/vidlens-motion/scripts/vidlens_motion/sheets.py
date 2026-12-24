"""Pictures for the model to look at: whole frames or crops with their frame number, never enlarged beyond need, never shrunk unseen."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .clip import Clip, ClipError, Frames, load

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
