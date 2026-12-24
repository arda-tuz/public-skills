---
name: vidlens-study
description: Understand any video without watching it - turns a video file or URL (YouTube and others) into a timestamped transcript matched with the few frames that hold everything shown on screen. Use whenever a task involves a video or audio recording, such as studying a recorded lecture or Zoom/Meet class (what was written on the board or tablet, which questions were shown, what the teacher stressed), pulling the commands out of a terminal or coding tutorial, summarising or searching a talk, transcribing speech (Turkish, English, mixed Turkish-English, Spanish, Chinese), or recreating an animation from exact frames, sprite sheet and timing. Use it even if the user only gives a video path or link, or says "bu videoyu izle", "dersi özetle", "videodaki komutları çıkar". Never write new ffmpeg/whisper scripts for this.
metadata:
  version: "1.0.1"
---

# vidlens-study

A video is processed once: `index` makes the transcript and the images, then agents read every image and store what it
shows as text: handwriting, formulas, diagrams as Mermaid, charts as tables. From then on answer from that result.
The video file stays where it is as the source of truth, but going back to it (`look`, `sheet`, `motion`) is the last
resort: only when the result really does not show what you need.

If the command `vidlens` does not exist or cannot start, run `scripts/setup.sh` of this skill once (Linux with an NVIDIA GPU; it
downloads about 5 GB, so tell the user first).

```bash
vidlens index VIDEO_OR_URL          # once per video; prints the result folder and its index.md
vidlens index VIDEO --terms "..."   # recognise the speech again, now knowing these terms; about a minute per hour
vidlens unread VIDEO --part 1/3     # images nobody has read yet, and how to write down what they show
vidlens note VIDEO < notes          # store it: blocks "012: text"; or one: note VIDEO 012 "text"
vidlens find VIDEO|all "words"      # search speech, notes and all print on the screen, in one or in all videos
vidlens list                        # videos already processed

vidlens look VIDEO f012 [--crop x,y,w,h] [--scale 3]  # frame 012 again, from the video itself at full resolution
vidlens look VIDEO 12:34            # any other moment, exact to the second or finer (754.5); crop values are shares 0-1
vidlens sheet VIDEO 10:00 12:00     # contact sheet of a span, to find the moment to look at
vidlens motion VIDEO 0:05 0:09 [--crop ...]  # every distinct frame, sprite sheet, timing.json (up to 30 s)
```

`index` takes about 2 to 4 minutes per hour of video, up to 9 for a busy screen in 1080p60. Run it in the background with
a long timeout; a second call for the same video returns at once. `VIDEO` is the file, the URL or the result folder.

## Processing a video

1. Run `index`. At the end it prints one `vidlens unread ... --part i/N` command per share of the images.
2. Always do this next, without being asked, whatever the question was. A single share: run the command and read the
   images yourself. Several: start one subagent per command, up to 4 at a time, a cheaper model with vision such as
   Sonnet. Prompt: "Run `<the command>` and do everything it prints, until the same command reports 0 images to read.
   Reply with one line." Each subagent costs about 60,000 tokens on top of its images.
3. Run `vidlens unread VIDEO`. It has to say `0 images to read`; read yourself what is left.
4. Give the speech model the terms of this video: `vidlens index VIDEO --terms "NOP, buyruk başına çevrim, facade"`.
   The first transcript was made without knowing the subject, so it writes "nokta" for "NOP" and "rekreasyon" for
   "regresyon". Now the notes have the right words: take them from `grep '^[=>]' timeline.md` and look at a few
   stretches of speech for what gets misheard, but read the whole timeline only after this step. Write 20 to 40 terms, names and abbreviations that are spoken in
   the video, in their correct spelling and as they are spoken (no symbols), the most often misheard first. Leave out
   everyday words, colours and people on meeting tiles. This removes about four in ten of the misheard terms, and it
   keeps the notes. Do it once; line numbers in `timeline.md` change.

Skip steps 2 to 4 only when the pictures cannot matter: a pure transcript, or an animation to recreate. For a sound
recording only step 4 remains, with terms from the user or from the transcript itself. When the `index.md` of an older
result says `NOT FINISHED`, finish it first.

## Reading a result

1. `index.md` (printed by `index`): length, cost in tokens, which kinds of pictures there are, outline with line numbers.
2. One question: `find`, or the outline, then read only that part of `timeline.md`. The whole video: read `timeline.md`
   from start to end with the Read tool, in parts. Do not read `screen.md` through; `find` searches it. All words
   have to occur together, in any order and case; search in the language of the speech and in that of the screen, with
   the bare word and not an inflected form ("sıklık" also finds "sıklığı"). When nothing matches, similar words and
   neighbouring sentences are shown and marked as such. `0` is no proof that something is missing: try another word.
   Each spoken hit names the frame that was on the screen at that moment: `{on the screen: FRAME 024}`.
3. `=` lines are what an agent read from the image, so the image usually need not be opened again. `find VIDEO "[chart]"`
   lists all charts; the kinds are `[diagram]`, `[chart]`, `[table]`, `[code]`, `[picture]`. Reuse their code as it is.
4. Open an image with the Read tool to check a detail that decides your answer, or to show it to the user. Correct a
   wrong note at once with `vidlens note VIDEO 012 "..."`; the new text replaces the old.

A frame stands where its content began to appear and shows its finished state, so it may hold writing that came minutes
later. Speech like "this formula" or "şuna bakın" refers to the frame of that time span, or, after a line `screen shows
FRAME X`, to frame X, wherever that stands in the timeline. A "detail" is a cut-out of a changed corner; the frame it
names shows the rest.

## What to trust

- Speech and screen disagree on a term or number: trust the screen; the speech model mishears rare terms ("NOP" as
  "not") even when it knows the list, only less often. A term that is still wrong all over: add it to the front of the
  list and run `index --terms` again.
- `>` lines and `find` hits are for finding the image. OCR confuses `l 1 I`, `0 O`, quotes and dashes, so check commands,
  code and numbers against the image before you quote them.
- `=` lines were read by a model: `(?)` is a doubt, `≈` a value read off a curve. Look at the image before you rely on
  such a value.

## When to go back to the video

The video is there to be used when text and images cannot settle something. Every line and every frame carries its time,
so go straight to that moment, never search through the video. Take the first step that answers the question:

1. A detail in a frame decides your answer, the note has a `(?)`, or a circuit or datapath has to be right wire by wire:
   open the image.
2. Still too small or unclear: `look VIDEO f012 --scale 2`, with `--crop` for one part. It takes a second and shows the
   video itself, sharper than the saved image.
3. Something covers it, or the speech points at something no frame shows (a pointer, a gesture, a mark that was gone
   at once): `look` at the time of that sentence, or `sheet` from a few seconds before it to a few seconds after. The
   same for a frame that `only passed by`: it is one moment of a scroll, and more of that page was visible around it.

Then store what you found with `vidlens note VIDEO 012 "..."`, so that nobody has to go back for it again, and remove a
`(?)` that is settled. If even the video does not show it clearly, say so in your answer instead of guessing.

- An animation or design to recreate: `sheet` to find the span, then `motion` with a crop around the subject. `sprite.png`
  shows it; `timing.json` has each distinct frame with its hold time, the box that changed, and the loop length. For a
  short animation this works without `index`.

## By purpose

- **Lecture**: circles and underlines in the `=` lines show what the teacher stressed. Search what was stressed in words
  too: `find` "sınav", "dikkat", "unutma", "önemli", "exam". Report questions shown on
  the screen word for word.
- **Terminal or coding video**: `find VIDEO "[code]"` has the commands; quote other printed ones only after a look at
  the image.
- **Fast-cut video**: moving footage gets about one frame per shot and one per new title, not for subtitles. The
  transcript usually carries the content; `[picture]` lines say what each shot shows.
