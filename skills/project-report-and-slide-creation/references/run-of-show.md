# The run of show

The run of show is the programme of the talk: every part in order, who speaks it, what is on screen, how long it
takes and what is said. It is one file, `deliverables/notes/run-of-show.json`, and everything about the talk is
made from it:
- the scripts in the personal study documents and the programme table in the general one;
- the demo runbook's place in the talk;
- the video, when the talk is delivered as one (`video.md`).

It is written the same way whether the talk is given live or as a video. That is what lets the user switch
between the two late: the programme, the deck and the spoken text stay as they are, and only the delivery page
of each personal document changes (`study-documents.md`).

Write it when the deck is final, because it points at slide numbers. `assets/run-of-show.example.json` is a
small complete file.

## The file

```json
{
  "title": "Queue Simulator",
  "language": "en",
  "deck": "presentation.pdf",
  "limit": 600,
  "members": [{"id": "deniz", "name": "Deniz Kaya"}, {"id": "robin", "name": "Robin Aydin"}],
  "sections": [{"key": "A", "title": "Problem and model"}, {"key": "B", "title": "Live run"}],
  "parts": [
    {"id": "A1", "who": "deniz", "section": "A", "slide": 1, "seconds": 6,
     "say": "Hello, we are Deniz and Robin. Our project is a queue simulator.",
     "show": "Title slide."},
    {"id": "B1", "who": "robin", "section": "B", "demo": true, "seconds": 25,
     "say": "I upload yesterday's arrivals and start the run.",
     "show": "Upload page: choose the sample file, press Run all."}
  ]
}
```

| Field | Meaning |
|---|---|
| `title` | The title of the talk. |
| `language` | The language that is spoken, as a two-letter code (`en`, `tr`, `de`). It can differ from the deck's. |
| `deck` | The deck as a PDF, as a path from `deliverables/`: normally `presentation.pdf`. |
| `limit` | Seconds the talk may take. Left out when there is no limit: the rules about the limit below then do not apply, and the summary says how long the plan is. |
| `members` | The presenters. `id` is a short lower-case name (letters, digits, `-` and `_`); `name` is the full name. |
| `sections` | Optional. The few sections of the talk, each with a `key` and a `title`, in the deck's order. |
| `parts` | The programme, in order. See below. |

A part:

| Field | Meaning |
|---|---|
| `id` | Short and unique. The section key and a number work well (`A1`, `A2`, `B1`); a slide that is spoken in two steps or by two people gets `A4a` and `A4b`. |
| `who` | The `id` of the presenter. |
| `section` | The `key` of its section, when the talk has sections. |
| `slide` | The page of the deck's PDF, counted from 1. Or `"demo": true` for a stretch of the live demo instead. |
| `seconds` | The planned time of the part. |
| `say` | What is said, in the spoken language, as complete sentences. What stands in parentheses is a reading aid, such as the English original of a term: it is not said and not counted. |
| `show` | What the audience looks at while it is said: what to point at on the slide, or what is done in the demo. |

These names are also the ones the `ai-video-presentation` skill uses in its project file, so the same programme
serves a video without being rewritten. This file does not depend on that skill.

## Writing it

**A part is one presenter on one slide, or one stretch of the demo.** A change of presenter or of slide starts a
new part. Keep parts short enough to rehearse and to repeat: mostly 15 to 60 seconds.

**Ids are stable.** Once the study documents have gone out, a part keeps its id. Scripts, recordings and the
video's cuts all refer to it. Add `A4c` rather than renumbering.

**The text is written to be said.** It must work in both deliveries: a presenter can adapt it on stage, and a
reader can read it aloud as it stands.
- Short sentences, one idea each, in the order the slide shows things.
- Numbers the way they are spoken, with the unit. A table is on the slide; the text names the one or two values
  that matter.
- One name per thing, the same as on the slides and in the report.
- Hand-overs are part of the text ("... and Robin shows it running.").
- No stage directions inside `say`. What to point at or click goes in `show`.

**The spoken text follows the rules of the handed-in deliverables.** The study documents are private, but this
text is said to the audience, and in a video it is the sound of a file that is handed in. So `say` speaks in
the authors' voice, every number in it comes from the fact sheet, it lists no weaknesses, and it says nothing
about how the project or the talk was made (`SKILL.md`, "Rules that hold in every run").

**Fit the limit by counting, and leave room.** People add words when they speak and almost never drop any, so
a text that fits exactly on paper runs over.
- Count the words of `say` per part and turn them into `seconds` with a speaking pace.
- Use the presenter's own pace where a recording or a timed reading of them exists. Without one, use the
  planning pace in `settings.md`. Say in the summary which pace you used.
- A demo part gets the longer of two times: the time its text needs, and the time the screen needs for what
  is shown in it, measured when you ran the demo (a wait for a result included). Never a guess.
- Plan the whole programme at the share of the limit that `settings.md` gives.
- When it does not fit, shorten the text or drop a point. Never plan to speak faster.
- The planned times belong to the talk, not to the project: they live here and need no entry in the fact sheet.

**The demo sits in the programme like any other part.** Its `show` names what is done in that stretch; the
click-by-click detail lives in the demo runbook. Plan the demo so that something is on screen while a slow
step works, for example a result prepared earlier.

## What is made from it

- **The general study document** shows the programme as a table: part, presenter, slide number and title (or
  "demo"), planned time and running time.
- **Each personal document** carries its owner's parts as the script, in order (`study-documents.md`).
- **The deck** is not changed by it. If the deck changes later, bring the `slide` numbers up to date and check
  the titles the scripts quote.

## Check it

- Every `who` is a member, every `section` exists, every id is unique, and every part has `say` and `seconds`.
- Every `slide` is a page of the final deck's PDF, and the slide shows what `say` talks about.
- When there is a limit, the planned seconds add up to no more than the share of it that `settings.md` gives.
- The script in each study document is the `say` text of its parts, word for word.
