#!/usr/bin/env python3
"""How a video can be brought to a wanted length, and the plan of a faster copy.

  python3 length.py <length> [--style s]                        the analysis: every way to get there, with numbers
  python3 length.py <length> --plan even                        one factor for every part
  python3 length.py <length> --plan level [--max 1.4]           slow speakers more, fast ones less: one pace for all
  python3 length.py <length> --plan only <what> [<what> ...]    only these are played faster
  python3 length.py <length> --plan keep <what> [<what> ...]    these stay at their own speed, the rest is faster

<length> is seconds (900) or minutes and seconds (15:00). <what> is a part, a section, a speaker, `demo` or
`slides`. The analysis writes nothing. A plan is written to work/<style>/fit-<seconds>.json and printed; nothing
is built by this script. The user is told the factors of the plan, then `compose.py fit <length> --told` builds
the faster copy beside the video at its own speed, which stays as it is.
"""
import datetime
import os
import re

import common as C
import compose as K

FPS = C.FPS
VOWELS = "aeiouyäöüıâîûáéíóúàèìòùãõåæø"
# No plan plays a part faster than this: above it nothing that is said can be followed.
LIMIT = 3.0
# Above this speech still can be followed, but it sounds hurried.
HURRIED = 1.4


clock, whole = C.clock, K.whole


def syllables(word):
    """A count that is good enough to compare paces: groups of vowels, and two for every digit."""
    w = word.lower()
    return len(re.findall("[%s]+" % VOWELS, w)) + 2 * len(re.findall(r"\d", w)) or 1


def facts(parts):
    """Per part what is said in it: words, syllables and the seconds of speech."""
    words = {w: C.load(C.work(w, "words.json"))["words"] for w in sorted({p["who"] for p in parts})}
    out = {}
    for p in parts:
        if p["mute"]:
            continue
        said = [x for c in p["clips"] for x in words[p["who"]] if c["s"] - 0.05 <= (x["s"] + x["e"]) / 2 <= c["e"] + 0.05]
        out[p["id"]] = {"words": len(said), "syllables": sum(syllables(x["w"]) for x in said),
                        "speech": sum(c["e"] - c["s"] for c in p["clips"]), "text": " ".join(x["w"] for x in said)}
    return out


def pace(parts, said):
    """Syllables a second per speaker, over everything the speaker says in the video."""
    out = {}
    for w in sorted({p["who"] for p in parts}):
        ids = [p["id"] for p in parts if p["who"] == w and not p["mute"]]
        out[w] = sum(said[i]["syllables"] for i in ids) / max(1e-9, sum(said[i]["speech"] for i in ids))
    return out


def chosen(parts, what):
    """The parts a list of names stands for."""
    sections = {k for k, _ in C.sections()}
    speakers = {m["id"] for m in C.members()}
    ids = {p["id"] for p in parts}
    out = set()
    for name in what:
        hit = {p["id"] for p in parts if name == p["id"] or (name in sections and p["section"] == name) or (name in speakers and p["who"] == name)
               or (name == "demo" and p["slide"] == 0) or (name == "slides" and p["slide"] != 0)}
        if not hit:
            raise SystemExit("%r is not a part, a section, a speaker, `demo` or `slides` of this video (parts: %s)" % (name, ", ".join(sorted(ids))))
        out |= hit
    return out


def even(parts, total, target):
    return {p["id"]: total / target for p in parts}


def partly(parts, total, target, fast):
    """Only the parts in `fast` are played faster. None when even an endless factor would not do."""
    inside = sum(p["seconds"] for p in parts if p["id"] in fast)
    room = target - (total - inside)
    if room <= 0.02 * inside:
        return None
    return {p["id"]: inside / room if p["id"] in fast else 1.0 for p in parts}


def level(parts, total, target, rate, cap):
    """Every speaker is brought towards one pace: who speaks slower is played faster by more. Nobody is slowed
    down and nobody is played faster than `cap`. Returns the factors and the common pace, or None."""
    def length(pace_all):
        return sum(p["seconds"] / min(cap, max(1.0, pace_all / rate[p["who"]])) for p in parts)
    lo, hi = min(rate.values()), max(rate.values()) * cap * 1.01
    if length(hi) > target + 1e-6:
        return None, None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if length(mid) > target else (lo, mid)
    return {p["id"]: min(cap, max(1.0, hi / rate[p["who"]])) for p in parts}, hi


def pauses(parts):
    """The pauses that are still inside the kept speech, from the word times: (seconds now, raw seconds)."""
    out = []
    for w in sorted({p["who"] for p in parts}):
        edl = C.load(C.work(w, "edl.json"))
        t = edl.get("tighten") or {"longerThan": 1e9, "to": 0}
        words = C.load(C.work(w, "words.json"))["words"]
        ids = {p["id"] for p in parts}
        for seg in edl["segments"]:
            if seg["id"] not in ids:        # a part the cut leaves out as a whole
                continue
            for a, b in seg["keep"]:
                inside = [x for x in words if a - 0.05 <= (x["s"] + x["e"]) / 2 <= b + 0.05]
                for x, y in zip(inside, inside[1:]):
                    gap = y["s"] - x["e"]
                    if gap > 0.2:
                        out.append((t["to"] if gap > t["longerThan"] else gap, gap))
    return out


def tighter(found, longer, to):
    return sum(now - min(now, to if raw > longer else raw) for now, raw in found)


def quiet_demo(style, parts):
    """Stretches of the demonstration in which no step lands: (seconds, part, second of the video)."""
    f = os.path.join(C.sdir(style, "scenes"), "demo.json")
    if not os.path.exists(f):
        return []
    planned = [e for e in C.load(os.path.join(C.sdir(style, "scenes"), "timeline.json"))["parts"] if e["slide"] == 0]
    begins = {p["id"]: p["start"] for p in parts if not p["mute"]}
    out = []
    for scene in C.load(f)["scenes"]:
        inside = [e for e in planned if e["scene"] == scene["name"] and e["id"] in begins]
        if not inside:
            continue
        first, last = inside[0]["offset"], inside[-1]["offset"] + inside[-1]["seconds"]
        edges = [first] + sorted(c["t"] for c in scene["cues"] if first < c["t"] < last) + [last]
        for a, b in zip(edges, edges[1:]):
            if b - a >= 8:
                e = next((q for q in inside if q["offset"] <= a < q["offset"] + q["seconds"]), inside[-1])
                out.append((b - a, e["id"], begins[e["id"]] + a - e["offset"]))
    return sorted(out, reverse=True)


def analysis(style, parts, total, target):
    said = facts(parts)
    rate = pace(parts, said)
    names = {m["id"]: m["name"] for m in C.members()}
    over = total - target
    live = whole(parts)
    print("length    %s now (%.2f s, %d parts), wanted %s (%.2f s): %.2f s too long, %.1f %% of the video" % (
        clock(total), total, len(live), clock(target), target, over, 100 * over / total))
    print("          the video at its own speed stays; every way below makes a second file beside it")
    f = total / target
    print("\n1  one factor for everything")
    print("   every part %.4f times as fast (%.1f %% faster; a minute takes %.1f s)" % (f, 100 * (f - 1), 60 / f))
    print("   pace of speech, syllables a second, now -> then:")
    for w in sorted(rate):
        ids = [p["id"] for p in live if p["who"] == w]
        wpm = 60 * sum(said[i]["words"] for i in ids) / sum(said[i]["speech"] for i in ids)
        print("     %-22s %.2f -> %.2f   (%d -> %d words a minute, %s in the video)" % (names[w], rate[w], rate[w] * f, round(wpm), round(wpm * f), clock(sum(said[i]["speech"] for i in ids))))
    if f > HURRIED:
        print("   above about %.1f speech sounds hurried: let the user hear a part first (`compose.py fit ... <part> --out <file>`)" % HURRIED)
    print("   cost: a second render of every part; no new capture, no new run of anything")

    if len(rate) > 1:
        print("\n2  one pace for all speakers (who speaks slower is played faster by more; nobody above 1.5)")
        fs, common = level(live, total, target, rate, 1.5)
        if fs:
            per = {w: next(fs[p["id"]] for p in live if p["who"] == w) for w in rate}
            print("   common pace %.2f syllables a second: %s" % (common, ", ".join("%s %.4f" % (names[w], per[w]) for w in sorted(per))))
            print("   largest factor %.4f, smallest %.4f (against %.4f for everybody in way 1)" % (max(per.values()), min(per.values()), f))
        else:
            print("   not enough: with nobody above 1.5 the video stays longer than wanted")
        print("   cost: as way 1")

    print("\n%d  only some parts faster, the rest at its own speed" % (3 if len(rate) > 1 else 2))
    kinds = [("the slide parts", {p["id"] for p in live if p["slide"]}), ("the demonstration", {p["id"] for p in live if not p["slide"]})]
    kinds += [("section %s" % k, {p["id"] for p in live if p["section"] == k}) for k, _ in C.sections() if k]
    for label, ids in kinds:
        if not ids or len(ids) == len(live):
            continue
        fs = partly(live, total, target, ids)
        inside = sum(p["seconds"] for p in live if p["id"] in ids)
        top = max(fs.values()) if fs else None
        verdict = ("%.4f times as fast%s" % (top, " (hurried)" if top > HURRIED else "") if top and top <= LIMIT
                   else "would have to be %.1f times as fast: not a real way" % top if top else "not enough alone, even left out completely")
        print("   only %-20s %7.1f s: %s" % (label, inside, verdict))
    print("   any choice of parts, sections or speakers can be asked for: --plan only <what>, --plan keep <what>")
    if len(live) >= 4:
        print("   (for example the first and the last part at their own speed: keep %s %s)" % (live[0]["id"], live[-1]["id"]))
    print("   cost: as way 1")

    n = 4 if len(rate) > 1 else 3
    found = pauses(live)
    now = sum(x for x, _ in found)
    print("\n%d  shorter pauses (an estimate from the word times; the cut list decides)" % n)
    print("   pauses of more than 0.2 s inside the kept speech: %d, %.1f s in all (%.1f %% of the video)" % (len(found), now, 100 * now / total))
    for longer, to in ((0.45, 0.30), (0.35, 0.25)):
        gain = tighter(found, longer, to)
        left = total - gain
        print("   pauses over %.2f s shortened to %.2f s: about %.1f s gained, %s left -> one factor of %.4f instead of %.4f" % (
            longer, to, gain, clock(left), max(1.0, left / target), f))
    print("   cost: a new cut (`tighten` in edl.json, cut.py) and a new plan of the picture. Every part changes its")
    print("   length, so every scene with marks or steps is captured again, and a speaker who talks in the")
    print("   demonstration makes it a new run. Built as its own cut beside the first: VIDEO_CUT=<name>.")

    print("\n%d  less content (candidates by the numbers; what can go is a reading of the transcripts and the user's call)" % (n + 1))
    planned = {p["id"]: p["planned"] for p in C.parts()}
    late = sorted(((p["seconds"] - planned[p["id"]], p) for p in live if planned.get(p["id"])), key=lambda x: -x[0])
    if late:
        more = [x for x in late if x[0] > 1]
        print("   parts over their planned time: %d of %d, %.1f s together; back at plan the video would be %s" % (
            len(more), len(late), sum(x[0] for x in more), clock(total - sum(x[0] for x in more))))
        for d, p in more[:8]:
            scripted = len(C.spoken(next(q["say"] for q in C.parts() if q["id"] == p["id"]) or "").split())
            extra = ", %d words said for %d written" % (said[p["id"]]["words"], scripted) if scripted else ""
            print("     %-6s %-10s %6.1f s for %5.1f planned (+%.1f)%s" % (p["id"], p["who"], p["seconds"], planned[p["id"]], d, extra))
    else:
        print("   video.json gives no planned times (`seconds` of a part), so no part can be compared with its plan")
    print("   the longest parts: " + ", ".join("%s %.1f s" % (p["id"], p["seconds"]) for p in sorted(live, key=lambda p: -p["seconds"])[:6]))
    slides = {}
    for p in live:
        if p["slide"]:
            slides[p["slide"]] = slides.get(p["slide"], 0) + p["seconds"]
    if slides:
        print("   the slides shown longest: " + ", ".join("slide %d %.1f s" % (k, v) for k, v in sorted(slides.items(), key=lambda x: -x[1])[:6]))
    for w in sorted(rate):
        edl = C.load(C.work(w, "edl.json"))
        for s in edl.get("keptOnRequest", []):
            if isinstance(s, dict) and "from" in s:
                print("   kept on request, %s %s, %.1f s: %s" % (w, s.get("id", ""), s["to"] - s["from"], str(s.get("text", ""))[:90]))
    demo = [p for p in live if not p["slide"]]
    if demo:
        d = sum(p["seconds"] for p in demo)
        print("   the demonstration: %.1f s in %d part%s (%.1f %% of the video)" % (d, len(demo), "" if len(demo) == 1 else "s", 100 * d / total))
        for gap, part, at in quiet_demo(style, parts)[:5]:
            print("     %5.1f s without a step on the screen, in %s from %s" % (gap, part, clock(at)))
    print("   cost: a new cut and a new plan of the picture, built beside the first: VIDEO_CUT=<name>. Scenes the cut")
    print("   does not change keep their captures (scenes.py --reuse). Leaving out a sentence or a whole part outside")
    print("   the demonstration costs no run of it: in the plain style nothing is captured again, in the guided style")
    print("   only the slide parts that changed. Anything inside the demonstration's parts is a new run (say its cost).")

    print("\n%d  together" % (n + 2))
    gain = tighter(found, 0.45, 0.30)
    print("   shorter pauses, then one factor: %.4f" % max(1.0, (total - gain) / target))
    if late and more:
        back = sum(x[0] for x in more)
        print("   parts back at their planned time, then one factor: %.4f" % max(1.0, (total - back) / target))
        print("   both, then one factor: %.4f" % max(1.0, (total - back - gain) / target))
    print("\nnothing was changed and nothing was built. Tell the user these ways with their numbers and your own")
    print("reading of what could be left out; build only what they choose, and say the factor before any faster copy.")


def main():
    opts, rest = C.args({"--style": True, "--plan": True, "--max": True}, __doc__)
    if not rest:
        raise SystemExit(__doc__)
    style = C.style(opts.get("--style"))
    target = C.seconds_of(rest[0])
    K.use(style)
    parts, total, _ = K.plan()
    live = whole(parts)
    if target >= total - 1 / FPS:
        raise SystemExit("the video is %s long (%.2f s) and fits into %s as it is: nothing to do" % (clock(total), total, clock(target)))
    if "--plan" not in opts:
        if len(rest) > 1:
            raise SystemExit(__doc__)
        return analysis(style, parts, total, target)

    method, what = opts["--plan"], rest[1:]
    cap = float(opts.get("--max", 1.5))
    out = K.plan_file(style, target)

    def refuse(why):
        """No plan is written. Says what stands on record, because `compose.py fit` would build from that."""
        old = C.load(out) if os.path.exists(out) else None
        raise SystemExit("%s\nno plan was written. %s" % (why, "The plan on record for %s is still the earlier one: %s (largest factor %.4f)."
                                                          % (clock(target), old["about"], old["largest"]) if old else "There is no plan for %s." % clock(target)))

    if method == "even" and not what:
        factors, words = even(live, total, target), "one factor for every part"
    elif method == "level" and not what:
        rate = pace(live, facts(parts))
        if len(rate) < 2:
            refuse("the video has one speaker, so one pace for all is the same as one factor: use --plan even")
        factors, common = level(live, total, target, rate, cap)
        if not factors:
            refuse("one pace for all is not enough with nobody above %.2f: the video would stay longer than %s. Give a larger --max, or take another way." % (cap, clock(target)))
        words = "one pace for all speakers (%.2f syllables a second), nobody above %.2f" % (common, cap)
    elif method in ("only", "keep") and what:
        ids = chosen(live, what)
        fast = ids if method == "only" else {p["id"] for p in live} - ids
        factors = partly(live, total, target, fast)
        if not factors:
            refuse("not enough: the parts that stay at their own speed are %.1f s and the wanted length is %.1f s.\n"
                   "Let more parts be played faster, or take another way (`length.py %s` shows them)." % (
                       sum(p["seconds"] for p in live if p["id"] not in fast), target, C.written(target)))
        words = "%s %s" % ("only these are faster:" if method == "only" else "these stay at their own speed:", " ".join(what))
    else:
        raise SystemExit(__doc__)

    top = max(factors.values())
    if top > LIMIT:
        refuse("this way would play some parts %.1f times as fast, and above %.0f nothing that is said can be followed:\n"
               "let more parts carry the difference, or take another way (`length.py %s` shows them)" % (top, LIMIT, C.written(target)))
    plan = {"seconds": target, "style": style, "method": method, "what": what, "about": words, "of": round(total, 4),
            "largest": top, "made": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "parts": {p["id"]: {"seconds": round(p["seconds"], 4), "factor": factors[p["id"]]} for p in live}}
    C.save(out, plan)
    print("plan      %s (%.2f s) played in %s (%.2f s): %s" % (clock(total), total, clock(target), target, words))
    for line in K.table(parts, factors):
        print(line)
    print("largest   %.4f times as fast (%.1f %% faster)" % (top, 100 * (top - 1)))
    if top > HURRIED:
        print("note      above about %.1f speech sounds hurried: let the user hear one of the fastest parts before the\n"
              "          whole copy is built (`compose.py fit %s <part> --told --out <file>`)" % (HURRIED, rest[0]))
    print("written   %s" % out)
    print("\nnothing was built. Tell the user these factors now. The video at its own speed stays as it is; the")
    print("faster copy is made beside it with: compose.py fit %s%s --told" % (rest[0], " --style " + style if "--style" in opts else ""))


if __name__ == "__main__":
    main()
