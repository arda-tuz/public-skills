# Setup, unreadable sources, upgrade

## Setup

1. **Install and inventory.** `python3 <this skill's folder>/scripts/buddy.py init <course folder>` creates the system files and `tools/` (it only adds what is missing and never overwrites); `python3 tools/buddy.py scan` then lists every file (system files included). The user's files are only read. Open each one enough to classify it: slides, lecture notes, book, syllabus, announcement, quiz or exam with or without answers, answer key, homework, recording or transcript, LLM-written notes, other. Note the term (current or past), the units covered, the question count and problems (scanned pages, handwriting, garbled text, missing answers). If the user already described the folder, treat that as ground truth and check it against the files.
2. **Interview.** Show a short table of how you read the folder, then ask only what is missing and changes the setup, in plain chat as one numbered list with your recommended default next to each; repeat with the remaining gaps until nothing is missing. Typical first round:
   - Which assessment, when, what format (count, type, duration, language), what scope? What is handed out in the exam (formula sheet, tables)?
   - Which grade is the target, and how much time is there?
   - Are there past exams, homework or sample questions beyond what is here? Does the instructor repeat past exams or vary them?
   - Fidelity: only the sources, a little beyond, beyond when useful, freely beyond? Weights if there are several kinds of sources (e.g. slides 70, book 30).
   - Is my reading of the folder right (roles, terms, what each file is)?
   - What does the instructor tend to ask, what should practice focus on or avoid, what do you already know?

   Second round only if needed: which outputs are wanted (study document, annotated slides, practice exams, flashcards, plan). Skip anything the user already said. If the user is away, the recommended defaults stand as marked assumptions (SKILL.md, "Ask for direction").
3. **Fill the system files** from the inventory and the interview, in the user's language: `AGENTS.md` (course name, and under "Bu derse özel" whatever the next agent must know at once: unreadable sources, how outputs are built and verified), `kb/course.md`, `kb/index.md`, `kb/progress.md`, `kb/decisions.md`, and `kb/vision.md` if the user already said what their study documents should be. Keep the file names and the `kb/questions.md` keys as they are (the tools read them). `kb/index.md` gets one row per source file: type and page count, term, role and weight, a one-line content summary, and what was derived from it. Without past questions, `kb/exam-analysis.md` holds the topic map.
4. **Text index.** `python3 tools/buddy.py extract <pdf/pptx/docx ...>` writes `kb/text/<name>.md` with one `## <name> · s.N` section per page. Look at the pages the tool flags (no text, or formulas) and at text that looks wrong, then see below. `kb/text` records what the source says, slips included; corrections belong in the outputs and in `kb/audit/`.
5. **Analysis.** `references/exam-analysis.md`.
6. **Hand over.** A short message: what was set up, the plan (by priority and time left), the first step, open questions. Then `python3 tools/buddy.py scan --update`. If the first message already asked for an output, setup is not the deliverable: send the open questions with the inventory table, and when the user is away or said to go ahead, continue to the request on the marked assumptions. `kb/index.md`, `kb/progress.md` and `kb/decisions.md` are written as things happen, not at the end.

## Sources the tool cannot read

The text layer of a PDF is only as good as the file. Check a few pages of every source against their images (`python3 tools/buddy.py pages <pdf> <scratch folder>`) before trusting `kb/text`.

- **Handwriting and scans.** The text layer is empty or garbage. Render the pages, read them by eye and write `kb/text/<name>.md` yourself in the same `## <name> · s.N` layout.
- **Maths in typeset PDFs.** Formulas extract with missing or scrambled symbols even when the prose is fine. Take every formula and number from the page image.
- **Legacy fonts** that turn letters into other characters (e.g. `›` for `ı`): add the mapping to `char_fix` in `kb/buddy.json` and extract again.
- **Slides** whose text looks garbled (e.g. a dash extracted as "4"): correct from the image.
- **Folders that are not sources** (build output, virtual environments): `skip_dirs` in `kb/buddy.json`.

A `kb/text` file that was written or corrected by hand is listed under `no_extract` in `kb/buddy.json` (each entry is any part of the source file's path), so a later `extract` cannot overwrite it.

`kb/buddy.json` holds every course quirk, so `tools/buddy.py` stays identical to the skill's copy and can be replaced on upgrade:
`{"skip_dirs": ["build-out"], "no_extract": ["Defter/"], "char_fix": {"›": "ı"}}`

## Upgrade and migration

A folder on an older system version, or a hand-made system: say what will change, then add what is missing without dropping any user rule or history.
- Run `init` on the folder: it adds missing files (from v3: `kb/vision.md`) and reports tools that differ from the skill's copy. Move the course's edits in those tools to `kb/buddy.json`, then replace the tool; a tool the course rewrote on purpose stays.
- Bring `AGENTS.md` up to the current template (version line, rules, routing table), keeping the course's own sections.
- If the user has described what their study documents should be, move that from `kb/preferences.md` into `kb/vision.md`.
- A hand-made system: `kb/feedback.md` to `kb/preferences.md`, `kb/slides/` to `kb/text/`, quiz files to `kb/questions.md`.
- Note the change in `kb/decisions.md`. Existing outputs are not rebuilt unless the user asks.
