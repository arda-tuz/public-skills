# Checks and pitfalls

## What verify.py prints

```text
file    .../out/queue-demo-plain.mp4, 68.4 MB, plain style
stream  h264,video,1920,1080,30/1,562.40,16872
plan    562.40 s (9:22.4), 14 parts; streams 562.40 s, 562.41 s
sound   -16.1 LUFS integrated (target -16), true peak -2.8 dBFS
voices  largest distance of a part's voice from its planned second: 0.010 s
        loudness of the parts by speaker: ...
marks   52 measured, 0 not as planned, ...                        (guided)
slides  largest difference of a slide part from its slide ...      (plain)
demo    largest difference of a demo part from the captured picture ...
webcam  largest difference from the speaker's recording ...
capture frames of 1920 x 1080; 12 steps, largest distance ... 0 missed, 0 with the pointer under the webcam
result  as planned
```

| Line | It checks | When it fails |
|---|---|---|
| `plan` | picture and sound are as long as the plan, within a quarter of a second | a part file is stale or a join went wrong: delete `work/<style>/build/<part>.*` and build again |
| `sound` | the whole is within 1.5 LU of -16 LUFS and the peak below -0.5 dBFS | a recording is far quieter than the others or clipped; look at `prep.py`'s loudness lines |
| `voices` | the sound of the file is compared with each speaker's recording at the start and at the end of every part: the voice sits within 0.05 s of its planned second | the pieces of a part do not add up; run `cut.py` again, then `scenes.py`, and capture what moved |
| per-part loudness | each part longer than 8 s is within 1.5 LU of the target | one part was recorded much quieter; the build already levels each part within 4 dB of its speaker's whole recording |
| `marks` (guided) | every frame appears in the file between 0.12 s before and 0.30 s after its planned second, counted by its colour along its four sides | the scene was captured under load, or the mark sits on a moving page; capture that scene again |
| `slides`, `demo` (plain) | a frame from the middle of each part equals the slide, or the captured picture of that second, outside the webcam box | the wrong slide number, or a stale part file |
| `webcam` (plain) | the webcam box shows the speaker's recording of that second, cropped as planned; the nearest frame of the recording is at most one frame away | wrong speaker for a part, or a changed `crop` without building again |
| `capture` (plain) | frames have the size of the video, no step was missed or late by more than 0.12 s, no pointer landed under the webcam | see marks.md; a pointer under the webcam needs another `tip` or another corner |

`not measurable` marks are frames whose predecessor is still showing on most of their outline (two table
rows sharing a border). Look at them on the sheet instead.

A faster copy (`--fit`) is measured with the plan that file was built from (the first line, `faster`, names
the way and the largest factor) and compared with the video at its own speed: the rise and fall of the
loudness for the voices, and the same picture checks at the faster seconds. It also requires the exact number
of frames. `references/length.md` has the rules for making one.

Always look at the sheets: `work/<style>/sheets/final-*.png` for the video at its own speed, and
`work/<style>/sheets/<file name>-*.png` for a faster copy. The numbers show that things are where they were
planned; only a look shows whether the plan was good.

## Pitfalls that cost time before

**Recordings**

- *Variable frame rate* (phones, some laptop cameras). Cutting such a file directly drifts picture against
  sound. `prep.py` always makes a working copy at a steady 30 frames a second and says when the source
  varied; `synccheck.py <id>` compares the copy with the source at seven points and ends with a result
  line: `in step` when the sound is within one frame and the picture within one frame everywhere. It takes
  up to about as long as the recording.
- *A recording made too loud.* `prep.py` says so when a share of the sound is at full scale. The voices are
  levelled, but what was flattened in the recording stays distorted; it is the user who hears whether that
  matters.
- *Speech the recogniser lost.* The first sentences of a recording, or the stretch after a long hesitation,
  can come back empty or as a sentence nobody said. `transcribe.py` prints a `CHECK` line for every place
  where there is sound and no word; `references/cutting.md` says what to do with them.
- *A sound track with gaps* (wireless microphones). The gaps are written in the file's edit list, which a
  player follows and a decoder does not. `prep.py` rebuilds the sound from the list; without that the voice
  comes later after every gap.
- *The recogniser's own file reader* can fail on unusual containers. The scripts decode with ffmpeg and
  hand it samples.
- *A clipped or noisy recording* cannot be repaired by levelling. Report it; raising a quiet voice raises
  its room noise with it.
- *Face small in the box.* Set the member's `crop`. Look at the result at the size of the video.

**Speech and timing**

- *A word time inside the pause before the word.* Corrected with the sound level; do not correct by hand.
- *Marks find words by spelling.* Fix the spelling with `hints` once instead of quoting misspelled words
  in fifty marks.
- *Rounding piles up.* Every piece and every part is cut by counting frames and samples, in picture and
  sound alike. A length written in seconds is not exact: 1415 frames are 47.1666... s, written as 47.1667 it
  lets a 1416th frame through, and every part after it comes a frame late. If you ever add a filter that
  changes length, count frames and samples, not seconds. `verify.py` shows this as voices that are a
  multiple of 0.033 s from their planned second, growing along the video.

**Capture**

- *Run nothing heavy during a capture.* Steps are timed to the hundredth of a second; a build beside it
  makes frames late. Build afterwards.
- *An element that is still sliding in* is measured again until two looks agree; a target that is off the
  window is an error. Scroll to it first.
- *A long page.* A step's target must be inside the window when the pointer leaves for it; add a `scroll`.
- *Frames of the wrong size in the plain style.* The page is shown larger than its own pixels by giving the
  browser window that many real pixels; a scale that is only emulated comes back at the size of the page.
  `capture.mjs` prints the frame size per scene; it must be the size of the video.
- *The page changes address.* Frames of the guided style are removed on navigation on purpose.

**Building**

- *Colours.* Slides and screen pictures are stored the way players read HD video (BT.709) and the file says
  so. If you add an input of your own, convert it the same way, or strong colours shift by about ten levels.
- *Cropping on odd pixels* is moved to even ones without notice, because colour is stored for pairs of
  pixels. Keep positions and sizes even.
- *Shell.* In zsh a pattern that matches nothing aborts the command line; use `find ... -delete` to remove
  optional files. With `set -o pipefail`, `program | grep -q` reports failure when grep stops early.
- *Memory.* A build renders four parts at a time, each holding full-size frames of several inputs, and the
  speech recogniser on the processor takes about 3 GB. Run one heavy step at a time: never recognise speech,
  build and encode a preview side by side, and leave the user's own programs room. On a computer with little
  free memory build with `VIDEO_JOBS=2`. A computer that runs short may close other programs of the user to
  protect itself, and a script that ends without a message was probably stopped the same way.
- *A faster copy that will not build.* `compose.py fit` stops when the video at its own speed is missing or
  belongs to another cut, when a cut list changed after the picture was planned, when there is no plan for
  that length, when the plan was made for another cut, and when `--told` is missing. Each message says what
  to do; none of them is to be worked around.
- *A part that is not rebuilt.* A part is kept when the record of its inputs is unchanged. To force one,
  delete `work/<style>/build/<part>.mkv`. A change of the scripts themselves renders every part again.

**Delivering**

- A chat or mail limit is far below the size of a 1080p video. Keep the full file where it was built and
  make a reduced copy for the channel, in two passes to hit the size:
  ```bash
  ffmpeg -y -i out/x.mp4 -vf scale=1280:720:flags=lanczos -c:v libx264 -preset slow -b:v 180k -pass 1 -an -f null /dev/null
  ffmpeg -y -i out/x.mp4 -vf scale=1280:720:flags=lanczos -c:v libx264 -preset slow -b:v 180k -pass 2 -c:a aac -b:a 56k -ac 1 out/x-preview-720p.mp4
  ```
  Bit rate in kbit/s = size in megabytes x 8000 / seconds, minus the sound. Say plainly that the reduced
  copy is a preview and where the full file is.
