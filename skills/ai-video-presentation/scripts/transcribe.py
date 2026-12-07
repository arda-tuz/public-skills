#!/usr/bin/env python3
"""Speech of a speaker's recording as words with times. Runs on this computer.

  $VIDEO_TOOLS/venv/bin/python transcribe.py <who> [--again]

Reads work/<who>/audio16k.npy (written by prep.py); writes words.json and transcript.txt next to it. Then it
holds the words against the level of the recording and prints a CHECK line for every place where they may not
be what was said (sound without a word, a line with far too few words, a sentence recognisers invent): listen
there, or recognise the stretch again with respan.py. --again is needed to write over words that respan.py
has corrected.
"""
import os
import sys
import time

import common as C
import speech as R


def main():
    names = [a for a in sys.argv[1:] if a != "--again"]
    if len(names) != 1:
        raise SystemExit(__doc__)
    who = names[0].lower()
    C.member(who)
    f = C.work(who, "words.json")
    if os.path.exists(f) and C.load(f).get("respanned") and "--again" not in sys.argv:
        raise SystemExit("%s holds stretches that were recognised again with respan.py (%s). A new first pass would lose them:\n"
                         "run this with --again if that is wanted, and repeat respan.py afterwards."
                         % (f, ", ".join("%.1f to %.1f s" % tuple(s) for s in C.load(f)["respanned"])))
    audio = R.sound(who)
    t = time.time()
    m, name = R.model()
    segs = R.listen(m, audio)
    words = [w for s in segs for w in s["words"]]
    lines = [{"s": round(s["s"], 2), "e": round(s["e"], 2), "text": s["text"]} for s in segs]
    C.save(f, {"model": name, "seconds": round(len(audio) / C.RATE, 3), "words": words, "lines": lines})
    R.write_transcript(who, lines)
    print("%d words in %d lines, %.1f s of sound in %.1f s (%s)" % (len(words), len(segs), len(audio) / C.RATE, time.time() - t, name))
    found = R.doubts(who, words, lines)
    for d in found:
        print("CHECK " + d)
    if found:
        print("listen to these places (they may be a breath, a hesitation or a noise), or recognise them again:\n"
              "  $VIDEO_TOOLS/venv/bin/python respan.py %s <from> <to>" % who)


if __name__ == "__main__":
    main()
