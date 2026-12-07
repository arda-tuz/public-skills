# Deciding the cuts: edl.json

After `prep.py` and `transcribe.py` a speaker's folder holds `transcript.txt` (one line per sentence with
its seconds in the recording) and `words.json` (every word with start, end and the recogniser's confidence).
You read the transcript and write `work/<id>/edl.json`: for every part of this speaker, which stretches of
the recording are kept. `cut.py` then does the exact work.

## The file

```json
{
  "who": "deniz",
  "about": "Recording of 12 March. Times are seconds in the recording, read from the transcript.",
  "tighten": {"longerThan": 0.6, "to": 0.36},
  "segments": [
    {"id": "intro", "keep": [[8.56, 33.0]]},
    {"id": "model", "keep": [[41.2, 63.9], [71.4, 96.1]]},
    {"id": "run",   "keep": [[104.0, 151.3]], "tail": 0.4}
  ],
  "dropped": [
    {"id": "model", "from": 63.9, "to": 71.4, "text": "the sentence as said", "why": "said twice; the second take is kept"}
  ],
  "keptOnRequest": []
}
```

- `segments`: one entry per part of this speaker, with the part's `id` from `video.json`. `keep` is a list
  of `[from, to]` in seconds of the recording: from the start of the first word kept to the end of the last.
  Several stretches are joined in the order given.
- `tighten`: pauses inside kept speech longer than `longerThan` seconds are shortened to `to` seconds.
  0.6 and 0.36 keep a natural rhythm; leave it out to keep every pause as recorded.
- `tail`: extra seconds kept after the last word of a part, when the picture needs a moment to end.
- `dropped`: every sentence you took out, with its text and the reason. This is the record the user reads.
- `keptOnRequest`: sentences you proposed to take out and the user decided to keep, with their words, in
  the form of `dropped` (`id`, `from`, `to`, `text`, `why`). The length analysis lists them, so that nobody
  proposes them a second time without knowing.

You give word times, which are good to about a fifth of a second. `cut.py` moves every edge into the pause
next to it, so no word is clipped, and onto the frame grid, so picture and sound of a piece have the same
length. Run `python3 $S/cut.py <id> -v` to see where each edge went.

## How to read a recording

1. **Find the parts.** People record their parts in order and pause between them. Match each part to its
   stretch by content, using the script if there is one. A speaker who covers two parts in one breath still
   gives you a sentence boundary to split on.
2. **Take the last good take.** When a sentence is started twice, keep the complete one, normally the later.
   Cut from the start of the abandoned attempt to the start of the good one.
3. **Remove what is not presentation**: "okay, starting", "sorry, again", coughs, reading the part's
   heading aloud, a long search for a word that ends in a restart.
4. **Leave the speaker's own wording alone.** People paraphrase the script, add a sentence, skip one. That
   is their voice and it makes the video sound like a person. A missing scripted sentence is not an error to
   repair; report it if it matters.
5. **Propose, do not decide, when a sentence is wrong.** If a speaker says something the project
   contradicts, or something that weakens the presentation, you may leave it out of your first cut, but list
   it in `dropped` with the reason and tell the user at once. Put it back the moment they say so, and move
   it to `keptOnRequest`. Never take the same sentence out again.
6. **Check the join.** After `cut.py`, the sentence before a cut and the sentence after it must follow each
   other in sense and in tone. A cut in the middle of a rising sentence is heard.

## When the transcript is not enough

- **Words placed in the pause before them.** The recogniser sometimes starts a word a few tenths of a second
  early, inside the silence before it. `cut.py` and the planner correct for this with the sound level, so
  give the times as the transcript has them.
- **Words that are not what was said.** A recogniser leaves a stretch empty after a long hesitation, and it
  can lose whole sentences, most often at the very beginning of a recording, and write a sentence nobody
  said in their place ("Thanks for watching" in the language of the speech is the classic). Nothing in its
  result shows it. So `transcribe.py` holds the words against the level of the recording and prints a
  `CHECK` line for sound without a word, for a line with far too few words for its length, and for the
  sentences recognisers are known to invent. Go through every one of them: most are a breath or a hesitation,
  and one of them may be the speaker's opening.
- **Recognising a stretch again**, for such a place or to know exactly what is said next to a cut:
  `$PY $S/respan.py <id> <from> <to>`. It replaces the words of that stretch in `words.json` and writes the
  lines of `transcript.txt` again from them, and it prints the `CHECK` lines that remain. After that,
  `transcribe.py` refuses to run over the corrected words unless it is given `--again`.
- **A name spelled differently each time**: add it to `hints` in `video.json` and transcribe again before
  writing marks, because marks find their moment by the words as the transcript spells them.
- **Listening yourself.** You cannot hear the file, but you can check a suspicion by cutting a few seconds
  out and recognising them (`respan.py`), or by looking at the sound level around an edge in `cut.py -v`.
  What you cannot check that way (a distorted voice, a hard join between two clips) goes into your report as
  a point for the user to listen to.

## What `cut.py` prints

```text
deniz: pause line -45.1 dB, 212 pauses
  intro  planned    25 s  spoken   26.9 s  edited   24.4 s  (1 clips, pauses -2.5 s)
  model  planned    60 s  spoken   81.0 s  edited   63.2 s  (3 clips, pauses -3.9 s)
```

`spoken` is what the part would take unedited, `edited` what it takes in the video. If the edited total is
longer than the video may be, say so and offer the choices (a faster copy with `compose.py fit`, or sentences
the user names). Do not shorten by cutting content on your own.
