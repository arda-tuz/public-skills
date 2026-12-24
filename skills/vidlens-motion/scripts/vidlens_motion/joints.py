"""Arms and legs of a human-like character: 17 joints per frame, the angles between them, and the skeleton drawn on the key poses."""

from __future__ import annotations

import cv2
import numpy as np

from .clip import Frames

MODEL = "usyd-community/vitpose-plus-large"  # Apache-2.0
NAMES = (
    "nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle",
)  # fmt: skip
BONES = (
    (5, 7),
    (7, 9),
    (6, 8),
    (8, 10),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (5, 6),
    (11, 12),
    (5, 11),
    (6, 12),
    (0, 5),
    (0, 6),
)
SURE = 0.35
DOUBT = 0.7  # against characters with known joints, elbows below it were off by up to 80 degrees
HUMAN = 0.5  # human-like figures reach 0.8 and more, others stay below 0.2
BENDS = {  # the angle at the middle joint: 180 is a straight limb
    "l_elbow": (5, 7, 9), "r_elbow": (6, 8, 10), "l_shoulder": (7, 5, 11), "r_shoulder": (8, 6, 12),
    "l_hip": (5, 11, 13), "r_hip": (6, 12, 14), "l_knee": (11, 13, 15), "r_knee": (12, 14, 16),
}  # fmt: skip


def load():
    from transformers import AutoProcessor, VitPoseForPoseEstimation
    from transformers.utils import logging

    logging.set_verbosity_error()
    logging.disable_progress_bar()
    return AutoProcessor.from_pretrained(MODEL), VitPoseForPoseEstimation.from_pretrained(MODEL)


def find(fr: Frames, table: np.ndarray, seen: np.ndarray, batch: int = 8) -> np.ndarray:
    """(frames, 17, x y trust) in pixels of the clip; frames in which the object is not seen stay empty."""
    import torch

    processor, model = load()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    kind = torch.float16 if device == "cuda" else torch.float32  # half the memory, the same joints
    model.to(device, kind).eval()
    out = np.full((len(fr), 17, 3), np.nan)
    at = np.flatnonzero(seen)
    for part in (at[i : i + batch] for i in range(0, len(at), batch)):
        boxes = [np.array([[x0, y0, x1 - x0, y1 - y0]]) / fr.scale for x0, y0, x1, y1 in table[part, 2:6]]
        images = [cv2.cvtColor(fr.images[i], cv2.COLOR_BGR2RGB) for i in part]
        given = processor(images, boxes=boxes, return_tensors="pt").to(device)
        given["pixel_values"] = given["pixel_values"].to(kind)
        with torch.inference_mode():
            found = model(**given, dataset_index=torch.zeros(len(part), dtype=torch.long, device=device))
        found.heatmaps = found.heatmaps.float()
        for i, people in zip(part, processor.post_process_pose_estimation(found, boxes=boxes), strict=True):
            out[i, :, :2] = people[0]["keypoints"].cpu().numpy() * fr.scale
            out[i, :, 2] = people[0]["scores"].cpu().numpy()
    return out


def angles(joints: np.ndarray) -> dict[str, np.ndarray]:
    """Degrees per frame, empty where a joint is not sure."""
    p = np.where(joints[:, :, 2:] > SURE, joints[:, :, :2], np.nan)
    out = {}
    for name, (a, b, c) in BENDS.items():
        u, v = p[:, a] - p[:, b], p[:, c] - p[:, b]
        cos = (u * v).sum(axis=1) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-9)
        out[name] = np.degrees(np.arccos(np.clip(cos, -1, 1)))
    spine = (p[:, 5] + p[:, 6]) / 2 - (p[:, 11] + p[:, 12]) / 2
    out["lean"] = np.degrees(np.arctan2(spine[:, 0], -spine[:, 1]))
    return out


def doubtful(joints: np.ndarray) -> dict[str, np.ndarray]:
    """Frames in which an elbow cannot be read from the picture: a joint is hidden, or a half of the arm looks far shorter
    than it is because it points towards or away from the camera. Knees and hips were right in such frames too."""
    p = joints[:, :, :2]
    out = {n: joints[:, list(BENDS[n]), 2].min(axis=1) < DOUBT for n in ("l_elbow", "r_elbow")}
    for bones in (((5, 7), (6, 8)), ((7, 9), (8, 10))):
        length = np.array([np.linalg.norm(p[:, a] - p[:, b], axis=1) for a, b in bones])
        short = length < 0.5 * np.nanpercentile(length, 95) if (~np.isnan(length)).any() else length < 0
        out["l_elbow"] |= short[0]
        out["r_elbow"] |= short[1]
    return out


def draw(im: np.ndarray, joints: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    """Skeleton on a crop: the character's left side green, its right side orange."""
    out, k = im.copy(), im.shape[1] / box[2]
    at = ((joints[:, :2] - box[:2]) * k * 16).round()
    for a, b in BONES:
        if min(joints[a, 2], joints[b, 2]) > SURE:
            colour = (90, 220, 60) if a % 2 else (30, 140, 255)
            cv2.line(out, tuple(map(int, at[a])), tuple(map(int, at[b])), colour, 2, cv2.LINE_AA, 4)
    return out


def trust(joints: np.ndarray) -> float:
    return float(np.nanmean(joints[:, 5:, 2]))


def describe(joints: np.ndarray, first: int, poses: list[int], period: float = 0) -> list[str]:
    """With a period, each row is the middle value of all cycles at that moment of the cycle."""
    if trust(joints) < HUMAN:
        return [
            f" joints: none, this is no human-like figure (trust {trust(joints):.2f}): read limbs from the pictures"
        ]
    out = [f" joints: trust {trust(joints):.2f}"]
    bend = angles(joints)
    out.append("  angles in the picture plane [deg], 180 = straight limb; lean: + is to the right; empty = not sure")
    out[-1] += (
        "; ? = do not use it: the arm is hidden or points towards or away from the camera, read it from the picture"
    )
    out.append("  frame " + " ".join(f"{n:>10}" for n in bend))
    if period:
        out[-2] += f"; middle value of all cycles of {period:g} frames"
    f = np.arange(len(joints))
    weak = doubtful(joints)
    for i in poses:
        same = np.abs((f - i + period / 2) % period - period / 2) <= 1 if period else f == i
        row = []
        for name, v in bend.items():
            known = (~np.isnan(v[same])).any()
            mark = "?" if known and name in weak and weak[name][same].mean() > 0.5 else ""
            row.append(f"{round(float(np.nanmedian(v[same])))}{mark}" if known else "")
        out.append(f"  {first + i:5d} " + " ".join(f"{v:>10}" for v in row))
    out.append(
        "  range "
        + " ".join(
            f"{f'{np.nanpercentile(v, 2):.0f}..{np.nanpercentile(v, 98):.0f}' if (~np.isnan(v)).any() else '':>10}"
            for v in bend.values()
        )
    )
    return out


def table(joints: np.ndarray, first: int) -> tuple[str, np.ndarray]:
    bend, weak = angles(joints), doubtful(joints)
    names = [
        "frame",
        *(f"{n}_{c}" for n in NAMES for c in ("x", "y", "trust")),
        *bend,
        *(f"{n}_doubtful" for n in weak),
    ]
    return ",".join(names), np.column_stack(
        [np.arange(len(joints)) + first, joints.reshape(len(joints), -1), *bend.values(), *weak.values()]
    )
