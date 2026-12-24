"""Building blocks for questions nobody planned for: any region over time, any line over time, any numbers as a curve."""

from __future__ import annotations

import csv
from pathlib import Path

import cv2
import numpy as np

from . import curves, sheets
from .clip import Clip, ClipError, Frames, decode


def _hex(bgr) -> str:
    return "#{2:02x}{1:02x}{0:02x}".format(*(int(np.clip(round(float(v)), 0, 255)) for v in bgr))


def _lab(bgr: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(bgr.reshape(-1, 1, 3).astype(np.float32) / 255, cv2.COLOR_BGR2Lab).reshape(-1, 3)


def colour(text: str) -> np.ndarray:
    v = text.lstrip("#")
    if len(v) != 6 or any(c not in "0123456789abcdefABCDEF" for c in v):
        raise ClipError(f"{text} is not a colour like #ffcc00")
    return np.array([int(v[i : i + 2], 16) for i in (4, 2, 0)], np.float32)


COLUMNS = ("brightness", "red", "green", "blue", "brightest", "changed")
PICKED = ("share", "x", "y", "width", "height", "pieces")


def region(fr: Frames, corner: tuple[float, float], pick: str | None, near: float) -> tuple[list[str], np.ndarray]:
    """One row per frame: light, colour, amount of change; with `pick` also where that colour is, how much and in how many pieces."""
    k, rows = fr.scale, []
    target = _lab(colour(pick)[None])[0] if pick else None
    for i, im in enumerate(fr.images):
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        b, gr, r = im.reshape(-1, 3).mean(axis=0)
        moved = (cv2.absdiff(im, fr.images[i - 1]).max(axis=2) > 10).mean() * 100 if i else 0.0
        row = [g.mean(), r, gr, b, np.percentile(g, 98), moved]
        if pick:
            m = (np.linalg.norm(_lab(im) - target, axis=1).reshape(g.shape) < near).astype(np.uint8)
            _, _, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
            ys, xs = np.nonzero(m)
            if len(xs):
                row += [
                    m.mean() * 100, corner[0] + xs.mean() * k, corner[1] + ys.mean() * k,
                    (np.ptp(xs) + 1) * k, (np.ptp(ys) + 1) * k, int((stats[1:, 4] >= 3).sum()),
                ]  # fmt: skip
            else:
                row += [0.0, np.nan, np.nan, np.nan, np.nan, 0]
        rows.append(row)
    return [*COLUMNS, *(PICKED if pick else ())], np.array(rows, float)


def key_colours(table: np.ndarray, first: int, most: int = 10) -> str:
    """The colour at the frames where it bends: a short list that straight lines between them rebuild."""
    lab = _lab(table[:, 3:0:-1].copy())
    at = [0, len(lab) - 1]
    while len(at) < min(most, len(lab)):
        path = np.column_stack([np.interp(np.arange(len(lab)), at, lab[at, c]) for c in range(3)])
        gap = np.linalg.norm(path - lab, axis=1)
        if gap.max() < 3:
            break
        at = sorted({*at, int(gap.argmax())})
    return " ".join(f"{first + i}:{_hex(table[i, 3:0:-1])}" for i in at)


def line(clip: Clip, first: int, last: int, ends: tuple[float, float, float, float]) -> np.ndarray:
    """Space-time picture: every column is one frame, every row one place on the line (start at the top)."""
    if not all(0 <= x <= clip.width and 0 <= y <= clip.height for x, y in (ends[:2], ends[2:])):
        raise ClipError(f"the line leaves the picture ({clip.width}x{clip.height})")
    wide = min(clip.width, 1920)
    x1, y1, x2, y2 = (v * wide / clip.width for v in ends)
    long = max(2, round(float(np.hypot(x2 - x1, y2 - y1))))
    s = np.linspace(0, 1, long, dtype=np.float32)
    mx, my = (x1 + s * (x2 - x1))[:, None].astype(np.float32), (y1 + s * (y2 - y1))[:, None].astype(np.float32)
    columns: dict[int, np.ndarray] = {}

    def take(
        i: int, im: np.ndarray
    ) -> None:  # one frame at a time: half a minute in full size would not fit into memory
        columns[i] = cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    decode(clip, first, last, wide, None, take)
    return np.concatenate([columns[i] for i in sorted(columns)], axis=1)


def rule(im: np.ndarray, first: int, frames: int, length: float) -> tuple[np.ndarray, str]:
    """Stretches the time axis to a readable width and writes frame numbers along the top."""
    wide = max(1, min(16, sheets.LONG // frames))
    tall = min(1.0, 900 / im.shape[0])
    big = cv2.resize(
        im,
        (im.shape[1] * wide, max(2, round(im.shape[0] * tall))),
        interpolation=cv2.INTER_NEAREST if tall == 1 else cv2.INTER_AREA,
    )
    out = cv2.copyMakeBorder(big, 22, 0, 0, 0, cv2.BORDER_CONSTANT, value=(20, 20, 20))
    step = next(s for s in (1, 2, 5, 10, 20, 30, 60, 120, 300, 600) if s * wide >= 46)
    for n in range(-(-first // step) * step, first + frames, step):
        x = (n - first) * wide
        cv2.line(out, (x, 14), (x, 22), (255, 255, 255), 1)
        cv2.putText(out, str(n), (x + 2, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
    per = length / big.shape[0]
    return (
        out,
        f"{wide} picture px per frame to the right, 1 picture px = {per:.3g} clip px down; a slope of 1 is {per * wide:.3g} clip px per frame",
    )


def table(file: Path) -> tuple[list[str], np.ndarray]:
    with file.open(newline="") as f:
        rows = [r for r in csv.reader(f) if r]
    try:
        [float(v or "nan") for v in rows[0]]
        names = [f"column{i + 1}" for i in range(len(rows[0]))]
    except ValueError:
        names, rows = [v.strip() for v in rows[0]], rows[1:]
    return names, np.array([[float(v or "nan") for v in r] for r in rows])


def fit(f: np.ndarray, y: np.ndarray, fps: float, floor: float | None) -> list[curves.Fit]:
    ok = ~np.isnan(y)
    f, y = f[ok], y[ok]
    if len(y) < 5:
        raise ClipError("a curve needs at least 5 values")
    return curves.explain(f, y, fps, floor or max(0.004 * float(np.ptp(y)), 2 * curves.noise_of(y), 1e-9))


def drawings(changed: np.ndarray) -> list[int]:
    """Frames on which a region is drawn anew, for the spans in which it stands (nearly) still between them."""
    wide = np.r_[0, 0, changed, 0, 0]
    beside = np.maximum(wide[1:-3], wide[3:-1])
    near = np.maximum(beside, np.maximum(wide[:-4], wide[4:]))
    step = (changed > 0.4) & (changed > 3 * beside)
    moves = step | (changed > np.maximum(0.4, 0.25 * near))
    at = np.flatnonzero(step)
    out: list[int] = []
    for group in np.split(at, np.flatnonzero(np.diff(at) > 6) + 1):
        if len(group) >= 5 and len(group) > 0.85 * moves[group[0] : group[-1] + 1].sum():
            out += group.tolist()
    return out
