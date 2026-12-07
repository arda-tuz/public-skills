#!/usr/bin/env python3
"""Checks that the normalised copy of a recording (work/<who>/norm.mkv) keeps picture and sound where the
recording has them. Needed for recordings with a variable frame rate.

  python3 synccheck.py <who> [<who> ...]

Sound: the lag between recording and copy at several places (cross-correlation of 8 s windows).
Picture: the frame of the recording at a time, compared with the frames of the copy around that time.
The last line is the result: in step when the sound is within one frame (34 ms) and the picture within one
frame at every place. The recording is read from its start for every place, because its own times are what
is being checked; that takes about as long as the recording, per speaker.
"""
import json
import subprocess
import sys

import numpy as np

import common as C


def at(path, t, copy):
    """The working copy has a constant frame rate and a key frame every second, so ffmpeg can jump to a time in
    it. In the recording the time is counted from the start, frame by frame."""
    return ["-ss", "%.4f" % t, "-i", path] if copy else ["-i", path, "-ss", "%.4f" % t]


def audio(path, t, d=8.0, copy=False):
    raw = subprocess.run(["ffmpeg", "-v", "error"] + at(path, t, copy) + ["-t", "%.3f" % d, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def frame(path, t, copy=False):
    raw = subprocess.run(["ffmpeg", "-v", "error"] + at(path, t, copy) + ["-frames:v", "1", "-vf", "scale=320:180,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).astype(np.float32)


def main():
    for who in sys.argv[1:]:
        src, norm = C.raw_file(who), C.work(who, "norm.mkv")
        info = json.loads(C.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,start_time,duration,nb_frames,avg_frame_rate", "-of", "json", src]).stdout)
        starts = {s["codec_type"]: float(s.get("start_time", 0) or 0) for s in info["streams"]}
        length = float(C.load(C.work(who, "probe.json"))["normSeconds"])
        print("%s: stream starts in the recording: picture %.3f s, sound %.3f s" % (who, starts.get("video", 0), starts.get("audio", 0)))
        lags, shifts = [], []
        for k in range(1, 8):
            t = length * k / 8.0
            a, b = audio(src, t), audio(norm, t, copy=True)
            n = min(len(a), len(b)) - 3200
            ref = a[1600:1600 + n]
            best = max(range(-1600, 1601, 8), key=lambda s: float(np.dot(ref, b[1600 + s:1600 + s + n])))
            lags.append(best / 16.0)
            f0 = frame(src, t)
            diffs = {d: float(np.abs(f0 - frame(norm, t + d / 30.0, copy=True)).mean()) for d in range(-3, 4)}
            shifts.append(min(diffs, key=diffs.get))
            print("   at %6.1f s: sound lag %+5.1f ms, picture best match at %+d frame(s) (difference %.2f, at 0: %.2f)" % (t, lags[-1], shifts[-1], diffs[shifts[-1]], diffs[0]))
        print("   largest sound lag %.1f ms, picture shifts %s" % (max(abs(x) for x in lags), shifts))
        ok = max(abs(x) for x in lags) <= 34 and all(abs(s) <= 1 for s in shifts)
        print("   result: %s" % ("in step, the copy can be used" if ok else
                                 "NOT in step: do not cut from this copy. Convert the recording to a constant frame rate\n"
                                 "   with another tool, or ask for a new recording"))


if __name__ == "__main__":
    main()
