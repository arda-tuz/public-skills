# Public skills

Agent skills I build and want to share with other people. Instead of a separate repository per skill, every skill I publish lives here, each in its own folder under [`skills/`](skills). They follow the open [Agent Skills](https://agentskills.io) format (a folder with a `SKILL.md`), so they work in Claude Code, Codex and the other agents that support skills, unless a skill says otherwise.

## Skills

| Skill | What it does | Works in |
|---|---|---|
| [`create-uml-seq-diagram`](skills/create-uml-seq-diagram) | Exam-ready UML class and sequence diagrams | Any agent with Python 3.10+ |
| [`timed-commit-automation`](skills/timed-commit-automation) | Gradual, scheduled migration of a project between GitHub repositories | Claude Code only |
| [`study-buddy`](skills/study-buddy) | Study partner for a course and its exams, with a self-updating study folder and study documents built around the exam | Any agent with Python 3.9+ |
| [`web-course-complete`](skills/web-course-complete) | Web course completion with browser use, computer use and local practice | Any agent with browser and computer-use tools |
| [`project-report-and-slide-creation`](skills/project-report-and-slide-creation) | IEEE report on Overleaf, presentation deck and study documents from a finished project | Claude Code only, best as a plugin |
| [`ai-video-presentation`](skills/ai-video-presentation) | Presentation video from webcam recordings, slides and a live demo, solo or group | Any agent with ffmpeg, Node.js, Python 3 and Chrome |
| [`vidlens-motion`](skills/vidlens-motion) | An animation or game scene in a video as timing, curves, camera, poses and pictures, ready to be rebuilt | Any agent that sees images, on Linux, best with an NVIDIA GPU |
| [`vidlens-study`](skills/vidlens-study) | Any video as a transcript matched with the few frames that matter, handwriting included | Any agent that sees images, on Linux with an NVIDIA GPU |

### create-uml-seq-diagram

Draws UML class diagrams and UML sequence diagrams in standard OMG UML 2.5.1 notation, at the level a strict examiner would give full marks: every symbol is standard and nothing optional is added. The agent models the diagram in text and lays it out with a small Python library that fixes the notation, and a checker rejects non-standard input and uses headless Chrome to catch overlapping labels. The result is a self-contained HTML page with inline SVG; SVG or PNG export is available on request. [More, with example images](skills/create-uml-seq-diagram/README.md).

### timed-commit-automation

Moves a finished project from one GitHub repository to another as a calendar of meaningful commits. You give the deadlines in plain language ("backend and frontend by 19 November, everything by 1 December"), review the commit calendar it proposes, and a Claude Code cloud routine then creates and pushes each commit on its planned day, authored by your own GitHub account and never backdated. The calendar and progress reports stay in the source repository; the destination receives only the project's files. It needs Claude Code cloud routines. [More](skills/timed-commit-automation/README.md).

### study-buddy

Turns a folder of course material (slides, notes, books, past exams) into a study system that keeps itself up to date. It writes an `AGENTS.md` and a `kb/` folder of Markdown files that hold the course settings, a map of every file, your preferences, an analysis of past questions and your progress, so any later session picks up where the last one stopped. It explains topics from the big picture down and cites the page behind every answer. Its study documents read as one lesson built around what the exam asks, with every past question type solved and practice to try (each solution on the page after its task), and they pass checks of their numbers and layout before you see them. It also builds practice exams, annotated slides and tablet-ready PDFs. Its defaults and file templates are in Turkish. [More](skills/study-buddy/README.md).

### web-course-complete

Works through a web course from its existing progress using one user-selected model for browser use, computer use, questions and local practice. It asks for the primary model at startup and can optionally delegate installations to one separate setup agent. It reuses the existing account and environment, keeps a small continuation record and verifies the platform result and completion document. The skill instructions and original benchmark opening prompt are in Turkish. [More](skills/web-course-complete/README.md).

### project-report-and-slide-creation

Turns a finished project into its academic deliverables after one round of questions: an IEEE two-column LaTeX report kept on and compiled by Overleaf, a presentation deck built with the `slides` skill, and private study documents with a presentation script, a tested demo runbook and likely questions. The talk is planned as one run of show that serves a live talk and a video alike: for a video the presenters only read to a webcam, and the separate [`ai-video-presentation`](skills/ai-video-presentation) skill builds it from the recordings. It reads the code, checks every number against the results, runs the project when results are missing, and runs one literature research round when the project's sources are not enough. It chooses a table, a data figure or a diagram for each visual, and draws data figures with the `scientific-figure-making` skill where that serves the paper. It handles solo and team projects and proposal, interim and final reports. Without an instruction the report and deck are in English and the study documents are in Turkish. Installed as a plugin, it brings `scientific-figure-making` along as a dependency, fetched from its own repository and updated with it. [More](skills/project-report-and-slide-creation/README.md).

### ai-video-presentation

Turns webcam recordings of people presenting into a finished presentation video, for one speaker or a group. Nobody records their screen: the agent finds the parts in the speech, cuts slips and dead air, and puts every part under its slide or under a live demo of the running application, which a browser performs at the seconds the recorded voice talks about each thing. It adds the webcam, levels the voices and measures the finished file against its plan. There are two looks: `guided`, with a pointer and a frame on what is being said and the title, speakers, sections and a clock around the picture, and `plain`, which looks like a live screen recording. Before it starts, the agent tells you how it would make the video and what else you could have, and waits for your answer. For a time limit it lists the ways to get there with their numbers, and a faster or shorter version is always a second file beside the video at its own speed. It makes only the video: the deck, the programme and the text come from you or from `project-report-and-slide-creation`, which calls it for a talk delivered as a video. [More](skills/ai-video-presentation/README.md).

### vidlens-motion

Takes an animation, a game scene or an effect in a video apart so that an agent can rebuild it with the same timing, weight and feel. It measures what still pictures cannot show: hit stop, screen shake, camera path, easing, springs, gravity, cycles, flashes and the frame each sound falls on. It follows a character or an object, arms and legs included, reads what is said over the video through `vidlens-study`, and puts a rebuild beside its original. It explains the video and leaves the building to other tools. In tests it was a clear gain for measuring and for facts that are only spoken; for rebuilding whole scenes it is a check on quality that costs more time. [More](skills/vidlens-motion/README.md).

### vidlens-study

Lets an agent work with a video it cannot watch, above all a recorded lecture. It runs on your own graphics card: the speech becomes a timed transcript, and one rule picks the frames, namely that no writing may leave the screen before it is in a saved frame. Agents then read every image once and store handwriting as text, formulas as LaTeX, diagrams as Mermaid, and charts and tables as Markdown, so later questions are answered by searching text and the video is opened again only for a detail. With the terms found on the screen it recognises the speech a second time, which fixes many misheard technical words. It was tested on Turkish, English and mixed lectures, and it needs Linux and an NVIDIA graphics card. [More](skills/vidlens-study/README.md).

## Install

Each skill can be installed at two levels:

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

### Claude Code: plugin marketplace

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

### Manual copy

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

### Agent-specific installers

These also work, if you already use the tool:

```bash
# GitHub CLI 2.90 or newer (skills are a preview feature); --scope user or project
gh skill install arda-tuz/public-skills skills/SKILL --agent claude-code --scope user

# Gemini CLI; --scope user or workspace
gemini skills install https://github.com/arda-tuz/public-skills.git --path skills/SKILL --scope user
```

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
.claude-plugin/marketplace.json   Claude Code marketplace, one plugin per skill, plus scientific-figure-making
```

## License

MIT, see [LICENSE](LICENSE). Each skill folder carries its own license file; `create-uml-seq-diagram` also keeps the notice of the project it is forked from.
