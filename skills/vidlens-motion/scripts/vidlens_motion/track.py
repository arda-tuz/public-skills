"""Follows one object that the agent has boxed, through flashes, deformation and short disappearances (SAM 2.1)."""

from __future__ import annotations

import os
from dataclasses import dataclass

import cv2
import numpy as np

from .clip import Frames

MODEL = "facebook/sam2.1-hiera-tiny"
SIDES = (768, 1024)  # the smaller one takes half the time and is enough unless the object is small
COLUMNS = ("cx", "cy", "left", "top", "right", "bottom", "area", "angle", "brightness")


@dataclass
class Track:
    masks: np.ndarray  # n, h, w (bool), size of the frames that were read
    table: np.ndarray  # n x 9: centre x, y, left, top, right, bottom, area, angle, brightness (source pixels, degrees)

    @property
    def seen(self) -> np.ndarray:
        return ~np.isnan(self.table[:, 0])


class _Pictures:
    """Hands the model one prepared frame at a time, so that a long clip does not have to fit into memory."""

    def __init__(self, images: np.ndarray, side: int, device: str, kind):
        import torch

        self.images, self.side, self.device, self.kind = images, side, device, kind
        self.mean, self.std = (
            torch.tensor(v, device=device).view(3, 1, 1) for v in ([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        )

    def __len__(self) -> int:
        return len(self.images)

    def __getitem__(self, i: int):
        import torch

        bgr = cv2.resize(self.images[i], (self.side, self.side), interpolation=cv2.INTER_LINEAR)
        rgb = torch.from_numpy(bgr).to(self.device).flip(2).permute(2, 0, 1).float() / 255
        return ((rgb - self.mean) / self.std).to(self.kind)


def load(side: int):
    """Model and processor for pictures of side x side; from the local cache without asking the network once they are there."""
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    import torch
    from transformers import Sam2VideoConfig, Sam2VideoModel, Sam2VideoProcessor

    device = "cuda" if torch.cuda.is_available() else "cpu"
    kind = torch.float16 if device == "cuda" else torch.float32
    for local in (True, False):
        try:
            shape = Sam2VideoConfig.from_pretrained(MODEL, local_files_only=local)
            shape.image_size = shape.prompt_encoder_config.image_size = side
            shape.vision_config.backbone_feature_sizes = [[side // k] * 2 for k in (4, 8, 16)]
            shape.memory_attention_rope_feat_sizes = [side // 16] * 2
            model = Sam2VideoModel.from_pretrained(MODEL, config=shape, dtype=kind, local_files_only=local)
            prep = Sam2VideoProcessor.from_pretrained(MODEL, local_files_only=local, target_size=side)
            prep.image_processor.size = {"height": side, "width": side}
            return model.to(device).eval(), prep, device, kind
        except OSError:
            if not local:
                raise


def follow(fr: Frames, at: int, box: tuple[float, float, float, float]) -> Track:
    """box is x, y, width, height in source pixels on frame index `at`."""
    import torch

    # a small object keeps the full detail
    side = SIDES[min(box[2] / fr.clip.width, box[3] / fr.clip.height) < 0.12]
    model, prep, device, kind = load(side)
    model.num_maskmem = 3  # of 7: a third faster, the same outline (IoU 0.998)
    n, (h, w) = len(fr), fr.images[0].shape[:2]
    session = prep.init_video_session(
        inference_device=device, inference_state_device=device, video_storage_device=device, dtype=kind
    )
    session.processed_frames = _Pictures(fr.images, side, device, kind)
    session.video_height, session.video_width = h, w
    x, y, bw, bh = (v / fr.scale for v in box)
    prep.add_inputs_to_inference_session(
        inference_session=session, frame_idx=at, obj_ids=1, input_boxes=[[[x, y, x + bw, y + bh]]]
    )
    masks = np.zeros((n, h, w), bool)
    with torch.inference_mode():
        for order, back in ((range(at, n), False), (range(at - 1, -1, -1), True)):
            for i in order:
                out = model(inference_session=session, frame_idx=i, reverse=back)
                m = torch.nn.functional.interpolate(
                    out.pred_masks.float(), size=(h, w), mode="bilinear", align_corners=False
                )
                masks[i] = (m[0, 0] > 0).cpu().numpy()
    return Track(masks, measure(fr, masks))


def measure(fr: Frames, masks: np.ndarray) -> np.ndarray:
    k = fr.scale
    out = np.full((len(masks), 9), np.nan)
    for i, m in enumerate(masks):
        u = m.astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(u, connectivity=8)
        if count < 2 or m.sum() < 12:
            continue
        for c in range(1, count):  # crumbs far smaller than the object only disturb the box
            if stats[c, 4] < 0.02 * m.sum():
                u[labels == c] = 0
        mo = cv2.moments(u, True)
        ys, xs = np.nonzero(u)
        angle = 0.5 * np.degrees(np.arctan2(2 * mo["mu11"], mo["mu20"] - mo["mu02"]))
        light = cv2.cvtColor(fr.images[i], cv2.COLOR_BGR2GRAY)[u > 0].mean()
        out[i] = (
            mo["m10"] / mo["m00"] * k,
            mo["m01"] / mo["m00"] * k,
            xs.min() * k,
            ys.min() * k,
            (xs.max() + 1) * k,
            (ys.max() + 1) * k,
            mo["m00"] * k * k,
            angle,
            light,
        )
    turn = out[:, 7]
    ok = ~np.isnan(turn)
    turn[ok] = np.unwrap(turn[ok], period=180)
    return out


def key_poses(masks: np.ndarray, table: np.ndarray, count: int) -> list[int]:
    """Frames whose outline differs most from the ones already taken: the poses an animator would draw."""
    ok = np.flatnonzero(~np.isnan(table[:, 0]))
    if len(ok) <= count:
        return ok.tolist()
    shapes = []
    for i in ok:
        ys, xs = np.nonzero(masks[i])
        side = max(np.ptp(xs), np.ptp(ys), 8) + 1
        cy, cx = ys.mean(), xs.mean()
        a = cv2.warpAffine(
            masks[i].astype(np.float32),
            np.float32([[32 / side, 0, 16 - cx * 32 / side], [0, 32 / side, 16 - cy * 32 / side]]),
            (32, 32),
            flags=cv2.INTER_AREA,
        )
        shapes.append(cv2.GaussianBlur(a, (0, 0), 1.2).ravel())
    shapes = np.stack(shapes)
    taken = [0, len(ok) - 1]
    gap = np.minimum(*(np.linalg.norm(shapes - shapes[t], axis=1) for t in taken))
    while len(taken) < count:
        j = int(np.argmax(gap))
        if gap[j] <= 1e-6:
            break
        taken.append(j)
        gap = np.minimum(gap, np.linalg.norm(shapes - shapes[j], axis=1))
    return sorted(int(ok[t]) for t in taken)


def crops(clip, table: np.ndarray, poses: list[int]) -> list[tuple[int, int, int, int]]:
    """The same size of window around the object on each of these frames, so that sizes can be compared."""
    x0, y0, x1, y1 = table[poses, 2:6].T
    side = np.array([np.percentile(x1 - x0, 90) * 1.15 + 8, np.percentile(y1 - y0, 90) * 1.15 + 8])
    side = np.minimum(np.maximum(side, 48), [clip.width, clip.height]).round()
    middle = np.column_stack([(x0 + x1) / 2, (y0 + y1) / 2])
    corner = np.clip(middle - side / 2, 0, np.array([clip.width, clip.height]) - side)
    return [tuple(int(v) for v in (*c, *side)) for c in corner]


def cutout(crop: np.ndarray, mask: np.ndarray, box: tuple[int, int, int, int], scale: float) -> np.ndarray:
    """The object alone: the outline, smoothed to the full resolution, as transparency."""
    h, w = crop.shape[:2]
    move = np.float32([[scale, 0, scale / 2 - 0.5 - box[0]], [0, scale, scale / 2 - 0.5 - box[1]]])
    soft = cv2.warpAffine(cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.7), move, (w, h), flags=cv2.INTER_LINEAR)
    alpha = np.clip((soft - 0.5) * max(2.0, 4 / scale) + 0.5, 0, 1)
    return np.dstack([crop, (alpha * 255).astype(np.uint8)])


def cycle(masks: np.ndarray, table: np.ndarray, images: np.ndarray, scale: float) -> list[tuple[int, int, float]]:
    """Spans in which the object repeats itself (run, walk, spin) and their period in frames."""
    ok = ~np.isnan(table[:, 0])
    n = len(ok)
    if ok.sum() < 16:
        return []
    side = float(np.nanpercentile(np.maximum(table[:, 4] - table[:, 2], table[:, 5] - table[:, 3]), 80)) / scale
    look = np.zeros((n, 32 * 32), np.float32)
    for i in np.flatnonzero(ok):
        cx, cy = (table[i, 2] + table[i, 4]) / 2 / scale, (table[i, 3] + table[i, 5]) / 2 / scale
        m = np.float32([[32 / side, 0, 16 - cx * 32 / side], [0, 32 / side, 16 - cy * 32 / side]])
        g = cv2.cvtColor(images[i], cv2.COLOR_BGR2GRAY).astype(np.float32) * masks[i]
        look[i] = cv2.GaussianBlur(cv2.warpAffine(g, m, (32, 32), flags=cv2.INTER_AREA), (0, 0), 0.8).ravel()
    out, i = [], 0
    while i + 16 <= n:
        best = None
        for long in (n - i, 120, 72, 48, 32, 24):
            if long > n - i or not ok[i : i + long].all():
                continue
            part = look[i : i + long]
            far = min(long // 2, 90)
            d = np.array([np.linalg.norm(part[k:] - part[:-k], axis=1).mean() for k in range(1, far + 1)])
            if d.max() < 0.05 * np.linalg.norm(part, axis=1).mean():
                continue
            dips = [k for k in range(3, far - 1) if d[k] <= d[k - 1] and d[k] < d[k + 1] and d[k] < 0.45 * d[:k].max()]
            if dips:
                k = min(q for q in dips if d[q] < 1.35 * min(d[v] for v in dips) + 0.02 * d.max())
                best = (
                    i,
                    i + long - 1,
                    float(k + 1 + 0.5 * (d[k - 1] - d[k + 1]) / max(d[k - 1] - 2 * d[k] + d[k + 1], 1e-9)),
                )
                break
        if best:
            if out and abs(out[-1][2] - best[2]) < 1 and out[-1][1] >= best[0] - 9:
                out[-1] = (out[-1][0], best[1], out[-1][2])
            else:
                out.append(best)
            i = best[1] + 1
        else:
            i += 8
    return out


def describe(t: Track, fr: Frames, scan) -> tuple[list[str], dict]:
    from . import camera, curves

    n, tab, fps = len(fr), t.table, fr.clip.fps
    f = np.arange(n) + fr.first
    ok = t.seen
    out = []
    pos = np.column_stack([(tab[:, 2] + tab[:, 4]) / 2, (tab[:, 3] + tab[:, 5]) / 2])
    m = min(n, len(scan.poses))
    ground = "on the screen"
    if not scan.camera_known:
        ground += ", and the camera behind them is not known"
    if scan.camera_known and np.abs(scan.poses[:m] - np.eye(3)).max() > 0.004:
        k = scan.frames.scale
        for i in range(m):
            inverse = np.linalg.inv(scan.poses[i])
            pos[i] = camera.on(inverse, pos[i : i + 1] / k)[0] * k
        ground = f"relative to the ground, camera motion taken out (pixels as in frame {fr.first})"
    size = tab[:, 4:6] - tab[:, 2:4]
    rest = np.nanmedian(size, axis=0)
    first = int(np.flatnonzero(ok)[0])
    out.append(
        f"frame {fr.first + first}: centre {pos[first, 0]:.0f},{pos[first, 1]:.0f}, usual size {rest[0]:.0f}x{rest[1]:.0f} px. Positions are {ground}."
    )
    light = tab[:, 8]
    usual = np.nanmedian(light)
    series = [
        ("x [px]", pos[:, 0], 1.5),
        ("y [px, down is +]", pos[:, 1], 1.5),
        ("width [% of usual]", size[:, 0] / rest[0] * 100, max(2.0, 150 / rest[0])),
        ("height [% of usual]", size[:, 1] / rest[1] * 100, max(2.0, 150 / rest[1])),
    ]
    # animation on twos: a repeated picture is no second measurement, only a step that would look like noise
    new = np.ones(n, bool)
    held = scan.changed[:m] < 4e-4
    if 0.3 < held.mean() < 0.95:
        new[:m] = ~held
        new[0] = True
    # a hit stop ends with a start at full speed: the motion before it and the one after it are two motions
    breaks = [i for e in scan.events if e.kind in ("hitstop", "cut") for i in (e.start, e.end)]
    long = np.nanmedian(np.maximum(size[:, 0], size[:, 1]) / np.minimum(size[:, 0], size[:, 1]))
    if long > 1.25:
        series.append(("angle [deg, clockwise is +]", tab[:, 7] - tab[first, 7], 2.0))
    order = np.arange(n)
    if inside := [e.start for e in scan.events if e.kind == "cut" and first < e.start < n]:
        out.append(
            f"  the shot changes at frame {', '.join(str(fr.first + i) for i in inside)}: size and place before and after it have nothing to do with each other"
        )
    data: dict = dict(size=rest.round(1).tolist(), positions=ground, motion={}, flashes=[], cycles=[])
    rounds = cycle(t.masks, tab, fr.images, fr.scale)
    jobs, owner, found = [], [], []
    for name, y, floor in series:
        good = ok.copy()
        for a, b, period in rounds:
            i = a + np.flatnonzero(new[a : b + 1] & ok[a : b + 1])
            if len(i) > 16 and np.ptp(y[i]) > 2.5 * floor and (o := curves.repeating(f[i], y[i], period, floor, fps)):
                found.append((name, [o]))
                good[a : b + 1] = False
        for a, b in [r for p, q in scan.shots() for r in _runs(good & (p <= order) & (order < q), 6)]:
            i = a + np.flatnonzero(new[a : b + 1])
            if len(i) > 5 and np.ptp(y[i]) > 2.5 * floor:
                jobs.append((f[i], y[i], fps, floor, np.searchsorted(i, breaks).tolist()))
                owner.append(name)
    found += zip(owner, curves.explain_all(jobs), strict=True)
    for name, y, _ in series:
        fits = sorted((o for who, part in found if who == name for o in part), key=lambda o: o.start)
        if fits:
            out += [
                f" {name}",
                *(f"  {max(f[0], o.start):.0f}-{min(f[-1], o.end):.0f} {o.kind}: {o.text}" for o in fits),
            ]
            data["motion"][name] = [o.plain() for o in fits]
        else:
            out.append(f" {name} steady at {np.nanmedian(y):.4g}")
    flash = ok & (np.abs(light - usual) > 45)
    for a, b in _runs(flash, 1):
        if b - a < 30:
            top = light[a : b + 1][np.argmax(np.abs(light[a : b + 1] - usual))]
            out.append(f" flash: frames {f[a]}-{f[b]} ({b - a + 1}), brightness {usual:.0f} -> {top:.0f}")
            data["flashes"].append([int(f[a]), int(f[b])])
    for a, b, period in rounds:
        out.append(
            f" repeats itself every {period:.1f} frames ({fps / period:.2f} per second) in frames {f[a]}-{f[b]}; half of it if left and right look alike"
        )
        data["cycles"].append(dict(start=int(f[a]), end=int(f[b]), frames=round(period, 2)))
    return out, data


def _runs(ok: np.ndarray, least: int) -> list[tuple[int, int]]:
    out, i = [], 0
    while i < len(ok):
        if not ok[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(ok) and ok[j + 1]:
            j += 1
        if j - i + 1 >= least:
            out.append((i, j))
        i = j + 1
    return out
