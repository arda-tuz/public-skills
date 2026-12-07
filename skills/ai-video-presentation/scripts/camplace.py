#!/usr/bin/env python3
"""Where the webcam of the plain style lies: in the corner of the frame where it covers the least of the slides.

  python3 camplace.py [<width>]      what a webcam box of that width (default: the one of video.json) would
                                     cover in each corner, slide by slide

A word of a slide counts when the box touches it, and it counts by its size: a covered title is worse than a
covered footer. Words that stand at the same place on most slides (a footer, a page number) are furniture and
do not count. The deck's PDF knows only the words of its text boxes: what a diagram loses under the box has to
be looked at.
"""
import collections
import re
import sys

import common as C
import slidegeo as G

CORNERS = ("br", "bl", "tr", "tl")      # at equal cover, in this order: bottom right is where a viewer expects it


def setting():
    cfg = C.config().get("plain", {}).get("webcam", {})
    return {"corner": cfg.get("corner", "auto"), "width": int(cfg.get("width", 320)), "margin": int(cfg.get("margin", 20)), "nameTag": bool(cfg.get("nameTag", False))}


def box(corner, width, margin):
    """The webcam box in the frame of the video: x, y, w, h on even pixels."""
    w = width // 2 * 2
    h = w * 9 // 16 // 2 * 2
    m = margin // 2 * 2
    return (m if corner[1] == "l" else C.W - m - w, m if corner[0] == "t" else C.H - m - h, w, h)


def covered(width, margin):
    """For every corner: {slide: [(word, its area)]} of the words under the box, for the slides the video shows."""
    slides = sorted({p["slide"] for p in C.parts() if p["slide"]})
    seen = collections.Counter()
    for n in slides:
        for t, a, b, c, d in G.words(n):
            seen[(re.sub(r"\d+", "#", t), round(b / 6))] += 1
    furniture = {k for k, v in seen.items() if len(slides) >= 4 and v >= 0.5 * len(slides)}
    k = G.SW / C.W      # the words are known in the pixels of the 1600 wide slide picture
    out = {}
    for corner in CORNERS:
        x, y, w, h = (v * k for v in box(corner, width, margin))
        out[corner] = {}
        for n in slides:
            hit = [(t, (c - a) * (d - b)) for t, a, b, c, d in G.words(n) if not (c <= x or a >= x + w or d <= y or b >= y + h) and (re.sub(r"\d+", "#", t), round(b / 6)) not in furniture]
            if hit:
                out[corner][n] = hit
    return out


def best(width, margin):
    cover = covered(width, margin)
    return min(CORNERS, key=lambda c: (round(sum(area for v in cover[c].values() for _, area in v)), CORNERS.index(c)))


def main():
    s = setting()
    width = int(sys.argv[1]) if len(sys.argv) > 1 else s["width"]
    cover = covered(width, s["margin"])
    print("webcam %d x %d, %d from the edges" % (box("br", width, s["margin"])[2:] + (s["margin"],)))
    for corner in CORNERS:
        per = cover[corner]
        print("  %s  %2d slides lose words, %3d words, %6d square pixels of text%s" % (
            corner, len(per), sum(len(v) for v in per.values()), sum(area for v in per.values() for _, area in v), "   <- least" if corner == best(width, s["margin"]) else ""))
        for n, ws in per.items():
            print("        slide %2d: %s" % (n, " ".join(t for t, _ in ws)[:110]))
    print("video.json asks for: %s" % s["corner"])


if __name__ == "__main__":
    main()
