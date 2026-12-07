#!/usr/bin/env python3
"""Turns the edit decisions of a speaker (work/<who>/edl.json) into exact cuts.

  python3 cut.py <who> [-v]

An edge given in the edit decisions is a word time from the transcript, good to about a fifth of a
second. Here every edge is moved into the pause next to it, so no word is clipped, and put on the
frame grid, so sound and picture of a clip have the same length. Writes work/<who>/cuts.json.
"""
import os
import shutil
import sys

import numpy as np

import common as C

FPS = C.FPS
HOP = 0.005        # seconds between two level readings
PAUSE = 0.12       # a quiet stretch at least this long is a pause; shorter ones are stops inside words
LEAD, TRAIL = 0.12, 0.22   # room kept before the first and after the last word of a clip


def level(audio):
    win, hop = int(0.02 * C.RATE), int(HOP * C.RATE)
    n = (len(audio) - win) // hop
    idx = np.arange(n)[:, None] * hop + np.arange(win)[None, :]
    return 20 * np.log10(np.sqrt(np.mean(audio[idx] ** 2, axis=1)) + 1e-9)


def pauses(db, floor):
    """Quiet stretches [start, end] in seconds."""
    quiet = db < floor
    out, i, n = [], 0, len(db)
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if (j - i) * HOP >= PAUSE:
                out.append((i * HOP + 0.01, j * HOP + 0.01))
            i = j
        else:
            i += 1
    return out


def silences(audio):
    """Level curve, pause line and pauses of a recording.

    A pause is what lies clearly under the speech. In a noisy recording that is a little above the noise; in one
    with digital silence between the words the noise says nothing, so the speech level sets the line.
    """
    db = level(audio)
    floor = max(float(np.percentile(db, 5)) + 9.0, float(np.percentile(db, 90)) - 28.0)
    return db, floor, pauses(db, floor)


def edge(t, side, db, quiet):
    """The cut for a clip that starts (side 's') or ends (side 'e') at the word time t.

    The recogniser often places the first word after a pause too early, inside the pause (up to 0.9 s was
    seen). So a time that falls in a pause means "the speech next to this pause"; only a time that falls
    in sound is searched for a pause close by.
    """
    inside = [q for q in quiet if q[0] - 0.02 <= t <= q[1] + 0.02]
    if side == "s":
        near = inside or [q for q in quiet if t - 0.45 <= q[1] <= t + 0.30]
        if near:
            q = min(near, key=lambda q: abs(q[1] - t))
            return max(q[1] - min(LEAD, 0.6 * (q[1] - q[0])), q[0] + 0.01), "pause %.2f s, speech from %.2f" % (q[1] - q[0], q[1])
    else:
        near = inside or [q for q in quiet if t - 0.30 <= q[0] <= t + 0.50]
        if near:
            q = min(near, key=lambda q: abs(q[0] - t))
            return min(q[0] + min(TRAIL, 0.6 * (q[1] - q[0])), q[1] - 0.01), "pause %.2f s, speech until %.2f" % (q[1] - q[0], q[0])
    # No pause between the two words: cut where the sound is weakest.
    lo, hi = int((t - 0.10) / HOP), int((t + 0.10) / HOP)
    k = lo + int(np.argmin(db[lo:hi]))
    return k * HOP + 0.01, "no pause, weakest point %.0f dB" % db[k]


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    who = sys.argv[1].lower()
    C.member(who)
    mine = C.work(who, "edl.json")
    if not os.path.exists(mine):
        first = os.path.join(os.path.dirname(mine), "edl.json")
        if not C.CUT or not os.path.exists(first):
            raise SystemExit("%s is not there: write it from the transcript (references/cutting.md)" % first)
        # A named cut starts from the cut list of the first cut.
        shutil.copyfile(first, mine)
        print("%s: %s was not there and was made as a copy of edl.json. Whole parts are left out in video.json\n"
              "   (cuts.%s.without); a sentence is taken out in this file, and then this is run again." % (who, os.path.basename(mine), C.CUT))
    edl = C.load(C.work(who, "edl.json"))
    # Parts the cut leaves out as a whole may still stand in its list; they are passed over.
    edl["segments"] = [s for s in edl["segments"] if s["id"] not in C.left_out()]
    audio = np.load(C.work(who, "audio16k.npy"))
    words = C.load(C.work(who, "words.json"))["words"]
    db, floor, quiet = silences(audio)
    tight = edl.get("tighten")
    plan = {p["id"]: p for p in C.parts()}
    for seg in edl["segments"]:
        if seg["id"] not in plan or plan[seg["id"]]["who"] != who:
            raise SystemExit("%s: part %s of the edit decisions is not a part of %s in video.json" % (who, seg["id"], who))
    missing = [p["id"] for p in C.parts() if p["who"] == who and p["id"] not in {s["id"] for s in edl["segments"]}]
    if missing:
        raise SystemExit("%s: the edit decisions have nothing for %s" % (who, ", ".join(missing)))
    grid = lambda t: round(t * FPS) / FPS
    out = {"who": edl.get("who", who), "fps": FPS, "floorDb": round(floor, 1), "segments": []}
    for seg in edl["segments"]:
        clips, notes, local, saved = [], [], 0.0, 0.0
        for a, b in seg["keep"]:
            s, how_s = edge(a, "s", db, quiet)
            e, how_e = edge(b, "e", db, quiet)
            notes.append("%.2f->%.3f (%s), %.2f->%.3f (%s)" % (a, s, how_s, b, e, how_e))
            # Long pauses inside the kept speech are shortened: the words stay, the dead air goes.
            parts, at = [], s
            for q in quiet if tight else []:
                if q[0] > at + 0.25 and q[1] < e - 0.25 and q[1] - q[0] > tight["longerThan"]:
                    parts.append((at, q[0] + tight["to"] * 0.45))
                    at = q[1] - tight["to"] * 0.55
            parts.append((at, e))
            for ps, pe in parts:
                ps, pe = grid(ps), grid(pe)
                clips.append({"s": ps, "e": pe, "at": round(local, 4)})
                local += pe - ps
            saved += (e - s) - sum(grid(pe) - grid(ps) for ps, pe in parts)
        if seg.get("tail"):
            clips[-1]["e"] = grid(clips[-1]["e"] + seg["tail"])
            local = sum(c["e"] - c["s"] for c in clips)
        said = [w for w in words if any(c["s"] <= w["s"] and w["e"] <= c["e"] + 0.05 for c in clips)]
        first, last = seg["keep"][0][0], seg["keep"][-1][1]
        asis = [w for w in words if first - 0.05 <= w["s"] <= last]
        entry = {"id": seg["id"], "clips": clips, "seconds": round(local, 3), "pausesShortenedBy": round(saved, 2), "planned": plan[seg["id"]]["planned"],
                 "words": len(said), "plannedWords": len(C.spoken(plan[seg["id"]]["say"]).split()), "edges": notes}
        out["segments"].append(entry)
    # What the recording would cost in time unedited: the kept speech with its pauses, plus what was taken out.
    spoken_as_is = {}
    for e in out["segments"]:
        gone = [d for d in edl.get("dropped", []) if d["id"] == e["id"]]
        spoken_as_is[e["id"]] = {"seconds": round(e["seconds"] + e["pausesShortenedBy"] + sum(d["to"] - d["from"] + 0.3 for d in gone), 2)}
    out["asSpoken"] = spoken_as_is
    C.save(C.work(who, "cuts.json"), out)
    tp = ts = te = 0
    print("%s: pause line %.1f dB, %d pauses" % (who, floor, len(quiet)))
    for e in out["segments"]:
        a = spoken_as_is[e["id"]]
        print("  %-6s planned %5s s  spoken %6.1f s  edited %6.1f s  (%d clips, pauses -%.1f s)" % (
            e["id"], "-" if e["planned"] is None else "%d" % e["planned"], a["seconds"], e["seconds"], len(e["clips"]), e["pausesShortenedBy"]))
        tp += e["planned"] or 0; ts += a["seconds"]; te += e["seconds"]
    print("  sum    planned %5d s  spoken %6.1f s  edited %6.1f s" % (tp, ts, te))
    if "-v" in sys.argv:
        for e in out["segments"]:
            for n in e["edges"]:
                print("    %-4s %s" % (e["id"], n))


if __name__ == "__main__":
    main()
