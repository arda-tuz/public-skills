# Exam analysis: what will be asked

## The question bank

Normalise every question into `kb/questions.md`; raw files stay untouched. Practice exams in `kb/mock/` use the same blocks.

```markdown
### PQ1-15
- exam: Bu dönem Quiz 1 · Soru 15
- where: Day 3 s.14-15
- answer: D
- key: official
- why: Flows are compact summaries for long-term, large-scale detection; full pcap would not fit.

You need to spot command-and-control beaconing across 20,000 hosts over the last 90 days, with limited storage. Which data source fits best?

    (log or code lines: indent 4 spaces)

A) Full packet capture on every network segment
B) ARP tables collected from each switch
C) DHCP lease logs
D) NetFlow/IPFIX flow records
```

Rules: `- key: value` lines directly under the `###` code; a blank line; the stem; options as `A) ...`. Explain the code prefixes at the top of the file (`PQk-n` = this term's quiz k question n). `key` is `official`, `derived` (no key: answer worked out from the sources, say that it needs confirming) or `user` (recalled by the user). `exam` is the exam's name, then `· Soru N`; the tool counts per exam name. Optional keys: `topic`, `points` (as the paper prints it: `25 puan`), `place: none (neden)`. An open-ended question has no options: `answer` holds the final result as it is written on the paper, and a question with parts (a, b, c) is one block. Answer key without question text: leave the stem out. `python3 tools/buddy.py questions` checks the file.

Flag questions whose topic is not in the sources: they show that the instructor goes beyond them.

## With past questions

Write the analysis into `kb/exam-analysis.md`:
- **Format and build.** Question count and types, duration, and how the instructor assembles an exam: which types appear every time, in which order, how much is repeated from earlier exams. This is what a study document is built around.
- **Style.** Stem patterns (scenario-based, reading a log or a header, "which is NOT"); which source elements get asked (tables, comparisons, lists, numbers, definitions); distractor patterns (the neighbouring concept on the same slide, a swapped pair, a true statement in the wrong context); answer-letter distribution.
- **Map.** Hits per unit and page, topics repeated across terms, in-scope pages never asked.

**Priority** per unit or page = weighted hits (term weights) + instructor emphasis + user focus - user avoid. In-scope material never asked gets a bonus when the exam is "değişir" or "bilinmiyor" (`kb/course.md`), and drops out when it is "tekrar eder" and helps solve nothing that was asked. Priority drives the plan, the page verdicts, the practice-exam distribution and how much space a topic gets in a study document.

When there are many past questions and the same types keep returning, tell the user what you see and ask whether to treat the exam as "tekrar eder"; do not decide it alone.

## Without past questions

Build a topic map from the sources and predict what will be asked from: learning objectives and summary slides, emphasised or repeated items, comparisons and tables (A vs B), enumerations ("three types of"), definitions, processes and steps, numbers, worked examples, homework, the syllabus' exam description, and anything the user says the instructor stressed. Ask the user about the instructor's style. As soon as a real quiz or key arrives, switch to the section above.

## After an exam

Ask what was asked and how it went. Add recalled questions (`key: user`) or the official key; update weights, scope and the active assessment in `kb/course.md`; check the predictions against what came and correct the instructor's pattern; carry weak spots forward in `kb/progress.md`.
