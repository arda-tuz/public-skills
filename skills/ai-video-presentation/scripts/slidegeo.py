"""The slides of the deck as pictures, and where their words are.

The deck's PDF knows the place of every word of its text boxes (not of the words inside diagrams, which are
pictures). A mark on a slide is given as words of the slide; here they become a rectangle, in the pixels of the
1600 x 900 slide picture of the guided style. A deck of another shape than 16:9 is fitted into that picture and
centred, on the colour of its own edge.
"""
import os
import re
import subprocess

import common as C

SW, SH = 1600, 900
_pages, _sizes = {}, {}


def _norm(w):
    return re.sub(r"^[^\w#]+|[^\w%]+$", "", w.lower())


def count():
    """Number of pages of the deck."""
    out = C.run(["pdfinfo", C.deck()]).stdout
    return int(re.search(r"^Pages:\s+(\d+)", out, re.M).group(1))


def _xml(n):
    return subprocess.run(["pdftotext", "-f", str(n), "-l", str(n), "-bbox", C.deck(), "-"], capture_output=True, text=True, check=True).stdout


def page_size(n):
    if n not in _sizes:
        m = re.search(r'<page width="([\d.]+)" height="([\d.]+)"', _xml(n))
        if not m:
            raise SystemExit("the deck has no page %d" % n)
        _sizes[n] = (float(m.group(1)), float(m.group(2)))
    return _sizes[n]


def fit(n, w, h):
    """How page n lies in a picture of w x h: (scale x, scale y, left, top). A 16:9 page fills it."""
    pw, ph = page_size(n)
    if abs(ph * w - h * pw) < 0.5 * pw:        # as wide as the picture, it is less than half a pixel off in height
        return w / pw, h / ph, 0.0, 0.0
    s = min(w / pw, h / ph)
    return s, s, (w - pw * s) / 2, (h - ph * s) / 2


def png(n, w=SW, h=SH):
    """Slide n as a picture of w x h (work/slides/)."""
    d = os.path.join(C.WORK, "slides")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "s-%02d.png" % n if (w, h) == (SW, SH) else "s-%02d-%dx%d.png" % (n, w, h))
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(C.deck()):
        sx, sy, left, top = fit(n, w, h)
        pw, ph = page_size(n)
        if left == 0 and top == 0:
            subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-scale-to-x", str(w), "-scale-to-y", str(h), "-png", "-singlefile", C.deck(), out[:-4]], check=True)
        else:
            from PIL import Image
            tmp = out[:-4] + "-page"
            subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-scale-to-x", str(round(pw * sx)), "-scale-to-y", str(round(ph * sy)), "-png", "-singlefile", C.deck(), tmp], check=True)
            page = Image.open(tmp + ".png").convert("RGB")
            im = Image.new("RGB", (w, h), page.getpixel((1, 1)))
            im.paste(page, (round(left), round(top)))
            im.save(out)
            os.remove(tmp + ".png")
    return out


def words(n):
    """The words of slide n in reading order: (text, x0, y0, x1, y1)."""
    if n not in _pages:
        sx, sy, left, top = fit(n, SW, SH)
        out = []
        for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', _xml(n)):
            x0, y0, x1, y1 = (float(v) for v in m.groups()[:4])
            text = m.group(5).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
            out.append((text, left + x0 * sx, top + y0 * sy, left + x1 * sx, top + y1 * sy))
        _pages[n] = out
    return _pages[n]


def find(n, phrase, nth=0):
    """Rectangle [x, y, w, h] around the words of `phrase` on slide n (its nth occurrence)."""
    want = [_norm(w) for w in phrase.split()]
    ws = words(n)
    hits = [i for i in range(len(ws) - len(want) + 1) if all(_norm(ws[i + k][0]) == want[k] for k in range(len(want)))]
    if len(hits) <= nth:
        raise SystemExit("slide %d: the words %r occur %d time(s), asked for number %d" % (n, phrase, len(hits), nth + 1))
    part = ws[hits[nth]:hits[nth] + len(want)]
    x0, y0, x1, y1 = min(w[1] for w in part), min(w[2] for w in part), max(w[3] for w in part), max(w[4] for w in part)
    # The text box of a word is taller than its letters; the frame sits closer when it is trimmed a little.
    trim = (y1 - y0) * 0.10 if len({round(w[2]) for w in part}) == 1 else 0
    return [round(x0), round(y0 + trim), round(x1 - x0), round(y1 - y0 - 2 * trim)]


def union(*rects):
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
    return [x0, y0, x1 - x0, y1 - y0]
