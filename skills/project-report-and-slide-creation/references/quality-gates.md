# Quality gates before delivery

Run all of them on the final versions. Fix what they find, and run them again after each fix.

## 1. LaTeX is clean, locally and on Overleaf

- **Logs.** No errors, no undefined references or citations, no missing files, and no visible overfull boxes, in
  both `main.log` and the Overleaf log.
- **Template placeholders.** `grep -rn FILLME deliverables/report-*/` prints nothing.
- **Citations against the bibliography.**
  - Every `\cite` key exists in `references.bib`.
  - Every bib entry is cited.
  - BibTeX reports no missing fields that would print as blanks.
- **The Overleaf copy.** The Overleaf PDF has the same page count as the local one, and `olcli diff --name-only`
  is empty.

## 2. Every page is full and nothing overflows

- **Render everything and look.** Render every page of every PDF, then look at all of them; a montage helps you
  see a whole document at once.

  ```bash
  pdftoppm -r 50 -png final-report.pdf /tmp/pages/p
  ```

- **Fix what shows.** Half-empty columns, a float stranded after a section break, an unbalanced last page, text
  running into margins, unreadable figures.
- **Page limit.** A report with a page limit meets it.
- **Figures.** Each figure reads at its printed size, its colors mean the same thing as in the other figures, and
  `notes/figures.md` records why it has its form. When `scientific-figure-making` was used, `notes/evidence.md`
  records its revision.
- **The deck.** Slides have no overflow or overlaps, and the `slides` skill's checks pass.

## 3. The report and deck speak in the authors' voice

- **Search for process words.** Search the report sources (`main.tex`, `sections/`, `tables/`) and the deck,
  speaker notes included:

  ```bash
  grep -rniE 'prompt|agent|\bai\b|generated|the user|provided (document|file)|readme|codebase|repository (shows|contains)|according to the (code|docs)|as requested|this document was' <files>
  ```

  - **Read every hit in context.** "Agent" can be legitimate: an agent can be the subject of the research.
  - **Rewrite** every sentence that narrates how the deliverable was produced, or treats the project's files as
    sources, in the authors' own voice.
- **Search for AI-use statements.** Unless the user explicitly asked for one, no sentence may say that AI tools
  helped build the project or write the deliverable:

  ```bash
  grep -rniE 'assist|claude|chatgpt|copilot|llm|coding agent|disclos|acknowledg' <files>
  ```

  Read every hit in context; a system or a subject under study may legitimately carry these names.
- **Read the abstract, introduction and conclusion once more.** Read them as a reviewer would, and make sure
  nothing in them sounds assembled.
- **Study documents are exempt, the spoken text is not.** Run both searches on the `say` text of
  `notes/run-of-show.json` too, with the words put into the spoken language when that is not English. It is
  said to the audience, and in a video it is the sound of a handed-in file.

## 4. The work is presented with confidence

Run these on the report sources, the deck with its speaker notes, and the `say` text of the run of show. Study
documents are otherwise exempt.

- **No weakness sections.** No heading, paragraph title or slide title may match:

  ```bash
  grep -rniE 'threats? to validity|limitations?|not achieved|negative results?|weakness|shortcoming' <files>
  ```

  Read the hits in running text too. A limit is one clause or one sentence next to the result it qualifies, worded as
  scope, a condition or a next step.
- **No self-criticism.** Read every hit in context, and rewrite a sentence that runs the project or its ideas down:

  ```bash
  grep -rniE 'unfortunately|overstate|no (advantage|superiority|protection)|not (yet )?practical|fails? to|only (a|an) |merely|too (slow|coarse|expensive)|weaker' <files>
  ```

- **Every comparison names its winner.** For each table and figure that sets the project against something else:
  - the text states each point where the project is ahead, with its number;
  - no sentence claims a win the numbers do not show: check the interval or the margin in the fact sheet;
  - the abstract and the conclusion carry the same wins.
- **Numbers sit in tables and figures.** Read the results once more for sentences that list several values. Move such
  a list into a table or a figure, and leave in the text only what the reader should see in it.

## 5. Everything agrees

- **Numbers.** Every number in the deck and study documents appears in the fact sheet and, when there is a
  report, in the report, with the same value and the same rounding. The planned times of the talk are the one
  exception: their source is the run of show.
- **Names and claims.** Component names and terminology are identical everywhere. Interim and final reports differ
  only in scope.
- **Run of show, scripts and the deck.** The checks at the end of `run-of-show.md` pass: every part points at
  the right page of the final deck, the planned times fit the limit, and each script is the `say` text of its
  parts, word for word.
- **Delivery.** Each personal document that has a script ends with the delivery page that matches the line in
  `notes/intake.md`.
  - For a video, `video/video.json` carries the same members, sections and parts as the run of show.
  - After a switch of delivery, the run of show and the deck are the same files as before: compare their
    checksums with the ones taken as the first step of the switch. The script text is then covered by the check
    above, since it is the `say` text word for word.
- **Runbook and cheat sheet.** The demo runbook and cheat sheet match what the demo test actually did.
- **Story mode, when on.** Every deliverable states the spine of `notes/story.md` in the same order and with the same
  numbers: in the abstract and the conclusion, on the first and last content slides, and in the study documents.
  - Outcomes are grouped by category.
  - No category has a "not achieved" part; a limit appears once, inline with the result it qualifies.
  - No deliverable mentions the mode itself.

## 6. Deliver

- **The files.** Put the final files in `deliverables/` under the agreed names.
- **The summary.** Give the user a short summary:
  - each file and its purpose;
  - the Overleaf project, and any setting the user must change by hand, such as the main document;
  - what was run or generated, with its cost if any;
  - how the talk is delivered, and for a video what `video.md` asks the summary to say;
  - whether the research round ran, and how many sources it kept;
  - anything left open, or anything a requirement asked for that the project does not support, including a course
    document's AI-use disclosure requirement, which stays out of the deliverable unless the user asks for it.
