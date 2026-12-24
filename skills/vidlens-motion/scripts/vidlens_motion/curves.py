"""Turns a measured value per frame into phases a programmer can type in: hold, linear, eased, spring, bounce, wobble, decay."""

from __future__ import annotations

import itertools
import multiprocessing
import os
import sys
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import least_squares

NAMED = {
    "linear": (0.0, 0.0, 1.0, 1.0),
    "ease": (0.25, 0.1, 0.25, 1.0),
    "easeInQuad": (0.11, 0.0, 0.5, 0.0),
    "easeOutQuad": (0.5, 1.0, 0.89, 1.0),
    "easeInOutQuad": (0.45, 0.0, 0.55, 1.0),
    "easeInCubic": (0.32, 0.0, 0.67, 0.0),
    "easeOutCubic": (0.33, 1.0, 0.68, 1.0),
    "easeInOutCubic": (0.65, 0.0, 0.35, 1.0),
    "easeInQuint": (0.64, 0.0, 0.78, 0.0),
    "easeOutQuint": (0.22, 1.0, 0.36, 1.0),
    "easeInOutQuint": (0.83, 0.0, 0.17, 1.0),
    "easeInExpo": (0.7, 0.0, 0.84, 0.0),
    "easeOutExpo": (0.16, 1.0, 0.3, 1.0),
    "easeInOutExpo": (0.87, 0.0, 0.13, 1.0),
    "easeInBack": (0.36, 0.0, 0.66, -0.56),
    "easeOutBack": (0.34, 1.56, 0.64, 1.0),
    "easeInOutBack": (0.68, -0.6, 0.32, 1.6),
}
_U = np.linspace(0, 1, 401)


def bezier(p, x):
    """cubic-bezier(x1, y1, x2, y2) as in CSS."""
    x1, y1, x2, y2 = p
    a, b, c = 3 * (1 - _U) ** 2 * _U, 3 * (1 - _U) * _U**2, _U**3
    return np.interp(np.clip(x, 0, 1), a * x1 + b * x2 + c, a * y1 + b * y2 + c)


def nearest_ease(p) -> tuple[str, float]:
    x = np.linspace(0, 1, 101)
    gaps = {name: float(np.abs(bezier(q, x) - bezier(p, x)).max()) for name, q in NAMED.items()}
    name = min(gaps, key=gaps.get)
    return name, gaps[name]


@dataclass
class Fit:
    kind: str
    start: float  # frames
    end: float
    error: float  # rms in units of the value
    text: str
    values: dict = field(default_factory=dict)
    curve: np.ndarray | None = None

    def plain(self) -> dict:
        """For programs: kind, first and last frame, and the parameters of the curve."""
        rest = {k: v.item() if hasattr(v, "item") else v for k, v in self.values.items() if k != "start"}
        return dict(kind=self.kind, start=round(float(self.start), 1), end=round(float(self.end), 1), **rest)


def _solve(residual, starts, lower, upper):
    best = None
    for s in starts:
        s = np.clip(np.asarray(s, float), np.asarray(lower) + 1e-9, np.asarray(upper) - 1e-9)
        try:
            r = least_squares(residual, s, bounds=(lower, upper), loss="soft_l1", f_scale=1.0, max_nfev=120)
        except ValueError:
            continue
        if best is None or r.cost < best.cost:
            best = r
        if np.square(r.fun).mean() < 1:  # within the noise (residuals are in units of it): no other start can do better
            break
    return best


def _rms(e):
    return float(np.sqrt(np.mean(np.square(e))))


def eased(f, y, noise) -> Fit | None:
    n, a, b = len(f), y[0], y[-1]
    if n < 5:
        return None
    lo, hi = min(y), max(y)
    room = max(hi - lo, 1e-9)

    def model(p):
        return p[0] + (p[1] - p[0]) * bezier(p[4:], (f - p[2]) / p[3])

    starts = [[a, b, f[0], f[-1] - f[0], *q] for q in NAMED.values()]
    lower = [lo - room, lo - room, f[0] - 1.5, max(1.0, 0.2 * (f[-1] - f[0])), 0, -1.0, 0, -1.0]
    upper = [hi + room, hi + room, f[0] + 0.5 * n + 1, 1.35 * (f[-1] - f[0]) + 3, 1, 2.2, 1, 2.2]
    scored = sorted(starts, key=lambda s: _rms(model(s) - y))[:4]
    r = _solve(lambda p: (model(p) - y) / noise, scored, lower, upper)
    if r is None:
        return None
    p = r.x
    free = _rms(model(p) - y)
    for s in scored:
        q = _solve(lambda v, e=s[4:]: (model([*v, *e]) - y) / noise, [s[:4], p[:4]], lower[:4], upper[:4])
        if q is not None and _rms(model([*q.x, *s[4:]]) - y) < max(1.15 * free, 1.1 * noise, 0.003 * room):
            p = np.array([*q.x, *s[4:]])
            break
    name, gap = nearest_ease(p[4:])
    label = f"cubic-bezier({', '.join(f'{v:.2f}' for v in p[4:])})"
    if gap < 0.05:
        label = f"{name} = cubic-bezier({', '.join(f'{v:g}' for v in NAMED[name])})"
    elif gap < 0.12:
        label += f", close to {name}"
    err = _rms(model(p) - y)
    return Fit(
        "ease", p[2], p[2] + p[3], err, f"{p[0]:.4g} -> {p[1]:.4g} in {p[3]:.1f} frames, {label}",
        dict(a=p[0], b=p[1], start=p[2], frames=p[3], bezier=[round(float(v), 3) for v in p[4:]], name=name, gap=gap), model(p),
    )  # fmt: skip


def ballistic(f, y, noise, fps) -> Fit | None:
    if len(f) < 5:
        return None
    c = np.polyfit(f - f[0], y, 2)
    fit = np.polyval(c, f - f[0])
    g, v = 2 * c[0] * fps**2, c[1] * fps
    return Fit(
        "ballistic",
        f[0],
        f[-1],
        _rms(fit - y),
        f"constant acceleration {g:.4g}/s2, start speed {v:.4g}/s",
        dict(acceleration=g, speed=v),
        fit,
    )


def ringing(f, y, noise, fps) -> Fit | None:
    """Damped swing around a resting value: springs, wobbles, squash after a hit; also undamped bobbing."""
    n = len(f)
    if n < 8:
        return None
    t = (f - f[0]) / fps
    if np.ptp(y) < 3 * noise:
        return None
    spec = np.abs(np.fft.rfft((y - y.mean()) * np.hanning(n), 8 * n))
    freqs = np.fft.rfftfreq(8 * n, float(np.median(np.diff(f))) / fps)
    peak = float(freqs[1 + np.argmax(spec[1:])])

    def model(p):
        rest, a, b, decay, hz = p
        w = 2 * np.pi * hz * t
        return rest + np.exp(-decay * t) * (a * np.cos(w) + b * np.sin(w))

    # for a given frequency and decay the rest is a linear problem: try many pairs, refine the best two
    tried = []
    for hz in np.unique(np.clip([*(peak * np.geomspace(0.5, 2, 9)), 1.5, 3, 5, 8, 12], 0.05, fps / 2.6)):
        for d in (0.0, 2.0, 5.0, 9.0, 15.0, 25.0):
            fade, w = np.exp(-d * t), 2 * np.pi * hz * t
            base = np.column_stack([np.ones(n), fade * np.cos(w), fade * np.sin(w)])
            c = np.linalg.lstsq(base, y, rcond=None)[0]
            tried.append((_rms(base @ c - y), [*c, d, hz]))
    starts = [p for _, p in sorted(tried, key=lambda v: v[0])[:2]]
    span = max(np.ptp(y), 1e-9)
    lower = [min(y) - span, -6 * span, -6 * span, 0.0, 0.05]
    r = _solve(lambda p: (model(p) - y) / noise, starts, lower, [max(y) + span, 6 * span, 6 * span, 60, fps / 2.5])
    if r is None:
        return None
    rest, a, b, decay, hz = r.x
    turns = hz * t[-1]
    if turns < 0.6 or (turns < 1.0 and decay < 1) or (turns < 1.5 and hz < 0.5):  # a slow drift is no swing
        return None
    size = float(np.hypot(a, b))
    how = "steady" if decay < 0.35 / max(t[-1], 1e-6) else f"fades to 1/e in {1000 / decay:.0f} ms"
    damped = decay / np.hypot(decay, 2 * np.pi * hz)
    return Fit(
        "swing", f[0], f[-1], _rms(model(r.x) - y),
        f"from {y[0]:.4g} swing around {rest:.4g}, amplitude {size:.3g}, {hz:.2f} Hz ({fps / hz:.1f} frames per turn), {how}"
        + (f"; as a spring: stiffness {(2 * np.pi * hz) ** 2 + decay**2:.0f}, damping {2 * decay:.1f} (mass 1), ratio {damped:.2f}" if how != "steady" else ""),
        dict(rest=rest, amplitude=size, hz=hz, turn=fps / hz, decay=decay, a=a, b=b), model(r.x),
    )  # fmt: skip


def noise_of(y) -> float:
    d = np.diff(y, 3)
    return float(np.median(np.abs(d)) / 0.6745 / np.sqrt(20)) if len(d) > 3 else 0.0


def phases(y, floor: float) -> list[tuple[int, int, bool]]:
    """(first, last, moving). A hold stays within the floor; a slow drift and the still moment of a turn are no holds."""
    n, i, hold = len(y), 0, np.zeros(len(y), bool)
    while i < n:
        lo = hi = y[i]
        j = i
        while j + 1 < n and max(hi, y[j + 1]) - min(lo, y[j + 1]) <= 2 * floor:
            j += 1
            lo, hi = min(lo, y[j]), max(hi, y[j])
        if j - i >= 3:
            hold[i : j + 1] = True
            i = j + 1
        else:
            i += 1
    runs = _runs(hold)
    for a, b, moving in runs:
        soft = np.convolve(y[a : b + 1], np.ones(3) / 3, "valid") if b - a >= 4 else y[a : b + 1]
        if not moving and np.ptp(soft) > 2 * floor:
            hold[a : b + 1] = False
    runs = _runs(hold)
    for k, (a, b, moving) in enumerate(runs):
        if moving or k in (0, len(runs) - 1):
            continue
        near = min(runs[k - 1][1] - runs[k - 1][0], runs[k + 1][1] - runs[k + 1][0]) + 1
        if b - a + 1 < max(5, 0.45 * near):
            hold[a : b + 1] = False
    return _runs(hold)


def _runs(hold) -> list[tuple[int, int, bool]]:
    out, i = [], 0
    while i < len(hold):
        j = i
        while j + 1 < len(hold) and hold[j + 1] == hold[i]:
            j += 1
        out.append((i, j, not hold[i]))
        i = j + 1
    return out


def _keys(f, y, noise) -> Fit:
    """Honest answer when no simple curve fits: the few points that a straight-line path needs."""
    pick = [0, len(f) - 1]
    while len(pick) < 9:
        gap = np.abs(np.interp(f, f[pick], y[pick]) - y)
        if gap.max() < max(2.5 * noise, 0.06 * np.ptp(y)):
            break
        pick = sorted({*pick, int(gap.argmax())})
    path = np.interp(f, f[pick], y[pick])
    return Fit(
        "keys",
        f[0],
        f[-1],
        _rms(path - y),
        "no simple curve; points (frame:value) " + " ".join(f"{f[i]:.0f}:{y[i]:.4g}" for i in pick),
        dict(points=[(float(f[i]), float(y[i])) for i in pick]),
        path,
    )


def _odd(o: Fit) -> bool:
    """An easing at the edge of what the fit allows describes the noise, not a motion."""
    if o.kind == "swing":
        return o.values["amplitude"] > 3 * max(float(np.ptp(o.curve)), 1e-9)
    if o.kind != "ease" or o.values["gap"] < 0.12:
        return False
    x1, y1, x2, y2 = o.values["bezier"]
    return min(y1, y2) < -0.65 or max(y1, y2) > 1.75 or (min(x1, x2) < 0.02 and max(x1, x2) > 0.98)


def corners(y, noise) -> list[int]:
    """Bounces: the speed jumps from one frame to the next."""
    v = np.diff(y)
    jump = np.abs(v[1:] - v[:-1])
    usual = np.median(jump) + 1e-9
    out = [
        i + 1
        for i in range(1, len(jump) - 1)
        if jump[i] > max(8 * usual, 12 * noise) and jump[i] == jump[max(0, i - 3) : i + 4].max()
    ]
    return [i for i in out if v[i - 1] * v[min(i, len(v) - 1)] < 0]


def kicks(y, noise) -> list[int]:
    """Frames after which something at rest is suddenly fast: a hit, a jump, a trigger."""
    v = np.abs(np.diff(y))
    big = max(0.08 * float(np.ptp(y)), 6 * noise)
    return [i for i in range(3, len(v)) if v[i] > big and v[i] > 6 * max(v[i - 3 : i].max(), 0.3 * noise)]


def repeating(f, y, period: float, floor: float, fps: float) -> Fit | None:
    """A steady drift plus the same shape in every cycle, for example the bob of a run. None if that does not describe it."""
    f, y = np.asarray(f, float), np.asarray(y, float)
    t = f - f[0]
    if t[-1] < 1.5 * period:
        return None
    w = 2 * np.pi * np.outer(t / period, np.arange(1, 5))
    base = np.column_stack([np.ones(len(t)), t, np.cos(w), np.sin(w)])
    c = np.linalg.lstsq(base, y, rcond=None)[0]
    wave = y - base[:, :2] @ c[:2]
    err = _rms(base @ c - y)
    if err > max(0.4 * float(wave.std()), 0.7 * floor):
        return None
    k = np.arange(8) * period / 8
    u = 2 * np.pi * np.outer(k / period, np.arange(1, 5))
    shape = np.column_stack([np.cos(u), np.sin(u)]) @ c[2:]
    text = f"{c[0]:.4g} at frame {f[0]:.0f}, drift {c[1] * fps:.4g}/s, plus the same swing in every cycle of {period:.4g} frames, over one cycle from frame {f[0]:.0f}: "
    text += " ".join(f"{a:.0f}:{b:+.3g}" for a, b in zip(k, shape, strict=True))
    return Fit(
        "cycle",
        f[0],
        f[-1],
        err,
        text,
        dict(at_start=c[0], drift=c[1] * fps, period=period, shape=shape.tolist()),
        base @ c,
    )


def explain_all(jobs: list[tuple]) -> list[list[Fit]]:
    """`explain` for several series at once, each (f, y, fps, floor, breaks): the search for a curve is the slow part."""
    workers = min(len(jobs), (os.cpu_count() or 2) // 2)
    if workers < 2 or not sys.platform.startswith("linux"):
        return [explain(*j) for j in jobs]
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        return pool.starmap(explain, jobs, chunksize=1)


def explain(f, y, fps, floor, breaks=()) -> list[Fit]:
    """Phases with the simplest model that explains each one to within about the noise. A motion never runs across a break."""
    f, y = np.asarray(f, float), np.asarray(y, float)
    # few samples per turn look like noise to noise_of: never call more than a small part of the travel noise
    noise = max(min(noise_of(y), 0.03 * float(np.ptp(y))), floor / 3)
    out: list[Fit] = []
    breaks = sorted({*breaks, *(k for k in kicks(y, noise) if all(abs(k - b) > 2 for b in breaks))})
    parts = phases(y, max(floor, 2.5 * noise))
    for k, (a, b, moving) in enumerate(parts):
        if not moving:
            v = float(np.median(y[a : b + 1]))
            out.append(Fit("hold", f[a], f[b], 0.0, f"{v:.4g}", dict(value=v)))
            continue
        # a soft start or end looks like standing still: let the model see part of the holds around it
        soft, onset = max(2, round(0.6 * (b - a + 1))), a - 1
        a = max(a - soft, parts[k - 1][0]) if k else a
        b = min(b + soft, parts[k + 1][1]) if k + 1 < len(parts) else b
        known = [i for i in breaks if a < i < b]
        turns = [
            a + c for c in corners(y[a : b + 1], noise) if 3 < c < b - a - 3 and all(abs(a + c - i) > 3 for i in known)
        ]
        cuts = [a, *sorted(known + turns), b]
        for p, q in itertools.pairwise(cuts):
            if np.ptp(y[p : q + 1]) < 2 * max(floor, 2.5 * noise):
                out.append(Fit("hold", f[p], f[q], 0.0, f"{np.median(y[p : q + 1]):.4g}", {}))
            else:
                out += _best(f[p : q + 1], y[p : q + 1], fps, noise, max(0, onset - p))
    return _tidy(out, 2.5 * noise)


def _jitter(fits: list[Fit]) -> list[Fit]:
    """Swings of a few frames per turn are shake: random offsets, not a spring. One entry for the whole span."""
    out: list[Fit] = []
    for o in fits:
        shaky = o.kind == "swing" and o.values["turn"] < 5
        if not shaky:
            last = out[-1] if out else None
            if last and last.kind == "jitter" and o.kind in ("jump", "keys") and o.end - o.start <= 6:
                last.end = o.end
            else:
                out.append(o)
            continue
        size = o.values["amplitude"]
        if out and out[-1].kind == "jitter":
            size, o.start = max(size, out[-1].values["amplitude"]), out[-1].start
            out.pop()
        out.append(
            Fit(
                "jitter",
                o.start,
                o.end,
                o.error,
                f"shakes by up to {size:.3g} around {o.values['rest']:.4g}, dying down or ending by the last frame",
                dict(amplitude=size),
            )
        )
    return out


def _tidy(fits: list[Fit], small: float) -> list[Fit]:
    """Drops scraps left over at the seams and lets holds end where the motion starts."""
    kept = []
    for o in fits:
        if o.kind in ("linear", "jump", "ease") and o.curve is not None and np.ptp(o.curve) < small:
            continue
        if o.kind == "jump" and o.values.get("size", 9e9) < small:
            continue
        kept.append(o)
    kept = _jitter(kept)
    for a, b in itertools.pairwise(kept):
        if a.kind == "hold" and b.kind != "hold":
            a.end = max(a.start, min(a.end, b.start))
        elif b.kind == "hold" and a.kind != "hold":
            b.start = min(b.end, max(b.start, a.end))
    out: list[Fit] = []
    for o in kept:
        if o.kind == "hold" and o.end - o.start < 2:
            continue
        if out and o.kind == out[-1].kind == "hold" and abs(float(o.text) - float(out[-1].text)) < small:
            out[-1].end = o.end
        else:
            out.append(o)
    return out


def _best(f, y, fps, noise, onset=0, depth=0) -> list[Fit]:
    if len(f) < 4:
        return [
            Fit(
                "jump",
                f[0],
                f[-1],
                0.0,
                f"{y[0]:.4g} -> {y[-1]:.4g} in {f[-1] - f[0]:.0f} frames",
                dict(size=abs(float(y[-1] - y[0]))),
            )
        ]
    size = max(float(np.ptp(y)), 1e-9)
    line = np.polyfit(f, y, 1)
    e_line = _rms(np.polyval(line, f) - y)
    good = max(1.15 * noise, 0.003 * size)
    options = [
        Fit(
            "linear",
            f[0],
            f[-1],
            e_line,
            f"{y[0]:.4g} -> {y[-1]:.4g} at constant speed {line[0] * fps:.4g}/s",
            dict(speed=line[0] * fps),
            np.polyval(line, f),
        )
    ]
    if e_line > good:
        k = onset if len(f) - onset >= 5 else 0  # a fall or a swing begins at once, only eases start softly
        # a spring that is let go swings from its start value, one that is hit or set jumps within the first frame
        rings = [o for o in (ringing(f[j:], y[j:], noise, fps) for j in (k, k + 1)) if o]
        options += [o for o in (ballistic(f[k:], y[k:], noise, fps), eased(f, y, noise)) if o]
        options += [min(rings, key=lambda o: o.error)] if rings else []
    cost = {"linear": 1.0, "ballistic": 1.1, "ease": 1.25, "swing": 1.25}
    best = min(options, key=lambda o: max(o.error, good) * cost[o.kind] + 0.3 * o.error)
    if best.error > max(3 * good, 0.035 * size) and len(f) >= 16 and depth < 3:
        # one model is not enough: split where two models together explain most
        tries = []
        for c in np.unique(np.linspace(5, len(f) - 6, 7).astype(int)):
            e = 0.0
            for s in (slice(0, c + 1), slice(c, None)):
                o = [ballistic(f[s], y[s], noise, fps), ringing(f[s], y[s], noise, fps)]
                e += min((x.error for x in o if x), default=9e9) * len(f[s])
            tries.append((e, c))
        c = min(tries)[1]
        two = _best(f[: c + 1], y[: c + 1], fps, noise, 0, depth + 1) + _best(f[c:], y[c:], fps, noise, 0, depth + 1)
        if sum(o.error * (o.end - o.start) for o in two) < 0.5 * best.error * (f[-1] - f[0]):
            return two
    if _odd(best) or best.error > max(4 * good, 0.05 * size):
        plain = min((o for o in options if not _odd(o)), key=lambda o: o.error)
        return [plain if plain.error <= max(2 * good, 0.03 * size) else _keys(f, y, noise)]
    return [best]
