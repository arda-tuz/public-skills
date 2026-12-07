"""Shared paths and small helpers of the video scripts.

Every script works on one folder, the video project: the folder the command is run in, or the one named in
$VIDEO_PROJECT. It holds video.json (what the video is), raw/ (the recordings), work/ (everything the scripts
make) and out/ (the finished videos). Tools that are installed once per computer (the speech recognition
environment, the browser driver) live outside the skill and the project, in $VIDEO_TOOLS."""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.environ.get("VIDEO_PROJECT") or os.getcwd())
RAW, WORK, OUT = (os.path.join(PROJECT, d) for d in ("raw", "work", "out"))
TOOLS = os.environ.get("VIDEO_TOOLS") or os.path.join(os.path.expanduser("~"), ".local", "share", "ai-video-presentation")
RATE = 16000          # samples per second of the analysis audio
FPS = 30
W, H = 1920, 1080     # the frame of the finished video
STYLES = ("guided", "plain")
# A shorter cut of the same video is built beside the first one under a name of its own ($VIDEO_CUT): it has its
# own cut lists (edl-<cut>.json, cuts-<cut>.json), its own style folders (work/<style>-<cut>/) and its own
# file in out/. Recordings, transcripts and working copies are shared. Without the variable nothing changes.
CUT = (os.environ.get("VIDEO_CUT") or "").strip()
if CUT and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", CUT):
    raise SystemExit("VIDEO_CUT is a short name of lower-case letters, digits and -, not %r" % CUT)
if CUT:
    # Every script says which cut it works on. A command without this line worked on the first cut.
    print("cut       %s" % CUT, file=sys.stderr)
_cfg = None


def save(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def path(p):
    """A path of video.json: as written when absolute, else from the folder of the video."""
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(PROJECT, p))


def config():
    """video.json, checked once."""
    global _cfg
    if _cfg is not None:
        return _cfg
    file = os.path.join(PROJECT, "video.json")
    if not os.path.exists(file):
        raise SystemExit("no video.json in %s: run the scripts from the folder of the video, or set VIDEO_PROJECT" % PROJECT)
    cfg = load(file)
    who = [m["id"] for m in cfg.get("members", [])]
    if not who or len(set(who)) != len(who) or any(w != w.lower() or not re.fullmatch(r"[a-z0-9_-]+", w) for w in who):
        raise SystemExit("video.json: `members` needs one entry per speaker with a distinct lower-case `id` (letters, digits, - and _)")
    ids = [p["id"] for p in cfg.get("parts", [])]
    if not ids or len(set(ids)) != len(ids):
        raise SystemExit("video.json: `parts` needs at least one part, each with its own `id`")
    keys = [s["key"] for s in cfg.get("sections", [])]
    for p in cfg["parts"]:
        if p.get("who") not in who:
            raise SystemExit("video.json: part %s is spoken by %r, who is not in `members`" % (p["id"], p.get("who")))
        if bool(p.get("demo")) == ("slide" in p):
            raise SystemExit("video.json: part %s needs either `slide` (a page of the deck) or `demo: true`" % p["id"])
        if keys and p.get("section") not in keys:
            raise SystemExit("video.json: part %s is in section %r, which is not in `sections`" % (p["id"], p.get("section")))
    if cfg.get("style", "guided") not in STYLES:
        raise SystemExit("video.json: `style` is one of %s" % ", ".join(STYLES))
    if any("slide" in p for p in cfg["parts"]) and not cfg.get("deck"):
        raise SystemExit("video.json: `deck` (the slides as a PDF) is missing")
    _cfg = cfg
    return cfg


def members():
    return config()["members"]


def member(who):
    for m in members():
        if m["id"] == who.lower():
            return m
    raise SystemExit("%s is not a member in video.json (members: %s)" % (who, ", ".join(m["id"] for m in members())))


def left_out():
    """The parts the present cut leaves out as a whole (`cuts.<name>.without` in video.json)."""
    if not CUT:
        return set()
    names = set(config().get("cuts", {}).get(CUT, {}).get("without", []))
    unknown = names - {p["id"] for p in config()["parts"]}
    if unknown:
        raise SystemExit("video.json: cuts.%s.without names %s, which are not parts" % (CUT, ", ".join(sorted(unknown))))
    return names


def parts():
    """The parts of the video in order. A part of the demo has slide 0."""
    gone = left_out()
    return [{"id": p["id"], "who": p["who"], "section": p.get("section", ""), "slide": 0 if p.get("demo") else int(p["slide"]),
             "planned": p.get("seconds"), "say": p.get("say", "")} for p in config()["parts"] if p["id"] not in gone]


def sections():
    """(key, title) of every section; a video without sections is one section named after the video."""
    cfg = config()
    return [(s["key"], s["title"]) for s in cfg.get("sections", [])] or [("", cfg.get("title", ""))]


def deck():
    return path(config()["deck"])


def style(given=None):
    """The style asked for on the command line, or the one of video.json."""
    return given or config().get("style", "guided")


def sdir(style_name, *names):
    """A working folder of one style: work/<style>/..."""
    d = os.path.join(WORK, style_name + ("-" + CUT if CUT else ""), *names)
    os.makedirs(d, exist_ok=True)
    return d


def output(style_name, fit=None):
    """Where the finished video of a style goes."""
    os.makedirs(OUT, exist_ok=True)
    name = "%s-%s" % (config().get("output", "video"), style_name) + ("-" + CUT if CUT else "")
    if fit:
        name += "-%s" % ("%dmin" % (fit // 60) if fit % 60 == 0 else "%ds" % round(fit))
    return os.path.join(OUT, name + ".mp4")


def spoken(say):
    """A text as it is said: what stands in parentheses is a reading aid and is not spoken."""
    return re.sub(r"\s+", " ", re.sub(r"\([^)]*\)", " ", say)).strip()


def raw_file(who):
    """The member's recording: the file named in video.json, else the one file raw/<id>.*"""
    m = member(who)
    if m.get("recording"):
        if not os.path.exists(path(m["recording"])):
            raise SystemExit("the recording of %s is not there: %s" % (who, path(m["recording"])))
        return path(m["recording"])
    hits = sorted(f for f in os.listdir(RAW) if os.path.splitext(f)[0].lower() == m["id"] and os.path.isfile(os.path.join(RAW, f))) if os.path.isdir(RAW) else []
    if len(hits) != 1:
        raise SystemExit("%s recording for %s in %s: %s" % ("more than one" if hits else "no", who, RAW, hits or "put it there as %s.<ext> or name it in video.json" % m["id"]))
    return os.path.join(RAW, hits[0])


def work(who, *names):
    """A file of a speaker's working folder. The cut lists of a named cut have the name of the cut in theirs."""
    d = os.path.join(WORK, who.lower())
    os.makedirs(d, exist_ok=True)
    if CUT and names and names[-1] in ("edl.json", "cuts.json"):
        names = names[:-1] + (names[-1][:-5] + "-" + CUT + ".json",)
    return os.path.join(d, *names)


def cut_list(who):
    """The exact cuts of a speaker, as cut.py wrote them."""
    f = work(who, "cuts.json")
    if not os.path.exists(f):
        raise SystemExit("%s is not there: run `cut.py %s`%s first" % (f, who, " for the cut %r (VIDEO_CUT=%s)" % (CUT, CUT) if CUT else ""))
    return load(f)


def seconds_of(text):
    """A length as it is written: seconds (900), minutes and seconds (15:00) or minutes (15m)."""
    text = str(text).strip()
    m = re.fullmatch(r"(\d+):(\d\d(?:\.\d+)?)", text)
    if m:
        return int(m.group(1)) * 60 + float(m.group(2))
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(m|min)?", text)
    if not m:
        raise SystemExit("a length is seconds (900) or minutes and seconds (15:00), not %r" % text)
    return float(m.group(1)) * (60 if m.group(2) else 1)


def clock(s):
    return "%d:%04.1f" % (s // 60, s % 60)


def written(s):
    """A length the way it is typed on a command line: 15:00, or seconds when it is not whole."""
    return "%d:%02d" % (s // 60, s % 60) if abs(s - round(s)) < 1e-6 else "%.2f" % s


def rgb(colour):
    """'#RRGGBB' as three numbers."""
    c = colour.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def args(spec, usage):
    """The command line: `spec` maps an option to True (takes a value) or False (a switch). Returns the options
    given and the other words."""
    opts, rest, argv = {}, [], sys.argv[1:]
    i = 0
    while i < len(argv):
        a = argv[i]
        key = a.split("=", 1)[0]
        if key in spec:
            if spec[key]:
                if "=" in a:
                    opts[key] = a.split("=", 1)[1]
                else:
                    i += 1
                    if i >= len(argv):
                        raise SystemExit(usage)
                    opts[key] = argv[i]
            else:
                opts[key] = True
        elif a.startswith("--"):
            raise SystemExit("unknown option %s\n%s" % (a, usage))
        else:
            rest.append(a)
        i += 1
    if "--style" in opts and opts["--style"] not in STYLES:
        raise SystemExit("--style is one of %s" % ", ".join(STYLES))
    return opts, rest
