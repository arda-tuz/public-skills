"""What happens when: cuts, flashes, freezes (hit stop), shake, held pictures, sounds. Numbers a still picture cannot show."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace
from functools import cached_property

import cv2
import numpy as np

from . import camera, curves
from .clip import Frames


@dataclass
class Event:
    kind: str
    start: int  # index into the frames that were read
    end: int
    text: str
    weight: float = 1.0
    box: tuple | None = None  # source pixels
    values: dict = field(default_factory=dict)


@dataclass
class Scan:
    frames: Frames
    changed: np.ndarray
    poses: np.ndarray
    trust: np.ndarray
    left: np.ndarray
    light: np.ndarray
    events: list[Event]
    held: str
    alone: np.ndarray  # what each half of the picture says about the camera, see camera.halves

    def shots(self) -> list[tuple[int, int]]:
        """First and last + 1 of every shot."""
        n = len(self.poses)
        edge = [0, *sorted(e.start for e in self.events if e.kind == "cut" and 0 < e.start < n), n]
        return list(itertools.pairwise(edge))

    @cached_property
    def layers(self) -> dict[int, str]:
        """Shots in which no single camera path holds, by their first frame, and how each half of the picture moves instead."""
        h, w = self.size
        told = {a: camera.layers(self.poses[a:b], self.alone[a:b], w, h, self.frames.scale) for a, b in self.shots()}
        return {a: v for a, v in told.items() if v}

    @property
    def size(self) -> tuple[int, int]:
        return self.frames.images.shape[1:3]

    @property
    def camera_known(self) -> bool:
        return self.firm and not self.layers

    @property
    def firm(self) -> bool:
        """False where the background itself turns, flows or is covered: a camera path would be made up."""
        busy = self.changed > 0.004
        return not busy.any() or float((self.trust[busy] < 0.3).mean()) < 0.2


def part(s: Scan, frames: Frames) -> Scan:
    """The measurements of a shorter span out of a longer one, with the camera relative to the new first frame."""
    a = frames.first - s.frames.first
    b = a + len(frames)
    inside = [
        replace(e, start=max(e.start, a) - a, end=min(e.end, b - 1) - a) for e in s.events if e.start < b and e.end >= a
    ]
    changed, left = s.changed[a:b].copy(), s.left[a:b].copy()
    changed[0] = left[0] = 0
    return Scan(
        frames,
        changed,
        s.poses[a:b] @ np.linalg.inv(s.poses[a]),
        s.trust[a:b],
        left,
        s.light[a:b],
        inside,
        _held(changed, frames.clip.fps),
        s.alone[a:b],
    )


def _edges(image: np.ndarray) -> np.ndarray:
    g = cv2.GaussianBlur(
        cv2.cvtColor(cv2.resize(image, (160, 90), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY), (0, 0), 2
    ).astype(np.float32)
    e = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return np.sqrt(e)


def _alike(a: np.ndarray, b: np.ndarray) -> float:
    """Same scene? Compares outlines, so that a flash or a small shift does not matter."""
    pad = 12
    return float(cv2.matchTemplate(b, a[pad:-pad, pad:-pad], cv2.TM_CCOEFF_NORMED).max())


def _kept(a: np.ndarray, b: np.ndarray) -> float:
    """Share of the textured parts of the picture that stay in place: a title or a wipe over the scene leaves some, a cut none."""
    same = textured = 0
    for y in range(0, 90, 30):
        for x in range(0, 160, 32):
            p, q = a[y : y + 30, x : x + 32].ravel(), b[y : y + 30, x : x + 32].ravel()
            if p.std() > 0.25:
                textured += 1
                same += q.std() > 1e-6 and np.corrcoef(p, q)[0, 1] > 0.6
    return same / textured if textured else 0.0


def find_cuts(images: np.ndarray, changed: np.ndarray) -> set[int]:
    """Another shot begins: hardly any place can be followed across it, now or later, while the frames on each side belong
    together. A flash gives the scene back, an explosion can be followed on neither side, a title leaves the outlines."""
    n, small = len(images), {}

    def look(i: int) -> np.ndarray:
        if i not in small:
            h, w = images[i].shape[:2]
            size = (320, max(2, round(320 * h / w))) if w >= h else (max(2, round(320 * w / h)), 320)
            small[i] = cv2.cvtColor(cv2.resize(images[i], size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        return small[i]

    out = set()
    for i in np.flatnonzero(changed > 0.1):
        i = int(i)
        for old in [k for k in small if k < i - 6]:
            del small[old]
        near = np.r_[np.sort(changed[max(1, i - 8) : i])[-2:], np.sort(changed[i + 1 : i + 9])[-2:]]
        if changed[i] < min(0.9, 1.3 * near.mean() if len(near) else 0):
            continue
        if camera.together(look(i - 1), look(i)) >= 0.42:
            continue
        later = [min(n - 1, i + k) for k in (3, 8, 15, 21)]
        again = max(camera.together(look(i - 1), look(k)) for k in later)
        if again >= 0.5:
            continue
        a = _edges(images[i - 1])
        after = [_edges(images[k]) for k in (i, min(n - 1, i + 4), min(n - 1, i + 10))]
        alike, kept = max(_alike(a, b) for b in after), max(_kept(a, b) for b in after)
        before, behind = camera.together(look(max(0, i - 4)), look(i - 1)), camera.together(look(i), look(later[0]))
        calm = again < 0.42 and before >= 0.35 and behind >= 0.25 and alike < 0.6
        whole = changed[i] > 0.93 and alike < 0.35 and kept < 0.15 and max(before, behind) >= 0.7
        if calm or whole:
            out.add(i)
    # several in a row are one transition or effect, not cuts
    return {i for i in out if not any(0 < abs(i - j) <= 8 for j in out)}


def scan(fr: Frames) -> Scan:
    im = fr.images
    n = len(im)
    h, w = im[0].shape[:2]
    gray = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in im]
    changed = np.zeros(n)
    for i in range(1, n):
        changed[i] = (camera.change(im[i], im[i - 1]) > 10).mean()
    cuts = find_cuts(im, changed)
    impact = _impact_frames(im, fr.clip.fps)
    seen = list(gray)
    for e in impact:  # the scene goes on behind them: no cut, and nothing the camera could be read from
        cuts -= set(range(e.start, e.end + 2))
        seen[e.start : e.end + 1] = [gray[e.start - 1]] * (e.end - e.start + 1)
    poses, trust = camera.path(seen, cuts)
    left = camera.leftover(im, poses, cuts)
    light = np.array([g.mean() for g in gray])
    s = Scan(fr, changed, poses, trust, left, light, [], _held(changed, fr.clip.fps), camera.halves(seen))
    s.events += [Event("cut", i, i, "hard cut", 9) for i in sorted(cuts)]
    s.events += impact
    s.events += _freezes(changed, left, cuts) + _bursts(_flashes(gray, poses, fr.scale, cuts))
    if s.firm:
        s.events += [e for e in _shakes(poses, w, h, fr.scale, fr.clip.fps, cuts) if _shared(e, s)]
    for e in s.events:
        if e.kind == "hitstop" and e.end - e.start + 1 > 0.4 * fr.clip.fps:
            e.kind = "pause"  # too long to be felt as an impact
    s.events.sort(key=lambda e: (e.start, e.kind))
    return s


def _impact_frames(images: np.ndarray, fps: float) -> list[Event]:
    """A few drawings in pure black and white in the middle of a scene, as anime and games put on a big hit."""
    dark = np.array([(i.max(axis=2) < 50).mean() for i in images])
    white = np.array([(i.min(axis=2) > 205).mean() for i in images])
    pure, out, i = dark + white, [], 1
    while i < len(images) - 1:
        if pure[i] <= 0.75:
            i += 1
            continue
        j = i
        while j + 1 < len(images) and pure[j + 1] > 0.75:
            j += 1
        sudden = pure[i] - pure[i - 1] > 0.35 and j + 1 < len(images) and pure[j] - pure[j + 1] > 0.35
        if sudden and j - i + 1 <= max(3, 0.3 * fps):
            if white[i : j + 1].max() < 0.05:
                out.append(
                    Event(
                        "blackout",
                        i,
                        j,
                        f"the whole picture goes dark for {j - i + 1} frames, then the light is back at once",
                        7,
                    )
                )
            else:
                order = itertools.groupby("white" if white[k] > dark[k] else "black" for k in range(i, j + 1))
                kinds = ", then ".join(f"{len(list(g))}x {k}" for k, g in order)
                text = f"{j - i + 1} drawings in pure black and white: {kinds}"
                out.append(Event("impact frames", i, j, text, 9))
        i = j + 1
    return out


def _held(changed: np.ndarray, fps: float) -> str:
    same = changed < 4e-4
    runs, i = [], 1
    while i < len(changed):
        j = i
        while j + 1 < len(changed) and same[j + 1]:
            j += 1
        if not same[i]:
            runs.append(j - i + 1)
        i = j + 1
    if len(runs) < 6:
        if len(changed) < 24 or same[1:].mean() < 0.5:
            return f"unknown: {len(runs)} new pictures in {len(changed)} frames are too few to tell"
        return f"almost nothing changes: {len(runs)} new pictures in {len(changed)} frames"
    short = [r for r in runs if r <= 6]
    count = {k: short.count(k) for k in sorted(set(short))}
    top = max(count, key=count.get)
    share = count[top] / len(runs)
    if top == 1 and share > 0.8:
        return f"every frame is new ({fps:.4g} pictures per second)"
    if top == 1 and share > 0.6:
        return f"every frame is new in {share:.0%} of the cases ({fps:.4g} pictures per second), the others are held longer"
    if share > 0.6:
        return f"new picture every {top} frames in {share:.0%} of the cases ({fps / top:.4g} pictures per second: {'on twos' if top == 2 else f'on {top}s'})"
    return "mixed: " + ", ".join(f"{v} pictures held {k} frame{'s' * (k > 1)}" for k, v in count.items())


def _lengths(flags: np.ndarray) -> list[int]:
    edge = np.flatnonzero(np.diff(np.r_[0, flags.astype(int), 0]))
    return (edge[1::2] - edge[::2]).tolist()


def _freezes(changed, left, cuts) -> list[Event]:
    """Standing still between two motions. Stopping within one frame is a hit stop; slowing down into it is a held pose."""
    out, n, i = [], len(left), 2
    while i < n - 2:
        before = float(np.median(np.sort(left[max(1, i - 6) : i])[-4:]))
        if before < 0.004 or left[i] > 0.4 * before or i in cuts:
            i += 1
            continue
        j, spikes = i, 0
        while j + 1 < n and j - i < 90:
            if left[j + 1] <= 0.4 * before:
                j += 1
            elif (
                spikes == 0
                and j > i
                and j + 2 < n
                and left[j + 1] < before
                and max(left[j], left[j + 2]) <= 0.05 * before
            ):
                j, spikes = (
                    j + 2,
                    1,
                )  # a flash between two frames that stand still; the next drawing of a slow cycle is none
            else:
                break
        long, quiet = j - i + 1, float(np.median(left[i : j + 1]))
        after = float(np.median(left[j + 1 : j + 4])) if j + 1 < n else 0.0
        if long >= 3 and after > max(1.8 * quiet, 0.004):
            # a hit stop halts a strong motion within one frame and lets go as suddenly; drawings held in a calm scene do not
            around = left[max(1, i - 60) : j + 61]
            strong = max(0.012, 2.5 * float(np.median(around)))
            full = (
                float(np.median(changed[i : j + 1])) < 1e-3
            )  # a thousandth of the picture is the noise of a recording
            # where the picture never rests otherwise, standing completely still is meant to be felt, however lively the scene is
            others = np.r_[changed[max(1, i - 60) : i], changed[j + 1 : j + 61]]
            alone = full and float((others < 1e-3).mean()) < 0.05
            sudden = (
                left[i] < 0.35 * left[i - 1]
                and left[j + 1] > 2 * max(left[j], quiet)
                and (alone or left[max(1, i - 3) : i].max() > strong)
            )
            # in hand-drawn animation every drawing stands for a few frames: then a stop of that length is only its rhythm
            lo = max(1, i - 60)
            rests = _lengths(np.r_[left[lo:i] <= 0.4 * before, False, left[j + 1 : j + 61] <= 0.4 * before])
            # a freeze stands still in each of its frames; motion that only gets smaller or comes in steps does not
            moves = np.sort(left[i : j + 1])[: long - spikes] > 0.25 * before
            sudden = sudden and not moves.any() and sum(0.6 * long <= r <= 1.7 * long for r in rests) < 3
            what = "the whole picture" if full else "the action; effects, HUD or camera go on"
            if sudden and long <= 40:
                out.append(
                    Event(
                        "hitstop",
                        i,
                        j,
                        f"sudden freeze of {long} frames ({what})",
                        7 + min(2, before * 30),
                        values=dict(frames=long, full=full),
                    )
                )
            elif quiet < min(0.25 * before, 0.05) and moves.mean() < 0.15 and 6 <= long <= 60:
                out.append(
                    Event(
                        "pause",
                        i,
                        j,
                        f"held pose or drawing, still for about {long} frames, then goes on",
                        2 + min(2, after * 30),
                        values=dict(frames=long),
                    )
                )
        i = j + 1
    return out


def _bursts(flashes: list[Event]) -> list[Event]:
    """An explosion lights and darkens many places within a few frames: that is one event, told by its strongest moments."""
    groups: list[list[Event]] = []
    for e in sorted(flashes, key=lambda e: e.start):
        if groups and e.start - max(o.end for o in groups[-1]) <= 3:
            groups[-1].append(e)
        else:
            groups.append([e])
    out = []
    for g in groups:
        if len(g) < 4:
            out += g
            continue
        x, y = min(e.box[0] for e in g), min(e.box[1] for e in g)
        box = (x, y, max(e.box[0] + e.box[2] for e in g) - x, max(e.box[1] + e.box[3] for e in g) - y)
        start, best = g[0].start, sorted(g, key=lambda e: -abs(e.values["levels"]) * e.values["share"])[:4]
        told = ", ".join(
            f"+{e.start - start} {'brighter' if e.values['levels'] > 0 else 'darker'} by {abs(e.values['levels']):.0f} on {e.values['share']:.0%}"
            for e in sorted(best, key=lambda e: e.start)
        )
        text = f"burst of light, {len(g)} flares and dark spots; strongest, in frames after the start: {told}"
        out.append(
            Event("flash", start, max(e.end for e in g), text, max(e.weight for e in g), box, dict(count=len(g)))
        )
    return out


def _flashes(gray, poses, scale, cuts) -> list[Event]:
    """Parts of the picture that jump to bright or dark within a frame or two and fall back."""
    n = len(gray)
    h, w = gray[0].shape
    rows, cols = 18, 32
    grid = np.stack([cv2.resize(g, (cols, rows), interpolation=cv2.INTER_AREA) for g in gray]).astype(np.float32)
    out, busy = [], np.full((rows, cols), -1)
    for i in range(1, n - 1):
        if i in cuts:
            continue
        ref = grid[max(0, i - 3) : i].mean(axis=0)
        jump = grid[i] - ref
        hit = (np.abs(jump) > 28) & (busy < i)
        if hit.sum() < 3:
            continue
        count, labels, stats, _ = cv2.connectedComponentsWithStats(hit.astype(np.uint8), connectivity=8)
        for c in range(1, count):
            x, y, bw, bh, area = stats[c]
            if area < 3:
                continue
            m = labels == c
            size = float(jump[m].mean())
            series = grid[i : min((c for c in cuts if c > i), default=n), m].mean(axis=1) - float(ref[m].mean())
            peak = int(np.argmax(np.abs(series[:8]))) if len(series) else 0
            top = series[peak]
            back = np.flatnonzero(np.abs(series[peak:]) < 0.5 * abs(top))
            if not len(back) or back[0] + peak > 45:
                continue  # it stays: something moved there or the scene changed
            gone = int(back[0] + peak)
            busy[max(0, y - 1) : y + bh + 1, max(0, x - 1) : x + bw + 1] = i + gone
            share = area / (rows * cols)
            if share < 0.06 or abs(top) < 20:
                continue
            box = tuple(int(v * scale) for v in (x * w / cols, y * h / rows, bw * w / cols, bh * h / rows))
            what = "brighter" if size > 0 else "darker"
            out.append(
                Event(
                    "flash",
                    i,
                    i + gone - 1,
                    f"{share:.0%} of the picture turns {what} by {abs(top):.0f}/255, half gone after {gone} frames",
                    share * abs(top) / 25 + abs(top) / 120,
                    box,
                    dict(share=round(float(share), 3), levels=round(float(top))),
                )
            )
    return out


def _shared(e: Event, s: Scan) -> bool:
    """A screen shake takes every half of the picture with it. Where layers slide past each other the path only jumps between them."""
    h, w = s.size
    shift = camera.describe(s.poses, w, h, 1)[0]
    span = slice(max(1, e.start), e.end + 2)
    step = np.diff(shift, axis=0, prepend=shift[:1])[span]
    off = np.linalg.norm(s.alone[span, :, 2:] - step[:, None], axis=2)
    parts = []
    for k in range(off.shape[1]):
        ok = ~np.isnan(off[:, k])
        if ok.mean() > 0.5:
            parts.append(off[ok, k].sum() / max(1e-6, np.linalg.norm(step[ok], axis=1).sum()))
    return len(parts) < 2 or float(np.median(parts)) < 0.58


def _shakes(poses, w, h, scale, fps, cuts) -> list[Event]:
    shift, _zoom, _roll = camera.describe(poses, w, h, scale)
    n = len(shift)
    if n < 12:
        return []
    k = 6
    calm = np.zeros_like(shift)
    for a, b in itertools.pairwise([0, *sorted(cuts), n]):
        if b - a < 2:
            calm[a:b] = shift[a:b]
            continue
        # beyond its ends a shot goes on as it came, or a steady pan would look like a jump there
        long = np.pad(shift[a:b], ((k, k), (0, 0)), mode="reflect", reflect_type="odd")
        calm[a:b] = [np.median(long[i : i + 2 * k + 1], axis=0) for i in range(b - a)]
    off = shift - calm
    size = np.hypot(off[:, 0], off[:, 1])
    limit = max(1.5, 5 * float(np.median(size)))
    out, i = [], 0
    while i < n:
        if size[i] <= limit:
            i += 1
            continue
        j = last = i
        while j + 1 < n and j + 1 - last <= 6 and j + 1 not in cuts:
            j += 1
            if size[j] > limit:
                last = j
        turns = np.sum(
            np.diff(np.sign(np.where(np.abs(off[i : last + 1]) > 0.4 * limit, off[i : last + 1], 0)), axis=0) != 0
        )
        if last - i >= 3 and turns >= 3:
            part = size[i : last + 1]
            top = float(part.max())
            tops = np.array(
                [q for q in range(len(part)) if part[q] >= part[max(0, q - 2) : q + 3].max() and part[q] > 0.08 * top]
            )
            slope = np.polyfit(tops, np.log(part[tops]), 1)[0] if len(tops) > 2 else 0
            fade = (
                f"fades to 1/e in {-1 / slope:.0f} frames ({-1000 / slope / fps:.0f} ms)"
                if slope < -0.02
                else "does not fade"
            )
            moves = np.linalg.norm(np.diff(shift[max(0, i - 1) : last + 1], axis=0), axis=1)
            stay = np.diff(np.flatnonzero(moves > 0.25 * max(moves.max(), 1e-9)))
            step = int(np.median(stay)) if len(stay) else 1
            sides = np.abs(off[i : last + 1]).max(axis=0)
            out.append(
                Event(
                    "shake",
                    i,
                    last,
                    f"screen shake up to {top:.0f} px (x {sides[0]:.0f}, y {sides[1]:.0f}), {fade}, new offset every {step} frame{'s' * (step > 1)}, ends after {last - i + 1} frames",
                    5 + min(4, top / 8),
                    values=dict(peak=top, step=step),
                )
            )
        i = last + 1
    return out


def tracks(s: Scan) -> list[tuple[str, list[curves.Fit]]]:
    """The slow part of the camera as phases, shot by shot: how far the picture (not the camera) moves."""
    fr = s.frames
    if not s.firm:
        return []
    h, w = fr.images[0].shape[:2]
    shift, zoom, roll = camera.describe(s.poses, w, h, fr.scale)
    f = np.asarray(fr.numbers)
    shaking = np.zeros(len(fr), bool)
    for e in s.events:
        if e.kind == "shake":
            shaking[e.start : e.end + 1] = True
    out = []
    for name, y, floor in (
        ("picture shift x [px]", shift[:, 0], max(1.0, fr.scale)),
        ("picture shift y [px]", shift[:, 1], max(1.0, fr.scale)),
        ("zoom", zoom, 0.004),
        ("roll [deg]", roll, 0.25),
    ):
        fits: list[curves.Fit] = []
        for a, b in s.shots():
            if b - a < 5 or a in s.layers:
                continue
            here, still = y[a:b], ~shaking[a:b]
            if "shift" in name and still.any() and not still.all():
                here = np.interp(f[a:b], f[a:b][still], here[still])
            if np.ptp(here) > 2.5 * floor:
                fits += curves.explain(f[a:b], here, fr.clip.fps, floor)
        if fits:
            out.append((name, fits))
    return out


def sounds(wave: np.ndarray, rate: int, most: int = 16) -> list[dict]:
    """Attacks in the sound, with level, length and whether they are dull or bright."""
    hop, size = 256, 1024
    if len(wave) < 4 * size or np.abs(wave).max() < 1e-3:
        return []
    pad = np.pad(wave, (size // 2, size))
    spec = np.stack([np.abs(np.fft.rfft(pad[i : i + size] * np.hanning(size))) for i in range(0, len(wave), hop)])
    log = np.log1p(80 * spec)
    flux = np.r_[0, np.maximum(np.diff(log, axis=0), 0).mean(axis=1)]
    level = 20 * np.log10(np.sqrt((spec**2).mean(axis=1)) + 1e-6)
    level -= level.max()
    freqs = np.fft.rfftfreq(size, 1 / rate)
    out = []
    for i in range(1, len(flux) - 1):
        near = flux[max(0, i - 12) : i + 13]
        if flux[i] < near.max() or flux[i] < np.median(near) + 0.08 or level[min(len(level) - 1, i + 2)] < -45:
            continue
        top = int(i + np.argmax(level[i : i + 8]))
        fall = np.flatnonzero(level[top:] < level[top] - 12)
        body = spec[i : i + 6].mean(axis=0) ** 2
        out.append(
            dict(
                t=i * hop / rate,
                db=float(level[top]),
                ms=1000 * int(fall[0]) * hop / rate if len(fall) else None,  # None: it is not over at the end
                hz=float((freqs * body).sum() / max(body.sum(), 1e-9)),
                force=float(flux[i]),
            )
        )
    for a, b in itertools.pairwise(out):
        if a["ms"] is not None and a["t"] + a["ms"] / 1000 > b["t"]:
            a["ms"] = None  # the next one sounds into it: its own length cannot be heard
    keep = sorted(out, key=lambda o: -o["force"] - o["db"] / 60)[:most]
    return sorted(keep, key=lambda o: o["t"])
