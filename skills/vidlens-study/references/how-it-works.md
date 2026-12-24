# How vidlens works

For changing or judging the tool; using it needs only `SKILL.md`. The code is in `scripts/vidlens`.

**Speech** (`asr.py`). TheWhisper large-v3-turbo on CTranslate2, `int8_float16` on the GPU. There is no voice detector in
front of it: Silero hears nothing in clear speech recorded through a laptop speaker, and common Whisper setups lose most
of such a lecture without a warning. The audio is cut into windows of at most 28 s at quiet points, all of it is decoded,
the language is chosen per window, loops are decoded again, and loud stretches without words get a second pass. Several
audio tracks (microphone and computer sound) are mixed, unless their languages differ.

A first transcript is made without knowing the subject. Once the images are read, an agent writes down 20 to 40 terms of
the video, and `index --terms` decodes the speech once more with them as a hint. Measured on 11 clips (3,492 words,
mostly Turkish lectures with English terms), averaged over five window lengths:

| | word error rate | terms missed, of 440 | time |
|---|---|---|---|
| one pass | 8.0 % | 70 | 1x |
| three passes with other windows, majority vote | 7.8 % | 65 | 3x |
| consensus of 8 samples and the beam, two window lengths | no clear gain | no clear gain | 1.4x |
| one pass with terms picked by a script | 7.7 % | 56 | +1x |
| **one pass with terms written by an agent** | **7.0 %** | **41** | +1x |
| three such passes, majority vote | 6.8 % | 38 | +3x |

The references of 10 clips were made from the outputs of several models with the slides at hand, not by a person, so
small differences mean little. The speech is decoded twice, and voting is left out: it costs far more than it gives.

The hint has one danger: with little or no speech the model fills the silence with its terms. In one lecture it wrote the
course code 25 times into a break. So a window with very few words, or with a hinted term that stands alone at a
probability near zero, is decoded again without the hint. That removed all 25 and changed nothing in the table.

**Search** (`search.py`). Case, accents and the softened last consonant of Turkish words do not matter ("sıklık" finds
"sıklığı", but not "kesikliği": a match begins where a word begins). Only when nothing matches are similar words and neighbouring sentences shown, and marked as such, because an
empty answer would be read as "the video does not say it".

**Frames** (`visual.py`). One rule: no ink may leave the screen before it is in a chosen frame. The fullest state is held
back while content is only added and chosen when part of it is erased, replaced or scrolled away. Scrolls, pans and zooms
are recognised, so a page that moves is still the same page. Ink that is gone within two seconds, such as a pointer
or an eraser, is not writing; but a page that stood still for a moment and that no chosen frame shows, such as an old one
the teacher scrolls past, is added as `only passed by`, except in edited videos, where everything passes by. At the end
all candidates are compared and those whose ink others show as well are dropped; a word counts as shown only if one single
frame has all of it. If only a corner is new, only the corner is exported.
A restless screen (meters, floating labels) would still yield over a thousand tiny changes, so above three frames per minute
the smallest ones are given up.
Moving regions such as a webcam are masked while they move. Stretches of moving footage get one settled frame per shot
and one per new title; subtitles in the picture do not count, their words are in the transcript.

**Screen text** (`ocr.py`). PP-OCRv6 through RapidOCR on the GPU, with the CPU as fallback. It reads print well and
handwriting not at all, so it is used for print only: unsure lines are thrown away. What it could not read tells which
frames hold handwriting, formulas or drawings.

**Reading** (`vidlens unread`, `vidlens note`). The last step of processing a video belongs to agents: every image gets a
note. The marked ones are opened at full size, the others are looked through on overviews of 30, which costs about 110
tokens per image instead of up to 2700 and is enough to spot a diagram, a chart or a scene. A note is text that can be
searched and reused: handwriting word for word, formulas as LaTeX, diagrams as Mermaid, charts as tables of their values,
tables as Markdown. `unread` prints these rules, so any agent can do the reading, and splits the images into equal shares
for several agents. Notes stand next to the transcript, are searched like speech and survive a new `index`.

**Time** (`media.py`). A frame is what is on the screen at that moment, not the nearest one in the file, so slides and
sound match in recordings with a variable frame rate, late sound, or a picture that ends early.

**Closer looks** (`closeup.py`). Single moments, contact sheets, and all distinct frames of an animation. Everything in the
result carries its time: a spoken hit of `find` names the frame that was on the screen, and `look VIDEO f012` goes back to
the exact moment and part of the screen of a frame, in about a second.

Speech runs on the GPU while the frames are chosen on the CPU (plus one NVDEC worker), so neither waits. The screen text
follows on the GPU.

## Credits

Speech model: [TheStageAI/thewhisper-large-v3-turbo](https://huggingface.co/TheStageAI/thewhisper-large-v3-turbo) (CC BY 4.0).
Ideas: lossless windows cut at quiet points and stock phrase removal from [Hex](https://github.com/anomalyco/hex); cuts
judged against the local median and reading native frames of an animation from
[hyperframes](https://github.com/heygen-com/hyperframes); judging settled local change instead of whole-frame similarity from
[claude-real-video](https://github.com/HUANGCHIHHUNGLeo/claude-real-video); saving a board before it is erased from
[LectureExtractor](https://github.com/LJHkr/LectureExtractor). No code was copied.
