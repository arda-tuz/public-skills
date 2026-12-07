"""What is drawn around the picture.

Guided style: slide or application at 1600 x 900 (nothing covered), the speaker's webcam in the bottom-right
cell, the title, the speakers and the sections in the right column, the clock and the progress track below.
The colours, the fonts and the logo are the project's own (video.json, `theme`), so the frame looks like a part
of the project and not like a tool.

Plain style: nothing is drawn. The picture fills the frame and the webcam lies over one corner of it.
"""
import subprocess

from PIL import Image, ImageDraw, ImageFont

import common as C

W, H, SW, SH = C.W, C.H, 1600, 900
CAM = (SW, SH, W - SW, H - SH)  # x, y, width, height of the webcam cell of the guided style
S = 2  # everything is drawn at twice its size and reduced, which gives smooth edges
# A quiet light frame for a project that names no colours of its own.
THEME = {"canvas": "#F5F6F8", "sheet": "#FFFFFF", "subtle": "#E9EBEF", "hairline": "#E2E5EA", "text": "#111827", "second": "#374151", "dim": "#6B7280",
         "accent": "#2563EB", "accentText": "#1D4ED8", "wash": "#EAF1FF", "accentSoft": "#CFE0FF"}
LABELS = {"team": "Speakers", "sections": "Sections", "speaking": "Speaking", "part": "Part"}
_fonts, _theme = {}, None


def theme():
    """The colours of the frame as numbers, the project's over the defaults."""
    global _theme
    if _theme is None:
        given = C.config().get("theme", {})
        _theme = {k: C.rgb(given.get(k, v)) for k, v in THEME.items()}
    return _theme


def labels():
    return {**LABELS, **C.config().get("labels", {})}


def _font_file(bold):
    given = C.config().get("theme", {}).get("fontBold" if bold else "fontRegular")
    if given:
        return C.path(given)
    return subprocess.run(["fc-match", "-f", "%{file}", "sans:bold" if bold else "sans"], capture_output=True, text=True, check=True).stdout.strip()


def font(bold, size):
    key = (bold, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(_font_file(bold), size)
    return _fonts[key]


class Pen:
    """A drawing surface in the pixels of the video."""

    def __init__(self, w, h, fill):
        self.size = (w, h)
        self.im = Image.new("RGB", (w * S, h * S), fill)
        self.d = ImageDraw.Draw(self.im)

    def box(self, x0, y0, x1, y1, r=0, fill=None, outline=None, width=1):
        self.d.rounded_rectangle((x0 * S, y0 * S, x1 * S - 1, y1 * S - 1), r * S, fill=fill, outline=outline, width=width * S)

    def dot(self, cx, cy, r, fill, outline=None, width=0):
        self.d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S - 1, (cy + r) * S - 1), fill=fill, outline=outline, width=width * S)

    def text(self, x, y, s, bold, size, fill, anchor="la"):
        self.d.text((x * S, y * S), s, font=font(bold, size * S), fill=fill, anchor=anchor)

    def width(self, s, bold, size):
        return self.d.textlength(s, font=font(bold, size * S)) / S

    def paste(self, im, x, y):
        self.im.paste(im, (x * S, y * S), im if im.mode == "RGBA" else None)

    def done(self):
        return self.im.resize(self.size, Image.LANCZOS)


def logo(size):
    """The project's mark (video.json, theme.logo: a square picture), or nothing."""
    file = C.config().get("theme", {}).get("logo")
    if not file:
        return None
    im = Image.open(C.path(file)).convert("RGBA")
    return im if im.size == (size * S, size * S) else im.resize((size * S, size * S), Image.LANCZOS)


def wrap(pen, title, bold, size, room):
    line, lines = "", []
    for w in title.split():
        if line and pen.width(line + " " + w, bold, size) > room:
            lines.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    return lines + [line]


def base(speaker, section):
    """The still part of a frame of the guided style: everything but the picture, the strip and the webcam."""
    t, cfg, lab = theme(), C.config(), labels()
    pen = Pen(W, H, t["canvas"])
    x0, x1 = SW + 16, W - 16
    pen.box(SW, 0, SW + 1, SH, fill=t["hairline"])
    tx, mark = SW + 20, logo(28)
    if mark is not None:
        pen.paste(mark, SW + 20, 24)
        tx = SW + 58
    title, size = cfg.get("title", ""), 21
    while size > 15 and pen.width(title, 1, size) > x1 - tx:
        size -= 1
    pen.text(tx, 22, title, 1, size, t["text"])
    by = cfg.get("byline", "")
    if by and tx + pen.width(title, 1, size) + 8 + pen.width(by, 0, 15) <= x1:
        pen.text(tx + pen.width(title, 1, size) + 8, 27, by, 0, 15, t["dim"])
    if cfg.get("subtitle"):
        pen.text(SW + 20, 62, cfg["subtitle"], 0, 14, t["dim"])

    y = 98
    names = [m["name"] for m in C.members()]
    if len(names) > 1:
        pen.box(x0, y, x1, y + 48 + 42 * len(names), 14, fill=t["sheet"], outline=t["hairline"])
        pen.text(x0 + 16, y + 14, lab["team"], 1, 13, t["dim"])
        y += 42
        for name in names:
            on = name == speaker
            if on:
                pen.box(x0 + 8, y, x1 - 8, y + 36, 8, fill=t["wash"])
                pen.box(x0 + 16, y + 9, x0 + 20, y + 27, 2, fill=t["accent"])
            pen.text(x0 + 30, y + 18, name, on, 17, t["text"] if on else t["second"], "lm")
            y += 42
        y += 22

    secs = C.sections()
    if len(secs) > 1:
        # The rows share the room down to the speaker's name; with many sections they get lower.
        row = max(36, min(64, (SH - 66 - y - 50) // len(secs)))
        pen.box(x0, y, x1, y + 50 + row * len(secs), 14, fill=t["sheet"], outline=t["hairline"])
        pen.text(x0 + 16, y + 14, lab["sections"], 1, 13, t["dim"])
        y += 42
        mid = (row - 6) / 2
        for key, name in secs:
            on = key == section
            if on:
                pen.box(x0 + 8, y, x1 - 8, y + row - 6, 8, fill=t["wash"])
                pen.box(x0 + 16, y + 12, x0 + 20, y + row - 18, 2, fill=t["accent"])
            pen.text(x0 + 30, y + mid, key, 1, 18, t["accentText"] if on else t["dim"], "lm")
            left = x0 + 30 + max(24, pen.width(key, 1, 18) + 8)     # the titles in one column; a long key pushes its own
            lines = wrap(pen, name, on, 15, x1 - 16 - left)[:2 if row >= 56 else 1]
            for i, ln in enumerate(lines):
                pen.text(left, y + mid + (i - (len(lines) - 1) / 2) * 21, ln, on, 15, t["text"] if on else t["second"], "lm")
            y += row

    pen.text(SW + 20, SH - 50, lab["speaking"], 0, 13, t["dim"])
    pen.text(SW + 20, SH - 31, speaker, 1, 17, t["text"])
    pen.box(CAM[0], CAM[1], W, H, fill=t["subtle"])
    return pen.done()


def bar(section, at, lengths, total):
    """The strip under the picture (1600 x 180): the section, the clock and the place in the whole video.
    `lengths` gives the seconds of each section, `total` their sum, `at` the second of the video."""
    t, lab = theme(), labels()
    pen = Pen(SW, H - SH, t["canvas"])
    pen.box(0, 0, SW, 1, fill=t["hairline"])
    pen.box(16, 16, SW - 16, H - SH - 16, 14, fill=t["sheet"], outline=t["hairline"])
    bx0, bx1, by = 44, SW - 44, 96
    name = dict(C.sections())[section]
    if section:
        head = "%s %s" % (lab["part"], section)
        pen.text(bx0, 52, head, 1, 22, t["accentText"], "lm")
        pen.text(bx0 + pen.width(head, 1, 22) + 16, 52, name, 1, 22, t["text"], "lm")
    else:
        pen.text(bx0, 52, name, 1, 22, t["text"], "lm")
    # The clock: every digit in a cell of the same width, so the figures stand still while they count.
    whole = " / %d:%02d" % (total // 60, total % 60)
    now = "%d:%02d" % (at // 60, at % 60)
    cell = max(pen.width(c, 1, 22) for c in "0123456789")
    x = bx1 - pen.width(whole, 0, 22)
    pen.text(x, 52, whole, 0, 22, t["dim"], "lm")
    for c in reversed(now):
        w = cell if c.isdigit() else pen.width(c, 1, 22)
        x -= w
        pen.text(x + w / 2, 52, c, 1, 22, t["text"], "mm")
    x = bx0
    for key, _ in C.sections():
        w = (bx1 - bx0) * lengths[key] / total
        pen.box(x + 2, by, x + w - 2, by + 12, 6, fill=t["accentSoft"] if key == section else t["subtle"])
        pen.text(x + 4, by + 32, key, 1, 13, t["accentText"] if key == section else t["dim"], "lm")
        x += w
    px = bx0 + (bx1 - bx0) * min(at, total) / total
    pen.box(bx0 + 2, by, max(px, bx0 + 14), by + 12, 6, fill=t["accent"])
    pen.dot(px, by + 6, 10, t["sheet"], outline=t["accent"], width=3)
    return pen.done()


def crop_of(who, width, height):
    """The piece of a speaker's webcam picture that is shown, as x, y, w, h in the pixels of the recording: the
    one given in video.json (the face in the middle and large enough to be read in a small box), else the
    largest 16:9 piece around the middle."""
    given = C.member(who).get("crop")
    if given:
        return tuple(int(v) for v in given)
    w = min(width, height * 16 // 9) // 2 * 2
    h = w * 9 // 16 // 2 * 2
    return ((width - w) // 2, (height - h) // 2, w, h)


def plain_cam(corner=None):
    """The webcam box of the plain style in the frame, x, y, w, h: in the corner video.json names, or in the one
    where it covers the least of the slides. A part can name another corner for itself."""
    import camplace
    s = camplace.setting()
    corner = corner or s["corner"]
    if corner == "auto":
        corner = camplace.best(s["width"], s["margin"])
    if corner not in camplace.CORNERS:
        raise SystemExit("video.json: the corner of the webcam is one of %s, or auto" % ", ".join(camplace.CORNERS))
    return camplace.box(corner, s["width"], s["margin"])


def name_tag(name):
    """A small name plate for the webcam of the plain style, as video conferences show one. Off unless video.json asks for it."""
    probe = Pen(10, 10, (0, 0, 0))
    w, h = int(probe.width(name, 1, 13)) + 18, 24
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * S - 1, h * S - 1), 6 * S, fill=(17, 20, 28, 170))
    d.text((9 * S, h * S / 2), name, font=font(1, 13 * S), fill=(255, 255, 255, 255), anchor="lm")
    return im.resize((w, h), Image.LANCZOS)
