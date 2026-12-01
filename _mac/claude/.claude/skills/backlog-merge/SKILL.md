---
name: backlog-merge
description: Land a finished backlog branch: archive the done backlog tasks (rotating the log and inbox) on the branch, then fast-forward merge it into main. Optional --gate (full checks first) and --verify (review first). Never pushes.
argument-hint: "[--gate] [--verify] [--keep] [branch]"
disable-model-invocation: true
allowed-tools: Read Grep Glob Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git branch *) Bash(git switch *) Bash(git checkout *) Bash(git merge *) Bash(git merge-base *) Bash(git add *) Bash(git commit *) Bash(git show *) Bash(git rev-parse *) Bash(git rev-list *) Bash(git symbolic-ref *) Bash(*backlog.py *) Skill
---

# Merge a backlog branch to main

Arguments: $ARGUMENTS

Fast by default: no checks, no review; only the flags add them. `BL=~/.claude/skills/backlog/backlog.py` (the helper of the `backlog` skill). A repo without `docs/backlog/BACKLOG.md` gets a plain fast-forward merge (steps 1, 2, 3, 5, 6).

1. **Resolve.** `<branch>`: the argument, else `git branch --show-current`. `<main>`: `git symbolic-ref --short refs/remotes/origin/HEAD` with the `origin/` prefix dropped, else `main`, else `master`. Stop if `<branch>` is `<main>`. If `<branch>` is not checked out, `git switch <branch>`.
2. **Preconditions.** Stop, with the reason, if:
   - tracked files have uncommitted changes (`git status --porcelain --untracked-files=no` prints anything): untracked files do not count;
   - `<main>` is not an ancestor of `<branch>` (`git merge-base --is-ancestor <main> <branch>`): say it needs a rebase or merge first; do not rebase, merge or stash on your own;
   - nothing to merge (`git rev-list --count <main>..<branch>` is 0).
3. **Optional checks.**
   - `--gate`: run the project's full checks (the `bv-validate` skill, or the repo's documented gate in CLAUDE.md; runtime version first). Stop on any failure.
   - `--verify`: run the `code-review` skill on `<main>..<branch>`, show the findings, ask whether to go on; stop unless confirmed. Fix nothing unless asked.
4. **Backlog** (skipped with `--keep`, or when there is no backlog), on `<branch>`, before the merge, so nothing is ever committed on `<main>`:
   - `$BL status --open`: list any `todo`/`in-progress`/`blocked` tasks; they stay in the backlog and go on later (say so in the report; it does not stop the merge).
   - `$BL clear`: archives the `done` tasks with their specs and traceability rows to `archive/YYYY-MM.md`, `dropped` ones to `ABANDONED.md`, rotates LOG.md and the fully accounted inbox dumps. Report its line.
   - `$BL log "merged <branch> into <main> (ff) <date>"`, then `$BL check`.
   - If `docs/backlog/CONFIG` has `tracked=true`: `git add docs/backlog` and commit `docs(backlog): archive the tasks of <branch>` (only backlog files staged). Otherwise the folder is git-excluded: nothing to commit.
5. **Merge.** `git switch <main> && git merge --ff-only <branch>`. Never push, never force; leave `<branch>` in place.
6. **Report** in a few lines: the merged range (`<old main>..<new main>`, commit count), how far `<main>` is ahead of its remote (`git status -sb` first line), the backlog clear line, open tasks left and the pending fragment count (`$BL pending`), and whether `--gate` ran ("gate skipped" otherwise). To publish: `git push` (only when the user asks).
