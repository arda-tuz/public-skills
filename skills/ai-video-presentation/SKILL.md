---
name: ai-video-presentation
description: Turns webcam recordings of people presenting into a finished presentation video, solo or group. It finds the parts in the speech, cuts slips and dead air, puts every part under its slide or under a live demonstration of the running application driven on the speaker's words, adds the webcam, levels the voices and measures the finished file. Two looks, guided (frames and a pointer on what is being said, with title, speakers, sections and a clock around the picture) and plain (like a live OBS screen recording, only the webcam over the slides and an ordinary mouse pointer in the demo). Can also fit a time limit with a faster or shorter second copy. Use it whenever someone wants a presentation, lecture, pitch, course-project or demo video made from webcam recordings and slides, wants recordings cut and joined into one video, or wants a screen-recording-style demo without recording the screen, even if they only say "sunum videosu hazırla", "demo videosunu kes birleştir" or "make the video from our recordings".
license: MIT
metadata:
  version: "1.0.0"
---

# AI video presentation

People record themselves talking. You make the video: the right slide or the running application on screen for
every sentence, the speaker's webcam with it, one even sound level, and proof by measurement that picture and
voice are where the plan says.

The speakers never record their screen. The picture is produced here: slides come from the deck's PDF, and a
demonstration is performed by a browser that you drive at the exact seconds the recorded voice talks about
each thing. That is what lets a group record at home, one webcam file each, and still get one coherent video.

**What this skill does not do.** It makes the video. It does not write the deck, decide the programme of the
talk, or write what the speakers say. It takes those as they are: from the user, or from a run of show that
another skill wrote. When they do not exist yet and the user wants them made, that is the work of a skill for
presentation material, such as `project-report-and-slide-creation`; say so instead of writing them here.
Finding the parts in what was actually said is this skill's work. Deciding what should be said is not.

## The two styles

| | `guided` | `plain` |
|---|---|---|
| Looks like | an edited explainer | a live screen recording with a face cam |
| Picture | 1600 x 900, nothing covered | fills the 1920 x 1080 frame |
| Webcam | own cell bottom right, beside the picture | a plain box lying over one corner of the picture |
| Around the picture | title, speakers, sections, clock and progress, in the project's own colours | nothing |
| Slides | a pointer goes to what is said and an orange frame is drawn around it | shown as they are: no pointer, no marks |
| Demonstration | enlarged pointer on a soft disc, frames around what is said | an ordinary mouse pointer (arrow, hand over links, text bar in fields) moving like a hand |
| Authoring cost | marks for every slide part (the expensive step) | only the steps of the demonstration |

The choice is the user's, and they make it knowing what each style looks like ("What to get from the user,
once"). `guided` suits graded or teaching videos where the viewer must be led through dense slides. `plain`
suits anything that should feel recorded live, and is the cheap one. One project can have both: each style
has its own working folders and its own output file, and the same demonstration steps serve both (a frame of
`guided` becomes a pointer move in `plain`).

## What to get from the user, once

One message does both things: it asks for what is missing, and it says how the video will be made. Then you
wait for the answer. After it you work unattended.

Look before you write it, without changing anything: what is in the folder, how many pages the deck has,
which recordings are there and how long they are, whether a run of show exists, what `setup.sh --check`
reports. The message is about this video, not about videos in general.

### What you need

- **Recordings**: one video file per speaker (webcam picture and voice), all of that speaker's parts in one
  take. A slip is fine if they said the sentence again.
- **Deck** as PDF, if the video shows slides.
- **Run of show**: the parts in order, each with its speaker and its slide, or "demo". If there is a written
  script, take it: it tells you what each part should contain. Speakers rarely read it word for word.
  When a run of show file exists, such as the `notes/run-of-show.json` that the
  `project-report-and-slide-creation` skill writes, start `video.json` from it: `title`, `language`,
  `members`, `sections` and `parts` carry the same names there. Ask the user only for what it does not hold.
- **Style**: `guided` or `plain`. Say in a sentence each what the two look like, and which one you would
  take for this video and why. Without a reason for `plain`, that is `guided`. For `guided` also the
  project's colours, font and logo if it has any.
- **Demonstration**, if any: how to start the application, how it is signed in, what must be on screen, and
  whether a run costs money or changes data that cannot be put back.
- **Language** of the speech.

### How you will work: say it, then ask

Each of the choices below has a usual answer. A usual answer is still a choice made for the user, and they
can only agree to what they have been told. So the same message says what you are about to do, what that
means and what else they could have, in their language and in plain words rather than in the names of
settings. It ends by asking whether to go on like that or to change something.

| Tell them | What you would do | What else they can have |
|---|---|---|
| The look | one style, named, with what the viewer will see | the other style, with what the viewer would see; or both, as two files |
| The cuts | slips, repeated takes and silence go; pauses longer than 0.6 s are shortened to 0.36 s; no sentence a speaker chose to say goes without their word | every pause as recorded, or tighter ones |
| The webcam | `guided`: a cell of its own at the bottom right, beside the picture. `plain`: a box 320 wide over the corner where it covers the fewest words of the slides, without a name plate | another corner, another size, a name plate, another piece of the camera picture |
| Around the picture (`guided`) | title, speakers, sections, clock and progress, in the project's own colours | other colours, a logo, headings in another language |
| The demonstration, if any | performed in a browser on the speakers' words: rehearsed first without the press that costs money, then run for real once per style. Say how many real runs that makes and what one costs | fewer styles, so fewer runs |
| The file | 1920 x 1080, 30 frames a second, all voices at one level, `out/<output>-<style>.mp4`. As long as what was said | another name; a second copy for a length limit, under the rules of step 9 |
| What is installed | only when `setup.sh --check` names something: the speech recogniser and its model (a download of about 3 GB), the browser driver. Speech is recognised on this computer | a smaller model (faster, less exact times) |

Leave out a row that does not apply to this video, and keep the message short: a line or two per row.

- **What the user already decided is stated, not asked again.** "Plain, as you asked" is enough for a style
  they named. The rest is still told.
- **Wait for the answer.** Nothing is installed, prepared, recognised or built before it. Two cases need no
  waiting, and in both the message is still the first thing you write: the user told you in so many words
  to start without asking, or they answered this message for this video in an earlier run. Then say in a
  few lines what holds and go on.
- **Write down what they chose**, where the scripts read it: `style`, `plain` and `theme` in `video.json`,
  `tighten` in the cut lists.
- **The same holds in the middle of a run.** When a choice of this kind comes up later, say it instead of
  settling it silently: the corner `camplace.py` takes for the webcam box and the words it covers there, a
  second real run of the demonstration that becomes necessary. That script counts once `video.json`
  exists, so the first message names the rule for the corner and not the corner; do not work it out by
  hand.

A shape that works:

> I found two recordings (Deniz 6 minutes, Robin 4 minutes), the deck (9 pages) and the run of show (14
> parts, two of them the demo). This is how I would make the video:
> 1. **Look: guided.** The slide is shown a little smaller, with the title, your names, the sections and a
>    clock beside it. A pointer goes to what is being said and a frame is drawn around it. The other look is
>    plain: like a live screen recording, the slide fills the picture, the webcam lies over a corner and
>    nothing is marked. I would take guided because your slides are dense. I can also make both.
> 2. **Cuts.** Slips, repeated takes and silence go, and long pauses get shorter. A sentence one of you chose
>    to say stays; if one looks wrong I ask you.
> 3. **Webcam.** In its own cell at the bottom right, beside the slide.
> 4. **Demo.** I perform it in a browser while your voices talk about it: first a rehearsal that does not
>    press "Start run", then one real run.
> 5. **File.** 1920 x 1080, one sound level, `out/queue-demo-guided.mp4`, at most ten minutes by the
>    recordings.
> 6. **First** I install the speech recogniser (a download of about 3 GB).
>
> I still need: how the application is signed in. Shall I go on like this, or change something?

## Rules that hold in every run

**Nothing starts on a choice the user was not told.** Before any work they are told how the video will be
made, what that means and what else they could have, and asked whether to go on like that ("How you will
work: say it, then ask"). A built-in default is never a reason to skip this.

**The speakers' words are theirs.** Cut slips, repeated takes and dead air. Do not remove a sentence a speaker
chose to say, even one you think is wrong or off-script, without asking the user; propose it, with the
sentence and the reason, and keep it until they answer. Record every such decision in `edl.json`.

**Follow what was said, not what was written.** Every time in the video comes from the words in the
recording. The script only tells you where a part should begin and end.

**Secrets never reach the picture or a file.** Sign-in values come from the environment, named in
`video.json`, and are placed before the clock starts. Capture is the browser page only, never the desktop.
Do not print, log or store them; use test values made for the run where the application allows it.

**Rehearse the demonstration for free, run it for real once.** `--dry` moves the pointer through every step
without starting anything that costs money or cannot be repeated. Do the real run when the rehearsal is clean.
Do not repeat a real run to make an outside service answer faster or slower.

**Nothing is called done until it is measured and looked at.** `verify.py` must end with `as planned`, and you
look at the sheets it writes. Then report what you measured and what is left for the user to judge by eye
(lip sync, anything a speaker says that the slide contradicts).

**A video the user has seen is not overwritten by a change they did not ask for.** Build a new style or a
trial beside it.

**The video at its own speed always exists, and nothing is played faster untold.** When a length limit must
be met, the video as it was spoken is built, measured and kept first; a faster or shorter one is a second
file beside it, never the only one. Before any part is played faster, the user is told by how much, in
plain numbers. And they are shown the other ways to reach the length, with what each gains and costs,
because playing everything faster is the cheapest way and rarely the only good one.

## The folder of a video

Everything about one video lives in one folder. Run every script from inside it (or set `VIDEO_PROJECT`).

```text
<video folder>/
├── video.json      what the video is: speakers, deck, parts, style, colours, demonstration   (you write it)
├── marks.py        what is pointed at and done, tied to spoken words                          (you write it)
├── raw/            the recordings, <speaker id>.<ext>
├── work/<id>/      per speaker: norm.mkv, words.json, transcript.txt, edl.json (you write it), cuts.json
├── work/<style>/   per style: scenes/, capture/, build/, sheets/; for a faster copy fit-<seconds>.json (the plan),
│                   fit-<seconds>-built.json (what each copy was built from), build-fit-<seconds>/
└── out/            <output>-<style>.mp4, and beside it <output>-<style>-15min.mp4 when a length was asked for
```

Start from `assets/video.example.json`, `assets/marks.example.py` and `assets/edl.example.json`.
`references/project-file.md` explains every field of `video.json`.

## The run

`S` is this skill's `scripts` folder. `PY` is the Python of the speech recogniser,
`~/.local/share/ai-video-presentation/venv/bin/python` unless `VIDEO_TOOLS` says otherwise.

1. **Look, say how you will work, and get the answer** ("What to get from the user, once").
   `bash $S/setup.sh --check` belongs to the look: it only reports. When the answer is there and something
   is missing, `bash $S/setup.sh` installs the speech recogniser and the browser driver (this downloads,
   which the message has said).
2. **Describe the video** in `video.json`: speakers, deck, parts in order, and the style the user chose.
   Leave `seconds` and `say` out when there is no script.
3. **Per speaker: prepare and listen.**
   ```bash
   python3 $S/prep.py <id>          # working copy at a steady 30 frames a second, sound facts
   $PY $S/transcribe.py <id>        # words.json and transcript.txt, every word with its time
   ```
   Both end with sentences to act on, each beginning with `CHECK`:
   - `prep.py`: a variable frame rate or a sound track with gaps was repaired; then
     `python3 $S/synccheck.py <id>` must end with `result: in step`. A recording made too loud is named too:
     that cannot be repaired here, so tell the user.
   - `transcribe.py`: places where the words may not be what was said (sound without a word, a line with far
     too few words, a sentence recognisers are known to invent). A recogniser can lose the first sentences of
     a recording and write something else there without any sign of it, so never skip these lines:
     recognise the stretch again with `$PY $S/respan.py <id> <from> <to>` and read what comes back.
4. **Per speaker: decide the cuts.** Read `transcript.txt` and write `work/<id>/edl.json`: for every part
   the stretches of the recording to keep. This is the judgement step; `references/cutting.md` says how.
   Then `python3 $S/cut.py <id>` moves every edge into the pause beside it and prints planned, spoken and
   edited seconds per part.
5. **Say what happens on screen** in `marks.py` (`references/marks.md`): for `guided`, what is framed on
   each slide and when; for a demonstration in either style, the steps of the operator.
6. **Plan the picture.** `python3 $S/scenes.py [--style plain] [--sheets]`. It stops with a plain sentence when
   words are not found in the speech or on the slide; fix the mark and run it again. For `guided`, look at
   `work/guided/sheets/marks-<part>.png`: every frame must sit cleanly around its target.
7. **Capture.**
   ```bash
   node $S/capture.mjs work/guided/scenes/slides.json work/guided/capture            # guided only
   node $S/capture.mjs work/<style>/scenes/demo.json work/<style>/capture --dry      # rehearsal
   node $S/capture.mjs work/<style>/scenes/demo.json work/<style>/capture            # the real run
   ```
   Plan the rehearsal with `scenes.py --dry` and the real run without it. What holds back a press that
   costs money is `--dry` on `capture.mjs`: without it the press happens, whatever the plan says. Each style
   has its own demonstration capture, so a video in both styles means two real runs: say so when a run costs
   money. Capture is timed to the hundredth of a second: run nothing heavy beside it, also not while it is
   under way. Read the line it prints per scene: a `MISSED` step in a real run, a step more than about 0.1 s
   late, or `UNDER THE WEBCAM` (plain) means fix and capture that scene again (`--only=<name>`).
8. **Build and measure.**
   ```bash
   python3 $S/compose.py all [--style plain]      # out/<output>-<style>.mp4
   python3 $S/verify.py [--style plain]           # must end with: result  as planned
   ```
   Then look at `work/<style>/sheets/final-*.png`, one frame per part. `compose.py` and `verify.py` stop
   when a cut list changed after the picture was planned: then steps 6 to 8 are run again.
9. **A wanted length**, if the video must fit a limit. Read `references/length.md` first. Step 8 comes
   before this, always: the faster copy is an extra beside the video at its own speed.
   ```bash
   python3 $S/length.py 15:00                # the analysis: every way to get there, with numbers; writes nothing
   python3 $S/length.py 15:00 --plan even    # the chosen way as a plan (even, level, only ..., keep ...); prints the factors
   python3 $S/compose.py fit 15:00 --told    # builds out/<output>-<style>-15min.mp4; --told only after the user was told
   python3 $S/verify.py --fit 15:00          # measured against the video at its own speed
   ```
   Run the analysis every time, read the transcripts of the parts it names, and give the user the ways with
   their numbers and your recommendation: one factor for everything, one pace for all speakers, only some
   parts faster, shorter pauses, sentences or parts left out, or a mix. If they asked for exactly one way
   ("speed it up to 15 minutes"), tell them the factor, build it, and put the other ways in your report. If
   they only named a limit, present the ways and wait for their choice. `compose.py fit` stops without the
   video at its own speed, cannot write over it, and builds nothing without a plan and `--told`. The file is
   named after the length: `-15min` for whole minutes, `-80s` otherwise.
10. **Hand over** the path of the file, the numbers `verify.py` printed, and the open points.

A change later costs only what it touches: a changed mark means `scenes.py`, `capture.mjs --only=<part>`,
`compose.py all` (only that part is rendered again), `verify.py`.

Run one heavy step at a time (recognising speech, a build, encoding a copy): together they can use up the
memory of an ordinary laptop, and the user's own programs pay for it.

Settings from the environment, all optional:

| Variable | Effect |
|---|---|
| `VIDEO_PROJECT` | the folder of the video, when the scripts are not run inside it |
| `VIDEO_TOOLS` | where `setup.sh` puts the recogniser and the browser driver (`~/.local/share/ai-video-presentation`) |
| `VIDEO_DEVICE=cpu` | recognise speech on the processor although there is a graphics card (slower, same words) |
| `VIDEO_ENCODER=x264` | make the working copies with the software encoder although the card has one |
| `VIDEO_CHROME` | the Chrome or Chromium program to capture with, when none is found by name |
| `VIDEO_JOBS` | parts rendered at a time in a build (4); fewer on a computer with little free memory |
| `VIDEO_CUT` | the name of a shorter cut of the same video, built beside the first with its own cut lists, captures and file (`references/length.md`). Every Python script then begins with a line that starts with `cut` and gives the name; a command without that line worked on the first cut. `capture.mjs` does not read the variable: it works on the folders it is given |

## Plain style, in particular

The aim is that a viewer takes it for a screen recording made while presenting.

- Slides are the PDF pages at full size. Nothing moves on them. Slide parts need no capture at all.
- The webcam box is 320 wide with a 20 pixel margin unless `video.json` says otherwise (`plain.webcam`). Its
  corner is the one where it covers the fewest words of the slides; `python3 $S/camplace.py` shows the
  count per corner and names the slides that lose words. A corner covers something on a dense deck: tell
  the user which slides, and offer a smaller box or another corner. Keep one position for the whole video.
- The demonstration page is drawn at `demo.viewport` and shown at frame size (1600 x 900 becomes 1920 x 1080,
  sharp, not enlarged afterwards).
- The pointer is drawn a little larger than a desktop draws it (`plain.pointer`, 1.6) so it survives a
  reduced copy. It travels on a slight arc, settles on a button a moment before pressing, presses near the
  middle and not on it, and types key by key.
- A pointer that comes to rest under the webcam is not seen. The capture names such steps and `verify.py`
  fails them. Scroll the page first, as a presenter would, give the step another resting place (`tip`), or
  move the webcam (`references/marks.md`).

## Guided style, in particular

- One pointer, one kind of mark, everywhere. A frame appears about 0.3 s before the word it belongs to and
  leaves when the next one has arrived. More kinds of emphasis read as a template.
- Mark what the speaker is talking about, when they talk about it: a term, a row, a box of a diagram. A
  part usually carries three to seven marks. A slide the speaker only reads the title of needs one.
- The frame around the picture uses the project's own colours, fonts and logo (`theme` in `video.json`), so
  it reads as part of the project. With one speaker the list of speakers is left out; without `sections`
  the section list is.

## Called by another skill

Another skill can hand a video over to this one: typically the one that made the deck, the run of show and
the speakers' reading text. The run above stays as it is. Four things to keep straight:

- **The opening message still comes first.** What the caller's own questions settled, usually the style, is
  stated with what it means and not asked a second time. The rest is told, and the user is asked whether to
  go on like that.

- **What is handed over is checked like anything else.** The `slide` numbers against the pages of the deck, a
  recording for every member who has parts, how the demonstration is started and signed in.
- **The caller's rules for the content come on top of this skill's rules; they do not replace them.** A
  sentence that breaks a rule of the caller is still the speaker's: propose its removal to the user.
- **Report back what the caller needs for its summary:** the path of the video, its length against the
  `limit` the run of show names, the last line of `verify.py`, and every point left for the user. A video
  longer than that limit is a case for step 9, with its rules.

## When something is not as planned

`references/checks-and-pitfalls.md` explains every line `verify.py` prints, what a failure means and the
traps that cost time before (recordings with a variable frame rate, words the recogniser places in the pause
before them, steps that land on a page still sliding in, colours, file size limits of a chat).

## Reference files

| File | Read when |
|---|---|
| `references/project-file.md` | writing or changing `video.json` |
| `references/cutting.md` | writing `edl.json` from a transcript |
| `references/marks.md` | writing `marks.py`: marks on slides, steps of a demonstration |
| `references/length.md` | the video must fit a length: the analysis, a faster copy, a shorter cut beside the first |
| `references/checks-and-pitfalls.md` | a script stops, `verify.py` fails, or a result looks wrong |
