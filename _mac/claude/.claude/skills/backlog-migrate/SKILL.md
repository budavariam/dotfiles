---
name: backlog-migrate
description: Move a project's backlog from the old layout (long Branch header, appended traceability sections, one big ARCHIVE/LOG/inbox, settings in memory) to the current one in one go, on a branch. Run once per project.
argument-hint: "[--dry-run] [--tracked true|false]"
disable-model-invocation: true
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git branch *) Bash(git switch *) Bash(git ls-files *) Bash(git add *) Bash(git commit *) Bash(git mv *) Bash(git rev-parse *) Bash(date +%Y%m%d-%H%M) Bash(mkdir -p *) Bash(*backlog.py *)
---

# Migrate a backlog to the current layout

Arguments: $ARGUMENTS

`BL=~/.claude/skills/backlog/backlog.py` (run from the repo root). The layout it produces is described in the `backlog` skill (`~/.claude/skills/backlog/SKILL.md`, section Files).

1. **Check.** Stop if there is no `docs/backlog/BACKLOG.md` (nothing to migrate) or a task is `in-progress` (`$BL status --open`): finish or block it first. Run `$BL check` and show its lines; if it prints only `ok`, say the backlog is already current and stop.
2. **Dry run.** `$BL upgrade --dry-run` (pass `--tracked` through if given) and show the result: the CONFIG it would write (`tracked` is detected from `git ls-files docs/backlog`), what migrate folds, what clear archives and rotates, and stray files. With `--dry-run` in the arguments, stop here.
3. **Branch** (only when backlog files are tracked in git): if on main/master, `git switch -c backlog/$(date +%Y%m%d-%H%M)`. Never commit on main. Untracked other files in the tree are left alone; tracked uncommitted changes outside `docs/backlog/` stop the run (ask).
4. **Upgrade.** `$BL upgrade` (with `--tracked` if given). Show its lines.
5. **Stray files** (listed by upgrade as "not backlog state"): move each to `docs/` (`git mv` when tracked, else a plain move), keeping the name unless `docs/` already has one; then grep the repo outside `docs/backlog/` for the old path (scripts, docs, CLAUDE.md) and update those references. Mentions inside the backlog's own history stay as they are.
6. **Settings out of memory.** If the project's auto-memory has a note about the backlog (for example "backlog files are committed here"), say that `docs/backlog/CONFIG` now holds it, and update or delete that memory note.
7. **Verify.** `$BL check` prints `ok` (a note about a legacy `ARCHIVE.md` is fine); `$BL pending` gives the same count as before the upgrade; `$BL next` gives the same next IDs as before. Any difference: stop and report, do not commit.
8. **Commit** (tracked only): stage `docs/backlog` and the moved files by path, check the staged diff, commit `docs(backlog): move to the current backlog layout`. Do not push or merge (that is `/backlog-merge`).
9. **Report** in a few lines: CONFIG written, sizes before and after (`wc -c docs/backlog/*.md`), tasks archived, open tasks and notes left, files moved, the commit (or "not tracked: nothing committed").
