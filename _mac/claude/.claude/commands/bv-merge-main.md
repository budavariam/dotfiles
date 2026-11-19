---
description: Verify gate and fast-forward merge current branch to main
---

1. Run `node --version` and ensure it matches .nvmrc (nvm use if not).
2. Run format, type-check, lint, tests, build. Stop on any failure.
3. Confirm working tree is clean and branch is rebased on main.
4. `git checkout main && git merge --ff-only <branch>`. Do not push unless asked.
5. Report commit hashes and any untested areas (browser, live API).
