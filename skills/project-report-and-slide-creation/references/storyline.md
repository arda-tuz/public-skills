# Story mode: one structure for every deliverable

Read this file only when story mode is on, and only once per project: to derive `notes/story.md`. After that, every
deliverable reads `notes/story.md`, never this file again.

## Why it matters

A report that lists facts, hypotheses and results side by side reads as a pile of independent pieces. The audience
cannot place them, asks scattered or overly detailed questions, and concludes that the author has not understood the
work. Someone who has understood a project can split it into a few categories and explain it from the big picture down
to the details. For each category, they can say:
- what was aimed for;
- what was achieved, and where the project is ahead of the alternatives;
- which evidence shows it.

Story mode gives every deliverable that structure.

**What it is not:**
- No narrative tone, no anecdotes, and no TED-talk register. The academic, technical voice stays.
- Nothing is rewritten from scratch. Existing text is reordered and regrouped, gets lead sentences and new headings, and
  is cut where it repeats.
- No claim, number or limitation changes. The fact sheet stays the only source.

## Deriving the story (once)

Work from `notes/facts.md`, not from memory.

1. **Find the big picture.** One sentence: the problem, and what the project does about it.
2. **Find the natural partition.**
   - Two to four categories that together cover the work. Prefer what the project already has: its halves, modules,
     layers or phases. A partition the system's architecture already shows is easiest to follow.
   - Each result belongs to exactly one category.
   - Cross-cutting material (the delivered system, cost, method) goes in a closing category, or stays where the report
     kind puts it.
3. **For each category, write:**
   - goal and scope;
   - what was achieved;
   - where it wins: every comparison in which the project is ahead, with its number and what supports it (an
     interval, a clear margin);
   - the evidence, with the deciding numbers and their sources;
   - at most one scope note: a limit the reader needs, as one clause that will sit next to the result it qualifies.

   A category has no "not achieved" part. What the evidence does not support stays out of the claim, and the fact
   sheet keeps the full list of limits (the rules in `SKILL.md`).
4. **Write the spine.**
   - One sentence per category, two to four in all, each a claim with its key number.
   - A closing cross-cutting category (the delivered system, cost) needs no spine sentence of its own.
   - Order the categories as the argument builds, usually from the expected result to the new one.
   - The spine is what the audience should be able to repeat after the talk.
5. **Order from big picture to detail.** Spine first, then categories, then each category's evidence. Within an
   evidence item, the simple version comes before the full one.
6. **Check the story against the facts.** Every spine claim is defensible as written, and a win is claimed only where
   the evidence shows it. No category carries more than one scope note.

## `notes/story.md`

It must stand on its own: a later run, or a later deliverable in this run, reads only this file to apply the story.
Keep it under about 80 lines.

```markdown
# Story (derived <date> from facts.md)

## Spine
1. <category 1 claim with its key number>
2. <category 2 claim>
3. <category 3 claim>

## Big picture
<one sentence: the problem and what the project does>

## Categories
### 1. <name>: <claim>
- Goal / scope:
- Achieved: <result, number, source>
- Wins: <comparison, number, what supports it>
- Scope note (one clause, inline with its result):
- Evidence order (simple to full):
...

## Applying this story
- Report: <section order, which results go under which category, what the abstract and conclusion restate>
- Deck: <slide order by category>
- Study documents: <same categories; questions grouped by category>
- Terms: <the names used everywhere>
```

The "Applying this story" block is part of the derivation. Fill it for the deliverables the user asked for, using the
rules below.

## Applying it

**Report** (`latex-report.md`):
- **Abstract.** The problem, then the spine claims in spine order, each with its number and its win. It lists no limits.
- **Introduction.**
  - It ends with the big picture and the spine, as a short list or one paragraph.
  - Objectives and contributions are mapped onto the categories.
- **Approach and outcomes.** Both are grouped by category.
  - Each outcome category opens with one lead sentence: its claim.
  - Then its evidence, with each win stated next to its numbers.
  - A scope note sits inline with the result it qualifies. No category ends with a "not achieved" paragraph.
  - Research questions stay labeled, but they sit under their category instead of in RQ order.
- **Lessons learned.** Grouped by category where they fit.
- **Conclusion.** Restates the spine in the same order, with the same numbers. It may end with next steps, not with limits.
- **Headings.** They may carry the claim ("Gate: attack success from 97.9% to 2.8%"), as long as they stay short and factual.

**Deck** (`slides.md`):
- Slide 1 after the title states the big picture and the spine.
- One section per category: claim, evidence, where it wins.
- The closing slide repeats the spine. Speaker notes follow the same order.

**Study documents** (`study-documents.md`):
- The same categories, so the presenter explains the project in the order the deck uses.
- Likely questions are grouped by category, and each answer starts from the category's claim. The limits that the
  report and the deck leave out are written out here, each with a prepared answer.

**Demo material.** Each scene names the category it proves. A category with no scene is listed as a gap.

## Turning it off or on

- **Off.** Leave existing deliverables as they are. Later deliverables follow the normal structure.
- **On again.** Reuse `notes/story.md` if the facts have not changed. Derive it again only when they have.
