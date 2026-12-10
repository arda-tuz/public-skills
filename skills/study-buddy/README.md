# study-buddy

A study partner skill for a course and its exams (quiz, midterm, final). Point it at the folder that holds your course material: slides, lecture notes, books, past exams, answer keys. It turns that folder into a study system that keeps itself up to date, explains topics from the big picture down to the details, and writes study documents you can learn the whole exam from.

- **Study documents that read as one lesson.** A study book, guide, summary or formula sheet is written in one voice and one order, built around what the exam asks: every type of past question is taught whole, solved step by step and followed by one to try yourself, and when the exam is known to repeat itself, material it never touches is left out and named in the hand-over, so you can overrule that. Every worked example and every question shows only the task, and its solution starts at the top of the next page, so you try it before your eye can reach the answer. Before writing, the agent records in `kb/vision.md` what the document should and should not be. The page carries no source citations; which fact came from where is kept in `kb/audit/`.
- **Checked before you see it.** A study document ships only after it passes a set of gates: every printed number is recomputed by a script, nothing is lost between two versions, no source talk is left on the page, no text runs past the margins, every page was rendered and looked at, and a fresh reader followed it without the sources. Outputs are versioned (`v1`, `v2`, ...) and older versions stay.
- **A folder that remembers.** At setup the agent writes an `AGENTS.md` and a `kb/` folder of Markdown files: course settings and exam dates, a map of every file, learned preferences, the vision of the study documents, an exam analysis, a question bank, progress and decisions. Every later session, in any agent, reads them first and continues where the last one stopped.
- **Your sources stay untouched.** Original files are read only. Small scripts copied into the folder at setup (`tools/buddy.py`, `tools/render.py`) extract their text page by page into `kb/text/`, notice new, changed or removed files, check the question bank and the PDFs, and recompute numbers.
- **Past questions drive the plan.** Every past question is normalized into one bank with its answer, its source location and why the answer is right. The analysis records the instructor's question style, distractor patterns and how often each unit and page was asked, and turns that into study priorities. You can say how predictable the exam is (it repeats past questions, or it changes) and what grade you are aiming for.
- **Grounded answers.** In chat, in annotated slides and in `kb/`, every claim carries its location (`L3 s.15`). You choose how far the agent may go beyond your sources, from "only the slides" to "teach freely"; anything from outside is labeled.
- **More study material.** Practice exams in the real exam's format (multiple choice or open-ended) with a separate answer key, annotated slides that mark each page as memorize, know, skim or skip, and a standalone reading guide. Interactive pages also come as portrait and landscape PDFs for annotating on a tablet.
- **It learns from you.** A preference, correction or piece of exam information you give is applied at once and written into the folder, so you never have to repeat it. A question gets an answer, not unrequested work. Preferences that hold for every course can be promoted into the skill's own defaults.

## Language

The defaults come from a Turkish-speaking student: explanations are written in Turkish with the English technical term in parentheses, and the file templates, the LaTeX starter and the PDF labels default to Turkish (the PDF labels also exist in English). Practice questions follow the exam's own language. Tell the agent your language at setup and it records that as a course preference.

## Requirements

- Python 3.9 or newer.
- [PyMuPDF](https://pymupdf.readthedocs.io) 1.25 or newer for text extraction, PDF checks and PDF output: `pip install -U pymupdf`.
- `python-pptx` and `python-docx` only if the course has PowerPoint or Word files.
- Optional: XeLaTeX (for example from TeX Live) for book-length study documents. The skill ships a LaTeX starter for them; it uses the TeX Gyre fonts that come with TeX Live, and Lato for headings when it is installed. Without LaTeX the agent picks another route to typeset pages.
- Optional: `mmdc` ([Mermaid CLI](https://github.com/mermaid-js/mermaid-cli)) for diagrams in annotated slides; without it the diagrams are skipped with a warning.

The skill copies its scripts into the course folder at setup, so there is nothing else to install.

## Install

Follow the repository's [installation guide](../../README.md#install) using the skill name `study-buddy`. For example:

```bash
npx skills add arda-tuz/public-skills --skill study-buddy --agent claude-code --global
```

## Use

Open the agent in your course folder and say what you are preparing for:

```text
/study-buddy Set up this folder for my final on 12 December, map the past exam questions and write me a study book.
```

In Codex use `$study-buddy`; as a Claude Code plugin, `/study-buddy:study-buddy`. The agent reads the folder, shows how it understood each file and asks the remaining questions (exam format and scope, how far beyond the sources to go, what you already know) in one numbered list, so you can answer everything in a single reply. After setup you can simply ask: "explain chapter 4", "what should I study today?", "make a practice exam", "annotate the week 3 slides".

A folder set up by an earlier version is upgraded in place: missing files are added, nothing of yours is overwritten, and the course's own edits to the scripts are kept.

Version 2.0.0 was tested in Claude Code: setup and a full study document by fresh agents, a question that must be answered without starting work, text extraction from PDF, PowerPoint and Word, annotated slides, the reading guide, practice exams and the LaTeX starter. It was not tried in Codex or other agents, and the interactive page with its tablet PDFs was not exercised in this release. Version 2.1.0 moves every solution to the page after its task; its LaTeX starter was built from a fresh setup and checked page by page, but the full study-document test was not run again for it.

## License

MIT, see [LICENSE](LICENSE).
