# Keeping the report in sync with Overleaf

Use the `overleaf-axi` skill and its CLI, `overleaf-axi`. It keeps a local folder and an Overleaf project in step,
compiles there, and reads the log. If the command is missing, install it from
https://github.com/arda-tuz/axi-any-website (folder `tools/overleaf-axi`).

## Whose account

- **Check first:** `overleaf-axi auth status`. A valid session needs nothing more; do not ask the user for a cookie.
- **No session:** `overleaf-axi auth import --browser any` takes it from a browser on this computer that is signed in
  to Overleaf. If no browser is, ask the user to sign in to one. This is one of the few blockers worth a question.
- **The project belongs to another account** (a teammate's, for example): give that account a state folder of its own,
  so the user's session stays as it is. Put `OVERLEAF_AXI_HOME=~/.config/overleaf-axi-<name>` in front of every
  `overleaf-axi` command of the run, and store that account's session there once:
  `OVERLEAF_AXI_HOME=... overleaf-axi auth import --format header --file <file>`, where the file holds
  `overleaf_session2=<value>`. Delete the file afterwards.
- **Keeping it private.** The session never lies in the report folder or the project's repository. Never print a
  cookie, and never write one to notes, logs or any other file.

## Project setup

Do this before copying the rest of the template, so the pull cannot clash with it.

1. If no project has the name, create one: `overleaf-axi projects create "<name>"`.
2. `overleaf-axi sync pull "<name>" deliverables/report-<kind>`, then `cd` into that folder. The folder now knows its
   project (`.overleaf-axi/`), so the `sync` commands below need no name.
3. If the pulled content is anything more than an empty template, back it up before replacing anything:
   `overleaf-axi projects download "<name>" --out ../notes/overleaf-backup-before-<kind>.zip`.
4. Copy `assets/ieee-report/.` over it, dotfiles included: `.overleafignore` keeps local build files out of Overleaf,
   and `.gitignore` keeps them and `.overleaf-axi/` out of git. If an installer dropped them, write them again.

- **A folder from an earlier run without `.overleaf-axi/`.** Older versions of this skill used another tool.
  - First put the template's `.overleafignore` into the folder, and delete `.olauth` if it is there: it holds a
    session cookie, and a push would upload it. `.olcli.json` names the project; delete it and `.olignore` afterwards.
  - Then `overleaf-axi sync link "<name>" .` ties the folder to its project without changing a file. Read
    `overleaf-axi sync diff` before the first push.
- **Main document.** Keep the root document as `main.tex`, which is Overleaf's default. If an existing project
  compiles another file, change it after the first push: `overleaf-axi projects set "<name>" --main main.tex`.

## Push, compile, verify

```bash
overleaf-axi sync push --dry-run      # see what will go up; local PDFs and build files stay local
overleaf-axi sync push                # sends only what changed
overleaf-axi compile pdf "<name>" --out ../<kind>-report.pdf          # names every error with its file and line
overleaf-axi compile output "<name>" output.log --last --out ../notes/overleaf-<kind>.log
overleaf-axi sync status              # "0 files that differ" when Overleaf matches the folder
```

- **Read the Overleaf log as closely as the local one.** Overleaf runs a newer TeX Live, so a clean local build
  is not proof. `overleaf-axi compile run "<name>" --last` lists its errors, warnings and overfull boxes.
- **The delivered PDF is the Overleaf one.** Its page count must match the local build. A PDF can exist although
  LaTeX met errors, so read `errors` in the answer too.
- **Compile after every push.** `--last` reuses the last compile, which can be older than the text.
- **When someone edited on Overleaf meanwhile,** the push puts both changes together. If the same lines changed on
  both sides, that file is not sent and `left` names the lines: read them, then decide with `--mine` or `--theirs`.
- **Deletions are opt-in.** Use `sync push --delete` only for files this run created or replaced, after the backup.

## Local only

When the user has no Overleaf project, compile locally, deliver the folder, and also deliver a zip of it. The zip
is ready to upload as a new Overleaf project. The structure is the same, so it compiles there unchanged.
