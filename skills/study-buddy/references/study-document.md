# Writing a study document

For a study book, guide, summary, formula sheet, flashcards or a study page. The principles hold at every size; the method scales down: a one-page sheet needs the vision and the gates, not chapters and subagents.

## 1. Vision first

Read `kb/vision.md` (setup creates it with the default vision). When the user has just described what they want, update it before anything else: their intent in their words, dated, under "Bu derse özel", and edit the lines above it when the intent changes them. Every agent that touches the document reads it first; it outranks older lines of `kb/preferences.md`. A brief that only lists rules produces a document that obeys the rules; a brief that starts from the vision produces the document the user meant.

## 2. Decide the content from the exam

Work from `kb/exam-analysis.md`: how the instructor builds an exam (how many questions, which types, in which order, how much repeats). That pattern is the document's skeleton.

In:
- Every past question in scope (exams, homework, review questions), each with a complete solution. An example or question whose source has no solution gets one; solutions are detailed without padding.
- What solving them needs: the idea, the recipe, and the small rules and exceptions that decide marks (which row is dropped, when a formula does not apply), each taught where it belongs with its reason. This includes details that appear only in a past question and nowhere in the notes. A question type is taught whole: the branches its past data never triggered (an even n when every past n was odd, a tie, an empty row) belong to it, because the next exam changes the data.
- The instructor's worked examples for those topics, with the same data, steps and results (a table and its chart together if that is how it was done), told in the document's own voice without naming where they come from.
- Prerequisites the reader lacks, taught inside the document and only as far as the exam needs (e.g. just enough integration), so nothing else has to be opened.
- What the exam paper must show: the expected notation, the wording of a conclusion, what earns the marks.

Out: whatever the vision's test removes. Under "tekrar eder" (`kb/course.md`) a topic never asked that helps solve nothing asked is left out; otherwise it stays with the space its priority deserves. Depth follows the target in `kb/course.md`: sections whose marks are certain are written for zero mistakes, hard sections to their basic recipe. Practice is enough when every asked type has, besides its worked example, at least two questions for the reader to solve ("try it yourself" and past questions count). Then no mock exam is written into the document; where a type has fewer, add questions with new data, as one or two mock exams at the end that mirror the real one.

If the exam hands out a formula sheet, reproduce it exactly, add an "on the sheet / not on the sheet (memorise)" table, and tag formulas throughout the document to match.

## 3. Shape

- State the reading order once, at the start, and write so that it holds: nothing is used before it is taught.
- Each topic follows the same pattern: why and the big picture (with a picture), one recipe, a fully worked example, a "try it yourself" question (a small variation of that example; only its final answer is given, for checking), then the past questions. Deliberate repetition is allowed only in "try it yourself" and in the closing summary pages (formulas, traps).
- Every task with a solution lets the reader try first. The worked example, the "try it yourself" question and the past question each show only the task, and the solution (for "try it yourself", the final answer) starts at the top of the following page, so the eye cannot slide to it while the reader works. The task carries everything needed to solve it: a table that the solution builds from raw data is given in the task in its raw form. A past question also gets room to work on its own page. The extra pages do not matter. Only a few-line illustration that shows how a rule reads and sets the reader no task stays in place.
- Topics are grouped and linked, big picture to detail. A comparison is a table, a process is numbered steps, a distribution or relationship is a drawing. Typeset maths, never raw text.
- White space is fine; cramming is not. Page count is free.

## 4. Writing rules file

For a document with chapters or more than one writer, keep one rules file next to its sources (e.g. `YAZIM-KURALLARI.md`; `assets/book/` has a starting point; a one-page sheet needs none): the reader, the voice, the instructor's terms and notation, banned phrases, the box vocabulary and page pattern, how numbers are rounded and written, which files an agent may touch and how it builds. Rules that the user gave stay in `kb/`; this file is the working contract for whoever writes a chapter.

## 5. Method for a large document

1. The coordinator writes one chapter as the exemplar: voice, boxes, page pattern. Render it and look at it before anyone copies it.
2. One subagent per chapter, each given the vision, the rules file, the exemplar, its own source material and its own build folder. It edits only its own file, verifies its own numbers with a script, renders its pages and looks at them, and reports what it left out and why. Run as many at once as the user allows.
3. The coordinator merges, builds the whole document and runs every gate below. Parallel workspaces are deleted right after the merge.

Later changes fit the existing structure: do not rewrite a document to add something. A revision starts from the newest version and changes only what the request names; when sentences are being rewritten, name the numbers that may change in the brief and treat every other changed number as a defect.

## 6. Traceability lives in `kb/audit/`

The page stays clean because the record is kept elsewhere. One file per document:
- every past question: where it is solved;
- every source item (page, example, rule): where it is taught, or out with the reason;
- slips corrected in a source, and anything added from outside the sources.

Build it with one owner per source (parallel agents for a large course) and make it a full mapping, not a list of gaps: a status and a place for every item. Something an agent inferred rather than read is marked as such.

## 7. Gates before the user sees it

| Gate | How | Passes when |
|---|---|---|
| Numbers | one `tools/verify_<part>.py` per part recomputes every printed number from the raw data and compares it with the text as printed (`from buddy import Check`: `eq`, `ok`, `done`); `python3 tools/buddy.py verify` runs them all | every script passes; printed intermediate values reproduce the printed result on a calculator |
| Nothing lost | from the second version on: `python3 tools/buddy.py numdiff <previous version> <new version>` over the document's own text sources (`.tex`, `.md`); `--all` when one- and two-digit numbers carry meaning | every vanished and every new number is explained (a removed note, a moved example, a named change) |
| Voice | `pdfcheck <pdf> --ban '<regex>'` with the course's provenance words, e.g. `(?i)defterde\|notlarda\|slaytta\|videoda\|anahtarda\|bkz\.` | no hits; references written by hand ("Bölüm 3'te") point to the right place in the new structure |
| Layout | `pdfcheck <pdf> --bottom <bottom margin in pt>`; the build log (the starter's `build.sh` runs both and fails on either) | nothing reported: no text past the margin or into the footer, no dead link, no "??", no invisible text, fonts embedded; zero overfull boxes; no `<...>` placeholder left |
| Eyes | `python3 tools/buddy.py pages <pdf> <scratch folder> --sheet 4x3`, then single pages where something looks off | every solution starts at the top of the page after its task; no stranded heading, near-empty page (a task page left free for working is not one), split figure, overlap or broken character |
| Fresh reader | an agent given only the document (no sources, no conversation) reads a chapter as the student and solves its "try it yourself" questions; without subagents, a separate pass of your own over the PDF's text alone (`python3 tools/buddy.py text <pdf>`) | it never had to stop: no undefined term, no jump between steps, no sentence about another source, one voice throughout |

A verify script, complete:

```python
# tools/verify_b2.py - run by `python3 tools/buddy.py verify`
from buddy import Check
c = Check('study-pdf/02-*.tex')                 # the files that print these numbers
yol, sure = [120, 120], [2, 3]                  # raw data of the worked example, typed from the source
c.eq('örnek: toplam yol', sum(yol), '240', near='Toplam')   # printed, and on the table's total row
c.eq('örnek: ortalama hız', sum(yol) / sum(sure), '48')
c.eq('dene: cevap', 240 / 6, '40')
c.has('Toplam & 240 & 5')                       # the whole row as typeset
c.done()
```

Fix and repeat until all pass. A clean build log is not evidence of a correct page; these checks exist because each of them caught real defects that the log did not show.

## 8. Publish

Copy the result to the output folder named in `kb/course.md` (default `Study Guide/`) under a version name (`<Course> <Document> v<N>.pdf`); older versions stay. Record it in `kb/index.md`, `kb/progress.md` and, when the method changed, `kb/decisions.md`. Delete build folders and scratch files. Tell the user in a few lines what changed, and name every in-scope topic you left out, with the reason, so they can overrule it; one that the current term's own material declares in scope comes first in the message.

## Format

A PDF for the tablet, laid out for reading and writing on (landscape A4 works well). For a book-length document in any subject, the LaTeX starter in `assets/book/` is the proven route when `xelatex` is installed: copy it into the course (e.g. `study-pdf/`), read its `YAZIM-KURALLARI.md`, and write your own chapters in place of the sample one, which only shows the page pattern; `build.sh` ends with the layout gate. Without LaTeX, or for a short sheet, any route that gives typeset pages, unbroken boxes and working links is fine. `tools/render.py` lays out exams and slide guides; it is not a book engine. A dynamic artifact follows `references/outputs.md`.
