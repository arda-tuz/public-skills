#!/usr/bin/env python3
"""A slide with a coordinate grid, for reading off the places of diagram parts by eye.

  python3 gridsheet.py <slide> [x0 y0 x1 y1]     -> work/sheets/grid-<slide>.png (the region at full size)
"""
import os
import sys

from PIL import Image, ImageDraw

import common as C
import layout as L
import slidegeo as G


def main():
    n = int(sys.argv[1])
    box = [int(v) for v in sys.argv[2:6]] if len(sys.argv) >= 6 else [0, 0, 1600, 900]
    im = Image.open(G.png(n)).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    for x in range(0, 1600, 20):
        d.line((x, 0, x, 900), fill=(0, 120, 255, 90 if x % 100 == 0 else 28), width=1)
    for y in range(0, 900, 20):
        d.line((0, y, 1600, y), fill=(0, 120, 255, 90 if y % 100 == 0 else 28), width=1)
    for x in range(0, 1600, 100):
        for y in range(0, 900, 100):
            d.text((x + 2, y + 1), "%d,%d" % (x, y), font=L.font(1, 11), fill=(0, 90, 220, 255))
    os.makedirs(os.path.join(C.WORK, "sheets"), exist_ok=True)
    out = os.path.join(C.WORK, "sheets", "grid-%02d.png" % n)
    im.crop(box).save(out)
    print(out, box)


if __name__ == "__main__":
    main()
