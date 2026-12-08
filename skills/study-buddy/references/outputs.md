# Practice exams, annotated slides, dynamic artifacts

## Practice exam

- Same question count, option count, duration and language as the real exam; distribution by priority; answer letters spread like the instructor's key; distractors in the instructor's style; exactly one correct answer.
- When the exam is "tekrar eder" (`kb/course.md`) every practice exam mirrors the past ones: the same types in the same order with new data or cases. Otherwise exam 1 rebuilds the repeated and past topics and exam 2 covers in-scope pages never asked.
- Write `kb/mock/<name>.md` in the question block format (`references/exam-analysis.md`). The file starts with `# <başlık>` and `- course:`, `- info:`, `- footer:` lines; each question may add `- section:` (unit heading) and `- mirrors:` (the past question or page it imitates). The name line and the answer-sheet heading print in English unless the file sets `- name-line:` and `- sheet:`. `where` points to the place the user studies from: the chapter of the study document if there is one, otherwise the source page.
- `python3 tools/render.py exam kb/mock/<name>.md` writes the exam PDF and a separate answer-key PDF. An open-ended exam renders too (no answer sheet, `points` next to the number, the key prints `answer` and `why`); when its solutions need worked maths, typeset them as question and solution pages of the study document instead.
- Before delivering, have an independent agent (or a fresh pass of your own using only the sources) sit it. Fix every question that is ambiguous, has two defensible answers or needs knowledge beyond the fidelity setting. Calculations are run, not eyeballed.

## Annotated slides and reading guide

For slide-based courses: the user's own slides with what matters marked, plus a standalone reading PDF with the same content. Here the source location is the point, so this is not a study document in the sense of `references/study-document.md`; the notes still follow the default explaining style and must be understood without the slide.

- One spec per unit, `kb/annotations/<unit>.py`, from `assets/annotation-spec.py`. Build with `python3 tools/render.py annotate <spec ...>` (or `all`): annotated slides and an A4 reading guide per unit. `merge "<Course> Guide.pdf"` joins the guides into one PDF with bookmarks.
- Verdict per page: MEM (ezberle), KNOW (sadece şunu bil), SKIM (göz at), SKIP (atla), OUT (kapsam dışı).
- One slide's notes: "Bu slayt ne anlatıyor: ...", numbered points ① ② that explain each marked item and why it matters, a "BİREBİR EZBERLE" line, the past question in full with the answer and why, predictions, then "TUZAK (ÇELDİRİCİ)". When the content does not fit, the tool adds pages; never shorten the notes to fit.
- Highlight phrases are copied exactly from `kb/text` ("WARN s.N: not found" means a phrase is not on that page). Past questions are named by code; their text comes from `kb/questions.md`.
- `python3 tools/render.py coverage`: every past question must land somewhere. Nothing may be NOT PLACED or NOT VISIBLE, except with `place: none (reason)` in the question bank. Then render pages and look at them.
- Output folders and the panel language are set in `kb/buddy.json` (`out`, `lang`).

## Dynamic artifact, and its tablet PDFs

Whenever an interactive web page is built for studying, also build its PDF version for annotating on a tablet (e.g. GoodNotes on an iPad), in two layouts, portrait A4 and landscape A4, from the same content source so the three never drift apart.

- The interactivity survives as PDF links (index or map to section, question to answer and back, "back to map" on every section) plus a bookmark outline. Hidden answers become an answer-key section with links.
- The artifact offers both PDFs ("Tablet PDF: Dikey / Yatay"); also send both files to the user.
- Check the artifact at desktop widths only, and both PDFs as rendered pages: `python3 tools/buddy.py pdfcheck <pdf>` clean, no figure or diagram split across pages or cut at the edge, no heading stranded at a page bottom, no near-empty page, internal links land on the right page, fonts embedded.
- Its content follows the study-document principles: one voice, self-contained, no provenance on the page.
