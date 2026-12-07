#!/usr/bin/env python3
"""Builds the video from the cut recordings and the picture: per part the slide or the running application,
the speaker's webcam and the speaker's voice.

  python3 compose.py all [--style guided|plain] [--adopt] [--out <file>]       the whole video
  python3 compose.py parts <id> [<id> ...] [--style ...] [--out <file>]        some parts, as a sample
  python3 compose.py fit <length> --told [--style ...] [--out <file>]          a faster copy of exactly <length>
                                                (900 or 15:00), beside the video at its own speed; the voices
                                                keep their pitch. Built from the plan that `length.py <length>
                                                --plan ...` wrote, and only after the user was told its factors:
                                                without --told the factors are printed and nothing is built.
                                                With part ids and --out: those parts only, as a sample.

guided  the picture at 1600 x 900 with nothing covered, the webcam in the bottom-right cell, the title, the
        speakers and the sections beside it and a clock with the progress below it
plain   the picture fills the frame and the webcam lies over one corner of it; nothing else is drawn

Needs work/<style>/scenes/timeline.json (scenes.py) and the captured scenes under work/<style>/capture/
(capture.mjs); a slide of the plain style needs no scene. Without --out the video goes to out/<output>-<style>.mp4.
Each part is rendered to its own file (work/<style>/build/) and the files are joined without encoding the
picture again. A part whose inputs have not changed since it was last rendered is kept, so a change to one
scene costs one part. --adopt takes the part files that are there without a record as rendered from the
present inputs (after an edit of this script that does not change the picture).
The faster video is rendered from the same captured frames and recordings, not from the finished file, because
the clock of the guided style counts the seconds of the faster video. Its parts are kept in their own folder.
The video at its own speed is never written by `fit`, and `fit` does not run without it.
"""
import json
import os
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import common as C
import layout as L
import slidegeo as G

FPS = C.FPS
TARGET_LUFS = -16.0
# Every part is set to the target on its own, because a speaker is not equally loud in all parts; the gain of
# a part stays within this many dB of the gain of the speaker's whole recording.
TRIM_DB = 4.0
# A seek lands this far before the frame it wants, so that a rounded number can never skip that frame.
EDGE = 0.0005
X264 = ["-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", "60", "-bf", "2"]
# The colours of the video are stored the way players read a picture of this size (BT.709) and the file says
# so. Slides and screen pictures are turned into that form here; left to the defaults they would be stored the
# older way without a note, and a player would show every strong colour about ten levels off.
RGB = "out_color_matrix=bt709:out_range=tv"
TAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
STYLE = SCENES = CAPTURE = BUILD = None
_sizes, _matrix = {}, {}


def use(style, fit=None):
    """Sets the style that is built and the folders that belong to it."""
    global STYLE, SCENES, CAPTURE, BUILD
    STYLE = style
    SCENES, CAPTURE = C.sdir(style, "scenes"), C.sdir(style, "capture")
    # The folder of the part files is made when something is built, so that a refused build leaves nothing behind.
    BUILD = os.path.join(C.sdir(style), "build-fit-%d" % round(fit) if fit else "build")


def loudness(who, clips):
    """Integrated loudness of kept speech of a speaker, so that all voices can be set to one level."""
    norm = C.work(who, "norm.mkv")
    cmd = ["ffmpeg", "-hide_banner", "-nostats"]
    for c in clips:
        cmd += ["-ss", "%.4f" % c["s"], "-t", "%.4f" % (c["e"] - c["s"]), "-i", norm]
    graph = "".join("[%d:a]" % i for i in range(len(clips))) + "concat=n=%d:v=0:a=1,ebur128" % len(clips)
    err = subprocess.run(cmd + ["-filter_complex", graph, "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", err[err.rindex("Summary:"):]).group(1))


def scene_list(scene_dir, tmp):
    """The captured frames of a scene as an input ffmpeg can read with their own times."""
    meta = C.load(os.path.join(scene_dir, "frames.json"))
    fr = meta["frames"]
    name = lambda f: "file '%s'" % os.path.join(os.path.realpath(scene_dir), f).replace("'", "'\\''")
    lines = ["ffconcat version 1.0"]
    for a, b in zip(fr, fr[1:] + [{"t": meta["end"]}]):
        lines += [name(a["file"]), "duration %.4f" % max(0.001, b["t"] - a["t"])]
    lines.append(name(fr[-1]["file"]))
    path = os.path.join(tmp, "frames.ffconcat")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def picture_size(who):
    """Width and height of a speaker's recording as the working copy has it."""
    if who not in _sizes:
        out = C.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", C.work(who, "norm.mkv")]).stdout
        _sizes[who] = tuple(int(v) for v in out.strip().split(",")[:2])
    return _sizes[who]


def older_colours(who):
    """Whether a speaker's recording stores its colours the older way (BT.601) and has to be converted: what its
    working copy says, and where it says nothing, the habit of its kind (a camera that writes the full range of
    values, or a picture smaller than HD, uses the older way)."""
    if who not in _matrix:
        norm = C.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_space", "-of", "csv=p=0", C.work(who, "norm.mkv")]).stdout.strip()
        raw = C.load(C.work(who, "probe.json")).get("video", {})
        _matrix[who] = norm in ("smpte170m", "bt470bg") or (norm != "bt709" and (str(raw.get("pix_fmt", "")).startswith("yuvj") or int(raw.get("height", 1080)) < 720))
    return _matrix[who]


def cam_box(p):
    """Where the webcam of a part lies in the frame: x, y, w, h."""
    return L.CAM if STYLE == "guided" else L.plain_cam(p.get("webcam"))


def render(p, gain_db, clock0, lengths, total, out, slot=None):
    """One part of the video. `clock0` is the second of the video at which the part starts. With `slot`, a
    number of frames, the part is played faster so that it takes exactly that many frames; `clock0`, `lengths`
    and `total` are then those of the faster video."""
    who, clips, dur = p["who"], p["clips"], p["seconds"]
    guided = STYLE == "guided"
    tmp = os.path.join(BUILD, "tmp-" + p["name"])
    os.makedirs(tmp, exist_ok=True)
    # A part is a whole number of frames, and it is cut by counting frames and samples: a length written in
    # seconds lets a frame through whenever the rounded number is a hair above the true one.
    whole = round(dur * FPS)
    samples = whole * 48000 // FPS
    shown = slot / FPS if slot else whole / FPS        # seconds the part takes in the file
    quick = dur / shown
    norm = C.work(who, "norm.mkv")
    cx, cy, cw, ch = cam_box(p)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    n0 = 0
    if guided:
        L.base(p["speaker"], p["section"]).save(os.path.join(tmp, "base.png"))
        for i in range(int(shown) + 2):
            L.bar(p["section"], clock0 + i, lengths, total).save(os.path.join(tmp, "bar-%04d.png" % i))
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", "%.4f" % (dur + 0.5), "-i", os.path.join(tmp, "base.png"),
                "-framerate", "1", "-i", os.path.join(tmp, "bar-%04d.png")]
        n0 = 2
    for c in clips:
        cmd += ["-ss", "%.6f" % max(0.0, c["s"] - EDGE), "-t", "%.6f" % (c["e"] - c["s"] + 0.2), "-i", norm]
    g = []
    crop = L.crop_of(who, *picture_size(who))
    recolour = ":in_color_matrix=bt601:out_color_matrix=bt709" if older_colours(who) else ""
    for i, c in enumerate(clips):
        # Picture and sound of a piece are cut to the same whole number of frames; a piece that is one frame
        # longer in the picture than in the sound would push everything after it back by that frame.
        frames = round((c["e"] - c["s"]) * FPS)
        d = frames / FPS
        g.append("[%d:v]crop=%d:%d:%d:%d,scale=%d:%d:flags=lanczos%s,format=yuv420p,setsar=1,fps=%d,trim=end_frame=%d,setpts=PTS-STARTPTS[v%d]" % (
            n0 + i, crop[2], crop[3], crop[0], crop[1], cw, ch, recolour, FPS, frames, i))
        g.append("[%d:a]atrim=end=%.6f,asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st=%.4f:d=0.012[a%d]" % (n0 + i, d, max(0, d - 0.012), i))
    k = len(clips)
    g.append("".join("[v%d][a%d]" % (i, i) for i in range(k)) + "concat=n=%d:v=1:a=1[cam0][voice]" % k)
    # A part that has to wait shows the speaker before the first word; where the recording has too little of
    # that, the first picture stands.
    g.append("[cam0]tpad=start_mode=clone:start_duration=%.4f[cam]" % max(0.0, dur - sum(c["e"] - c["s"] for c in clips)))
    # Played faster, the voice keeps its pitch: the sound is shortened in time, not played at a higher rate.
    tempo = ",atempo=%.6f,apad=whole_len=%d,atrim=end_sample=%d" % (quick, slot * 48000 // FPS, slot * 48000 // FPS) if slot else ""
    g.append("[voice]volume=%s,aresample=48000,apad=whole_len=%d,atrim=end_sample=%d%s[aout]" % ("0" if p["mute"] else "%.2fdB" % gain_db, samples, samples, tempo))
    pw, ph = (L.SW, L.SH) if guided else (C.W, C.H)
    if p["scene"]:
        cmd += ["-f", "concat", "-safe", "0", "-i", scene_list(os.path.join(CAPTURE, p["scene"]), tmp)]
        g.append("[%d:v]fps=%d,trim=start=%.4f:duration=%.4f,setpts=PTS-STARTPTS,scale=%d:%d:%s,format=yuv420p,setsar=1[pic]" % (n0 + k, FPS, p["offset"], dur + 0.5, pw, ph, RGB))
    else:
        # A slide that is shown as it is: one still picture for the length of the part.
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", "%.4f" % (dur + 0.5), "-i", G.png(p["slide"], pw, ph)]
        g.append("[%d:v]fps=%d,scale=%s,format=yuv420p,setsar=1[pic]" % (n0 + k, FPS, RGB))
    faster = "settb=expr=1/90000,setpts=PTS/%.6f,fps=%d,tpad=stop_mode=clone:stop_duration=0.2,trim=end_frame=%d" % (quick, FPS, slot or 0)
    if guided:
        g.append("[1:v]fps=%d,scale=%s,format=yuv420p[bar]" % (FPS, RGB))
        g.append("[0:v]scale=%s,format=yuv420p[base]" % RGB)
        g.append("[base][pic]overlay=0:0:eof_action=repeat[w0]")
        if slot:
            # Picture and webcam are put together as they are, then played faster; the strip comes on after
            # that, because its clock counts the seconds of the faster video.
            g.append("[w0][cam]overlay=%d:%d:eof_action=repeat,fps=%d,trim=end_frame=%d,%s[w1]" % (cx, cy, FPS, whole, faster))
            g.append("[w1][bar]overlay=0:%d:eof_action=repeat,trim=end_frame=%d,format=yuv420p[vout]" % (L.SH, slot))
        else:
            g.append("[w0][bar]overlay=0:%d:eof_action=repeat[w1]" % L.SH)
            g.append("[w1][cam]overlay=%d:%d:eof_action=repeat,fps=%d,trim=end_frame=%d,format=yuv420p[vout]" % (cx, cy, FPS, whole))
    else:
        last = "[pic][cam]overlay=%d:%d:eof_action=repeat" % (cx, cy)
        if p.get("tag"):
            L.name_tag(p["speaker"]).save(os.path.join(tmp, "tag.png"))
            cmd += ["-loop", "1", "-framerate", str(FPS), "-t", "%.4f" % (dur + 0.5), "-i", os.path.join(tmp, "tag.png")]
            g.append(last + "[w0]")
            g.append("[%d:v]scale=%s,format=yuva420p[tag]" % (n0 + k + 1, RGB))
            last = "[w0][tag]overlay=%d:H-h-%d:eof_action=repeat" % (cx + 6, C.H - cy - ch + 6)
        g.append(last + ",fps=%d,trim=end_frame=%d%s,format=yuv420p[vout]" % (FPS, whole, "," + faster if slot else ""))
    cmd += ["-filter_complex", ";".join(g), "-map", "[vout]", "-map", "[aout]"] + X264 + TAGS + ["-c:a", "pcm_s16le", "-ar", "48000", "-ac", "1", "-frames:v", str(slot or whole), out]
    subprocess.run(cmd, check=True)


def demo_log():
    """What the capture of the demonstration wrote down, or None when there is none yet."""
    log = os.path.join(CAPTURE, "demo", "log.json")
    return C.load(log) if os.path.exists(log) else None


def plan():
    """The parts of the video in order, with the wait before the result of the demonstration where one was needed."""
    f = os.path.join(SCENES, "timeline.json")
    if not os.path.exists(f):
        raise SystemExit("the picture of the %s style%s has not been planned yet (%s is not there): run scenes.py first"
                         % (STYLE, " of the cut %r" % C.CUT if C.CUT else "", f))
    tl = C.load(f)["parts"]
    names = {m["id"]: m["name"] for m in C.members()}
    corners = {p["id"]: p["webcam"] for p in C.config()["parts"] if p.get("webcam")}
    tag = STYLE == "plain" and C.config().get("plain", {}).get("webcam", {}).get("nameTag", False)
    cuts = {w: {s["id"]: s for s in C.cut_list(w)["segments"]} for w in sorted({e["who"] for e in tl})}
    # The picture was planned on one cut of the recordings. A cut list that changed since then would put other
    # sound under that picture, so nothing is built or measured until the picture is planned again.
    for e in tl:
        seg = cuts[e["who"]].get(e["id"])
        now = seg and [[c["s"], c["e"]] for c in seg["clips"]]
        if not seg:
            how = "it is not in the cut list any more"
        elif abs(round(seg["seconds"] * FPS) / FPS - e["seconds"]) > 1e-6:
            how = "%.2f s in the cut list, %.2f s in the plan of the picture" % (seg["seconds"], e["seconds"])
        elif e.get("cut", now) != now:
            how = "the same length from other places of the recording"
        else:
            continue
        raise SystemExit("the cut of part %s changed after the picture was planned (%s): run scenes.py again, capture what\n"
                         "it names, and build and measure the video at its own speed again (`compose.py all`, `verify.py`)" % (e["id"], how))
    demo = demo_log() or {"shift": 0}
    gate = demo.get("gate", {"t": 1e9, "delay": 0})
    out, t = [], 0.0
    for e in tl:
        who = e["who"]
        clips = cuts[who][e["id"]]["clips"]
        same = {"id": e["id"], "who": who, "speaker": names[who], "section": e["section"], "slide": e["slide"], "scene": e["scene"],
                **({"webcam": corners[e["id"]]} if e["id"] in corners and STYLE == "plain" else {}), **({"tag": True} if tag else {})}
        after = e["slide"] == 0 and e["offset"] >= gate["t"] - 0.01
        if after and gate["delay"] > 0 and not any(p["name"].endswith("-wait") for p in out):
            d = round(gate["delay"] * FPS) / FPS
            # The speaker of the next part, in the seconds before the first word.
            earlier = [c["e"] for s in cuts[who].values() for c in s["clips"] if c["e"] <= clips[0]["s"]]
            room = clips[0]["s"] - (max(earlier) + 0.3 if earlier else 0.0)
            take = round(max(0.2, min(d, room)) * FPS) / FPS
            out.append({**same, "name": e["id"] + "-wait", "start": t, "seconds": d, "mute": True,
                        "clips": [{"s": clips[0]["s"] - take, "e": clips[0]["s"]}], "offset": e["offset"]})
            t += d
        out.append({**same, "name": e["id"], "start": t, "seconds": e["seconds"], "mute": False,
                    "clips": clips, "offset": e["offset"] + (gate["delay"] if after else 0.0)})
        t += e["seconds"]
    return out, t, demo


def whole(parts):
    """The parts that are spoken, each with the silent wait before it counted in: a wait is played at the
    speed of the part it belongs to."""
    out, wait = [], 0.0
    for p in parts:
        if p["mute"]:
            wait += p["seconds"]
            continue
        out.append({**p, "seconds": p["seconds"] + wait, "start": p["start"] - wait})
        wait = 0.0
    return out


def plan_file(style, seconds):
    """Where the plan of a faster copy of `seconds` is kept."""
    return os.path.join(C.sdir(style), "fit-%d.json" % round(seconds))


def table(parts, factors):
    """Lines with the factor of every stretch of parts that share one."""
    lines, run = [], []
    for p in whole(parts) + [None]:
        if run and (p is None or abs(factors[p["id"]] - factors[run[0]["id"]]) > 5e-5):
            f = factors[run[0]["id"]]
            own = sum(q["seconds"] for q in run)
            names = run[0]["id"] if len(run) == 1 else "%s to %s" % (run[0]["id"], run[-1]["id"])
            lines.append("  %-14s %s  %7.1f s -> %7.1f s" % (names, "own speed   " if abs(f - 1) < 5e-5 else "%.4f times" % f, own, own / f))
            run = []
        if p is not None:
            run.append(p)
    return lines


def built_file(style, seconds):
    """Where it is written down which plan each faster copy of `seconds` was built from: one entry per file."""
    return os.path.join(C.sdir(style), "fit-%d-built.json" % round(seconds))


def name_of(video):
    """A video file as the records name it: its path from the folder of the video where it lies inside it."""
    video, root = os.path.realpath(video), os.path.realpath(C.PROJECT)
    return os.path.relpath(video, root) if video.startswith(root + os.sep) else video


def fit_plan(style, seconds, parts, total, built=None):
    """The plan of a faster copy of `seconds` and the factor of every part: the plan that length.py wrote, or,
    with `built` (a video file), the one that file was built from. Stops when there is none or when it was made
    for another cut of the video."""
    length = C.written(seconds)
    if built:
        f = built_file(style, seconds)
        records = C.load(f) if os.path.exists(f) else {}
        plan = records.get(name_of(built))
        if plan is None:
            raise SystemExit("there is no record of %s as a faster copy of %s in the %s style%s.\n`compose.py fit %s --told` builds a copy "
                             "and writes down the plan it was built from; a file made another way cannot be measured against a plan."
                             % (built, length, style, " (on record: %s)" % ", ".join(sorted(records)) if records else "", length))
        what = "%s was built from a plan" % built
    else:
        f = plan_file(style, seconds)
        if not os.path.exists(f):
            raise SystemExit("there is no plan for a copy of %s: make one with `length.py %s --plan even` (or another way that\n"
                             "`length.py %s` shows), and tell the user its factors before anything is built" % (length, length, length))
        plan = C.load(f)
        what = "the plan %s was made" % f
    now = {p["id"]: p["seconds"] for p in whole(parts)}
    if set(plan["parts"]) != set(now) or any(abs(plan["parts"][k]["seconds"] - now[k]) > 0.002 for k in now) or abs(plan["of"] - total) > 0.01:
        raise SystemExit("%s for another cut of the video (it has %.2f s in %d parts, the video now %.2f s in %d):\n"
                         "make the plan again with length.py and tell the user the new factors" % (what, plan["of"], len(plan["parts"]), total, len(now)))
    # One factor for everything is the length of the video over the wanted length, to the last digit.
    factors = {k: total / seconds if plan["method"] == "even" else v["factor"] for k, v in plan["parts"].items()}
    return plan, factors


def fitted(parts, seconds, factors):
    """Gives every part its place in a faster video of `seconds`: the same parts in the same order, each played
    faster by its factor. A part begins on the frame nearest to its faster second and ends where the next one
    begins, so the parts add up to the whole without a frame missing or left over. Returns the largest factor."""
    edges, base, run_start, run = [], 0.0, 0.0, None
    for p in parts:
        f = factors[p["id"]]
        if run is None or abs(f - run) > 1e-12:
            if run is not None:
                base += (p["start"] - run_start) / run
            run_start, run = p["start"], f
        edges.append(round((base + (p["start"] - run_start) / f) * FPS))
    edges.append(round(seconds * FPS))
    for p, a, b in zip(parts, edges, edges[1:]):
        if b <= a:
            raise SystemExit("part %s would have no frame left in the faster copy" % p["name"])
        p["fast"] = {"start": a / FPS, "frames": b - a}
    return max(factors[p["id"]] for p in parts)


def frames_of(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", video],
                         capture_output=True, text=True).stdout.strip()
    return int(out) if out.isdigit() else None


def place(p):
    """Second at which a part starts in the file, and its seconds there."""
    return (p["fast"]["start"], p["fast"]["frames"] / FPS) if "fast" in p else (p["start"], p["seconds"])


def look():
    """What of video.json a rendered part depends on, besides its own plan."""
    cfg = C.config()
    keep = {k: cfg.get(k) for k in ("title", "byline", "subtitle", "labels", "theme", "sections", "plain", "deck")}
    keep["members"] = [{k: m.get(k) for k in ("id", "name", "crop")} for m in cfg["members"]]
    return keep


def build(parts, total, lengths, final, adopt=False):
    os.makedirs(os.path.dirname(final), exist_ok=True)
    os.makedirs(BUILD, exist_ok=True)
    cuts = {w: C.cut_list(w) for w in sorted({p["who"] for p in parts})}
    whole = {}
    for w, c in cuts.items():
        measured = loudness(w, [k for seg in c["segments"] for k in seg["clips"]])
        whole[w] = TARGET_LUFS - measured
        print("voice of %-8s %.1f LUFS in the kept clips, gain %+.1f dB" % (w, measured, whole[w]))

    def level(p):
        own = TARGET_LUFS - loudness(p["who"], p["clips"])
        return min(whole[p["who"]] + TRIM_DB, max(whole[p["who"]] - TRIM_DB, own))

    with ThreadPoolExecutor(6) as pool:
        gain = dict(zip([p["name"] for p in parts], pool.map(level, parts)))
    for p in parts:
        if abs(gain[p["name"]] - whole[p["who"]]) >= 1.0:
            print("  %-8s is %+.1f dB from the rest of %s's recording" % (p["name"], whole[p["who"]] - gain[p["name"]], p["who"]))
    for p in parts:
        if p["scene"] and not os.path.exists(os.path.join(CAPTURE, p["scene"], "frames.json")):
            raise SystemExit("part %s: the scene %s has not been captured" % (p["name"], os.path.join(CAPTURE, p["scene"])))
    shared = look()

    def made_from(p):
        """Everything the file of a part depends on."""
        picture = os.path.join(CAPTURE, p["scene"], "frames.json") if p["scene"] else C.deck()
        files = [picture, C.work(p["who"], "norm.mkv"), __file__, L.__file__]
        return json.dumps([p, total, lengths, round(gain[p["name"]], 2), cam_box(p), shared, [os.path.getmtime(f) for f in files]], sort_keys=True)

    def one(p):
        out = os.path.join(BUILD, "%s.mkv" % p["name"])
        note = out[:-4] + ".json"
        if adopt and os.path.exists(out) and not os.path.exists(note):
            with open(note, "w") as fh:
                fh.write(made_from(p))
        if os.path.exists(out) and os.path.exists(note) and open(note).read() == made_from(p):
            print("  %-8s kept" % p["name"], flush=True)
            return out
        if os.path.exists(note):
            os.remove(note)
        start, seconds = place(p)
        render(p, gain[p["name"]], start, lengths, total, out, p["fast"]["frames"] if "fast" in p else None)
        with open(note, "w") as fh:
            fh.write(made_from(p))
        print("  %-8s %-8s %7.2f s  at %d:%05.2f" % (p["name"], p["who"], seconds, start // 60, start % 60), flush=True)
        return out

    # The parts do not depend on each other, so several are rendered at a time (VIDEO_JOBS, four unless set).
    with ThreadPoolExecutor(max(1, int(os.environ.get("VIDEO_JOBS") or 4))) as pool:
        files = list(pool.map(one, parts))
    lst = os.path.join(BUILD, "join.txt")
    with open(lst, "w") as fh:
        fh.write("".join("file '%s'\n" % f.replace("'", "'\\''") for f in files))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c:v", "copy",
                    "-af", "alimiter=limit=0.84:level=false,aresample=48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-movflags", "+faststart", final], check=True)
    print("written %s, %.1f s" % (final, sum(place(p)[1] for p in parts)))


def rehearsed(parts, demo):
    """Stops when the demonstration in the video would be a rehearsal instead of the real run."""
    if any(p["scene"] == "demo" for p in parts) and demo.get("dry", True):
        raise SystemExit("the demonstration has not been captured for real yet (%s is missing or a rehearsal)" % os.path.join(CAPTURE, "demo"))


def main():
    opts, rest = C.args({"--style": True, "--adopt": False, "--out": True, "--told": False}, __doc__)
    style = C.style(opts.get("--style"))
    keys = [k for k, _ in C.sections()]
    known = {p["id"] for p in C.parts()}
    if rest[:1] == ["fit"] and len(rest) >= 2:
        seconds, want = C.seconds_of(rest[1]), rest[2:]
        use(style, seconds)
        parts, total, demo = plan()
        rehearsed(parts, demo)
        # A faster copy is an extra beside the video at its own speed, never instead of it.
        own = C.output(style)
        if not os.path.exists(own) or frames_of(own) != round(total * FPS):
            raise SystemExit("the video at its own speed (%s) is %s: build and measure it first with `compose.py all` and\n"
                             "`verify.py`. A faster copy is only ever made beside it." % (own, "not built yet" if not os.path.exists(own) else "not the one of the present cut"))
        final = os.path.abspath(opts["--out"]) if "--out" in opts else C.output(style, seconds) if not want else None
        if final and os.path.realpath(final) == os.path.realpath(own):
            raise SystemExit("the faster copy cannot be written over the video at its own speed (%s): leave --out away,\n"
                             "or name another file" % own)
        about, factors = fit_plan(style, seconds, parts, total)
        top = fitted(parts, seconds, factors)
        print("faster    %s (%.2f s) played in %s (%.2f s): %s" % (C.clock(total), total, C.clock(seconds), seconds, about["about"]))
        for line in table(parts, factors):
            print(line)
        print("largest   %.4f times as fast (%.1f %% faster)" % (top, 100 * (top - 1)))
        if "--told" not in opts:
            raise SystemExit("\nnothing was built. Tell the user these factors first; then run this again with --told.")
        lengths = {k: sum(place(p)[1] for p in parts if p["section"] == k) for k in keys}
        total = sum(lengths.values())
    elif rest == ["all"] or (rest[:1] == ["parts"] and len(rest) >= 2):
        want = rest[1:]
        use(style)
        parts, total, demo = plan()
        if not want:
            rehearsed(parts, demo)
        lengths = {k: sum(p["seconds"] for p in parts if p["section"] == k) for k in keys}
        final = os.path.abspath(opts["--out"]) if "--out" in opts else C.output(style) if not want else None
    else:
        raise SystemExit(__doc__)
    if [w for w in want if w not in known]:
        raise SystemExit("not a part of the video: %s" % ", ".join(w for w in want if w not in known))
    if final is None:
        raise SystemExit("a sample of some parts needs --out <file>")
    build([p for p in parts if not want or p["id"] in want], total, lengths, final, adopt="--adopt" in opts)
    if rest[:1] == ["fit"] and not want:
        # What this file was built from, for verify.py and for anybody who asks later what was done to it. Each
        # file has its own entry, so a second copy for comparison (--out) does not take the record of the first.
        f = built_file(style, seconds)
        records = C.load(f) if os.path.exists(f) else {}
        records[name_of(final)] = {**about, "built": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        C.save(f, records)


if __name__ == "__main__":
    main()
