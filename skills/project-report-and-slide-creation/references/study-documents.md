# Study documents

A reader who knows nothing about the project should be able to learn it from these documents alone. That means
they can:
- understand what was built and why;
- present their part with confidence;
- run the demo from start to finish;
- answer the instructor's questions.

These documents are private preparation material, so the voice rule does not apply. Point at files, functions,
commands and logs whenever that helps the reader.

When story mode is on, every document uses the categories of `notes/story.md`, in the deck's order, and groups the likely questions by category.

## The general primer, shared by the whole team

It covers the entire project, independent of who did what, so every member also understands the parts they did
not build. Detail belongs in the personal documents; this one gives the full picture clearly.

- **The big picture first.** What problem, for whom, what the system does, and the one-paragraph story of the
  project.
- **Then the parts, grouped.** Sort the methods and main ideas into a few families, such as data, models,
  evaluation and serving, or whatever fits. For each family explain what it does, why it was chosen, how it
  works in plain words, and where it lives in the code.
- **Pictures.** An architecture diagram, a data or request flow, and small diagrams for any idea that is easier
  seen than read.
- **Results and how to read them.** The key numbers to remember, what they mean and what they do not mean, and
  the limitations.
  - The handed-in report and deck show limits only as short inline notes (the rules in `SKILL.md`). The study
    documents are where every limitation, every comparison the project does not win and every open question is
    written out in full, each with an answer the presenter can give.
- **A map of the deliverables.** Which report section and which slides cover which part.
- **The programme of the talk.** The run of show as a table (`run-of-show.md`): part, presenter, slide number
  and title or "demo", planned time and running time. It is the same table for a live talk and for a video.
- **A glossary of the project's terms,** each with its English original. The handed-in report and deck usually
  use the English terms, so the reader must know both.

## A personal document per member

Each member gets the sections the user chose for them, and members can differ. One may get the demo runbook and
another not. The cheat sheet is chosen the same way but is a file of its own.

- **Study of their own part.** Deeper than the primer, but still in plain language:
  - the design decisions, the alternatives and why they were rejected;
  - how the part connects to the rest of the system;
  - where it lives in the code;
  - the numbers to know by heart.
- **Presentation script.** The owner's parts of the run of show (`run-of-show.md`), in order, keyed to the
  final deck's slide numbers and titles. For each part:
  - its id, the slide number and title or "demo", the planned time and the running time of the talk;
  - what to say: the `say` text, word for word, as natural sentences;
  - what is on screen and what to point at (`show`);
  - for a team talk, who speaks before and who speaks after.

  The script is the same for a live talk and for a video. It is a text to follow closely, not to recite: a
  presenter may put a sentence in their own words, on stage or to a webcam, as long as the facts, the numbers
  and the names stay.
- **Demo runbook**, for whoever runs the demo, or in a video speaks over it. It is the same in both
  deliveries, and for a video it is what the demo is performed from:
  - prerequisites, setup and start commands, URLs and ports;
  - how it is signed in. Name where the value comes from (a file, an environment variable), never the value;
  - what must be on screen at the start, and how to reset for another run;
  - the click-by-click path, grouped by the demo parts of the run of show, with what to show and say at each
    step, how long the screen takes, and screenshots of the expected screens;
  - which step costs money or cannot be repeated;
  - what to do when a step fails.
- **Demo cheat sheet.** One or two printable pages: only the commands, URLs and steps, in order, for use during
  the demo itself. It is a file of its own (`settings.md` names it), so that it can be printed alone.
- **Likely questions with answers.** The questions an instructor would ask about this part and about the project
  as a whole: design choices, alternatives, evaluation validity, numbers, limitations, "what if" questions. Each
  answer is short, accurate and consistent with the report.
- **Delivery page.** The one section that depends on how the talk is delivered (see the next heading). It comes
  last, and every personal document that has a script has it.

## Live or video: the one page that differs

Every section above reads the same in both deliveries, so that switching costs little. The delivery page is the
exception. It is the last section of every personal document that has a script, starting on a page of its own,
and it is the only part of a document a switch rewrites.

**Live: "On the day".**
- who advances the slides, and the sentence at which each hand-over happens. Without an answer from the user,
  every presenter advances their own slides;
- the running time at the start of each section, to check the pace against;
- who runs the demo, what is prepared before the talk starts, and what to say and show if a step fails;
- how questions are taken. Without an answer, at the end.

**Video: "How to record".**
- One recording per presenter: webcam picture and voice only, all of their parts in one take, in the order of
  their script. No screen recording and no slides on screen.
- Before: a quiet room, light on the face, the camera at eye height, head and shoulders in the picture,
  landscape, notifications off. Record ten seconds and listen to them first.
- While recording:
  - read each part as written, or in your own words where that comes more naturally; keep the facts, the
    numbers and the names. The video follows what is actually said;
  - leave about two seconds of silence between parts, and do not read ids, headings or slide numbers aloud;
  - after a slip, stop, breathe and say the whole sentence again. Do not stop the recording;
  - in demo parts keep an even pace: the screen is performed to match the voice afterwards.
- After: the file keeps its quality (send it as a file, not through a chat that compresses video), is named
  `<member id>.<extension>`, and goes to `deliverables/video/raw/` or to the person who collects the files.
- The planned time of each part is in the script; aim at it.

**Nothing else in the documents follows the delivery.** The run of show, the deck, the script, the runbook, the
cheat sheet and the likely questions are made as the user chose them at intake, in either delivery. A video has
one thing more: the folder `deliverables/video/`, prepared for the `ai-video-presentation` skill (`video.md`).

### A switch

When the user changes the delivery after the documents exist, do exactly this:
1. Take the checksums of `notes/run-of-show.json` and of the deck's files, for the check afterwards
   (`quality-gates.md`).
2. Set the line in `notes/intake.md`, and add a dated note of the switch under the answers there.
3. Replace the delivery page of every personal document that has one with the page of the new delivery. The
   general document and every other section stay as they are.
4. Live to video: ask the few video questions (`video.md`, "At intake") and prepare `deliverables/video/`.
   Video to live: leave `deliverables/video/` and any recordings where they are, so the user can switch back.
5. Add or remove no other section and no other file.
6. In the summary say what changed (the line, the delivery pages and, towards a video, the new `video/`) and
   what did not (the run of show, the deck, the script). After a switch to a video, add what `video.md` asks of
   the summary of a first run: what each presenter records, and where the files go.

## Test the demo before writing about it

This comes before the run of show, which needs the times. Draft the steps of the demo, then run it yourself from
a clean state, following the draft word for word. Use a browser automation tool for a web interface, and capture
the screenshots for the runbook as you go (they are evidence of this run, so they go under
`deliverables/evidence/`). Time each step while you are there: the run of show needs how long the screen takes.
Fix every step that does not work as written, and write the runbook from the steps that worked. A runbook that
fails on stage is worse than none.

## Format

- **Language.** Use the language agreed at intake. Without an instruction it is Turkish, with the term rule from
  `settings.md`: the original English term in parentheses right after every technical term, and the English form
  of borrowed jargon.
- **Output.** A polished PDF per document.
- **Toolchain.** A LaTeX article, or HTML with print CSS rendered by headless Chrome, both work well. Pick one and
  use it for every study document, so they look like a set.
- **Visuals and pages.** Diagrams are vector graphics. Check every page visually, with the same "no wasted space"
  standard as the report.
- **Order of work.** Write these documents last, after the demo test and the run of show, so the script matches
  the final slides, the runbook matches what the demo did, and the numbers match the final report.
