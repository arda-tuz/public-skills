# The talk as a video

Read this when the talk is, or may be, delivered as a video: at intake for the few extra questions, and in
every run in which `notes/intake.md` says `Presentation delivery: video`.

In this delivery the presenters do not present and do not record their screens. Each of them reads their own
parts to a webcam, once. The video is then built from those recordings by the `ai-video-presentation` skill:
the right slide or the running demo on screen for every sentence, the presenter's webcam with it, one sound
level, and the finished file measured against its plan.

## Who does what

| This skill | `ai-video-presentation` |
|---|---|
| the deck, the run of show and the spoken text | finds the parts in each recording and cuts slips and dead air |
| the study documents, with the script as a reading text and a page on how to record | puts every part under its slide, or under the demo performed on the presenter's words |
| the demo, tested, with its runbook | adds the webcam, levels the voices, measures the file |
| the folder that is handed over | brings the video to a wanted length, under its own rules |

Invoke that skill and follow it, the way the deck is built with `slides`. Do not copy its steps here, and do
not assemble a video by hand with other tools when it is missing (see "When the skill is not installed").

## Two runs

A video needs recordings, and recordings need the reading text. So the work comes in two runs.

1. **The first run** produces everything this skill always produces, in the same order, plus the folder that
   is handed over. It ends by telling the user what each presenter has to record and where the files go. That
   is a planned stop, not a blocker.
2. **The second run** starts when the user says the recordings are there, or when they lie in `video/raw/`.
   Read `notes/` first, check the recordings against the members of the run of show, then invoke
   `ai-video-presentation` on `deliverables/video/`.

A good habit to offer the user in the summary of the first run: one presenter records first, or a single
presenter records the first minute of the text. That pilot shows the real speaking pace and whether picture
and sound of the recordings are usable, before everything has been recorded. When the pilot shows another pace
than the plan, tell the user what the talk would then take, and let them choose between a shorter text (the
parts that change get new script pages; ids stay) and the longer talk.

## At intake

Ask in the one intake round, together with everything else (`intake.md`):

- what `ai-video-presentation` needs from the user and this skill does not already know. Read the section of
  its `SKILL.md` that begins "What to get from the user" for the present list. Today that is mainly the style
  of the video (offer the default that section names) and, for a demo, how it is signed in and whether a real
  run costs money or cannot be repeated. A real run that costs money needs the user's approval here
  (the item "Approvals" in `intake.md`);
- who collects the recordings and puts them in `video/raw/`.

A demo in a video is performed in a browser page: that is what `ai-video-presentation` drives. When the
project's demo runs somewhere else (a terminal, a notebook, a desktop program), a video cannot show it
running. Say so when you offer the choice. If the user still wants a video, the demo is shown on slides made
from the screenshots of the evidence step, and that is settled before the deck is built: those slides are part
of the deck, and the run of show has slide parts in their place, in either delivery. Asked for after the
documents exist, this is not a switch of delivery. It changes the deck and the programme, so say what it
changes before doing it.

The answer to "live or video" is not known while the questions are written, so mark these as asked only for a
video.

Do not ask for what this skill produces itself: the deck, the programme, the text and the language.

## What is handed over

`deliverables/video/` is the folder of the video. In the first run, write two things into it and nothing else:

- **`video.json`**, the project file of `ai-video-presentation`. It starts as a copy of the whole of
  `notes/run-of-show.json`, `show` and `limit` included: that skill uses the same names and leaves alone what
  it does not know. Then:
  - `deck` points at the deck's PDF from inside this folder (`../presentation.pdf`);
  - `output` is `presentation`, so the video is `video/out/presentation-<style>.mp4`;
  - `style`, and for a demo the address of the running application, as that skill's description of its project
    file asks for them (its `SKILL.md` names the file). Every other field of that file is left to that skill.
- **`raw/`**, empty, for the recordings: one file per presenter, named `<member id>.<extension>`.

Everything else is written by `ai-video-presentation` when it runs (its working folders, what it points at,
the steps of the demo, the rest of the project file). It draws on what this skill already made. Do not copy
any of that into `video/`; say where it is when you invoke that skill:

- **The look**, when the style frames the picture: the deck's colours, fonts and logo, so that the video reads
  as part of the same set.
- **The demo**: the tested runbook. It gives how the application is started and reset, its address, what must
  be on screen at the start, the click path of every demo part, and which step costs money or cannot be
  repeated. Sign-in values are never written down; name the environment variable that holds them.
- **What is pointed at**: the `show` field of every part, and `notes/facts.md`.
- **The limit**: `limit`, which the video must not exceed.

The run of show stays the source. When the order or the text changes later, change `notes/run-of-show.json`
first and bring `video.json` and the study documents up to it.

## While the video is made

- **The video is handed in, so the rules of this skill hold for it**: the authors' voice, real numbers, no
  statement of weaknesses, and nothing on screen or in the sound about how the project or the video was made.
- **The rules of `ai-video-presentation` hold as they stand.** Two meet this skill's rules:
  - The presenters' words are theirs. A sentence a presenter added that breaks a rule above is proposed to
    the user for removal, with the sentence and the reason. It is not removed silently and not kept silently.
  - The video at its own speed always exists. When it is longer than the limit, the user is told the ways to
    reach the limit with their numbers, and nothing is played faster before they know by how much.
- **Presenters depart from the text.** The video follows what was said. The run of show keeps the text as
  planned; name notable departures in the summary instead of rewriting the plan.
- **A demo is performed for real.** Rehearse it for free, and do a run that costs money once, with the
  approval from intake.
- **The recordings and the video are private**, like the study documents. They stay on this computer unless
  the user asks for them to be uploaded or shared.

## When the skill is not installed

The survey before the questions already showed whether `ai-video-presentation` is among the available skills
(`intake.md`). If it is not there:

- still offer the choice, and say that the video itself waits for that skill;
- ask only who collects the recordings; the questions that depend on that skill wait until it is installed;
- write the documents as for any video, the empty `raw/`, and `video.json` as the copy described above with
  `deck` and `output` set. Leave `style` and `demo` out;
- say so in the summary and name what is ready: the documents are complete, and the prepared folder waits.

The user can install the skill and ask again, or switch the delivery to live, which costs one page per
document (`study-documents.md`).

## What the summary says

- **After the first run:** for each presenter the parts to record, the planned time, where the file goes and
  the name it gets; the pace the plan was made with; whether a pilot was suggested.
- **After the second run:** the path of the video, its length against the limit, the result of that skill's
  measurement, and every point it left for the user to judge or decide.

## Switching

The steps of a switch, either way, are in `study-documents.md` under the heading "A switch". For this
delivery they come to:
towards a video, the few questions of "At intake" and the folder of "What is handed over"; away from it,
`video/` and any recordings stay where they are. The run of show, the deck and the script text are never
touched by a switch.
