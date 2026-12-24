"""Turns the motion in a video into text, numbers, curves and pictures, always tied to frame and time of the video."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import pickle
import re
import runpy
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import camera, curves, events, library, query, sheets, words
from .clip import CACHE, Clip, ClipError, load, probe, read, replace_file, sound

MEASURE = 640  # width at which camera and events are measured
MOST = 30.0  # seconds measured in one go


def _numbers(count: int, what: str):
    def parse(text: str) -> tuple[float, ...]:
        try:
            v = tuple(float(p) for p in text.replace(" ", "").split(","))
        except ValueError:
            v = ()
        if len(v) != count or (count == 4 and "width" in what and min(v[2:]) <= 0):
            raise argparse.ArgumentTypeError(f"expected {what} in pixels of the clip")
        return v

    return parse


def _frame_list(text: str) -> list[int]:
    try:
        return [int(n) for n in text.replace(" ", "").split(",") if n]
    except ValueError:
        raise argparse.ArgumentTypeError("expected frame numbers such as 83,84,91") from None


_box = _numbers(4, "x,y,width,height")
_line = _numbers(4, "x1,y1,x2,y2")


def _least(least: int):
    def parse(text: str) -> int:
        if not text.isdigit() or int(text) < least:
            raise argparse.ArgumentTypeError(f"expected a whole number, {least} or more")
        return int(text)

    return parse


def _name(text: str) -> str:
    """A name becomes part of file names."""
    return re.sub(r"[^\w.-]+", "-", text).strip("-.") or "result"


def _tag(*parts) -> str:
    """What was asked for, so that another question does not write over this answer."""
    text = ["x".join(f"{v:g}" for v in p) if isinstance(p, tuple) else str(p) for p in parts if p is not None]
    return "-".join(re.sub(r"[^\w.-]+", "", t) for t in text)


def _span(a, clip) -> tuple[float, float]:
    start = a.start or 0.0
    end = min(a.end if a.end is not None else clip.duration + 1, clip.duration + 1)
    if start >= clip.duration or end <= start:
        raise ClipError(f"the clip is {clip.duration:.2f} s long; --from {start:g} --to {end:g} holds nothing")
    return start, end


def _short(a, clip, most: float) -> tuple[float, float]:
    start, end = _span(a, clip)
    if min(end, clip.duration) - start > most:
        raise ClipError(f"at most {most:.0f} s at a time: use --from and --to")
    return start, end


def _measured(clip: Clip, start: float, end: float, box=None) -> events.Scan:
    """Measures a span once: later commands on the same span, or a part of it, take it from the cache."""
    fr = read(clip, start, end, MEASURE, box)
    code = "".join(str((Path(__file__).parent / n).stat().st_mtime_ns) for n in ("clip.py", "camera.py", "events.py"))
    state = clip.path.stat()
    key = hashlib.sha1(f"{clip.path}|{state.st_size}|{state.st_mtime_ns}|{code}|{box}".encode()).hexdigest()[:16]
    folder = CACHE
    first, last = fr.first, fr.first + len(fr)
    for file in folder.glob(f"{key}-*.pkl"):
        a, b = map(int, file.stem.split("-")[1:])
        if a <= first and last <= b:
            s = pickle.loads(file.read_bytes())
            s.frames = replace(fr, first=a, images=fr.images[:0])
            return events.part(s, fr)
    s = events.scan(fr)
    folder.mkdir(parents=True, exist_ok=True)
    for old in sorted(folder.glob("*.pkl"), key=lambda f: f.stat().st_mtime)[:-200]:
        old.unlink(missing_ok=True)
    replace_file(folder / f"{key}-{first}-{last}.pkl", pickle.dumps(replace(s, frames=None)))
    return s


def _head(clip) -> str:
    return (
        f"{clip.path.name}: {clip.width}x{clip.height}, {clip.fps:.4g} fps, {clip.duration:.2f} s, frames 0-{len(clip) - 1}"
        + ("" if clip.sound else ", no sound")
        + (
            "\nUNEVEN frame times: the seconds beside a frame number are right, frame number / fps is not; lengths in ms are about right"
            if clip.uneven
            else ""
        )
        + (f"\nDAMAGED: the last {clip.lost:.2f} s of the file cannot be read" if clip.lost else "")
    )


def _phases(fits: list[curves.Fit], last: float = float("inf")) -> list[str]:
    return [
        f"  {max(0, o.start):.0f}-{min(o.end, last):.0f} {o.kind}: {o.text}"
        + (f" (not over at the end of the span; would end at frame {o.end:.0f})" if o.end > last + 1 else "")
        for o in fits
    ]


def _finish(rec: library.Record, title: str, lines: list[str], data: dict, pictures: list[str]) -> None:
    lines = [*lines, *(f"LOOK {p}" for p in pictures)]
    rec.keep(title, lines, data)
    print("\n".join(lines))


def cmd_scan(a, rec) -> None:
    clip = rec.clip
    start, end = _span(a, clip)
    print(_head(clip))
    print(f"results are kept in {rec.folder}\n")
    if rec.source.startswith("http"):
        _page(rec)
    talk = words.start(clip) if a.speech else None
    if min(end, clip.duration) - start > MOST:
        return _shots(a, rec, start, end, talk)
    s = _measured(clip, start, end, a.box)
    f0, n = s.frames.first, len(s.frames)
    dx, dy = a.box[:2] if a.box else (0, 0)
    out = [f"frames {f0}-{f0 + n - 1} (count from 0)", f"CADENCE {s.held}"]
    out.append("EVENTS" + ("" if s.events else " none found: no cuts, hit stops, big flashes or shake"))
    happened = []
    for e in s.events:
        box = [round(e.box[0] + dx), round(e.box[1] + dy), *e.box[2:]] if e.box else None
        where = f" at x,y,w,h {','.join(map(str, box))}" if box else ""
        until = "" if e.end == e.start else f"-{f0 + e.end}"
        out.append(f"  {f0 + e.start}{until} ({clip.time(f0 + e.start):.2f} s) {e.kind}: {e.text}{where}")
        happened.append(dict(kind=e.kind, start=f0 + e.start, end=f0 + e.end, box=box, text=e.text, **e.values))
    path = events.tracks(s)
    if s.firm:
        if path:
            out.append("CAMERA (how the picture moves)")
        elif not s.layers:
            out.append("CAMERA stands still")
        for x, y in s.shots():
            if x in s.layers:
                out.append(
                    f"CAMERA unknown in frames {f0 + x}-{f0 + y - 1}: no single path fits, the parts of the picture move at their own speed (scrolling layers, clouds, or a camera that turns or travels through a 3D scene)."
                    f" Moved by the end, in px right,down: {s.layers[x]}. Use `slice` along a layer, or `track` on something fixed to the ground"
                )
        for name, fits in path:
            out += [f" {name}", *_phases(fits, f0 + n - 1)]
    elif np.median(s.changed) < 0.15:
        out.append(
            "CAMERA not measured: no firm background to hold on to, and most of the picture hardly changes, so it probably stands still"
        )
    else:
        out.append(
            "CAMERA cannot be measured (the background itself moves or is covered); use `track` on something that is fixed to the ground"
        )
    heard = []
    if clip.sound:
        for o in events.sounds(sound(clip, start, min(end, clip.duration)), 22050):
            tone = "dull" if o["hz"] < 700 else "bright" if o["hz"] > 2500 else "mid"
            length = round(o["ms"]) if o["ms"] is not None else None
            heard.append(dict(frame=clip.frame(start + o["t"]), db=round(o["db"]), ms=length, tone=tone))
        text = " | ".join(
            f"{o['frame']} ({o['db']} dB, {'length unknown' if o['ms'] is None else str(o['ms']) + ' ms'}, {o['tone']})"
            for o in heard
        )
        out.append(f"SOUND attacks at frame: {text or 'none'}")
    told, said = words.finish(talk, clip, start, end, rec.path("speech.md").parent, rec.key) if a.speech else ([], {})
    out += told
    pictures = []
    if at := sheets.moments(s.frames, s.events, a.frames):
        wide = a.box[2] >= a.box[3] if a.box else clip.width >= clip.height
        ims = sheets.pick(clip, [f0 + i for i in at], 480 if wide else 270, a.box)
        sheet = sheets.grid(ims, [str(f0 + i) for i in at], 3 if wide else 5)
        pictures.append(sheets.save(rec.path(f"overview-{f0}-{f0 + n - 1}.png"), sheet))
    shift, zoom, roll = camera.describe(s.poses, *s.frames.images[0].shape[1::-1], s.frames.scale)
    moved = {"camera x [px]": shift[:, 0], "camera y [px]": shift[:, 1], "camera zoom": zoom, "camera roll [deg]": roll}
    names = {name.split(" [")[0] for name, _ in path}
    keep = {k: v.round(4).tolist() for k, v in moved.items() if any(k.split()[1] in m.split() for m in names)}
    data = dict(
        first=f0, box=a.box, cadence=s.held, events=happened, sounds=heard,
        **said, camera={name: [o.plain() for o in fits] for name, fits in path}, camera_per_frame=keep, changed=s.changed.round(5).tolist(),
    )  # fmt: skip
    _finish(
        rec,
        f"scan {f0}-{f0 + n - 1}" + (f" of {','.join(f'{v:g}' for v in a.box)}" if a.box else ""),
        out,
        data,
        pictures,
    )


def _page(rec) -> None:
    about = words.page(rec.source, rec.path("page.json"))
    if about:
        lines = [
            f"PAGE {about.get('title') or ''} - {about.get('uploader') or ''} {about.get('upload_date') or ''}".strip()
        ]
        lines += [f"  {v}" for v in (about.get("description") or "").splitlines() if v.strip()][:40]
        rec.keep("page", lines, about)
        print("\n".join(lines) + "\n")


def _shots(a, rec, start, end, talk) -> None:
    """A long clip: only where the shots begin, to choose a span from."""
    clip, end = rec.clip, min(end, rec.clip.duration)
    rows = []
    shot, wide = start, a.box is None or a.box[2] >= a.box[3]
    for t in np.arange(start, end, 20.0):
        # a second more on both sides, because a cut is judged by what comes before and after it
        first, last = clip.range(max(start, t - 1), min(end, t + 21))
        fr = load(clip, first, last, 256, a.box)
        ch = np.r_[0, [(camera.change(x, y) > 10).mean() for x, y in itertools.pairwise(fr.images)]]
        for c in sorted(events.find_cuts(fr.images, ch)):
            if t <= fr.times[c] < t + 20 and fr.times[c] > shot:
                rows.append((shot, float(fr.times[c])))
                shot = float(fr.times[c])
    rows.append((shot, end))
    out = [f"longer than {MOST:.0f} s: these are its shots. Scan one of them, or a part of it, with --from and --to."]
    out += [f"  {x:.2f}-{y:.2f} s ({y - x:.1f} s)" for x, y in rows]
    pick = np.linspace(0, len(rows) - 1, min(len(rows), 20)).round().astype(int)
    if len(rows) < 6:  # few long shots: show moments instead
        numbers = [clip.frame(t) for t in np.linspace(start, end, 18)[1:-1]]
    else:
        numbers = [clip.frame((rows[i][0] + rows[i][1]) / 2) for i in pick]
    sheet = sheets.grid(
        sheets.pick(clip, numbers, 360 if wide else 200, a.box),
        [f"{clip.time(n):.1f} s" for n in numbers],
        4 if wide else 7,
    )
    told, said = words.finish(talk, clip, start, end, rec.path("speech.md").parent, rec.key) if a.speech else ([], {})
    out += told
    part = _tag(a.box)
    _finish(
        rec,
        "shots" + (f" of {part}" if part else ""),
        out,
        dict(shots=rows, **said),
        [sheets.save(rec.path(f"shots{'-' * bool(part)}{part}.png"), sheet)],
    )


def cmd_frames(a, rec) -> None:
    clip = rec.clip
    numbers = a.at or list(range(*clip.range(*_span(a, clip)), a.every))
    last = len(clip) - 1
    if not numbers or min(numbers) < 0 or max(numbers) > last:
        raise ClipError(f"the clip has the frames 0-{last}")
    if len(numbers) > 64:
        raise ClipError(
            f"{len(numbers)} frames, and one call shows 64: to see every one, go on in spans of "
            f"{int(6400 / clip.fps) / 100:.2f} s with --from and --to; --every N skips frames"
        )
    view = a.box or (0, 0, clip.width, clip.height)
    ims = sheets.view(clip, numbers, view, a.width, a.grid)
    if a.other:
        theirs, size = sheets.beside(a.other, clip, numbers, a.begins, view, a.width, a.grid)
        if abs(size[0] / size[1] / (clip.width / clip.height) - 1) > 0.02:
            print(f"SHAPE {clip.width}x{clip.height} against {size[0]}x{size[1]}: the same box shows other places")
        ims = [sheets.pair(x, y, name) for x, (y, name) in zip(ims, theirs, strict=True)]
    extra = (
        f"with-{_name(a.other.stem)}-{hashlib.sha1(f'{a.other.resolve()}|{a.begins}'.encode()).hexdigest()[:4]}"
        if a.other
        else ""
    )
    extra = "-".join(filter(None, (extra, a.grid and f"grid{a.grid}")))
    if a.single:
        paths = []
        for n, im in zip(numbers, ims, strict=True):
            paths.append(
                str(rec.path("-".join(filter(None, (f"frame-{n:05d}", _tag(a.box, a.width), extra))) + ".png"))
            )
            sheets.write(Path(paths[-1]), im)
        print("\n".join(paths))
        return
    if len(numbers) <= 8:
        which = "-".join(map(str, numbers))
    elif numbers == list(range(numbers[0], numbers[-1] + 1, numbers[1] - numbers[0] or 1)):
        which = f"{numbers[0]}-to-{numbers[-1]}" + (f"-every{a.every}" if a.every > 1 else "")
    else:
        which = f"{numbers[0]}-to-{numbers[-1]}-{hashlib.sha1(str(numbers).encode()).hexdigest()[:6]}"
    tag = "-".join(filter(None, (which, _tag(a.box, a.width and f"w{a.width}"), extra)))
    parts = sheets.pages(ims, [str(n) for n in numbers])
    for k, part in enumerate(parts, 1):
        name = f"frames-{tag}{f'-{k}of{len(parts)}' if len(parts) > 1 else ''}.png"
        print(sheets.save(rec.path(name), part))
    if len(parts) > 3:
        print(
            "many pictures at full size: open all of them if you need every detail; --box shows only one part, --width 480 is enough for timing alone"
        )


def cmd_track(a, rec) -> None:
    from . import track

    clip = rec.clip
    start, end = _short(a, clip, 12)
    a.name = a.name or f"object-{a.at}-{_tag(a.box)}"
    fr = read(clip, start, end, 1024)
    at = a.at - fr.first
    if not 0 <= at < len(fr):
        raise ClipError(f"frame {a.at} is outside the span (frames {fr.first}-{fr.first + len(fr) - 1})")
    t = track.follow(fr, at, a.box)
    seen = np.flatnonzero(t.seen)
    if len(seen) < 5:
        raise ClipError("the object was lost at once: look at the frame with `frames` and give a tighter box")
    out = [f"{a.name}: seen in {len(seen)} of {len(fr)} frames ({fr.first + seen[0]}-{fr.first + seen[-1]})"]
    if gaps := [(x, y) for x, y in itertools.pairwise(seen) if y - x > 1]:
        out.append("  gone in frames " + ", ".join(f"{fr.first + x + 1}-{fr.first + y - 1}" for x, y in gaps[:8]))
    text, data = track.describe(t, fr, _measured(clip, start, end))
    out += text
    pictures = []
    if count := min(a.poses, len(seen)):
        poses, period = track.key_poses(t.masks, t.table, count), 0
        if a.show:
            poses = [i - fr.first for i in a.show]
            if lost := [i + fr.first for i in poses if not (0 <= i < len(fr) and t.seen[i])]:
                raise ClipError(f"{a.name} is not seen in frame {', '.join(map(str, lost))}")
        elif data["cycles"]:  # for a run or a walk: one cycle in even steps
            period = data["cycles"][0]["frames"]
            start = data["cycles"][0]["start"] - fr.first
            even = [round(start + k * period / count) for k in range(count)]
            poses = [i for i in even if i < len(fr) and t.seen[i]] or poses
        crops = track.crops(clip, t.table, poses)
        ims = [sheets.pick(clip, [fr.first + i], int(min(c[2], 360)), c)[0] for i, c in zip(poses, crops, strict=True)]
        sheet = sheets.grid(ims, [str(fr.first + i) for i in poses])
        pictures.append("key poses " + sheets.save(rec.path(f"{a.name}-poses.png"), sheet))
        if (part := min(360 / c[2] for c in crops)) < 1:
            out.append(
                f"the key poses are drawn at {part:.0%} of their size; in full: `--cutouts`, or `frames --at {','.join(str(fr.first + i) for i in poses)} --box ...`"
            )
        data["key_poses"] = [fr.first + i for i in poses]
        if a.joints:
            from . import joints

            found = joints.find(fr, t.table, t.seen)
            out += joints.describe(found, fr.first, poses, period)
            if joints.trust(found) >= joints.HUMAN:
                names, rows = joints.table(found, fr.first)
                np.savetxt(rec.path(f"{a.name}-joints.csv"), rows, "%.5g", ",", header=names, comments="")
                out.append(f"joints and angles in every frame: {rec.path(f'{a.name}-joints.csv')}")
                marked = [joints.draw(im, found[i], c) for i, c, im in zip(poses, crops, ims, strict=True)]
                sheet = sheets.grid(marked, [str(fr.first + i) for i in poses])
                out.append(f"key poses without the lines: {pictures.pop().split(' (')[0].removeprefix('key poses ')}")
                pictures.append(
                    "joints on the key poses (left side green, right side orange) "
                    + sheets.save(rec.path(f"{a.name}-joints.png"), sheet)
                )
        if a.cutouts:
            folder = rec.path(f"{a.name}-cutouts")
            folder.mkdir(exist_ok=True)
            for i, c in zip(poses, crops, strict=True):
                full = sheets.pick(clip, [fr.first + i], int(c[2]), c)[0]
                sheets.write(folder / f"{fr.first + i:05d}.png", track.cutout(full, t.masks[i], c, fr.scale))
            out.append(f"cutouts at full resolution on transparent ground: {folder}")
    rows = np.column_stack([np.arange(len(fr)) + fr.first, t.table])
    file = rec.path(f"{a.name}.csv")
    np.savetxt(file, rows, "%.6g", ",", header=",".join(("frame", *track.COLUMNS)), comments="")
    out.append(f"every frame: {file}")
    _finish(rec, f"track {a.name}", out, data | dict(table=str(file)), pictures)


def cmd_measure(a, rec) -> None:
    clip = rec.clip
    start, end = _short(a, clip, MOST)
    fr = read(clip, start, end, a.width, a.box)
    a.name = a.name or _tag("region", f"{fr.first}-{fr.first + len(fr) - 1}", a.box, a.colour)
    # whatever fills the region is replaced at a cut: no curve runs across it
    cuts = events.find_cuts(
        fr.images, np.r_[0, [(camera.change(x, y) > 10).mean() for x, y in itertools.pairwise(fr.images)]]
    )
    shots = list(itertools.pairwise([0, *sorted(cuts), len(fr)]))
    names, table = query.region(fr, a.box[:2] if a.box else (0, 0), a.colour, a.near)
    f = np.arange(len(fr)) + fr.first
    out = [
        f"{a.name}: frames {f[0]}-{f[-1]}"
        + (f", region {','.join(f'{v:g}' for v in a.box)}" if a.box else ", whole picture")
    ]
    if cuts:
        out.append(f" the shot changes at frame {', '.join(str(fr.first + c) for c in sorted(cuts))}")
    data = {}
    floors = dict(
        brightness=1.0, brightest=1.5, changed=1.0, share=0.3, x=1.5, y=1.5, width=2.0, height=2.0, pieces=1.0
    )
    drawn = query.drawings(table[:, names.index("changed")]) if "changed" in names else []
    if drawn:
        data["new_drawings"] = [fr.first + i for i in drawn]
        out.append(
            f" new drawing on the frames {', '.join(map(str, data['new_drawings']))}; next to no change between them"
        )
    for i, name in enumerate(names):
        y = table[:, i]
        if drawn and name == "changed":
            continue
        if name not in floors or np.isnan(y).sum() > len(y) - 6:
            continue
        unit = {"changed": " [% of the region]", "share": f" of {a.colour} [% of the region]"}.get(name, "")
        if np.nanmax(y) - np.nanmin(y) <= 2.5 * floors[name]:
            out.append(f" {name}{unit} steady at {np.nanmedian(y):.4g}")
            continue
        fits = [
            o
            for p, q in shots
            if (~np.isnan(y[p:q])).sum() >= 5
            for o in query.fit(f[p:q], y[p:q], clip.fps, floors[name])
        ]
        out += [f" {name}{unit}", *_phases(fits)]
        data[name] = [o.plain() for o in fits]
    out.append(f" mean colour, straight between frames: {query.key_colours(table, fr.first)}")
    file = rec.path(f"{a.name}.csv")
    np.savetxt(file, np.column_stack([f, table]), "%.6g", ",", header=",".join(("frame", *names)), comments="")
    out.append(f"every frame: {file}")
    _finish(rec, f"measure {a.name}", out, data | dict(table=str(file), box=a.box), [])


def cmd_slice(a, rec) -> None:
    clip = rec.clip
    first, last = clip.range(*_short(a, clip, MOST))
    a.name = a.name or _tag("slice", f"{first}-{last - 1}", a.line)
    long = float(np.hypot(a.line[2] - a.line[0], a.line[3] - a.line[1]))
    raw = query.line(clip, first, last, a.line)
    im, note = query.rule(raw, first, raw.shape[1], long)
    out = [
        f"line {','.join(f'{v:g}' for v in a.line)} over frames {first}-{first + raw.shape[1] - 1}: {note}. What stands still is a level streak."
    ]
    _finish(rec, f"slice {a.name}", out, dict(line=a.line), [sheets.save(rec.path(f"{a.name}.png"), im)])


def cmd_plate(a, rec) -> None:
    from . import plate

    start, end = _short(a, rec.clip, MOST)
    s = _measured(rec.clip, start, end)
    a.name = a.name or _tag("plate", f"{s.frames.first}-{s.frames.first + len(s.frames) - 1}")
    im, corner, used, moved = plate.build(rec.clip, s)
    out = [
        f"the middle value of {used} frames"
        + (", camera motion taken out" if moved else " as they are, because the camera is not known")
        + f"; {im.shape[1]}x{im.shape[0]} px, frame {s.frames.first} begins at {corner[0]},{corner[1]}, never seen parts are transparent",
        "what stands in one place for more than half of the time is still in it; a camera that travels through a 3D scene smears near things",
        f"main colours: {plate.palette(im)}",
    ]
    file = rec.path(f"{a.name}.png")
    sheets.write(file, im)
    _finish(
        rec,
        f"plate {a.name}",
        out,
        dict(file=str(file), corner=corner),
        [f"{file} (~{sheets.tokens(*im.shape[1::-1])} tokens)"],
    )


def cmd_graph(a, rec) -> None:
    from . import graph

    scans = {k: r["data"] for k, r in rec.results.items() if k.startswith("scan ") and "changed" in r["data"]}
    if not scans:
        raise ClipError("nothing to draw yet: run `scan` first")
    s = max(scans.values(), key=lambda d: len(d["changed"]))
    tracks = {}
    for k, r in rec.results.items():
        if k.startswith("track ") and Path(r["data"].get("table", "")).is_file():
            tracks[k.removeprefix("track ")] = query.table(Path(r["data"]["table"]))
    file = rec.path("graph.png")
    graph.draw(
        file,
        rec.clip.fps,
        dict(
            first=s["first"], changed=s["changed"], camera=s["camera_per_frame"], events=s["events"], sounds=s["sounds"]
        ),
        tracks,
    )
    print(f"LOOK {file} (for drawing programs: {file.with_suffix('.svg')})")


def cmd_compare(a, rec) -> None:
    from . import compare

    x, y = rec.clip, probe(a.rebuild)
    start, end = _short(a, x, MOST)
    begin = start if a.offset is None else a.offset
    view = a.box or (0, 0, x.width, x.height)
    notes = compare.shape(view, y)
    if x.uneven or y.uneven or abs(x.fps / y.fps - 1) > 0.01:
        pair, more = compare.by_time(
            read(x, start, end, MEASURE, a.box), read(y, begin, begin + end - start, MEASURE), start, begin
        )
        notes += more
        scans = [events.scan(v) for v in pair]
    else:
        scans = [_measured(x, start, end, a.box), _measured(y, begin, begin + end - start)]
    lines, sheet = compare.report(*scans, view)
    lines = notes + lines
    said = dict(moments="worst moments", places="worst places", strongest="strongest moments at full size")
    # two rebuilds are often both called rebuild.mp4
    which = hashlib.sha1(f"{y.path}|{a.start}|{a.end}|{a.box}|{a.offset}".encode()).hexdigest()[:4]
    base = f"compare-{_name(y.path.stem)}-{which}"
    names = {k: f"{base}.png" if k == "moments" else f"{base}-{k}.png" for k in sheet}
    pictures = [f"{said[k]} {sheets.save(rec.path(names[k]), im)}" for k, im in sheet.items()]
    _finish(rec, f"compare {y.path.name} ({which})", lines, {}, pictures)


def cmd_python(a) -> None:
    sys.argv = [str(a.file), *a.args]
    sys.path.insert(0, str(a.file.resolve().parent))
    runpy.run_path(str(a.file), run_name="__main__")


def cmd_setup(a) -> None:
    from . import joints, track

    track.load(track.SIDES[0])
    joints.load()
    print("models for tracking and joints: ready")


def main() -> None:
    p = argparse.ArgumentParser(prog="vidlens-motion", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True, metavar="command")

    def add(name, run, text, spans=True):
        c = sub.add_parser(name, help=text, description=text)
        c.set_defaults(on_clip=run)
        c.add_argument("clip", help="video file, web address, or a result folder of this command")
        if spans:
            c.add_argument("--from", dest="start", type=float, metavar="S", help="start in seconds")
            c.add_argument("--to", dest="end", type=float, metavar="S", help="end in seconds")
        c.add_argument(
            "-o", "--out", type=Path, help="folder for the results (default: one folder per clip in the library)"
        )
        return c

    c = add(
        "scan",
        cmd_scan,
        "first look: cadence, cuts, hit stops, flashes, shake, camera path, sound attacks, one overview sheet",
    )
    c.add_argument(
        "--box", type=_box, help="measure only x,y,width,height: one half of a side-by-side clip, the scene without HUD"
    )
    c.add_argument("--frames", type=_least(0), default=12, help="frames on the overview sheet, 0 for none")
    c.add_argument("--no-speech", dest="speech", action="store_false", help="do not write down what is said")
    c = add("frames", cmd_frames, "numbered frames or crops at full resolution, on as many sheets as that takes")
    c.add_argument("--at", type=_frame_list, help="frame numbers, e.g. 83,84,85,91")
    c.add_argument("--every", type=_least(1), default=1, help="with --from/--to: every n-th frame")
    c.add_argument("--box", type=_box, help="crop x,y,width,height")
    c.add_argument(
        "--width", type=_least(16), help="width of one picture on the sheet; more than the box has enlarges it"
    )
    c.add_argument(
        "--with",
        dest="other",
        type=Path,
        help="the same moments of a rebuild beside them: a video, or its single rendered frames as out_%%03d.jpg",
    )
    c.add_argument("--begins", type=_least(0), default=0, help="frame of the clip with which the rebuild begins")
    c.add_argument("--grid", type=_least(5), help="lines with their coordinates every so many pixels of the clip")
    c.add_argument("--single", action="store_true", help="one lossless file per frame instead of a sheet")
    c = add(
        "track",
        cmd_track,
        "follow one object: path, size, turn as phases (easing, spring, gravity), cycle, flashes, key poses",
    )
    c.add_argument("--at", type=int, required=True, help="frame number on which the box is given")
    c.add_argument("--box", type=_box, required=True, help="x,y,width,height around the object on that frame")
    c.add_argument("--name", type=_name, help="name for the results; the same name again replaces them")
    c.add_argument("--poses", type=_least(0), default=12, help="key poses on the sheet, 0 for none")
    c.add_argument(
        "--show", type=_frame_list, help="these frames on the sheet instead of chosen key poses, e.g. 10,20,30"
    )
    c.add_argument(
        "--cutouts", action="store_true", help="also save each key pose alone on transparent ground, full resolution"
    )
    c.add_argument(
        "--joints", action="store_true", help="for a human-like character: arms and legs per frame, with joint angles"
    )
    c = add(
        "measure",
        cmd_measure,
        "any region over time: light, colour, amount of change; with --colour also place, size, count of that colour",
    )
    c.add_argument("--box", type=_box, help="region x,y,width,height (default: whole picture)")
    c.add_argument("--colour", help="follow this colour, e.g. #ffcc00: a glow, a bar, sparks")
    c.add_argument("--near", type=float, default=22, help="how far a pixel may be from it (dE)")
    c.add_argument("--width", type=_least(16), default=640, help="width at which the region is measured")
    c.add_argument("--name", type=_name, help="name for the results; the same name again replaces them")
    c = add(
        "slice", cmd_slice, "one line of the picture over time as an image: speeds are slopes, repeats are distances"
    )
    c.add_argument("--line", type=_line, required=True, help="x1,y1,x2,y2")
    c.add_argument("--name", type=_name, help="name for the results; the same name again replaces them")
    c = add(
        "plate",
        cmd_plate,
        "the background alone: everything that moves removed, camera taken out, wider than one frame if the camera pans; main colours",
    )
    c.add_argument("--name", type=_name, help="name for the results; the same name again replaces them")
    add("graph", cmd_graph, "everything measured so far on one time axis, as PNG and SVG", spans=False)
    c = add(
        "compare",
        cmd_compare,
        "another video, e.g. a rebuild, against this one: timing, events, camera, colour, light, and the strongest moments, worst moments and worst places side by side",
    )
    c.add_argument("rebuild", help="the other video file")
    c.add_argument("--box", type=_box, help="the part x,y,width,height of this clip that the other one shows")
    c.add_argument(
        "--offset", type=float, metavar="S", help="where the same moment starts in the other one (default: like --from)"
    )
    c = sub.add_parser(
        "python",
        help="run your own script with probe, read, sound, explain from `vidlens_motion`, numpy, cv2, scipy, torch",
    )
    c.set_defaults(run=cmd_python)
    c.add_argument("file", type=Path)
    c.add_argument("args", nargs=argparse.REMAINDER)
    sub.add_parser("setup", help="download the models").set_defaults(run=cmd_setup)
    a = p.parse_args()
    try:
        if "on_clip" in a:
            a.on_clip(a, library.Record(a.clip, a.out))
        else:
            a.run(a)
    except (ClipError, FileNotFoundError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
