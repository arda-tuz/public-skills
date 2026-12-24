"""Rebuild against original: which moment differs, in what way, by how much. Numbers first, then the worst moments side by side."""

from __future__ import annotations

from dataclasses import replace

import cv2
import numpy as np

from . import camera, sheets
from .clip import Clip, Frames
from .events import Scan


def _small(im: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(
        cv2.resize(im, (96, 54), interpolation=cv2.INTER_AREA).astype(np.float32) / 255, cv2.COLOR_BGR2Lab
    )
    return cv2.GaussianBlur(lab, (0, 0), 1)


def lag(a: np.ndarray, b: np.ndarray, reach: int = 20) -> tuple[int, float, float]:
    """Shift of b against a in frames that fits best, its correlation, and the correlation without a shift."""
    n = min(len(a), len(b))
    a, b = (np.sqrt(v[:n]) for v in (a, b))

    def corr(k):
        x, y = (a[: n - k], b[k:]) if k >= 0 else (a[-k:], b[: n + k])
        return float(np.corrcoef(x, y)[0, 1]) if len(x) > 8 and x.std() > 1e-6 and y.std() > 1e-6 else 0.0

    all_ = {k: corr(k) for k in range(-reach, reach + 1) if n - abs(k) > 10}
    best = max(all_, key=lambda k: all_[k] - 0.002 * abs(k)) if all_ else 0
    return best, all_.get(best, 0.0), all_.get(0, 0.0)


def shape(view: tuple, other: Clip) -> list[str]:
    one, two = view[2] / view[3], other.width / other.height
    if abs(one / two - 1) < 0.01:
        return []
    return [
        f"SHAPE differs: original {view[2]:g}x{view[3]:g} ({one:.2f} wide to 1 high), rebuild {other.width}x{other.height} ({two:.2f} to 1). It is stretched to fit for what follows, so everything in it is out of proportion"
    ]


def by_time(a: Frames, b: Frames, start: float, begin: float) -> tuple[tuple[Frames, Frames], list[str]]:
    """Two videos with other frame rates, or uneven frame times: the frames that are shown at the same time, on the slower clock."""
    ta, tb = a.times - start, b.times - begin
    until = min(ta[-1] + 0.5 / a.clip.fps, tb[-1] + 0.5 / b.clip.fps)
    clock = min((ta, tb), key=lambda t: (t <= until).sum())
    clock = clock[clock <= until]
    fps = (len(clock) - 1) / float(clock[-1] - clock[0]) if len(clock) > 1 else a.clip.fps

    def at(fr: Frames, own: np.ndarray) -> Frames:
        k = np.clip(np.searchsorted(own, clock), 1, len(own) - 1)
        k -= clock - own[k - 1] <= own[k] - clock
        return replace(
            fr, clip=replace(fr.clip, fps=fps), first=int(fr.numbers[k[0]]), times=fr.times[k], images=fr.images[k], numbers=fr.numbers[k],
        )  # fmt: skip

    said = [
        f"RATE original {a.clip.fps:.4g} fps, rebuild {b.clip.fps:.4g} fps: compared by time, on {len(clock)} moments ({fps:.4g} per second). Frame numbers below are those of the original, or of the rebuild where it says so; lengths count these moments"
    ]
    if abs(ta[-1] - tb[-1]) > 2 / fps:
        said.append(
            f"LENGTH original {ta[-1] + 1 / a.clip.fps:.2f} s, rebuild {tb[-1] + 1 / b.clip.fps:.2f} s: the first {until:.2f} s are compared"
        )
    return (at(a, ta), at(b, tb)), said


def _tempo(a: np.ndarray, b: np.ndarray, plain: float, moved: float) -> list[str]:
    """Whether the rebuild is the same action played faster or slower."""
    best = (plain, 1.0)
    at = np.arange(len(a))
    for speed in np.arange(0.5, 2.01, 0.01):
        inside = at * speed <= len(b) - 1
        if inside.sum() < max(20, 0.5 * len(a) / max(speed, 1)):
            continue
        x, y = np.sqrt(a[inside]), np.sqrt(np.interp(at[inside] * speed, np.arange(len(b)), b))
        c = float(np.corrcoef(x, y)[0, 1]) if x.std() > 1e-6 and y.std() > 1e-6 else 0.0
        best = max(best, (c, float(speed)))
    c, speed = best
    if (
        abs(speed - 1) < 0.03 or c < 0.6 or c < plain + 0.15 or c < moved + 0.05
    ):  # only later or earlier is not another speed
        return []
    # it runs through b in steps of `speed`: below 1 the rebuild takes longer for the same action
    return [
        f"SPEED the rebuild fits best if it is played {speed:.2f} times as fast ({c:.2f} instead of {plain:.2f}): its action is too {'slow' if speed > 1 else 'fast'}"
    ]


def report(a: Scan, b: Scan, view: tuple) -> tuple[list[str], dict[str, np.ndarray]]:
    """Lines of text and sheets, original next to rebuild: worst moments, worst places, full-size crops of the strongest moments."""
    fa, fb = a.frames, b.frames
    n = min(len(fa), len(fb))
    out = []
    if len(fa) != len(fb):
        out.append(f"LENGTH original {len(fa)} frames, rebuild {len(fb)}: the first {n} are compared")
    size = (fa.images[0].shape[1], fa.images[0].shape[0])
    ims = [
        i if (i.shape[1], i.shape[0]) == size else cv2.resize(i, size, interpolation=cv2.INTER_AREA)
        for i in fb.images[:n]
    ]
    la, lb = (np.stack([_small(i) for i in v]) for v in (fa.images[:n], ims))
    gap = np.linalg.norm(la - lb, axis=3)  # colour difference per place
    each = gap.mean(axis=(1, 2))
    out.append(
        f"PICTURE mean colour difference {each.mean():.1f} dE (worst frame {fa.numbers[int(each.argmax())]}: {each.max():.1f}); under 2 is hard to see"
    )
    k, c, c0 = lag(a.changed[:n], b.changed[:n])
    out.append(
        f"RHYTHM the amount of change per frame correlates {c0:.2f}"
        + (f"; {c:.2f} if the rebuild is moved by {-k:+d} frames" if k and c > c0 + 0.03 else "")
    )
    out += _tempo(a.changed, b.changed, c0, max(c, c0))
    ea, eb = float(a.changed[:n].mean()), float(b.changed[:n].mean())
    if min(ea, eb) < 1e-4 < 10 * max(ea, eb):
        out.append(f"ENERGY the {'original' if ea < eb else 'rebuild'} stands almost still, the other one does not")
    elif not 0.8 < (eb + 1e-6) / (ea + 1e-6) < 1.25:
        out.append(f"ENERGY rebuild moves {eb / max(ea, 1e-6):.2f} times as much of the picture as the original")
    mean = (lb - la).mean(axis=(0, 1, 2))
    names = ("lightness", "green-red", "blue-yellow")
    off = [f"{t} {v:+.1f}" for t, v in zip(names, mean, strict=True) if abs(v) > 1.5]
    chroma = [float(np.hypot(v[..., 1], v[..., 2]).mean()) for v in (la, lb)]
    if abs(chroma[1] - chroma[0]) > 2:
        off.append(f"saturation {chroma[1] - chroma[0]:+.1f} of {chroma[0]:.0f}")
    out += _white(list(fa.images[:n]), ims, fa.numbers)
    out.append("COLOUR " + (", ".join(off) if off else "no overall shift"))
    where, boxes = _places(list(fa.images[:n]), ims, fa.scale)
    cuts = {e.start for v in (a, b) for e in v.events if e.kind == "cut"}
    gray = ([cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in v] for v in (fa.images[:n], ims))
    moved, known, share = camera.apart(*gray, cuts)
    moved[:, :2] *= fa.scale
    out += where + _events(a, b, n, moved, known) + _camera(moved, known, share, fa.numbers)
    worst: list[int] = []
    for i in np.argsort(-each):
        if len(worst) == 4 or each[i] < 1:
            break
        if all(abs(int(i) - w) > max(4, n // 20) for w in worst):
            worst.append(int(i))
    worst = sorted(worst) or [n // 2]
    cells, labels = [], []
    for i in worst:
        diff = cv2.absdiff(fa.images[i], ims[i])
        cells += [fa.images[i], ims[i], np.clip(diff.astype(np.int32) * 3, 0, 255).astype(np.uint8)]
        y, x = np.unravel_index(int(cv2.GaussianBlur(gap[i], (0, 0), 3).argmax()), gap[i].shape)
        labels += [f"{fa.numbers[i]} original", f"{fb.numbers[i]} rebuild", "difference x3"]
        out.append(
            f"WORST frame {fa.numbers[i]}: {each[i]:.1f} dE, most around x {int((x + 0.5) * fa.clip.width / 96)}, y {int((y + 0.5) * fa.clip.height / 54)}"
        )
    pictures = {"moments": sheets.grid(cells, labels, 3)}
    full = _Pairs(fa, fb, view)
    if boxes:
        pictures["places"] = full.sheet([(n // 2, box) for box in boxes], 360)
    if hits := _hits(a, n, gap, full):
        pictures["strongest"] = full.sheet(hits, 512)
    return out, pictures


class _Pairs:
    """The same part of the same frame out of both videos, at full size."""

    def __init__(self, fa, fb, view: tuple):
        self.fa, self.fb, self.view = fa, fb, view
        x, y = fb.clip.width / view[2], fb.clip.height / view[3]
        self.ratio = (x, y, x, y)

    def sheet(self, cuts: list[tuple[int, tuple]], longest: int) -> np.ndarray:
        crops, names = [], []
        for k, box in cuts:
            inside = (box[0] + self.view[0], box[1] + self.view[1], box[2], box[3])
            size = [v * longest // max(box[2:]) for v in box[2:]] if longest < max(box[2:]) else list(box[2:])
            for fr, crop, who in (
                (self.fa, inside, "original"),
                (self.fb, tuple(v * q for v, q in zip(box, self.ratio, strict=True)), "rebuild"),
            ):
                crop = tuple(int(v) for v in crop)
                im = sheets.pick(fr.clip, [int(fr.numbers[k])], crop[2], crop)[0]
                crops.append(cv2.resize(im, size, interpolation=cv2.INTER_AREA))
                names.append(f"{fr.numbers[k]} at {','.join(map(str, box))} {who}")
        return sheets.grid(crops, names, 2 if longest > 400 else 4)


def _hits(a: Scan, n: int, gap: np.ndarray, full: _Pairs) -> list[tuple[int, tuple]]:
    """The strongest moments of the original, at most 4, cropped to where they happen and rather where the rebuild is off."""
    h, w = gap.shape[1:]
    width, height = full.view[2], full.view[3]
    side = (min(512, width), min(384, height))
    always = np.median(gap, axis=0)  # what differs all the time is on the sheet of places
    cuts = {e.start for e in a.events if e.kind == "cut"}
    found = []
    for i in range(2, n):
        if {i, i - 1} & cuts:
            continue
        moved = camera.change(a.frames.images[i], a.frames.images[i - 2]).astype(np.float32)
        heat = cv2.resize(moved, (w, h), interpolation=cv2.INTER_AREA) * (1 + np.maximum(gap[i] - always, 0) / 10)
        heat = cv2.blur(heat, (max(1, side[0] * w // width), max(1, side[1] * h // height)))
        y, x = np.unravel_index(int(heat.argmax()), heat.shape)
        left = int(np.clip((x + 0.5) * width / w - side[0] / 2, 0, width - side[0]))
        top = int(np.clip((y + 0.5) * height / h - side[1] / 2, 0, height - side[1]))
        found.append((float(heat.max()), i, (left, top, *side)))
    chosen: list[tuple[int, tuple]] = []
    for heat, i, box in sorted(found, reverse=True):
        if len(chosen) < 4 and heat > 4 and all(abs(i - k) > max(6, n // 25) for k, _ in chosen):
            chosen.append((i, box))
    return sorted(chosen)


def _white(a: list[np.ndarray], b: list[np.ndarray], numbers: np.ndarray) -> list[str]:
    """Light so strong that it swallows drawing, or so weak that the burst is missing."""
    out = []
    low = [[im.min(axis=2) for im in v] for v in (a, b)]
    for word, one, other in (("more", low[1], low[0]), ("less", low[0], low[1])):
        # clearly white here and clearly not there: a value on the edge of white counts for neither
        only = np.array([((p > 240) & (q < 220)).mean() * 100 for p, q in zip(one, other, strict=True)])
        i = int(only.argmax())
        own = float((low[0][i] > 240).mean() * 100)
        if only[i] > max(0.5, 0.15 * own):
            out.append(
                f"WHITE {word} burnt-out picture than the original, most in frame {numbers[i]}: {only[i]:.1f}% of the picture (the original has {own:.1f}%)"
                + ("; look whether lines and outlines inside the light are lost" if word == "more" else "")
            )
    return out


def _places(
    a: list[np.ndarray], b: list[np.ndarray], ratio: float
) -> tuple[list[str], list[tuple[int, int, int, int]]]:
    """Where the picture differs all the time, not in one moment: light, colour and fine detail per part of the picture."""
    h, w = a[0].shape[:2]
    at = np.unique(np.linspace(0, len(a) - 1, 12).round().astype(int))
    alike, light, tint = (np.zeros((h, w), np.float32) for _ in range(3))
    fine = [np.zeros((h, w), np.float32) for _ in range(2)]

    def soft(v, sigma=1.5):
        return cv2.GaussianBlur(v, (0, 0), sigma)

    for i in at:
        x, y = (cv2.cvtColor(v[i].astype(np.float32) / 255, cv2.COLOR_BGR2Lab) for v in (a, b))
        p, q = x[..., 0] * 2.55, y[..., 0] * 2.55
        mp, mq = soft(p), soft(q)
        vp, vq, both = soft(p * p) - mp * mp, soft(q * q) - mq * mq, soft(p * q) - mp * mq
        alike += (2 * mp * mq + 6.5) * (2 * both + 58.5) / ((mp * mp + mq * mq + 6.5) * (vp + vq + 58.5)) / len(at)
        light += soft(y[..., 0] - x[..., 0], 6) / len(at)
        tint += np.linalg.norm(soft(y[..., 1:] - x[..., 1:], 6), axis=2) / len(at)
        fine[0] += np.maximum(vp, 0) / len(at)
        fine[1] += np.maximum(vq, 0) / len(at)
    out = [f"STRUCTURE {alike.mean():.2f} alike (1 = the same shapes and textures everywhere)"]
    cols, rows = (6, 4) if w >= h else (4, 6)
    parts = []
    for r in range(rows):
        for c in range(cols):
            box = slice(r * h // rows, (r + 1) * h // rows), slice(c * w // cols, (c + 1) * w // cols)
            d0, d1 = (float(np.sqrt(v[box].mean())) for v in fine)
            miss = float(np.log2((d1 + 1) / (d0 + 1)))
            shift, hue = float(light[box].mean()), float(tint[box].mean())
            weight = abs(shift) + hue + 6 * abs(miss) + 0.25 * d0 * (1 - float(alike[box].mean()))
            parts.append((weight, box, shift, hue, d1 / max(d0, 0.5), float(alike[box].mean())))
    boxes = []
    for weight, (ys, xs), shift, hue, share, same in sorted(parts, key=lambda v: -v[0])[:4]:
        if weight < 3:
            break
        said = [f"{same:.2f} alike"]
        said += [f"{'lighter' if shift > 0 else 'darker'} by {abs(shift):.0f} of 100"] if abs(shift) > 1.5 else []
        said += [f"other tint ({hue:.0f} dE)"] if hue > 2.5 else []
        said += [f"{share:.0%} of the fine detail"] if not 0.75 < share < 1.33 else []
        box = [round(v * ratio) for v in (xs.start, ys.start, xs.stop - xs.start, ys.stop - ys.start)]
        out.append(f"PLACE {','.join(map(str, box))}: rebuild is {', '.join(said)}")
        boxes.append(tuple(box))
    return out, boxes


def _rests(s: Scan, e) -> bool:
    """Whether the other video is about still during a freeze too, even where it was not worth an event there."""
    around = np.r_[s.left[max(1, e.start - 6) : e.start], s.left[e.end + 1 : e.end + 7]]
    inside = s.left[e.start + 1 : e.end]
    return len(around) > 0 and len(inside) > 0 and float(np.median(inside)) < 0.4 * float(np.median(around))


def _glow(s: Scan, e) -> np.ndarray:
    """Brightness (0-255) in the place of a flash, against the frames just before it."""
    x, y, w, h = (round(v / s.frames.scale) for v in e.box)
    lo = max(0, e.start - 3)
    y0 = np.array([im[y : y + h, x : x + w].mean() for im in s.frames.images[lo : e.end + 4]])
    return y0 - y0[: max(1, e.start - lo)].mean()


def _events(a: Scan, b: Scan, n: int, moved: np.ndarray, known: np.ndarray) -> list[str]:
    def shake(e) -> bool | None:
        """Whether both videos shake alike during this event, None where it cannot be told."""
        span = slice(max(1, e.start - 1), min(n, e.end + 2))
        if known[span].mean() < 0.6:
            return None
        # bool: numpy's own False is not the False that `is` looks for
        return bool(np.hypot(*moved[span, :2].T)[known[span]].max() <= max(1, 0.2 * e.values.get("peak", 0)))

    theirs, free = ([e for e in s.events if e.start < n] for s in (a, b))
    out, good = [], 0
    for e in theirs:
        if e.kind == "shake" and (alike := shake(e)) is not False:
            good += bool(alike)
            if alike is None:
                out.append(
                    f"shake at frame {a.frames.numbers[e.start]} cannot be compared: too little to hold on to in one of the videos"
                )
            free = [o for o in free if o.kind != "shake" or o.start > e.end or o.end < e.start]
            continue
        if e.kind in ("hitstop", "pause") and _rests(b, e):
            good += 1
            free = [o for o in free if o.kind != e.kind or o.start > e.end or o.end < e.start]
            continue
        near = [o for o in free if o.kind == e.kind and abs(o.start - e.start) <= 15]
        where = a.frames.numbers[e.start]
        if e.kind == "flash" and e.box:
            x, y = _glow(a, e), _glow(b, e)
            k, m = (int(np.abs(v).argmax()) for v in (x, y))
            if abs(k - m) <= 1 and abs(x - y).max() <= 0.35 * abs(x[k]):
                good += 1
                free = [o for o in free if o not in near]
                continue
            if not near:
                first = a.frames.numbers[max(0, e.start - 3)]
                out.append(
                    f"flash at frame {where} differs: {e.text}. In this place ({','.join(map(str, e.box))}) the original goes "
                    f"{x[k]:+.0f} by frame {first + k}, the rebuild {y[m]:+.0f} by frame {first + m}, and {y[k]:+.0f} at frame {first + k}"
                )
                continue
        if not near:
            out.append(f"MISSING {e.kind} at frame {where}: {e.text}")
            continue
        o = min(near, key=lambda o: abs(o.start - e.start) + 0.3 * abs((o.end - o.start) - (e.end - e.start)))
        free.remove(o)
        late, longer = o.start - e.start, (o.end - o.start) - (e.end - e.start)
        same_size = "peak" not in e.values or abs(o.values["peak"] - e.values["peak"]) < max(2, 0.25 * e.values["peak"])
        if abs(late) <= 1 and abs(longer) <= max(1, 0.15 * (e.end - e.start + 1)) and same_size:
            good += 1
        else:
            out.append(
                f"EVENT {e.kind} at frame {where}: rebuild {late:+d} frames, length {longer:+d}; original: {e.text}; rebuild: {o.text}"
            )
    out += [
        f"EXTRA {o.kind} at frame {b.frames.numbers[o.start]} of the rebuild: {o.text}"
        for o in free
        if o.weight >= 1
        and not (o.kind in ("hitstop", "pause") and _rests(a, o))
        and not (o.kind == "shake" and shake(o) is not False)
    ]
    return [
        f"EVENTS {good} of {len(theirs)} match (start within 1 frame, same length and size)",
        *out,
    ]


def _camera(moved: np.ndarray, known: np.ndarray, share: float, numbers: np.ndarray) -> list[str]:
    if known[1:].mean() < 0.5:
        return ["CAMERA not compared: too few places can be followed in both videos; compare the ground by eye"]
    out = []
    for name, d, limit, unit in (
        ("shift", np.hypot(*np.cumsum(moved[:, :2], axis=0).T), 3, "px"),
        ("zoom", np.abs(np.cumsum(moved[:, 2])) * 100, 1.5, "%"),
        ("roll", np.abs(np.cumsum(moved[:, 3])), 0.5, "deg"),
    ):
        if d.max() > limit:
            i = int(d.argmax())
            out.append(
                f"CAMERA {name} differs by up to {d.max():.1f} {unit} (frame {numbers[i]}), {np.median(d):.1f} in the middle"
            )
    if out and share < 0.5:
        return [
            "CAMERA no common difference: the picture moves in layers of their own speed; compare them with `slice` along the same line in both videos"
        ]
    return out or ["CAMERA matches, place by place"]
