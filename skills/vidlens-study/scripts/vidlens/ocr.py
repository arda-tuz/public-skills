"""Printed text on the chosen frames, and which frames hold writing that only a look at the image can give.

The model is good at print in Turkish, English, Spanish and Chinese and useless at handwriting, but it knows when it
fails: its confidence separates the two. So it also decides which images the agent has to read itself.
"""

from __future__ import annotations

import math
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np

SURE = 0.85  # a line below this is mostly handwriting or decoration read wrong
SURE_AMONG_UNREAD = 0.97  # on a page that is mostly handwriting even confident lines are often wrong
UNREAD = 0.3  # share of the writing; printed screens stay below it (icons), handwritten pages far above
WORD = 4  # letters or digits; an unsure line with that many, larger than the print, is a handwritten remark
BOARD = 6  # lines
PEN = 0.1  # share of the screens that are handwritten; below it the few cases are icons and empty windows
PROBE = 6  # longest lines that decide whether a page has any print at all
WIDTHS = (320, 400, 480, 560, 640, 800, 960, 1280, 1600, 2240, 3200)  # of a line that is 48 pixels high
BATCH = 8


class Line(NamedTuple):
    text: str
    height: float  # as a share of the image width
    row: int  # lines side by side, such as the cells of a table, have the same number


@dataclass
class Page:
    lines: list[Line] = field(default_factory=list)  # from top to bottom, a row from left to right
    found: int = 0  # lines of writing, read or not
    unread: float = 0.0  # share of the writing that is not in `lines`
    remark: bool = False  # something handwritten between the print


def unread_images(pages: list[Page], footage: list[bool]) -> list[bool]:
    """Which images hold writing or drawings that their `lines` do not, so that somebody has to look."""

    def alone(page: Page, shot: bool) -> bool:
        if shot:  # shelves and fences look like writing too; a filmed board is full of it
            return page.found >= BOARD and page.unread >= 2 * UNREAD
        # A screen was chosen for its ink, so when no letters are found on it there is a drawing or a formula.
        return not page.found or page.unread >= UNREAD

    marks = [alone(p, shot) for p, shot in zip(pages, footage, strict=True)]
    screens = [m for m, shot in zip(marks, footage, strict=True) if not shot]
    # Where a pen is in use it also leaves circles, arrows and digits that the model overlooks or takes for print.
    pen = sum(screens) >= PEN * len(screens) > 0
    return [m or (not shot and (pen or p.remark)) for m, p, shot in zip(marks, pages, footage, strict=True)]


class _Reader:
    """RapidOCR's models, fed so that a GPU is fast: it sets up anew whenever the shape of the input changes."""

    def __init__(self, gpu: bool):
        import onnxruntime
        from rapidocr import RapidOCR

        if gpu:
            onnxruntime.preload_dlls()
        engine = RapidOCR(
            params={
                "Global.log_level": "critical",
                "Det.limit_type": "max",  # read frames at their own size; the default enlarges small ones
                "Det.limit_side_len": 2000,
                "EngineConfig.onnxruntime.use_cuda": gpu,
                "EngineConfig.onnxruntime.cuda_ep_cfg.cudnn_conv_algo_search": "HEURISTIC",
                "EngineConfig.onnxruntime.cuda_ep_cfg.arena_extend_strategy": "kSameAsRequested",
            }
        )
        self.crop = engine.crop_text_regions
        self.detector, self.recognizer = engine._load_det_model(), engine._load_rec_model()

    def find(self, image: np.ndarray) -> tuple[list[np.ndarray], list[int]]:
        """The lines of writing on an image, in reading order, and the row of each."""
        found = self.detector(image)
        if found.boxes is None:
            return [], []
        boxes = np.asarray(found.boxes)
        rows = _rows(boxes)
        order = sorted(range(len(boxes)), key=lambda i: (rows[i], boxes[i][:, 0].min()))
        return self.crop(image, boxes[order]), [rows[i] for i in order]

    def read(self, lines: list[np.ndarray]) -> list[tuple[str, float]]:
        out = [("", 0.0)] * len(lines)
        groups = defaultdict(list)
        for i, line in enumerate(lines):
            need = math.ceil(48 * line.shape[1] / line.shape[0])
            groups[next((w for w in WIDTHS if w >= need), WIDTHS[-1])].append(i)
        for width, members in groups.items():
            for k in range(0, len(members), BATCH):
                part = members[k : k + BATCH]
                batch = np.zeros((BATCH, 3, 48, width), np.float32)
                for slot, i in enumerate(part):
                    batch[slot] = self.recognizer.resize_norm_img(lines[i], width / 48)
                scores = self.recognizer.session.infer_argmax(batch)
                texts, _ = self.recognizer.postprocess_op(scores)
                for slot, i in enumerate(part):
                    out[i] = (texts[slot][0].strip(), float(texts[slot][1]))
        return out


def _rows(boxes: np.ndarray) -> list[int]:
    """Number the rows from top to bottom; lines side by side share one."""
    top, bottom = boxes[:, :, 1].min(axis=1), boxes[:, :, 1].max(axis=1)
    middle, height = (top + bottom) / 2, bottom - top
    order = np.argsort(middle, kind="stable")
    rows, row, first = [0] * len(boxes), 0, order[0]
    for i in order:
        if middle[i] - middle[first] > 0.5 * min(height[i], height[first]):
            row, first = row + 1, i
        rows[i] = row
    return rows


def _judge(crops: list[np.ndarray], rows: list[int], read: list[tuple[str, float]], width: int) -> Page:
    if not crops:
        return Page()
    area = [c.shape[0] * c.shape[1] for c in crops]
    share = 1 - sum(a for a, (_, p) in zip(area, read, strict=True) if p >= SURE) / sum(area)
    least = SURE if share < UNREAD else SURE_AMONG_UNREAD
    lines = [
        Line(text, round(crop.shape[0] / width, 4), row)
        for crop, row, (text, p) in zip(crops, rows, read, strict=True)
        if p >= least and _letters(text) >= 2
    ]
    usual = float(np.median([c.shape[0] for c in crops]))
    remark = any(
        p < SURE - 0.05 and _letters(text) >= WORD and crop.shape[0] > 1.3 * usual
        for crop, (text, p) in zip(crops, read, strict=True)
    )
    return Page(lines, len(crops), round(share, 2), remark)


def _letters(text: str) -> int:
    return len(re.sub(r"[\W_]", "", text))


def _read(reader: _Reader, paths: list[Path]) -> list[Page]:
    sizes, crops, rows = {}, {}, {}
    with ThreadPoolExecutor(3) as pool:
        images = dict(enumerate(pool.map(cv2.imread, map(str, paths))))
    for i in sorted(images, key=lambda i: images[i].shape):
        sizes[i] = images[i].shape[1]
        crops[i], rows[i] = reader.find(images.pop(i))
    # On a handwritten page recognition is wasted, so the longest lines go first and may end it.
    order = {i: sorted(range(len(c)), key=lambda k: -c[k].shape[1] / c[k].shape[0]) for i, c in crops.items()}
    read = {i: [("", 0.0)] * len(c) for i, c in crops.items()}
    for part in (slice(0, PROBE), slice(PROBE, None)):
        jobs = [(i, k) for i in crops if part.start == 0 or max((p for _, p in read[i]), default=0) >= SURE
                for k in order[i][part]]  # fmt: skip
        for (i, k), line in zip(jobs, reader.read([crops[i][k] for i, k in jobs]), strict=True):
            read[i][k] = line
    return [_judge(crops[i], rows[i], read[i], sizes[i]) for i in range(len(paths))]


def read_frames(paths: list[Path], at_once: int = 50) -> list[Page]:
    """What is written on every image."""
    pages, reader = [], None
    for k in range(0, len(paths), at_once):
        chunk = paths[k : k + at_once]
        try:
            reader = reader or _Reader(gpu=True)
            pages += _read(reader, chunk)
        except Exception as e:  # no GPU, or its memory is full right now, which may be over for the next images
            reason = str(e).strip().rpartition("\n")[2][:200]
            print(f"warning: {len(chunk)} images are read on the CPU, which is slower: {reason}", file=sys.stderr)
            reader = None
            pages += _read(_Reader(gpu=False), chunk)
    return pages
