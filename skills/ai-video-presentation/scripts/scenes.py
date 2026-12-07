#!/usr/bin/env python3
"""Builds the picture plan of the video from the cuts of the speakers and the marks of the project (marks.py).

  python3 scenes.py [--style guided|plain] [--dry] [--sheets] [--reuse]

Writes into work/<style>/scenes/: timeline.json (every part with its place in the video and in its scene),
slides.json (guided style: one scene per slide part, with the pointer and the frames) and demo.json (the
demonstration of the running application as one scene, if the video has one).
--dry     the demonstration is planned as a rehearsal: steps marked `"live": true` only move the pointer, and
          from the first `gate` on the values of `demo.dryVars` stand in for those of `demo.vars`
--sheets  guided style: also draws work/guided/sheets/marks-<part>.png, the slide with every mark on it
--reuse   a named cut ($VIDEO_CUT): scenes whose plan is the same as in the first cut take over its captures,
          so only what the cut changed is captured again. Without it the scenes are only named.

A mark is tied to words: "when the speaker says `PrivacyGate`, frame the class PrivacyGate". The time of the
words comes from the transcript, is set on the start of the sound when the recogniser put it into the pause
before, and is moved into the time of the cut video.

The plain style draws nothing: its slides are shown as they are, without a scene, and in the demonstration a
mark becomes a move of the pointer to the same place.
"""
import importlib.util
import os
import pathlib
import re
import shutil
import urllib.parse

import numpy as np

import common as C
import cut as K
import slidegeo as G

FPS = C.FPS
WORD_LEAD = 0.30     # the pointer or the frame starts this long before the word, so it is there when the word is said
FIRST = 1.25         # nothing lands earlier in a slide scene: the pointer needs time to get there
HOLD = 5.0           # seconds a frame stays when the part gives no other length
PREROLL = 2.0        # the demonstration starts this long before its first part
REST = [1210, 640]   # where the pointer lies at the very beginning of a slide scene
STAGE = pathlib.Path(C.HERE, "stage.html").as_uri()


def marks():
    """The project's marks.py: SLIDES and DEMO. A project without marks has none."""
    file = os.path.join(C.PROJECT, "marks.py")
    own = os.path.join(C.PROJECT, "marks-%s.py" % C.CUT)
    if C.CUT and os.path.exists(own):
        file = own
    if not os.path.exists(file):
        return {}, {}
    spec = importlib.util.spec_from_file_location("project_marks", file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, "SLIDES", {}), getattr(mod, "DEMO", {})


def norm(w):
    return re.sub(r"[^\w]+", "", w.lower().replace("i̇", "i"))


class Voice:
    """One speaker's recording: the words with their times and the cuts."""

    def __init__(self, who):
        self.who = who
        self.words = C.load(C.work(who, "words.json"))["words"]
        self.edl = {s["id"]: s for s in C.load(C.work(who, "edl.json"))["segments"]}
        self.cuts = {s["id"]: s for s in C.cut_list(who)["segments"]}
        self.quiet = K.silences(np.load(C.work(who, "audio16k.npy")))[2]

    def source_time(self, seg, phrase, nth=None):
        """Second of the recording at which the words of `phrase` begin inside the part."""
        ws = [w for w in self.words if any(a - 0.6 <= w["s"] <= b + 0.2 for a, b in self.edl[seg]["keep"])]
        want = [norm(x) for x in phrase.split()]
        hits = [i for i in range(len(ws) - len(want) + 1) if all(norm(ws[i + k]["w"]) == want[k] for k in range(len(want)))]
        if not hits or (nth is not None and nth >= len(hits)):
            raise SystemExit("%s %s: the words %r are not said (found %d time(s))" % (self.who, seg, phrase, len(hits)))
        if len(hits) > 1 and nth is None:
            raise SystemExit("%s %s: the words %r are said %d times (at %s); give more words or `nth`" % (self.who, seg, phrase, len(hits), ", ".join("%.1f" % ws[i]["s"] for i in hits)))
        t = ws[hits[nth or 0]]["s"]
        for q in self.quiet:
            if q[0] - 0.02 <= t <= q[1]:
                return q[1]
        return t

    def local(self, seg, ts):
        """The same moment in the cut part."""
        clips = self.cuts[seg]["clips"]
        for c in clips:
            if c["s"] - 1e-6 <= ts <= c["e"] + 1e-6:
                return c["at"] + ts - c["s"]
        later = [c for c in clips if c["s"] > ts]
        if later and later[0]["s"] - ts < 1.2:
            return later[0]["at"]
        raise SystemExit("%s %s: second %.2f of the recording is not in the cut part" % (self.who, seg, ts))

    def at(self, seg, when, nth=None):
        if when == "@start":
            return 0.0
        if when == "@end":
            return self.seconds(seg)
        return self.local(seg, self.source_time(seg, when, nth))

    def seconds(self, seg):
        return round(self.cuts[seg]["seconds"] * FPS) / FPS


def target(slide, on, opt):
    """A mark's place on a slide: words of the slide, a rectangle, or several of them joined."""
    if isinstance(on, str):
        return G.find(slide, on, opt.get("tnth", 0))
    if isinstance(on, tuple) and len(on) == 2 and isinstance(on[0], str) and isinstance(on[1], int):
        return G.find(slide, on[0], on[1])     # (words, which occurrence on the slide)
    if isinstance(on, (list, tuple)) and len(on) == 4 and all(isinstance(v, (int, float)) for v in on):
        return list(on)
    return G.union(*[target(slide, o, opt) for o in on])


def struck(slide, rect, pad):
    """Words of the slide that the line of a frame would run through: partly inside it, partly outside."""
    x0, y0, x1, y1 = rect[0] - pad, rect[1] - pad, rect[0] + rect[2] + pad, rect[1] + rect[3] + pad
    out = []
    half = 2                            # half the width of the drawn line and a pixel of air, above and below;
                                        # beside a word the line may stand in the space before the next one
    for text, a, b, c, d in G.words(slide):
        trim = (d - b) * 0.13           # the box of a word is taller than its letters
        b, d = b + trim, d - trim
        inside = a >= x0 and c <= x1 and b >= y0 + half and d <= y1 - half
        apart = c <= x0 or a >= x1 or d <= y0 - half or b >= y1 + half
        if not inside and not apart:
            out.append(text)
    return out


def fit(slide, rect, opt):
    """The distance between a frame and what it frames: the usual 8 pixels, less where a neighbouring line is close."""
    if "pad" in opt:
        return opt["pad"], struck(slide, rect, opt["pad"])
    for pad in (8, 6, 5, 4, 3):
        hit = struck(slide, rect, pad)
        if not hit:
            break
    return pad, hit


def tip(rect, pad, where):
    """Where the pointer comes to rest at a frame (the same rule as tipAt in capture.mjs)."""
    x, y, w, h = rect[0] - pad, rect[1] - pad, rect[2] + 2 * pad, rect[3] + 2 * pad
    if where == "r":
        return [x + w + 5, y + h * 0.55]
    if where == "br":
        return [x + w - min(26, w * 0.2), y + h + 2]
    if where == "t":
        return [x + min(26, w * 0.2), y + 6]
    if where == "c":
        return [x + w / 2, y + h / 2]
    return [x + min(26, w * 0.2), y + h + 2]


def timeline(voices, style):
    out, t, demo_at = [], 0.0, PREROLL
    for s in C.parts():
        v = voices[s["who"]]
        sec = v.seconds(s["id"])
        # `cut` is the cut of the recording this plan was made on; compose.py does not build on another one.
        e = {"id": s["id"], "who": s["who"], "section": s["section"], "slide": s["slide"], "start": round(t, 4), "seconds": sec,
             "cut": [[c["s"], c["e"]] for c in v.cuts[s["id"]]["clips"]]}
        if s["slide"] == 0:
            e.update(scene="demo", offset=round(demo_at, 4))
            demo_at += sec
        else:
            # A slide of the plain style is a still picture; it needs no scene.
            e.update(scene=s["id"] if style == "guided" else None, offset=0.0)
        out.append(e)
        t += sec
    return out, t


def slide_scenes(voices, tl, slides):
    scenes, sheets, at_rest, through = [], {}, list(REST), []
    for e in tl:
        if e["slide"] == 0:
            at_rest = list(REST)
            continue
        v, seg = voices[e["who"]], e["id"]
        cues = []
        for when, on, *rest in slides.get(seg, []):
            opt = rest[0] if rest else {}
            rect = target(e["slide"], on, opt)
            said = v.at(seg, when, opt.get("nth"))
            t = max(FIRST, said - opt.get("lead", WORD_LEAD))
            do = opt.get("do", "mark")
            # A pointer move without a frame keeps the distance it is given, so that it can rest clear of the words.
            pad, hit = fit(e["slide"], rect, opt) if do == "mark" else (opt.get("pad", 0), [])
            if hit:
                through.append("%s %r: the frame runs through %s" % (seg, when, ", ".join(repr(w) for w in hit[:6])))
            cues.append({"t": round(t, 3), "do": do, "rect": rect, "say": when, "said": round(said, 2), "pad": pad,
                         **{k: opt[k] for k in ("hold", "tip", "still") if k in opt}})
        cues.sort(key=lambda c: c["t"])
        moving = [c for c in cues if not c.get("still")]     # a frame drawn without the pointer needs no travel
        for a, b in zip(moving, moving[1:]):
            if b["t"] - a["t"] < 0.9:
                raise SystemExit("%s: the marks at %r and %r are %.2f s apart; the pointer cannot make both" % (seg, a["say"], b["say"], b["t"] - a["t"]))
        for i, c in enumerate(cues):
            if c["do"] != "mark":
                continue
            # A frame stays for a while and leaves when the next one has arrived, unless the part says otherwise.
            following = [n["t"] for n in cues[i + 1:] if n["do"] == "mark"]
            natural = min(HOLD, following[0] - c["t"] + 0.25) if following else HOLD
            c["hold"] = round(min(c.get("hold", natural), e["seconds"] - c["t"] - 0.45), 2)
            if c["hold"] < 0.8:
                raise SystemExit("%s: the mark at %r comes %.1f s before the end of the part" % (seg, c["say"], e["seconds"] - c["t"]))
        picture = pathlib.Path(G.png(e["slide"])).as_uri()
        scenes.append({"name": seg, "slide": e["slide"], "preroll": 0.0, "end": round(e["seconds"] + 0.4, 3),
                       "pre": [{"do": "goto", "url": "%s?img=%s" % (STAGE, urllib.parse.quote(picture, safe=""))}, {"do": "place", "xy": [round(at_rest[0]), round(at_rest[1])]}],
                       "cues": cues})
        sheets[seg] = (e, cues)
        moved = [c for c in cues if not c.get("still")]
        if moved:
            last = moved[-1]
            at_rest = tip(last["rect"], last["pad"], last.get("tip", "bl"))
    return scenes, sheets, through


def filled(v, values):
    """A step with the values of the project filled in for {name}, at any depth."""
    if isinstance(v, str):
        for k, x in values.items():
            v = v.replace("{%s}" % k, str(x))
        return v
    if isinstance(v, dict):
        return {k: filled(x, values) for k, x in v.items()}
    if isinstance(v, list):
        return [filled(x, values) for x in v]
    return v


def demo_scene(voices, tl, steps, style, dry):
    """The demonstration as one scene: what the operator does and what is shown, on the words of the voices."""
    cfg = C.config().get("demo", {})
    values, gated, cues = dict(cfg.get("vars", {})), False, []
    corners = {p["id"]: p.get("webcam") for p in C.config()["parts"]}
    k = C.W / cfg.get("viewport", [1600, 900])[0]
    for e in tl:
        if e["slide"] != 0:
            continue
        v, seg = voices[e["who"]], e["id"]
        cam = None
        if style == "plain":
            # Where the webcam of this part lies, in the pixels of the page: a pointer that lands there is not seen.
            import layout as L
            cam = [round(n / k) for n in L.plain_cam(corners.get(seg))]
        # In a rehearsal nothing new is produced: from the result on, a prepared one stands in for it.
        gated = gated or any(step["do"] == "gate" for _, step, *_ in steps.get(seg, []))
        use = {**values, **cfg.get("dryVars", {})} if dry and gated else values
        for when, step, *rest in steps.get(seg, []):
            opt = rest[0] if rest else {}
            step = filled(step, use)
            # A step can belong to one style alone, as a scroll that brings a button out from under the webcam does.
            if step.pop("only", style) != style:
                continue
            if style == "plain":
                # Nothing is drawn: a frame becomes a move of the pointer to the same place.
                if step["do"] == "clear" or (step["do"] == "mark" and step.get("still")):
                    continue
                if step["do"] == "mark":
                    step = {"tip": "bl", "pad": 8, **step, "do": "point"}
                    step.pop("hold", None)
            if "file" in step:
                step["file"] = C.path(cfg.get("files", {}).get(step["file"], step["file"]))
                if not os.path.exists(step["file"]):
                    raise SystemExit("%s: the file of the step at %r is not there: %s" % (seg, when, step["file"]))
            lead = opt.get("lead", WORD_LEAD if step["do"] in ("mark", "point") else 0.0)
            local = v.at(seg, when, opt.get("nth")) - lead + opt.get("shift", 0.0)
            cues.append({"t": round(e["offset"] + local, 3), **step, "say": "%s: %s" % (seg, when), **({"cam": cam} if cam else {})})
    cues.sort(key=lambda c: c["t"])
    end = max(e["offset"] + e["seconds"] for e in tl if e["slide"] == 0)
    pre = [{"do": "goto", "url": cfg.get("start", "/")}]
    if cfg.get("pointer"):
        pre.append({"do": "place", "xy": cfg["pointer"]})
    return {"name": "demo", "preroll": PREROLL, "end": round(end + 0.6, 3), "pre": pre + filled(cfg.get("pre", []), values), "cues": cues}


def draw_sheets(sheets, out):
    from PIL import Image, ImageDraw
    import layout as L
    for seg, (e, cues) in sheets.items():
        if not cues:
            continue
        im = Image.open(G.png(e["slide"])).convert("RGB")
        page = Image.new("RGB", (1600, 900 + 26 * len(cues) + 16), (255, 255, 255))
        page.paste(im, (0, 0))
        d = ImageDraw.Draw(page, "RGBA")
        for i, c in enumerate(cues, 1):
            x, y, w, h = c["rect"]
            pad = c["pad"]
            box = (x - pad, y - pad, x + w + pad, y + h + pad)
            if c["do"] == "mark":
                d.rounded_rectangle(box, 10, outline=(233, 87, 16, 255), width=3, fill=(233, 87, 16, 20))
            if not c.get("still"):      # a frame without the pointer has no place where the pointer rests
                tx, ty = tip(c["rect"], pad, c.get("tip", "bl"))
                d.ellipse((tx - 6, ty - 6, tx + 6, ty + 6), fill=(20, 20, 43, 255))
            # The number stands left of the frame, where a slide has its margin; above it, it would cover the
            # line over the target.
            nx, ny = (box[0] - 25, box[1]) if box[0] >= 27 else (box[0], box[1] - 20)
            d.rectangle((nx, ny, nx + 22, ny + 18), fill=(233, 87, 16, 255))
            d.text((nx + 6, ny), str(i), font=L.font(1, 15), fill=(255, 255, 255, 255))
            d.text((16, 908 + 26 * (i - 1)), "%d   %5.1f s  for %.1f s   %s   \"%s\"" % (i, c["t"], c.get("hold", 0), c["do"], c["say"]), font=L.font(0, 17), fill=(20, 20, 43, 255))
        page.save(os.path.join(out, "marks-%s.png" % seg))


def reuse(style, out, take):
    """For a named cut: says which scenes have the same plan as in the first cut and which have to be captured
    for it. With `take` the captures of the same ones are brought over as links to the first cut's files: that
    needs no room, and a capture made for the cut later replaces the links without touching the first cut."""
    first = os.path.join(C.WORK, style)
    same, changed = [], []
    for name in ("slides.json", "demo.json"):
        a, b = os.path.join(first, "scenes", name), os.path.join(out, name)
        if not os.path.exists(b):
            continue
        new = C.load(b)
        old = C.load(a) if os.path.exists(a) else {"scenes": []}
        frame = lambda d: {k: v for k, v in d.items() if k != "scenes"}
        before = {s["name"]: s for s in old["scenes"]} if frame(old) == frame(new) else {}
        for s in new["scenes"]:
            (same if before.get(s["name"]) == s else changed).append(s["name"])
    target = C.sdir(style, "capture")
    taken, own, waiting = [], [], []
    for n in same:
        src, dst = os.path.join(first, "capture", n), os.path.join(target, n)
        if os.path.exists(os.path.join(dst, "frames.json")):
            own.append(n)
        elif not os.path.exists(os.path.join(src, "frames.json")):
            changed.append(n)
        elif take:
            if os.path.lexists(dst):
                shutil.rmtree(dst)

            def link(a, b):
                try:
                    os.link(a, b)
                except OSError:
                    shutil.copy2(a, b)
            shutil.copytree(src, dst, copy_function=link)
            taken.append(n)
        else:
            waiting.append(n)
    if taken:
        print("cut %s: the same as in the first cut, captures taken over (no new capture): %s" % (C.CUT, " ".join(taken)))
    if own:
        print("cut %s: the same as in the first cut and already captured here: %s" % (C.CUT, " ".join(own)))
    if waiting:
        print("cut %s: the same as in the first cut, so its captures can be used again (run this with --reuse): %s" % (C.CUT, " ".join(waiting)))
    print("cut %s: to capture for this cut: %s" % (C.CUT, " ".join(changed) if changed else "nothing"))


def main():
    opts, rest = C.args({"--style": True, "--dry": False, "--sheets": False, "--reuse": False}, __doc__)
    if rest:
        raise SystemExit(__doc__)
    if "--reuse" in opts and not C.CUT:
        raise SystemExit("--reuse is for a named cut (VIDEO_CUT=<name>): it takes over captures of the first cut")
    style, dry = C.style(opts.get("--style")), "--dry" in opts
    cfg = C.config()
    slides, steps = marks()
    known = {p["id"] for p in C.parts()}
    for seg in C.left_out():
        slides.pop(seg, None), steps.pop(seg, None)
    for seg in list(slides) + list(steps):
        if seg not in known:
            raise SystemExit("marks.py has marks for %s, which is not a part in video.json" % seg)
    voices = {m["id"]: Voice(m["id"]) for m in C.members() if any(p["who"] == m["id"] for p in C.parts())}
    tl, total = timeline(voices, style)
    out = C.sdir(style, "scenes")
    C.save(os.path.join(out, "timeline.json"), {"style": style, "seconds": round(total, 4), "parts": tl})
    scenes, sheets, through = slide_scenes(voices, tl, slides) if style == "guided" else ([], {}, [])
    C.save(os.path.join(out, "slides.json"), {"style": style, "viewport": [G.SW, G.SH], "scale": 1, "scenes": scenes})
    marked = sum(1 for s in scenes for c in s["cues"])
    bare = [s["name"] for s in scenes if not s["cues"]]
    print("%s video %d:%04.1f, %d parts" % (style, total // 60, total % 60, len(tl)))
    if style == "guided":
        print("%d slide parts with %d marks, %d without marks: %s" % (len(scenes), marked, len(bare), " ".join(bare)))
    if any(e["slide"] == 0 for e in tl):
        demo = cfg.get("demo")
        if not demo or not demo.get("base"):
            raise SystemExit("video.json: the video has parts of a demonstration, so `demo` with `base` (the address of the running application) is needed")
        view = demo.get("viewport", [G.SW, G.SH])
        if view[0] * 9 != view[1] * 16:
            raise SystemExit("video.json: demo.viewport is 16:9, like the frame of the video (now %s)" % view)
        scene = demo_scene(voices, tl, steps, style, dry)
        C.save(os.path.join(out, "demo.json"), {
            "style": style, "viewport": view, "scale": 1 if style == "guided" else C.W / view[0], "dry": dry, "base": demo["base"],
            "pointer": cfg.get("plain", {}).get("pointer", 1.6),
            "storage": demo.get("storage", []), "watch": demo.get("watch", {}), "progress": demo.get("progress"), "scenes": [scene]})
        print("demonstration %.1f s, %d steps%s" % (scene["end"], len(scene["cues"]), " (rehearsal)" if dry else ""))
        for c in scene["cues"]:
            print("   %6.2f  %-6s %s" % (c["t"], c["do"], c["say"]))
    elif os.path.exists(os.path.join(out, "demo.json")):
        os.remove(os.path.join(out, "demo.json"))
    if "--sheets" in opts and style == "guided":
        draw_sheets(sheets, C.sdir(style, "sheets"))
    for line in through:
        print("CHECK " + line)
    if C.CUT:
        reuse(style, out, "--reuse" in opts)


if __name__ == "__main__":
    main()
