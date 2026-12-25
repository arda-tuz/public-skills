<p align="center"><picture>
<source media="(max-width: 600px)" srcset="assets/hero-phone.webp">
<source media="(prefers-reduced-motion: reduce)" srcset="assets/hero-still.webp">
<img src="assets/hero.webp" alt="public skills, cut out of green foam. Around the words eight tools lie in slots of their own shape: a stencil, a book, a stapler, a medal, a wooden figure, a pill organiser, a webcam and a magnifier. One after another they rise out of their slot. Skills for AI agents. Take what yours lacks." width="100%">
</picture></p>

<p align="center">
<a href="#skills">Skills</a> &nbsp;&nbsp; <a href="#install">Install</a> &nbsp;&nbsp; <a href="#staying-up-to-date">Staying up to date</a>
</p>

These are the agent skills I build and want to share. A skill is a folder with instructions, scripts and examples that your agent opens when a task needs it. They follow the open [Agent Skills](https://agentskills.io) format, so they work in Claude Code, Codex and other agents, unless a skill says otherwise.

<p align="center"><img src="assets/how.webp" alt="How your agent uses a skill, in three steps. You ask in your own words: draw the class diagram of my project. Your agent finds the skill that fits, here the stencil taken out of its tray. It works the way the skill says and the diagram is done." width="100%"></p>

Take one:

```bash
npx skills add arda-tuz/public-skills --skill study-buddy --global
```

## Skills

<p align="center">
<a href="#create-uml-seq-diagram"><img src="assets/tile-create-uml-seq-diagram.webp" alt="create-uml-seq-diagram: Exam-ready UML class and sequence diagrams" width="50%"></a><a href="#timed-commit-automation"><img src="assets/tile-timed-commit-automation.webp" alt="timed-commit-automation: Moves a project between GitHub repositories as a calendar of commits" width="50%"></a><br>
<a href="#study-buddy"><img src="assets/tile-study-buddy.webp" alt="study-buddy: Study partner for a course and its exams" width="50%"></a><a href="#web-course-complete"><img src="assets/tile-web-course-complete.webp" alt="web-course-complete: Works through a web course to its completion document" width="50%"></a><br>
<a href="#project-report-and-slide-creation"><img src="assets/tile-project-report-and-slide-creation.webp" alt="project-report-and-slide-creation: IEEE report, slides and study documents from a finished project" width="50%"></a><a href="#ai-video-presentation"><img src="assets/tile-ai-video-presentation.webp" alt="ai-video-presentation: A presentation video from webcam recordings, slides and a live demo" width="50%"></a><br>
<a href="#vidlens-motion"><img src="assets/tile-vidlens-motion.webp" alt="vidlens-motion: An animation or game scene as timing, curves, camera and poses" width="50%"></a><a href="#vidlens-study"><img src="assets/tile-vidlens-study.webp" alt="vidlens-study: Any video as a transcript with the few frames that matter" width="50%"></a>
</p>

| Skill | What it does |
|---|---|
| [`create-uml-seq-diagram`](skills/create-uml-seq-diagram) | Exam-ready UML class and sequence diagrams |
| [`timed-commit-automation`](skills/timed-commit-automation) | Moves a project between GitHub repositories as a calendar of commits |
| [`study-buddy`](skills/study-buddy) | Study partner for a course and its exams |
| [`web-course-complete`](skills/web-course-complete) | Works through a web course to its completion document |
| [`project-report-and-slide-creation`](skills/project-report-and-slide-creation) | IEEE report, slides and study documents from a finished project |
| [`ai-video-presentation`](skills/ai-video-presentation) | A presentation video from webcam recordings, slides and a live demo |
| [`vidlens-motion`](skills/vidlens-motion) | An animation or game scene as timing, curves, camera and poses |
| [`vidlens-study`](skills/vidlens-study) | Any video as a transcript with the few frames that matter |

### create-uml-seq-diagram

<p align="center"><a href="skills/create-uml-seq-diagram/README.md"><img src="assets/create-uml-seq-diagram.webp" alt="A yellow drawing stencil and a pencil on two sheets with a UML class diagram and a UML sequence diagram. Standard UML, nothing extra." width="100%"></a></p>

UML class diagrams and sequence diagrams in OMG UML 2.5.1, at the level a strict examiner would give full marks: every symbol is standard and nothing optional is added. The agent describes the diagram in text, a small Python library draws it, and a checker rejects non-standard input and catches overlapping labels. You get one HTML page with inline SVG, and SVG or PNG files if you ask. The two sheets in the picture are its own output.

> *"Draw the class diagram of the decorator pattern and the sequence of one call."*

Works in: any agent with Python 3.10+. [More about create-uml-seq-diagram](skills/create-uml-seq-diagram/README.md)

### timed-commit-automation

<p align="center"><a href="skills/timed-commit-automation/README.md"><img src="assets/timed-commit-automation.webp" alt="A pill organiser with one compartment per day from 9 to 29. Backend and frontend commits lie in the first days, the rest later. One commit a day, on the right day." width="100%"></a></p>

Moves a finished project from one GitHub repository to another as a calendar of meaningful commits. You name the deadlines in plain words and approve the calendar. A Claude Code cloud routine then creates and pushes each commit on its planned day, under your own GitHub account and never backdated. The new repository receives only the project's files. It needs Claude Code cloud routines.

> *"Move owner/private-repo to owner/public-repo. Backend and frontend by 19 November, everything by 1 December."*

Works in: Claude Code only. [More about timed-commit-automation](skills/timed-commit-automation/README.md)

### study-buddy

<p align="center"><a href="skills/study-buddy/README.md"><img src="assets/study-buddy.webp" alt="Slides, lecture notes and a past exam lie next to a thick blue book with coloured tabs. Your course folder becomes one book." width="100%"></a></p>

Turns a folder of slides, notes, books and past exams into a study system that remembers. It analyses what the exam asks, then writes study documents that read as one lesson, with every type of past question solved and one more for you to try. The numbers and the layout are checked before you see them. It also makes practice exams and annotated slides, and cites the page behind its answers. Its defaults and templates are in Turkish.

> *"Set up this folder for my final on 12 December and write me a study book."*

Works in: any agent with Python 3.9+. [More about study-buddy](skills/study-buddy/README.md)

### web-course-complete

<p align="center"><a href="skills/web-course-complete/README.md"><img src="assets/web-course-complete.webp" alt="A wooden board with a row of pegs, four white ones already ticked, four blue ones added, the last one falling into place beside a medal. Starts where you stopped, ends when it is complete." width="100%"></a></p>

Works through a web course from your existing progress, with one model that you choose for the browser, the computer, the questions and the local practice. It reuses your account and what is already installed, keeps a small record so that it can continue later, and verifies the platform's result and the completion document. Its instructions are in Turkish.

> *"Complete the course at this address, starting from my existing progress."*

Works in: any agent with browser and computer-use tools. [More about web-course-complete](skills/web-course-complete/README.md)

### project-report-and-slide-creation

<p align="center"><a href="skills/project-report-and-slide-creation/README.md"><img src="assets/project-report-and-slide-creation.webp" alt="A red stapler beside a two-column report, a yellow slide with a bar chart and a personal study document. Report, slides and study notes." width="100%"></a></p>

Turns a finished project into an IEEE report on Overleaf, a slide deck, and private study documents with a script, a tested demo runbook and likely questions. You answer one round of questions, then it works alone. It reads the code, traces every number to a result, and runs the project when results are missing. It handles solo and team projects, and proposal, interim and final reports. The report and slides are in English and the study documents in Turkish, unless you ask otherwise.

> *"Write the final report, 8 to 10 pages, and the slides for a 15-minute talk."*

Works in: Claude Code only, best as a plugin. [More about project-report-and-slide-creation](skills/project-report-and-slide-creation/README.md)

### ai-video-presentation

<p align="center"><a href="skills/ai-video-presentation/README.md"><img src="assets/ai-video-presentation.webp" alt="A webcam on a stand next to a screen that shows a slide, the sections of the talk and the speaker. You talk, it makes the video." width="100%"></a></p>

Everybody records only themselves on a webcam. The agent finds the parts in what was said, cuts slips and dead air, and puts every part under its slide or under a live demo that a browser performs in step with the voice. It levels the voices and measures the finished file against its plan. There are two looks: `guided`, with a pointer and a clock around the slide, and `plain`, like a screen recording. It tells you its plan first and waits for your answer.

> *"Make the video from our recordings and slides.pdf. Deniz has slides 1 to 4, Robin shows the demo."*

Works in: any agent with ffmpeg, Node.js, Python 3 and Chrome. [More about ai-video-presentation](skills/ai-video-presentation/README.md)

### vidlens-motion

<p align="center"><a href="skills/vidlens-motion/README.md"><img src="assets/vidlens-motion.webp" alt="Seven wooden figures show one jump from run-up to landing, with a pink line through their hips. Every frame of a movement, measured." width="100%"></a></p>

Takes an animation, a game scene or an effect apart, so that an agent can rebuild it with the same timing, weight and feel. It measures what still pictures cannot show: hit stop, screen shake, camera path, easing, gravity, cycles, flashes, and the frame each sound falls on. It follows characters with their arms and legs, and puts a rebuild beside its original. In tests it was a clear gain for measuring and for facts that are only spoken. For rebuilding whole scenes it is a check on quality that costs more time.

> *"Take the sword hit at 0:12 of clip.mp4 apart so that I can rebuild it with the same impact."*

Works in: any agent that sees images, on Linux, best with an NVIDIA GPU. [More about vidlens-motion](skills/vidlens-motion/README.md)

### vidlens-study

<p align="center"><a href="skills/vidlens-study/README.md"><img src="assets/vidlens-study.webp" alt="A magnifier over a transcript with times, next to a blackboard frame with a handwritten formula. A lecture your agent can search." width="100%"></a></p>

Lets an agent work with a video it cannot watch, above all a recorded lecture. Speech becomes a timed transcript on your own graphics card, and one rule picks the frames: no writing may leave the screen before it is in a saved frame. Agents then store handwriting as text, formulas as LaTeX and charts as tables, so later questions are answered by searching. Tested on Turkish, English and mixed lectures.

> *"Go through lecture.mp4 and list every question the teacher said would be on the exam."*

Works in: any agent that sees images, on Linux with an NVIDIA GPU. [More about vidlens-study](skills/vidlens-study/README.md)

### Skills that work together

<p align="center"><img src="assets/together.webp" alt="Two pairs of tools joined by a cord. The stapler, project-report-and-slide-creation, hands over the talk to the webcam, ai-video-presentation. The wooden figure, vidlens-motion, asks the magnifier, vidlens-study, what is said." width="100%"></p>

- `project-report-and-slide-creation` plans a talk once. For a talk on video it hands the plan to `ai-video-presentation`.
- `vidlens-motion` measures what moves, and asks `vidlens-study` what is said over the picture.

Each of them also works alone.

## Install

<p align="center"><img src="assets/levels.webp" alt="Two ways to install. User level: one person with a skill and three project folders, every project of that person. Project level: one project folder that holds the skill, and three people who all get it." width="100%"></p>

- **User level:** available to you in every project on your machine.
- **Project level:** stored inside one repository, so everyone who works on it gets the skill too. Commit the installed folder.

Pick one of the methods below and replace `SKILL` with a name from the table above. After installing, the agent uses a skill on its own when your request matches it, or you can call it by name (`/SKILL` in Claude Code, `$SKILL` in Codex). If a new skill does not show up, restart the agent.

### Any agent: the `skills` CLI

[`skills`](https://github.com/vercel-labs/skills) installs a skill for one or more agents. It needs Node.js.

```bash
# Project level: run in the repository's root folder
npx skills add arda-tuz/public-skills --skill SKILL --agent claude-code

# User level
npx skills add arda-tuz/public-skills --skill SKILL --agent claude-code --global
```

- `--agent` takes one or more ids: `claude-code`, `codex`, `cursor`, `gemini-cli`, `github-copilot`, `opencode` (or `'*'` for every supported agent).
- For Claude Code the skill goes to `.claude/skills/` (`~/.claude/skills/` at user level). Codex, Cursor, Gemini CLI, GitHub Copilot and OpenCode share one copy in `.agents/skills/` (`~/.agents/skills/`). When you install for Claude Code and another agent together, the Claude Code folder is a symbolic link to that shared copy; add `--copy` to get real copies instead.
- `npx skills add arda-tuz/public-skills --list` lists the skills in this repository, `npx skills update` updates installed skills, and `npx skills remove SKILL` removes one.

### Other ways

<details>
<summary><b>Claude Code: plugin marketplace</b></summary>
<br>

This repository is also a Claude Code plugin marketplace with one plugin per skill. It also lists `scientific-figure-making` from [ChenLiu-1996/figures4papers](https://github.com/ChenLiu-1996/figures4papers), which is not one of these skills: `project-report-and-slide-creation` depends on it, so Claude Code installs it from that repository with the plugin. Inside Claude Code:

```text
/plugin marketplace add arda-tuz/public-skills
/plugin install SKILL@arda-tuz-skills
```

On Claude Code 2.1.275 or later, one command adds the marketplace and installs a plugin:

```text
/plugin install create-uml-seq-diagram --marketplace arda-tuz/public-skills
/plugin install timed-commit-automation --marketplace arda-tuz/public-skills
/plugin install study-buddy --marketplace arda-tuz/public-skills
/plugin install web-course-complete --marketplace arda-tuz/public-skills
/plugin install project-report-and-slide-creation --marketplace arda-tuz/public-skills
/plugin install ai-video-presentation --marketplace arda-tuz/public-skills
/plugin install vidlens-motion --marketplace arda-tuz/public-skills
/plugin install vidlens-study --marketplace arda-tuz/public-skills
```

The install dialog asks for the scope: user, project (shared through the repository's `.claude/settings.json`) or local (this repository, only for you). The same from a terminal:

```bash
# User level
claude plugin marketplace add arda-tuz/public-skills
claude plugin install SKILL@arda-tuz-skills --scope user

# Project level: run in the repository, then commit .claude/settings.json
claude plugin marketplace add arda-tuz/public-skills --scope project
claude plugin install SKILL@arda-tuz-skills --scope project
```

At project level both the marketplace and the plugin are recorded in `.claude/settings.json`, so Claude Code offers the plugin to everyone who opens the repository.

Plugin skills are namespaced: call them as `/SKILL:SKILL`, for example `/timed-commit-automation:timed-commit-automation`. Update with `claude plugin marketplace update arda-tuz-skills` and `claude plugin update SKILL@arda-tuz-skills`. A plugin installed from a terminal loads in the next session, or after `/reload-plugins`.

</details>

<details>
<summary><b>Manual copy, for every agent</b></summary>
<br>

Copy the skill's folder into the agent's skills folder. With no installer involved, this works for every agent:

```bash
src="$(mktemp -d)"
git clone --depth 1 https://github.com/arda-tuz/public-skills.git "$src"

# User level for Claude Code; use a folder from the table below for other agents or levels
mkdir -p ~/.claude/skills
cp -R "$src/skills/SKILL" ~/.claude/skills/
rm -rf "$src"
```

| Agent | User level | Project level |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` or `~/.agents/skills/` | `.gemini/skills/` or `.agents/skills/` |
| GitHub Copilot | `~/.copilot/skills/` or `~/.agents/skills/` | `.github/skills/` or `.agents/skills/` |
| Cursor | `~/.cursor/skills/` or `~/.agents/skills/` | `.cursor/skills/` or `.agents/skills/` |
| OpenCode | `~/.config/opencode/skills/` or `~/.agents/skills/` | `.opencode/skills/` or `.agents/skills/` |

`.agents/skills/` is the shared location of the Agent Skills format, so one copy there serves every agent in the table except Claude Code. The folder name must stay equal to the skill name. To update, copy the folder again.

</details>

<details>
<summary><b>GitHub CLI and Gemini CLI</b></summary>
<br>

These also work, if you already use the tool:

```bash
# GitHub CLI 2.90 or newer (skills are a preview feature); --scope user or project
gh skill install arda-tuz/public-skills skills/SKILL --agent claude-code --scope user

# Gemini CLI; --scope user or workspace
gemini skills install https://github.com/arda-tuz/public-skills.git --path skills/SKILL --scope user
```

</details>

## Staying up to date

New versions are announced to you; nothing on your machine has to keep checking.

- **Get notified.** On GitHub, open this repository and choose **Watch → Custom → Releases**. Every published update is a release named `SKILL--vVERSION` that says what changed, and GitHub notifies you by e-mail or in its mobile app.
- **Claude Code plugins can update themselves.** Turn it on once: `/plugin` → **Marketplaces** → `arda-tuz-skills` → **Enable auto-update**. Claude Code then checks once per session, in the background, and shows `Plugin updated: SKILL · Run /reload-plugins to apply`. A plugin updates only when its own version changes, so a change to another skill or to this README never triggers one. The exception is `scientific-figure-making`, whose version is its upstream commit, so auto-update also follows every change in its repository.
- **Skills installed with the `skills` CLI:** when a release arrives, run `npx skills update` (with `--global` for user-level installs).
- **Manual copies:** copy the folder again.

Install a skill either as a plugin or with the `skills` CLI, not both. Otherwise it loads twice, once as `/SKILL` and once as `/SKILL:SKILL`.

## Repository layout

```text
skills/<name>/              one folder per skill
  SKILL.md                  instructions the agent loads
  README.md                 description for people
  LICENSE
  agents/openai.yaml        Codex display metadata
  settings.md               plain-language settings, if the skill has any
  scripts/ references/ assets/ docs/
assets/                     the pictures of this page
.claude-plugin/marketplace.json   Claude Code marketplace, one plugin per skill, plus scientific-figure-making
```

## License

MIT, see [LICENSE](LICENSE). Each skill folder carries its own license file; `create-uml-seq-diagram` also keeps the notice of the project it is forked from.
