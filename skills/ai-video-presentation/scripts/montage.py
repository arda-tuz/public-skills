#!/usr/bin/env python3
"""Puts the check sheets of the guided style (work/guided/sheets/marks-<part>.png) four to a page, to look at
many at once.

  python3 montage.py <out-stem> <part> [<part> ...]
"""
import os
import sys

from PIL import Image

import common as C


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    stem, parts = sys.argv[1], sys.argv[2:]
    d = C.sdir("guided", "sheets")
    for k in range(0, len(parts), 4):
        ims = [Image.open(os.path.join(d, "marks-%s.png" % p)) for p in parts[k:k + 4]]
        ims = [im.resize((960, round(im.height * 960 / im.width)), Image.LANCZOS) for im in ims]
        rows = [max(im.height for im in ims[i:i + 2]) for i in range(0, len(ims), 2)]
        page = Image.new("RGB", (1920, sum(rows)), (255, 255, 255))
        for i, im in enumerate(ims):
            page.paste(im, ((i % 2) * 960, sum(rows[:i // 2])))
        out = os.path.join(d, "%s-%d.png" % (stem, k // 4 + 1))
        page.save(out)
        print(out)


if __name__ == "__main__":
    main()
