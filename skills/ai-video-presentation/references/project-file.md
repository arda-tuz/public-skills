# video.json

One file describes the video. Paths in it are read from the folder of the video unless they start with `/`.
`assets/video.example.json` is a complete small example.

A run of show written by another skill (for example `notes/run-of-show.json` of
`project-report-and-slide-creation`) uses the same names for `title`, `language`, `members`, `sections` and
`parts`, so `video.json` can start as a copy of it. Fields the scripts do not know are left alone: `show`
(what is on screen while a part is said) is worth reading when you write the marks, and `limit` is the length
the video should not exceed.

## The least a video needs

```json
{
  "title": "Queue Simulator",
  "output": "queue-demo",
  "style": "plain",
  "language": "en",
  "deck": "slides.pdf",
  "members": [{"id": "deniz", "name": "Deniz Kaya"}],
  "parts": [
    {"id": "intro", "who": "deniz", "slide": 1},
    {"id": "model", "who": "deniz", "slide": 2},
    {"id": "run",   "who": "deniz", "demo": true}
  ],
  "demo": {"base": "http://localhost:8080"}
}
```

`demo` is needed because one part is a demonstration; a video of slides alone has none.

## Fields

| Field | Meaning |
|---|---|
| `title` | Name of the video. `guided` shows it at the top of the column beside the picture. |
| `byline`, `subtitle` | `guided`: a short text beside the title, and a line under it. Optional. |
| `output` | Stem of the output file: `out/<output>-<style>.mp4`. Default `video`. |
| `style` | `guided` or `plain`: the style the scripts use when `--style` is not given. Write the one the user chose; left out, the scripts take `guided`. |
| `language` | Language of the speech as a two-letter code (`en`, `tr`, `de`). Default `en`. |
| `model` | Speech recognition model. Default `large-v3`. Any faster-whisper model name works; the large one is worth it because every time in the video comes from its word times. |
| `hints` | A sentence of names and terms the speakers use (product names, class names, abbreviations), so the recogniser spells them the way the slides do. Marks are found by spelling, so this saves work. |
| `deck` | The slides as a PDF. Needed when any part has `slide`. |
| `members` | The speakers, in the order `guided` lists them. See below. |
| `sections` | Optional. `[{"key": "A", "title": "Problem and solution"}]`. `guided` lists them and shows them on the progress track. Without it the video is one section named after the title. |
| `parts` | The run of show, in order. See below. |
| `labels` | `guided`: the small headings of the frame, `{"team": "Speakers", "sections": "Sections", "speaking": "Speaking", "part": "Part"}`. Change them to the language of the slides. |
| `theme` | `guided`: colours, fonts and logo of the frame. See below. |
| `plain` | Settings of the plain style. See below. |
| `demo` | The demonstration. Needed when any part has `demo: true`. See below. |
| `cuts` | Optional. Parts that a named shorter cut leaves out as a whole: `{"short": {"without": ["A2"]}}`. Only read when `VIDEO_CUT` names that cut (`references/length.md`). |

### members

```json
{"id": "deniz", "name": "Deniz Kaya", "recording": "raw/deniz.mov", "crop": [190, 190, 1200, 675]}
```

- `id`: lower-case letters, digits, `-` or `_`. Names the speaker's folder `work/<id>/` and the argument of the per-speaker scripts.
- `name`: as shown in the video.
- `recording`: the file. Without it the one file `raw/<id>.*` is taken.
- `crop`: `[x, y, width, height]` in the pixels of the recording, 16:9: the piece of the webcam picture that is shown. Without it the largest 16:9 piece around the middle is taken. Set it when the face is small or off-centre: in a box 300 pixels wide a face should fill about half the height. Take a frame of `work/<id>/norm.mkv`, look at it, choose the rectangle, and look at the result.

### parts

```json
{"id": "B1", "who": "deniz", "section": "B", "slide": 6, "seconds": 40, "say": "the scripted text of the part"}
{"id": "B2", "who": "deniz", "section": "B", "demo": true}
```

- `id`: your name for the part. Used in `edl.json`, `marks.py`, in file names and in every message.
- `who`: the `id` of the speaker.
- `slide`: page of the deck shown during the part, or `"demo": true` for a part of the demonstration. Consecutive demo parts form one continuous run of the application, also across speakers.
- `section`: a `key` of `sections`, when the video has sections.
- `seconds`, `say`: planned length and scripted text, when there is a script. Only used to report planned against spoken. Text in parentheses in `say` is a reading aid and is not counted as spoken.
- `webcam`: plain style only: a corner (`tl`, `tr`, `bl`, `br`) for this part alone, when the usual corner would hide what the part is about.

Split a long stretch on one slide into several parts when different speakers take turns, or when you want to
be able to change one piece without rendering the rest.

### theme (guided)

```json
"theme": {
  "canvas": "#F6F7FB", "sheet": "#FFFFFF", "subtle": "#EDEFF5", "hairline": "#E3E6EE",
  "text": "#14142B", "second": "#3F4254", "dim": "#6B7080",
  "accent": "#5448E0", "accentText": "#4338CA", "wash": "#EEF0FF", "accentSoft": "#C9CCFA",
  "fontRegular": "/usr/share/fonts/truetype/lato/Lato-Regular.ttf",
  "fontBold": "/usr/share/fonts/truetype/lato/Lato-Bold.ttf",
  "logo": "logo.png"
}
```

Every key is optional; a quiet light blue frame is the default. Take the values from the project itself (its
stylesheet, its deck) rather than inventing them: the frame should look like it belongs to the slides beside
it. `canvas` is the background, `sheet` the cards on it, `accent` the one strong colour (active speaker and
section, progress), `wash` the faint fill behind the active line. `logo` is a square picture; leave it out
when the project has none. The colour of the marks is fixed (a marker orange), because the check of the
finished video looks for exactly that colour.

### plain

```json
"plain": {"webcam": {"corner": "auto", "width": 320, "margin": 20, "nameTag": false}, "pointer": 1.6}
```

- `corner`: `auto` (the corner where the box covers the fewest words of the slides), or `tl`, `tr`, `bl`, `br`.
- `width`: of the webcam box in the 1920 wide frame; the height follows at 16:9.
- `margin`: distance from the edges of the frame.
- `nameTag`: a small plate with the speaker's name in the box, as a video call shows it. Off by default, because a live screen recording has none; turn it on for a group when viewers do not know the faces.
- `pointer`: size of the mouse pointer, 1 being what a desktop draws on a screen of the size of the frame.

### demo

```json
"demo": {
  "base": "http://localhost:8080",
  "start": "/orders",
  "pointer": [900, 610],
  "viewport": [1600, 900],
  "storage": [{"where": "session", "key": "app.token", "env": "APP_TOKEN"}],
  "watch": {"imported": "\\d+ imported", "finished": "Run finished"},
  "progress": "Now: [^\\n]*",
  "vars": {"new": "5"}, "dryVars": {"new": "2"},
  "files": {"sample": "../data/sample.pdf"},
  "pre": []
}
```

- `base`: address of the running application. Starting and stopping it is the project's own business; keep
  the commands in a small script in the folder of the video (`assets/demo.example.sh`), so a later run can
  repeat them and put the data back.
- `start`: the page the demonstration opens on (`/` when left out). `pointer`: where the mouse lies at the
  beginning (a little right of the middle of the page when left out).
- `viewport`: size of the page in its own pixels, 16:9. 1600 x 900 reads well in both styles.
- `storage`: values the application expects in the browser's session or local storage to be signed in. Each
  names an environment variable; the value is read when the capture starts and is written nowhere. For a
  sign-in form use a `type` step with `env` in `pre` instead (`references/marks.md`).
- `pre`: steps done after opening the page and before the clock starts. Not recorded.
- `watch`: texts to notice on the page, as patterns; the capture log records the second each first appears.
  Use it for the moments the voice depends on ("the result is there").
- `progress`: a pattern whose changing text is written to the log each time it changes.
- `vars`: values filled into `{name}` in the steps of `marks.py`. `dryVars`: the values used instead in a
  rehearsal from the first `gate` on, when the real result does not exist and a prepared one stands in.
- `files`: names for files a `choose` step uploads.
