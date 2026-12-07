#!/usr/bin/env python3
"""First look at a speaker's recording and the copies the other steps work on.

  python3 prep.py <who>

Writes to work/<who>/: probe.json (what the file is, loudness, noise), norm.mkv (constant 30 frames a
second, 48 kHz mono sound kept as floating point, so peaks above full scale are not cut off here: cuts are
made on this copy, so sound and picture cannot drift apart) and
audio16k.npy (the sound for speech recognition and for finding silences).
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

import common as C


def sound_edits(src, index):
    """The edit list of the sound track: (first sample of the track's sound, number of samples); -1 stands for silence.

    A recorder that loses sound for a moment (a wireless microphone, for one) writes the gap into this list instead
    of into the sound. A player follows the list; the decoder used here follows only its first entry, and after
    every gap the sound would come a little later than the picture."""
    trace = subprocess.run(["ffprobe", "-v", "trace", src], capture_output=True, text=True).stderr
    return [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r"Processing st: %d, edit list \d+ - media time: (-?\d+), duration: (\d+)" % index, trace)]


def sound_by_edit_list(src, edits, rate, out):
    """Writes the sound as the edit list lays it out: the stretches of sound in their places, silence in the gaps."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ignore_editlist", "1", "-i", src, "-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    media = np.frombuffer(raw, dtype=np.float32)
    sound = np.concatenate([np.zeros(n, np.float32) if start < 0 else media[start:start + n] for start, n in edits])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-", "-c:a", "pcm_f32le", out], input=sound.tobytes(), check=True)
    return len(sound) / rate


def encoder():
    """How the working copy is encoded: on the graphics card where ffmpeg can use it, else on the processor.
    Both are close to lossless; VIDEO_ENCODER=x264 asks for the second."""
    nvenc = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "constqp", "-qp", "16", "-g", "30"]
    if os.environ.get("VIDEO_ENCODER", "") != "x264":
        test = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=256x256:d=0.2:r=30", "-pix_fmt", "yuv420p"] + nvenc + ["-f", "null", "-"], capture_output=True)
        if test.returncode == 0:
            return nvenc
    return ["-c:v", "libx264", "-preset", "fast", "-crf", "14", "-g", "30"]


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    who = sys.argv[1].lower()
    src = C.raw_file(who)
    info = json.loads(C.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", src]).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next(s for s in info["streams"] if s["codec_type"] == "audio")
    probe = {"file": src, "seconds": float(info["format"]["duration"]),
             "video": {k: v.get(k) for k in ("codec_name", "width", "height", "r_frame_rate", "avg_frame_rate", "pix_fmt")},
             "audio": {k: a.get(k) for k in ("codec_name", "sample_rate", "channels")},
             "variableFrameRate": v.get("r_frame_rate") != v.get("avg_frame_rate")}
    norm = C.work(who, "norm.mkv")
    edits = sound_edits(src, a["index"])
    stretches = sum(1 for start, _ in edits if start >= 0)
    sound = ["-i", src]
    if stretches > 1:
        rebuilt = C.work(who, "sound-by-edit-list.wav")
        seconds = sound_by_edit_list(src, edits, int(a["sample_rate"]), rebuilt)
        probe["soundEditList"] = {"stretches": stretches, "gapsSeconds": [round(n / int(a["sample_rate"]), 3) for start, n in edits if start < 0], "seconds": round(seconds, 3)}
        sound = ["-i", rebuilt]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src] + (sound if stretches > 1 else []) + ["-map", "0:v:0", "-map", "1:a:0" if stretches > 1 else "0:a:0",
                    "-vf", "fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-fps_mode", "cfr",
                    ] + encoder() + [
                    "-af", "aresample=48000:async=1:first_pts=0", "-ac", "1", "-c:a", "pcm_f32le", norm], check=True)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", norm, "-vn", "-f", "f32le", "-ac", "1", "-ar", str(C.RATE), "-"],
                         check=True, capture_output=True).stdout
    audio = np.frombuffer(raw, dtype=np.float32)
    np.save(C.work(who, "audio16k.npy"), audio)
    # Loudness as a broadcast meter reads it, and the level of the quiet stretches.
    meter = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", norm, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    tail = meter[meter.rindex("Summary:"):]
    probe["loudness"] = {"integratedLufs": float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)),
                         "rangeLu": float(re.search(r"LRA:\s+(-?[\d.]+) LU", tail).group(1)),
                         "truePeakDb": float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))}
    hop = C.RATE // 50
    n = len(audio) // hop
    rms = np.sqrt(np.mean(audio[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    probe["levelsDb"] = {"quiet10": round(float(np.percentile(db, 10)), 1), "median": round(float(np.median(db)), 1),
                         "loud95": round(float(np.percentile(db, 95)), 1), "first2s": round(float(np.mean(db[:100])), 1)}
    # Samples at or above full scale: a recording made too loud is flattened there and sounds distorted.
    probe["overload"] = {"shareAtFullScalePercent": round(100 * float((np.abs(audio) >= 0.98).mean()), 3), "largestSample": round(float(np.abs(audio).max()), 3)}
    probe["normSeconds"] = round(len(audio) / C.RATE, 3)
    C.save(C.work(who, "probe.json"), probe)
    print(json.dumps(probe, indent=1, ensure_ascii=False))
    # The same in sentences, for what somebody has to act on.
    notes = []
    if probe["variableFrameRate"]:
        notes.append("the recording has a variable frame rate; the working copy has 30 frames a second. Run `synccheck.py %s`\n"
                     "      to see that picture and sound are still where the recording has them." % who)
    if "soundEditList" in probe:
        notes.append("the sound track is stored in %d stretches with gaps (%s s); the working copy has them where the file says.\n"
                     "      Run `synccheck.py %s` as well." % (probe["soundEditList"]["stretches"], ", ".join("%.3f" % g for g in probe["soundEditList"]["gapsSeconds"]), who))
    if probe["overload"]["shareAtFullScalePercent"] >= 0.1:
        notes.append("%.1f %% of the sound is at or above full scale: the recording was made very loud and may be distorted\n"
                     "      there. Levelling makes it quieter but does not repair it. Tell the user; it is judged by ear."
                     % probe["overload"]["shareAtFullScalePercent"])
    for n in notes:
        print("CHECK " + n)
    if not notes:
        print("%s: constant frame rate, sound in one stretch, no overload" % who)


if __name__ == "__main__":
    main()
