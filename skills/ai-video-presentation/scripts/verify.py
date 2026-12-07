#!/usr/bin/env python3
"""Measures a finished video against the plan it was built from.

  python3 verify.py [--style guided|plain] [<video>]              default: the video of the style in out/
  python3 verify.py [--style ...] [<video>] --fit <length>        the faster copy made with `compose.py fit`
                    [--own <video>]                               the same video at its own speed, if it is
                                                                  not the one in out/

Checks the file itself, not the steps that made it.

Both styles: length of picture and sound, loudness of the whole and of every part, and that every part's voice
sits at the second the plan gives it, at its beginning and at its end (the sound of the file is compared with
the speaker's recording).
guided: every mark appears in the picture at the moment it was planned for. The frames around that moment are
  read from the file and the pixels in the colour of the mark are counted where the mark belongs.
plain: nothing is drawn, so the picture itself is compared. Every slide part shows its slide outside the
  webcam; the webcam shows the speaker's recording of that second; a part of the demonstration shows the
  captured picture of that second; and the capture has no missed or late step and no pointer under the webcam.
Writes sheets of frames to look at into work/<style>/sheets/.

The faster video is measured against the video at its own speed (measured before): a voice played faster at
the same pitch has other samples, so the rise and fall of its loudness is compared instead, and the picture is
looked for at its faster second. Voice and picture together show that the faster video is still in step.
"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

import common as C
import compose as K
import layout as L
import slidegeo as G

RATE = 8000
FPS = K.FPS
LINE = 3                 # width of the line of a mark, in pixels of the picture
BEFORE, AFTER = 0.45, 0.65


def sound(path, start=None, seconds=None):
    cmd = ["ffmpeg", "-v", "error"]
    if start is not None:
        cmd += ["-ss", "%.4f" % start, "-t", "%.4f" % seconds]
    raw = subprocess.run(cmd + ["-i", path, "-vn", "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def lag(ref, got, span=0.5):
    """Seconds by which the sound `got` is later than `ref`; both were cut from the same planned moment."""
    n = min(len(ref), len(got))
    best, bv = 0, -1e18
    for k in range(-int(span * RATE), int(span * RATE) + 1):
        a, b = (ref[:n - k], got[k:n]) if k >= 0 else (ref[-k:n], got[:n + k])
        v = float(np.dot(a, b)) / max(1, len(a))
        if v > bv:
            bv, best = v, k
    return best / RATE


def shape(x, win):
    """How loud a sound is around every sample: the mean of its power over `win` seconds."""
    n = max(1, int(win * RATE))
    return np.convolve(x.astype(np.float64) ** 2, np.ones(n) / n, mode="same")


def lag_of_shape(ref, got, pre, quick, span=0.3, step=0.002):
    """Seconds by which the sound `got` is later than planned, where `got` is `ref` played `quick` times as fast
    and starts `pre` seconds before the planned moment. The loudness of both is compared along the time of
    `got`."""
    a_all, b_all = shape(ref, 0.02 * quick), shape(got, 0.02)
    t = np.arange(0.0, len(ref) / RATE / quick - 0.02, step)
    a = np.sqrt(a_all[np.minimum(len(a_all) - 1, (t * quick * RATE).astype(int))])
    a = a - a.mean()
    best, bv = 0.0, -1e18
    for d in np.arange(-span, span + step / 2, step):
        i = ((t + pre + d) * RATE).astype(int)
        if i[0] < 0 or i[-1] >= len(b_all):
            continue
        b = np.sqrt(b_all[i])
        b = b - b.mean()
        v = float(np.dot(a, b)) / max(1e-12, float(np.linalg.norm(a) * np.linalg.norm(b)))
        if v > bv:
            bv, best = v, float(d)
    return best


def marks_of(parts, demo):
    """Every mark of the video: the second it was planned for and the place of its frame in the picture."""
    slides = {s["name"]: s for s in C.load(os.path.join(K.SCENES, "slides.json"))["scenes"]}
    k = K.L.SW / demo.get("viewport", [K.L.SW])[0]      # the application is shown at the width of the picture
    out = []
    for p in parts:
        if p["scene"] == "demo":
            cues = [(c["due"], [v * k for v in c["box"]] if c.get("box") else None, c["what"]) for c in demo.get("cues", [])
                    if c["do"] == "mark" and not str(c.get("note", "")).startswith("missed")]
        else:
            cues = [(c["t"], [c["rect"][0] - c.get("pad", 8), c["rect"][1] - c.get("pad", 8), c["rect"][2] + 2 * c.get("pad", 8), c["rect"][3] + 2 * c.get("pad", 8)], c["say"])
                    for c in slides[p["scene"]]["cues"] if c["do"] == "mark"]
        start, seconds = K.place(p)
        quick = p["seconds"] / seconds
        for t, box, say in cues:
            if box and p["offset"] <= t < p["offset"] + p["seconds"] - 0.55 * quick:
                out.append({"part": p["name"], "at": start + (t - p["offset"]) / quick, "box": box, "say": say})
    return out


def appears(video, m):
    """When the mark `m` appears in the file. Frame by frame around its planned second, the pixels in the colour
    of the mark are counted along the four sides of its frame. A side on which the mark before it is still
    showing (two lines of a table share one) says nothing and is left out."""
    x, y, w, h = m["box"]
    # The piece of the picture that is read: on even pixels, because the picture is stored with one colour value
    # for two pixels and a cut on an odd pixel would be moved without notice.
    x0, y0 = max(0, int(x) - 6) // 2 * 2, max(0, int(y) - 6) // 2 * 2
    x1, y1 = min(K.L.SW, (int(x + w) + 7) // 2 * 2), min(K.L.SH, (int(y + h) + 7) // 2 * 2)
    cw, ch = x1 - x0, y1 - y0
    first = int((m["at"] - BEFORE) * FPS)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.4f" % ((first - 0.5) / FPS), "-t", "%.4f" % (BEFORE + AFTER), "-i", video, "-an",
                          "-vf", "crop=%d:%d:%d:%d" % (cw, ch, x0, y0), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8)
    if len(fr) % (cw * ch * 3):
        raise SystemExit("the piece of the picture read for a mark has another size than asked for: %r" % (m,))
    fr = fr.reshape(-1, ch, cw, 3).astype(np.int16)
    r, g, b = fr[..., 0], fr[..., 1], fr[..., 2]
    hit = (r > 185) & (g > 40) & (g < 150) & (b < 95) & (r - g > 70)
    at = lambda sec: min(len(fr) - 1, max(0, int(round(sec * FPS)) - first))
    ax, ay, bx, by = int(x) - x0, int(y) - y0, int(x + w) - x0, int(y + h) - y0
    T = 5
    sides = [(hit[:, max(0, ay - T):ay + T, :], LINE * w), (hit[:, by - T:by + T, :], LINE * w),
             (hit[:, ay + T:by - T, max(0, ax - T):ax + T], LINE * max(0, h - 2 * T)), (hit[:, ay + T:by - T, bx - T:bx + T], LINE * max(0, h - 2 * T))]
    n, line = np.zeros(len(fr)), 0
    for part, length in sides:
        count = part.reshape(len(fr), -1).sum(1)
        if length > 0 and count[at(m["at"] - 0.25)] < 0.15 * length:
            n, line = n + count, line + length
    base, shown = int(n[at(m["at"] - 0.25)]), int(n[at(m["at"] + 0.5)])
    if line < 0.45 * LINE * 2 * (w + h):
        return {**m, "base": base, "shown": shown, "line": line, "drawn": None, "seen": None}
    seen = None
    for k in range(len(n)):
        if n[k] - base >= 0.15 * max(1, shown - base):
            seen = (first + k) / FPS - m["at"]
            break
    return {**m, "base": base, "shown": shown, "line": line, "drawn": shown - base >= 0.3 * line, "seen": seen}


def guided_picture(video, parts, demo):
    """Every mark in the picture at its planned second. Returns whether all are, and a moment to look at per part."""
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(lambda m: appears(video, m), marks_of(parts, demo)))
    hidden = [m for m in found if m["drawn"] is None]
    for m in hidden:
        print("  mark  %-5s at %d:%05.2f \"%s\": the mark before it is still showing on most of its frame; look at it" % (m["part"], m["at"] // 60, m["at"] % 60, m["say"]))
    found = [m for m in found if m["drawn"] is not None]
    late = [m for m in found if not m["drawn"] or m["seen"] is None or not -0.12 <= m["seen"] <= 0.30]
    for m in late:
        print("  mark  %-5s at %d:%05.2f \"%s\": %d pixels of its colour before, %d after (line about %d), appears %s" % (
            m["part"], m["at"] // 60, m["at"] % 60, m["say"], m["base"], m["shown"], m["line"],
            "not at all" if m["seen"] is None else "%+.2f s from its second" % m["seen"]))
    seen = sorted(m["seen"] for m in found if m["seen"] is not None)
    if seen:
        print("marks   %d measured, %d not as planned, %d not measurable; they appear %+.2f to %+.2f s from their planned second (middle %+.2f)" % (
            len(found), len(late), len(hidden), seen[0], seen[-1], seen[len(seen) // 2]))
    else:
        print("marks   none in this video")
    shots = []
    for p in parts:
        mine = [m for m in found if m["part"] == p["name"]]
        start, seconds = K.place(p)
        shots.append((p["name"], mine[len(mine) // 2]["at"] + 0.6 if mine else start + seconds / 2))
    return not late, shots


def frame(path, t, size, vf=None):
    """One frame of a video at second `t`, as numbers (height, width, 3). `vf` is applied before `size` is read."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.4f" % max(0.0, t), "-i", path, "-frames:v", "1", "-an"] + (["-vf", vf] if vf else []) +
                         ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    if len(raw) != size[0] * size[1] * 3:
        raise SystemExit("a frame of %s at %.2f s has another size than %d x %d" % (path, t, size[0], size[1]))
    return np.frombuffer(raw, np.uint8).reshape(size[1], size[0], 3).astype(np.int16)


def plain_picture(video, parts, demo):
    """The picture of the plain style against what it was made from. Returns whether it is as planned, and a
    moment to look at per part."""
    ok, shots = True, []
    worst = {"slide": (0.0, ""), "demo": (0.0, ""), "webcam": (0.0, "")}
    shifts = []
    frames = C.load(os.path.join(K.CAPTURE, "demo", "frames.json")) if any(p["scene"] for p in parts) else None

    def look(p):
        start, seconds = K.place(p)
        quick = p["seconds"] / seconds
        # A moment in the middle of the part, on the middle of a frame.
        local = (int(p["seconds"] / 2 * FPS / quick) + 0.5) / FPS * quick
        at = start + local / quick
        got = frame(video, at, (C.W, C.H))
        cx, cy, cw, ch = K.cam_box(p)
        if p["scene"]:
            t = p["offset"] + local
            last = [f for f in frames["frames"] if f["t"] <= t + 1e-6][-1]
            want = np.asarray(Image.open(os.path.join(K.CAPTURE, "demo", last["file"])).convert("RGB").resize((C.W, C.H))).astype(np.int16)
            kind = "demo"
        else:
            want = np.asarray(Image.open(G.png(p["slide"], C.W, C.H)).convert("RGB")).astype(np.int16)
            kind = "slide"
        d = np.abs(got - want).mean(2)
        d[max(0, cy - 4):cy + ch + 4, max(0, cx - 4):cx + cw + 4] = 0
        picture = float(d.sum() / (d.size - (cw + 8) * (ch + 8)))
        # The webcam: the piece of the recording that belongs to this moment, cut and reduced as the video has it.
        cam, shift = None, None
        inside = sum(c["e"] - c["s"] for c in p["clips"])
        lead = p["seconds"] - inside                                 # a part that waits shows the speaker before the first word
        clip_at = local - lead
        if clip_at >= 0:
            passed = 0.0
            for c in p["clips"]:
                if clip_at < passed + (c["e"] - c["s"]):
                    src = c["s"] + clip_at - passed
                    crop = K.L.crop_of(p["who"], *K.picture_size(p["who"]))
                    vf = "crop=%d:%d:%d:%d,scale=%d:%d:flags=lanczos" % (crop[2], crop[3], crop[0], crop[1], cw, ch)
                    box = got[cy:cy + ch, cx:cx + cw]
                    diffs = {k: float(np.abs(box - frame(C.work(p["who"], "norm.mkv"), src + k / FPS, (cw, ch), vf)).mean()) for k in range(-2, 3)}
                    # A recording made at fewer frames a second holds each picture for several frames: among
                    # frames that fit equally well the nearest one counts.
                    cam = min(diffs.values())
                    shift = min((k for k in diffs if diffs[k] <= cam + 0.05), key=abs)
                    break
                passed += c["e"] - c["s"]
        return p, at, kind, picture, cam, shift

    with ThreadPoolExecutor(6) as pool:
        looked = list(pool.map(look, parts))
    for p, at, kind, picture, cam, shift in looked:
        shots.append((p["name"], at))
        worst[kind] = max(worst[kind], (picture, p["name"]))
        if picture > 4.0:
            print("  part %-6s at %d:%05.2f: the picture differs from its %s by %.1f levels a pixel outside the webcam" % (p["name"], at // 60, at % 60, kind, picture))
            ok = False
        if cam is not None:
            worst["webcam"] = max(worst["webcam"], (cam, p["name"]))
            shifts.append(shift)
            if cam > 8.0:
                print("  part %-6s at %d:%05.2f: the webcam differs from the speaker's recording of that second by %.1f levels a pixel" % (p["name"], at // 60, at % 60, cam))
                ok = False
    print("slides  largest difference of a slide part from its slide, outside the webcam: %.2f levels a pixel (%s)" % worst["slide"])
    if frames:
        print("demo    largest difference of a demo part from the captured picture: %.2f levels a pixel (%s)" % worst["demo"])
    print("webcam  largest difference from the speaker's recording: %.2f levels a pixel (%s); nearest frame of the recording: %s" % (
        worst["webcam"] + (", ".join("%+d in %d parts" % (k, shifts.count(k)) for k in sorted(set(shifts))),)))
    if any(abs(k) > 1 for k in shifts):
        print("  the webcam is more than one frame away from the speaker's recording in %d parts: picture and voice of the speaker are not together" % sum(abs(k) > 1 for k in shifts))
        ok = False

    if frames:
        # The capture of the demonstration: every step where and when it was planned.
        cues = demo.get("cues", [])
        missed = [c for c in cues if str(c.get("note", "")).startswith("missed")]
        late = [c for c in cues if c["do"] != "gate" and abs(c["late"]) > 0.12]
        size = demo.get("size", frames.get("size"))
        k = C.W / demo.get("viewport", [C.W])[0]
        under = []
        for c in cues:
            if "xy" not in c:
                continue
            part = next((p for p in parts if p["scene"] and p["offset"] <= c["due"] < p["offset"] + p["seconds"]), None)
            cx, cy, cw, ch = K.cam_box(part or parts[0])
            if cx - 8 <= c["xy"][0] * k <= cx + cw + 8 and cy - 8 <= c["xy"][1] * k <= cy + ch + 8:
                under.append(c)
        print("capture frames of %d x %d; %d steps, largest distance from the planned second %.3f s, %d missed, %d with the pointer under the webcam" % (
            size[0], size[1], len(cues), max([abs(c["late"]) for c in cues if c["do"] != "gate"] or [0]), len(missed), len(under)))
        for c in missed:
            print("  step  \"%s\": %s" % (c["what"], c["note"]))
        for c in late:
            print("  step  \"%s\": landed %+.3f s from its second" % (c["what"], c["late"]))
        for c in under:
            print("  step  \"%s\": the pointer lands under the webcam, at %s of the window" % (c["what"], c["xy"]))
        ok &= not missed and not late and not under and list(size) == [C.W, C.H]
        if list(size) != [C.W, C.H]:
            print("  the captured frames are not %d x %d: they would be enlarged in the video" % (C.W, C.H))
    return ok, shots


def main():
    opts, rest = C.args({"--style": True, "--fit": True, "--own": True}, __doc__)
    style = C.style(opts.get("--style"))
    fit = C.seconds_of(opts["--fit"]) if "--fit" in opts else None
    K.use(style, fit)
    own = os.path.abspath(opts["--own"]) if "--own" in opts else C.output(style)       # the video at its own speed
    video = os.path.abspath(rest[0]) if rest else C.output(style, fit)
    parts, total, demo = K.plan()
    if fit:
        about, factors = K.fit_plan(style, fit, parts, total, built=video)
        top = K.fitted(parts, fit, factors)
        print("faster  %.2f s played in %.2f s: %s; largest factor %.4f" % (total, fit, about["about"], top))
        total = fit
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,duration,nb_frames",
                            "-of", "csv=p=0", video], capture_output=True, text=True, check=True).stdout.strip().splitlines()
    print("file    %s, %.1f MB, %s style" % (video, os.path.getsize(video) / 1e6, style))
    for line in probe:
        print("stream  " + line)
    lengths = [float(x) for line in probe for x in re.findall(r"(\d+\.\d+)(?:,|$)", line)[:1]]
    print("plan    %.2f s (%d:%04.1f), %d parts; streams %s" % (total, total // 60, total % 60, len(parts), ", ".join("%.2f s" % v for v in lengths)))
    ok = all(abs(v - total) < 0.25 for v in lengths)
    ok &= any(("video,%d,%d," % (C.W, C.H)) in line or (",%d,%d," % (C.W, C.H)) in line for line in probe)
    if fit:
        frames = [int(line.rsplit(",", 1)[1]) for line in probe if ",video," in line]
        if frames != [round(fit * FPS)]:
            print("  the picture has %s frames, not %d" % (frames, round(fit * FPS)))
            ok = False

    meter = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    tail = meter[meter.rindex("Summary:"):]
    loud = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    peak = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
    print("sound   %.1f LUFS integrated (target %.0f), true peak %.1f dBFS" % (loud, K.TARGET_LUFS, peak))
    ok &= abs(loud - K.TARGET_LUFS) < 1.5 and peak < -0.5

    # Every part's voice at its planned second: the first seconds of the part in the file against the recording,
    # and the last seconds of its last piece, which show whether the pieces in between kept their lengths.
    worst = 0.0
    per = {}
    for p in parts:
        if p["mute"]:
            continue
        spoken = sum(c["e"] - c["s"] for c in p["clips"])
        if abs(spoken - p["seconds"]) > 0.02:
            print("  part %-5s is %.3f s long, its pieces %.3f s" % (p["name"], p["seconds"], spoken))
            ok = False
        start, seconds = K.place(p)
        quick = p["seconds"] / seconds

        def faster(at, n):
            """The lag of the faster video where the video at its own speed has the second `at` of this part."""
            pre = min(0.4, start + at / quick)
            return lag_of_shape(sound(own, p["start"] + at, n), sound(video, start + at / quick - pre, n / quick + pre + 0.4), pre, quick)

        c = p["clips"][0]
        n = min(6.0, c["e"] - c["s"], p["seconds"])
        if n < 1.5:
            continue
        d = faster(0.0, n) if fit else lag(sound(C.work(p["who"], "norm.mkv"), c["s"], n), sound(video, p["start"], n))
        c = p["clips"][-1]
        n = min(6.0, c["e"] - c["s"])
        if n >= 1.5:
            last = faster(spoken - n, n) if fit else lag(sound(C.work(p["who"], "norm.mkv"), c["e"] - n, n), sound(video, p["start"] + spoken - n, n))
            d = max(d, last, key=abs)
        worst = max(worst, abs(d))
        if abs(d) > 0.03:
            print("  part %-5s voice is %+.3f s from its planned second" % (p["name"], d))
        level = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", "%.3f" % start, "-t", "%.3f" % seconds, "-i", video, "-vn",
                                "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r"I:\s+(-?[\d.]+) LUFS", level[level.rindex("Summary:"):])
        if m and p["seconds"] > 8:
            per.setdefault(p["who"], []).append(float(m.group(1)))
            if abs(float(m.group(1)) - K.TARGET_LUFS) > 1.5:
                print("  part %-5s is at %.1f LUFS, the others near %.0f" % (p["name"], float(m.group(1)), K.TARGET_LUFS))
                ok = False
    print("voices  largest distance of a part's voice from its planned second: %.3f s" % worst)
    print("        loudness of the parts by speaker: " + ", ".join("%s %.1f to %.1f LUFS" % (w, min(v), max(v)) for w, v in sorted(per.items())))
    ok &= worst <= 0.05

    good, shots = (guided_picture if style == "guided" else plain_picture)(video, parts, demo)
    ok &= good

    # A frame of every part, to look at.
    out_dir = C.sdir(style, "sheets")
    # The sheets of a faster copy carry the name of its file, so that two copies do not share them.
    stem = os.path.splitext(os.path.basename(video))[0] if fit else "final"
    for k in range(0, len(shots), 6):
        page = Image.new("RGB", (1920, 1080 + 54), (255, 255, 255))
        rows = (len(shots[k:k + 6]) + 2) // 3
        for i, (name, t) in enumerate(shots[k:k + 6]):
            png = os.path.join(out_dir, "tmp-final.png")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1", png], check=True)
            cell = Image.open(png).resize((640, 360), Image.LANCZOS)
            x, y = (i % 3) * 640, (i // 3) * (360 + 27)
            page.paste(cell, (x, y + 27))
            ImageDraw.Draw(page).text((x + 8, y + 4), "%s at %d:%04.1f" % (name, t // 60, t % 60), font=L.font(0, 15), fill=(0, 0, 0))
        path = os.path.join(out_dir, "%s-%02d.png" % (stem, k // 6 + 1))
        page.crop((0, 0, 1920, rows * (360 + 27))).save(path)
        print("sheet   " + path)
    if os.path.exists(os.path.join(out_dir, "tmp-final.png")):
        os.remove(os.path.join(out_dir, "tmp-final.png"))
    print("result  " + ("as planned" if ok else "NOT as planned, see above"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
