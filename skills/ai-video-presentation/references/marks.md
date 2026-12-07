# What happens on screen: marks.py

`marks.py` in the folder of the video holds two dictionaries, both keyed by part id.

- `SLIDES`: guided style only. What is framed or pointed at on a slide, and at which spoken words.
- `DEMO`: both styles. What the operator does in the running application, and at which spoken words.

Every entry is tied to **words the speaker says**, written the way `transcript.txt` spells them (`words.json`
has the same words one by one). The planner
finds the second of those words in the recording, moves it into the time of the cut video, and makes the
pointer arrive a little before. `"@start"` and `"@end"` stand for the beginning and the end of the part.
Words that are said twice in a part need more words around them, or `"nth": 1` for the second time.
`assets/marks.example.py` is a small complete file.

## SLIDES (guided)

```python
SLIDES = {
    "intro": [
        ("three stages", "Parse, match, rank"),                          # frame these words of the slide
        ("the matcher", (836, 128, 696, 614), {"tip": "t"}),             # frame a rectangle: a large diagram part
        ("two numbers", ["Recall 0.91", "Precision 0.88"]),              # several places joined in one frame
        ("the second row", ("Scoring", 1)),                               # the second "Scoring" on the slide
        ("row by row", "Recall 0.91", {"do": "point", "tip": "r"}),       # the pointer alone, no frame
    ],
}
```

Each entry is `(words said, place[, options])`.

- **Place** is words of the slide (found in the deck's PDF, so spell them as the slide does), a rectangle
  `(x, y, width, height)` on the 1600 x 900 slide picture, or a list of both, which is joined into one frame.
  `(words, n)` takes the n-th occurrence on the slide, counting from 0.
- The PDF knows only the words of text boxes. For anything inside a picture or diagram give a rectangle;
  `python3 $S/gridsheet.py <slide> [x0 y0 x1 y1]` draws the slide with a coordinate grid to read it off
  (`work/sheets/grid-<slide>.png`).
- **Options**: `nth` (which occurrence of the words said), `hold` (seconds the frame stays; by default until
  the next one has arrived, at most 5), `pad` (distance between frame and target, default 8 and less where a
  neighbouring line is close), `tip` (where the pointer rests: `bl` below the left end, `br`, `r` beside the
  right end, `t` inside the top left, `c` centre), `do: "point"` (pointer only), `still: True` (frame only),
  `lead` (seconds before the word, default 0.3). The pointer is large: `t` suits a big area, and on a small
  box or a single line it covers the text, so let it rest outside (`bl`, `br`, `r`). Where every resting
  place would cover a neighbouring line, use `still`.

`scenes.py` checks the entries and stops with the reason: words not said, said twice, not on the slide, two
marks less than 0.9 s apart (the pointer cannot make both), a mark too close to the end of the part. It
prints `CHECK` for a frame whose line would run through neighbouring words: tighten `pad` or frame the whole
line. Then run it with `--sheets` and look at every `marks-<part>.png`.

What reads as made by a person:

- Mark the thing at the moment it is named, not the whole slide at the start.
- Frame what belongs together as one: a table row on its cell borders (`pad: 2`), a card just outside its
  own border (`pad: 3`), a term on its words.
- Walking down the rows of a table that is already framed, move only the pointer (`do: "point"`,
  `tip: "r"`), resting beside the row and not on its numbers.
- Let the pointer rest between marks. A part with a mark every second is noise.

Keep small shared options as constants at the top of the file (`LINE = {"pad": 2, "tip": "r"}`) so the same
kind of thing is always marked the same way.

## DEMO (both styles)

```python
ROW = "[data-testid=row-{new}]"
DEMO = {
    "run": [
        ("upload a file", {"do": "click", "role": "link", "name": "Upload"}, {"shift": 0.5}),
        ("this sample", {"do": "choose", "role": "button", "name": "Browse files", "file": "sample"}),
        ("search for", {"do": "type", "css": "input[name=q]", "value": "invoice 2031", "enter": True}),
        ("the status column", {"do": "mark", "css": ROW + " td.status", "hold": 3.0}),
        ("start the run", {"do": "click", "role": "button", "name": {"re": "^Run all"}, "live": True}),
    ],
    "result": [
        ("@start", {"do": "gate", "until": [{"text": "Run finished"}]}),
        ("the new row", {"do": "mark", "css": ROW}),
        ("further down", {"do": "scroll", "heading": "^Details", "above": 160}),
    ],
}
```

Each entry is `(words said, step[, options])`. Options: `shift` (seconds after the words; negative: before),
`lead` (seconds before the words, for `mark` and `point`; default 0.3), `nth`.

A step with `"only": "plain"` or `"only": "guided"` exists in that style alone.

### Finding an element

| In the step | Finds |
|---|---|
| `"role": "button", "name": "Save"` | by accessible role and exact name; `"name": {"re": "^Import \\d+"}` for a pattern |
| `"text": "Run finished"` / `"textRe": "^Now: "` | by visible text, exact or pattern |
| `"css": "tbody tr", "hasText": "sample.pdf"` | by selector, optionally containing a text |
| `"nth": 2` | the third match instead of the first |
| `"all": True` | every match, joined into one box |
| `"ancestor": "tr"` | the nearest enclosing element of that kind |
| `"tight": True` | the box of the words, not of their element (default for `text` and `textRe`) |
| `"rect": [x, y, w, h]` / `"xy": [x, y]` | a place in the window, when nothing can be named |

Prefer roles and visible text: they survive a redesign and say what a person would look for. `{name}` in a
step is filled from `demo.vars`.

### Steps

| `do` | What happens | Fields |
|---|---|---|
| `click` | the pointer travels to the element and presses | `"live": True` marks a press that starts something costly or unrepeatable: a rehearsal only moves the pointer there |
| `choose` | presses a button that opens a file dialog and gives it a file | `file`: a name from `demo.files`, or a path |
| `type` | clicks into the field, then types key by key | `value`, or `env` naming an environment variable (for sign-in; the value is never written down); `clear`, `enter` |
| `mark` | guided: pointer and frame. plain: the pointer goes to the same place | `hold` (seconds the frame stays, 3.2), `pad`, `tip`, `still` |
| `point` | the pointer alone; it rests on the middle of the element unless `tip` names another place | `tip`, `pad` |
| `scroll` | glides the page | `heading` (pattern of a heading to bring up), or an element, or `by` / `to` in pixels; `above` (room left above it), `ms` |
| `key` | presses a key | `key`, as in `"Escape"`, `"Control+K"` |
| `back` | the browser's back | |
| `gate` | waits until the page shows a result | `until`: list of elements that must be visible; `timeout` seconds (150) |
| `clear` | guided: removes the frames at once | |
| `waitText` | waits for a text (for `pre` steps) | `re`, `timeout` |
| `pause` | waits (for `pre` steps) | `s` |

### Meeting a result the voice talks about

A recorded voice cannot wait for a slow service. Put a `gate` at `"@start"` of the first part that talks
about the result. If the result is already there, nothing happens. If it is not, the picture holds until it
is, and the video gains a short stretch in which the next speaker is seen waiting silently; everything after
moves by the same time. The log of the capture records the delay. Arrange the run so that the speakers have
something to show while the service works (an earlier prepared result, for example); then the gate usually
adds nothing.

If the result arrives earlier than the voice expects, the screen simply shows it early. Say so in your
report; do not repeat a paid run to change it.

### Rehearsal and real run

`scenes.py --dry` then `capture.mjs ... --dry`: every step is performed except presses marked `live`, and a
`gate` does not wait. The two switches do different things: the one on `scenes.py` plans a rehearsal, and
the one on `capture.mjs` is what holds a `live` press back. A capture without it presses, whatever the plan
says. From the first `gate` on, `demo.dryVars` replace `demo.vars`, so later steps can point
at a prepared result. Steps about things that exist only during a real run (a progress line) are reported as
`MISSED` in a rehearsal; that is expected. Everything else must land.

Before the real run put the application back into its starting state (the rehearsal has clicked through
it), plan again without `--dry`, capture once, then stop the application and remove any test sign-in value
you made. Each style has its own capture of the demonstration, and so has a named cut that changes the
demonstration's parts: every one of them is a real run. Count them before the first one when a run costs
money, and tell the user the number.

### Plain style

Write the same steps. A `mark` becomes a pointer move that rests just below the left end of the element, the
way a presenter points with the mouse; give `tip` where another place reads better. `still` marks and `clear`
steps are left out.

The webcam lies over a corner of the page, so something the operator clicks can be under it. The capture
prints `UNDER THE WEBCAM` with the steps whose pointer came to rest there, in a rehearsal already, and
`verify.py` fails them. Do what a presenter would: scroll first, so that the button comes out from under the
box, with a step for this style alone a second or two before the click:

```python
("the prepared one", {"do": "scroll", "by": 260, "ms": 600, "only": "plain"}, {"shift": -1.7}),
("the prepared one", {"do": "click", "role": "link", "name": "Explain"}),
```

For a `mark` another `tip` is often enough. A page can be taller in the real run than in the rehearsal (a
progress panel that only a real run opens pushes everything down): look at the real capture's line too.
