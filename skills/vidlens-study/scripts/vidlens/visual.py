"""Choose the few frames that hold everything that was shown.

The rule for screens, slides, boards and terminals: no ink may leave the screen before it is in a chosen frame. Ink is
any mark that stands out from its surroundings. The fullest state so far is held back while content is only added; it is
chosen at the moment some of its not yet saved ink is erased, replaced or scrolled away. So a board written for ten
minutes costs one image, and that image is the finished board.

Camera footage and fast cuts have no such states; there the rule is one settled frame per shot.
"""

from __future__ import annotations

import heapq
import multiprocessing as mp
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field, replace
from functools import cache, partial
from itertools import pairwise

import cv2
import numpy as np

from . import media

RATE = 4.0  # samples per second
WIDTH = 960  # analysis width: a thin pen stroke still changes about 90 pixels
TILE = 16
STEP = 25  # gray levels that count as a change; compression noise stays below
TILE_MIN = 6  # changed pixels that make a tile count
CHUNK_S = 60.0
GPU_EVERY = 3  # every third stretch of five minutes is decoded on the graphics card
STILL_S = 5.0  # a moving region that stands still for this long is read again
LASTS_S = 2.0  # ink that leaves sooner is an animation, a pointer or a page passing by, and is judged on its own
PER_MINUTE = 3.0  # frames; a restless video (meters, floating labels) gives up its smallest changes above this
SMALL = 48  # tiles, 2 % of the screen: anything larger is kept whatever the number of frames


@dataclass
class Pick:
    t: float  # the moment to export
    start: float  # since when its new content was building up
    end: float  # when that content left the screen
    kind: str  # "screen", "shot", or "glimpse" for a page that only passed by
    again: list[tuple[float, float]] = field(default_factory=list)  # other times when the same content was shown
    crop: tuple[float, float, float, float] | None = None  # x, y, w, h as shares of the frame
    part_of: Pick | None = None  # the frame that shows the rest of the screen, when only a detail is exported
    glyph: float = 0.0  # typical height of a letter as a share of the frame width; 0 if there is no text


@dataclass
class _State:
    t: float
    gray: np.ndarray
    ink: np.ndarray  # bool, inside the readable area only
    saved: np.ndarray  # bool, ink that is already in a chosen frame
    born: np.ndarray  # float32, when each point of the ink appeared, also if it has moved since
    start: float
    lasted: np.ndarray | None = None  # bool, the ink that counts, once that has been decided
    shown: np.ndarray | None = None  # bool, all ink of the picture, also what did not stay long enough to count
    births: np.ndarray | None = None  # per tile, when the ink that no earlier frame has appeared; else infinity


@dataclass
class _Found:
    """What one stretch of the video yields."""

    screens: list[tuple[Pick, _State]]
    glimpses: list[tuple[Pick, _State]]  # pages that stood still, but left before their ink counted
    shots: list[tuple[Pick, np.ndarray, bool]]  # with a thumbnail, and whether new text started it
    activity: list[tuple[float, np.ndarray, np.ndarray]]  # per page-like minute: start, moving tiles, share of motion


def _tiles(mask: np.ndarray) -> np.ndarray:
    """Set pixels per tile. Called thousands of times, so it adds eight pixels at once, one per byte of a word."""
    h, w = mask.shape
    words = np.ascontiguousarray(mask).view(np.uint64).reshape(h // TILE, TILE, w // 8).sum(axis=1)
    return ((words * 0x0101010101010101) >> 56).reshape(h // TILE, w // TILE, 2).sum(axis=2).astype(np.float32)


def _ink(gray: np.ndarray, contrast: int = 22) -> np.ndarray:
    h, w = gray.shape
    small = cv2.medianBlur(cv2.resize(gray, (w // 4, h // 4), interpolation=cv2.INTER_AREA), 9)
    ink = (cv2.absdiff(gray, cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)) > contrast).astype(np.uint8)
    # Page borders, window frames and ruled lines are perfectly straight and longer than any underline.
    lines = _rows_with_lines(ink, 560) | _rows_with_lines(np.ascontiguousarray(ink.T), 300).T
    if not lines.any():
        return ink > 0
    return (ink & ~cv2.dilate(lines, np.ones((3, 3), np.uint8))) > 0


def _rows_with_lines(ink: np.ndarray, length: int) -> np.ndarray:
    """Horizontal lines of at least `length`, or half of that at the edge. Such a line has to cover the middle or one
    end of its row, so only the few rows where it does are searched."""
    w, half = ink.shape[1], length // 2
    spans = ((0, half), (max(0, w - half), w), (max(0, w - length), length))
    rows = np.logical_or.reduce([ink[:, a:b].all(axis=1) for a, b in spans])
    lines = np.zeros_like(ink)
    if rows.any():
        lines[rows] = cv2.morphologyEx(ink[rows], cv2.MORPH_OPEN, np.ones((1, length), np.uint8))
    return lines


def _differs(old: np.ndarray, new: np.ndarray) -> np.ndarray:
    """Where `old` cannot be explained by `new`, even if it moved by one pixel."""
    k = np.ones((3, 3), np.uint8)
    low = cv2.subtract(cv2.erode(new, k), STEP)
    high = cv2.add(cv2.dilate(new, k), STEP)
    return (old < low) | (old > high)


def _stays(gray: np.ndarray, ink: np.ndarray, new: np.ndarray) -> np.ndarray:
    """Ink that is in the same place in `new`. A shift by one pixel is forgiven only if the whole screen has it:
    forgiven everywhere, any dense text would pass for the text that stood there before."""
    strict, loose = ink & ~(cv2.absdiff(gray, new) > STEP), ink & ~_differs(gray, new)
    lost_strict, lost_loose = (_whole_tiles(ink & ~seen, ink).sum() for seen in (strict, loose))
    return loose if lost_strict > 2 * lost_loose + 10 else strict


cv2.ocl.setUseOpenCL(False)  # otherwise every process takes GPU memory for nothing
_orb = cv2.ORB_create(700, fastThreshold=12)


def _features(gray: np.ndarray, ink: np.ndarray):
    return _orb.detectAndCompute(gray, cv2.dilate(ink.astype(np.uint8), np.ones((5, 5), np.uint8)))


def _match(a, b) -> tuple[np.ndarray, np.ndarray] | None:
    """Points of `a` and of `b` that belong together: each is the most similar one to the other."""
    if a[1] is None or b[1] is None or len(a[0]) < 12 or len(b[0]) < 12:
        return None
    x, y = a[1].view(np.uint64), b[1].view(np.uint64)
    differ = sum(np.bitwise_count(x[:, k, None] ^ y[None, :, k]).astype(np.uint16) for k in range(x.shape[1]))
    nearest, back = differ.argmin(axis=1), differ.argmin(axis=0)
    mine = np.flatnonzero(back[nearest] == np.arange(len(x)))
    if len(mine) < 12:
        return None
    return np.float32([a[0][i].pt for i in mine]), np.float32([b[0][i].pt for i in nearest[mine]])


def _motion(p: np.ndarray, q: np.ndarray) -> np.ndarray | None:
    """Scroll, pan or zoom that takes the points `p` to `q`, or None."""
    moved = np.abs(p - q).max(axis=1) > 1.5  # what stands still (toolbars) is compared in place anyway
    if moved.sum() < 12:
        return None
    m, inside = cv2.estimateAffinePartial2D(p[moved], q[moved], method=cv2.RANSAC, ransacReprojThreshold=2.5)
    if m is None or inside.sum() < max(10, 0.2 * moved.sum()):
        return None
    scale = float(np.hypot(m[0, 0], m[1, 0]))
    return m if 0.3 < scale < 3.3 and abs(m[1, 0]) < 0.05 * scale else None


def _still_visible(
    old: _State, new_gray: np.ndarray, new_ink: np.ndarray, match: Callable[[], tuple | None] | None = None
) -> tuple[np.ndarray, np.ndarray | None, np.ndarray | None]:
    """Which ink of `old` is still on the screen, in place or moved; the part that moved, and the motion."""
    here = _stays(old.gray, old.ink, new_gray)
    if (_tiles(old.ink & ~here) >= TILE_MIN).sum() < 8:
        return here, None, None
    points = match() if match else _match(_features(old.gray, old.ink), _features(new_gray, new_ink))
    m = _motion(*points) if points else None
    if m is None:
        return here, None, None
    h, w = old.gray.shape
    # Look at the new screen through the inverse motion, so the answer is in the coordinates of the old one.
    flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    back = cv2.warpAffine(new_gray, m, (w, h), flags=flags, borderValue=0)
    seen = cv2.warpAffine(np.full((h, w), 255, np.uint8), m, (w, h), flags=flags, borderValue=0) > 250
    ink_back = cv2.warpAffine(new_ink.astype(np.uint8), m, (w, h), flags=flags, borderValue=0) > 0
    scale = float(np.hypot(m[0, 0], m[1, 0]))
    if abs(scale - 1) < 0.02:
        there = old.ink & seen & ~_differs(old.gray, back)
    else:  # resampled strokes differ in gray, so compare where the ink is
        there = old.ink & seen & (cv2.dilate(ink_back.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    # Often only a panel scrolls, so the motion has to explain what is missing in place, not the whole screen.
    missing = old.ink & seen & ~here
    if missing.sum() < 50 or (there & missing).sum() < 0.6 * missing.sum():
        return here, None, None
    return here | there, there, m


def _births(new: np.ndarray, born: np.ndarray) -> np.ndarray:
    """Per tile, when its new ink appeared; infinity where there is none.

    The median, because some strokes of new letters fall on old ones and pass for them.
    """
    rows, cols = new.shape[0] // TILE, new.shape[1] // TILE
    ages = np.where(new, born, np.inf).reshape(rows, TILE, cols, TILE).swapaxes(1, 2).reshape(rows, cols, -1)
    count = _tiles(new).astype(int)
    middle = np.take_along_axis(np.sort(ages, axis=2), (np.maximum(count, 1) - 1)[..., None] // 2, axis=2)[..., 0]
    return np.where(count >= TILE_MIN, middle, np.inf)


def _pixels(tiles: np.ndarray) -> np.ndarray:
    return np.repeat(np.repeat(tiles, TILE, axis=0), TILE, axis=1)


def _whole_tiles(mask: np.ndarray, of: np.ndarray, share: float = 0.3) -> np.ndarray:
    """Tiles in which a real part of the ink `of` is in `mask`; a few stray pixels do not count."""
    n = _tiles(mask)
    return (n >= TILE_MIN) & (n >= share * _tiles(of))


class Selector:
    def __init__(self, emit_tiles: int = 6):
        self.emit_tiles = emit_tiles
        self.found = _Found([], [], [], [])
        self.best: _State | None = None
        self.fuller: _State | None = None  # an earlier state with ink that has gone since, too little so far
        self.leaked = 0  # how many tiles of it
        self.scrolled = False  # whether the page has moved since, so that the two cannot be compared in place
        self.busy: np.ndarray | None = None  # tiles that move in this minute
        self.masked: np.ndarray | None = None  # those of them that move right now
        self.last: np.ndarray | None = None  # last sample
        self.seen: np.ndarray | None = None  # last sample that was compared
        self.seen_t = -1e9
        self.still_t = -1e9  # last time the screen was known to be as in the last sample that was compared
        self.fresh: np.ndarray | None = None  # regions that have just stopped moving

    def run(self, frames: Iterable[tuple[float, np.ndarray]]) -> _Found:
        chunk: list[tuple[float, np.ndarray]] = []
        end = 0.0
        for t, frame in frames:
            end = t + 1 / RATE
            h, w = frame.shape
            chunk.append((t, frame[: h // TILE * TILE, : w // TILE * TILE]))
            if len(chunk) == int(CHUNK_S * RATE):
                self._chunk(chunk)
                chunk = []
        if chunk:
            self._chunk(chunk)
        self._leave(end, None)
        for _, state in (
            self.found.screens + self.found.glimpses
        ):  # only the picture and its lasting ink are needed from here on
            state.shown, state.ink, state.lasted = state.ink, state.lasted, None
            state.saved = state.born = state.ink[:0]
        return self.found

    # ---- one minute at a time, so that moving regions are known before anything is judged ----

    def _chunk(self, chunk: list[tuple[float, np.ndarray]]) -> None:
        previous = self.last if self.last is not None else chunk[0][1]
        change = []
        for _, frame in chunk:
            change.append(_tiles(cv2.absdiff(previous, frame) > STEP))
            previous = frame
        change = np.stack(change)
        everywhere = (change >= TILE_MIN).mean(axis=(1, 2)) > 0.4
        for a, b, footage in _sections(everywhere):
            if footage and not _scrolls(chunk[a:b]):
                self._leave(chunk[a][0], chunk[a - 1][1] if a else self.last)
                self._shots(chunk[a:b])
                self.busy = None
            else:
                self._pages(chunk[a:b], change[a:b], everywhere[a:b])
        self.last = chunk[-1][1]

    def _pages(self, chunk: list[tuple[float, np.ndarray]], change: np.ndarray, everywhere: np.ndarray) -> None:
        active = change >= TILE_MIN
        active[everywhere] = False  # scrolls and slide changes say nothing about one region
        rate = active.sum(axis=0) / max(1, int((~everywhere).sum()))
        busy = rate > 0.3
        if self.busy is not None:
            busy |= self.busy & (rate > 0.06)
        busy = cv2.morphologyEx(busy.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        busy = cv2.dilate(cv2.morphologyEx(busy, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)), np.ones((3, 3), np.uint8))
        self.busy = busy > 0
        self.found.activity.append((chunk[0][0], self.busy, rate))
        # A region is ignored only while it moves: a log that has stopped scrolling is there to be read.
        count, labels = cv2.connectedComponents(busy)
        after = int(STILL_S * RATE)
        moves = [active[:, labels == k].any(axis=1) for k in range(1, count)]
        readable = None
        for i, (t, frame) in enumerate(chunk):
            now = np.isin(labels, [k for k, m in enumerate(moves, 1) if m[max(0, i - after) : i + 2].any()])
            if readable is None or (now != self.masked).any():
                self.fresh = None if self.masked is None else _pixels(self.masked & ~now)
                self.masked, readable = now, _pixels(~now)
                self._cover(t, readable)
            moving = float(change[i][~now].sum()) / (max(1, int((~now).sum())) * TILE * TILE)
            self._sample(t, frame, readable, moving)

    def _cover(self, t: float, readable: np.ndarray) -> None:
        """From now on only `readable` counts; what was written in the rest must not be lost."""
        if self.best is not None:
            hidden = self._lasting(self.best) & ~readable & ~self.best.saved
            if _whole_tiles(hidden, self.best.ink).sum() >= self.emit_tiles:
                self._choose(self.best, t)
            # A copy, because a chosen state keeps all of its ink.
            self.best = replace(self.best, ink=self.best.ink & readable, lasted=None)
        self.seen = None  # an uncovered region has to be read even if nothing changes from now on

    def _lasting(self, state: _State) -> np.ndarray:
        """The ink that was there long enough to count."""
        return state.ink & (state.born <= self.still_t - LASTS_S)

    def _sample(self, t: float, gray: np.ndarray, readable: np.ndarray, moving: float) -> None:
        settled = moving < 0.004
        if not settled and t - self.seen_t < 3.0:
            return
        if self.seen is not None:
            tiles = _tiles((cv2.absdiff(self.seen, gray) > STEP) & readable) >= TILE_MIN
            if not tiles.any() or (tiles.sum() < 6 and t - self.seen_t < 1.0):
                self.still_t = t
                return
        self.seen, self.seen_t = gray, t
        ink = _ink(gray) & readable
        born = np.full(gray.shape, t, np.float32)
        if self.fresh is not None:
            born[self.fresh] = t - STILL_S
            self.fresh = None
        if self.best is None:
            self.best, self.still_t = _State(t, gray, ink, np.zeros_like(ink), born, t), t
            return
        old = self.best
        lasting = self._lasting(old)
        visible, moved, motion = _still_visible(old, gray, ink)
        lost = int(_whole_tiles(lasting & ~visible & ~old.saved, old.ink).sum())
        if (
            0 < lost < self.emit_tiles
        ):  # a board wiped slowly loses little per sample: remember how it was before that began
            self.fuller = self.fuller or replace(old, lasted=lasting)
            if motion is not None:
                self.scrolled = True
            if self.scrolled:
                self.leaked += lost
            else:  # flicker comes back, so look at what is really gone
                gone = self.fuller.lasted & ~self.fuller.saved & _differs(self.fuller.gray, gray)
                self.leaked = int(_whole_tiles(gone, self.fuller.ink).sum())
        if self.fuller is not None and self.leaked >= (2 if lost >= self.emit_tiles else self.emit_tiles):
            here = lasting & ~_differs(old.gray, self.fuller.gray)
            self._choose(self.fuller, t)
            old.saved = old.saved | here
        if lost >= self.emit_tiles:
            if _whole_tiles(lasting & ~visible & ~old.saved, old.ink).sum() >= self.emit_tiles:
                self._choose(old, t)
            self.fuller, self.leaked, self.scrolled = None, 0, False
        fleeting = old.ink & ~visible & ~old.saved & ~lasting
        if _whole_tiles(fleeting, old.ink).sum() >= SMALL:
            self.found.glimpses.append((Pick(old.t, old.t, t, "glimpse"), replace(old, lasted=fleeting)))
        gained = _whole_tiles(ink & _differs(gray, old.gray), ink)
        self.still_t = t
        if lost < self.emit_tiles and motion is None and gained.sum() == 0:
            return  # nothing new and hardly anything gone: the fuller state stays
        saved = self._carry(old, old.saved, visible, moved, motion, gray, ink)
        born = np.minimum(born, self._ages(old, visible, moved, motion))
        self.best = _State(t, gray, ink, saved, born, t if lost >= self.emit_tiles else old.start)

    @staticmethod
    def _ages(old: _State, visible: np.ndarray, moved: np.ndarray | None, motion: np.ndarray | None) -> np.ndarray:
        """When the ink that is still visible appeared, at the places where it is now.

        In place it must not spread to the next pixel, or a slowly turning figure would never look new.
        """
        never = 1e9
        born = np.where(visible, old.born, never).astype(np.float32)
        if motion is not None:
            there = np.where(moved, old.born, never).astype(np.float32)
            size = there.shape[::-1]
            there = cv2.warpAffine(there, motion, size, flags=cv2.INTER_NEAREST, borderValue=never)
            born = np.minimum(born, cv2.erode(there, np.ones((3, 3), np.uint8)))
        return born

    @staticmethod
    def _carry(
        old: _State,
        mark: np.ndarray,
        visible: np.ndarray,
        moved: np.ndarray | None,
        motion: np.ndarray | None,
        gray: np.ndarray,
        ink: np.ndarray,
    ) -> np.ndarray:
        """Marked ink that is still visible stays marked, also after a scroll.

        The mark may move by a pixel, because the edges of strokes flicker, but it must not creep into unmarked ink:
        over many samples it would run along every line that touches a marked one. A tile in which something was
        replaced loses the mark, or new letters would inherit it from the strokes they share with the old ones.
        """
        k = np.ones((3, 3), np.uint8)
        kept = old.ink & mark & visible & ~_pixels(_whole_tiles(old.ink & ~visible, old.ink))
        unmarked = old.ink & ~mark
        out = kept | ((cv2.dilate(kept.astype(np.uint8), k) > 0) & ~old.ink & ~_differs(gray, old.gray))
        if motion is not None:
            h, w = ink.shape
            arrived, not_yet = (
                cv2.warpAffine((m & moved).astype(np.uint8), motion, (w, h), flags=cv2.INTER_LINEAR)
                for m in (kept, unmarked)
            )
            out |= (cv2.dilate(arrived, k) > 0) & ~(not_yet > 0)
        return ink & out

    def _choose(self, state: _State, end: float) -> None:
        if state.lasted is None:
            state.lasted = self._lasting(state)
        state.births = _births(state.lasted & ~state.saved, state.born)
        self.found.screens.append((Pick(state.t, state.start, end, "screen"), state))
        state.saved = state.saved | state.lasted
        self.fuller, self.leaked, self.scrolled = None, 0, False

    def _leave(self, t: float, last: np.ndarray | None) -> None:
        """The screen ends at `t`, after the sample `last`, or without one because the stretch ends."""
        if self.best is not None:
            best, final = self.best, last is None
            if final:  # this may be the middle of something that stays, so it counts in full
                best.lasted = best.ink
            else:  # a restless screen has not been compared up to its end
                still = best.born <= t - LASTS_S
                best.lasted = self._lasting(best) | (still & _stays(best.gray, best.ink, last))
            left = _whole_tiles(best.lasted & ~best.saved, best.ink).sum()
            if left >= (3 if final else self.emit_tiles):
                self._choose(best, t)
        self.best = self.seen = self.fuller = self.masked = self.fresh = None
        self.leaked, self.scrolled = 0, False
        self.seen_t = -1e9

    # ---- camera footage ----

    def _shots(self, chunk: list[tuple[float, np.ndarray]]) -> None:
        small = [cv2.resize(f, (64, 36), interpolation=cv2.INTER_AREA).astype(np.float32) for _, f in chunk]
        step = np.array([0.0] + [float(np.abs(a - b).mean()) for a, b in pairwise(small)])
        cards = _text_changes([f for _, f in chunk])
        cuts = [0]
        for i in range(1, len(step)):
            near = np.r_[step[max(0, i - 12) : i], step[i + 1 : i + 13]]
            sudden = step[i] >= 12 and step[i] >= 3 * np.median(near)
            if (sudden and i - cuts[-1] >= 2) or (i in cards and i - cuts[-1] >= 2 * RATE):
                cuts.append(i)
        cuts.append(len(chunk))
        for a, b in pairwise(cuts):
            pieces = max(1, round((b - a) / RATE / 12))  # a long shot gets a frame about every 12 s
            for part in np.array_split(np.arange(a, b), pieces):
                inner = part[1:-1] if len(part) > 4 else part
                quiet = step[inner] + np.r_[step[inner[1:]], step[inner[-1]]]
                i = int(inner[int(quiet.argmin())])
                shot = Pick(chunk[i][0], chunk[part[0]][0], chunk[part[-1]][0] + 1 / RATE, "shot")
                self.found.shots.append((shot, small[i], a in cards))


def _sections(everywhere: np.ndarray, window_s: float = 8.0, least_s: float = 5.0) -> list[tuple[int, int, bool]]:
    """Split a minute where it changes between a screen and camera footage: (first sample, end, is it footage)."""
    n, size = len(everywhere), min(len(everywhere), int(window_s * RATE) | 1)
    share = np.convolve(everywhere, np.ones(size), "same") / np.convolve(np.ones(n), np.ones(size), "same")
    footage = share > 0.35
    edges = [0, *(np.flatnonzero(np.diff(footage)) + 1), n]
    out: list[tuple[int, int, bool]] = []
    for a, b in pairwise(int(e) for e in edges):
        if out and (b - a < least_s * RATE or out[-1][2] == footage[a]):
            out[-1] = (out[-1][0], b, out[-1][2])
        else:
            out.append((a, b, bool(footage[a])))
    return out


def _scrolls(chunk: list[tuple[float, np.ndarray]], probes: int = 7) -> bool:
    """Whether it is a page that slides straight up, down or sideways: that is for reading, not footage."""
    if len(chunk) < 2:
        return False
    straight = 0
    for i in np.linspace(0, len(chunk) - 2, probes).astype(int):
        a, b = chunk[i][1], chunk[i + 1][1]
        ink_a, ink_b = _ink(a), _ink(b)
        state = _State(0.0, a, ink_a, ink_a, ink_a, 0.0)
        _, _, m = _still_visible(state, b, ink_b)
        if m is not None:
            dx, dy = abs(m[0, 2]), abs(m[1, 2])
            straight += abs(m[0, 0] - 1) < 0.01 and abs(m[1, 0]) < 0.01 and min(dx, dy) < 2 < max(dx, dy)
    return straight >= probes / 2


def _text_changes(frames: list[np.ndarray], least: int = 12) -> set[int]:
    """Samples at which text that stood still on a moving picture was replaced by other text.

    Subtitles are left out: they change every few seconds, and what they say is in the transcript.
    """
    changes: set[int] = set()
    card: tuple[np.ndarray, np.ndarray] | None = None
    for i in range(1, len(frames) - 1):
        g = frames[i]
        above = slice(0, int(0.72 * len(g)) // TILE * TILE)
        g, before, after = g[above], frames[i - 1][above], frames[i + 1][above]
        ink = _ink(g, contrast=60)  # titles are made to stand out, the picture behind them mostly does not
        still = ink & ~_differs(g, before) & ~_differs(g, after)
        if _whole_tiles(still, ink, 0.6).sum() < least:
            continue
        if card is not None:
            gone = _whole_tiles(card[1] & _differs(card[0], g), card[1], 0.5).sum()
            if gone < max(least, 0.4 * (_tiles(card[1]) >= TILE_MIN).sum()):
                continue
            changes.add(i)
        card = (g, still)
    return changes


# ---- the whole video: stretches in parallel, then one look at all candidates together ----


def _start_worker() -> None:
    media.die_with_parent()
    cv2.setNumThreads(1)


def _stretch(video: media.Video, start: float, length: float, emit_tiles: int, gpu: bool) -> _Found:
    return Selector(emit_tiles).run(media.gray_frames(video, RATE, WIDTH, start, length, gpu=gpu, threads=4))


def select(
    video: media.Video, emit_tiles: int = 6, workers: int = 3, progress: Callable[[float], None] = lambda done: None
) -> list[Pick]:
    count = max(1, round(video.duration / 300))
    edges = np.linspace(0, video.duration, count + 1)
    parts: dict[int, _Found] = {}
    ctx = mp.get_context("spawn")
    # NVDEC is one engine, so it gets one process; the others decode on the CPU. The two do not give quite the same
    # pixels, so the stretches are dealt out by number: a video must yield the same frames whenever it is processed.
    with (
        ProcessPoolExecutor(1, ctx, _start_worker) as nvdec,
        ProcessPoolExecutor(workers - 1, ctx, _start_worker) as cpu,
    ):
        jobs = {}
        for i, (a, b) in enumerate(pairwise(edges)):
            gpu = i % GPU_EVERY == 0
            job = (nvdec if gpu else cpu).submit(_stretch, video, float(a), float(b - a), emit_tiles, gpu)
            jobs[job] = i
        for job in as_completed(jobs):
            parts[jobs[job]] = job.result()
            progress(len(parts) / count)
    found = [parts[i] for i in range(count)]
    screens = [s for f in found for s in f.screens]
    glimpses = [g for f in found for g in f.glimpses]
    activity = [a for f in found for a in f.activity]
    _forget_webcam(screens, activity)
    _forget_webcam(glimpses, activity)
    _date(screens)
    screens = _needed(screens, emit_tiles, reach=4, everywhere=False)
    most = max(40, round(PER_MINUTE * video.duration / 60))
    screens = _needed(screens, emit_tiles, reach=5, everywhere=True, details=True, most=most)
    shots = _distinct([s for f in found for s in f.shots])
    edited = len(shots) > 0.2 * len(screens)
    if not edited:  # in an edited video everything passes by, and the shots show it
        screens = sorted(screens + _unseen(glimpses, screens, most - len(screens)), key=lambda x: x[0].t)
    _crop(screens, emit_tiles)
    picks = [p for p, _ in screens]
    if edited:  # its still moments are pictures too, not boards that grow
        for p in picks:
            p.kind, p.crop, p.part_of = "shot", None, None
    if not picks and not shots:  # nothing to read and nothing that moves: one picture says it all
        return [Pick(video.duration / 2, 0.0, video.duration, "shot")]
    return sorted(picks + shots, key=lambda p: p.t)


def _forget_webcam(screens: list[tuple[Pick, _State]], activity: list[tuple[float, np.ndarray, np.ndarray]]) -> None:
    """A region that moves in most minutes is a webcam also in the minutes in which the speaker hardly moves.

    It has to move at least a little: when the camera is off, text may stand in its place.
    """
    if len({busy.shape for _, busy, _ in activity}) != 1:
        return
    webcam = np.mean([busy for _, busy, _ in activity], axis=0) > 0.6
    if not webcam.any():
        return
    around = cv2.dilate(webcam.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0  # its frame moves only now and then
    webcam |= around & (np.mean([rate for _, _, rate in activity], axis=0) > 0.01)
    for pick, state in screens:
        _, _, rate = min(activity, key=lambda a: (a[0] > pick.t, abs(a[0] - pick.t)))
        if rate[webcam].mean() > 0.02:
            state.ink = state.ink & ~_pixels(webcam)
            state.shown = state.shown & ~_pixels(webcam)


def _date(screens: list[tuple[Pick, _State]], least: int = 3) -> None:
    """A frame begins when its first new ink appears, not when something else on the screen changed before."""
    before = None
    for pick, state in screens:
        born = np.sort(state.births[(_tiles(state.ink) >= TILE_MIN) & np.isfinite(state.births)])
        start = min(pick.t, float(born[least - 1])) if len(born) >= least else pick.start
        if start - pick.start > LASTS_S:
            if before:  # until then only its ink was there
                before.again.append((pick.start, start))
            pick.start = start
        before = pick


def _needed(
    items: list[tuple[Pick, _State]],
    emit_tiles: int,
    reach: int,
    everywhere: bool,
    details: bool = False,
    most: int | None = None,
) -> list[tuple[Pick, _State]]:
    """Drop every frame whose ink the remaining frames show as well.

    Neighbours up to `reach` are compared through scrolls and zooms, all others in place. With `details`, a frame of
    which only a corner is its own (a mark on a formula, a chat next to a slide) is cut down to that corner; only
    frames that stay whole count as showing the rest. With more than `most` frames, small losses are accepted.
    """
    n = len(items)
    totals = [_tiles(s.ink) for _, s in items]
    partners = _candidates(totals, reach, everywhere)

    def missing(pair: tuple[int, int]) -> dict[tuple[int, int], np.ndarray]:
        """Tiles of either frame that the other one does not show, if it is asked for."""
        i, j = pair
        a, b = items[i][1], items[j][1]
        out = {}
        if a.gray.shape != b.gray.shape:
            return out
        match = cache(lambda: _match(features[i], features[j]))  # the slow part, and the same both ways
        for k, m, old, new in ((i, j, a, b), (j, i, b, a)):
            if m not in wanted[k]:
                continue
            if abs(i - j) <= reach:
                turned = match if k == i else lambda: (p := match()) and p[::-1]
                visible, _, _ = _still_visible(old, new.gray, new.ink, turned)
            else:
                visible = _stays(old.gray, old.ink, new.gray)
            out[k, m] = _whole_tiles(old.ink & ~visible, old.ink)
        return out

    wanted = [set(p) for p in partners]
    pairs = sorted({(min(i, j), max(i, j)) for i in range(n) for j in partners[i]})
    lacks: dict[tuple[int, int], np.ndarray] = {}
    with ThreadPoolExecutor(4) as pool:  # more of them only get in each other's way
        features = list(pool.map(lambda x: _features(x[1].gray, x[1].ink), items))
        for found in pool.map(missing, pairs):
            lacks |= found
    # A word has to be readable in one frame. Judged stroke by stroke or tile by tile, ten headlines that stood in the
    # same place would together "show" any eleventh one; so a missing tile takes its neighbours in the line with it,
    # and where a quarter of the surrounding text is missing, what seems to be left matches by chance.
    line = np.ones((1, 5), np.uint8)

    def unreadable(i: int, gone: np.ndarray) -> np.ndarray:
        around = [cv2.blur(m.astype(np.float32), (15, 3)) for m in (gone, totals[i] >= TILE_MIN)]
        return (cv2.dilate(gone.astype(np.uint8), line) > 0) | (around[0] > 0.25 * around[1] + 1e-6)

    words = {(i, j): unreadable(i, v) for (i, j), v in lacks.items()}

    alive = set(range(n))

    def own(i: int) -> np.ndarray:
        """Tiles that no other whole frame shows."""
        left = totals[i] >= TILE_MIN
        for j in partners[i]:
            if j in alive and (i, j) in lacks:
                left = left & words[i, j]
        return left

    def helper(i: int) -> int | None:
        """The remaining frame that shows most of frame i."""
        others = [j for j in partners[i] if j in alive and (i, j) in lacks]
        return min(others, key=lambda j: int(lacks[i, j].sum()), default=None)

    # Taking a frame away can only raise the score of the others, so an old score is a lower bound: recount on demand.
    def smallest_first(score: Callable[[int], int], take: Callable[[int, int], bool]) -> None:
        queue = [(score(i), float(totals[i].sum()), i) for i in alive]
        heapq.heapify(queue)
        while queue:
            _, size, i = heapq.heappop(queue)
            now = score(i)
            if queue and now > queue[0][0]:
                heapq.heappush(queue, (now, size, i))
            elif not take(i, now):
                break

    def drop(i: int, score: int) -> bool:
        crowded = most is not None and len(alive) > most
        if score >= (SMALL if crowded else emit_tiles):
            return False
        alive.discard(i)
        if (best := helper(i)) is not None:
            items[best][0].again += [(items[i][0].start, items[i][0].end), *items[i][0].again]
        return True

    def cuts_off(i: int, rest: int, box: tuple[int, int, int, int]) -> bool:
        """Whether the picture shows a passage outside of `box` that the frame `rest` does not have.

        A page that is passed quickly counts only in part, but once its picture is kept, all of it should be readable.
        """
        page = replace(items[i][1], ink=items[i][1].shown)
        new = items[rest][1]
        visible, _, _ = _still_visible(page, new.gray, new.shown, lambda: _match(features[i], features[rest]))
        gone = _whole_tiles(page.ink & ~visible, page.ink)
        gone[box[1] : box[3], box[0] : box[2]] = False
        return gone.sum() >= SMALL

    fixed: set[int] = set()  # frames that details refer to: they stay whole

    def shrink(i: int, score: int) -> bool:
        if i in fixed:
            return True
        rows, cols = totals[i].shape
        rest = helper(i)
        if rest is None:
            return True
        box = _bounds(lacks[i, rest] | own(i), pad=2, least=(cols // 5, rows // 6))
        if box and (box[2] - box[0]) * (box[3] - box[1]) < 0.4 * rows * cols and not cuts_off(i, rest, box):
            items[i][0].crop, items[i][0].part_of = _shares(box, rows, cols), items[rest][0]
            alive.discard(i)
            fixed.add(rest)
        return True

    smallest_first(lambda i: int(own(i).sum()), drop)
    left = sorted(alive)
    if details:
        smallest_first(lambda i: int(own(i).sum()), shrink)
    for i in left:
        _join_spans(items[i][0])
    return [items[i] for i in left]


def _unseen(
    glimpses: list[tuple[Pick, _State]], screens: list[tuple[Pick, _State]], room: int, reach: int = 12
) -> list[tuple[Pick, _State]]:
    """Pages that stood still for a moment only, such as old ones a teacher scrolls past, and that no frame shows."""

    @cache
    def features(k: int):
        return _features(others[k][1].gray, others[k][1].shown)

    others = list(screens)
    out = []
    for pick, page in glimpses:
        mine = _features(page.gray, page.ink)
        left = _tiles(page.ink) >= TILE_MIN
        for k in sorted(range(len(others)), key=lambda k: abs(others[k][0].t - pick.t))[:reach]:
            other = others[k][1]
            if left.sum() < SMALL:
                break
            if other.gray.shape == page.gray.shape:
                match = partial(_match, mine, features(k))
                visible, _, _ = _still_visible(page, other.gray, other.shown, match)
                left &= _whole_tiles(page.ink & ~visible, page.ink)
        if left.sum() >= SMALL:
            page.ink = page.shown
            out.append((int(left.sum()), len(out), (pick, page)))
            others.append((pick, page))
    return [x for *_, x in sorted(out, reverse=True)[: max(0, room)]]


def _join_spans(pick: Pick, gap: float = 1.0) -> None:
    """The time before a frame in which a dropped frame showed the same content belongs to its own span."""
    spans = sorted(pick.again)
    while spans and spans[-1][1] > pick.start + gap:  # later than this frame
        spans.pop()
    for start, end in reversed(spans):
        if end < pick.start - gap:
            break
        pick.start = min(pick.start, start)
    outside = [s for a, b in pick.again for s in ((a, min(b, pick.start)), (max(a, pick.end), b))]
    pick.again = sorted((a, b) for a, b in outside if b > a)


def _candidates(totals: list[np.ndarray], reach: int, everywhere: bool, most: int = 24) -> list[list[int]]:
    """Frames that may show the ink of each frame: its neighbours, and the few distant ones with a similar layout."""
    n = len(totals)
    out = [[j for j in range(max(0, i - reach), min(n, i + reach + 1)) if j != i] for i in range(n)]
    if everywhere and len({t.shape for t in totals}) == 1:
        ink = np.stack(totals)
        ink = ink[:, np.std(ink, axis=0) > TILE_MIN]  # the fixed interface says nothing
        for i in range(n):
            marked = ink[i] >= TILE_MIN
            if not marked.any():
                continue
            mine = ink[i][marked]
            alike = (np.abs(ink[:, marked] - mine) < 0.25 * mine + 2).mean(axis=1)
            alike[[i, *out[i]]] = 0
            out[i] += [int(j) for j in np.argsort(-alike)[:most] if alike[j] > 0.25]
    return out


def _crop(items: list[tuple[Pick, _State]], emit_tiles: int, reach: int = 6) -> None:
    """Show only the part of the screen whose content changes, unless something not seen before stands outside of it."""
    for pick, state in items:
        pick.glyph = _glyph(state.ink)
    items = [x for x in items if x[0].part_of is None]
    totals = [_tiles(s.ink) for _, s in items]
    context: _State | None = None
    for i, (pick, state) in enumerate(items):
        near = [totals[j] for j in range(max(0, i - reach), min(len(items), i + reach + 1)) if j != i]
        box = _changing_box(totals[i], near) if len({t.shape for t in totals}) == 1 else None
        if box and context is not None:
            outside = state.ink.copy()
            outside[box[1] * TILE : box[3] * TILE, box[0] * TILE : box[2] * TILE] = False
            if _whole_tiles(outside & _differs(state.gray, context.gray), state.ink).sum() < emit_tiles:
                pick.crop = _shares(box, *totals[i].shape)
                continue
        context = state


def _shares(box: tuple[int, int, int, int] | None, rows: int, cols: int) -> tuple[float, float, float, float] | None:
    if box is None:
        return None
    x0, y0, x1, y1 = box
    return (x0 / cols, y0 / rows, (x1 - x0) / cols, (y1 - y0) / rows)


def _bounds(mask: np.ndarray, pad: int, least: tuple[int, int] = (0, 0)) -> tuple[int, int, int, int] | None:
    if not mask.any():
        return None
    ys, xs = np.where(mask)
    out = []
    for low, high, size, need in (
        (xs.min(), xs.max(), mask.shape[1], least[0]),
        (ys.min(), ys.max(), mask.shape[0], least[1]),
    ):
        grow = pad + max(0, need - (high - low + 1 + 2 * pad) + 1) // 2
        a, b = max(0, int(low) - grow), min(size, int(high) + 1 + grow)
        out.append((a, b))
    return out[0][0], out[1][0], out[0][1], out[1][1]


def _glyph(ink: np.ndarray) -> float:
    """Height of the smaller letters, which decide how large the image has to be."""
    _, _, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    h, w, area = stats[1:, cv2.CC_STAT_HEIGHT], stats[1:, cv2.CC_STAT_WIDTH], stats[1:, cv2.CC_STAT_AREA]
    letters = h[(h >= 3) & (h <= 60) & (w <= 120) & (area >= 6)]
    return float(np.percentile(letters, 30)) / ink.shape[1] if len(letters) >= 8 else 0.0


def scale_for(pick: Pick, video: media.Video) -> float:
    """Smallest scale at which the letters stay readable: handwriting gets few pixels, small print gets all of them."""
    if pick.kind == "shot":
        return min(1.0, 768 / video.width)
    wanted = min(max(8.5 / pick.glyph, 880), 1920) if pick.glyph else 960
    return min(1.0, wanted / video.width)


def _changing_box(mine: np.ndarray, others: list[np.ndarray]) -> tuple[int, int, int, int] | None:
    if len(others) < 2:
        return None
    stack = np.stack(others)
    differ = np.abs(stack - mine) >= np.maximum(TILE_MIN, 0.3 * np.maximum(stack, mine))
    often = (differ.sum(axis=0) >= 2) & ((mine >= TILE_MIN) | (stack.max(axis=0) >= TILE_MIN))
    count, labels = cv2.connectedComponents(cv2.dilate(often.astype(np.uint8), np.ones((5, 5), np.uint8)))
    keep = np.isin(labels, [k for k in range(1, count) if often[labels == k].sum() >= 0.06 * often.sum()]) & often
    box = _bounds(keep, pad=2)
    rows, cols = mine.shape
    return box if box and (box[2] - box[0]) * (box[3] - box[1]) <= 0.85 * rows * cols else None


def _distinct(shots: list[tuple[Pick, np.ndarray, bool]], gap: float = 4.0) -> list[Pick]:
    kept: list[tuple[Pick, np.ndarray]] = []
    for pick, small, new_text in shots:
        if not new_text:
            if kept and pick.t - kept[-1][0].t < gap:
                continue
            twin = next((p for p, s in kept[-6:] if np.abs(small - s).mean() < 9), None)
            if twin:
                twin.again.append((pick.start, pick.end))
                continue
        kept.append((pick, small))
    return [p for p, _ in kept]
