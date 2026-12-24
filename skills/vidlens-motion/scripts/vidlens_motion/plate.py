"""The scene without what moves in it: frames laid over each other with the camera taken out, and the middle value of every pixel."""

from __future__ import annotations

import cv2
import numpy as np

from . import sheets
from .clip import Clip

MOST = 40  # frames that are laid over each other
WIDEST = 5000


def build(clip: Clip, scan) -> tuple[np.ndarray, tuple[int, int], int, bool]:
    """Picture with transparency where the camera never looked, where the first frame begins in it, how many frames made it, and whether the camera was taken out."""
    n, first, k = len(scan.frames), scan.frames.first, scan.frames.scale
    cut = min((e.start for e in scan.events if e.kind == "cut"), default=n)
    known = scan.firm and 0 not in scan.layers  # only the first shot is used
    good = [i for i in range(cut) if not known or scan.trust[i] >= 0.45] or [0]
    at = [good[i] for i in np.unique(np.linspace(0, len(good) - 1, min(MOST, len(good))).round().astype(int))]
    back = []
    for i in at:
        m = np.linalg.inv(scan.poses[i]) if known else np.eye(3)
        m[:2, 2] = m[:2, 2] * k + (np.eye(2) - m[:2, :2]) @ np.full(
            2, (k - 1) / 2
        )  # from the small picture to full size
        back.append(m)
    corners = np.array([[0, 0, 1], [clip.width, 0, 1], [0, clip.height, 1], [clip.width, clip.height, 1]], float).T
    reach = np.concatenate([(m @ corners)[:2].T for m in back])
    low = np.floor(reach.min(axis=0) + 0.05)
    size = np.minimum(np.ceil(reach.max(axis=0) - 0.05) - low, WIDEST).astype(int)
    place = np.array([[1, 0, -low[0]], [0, 1, -low[1]], [0, 0, 1]])
    stack = np.empty((len(at), size[1], size[0], 3), np.uint8)
    seen = np.empty((len(at), size[1], size[0]), bool)
    for j, (im, m) in enumerate(zip(sheets.pick(clip, [first + i for i in at], clip.width), back, strict=True)):
        move = (place @ m)[:2]
        stack[j] = cv2.warpAffine(im, move, tuple(size), flags=cv2.INTER_LINEAR)
        seen[j] = cv2.warpAffine(np.full(im.shape[:2], 255, np.uint8), move, tuple(size)) > 250
    out = np.zeros((size[1], size[0], 4), np.uint8)
    for y in range(0, size[1], 64):
        part, ok = stack[:, y : y + 64], seen[:, y : y + 64]
        count = ok.sum(axis=0)
        part[~ok] = 255  # sorted to the end, behind the values that count
        part.sort(axis=0)
        middle = np.maximum(count - 1, 0)[None, :, :, None] // 2
        out[y : y + 64, :, :3] = np.take_along_axis(part, np.broadcast_to(middle, (1, *part.shape[1:])), axis=0)[0]
        out[y : y + 64, :, 3] = (count > 0) * 255
    return out, (int(-low[0]), int(-low[1])), len(at), known


def palette(im: np.ndarray, count: int = 8) -> str:
    """The main colours and how much of the picture each one fills."""
    small = cv2.resize(im, (160, max(2, round(160 * im.shape[0] / im.shape[1]))), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(small[:, :, :3].astype(np.float32) / 255, cv2.COLOR_BGR2Lab).reshape(-1, 3)
    lab = lab[small[:, :, 3].ravel() > 250] if small.shape[2] == 4 else lab
    cv2.setRNGSeed(1)
    _, label, centre = cv2.kmeans(lab, min(count, len(lab)), None, (3, 40, 0.1), 3, cv2.KMEANS_PP_CENTERS)
    bgr = cv2.cvtColor(centre[None], cv2.COLOR_Lab2BGR)[0] * 255
    share = np.bincount(label.ravel(), minlength=len(centre)) / len(label)
    return " ".join(
        "#{2:02x}{1:02x}{0:02x} {s:.0%}".format(*(int(np.clip(v, 0, 255)) for v in bgr[i].round()), s=share[i])
        for i in np.argsort(-share)
    )
