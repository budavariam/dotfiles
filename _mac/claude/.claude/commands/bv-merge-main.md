---
description: Fast-forward merge current branch to main; optional --gate (full checks) and --verify (review first)
argument-hint: "[--gate] [--verify]"
---

Fast-forward merge the current branch into the main branch. Arguments: $ARGUMENTS

Default is fast: no checks, no review. Only do the optional steps when the flag is present.

1. Resolve `<branch>` (`git branch --show-current`) and `<main>` (`git symbolic-ref --short refs/remotes/origin/HEAD | sed 's|origin/||'`, else `main`, else `master`). Stop if `<branch>` is `<main>`.
2. Stop if the working tree is dirty (`git status --porcelain`) or `<branch>` is not rebased on `<main>` (`git merge-base --is-ancestor <main> <branch>`). Do not rebase or stash for me.
3. **`--gate`** only: run the `/bv-validate` checks (runtime version first, then format, lint, type-check, tests, build). Stop on any failure.
4. **`--verify`** only: run the `code-review` skill on `<main>..<branch>`. Show the findings, then ask whether to merge. Stop unless I confirm; fix nothing unless asked.
5. `git checkout <main> && git merge --ff-only <branch>`. Do not push unless asked.
6. Report commit hashes. If `--gate` was not passed, say the gate was skipped; list untested areas only when `--gate` ran.
