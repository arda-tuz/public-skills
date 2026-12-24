"""Where the camera is in every frame, relative to the first. Standing still is the default answer; moving has to be proven."""

from __future__ import annotations

import itertools
import os
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

_LK = dict(winSize=(21, 21), maxLevel=3, criteria=(3, 30, 0.01), flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
CELLS = (8, 6)


def change(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Largest difference of the three colour channels per pixel."""
    x, y, z = cv2.split(cv2.absdiff(a, b))
    return cv2.max(cv2.max(x, y), z)


def _points(g: np.ndarray) -> np.ndarray:
    """Corners from every part of the picture, so that one busy object cannot outvote the background."""
    h, w = g.shape
    out = []
    for y in range(CELLS[1]):
        for x in range(CELLS[0]):
            ox, oy = x * w // CELLS[0], y * h // CELLS[1]
            p = cv2.goodFeaturesToTrack(g[oy : (y + 1) * h // CELLS[1], ox : (x + 1) * w // CELLS[0]], 14, 0.02, 6)
            if p is not None:
                out.append(p[:, 0] + np.float32([ox, oy]))
    return np.concatenate(out) if out else np.zeros((0, 2), np.float32)


def _spread(p: np.ndarray, w: int, h: int) -> float:
    return len({(int(x * CELLS[0] / w), int(y * CELLS[1] / h)) for x, y in p}) / (CELLS[0] * CELLS[1])


def on(m: np.ndarray, p: np.ndarray) -> np.ndarray:
    return p @ m[:2, :2].T + m[:2, 2]


def _full(m: np.ndarray) -> np.ndarray:
    return np.vstack([m, [0, 0, 1]])


def _follow(a, b, p, guess):
    q, s, _ = cv2.calcOpticalFlowPyrLK(a, b, p[:, None], guess[:, None].astype(np.float32).copy(), **_LK)
    r, s2, _ = cv2.calcOpticalFlowPyrLK(b, a, q, p[:, None].copy(), **_LK)
    return q[:, 0], (s[:, 0] & s2[:, 0]).astype(bool) & (np.linalg.norm(p - r[:, 0], axis=1) < 0.6)


def together(a: np.ndarray, b: np.ndarray) -> float:
    """Share of the textured places of a that can be found again in b."""
    p = _points(a)
    if len(p) < 8:
        return 0.0
    ok = _follow(a, b, p, p)[1]
    h, w = a.shape
    return _spread(p[ok], w, h) / _spread(p, w, h)


def _similarity(p, q, reach):
    m, agree = cv2.estimateAffinePartial2D(
        p, q, method=cv2.RANSAC, ransacReprojThreshold=reach, maxIters=3000, confidence=0.999
    )
    return (None, None) if m is None else (m, agree[:, 0].astype(bool))


def path(gray: list[np.ndarray], cuts: set[int]) -> tuple[np.ndarray, np.ndarray]:
    """3x3 similarity from frame 0 (or the last cut) to each frame, and the share of the picture that agrees with it."""
    n = len(gray)
    h, w = gray[0].shape
    out, trust = np.tile(np.eye(3), (n, 1, 1)), np.ones(n)

    def anchor(i, base):
        p = _points(gray[i])
        return i, base.copy(), p, np.eye(3), max(_spread(p, w, h), 1e-3)

    at, base, pts, prev, full = anchor(0, np.eye(3))
    i, fresh = 1, True
    while i < n:
        if i in cuts:
            at, base, pts, prev, full = anchor(i, np.eye(3))
            i, fresh = i + 1, True
            continue
        found = _pose(gray, at, i, pts, prev, full, w, h)
        if found:
            prev, trust[i] = found
            out[i], fresh = prev @ base, False
            i += 1
        elif not fresh:  # too far from the anchor by now: go on from the last good frame
            at, base, pts, prev, full = anchor(i - 1, out[i - 1])
            fresh = True
        else:
            out[i], trust[i] = out[i - 1], 0
            at, base, pts, prev, full = anchor(i, out[i])
            i += 1
    return out, trust


def _pose(gray, at, i, pts, prev, full, w, h):
    if len(pts) < 8:
        return None
    guesses = [prev]
    while guesses:
        guess = guesses.pop(0)
        q, ok = _follow(gray[at], gray[i], pts, on(guess, pts))
        if ok.sum() >= 8:
            m, agree = _similarity(pts[ok], q[ok], 1.0)
            if m is not None:
                share = _spread(pts[ok][agree], w, h) / full
                still = np.linalg.norm(on(prev, pts[ok]) - q[ok], axis=1) < 0.3
                rest = _spread(pts[ok][still], w, h) / full
                if rest >= 0.92 * share and still.sum() >= 0.85 * agree.sum():
                    return prev, rest
                if share >= 0.45:
                    return _full(m), share
        if guess is prev:  # fast move: start from an estimate against the frame before
            a = _points(gray[i - 1])
            if len(a) >= 8:
                q, ok = _follow(gray[i - 1], gray[i], a, a)
                m = _similarity(a[ok], q[ok], 1.5)[0] if ok.sum() >= 8 else None
                if m is not None:
                    guesses.append(_full(m) @ prev)
    return None


def _steps(gray: list[np.ndarray]) -> np.ndarray:
    """How far every part of the picture moved since the frame before, NaN where nothing can be followed."""
    h, w = gray[0].shape

    def step(i: int) -> np.ndarray:
        out = np.full((CELLS[0] * CELLS[1], 2), np.nan)
        p = _points(gray[i - 1]) if i else ()
        if len(p) < 4:
            return out
        q, ok = _follow(gray[i - 1], gray[i], p, p)
        cell = (p[:, 0] * CELLS[0] // w + CELLS[0] * (p[:, 1] * CELLS[1] // h)).astype(int)
        for k in np.unique(cell[ok]):
            here = ok & (cell == k)
            if here.sum() >= 4:
                out[k] = np.median(q[here] - p[here], axis=0)
        return out

    with ThreadPoolExecutor(min(6, os.cpu_count() or 1)) as pool:
        return np.array(list(pool.map(step, range(len(gray)))))


def _centres(w: int, h: int) -> np.ndarray:
    return np.array(
        [
            ((k % CELLS[0] + 0.5) * w / CELLS[0], (k // CELLS[0] + 0.5) * h / CELLS[1])
            for k in range(CELLS[0] * CELLS[1])
        ]
    )


HALVES = ("left", "right", "top", "bottom")


def halves(gray: list[np.ndarray]) -> np.ndarray:
    """What each half of the picture says on its own about every step: log zoom, roll, shift x and y; NaN where it cannot."""
    h, w = gray[0].shape
    steps, c = _steps(gray), _centres(w, h)
    x, y = np.arange(len(c)) % CELLS[0], np.arange(len(c)) // CELLS[0]
    sides = (x < CELLS[0] // 2, x >= CELLS[0] // 2, y < CELLS[1] // 2, y >= CELLS[1] // 2)
    out = np.full((len(gray), 4, 4), np.nan)
    for i in range(1, len(gray)):
        for k, side in enumerate(sides):
            ok = side & ~np.isnan(steps[i, :, 0])
            if ok.sum() < 6:
                continue
            m, agree = _similarity(c[ok], c[ok] + steps[i][ok], 1.0)
            if m is not None and agree.mean() >= 0.5:
                middle = c[side].mean(axis=0)
                out[i, k, :2] = np.log(np.hypot(m[0, 0], m[1, 0])), np.degrees(np.arctan2(m[1, 0], m[0, 0]))
                out[i, k, 2:] = on(m, middle) - middle
    return out


def layers(poses: np.ndarray, alone: np.ndarray, w: int, h: int, scale: float) -> str:
    """Empty when the halves of the picture, each on its own, tell the same camera path as the whole within one shot.
    Clouds, scrolling layers or a camera that turns through a 3D scene fit no single zoom and roll: then how each half moves."""
    n = len(poses)
    with np.errstate(invalid="ignore"):
        known = (~np.isnan(alone[1:, :, 0])).mean(axis=0) > 0.6 if n > 1 else np.zeros(4, bool)
    if n < 6 or known.sum() < 3:
        return ""
    own = np.cumsum(np.nan_to_num(alone), axis=0)
    own -= own[:1]
    c = _centres(w, h)
    x, y = c[:, 0] < w / 2, c[:, 1] < h / 2
    middle = np.array([c[s].mean(axis=0) for s in (x, ~x, y, ~y)])
    step = np.array([np.eye(3), *(b @ np.linalg.inv(a) for a, b in itertools.pairwise(poses))])
    told = np.cumsum([on(m, middle) - middle for m in step], axis=0)  # n, half, xy
    rel = poses @ np.linalg.inv(poses[0])
    zoom, roll = np.log(np.hypot(rel[:, 0, 0], rel[:, 1, 0])), np.degrees(np.arctan2(rel[:, 1, 0], rel[:, 0, 0]))
    bad = False
    for claim, said, least in ((zoom, own[:, :, 0], 0.022), (roll, own[:, :, 1], 0.3)):
        i = int(np.abs(claim).argmax())
        size, each = abs(claim[i]), said[i][known]
        if size > 0.5 * least:
            off = float(np.median(np.abs(each - claim[i])))
            same = 0.5 < float(np.median(each)) / claim[i] < 1.5
            bad |= off > 0.18 * size + least or not same
    far = np.linalg.norm(told[:, known], axis=2)
    i = int(far.mean(axis=1).argmax())
    off = np.linalg.norm(own[i, :, 2:] - told[i], axis=1)[known]
    bad |= float(np.median(off)) > 0.2 * float(far[i].mean()) + 0.01 * w
    if not bad:
        return ""
    end = own[-1]
    return ", ".join(
        f"{name} half {end[k, 2] * scale:+.0f},{end[k, 3] * scale:+.0f}" if known[k] else f"{name} half unknown"
        for k, name in enumerate(HALVES)
    )


def apart(a: list[np.ndarray], b: list[np.ndarray], cuts: set[int]) -> tuple[np.ndarray, np.ndarray, float]:
    """Shift, zoom and roll by which b moves on differently from a in each frame, where that is known, and the share of
    the picture that drifts apart in the same way: a real camera error takes most places with it.

    Place is compared with the same place: with parallax every layer has its own speed, and two separately
    measured camera paths may each follow another layer."""
    h, w = a[0].shape
    with ThreadPoolExecutor(2) as pool:
        x, y = pool.map(_steps, (a, b))
    c = _centres(w, h)
    mid = np.array([w / 2, h / 2])
    out, known = np.zeros((len(a), 4)), np.zeros(len(a), bool)
    model = np.zeros_like(x)
    for i in range(1, len(a)):
        both = ~np.isnan(x[i, :, 0] + y[i, :, 0])
        if i in cuts or both.sum() < 8:
            continue
        m, agree = _similarity(c[both] + x[i][both], c[both] + y[i][both], 1.0)
        if m is not None and agree.mean() >= 0.5:  # fire, smoke or water: no common motion, so nothing to compare
            known[i] = True
            out[i] = *(on(m, mid) - mid), np.hypot(m[0, 0], m[1, 0]) - 1, np.degrees(np.arctan2(m[1, 0], m[0, 0]))
            model[i] = on(m, c) - c
    seen = ~np.isnan(x[..., 0] + y[..., 0])
    often = seen[known].mean(axis=0) > 0.6 if known.any() else np.zeros(len(c), bool)
    if often.sum() < 8:
        return out, known, 0.0
    want = np.cumsum(np.where(seen[..., None], model, 0), axis=0)[:, often]
    have = np.cumsum(np.where((seen & known[:, None])[..., None], y - x, 0), axis=0)[:, often]
    i = int(np.linalg.norm(want, axis=2).mean(axis=1).argmax())
    size = np.linalg.norm(want[i], axis=1)
    return out, known, float((np.linalg.norm(have[i] - want[i], axis=1) < np.maximum(0.004 * w, 0.3 * size)).mean())


def describe(poses: np.ndarray, w: int, h: int, scale: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Shift of the picture centre in source pixels, zoom factor, roll in degrees (clockwise on screen)."""
    c = np.array([w / 2, h / 2])
    shift = np.array([(on(m, c) - c) * scale for m in poses])
    return shift, np.hypot(poses[:, 0, 0], poses[:, 1, 0]), np.degrees(np.arctan2(poses[:, 1, 0], poses[:, 0, 0]))


def leftover(images: np.ndarray, poses: np.ndarray, cuts: set[int]) -> np.ndarray:
    """Share of the picture that still changes from the frame before once the camera is taken out.

    Taking the camera out can only make this less. Where it makes it more, as in a freeze that a smooth camera path runs
    through, the path is wrong for that frame and the plain change counts."""
    n = len(images)
    h, w = images[0].shape[:2]
    out = np.zeros(n)
    for i in range(1, n):
        if i in cuts:
            continue
        step = (poses[i] @ np.linalg.inv(poses[i - 1]))[:2]
        a, inside = images[i - 1], slice(None)
        if np.abs(step - np.eye(3)[:2]).max() > 1e-6:
            a = cv2.warpAffine(a, step, (w, h))
            inside = cv2.warpAffine(np.full((h, w), 255, np.uint8), step, (w, h)) > 250
        out[i] = (change(a, images[i]) > 14)[inside].mean()
        if a is not images[i - 1]:
            out[i] = min(out[i], (change(images[i - 1], images[i]) > 14).mean())
    return out
