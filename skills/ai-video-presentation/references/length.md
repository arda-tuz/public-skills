# A wanted length

A video has the length of what was said. When it must fit a limit (a course asks for 15 minutes, a platform
for 60 seconds), there are several ways to get there, and the choice is the user's. Three rules hold, always:

1. **The video at its own speed comes first and stays.** It is built, measured and kept before anything is
   done for length. A faster or shorter video is a second file beside it, never instead of it.
   `compose.py fit` refuses to run when the video at its own speed is missing or was built from another cut
   than the present one, and it cannot write over it.
2. **Nothing is played faster before the user has been told by how much.** Say the factor in plain words
   ("every part 1.17 times as fast, 17 % faster") before the build starts. `compose.py fit` prints the
   factors and builds nothing until it is run with `--told`: give that switch only after you have told them.
3. **The user is offered the other ways.** Playing everything faster is the cheapest way and often not the
   best. Run the analysis, read the transcripts with it, and put the ways in front of the user with their
   numbers and your recommendation.

When the user has asked for exactly one thing ("speed it up to 15 minutes"): tell them the factor, build it,
and give the other ways in your report, so they can still choose differently. When they only named a limit
("it must be under 15 minutes"): present the ways and wait for their choice.

## The steps

```bash
python3 $S/compose.py all && python3 $S/verify.py          # the video at its own speed, as always
python3 $S/length.py 15:00                                  # the analysis; writes nothing
python3 $S/length.py 15:00 --plan even                      # the chosen way as a plan; prints the factors
#   ... tell the user the factors ...
python3 $S/compose.py fit 15:00 --told                      # out/<output>-<style>-15min.mp4, beside the first
python3 $S/verify.py --fit 15:00                            # measured against the video at its own speed
```

A length is seconds (`900`) or minutes and seconds (`15:00`). Add `--style plain` where the style is not the
one of `video.json`. The file is named after the length: `-15min` for whole minutes, `-80s` for anything else.

The plan is a small file, `work/<style>/fit-<seconds>.json`: the way, and the factor of every part. Writing
a plan builds nothing, so several ways can be tried and their factors compared; the last one written is the
one `compose.py fit` builds. A plan that cannot work (the wanted length cannot be reached that way, or a part
would be played more than three times as fast) is refused, and the message says which plan is still on
record: `compose.py fit` would build that one. Above a factor of about 1.4 the plan prints a note: let the
user hear one of the fastest parts before the whole copy is built.

When a copy is built, the plan it was built from is written down for that file
(`work/<style>/fit-<seconds>-built.json`, one entry per file), and `verify.py --fit` measures the file against
its own entry. So it can always be said afterwards what was done to a faster copy, and a file that was not
built by `compose.py fit` is not measured at all.

A changed cut stops everything until it has been followed through. `compose.py` and `verify.py` stop when a
cut list changed after the picture was planned (run `scenes.py`, capture what it names, build and measure the
video at its own speed again), and `compose.py fit` stops when the plan was made for another cut (make the
plan again and tell the user the new factors).

To let the user compare two ways at the same length, build the second with `--out <another file>` and
measure it with `verify.py <that file> --fit 15:00`. Both copies keep their own record and their own sheets
(`work/<style>/sheets/<file name>-*.png`). Then build the one they choose under the usual name.

Without `--told`, `compose.py fit` prints the factors and stops. "Told" means: the factors stand in a
message the user can read before the build command runs. Waiting for their answer is needed only when they
have not chosen the way yet. Never give `--told` for factors you have not written to them.

## The ways, as the analysis prints them

**One factor for everything** (`--plan even`). Every part is played faster by the same factor and the
voices keep their pitch. Costs a second render and nothing else. The analysis prints each speaker's pace
before and after in syllables a second and words a minute. As a rule of thumb, not a measurement: up to
about 1.15 hardly anybody notices; up to about 1.3 it is clearly brisk but easy to follow; from about 1.4 it
sounds hurried, and dense slides become hard to read in the time they are shown. Say which of these the
factor is.

**One pace for all speakers** (`--plan level`, `--max` for the largest factor allowed). People speak at
different paces. Here a slow speaker is played faster by more and a fast one by less, so that all arrive at
one pace; nobody is slowed down. The whole sounds more even than with one factor, and the fastest speaker
is spared. Only for videos with more than one speaker: with one, the plan is refused, because it would be
the same as one factor.

**Only some parts faster** (`--plan only <what> ...` or `--plan keep <what> ...`). `<what>` is a part, a
section, a speaker, `demo` or `slides`. Useful when something must stay at its own speed (a demonstration
whose screen has to be read, the opening and the closing) or when only one stretch is slow (a wait in a
demonstration). The analysis shows what the factor of the rest becomes; the more stays untouched, the
harder the rest is pushed.

**Shorter pauses.** The cut list shortens long pauses already (`tighten` in `edl.json`). A tighter setting
gains a few seconds per minute without touching a word. It is a new cut: see below.

**Less content.** The strongest way and the only one that is the speakers' and the user's to decide. The
analysis gives candidates by the numbers: parts far over their planned time (with words said against words
written, which shows where a speaker added a lot), the longest parts and slides, sentences that were kept
on request, stretches of a demonstration in which nothing happens on the screen. Your part is the reading:
go through the transcripts of those parts and name concrete sentences or whole parts that repeat something,
leave the subject, or carry least for the purpose of the video, each with the seconds it saves. Offer them;
never remove one on your own.

**Together.** Usually the best answer: take out what the user agrees to lose, then let a small factor do
the rest. The analysis prints what the one factor becomes after each step.

## Putting it to the user

Short, in their language, with numbers. A shape that works:

> The video is 11:40, the limit is 10:00 (1:40 too long).
> 1. Everything 1.17 times as fast. Nothing is lost; it sounds a little brisk. Ready in ten minutes.
> 2. One pace for both speakers: factors 1.11 and 1.24.
> 3. Slides faster (1.21), the demonstration at its own speed.
> 4. Shorter: these three sentences (list, 24 s) and part C1 back to its planned text (31 s); the rest
>    then needs 1.08. The demonstration is not touched, so no new run.
> I recommend 4, because ... . Which one?

State the cost of each way where it is not just a render: a new capture, a new run of the demonstration
and what that run costs.

## A shorter cut beside the first

Ways that change what is said (shorter pauses, sentences or parts left out) make another cut of the same
video. So that the first one stays, it gets a name and its own files:

```bash
export VIDEO_CUT=short                      # letters, digits and - ; every script now works on this cut
python3 $S/cut.py <id>                      # every speaker; makes work/<id>/edl-short.json as a copy of edl.json
#   ... take out of edl-short.json what the cut leaves out, and run cut.py for that speaker again ...
python3 $S/scenes.py --reuse                # work/<style>-short/scenes; unchanged scenes take over their captures
node $S/capture.mjs work/<style>-short/scenes/slides.json work/<style>-short/capture --only=<changed>
python3 $S/compose.py all && python3 $S/verify.py   # out/<output>-<style>-short.mp4
unset VIDEO_CUT
```

- The variable has to be there for every command. Where each command runs in a shell of its own, write it
  in front of each one (`VIDEO_CUT=short python3 $S/cut.py <id>`). Every Python script begins with a line
  that starts with `cut` and gives the name when it is set; a command without that line worked on the first
  cut. `capture.mjs` does not read the variable: it works on the folders it is given, so give it the cut's.
- `cut.py` is run for every speaker, also for those whose parts do not change. The first time it makes the
  speaker's `edl-short.json` as a copy of `edl.json`; a sentence is taken out by editing that copy.
- A whole part is left out by naming it in `video.json`: `"cuts": {"short": {"without": ["A2", "C1"]}}`.
  A cut that only leaves out whole parts needs no edit of any list.
- Marks that point at words which are no longer said are changed in a copy, `marks-short.py`; without that
  file `marks.py` is used.
- `scenes.py --reuse` compares the plan of every scene with the first cut's. A scene with the same plan
  takes over the first cut's capture (as links to the same files, so it costs no room, and a later capture
  for the cut replaces them without touching the first cut). It prints what is left to capture for the cut.
- What a cut costs follows from that. A demonstration runs on its own clock, from its first part to its
  last: a cut that leaves those parts as they are has the same plan for it and needs **no new run**. In the
  plain style such a cut needs no capture at all; in the guided style only the slide parts that changed
  (quick, free). A cut that changes anything inside the demonstration's parts (a sentence, a pause, a part
  left out, or a tighter `tighten` of a speaker who talks there) needs a new run, which may cost money or
  not be repeatable. A rehearsal is not accepted in its place. Say which it is before the user chooses.
- A faster copy of a cut works the same way: with `VIDEO_CUT` set, `length.py` and `compose.py fit` make
  `out/<output>-<style>-short-15min.mp4` beside `out/<output>-<style>-short.mp4`.
- Recordings, transcripts and working copies are shared; nothing of the first cut is written.

## What verify.py checks on a faster copy

The exact number of frames of the wanted length; the same loudness limits; every part's voice at its
faster second, compared with the video at its own speed by the rise and fall of its loudness (a voice
played faster at its own pitch has other samples); the picture checks of the style at the faster seconds.
