#!/usr/bin/env python3
"""Recognises one stretch of a recording again and puts its words into words.json and transcript.txt.

  $VIDEO_TOOLS/venv/bin/python respan.py <who> <from> <to> [<from> <to> ...]

For stretches where the first pass returned no words although there is speech (seen with long hesitations),
and for checking what exactly is said next to a cut.
"""
import sys

import common as C
import speech as R


def main():
    if len(sys.argv) < 4 or len(sys.argv) % 2:
        raise SystemExit(__doc__)
    who = sys.argv[1].lower()
    C.member(who)
    spans = [(float(a), float(b)) for a, b in zip(sys.argv[2::2], sys.argv[3::2])]
    m, _ = R.model()
    audio = R.sound(who)
    data = C.load(C.work(who, "words.json"))
    words = data["words"]
    for lo, hi in spans:
        new = [w for s in R.listen(m, audio, lo, hi, careful=True) for w in s["words"]]
        words = [w for w in words if w["e"] <= lo or w["s"] >= hi] + new
        print("%.1f-%.1f: %s" % (lo, hi, " ".join("%s[%.1f]" % (w["w"], w["s"]) for w in new)))
    data["words"] = sorted(words, key=lambda w: w["s"])
    data.setdefault("respanned", []).extend([list(s) for s in spans])
    # The transcript follows: the lines a stretch touches are written again from the words that stand there now.
    lines = data.get("lines") or R.read_transcript(who)
    for lo, hi in spans:
        touched = [l for l in lines if l["e"] > lo and l["s"] < hi]
        a, b = min([lo] + [l["s"] for l in touched]), max([hi] + [l["e"] for l in touched])
        lines = [l for l in lines if l not in touched] + R.lines_of([w for w in data["words"] if a - 0.01 <= w["s"] and w["e"] <= b + 0.01])
    data["lines"] = sorted(lines, key=lambda l: l["s"])
    C.save(C.work(who, "words.json"), data)
    R.write_transcript(who, data["lines"])
    for lo, hi in spans:
        for d in R.doubts(who, data["words"], data["lines"], lo, hi):
            print("CHECK " + d)


if __name__ == "__main__":
    main()
