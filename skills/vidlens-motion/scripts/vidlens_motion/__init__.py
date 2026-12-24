"""Measures the motion in a video.

For a question that no command answers, `vidlens-motion python FILE` runs a script with these:

    clip = probe("game.mp4")
    fr = read(clip, 1.0, 2.0, 640, box=(x, y, w, h))    # every frame: fr.images (n, h, w, BGR), fr.first, fr.scale, fr.times
    wave = sound(clip, 1.0, 2.0)                        # mono, 22050 per second
    for phase in explain(frames, values, clip.fps, floor): print(phase.start, phase.end, phase.kind, phase.text, phase.values)
"""

from .clip import probe, read, sound
from .curves import explain

__all__ = ["explain", "probe", "read", "sound"]
