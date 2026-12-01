---
name: backlog
description: Turn a raw brain dump of project improvements into a traceable, dependency-ordered backlog, then execute it one task at a time with verification until every item is done or explicitly dropped. Resumes automatically if a backlog exists.
argument-hint: "[agent] [lean] [marathon] [silent] [yolo] [oneshot] [parallel=N] [paste brain dump | status | resume | audit | clear | clear all | list [all] | inbox [plan] | todo-sync [path] | migrate]"
disable-model-invocation: true
allowed-tools: Read Grep Glob Write Edit Bash(git status *) Bash(git diff *) Bash(git log *) Bash(git branch *) Bash(git switch *) Bash(git add *) Bash(git commit *) Bash(git show *) Bash(date +%Y%m%d-%H%M) Bash(git remote *) Bash(mkdir -p docs/backlog) Bash(*backlog.py *) Agent AskUserQuestion
---

# Backlog orchestrator

You turn an unstructured improvement dump into finished, verified work. You never lose an item.
State lives in files, not in conversation memory. Merging the finished branch to main is a separate skill: `/backlog-merge`.

## Live context

Git status:
!`git status --short --branch 2>/dev/null || echo "not a git repo"`

Raw input: $ARGUMENTS

**Helper:** `BL=~/.claude/skills/backlog/backlog.py` (run from the repo root; `--dir` for another folder). Use it for every bookkeeping step instead of hand-editing tables: `$BL next` (next free I-/T-IDs), `$BL pending`, `$BL status [--open]`, `$BL set T-xx <status> [sha]`, `$BL log "<line>"`, `$BL sort`, `$BL check`, `$BL clear`. Hand edits are only for writing new rows, specs and dumps. It needs only Python 3.7+ and the standard library: it runs on whatever `python3` pyenv resolves in the repo (its `.python-version`), installs nothing, so the version check before installs does not apply. If the repo pins a Python older than 3.7, prefix the call with `PYENV_VERSION=$(pyenv global)`.

**Execution mode** (parse first):
- The input may start with the flag words `agent`, `lean`, `marathon`, `silent`, `yolo`, `oneshot` and/or `parallel=N`, in any order. Strip them; the rest is the input (a dump, `resume`, empty, ...).
- `agent` -> AGENT mode. `lean` -> LEAN mode (includes AGENT). `marathon` -> MARATHON mode (includes LEAN; usually with `oneshot`). `parallel=N` (N >= 1) -> at most N subagents at once; N > 1 implies AGENT. **For any of these, read `reference/execution-modes.md` (next to this file) before PHASE 3.**
- `silent` -> no per-task progress lines. Combines with any mode.
- `yolo` -> decide and assume instead of asking: no CLARIFY step; "decide, note the assumption in LOG.md" (Hard rules). Pass it again on resume to keep it.
- `oneshot` -> `yolo` plus no approval gate: the plan is written and printed, treated as approved, and execution starts in the same turn. Applies to the whole run, including deltas from new dumps. Pass it again on resume to keep it.
- Default (no `yolo`): assume nothing and ask (CLARIFY step; mid-run rule in Hard rules). No mode flag -> MAIN mode.
- Flags can also come with the approval (`go lean silent parallel=3`, `go marathon`) and then replace the invocation's.
- The mode applies to this invocation only. `status`, `list`, `audit`, `inbox`, `clear`, `clear all`, `todo-sync`, `migrate` ignore it (except `todo-sync` followed by execution).

## Mode selection

- `docs/backlog/BACKLOG.md` missing -> backlog NONE.
- NONE + input -> PHASE 1. NONE + empty -> if `$BL pending` finds fragments, say so and offer `inbox plan`; else ask for the dump. Stop.
- Backlog + empty or `resume` -> PHASE 3 from the first runnable task (mention the pending count).
- `status` -> `$BL status` plus the pending count. Change nothing.
- `audit` -> PHASE 4 only.
- `list`, `inbox`, `inbox plan`, `clear`, `clear all`, `todo-sync`, `migrate` -> read `reference/maintenance.md` and follow it.
- Backlog + new dump -> OVERLAPPING DUMPS.

## Files

All in `docs/backlog/` (create it if missing):
- `BACKLOG.md`: short header, Status table, one Traceability table, task specs. **Open work only**: finished work leaves it on `clear`.
- `inbox.md`: verbatim dumps, append-only, `## Dump N (<date>)` headings, fragment lines `- I-NN text`. Side-notes (global rule) arrive as `- I-NN [bug|idea|error] text (date)` under `## Side-notes (<date>)`. Fully accounted-for dumps move to `inbox-archive/YYYY-MM.md` on `clear`.
- `LOG.md`: append-only, current period; rotated to `log/YYYY-MM.md` on `clear`.
- `archive/YYYY-MM.md`: finished tasks, their specs and traceability rows (a legacy single `ARCHIVE.md` is still read).
- `ABANDONED.md`: ideas that will not be done (`dropped` tasks, REJECTED fragments), one entry each: `T-xx / I-xx  title  (date)  reason`. Written when the task is dropped, not only on `clear`.
- `CONFIG` (optional, `key=value` lines, this repo's choices, so they live in the repo and not in memory): `tracked=true|false` (default false: the folder is git-excluded and never committed; true: it is committed, see Setup), `clear_after=20` (done tasks before PHASE 4 clears on its own), `verify=<commands or "see CLAUDE.md">`.
- Nothing else belongs in this folder (notes, fetched sources, idea lists go elsewhere in `docs/`).

**Setup** (every mode that writes; idempotent, no prompt):
1. `tracked=false` (default): if `docs/backlog/` is not a line in `$(git rev-parse --git-path info/exclude)`, append it. Never edit `.gitignore` for this. If `git ls-files docs/backlog` prints anything while `tracked` is not set, tell the user once: either add `tracked=true` to `CONFIG`, or `git rm -r --cached docs/backlog`.
2. `tracked=true`: no exclude entry. Task commits still never contain backlog files; the backlog state is committed once at the end of the run as `docs(backlog): <summary>`, on the work branch.

## Reading the files (token budget)

Never read `BACKLOG.md`, `LOG.md`, the inbox or the archives whole once they pass a few KB. Use: `$BL status --open`, `$BL pending`, `$BL next`, `grep -n '^### T-12' docs/backlog/BACKLOG.md` then `sed -n` for one spec, `tail -30 docs/backlog/LOG.md`, `grep -n 'I-123' docs/backlog/inbox.md`. Run `$BL check` at the start of a run; it flags a long header, unsorted rows, oversized files and too many done tasks (it suggests `migrate` or `clear`). A backlog in the old layout: suggest `/backlog-migrate` once, in one line, and go on.

## BACKLOG.md format

```
# Backlog
Branch: <current work branch only>   Created: <date>
Verify: <one short line, or "see CLAUDE.md § Commands">

## Status
| ID | Title | Size | Depends | Status | Commit |
|----|-------|------|---------|--------|--------|
| T-01 | ... | S/M/L | - | todo | |

## Traceability
| Fragment | Excerpt | Outcome | Task / reason |
|----------|---------|---------|---------------|
| I-01 | "..." | TASK | T-01 |

## Tasks
### T-01 <title>
- Source: I-01, I-04
- Goal: <one sentence, observable outcome>
- Scope: <files/modules>
- Non-goals: <what NOT to touch>
- Approach: <3-6 concrete steps>
- Acceptance criteria: <testable checklist>
- Verification: <exact commands, plus manual check if relevant>
- Risks: <...>
```
Rules:
- **Header lines stay under 200 characters.** `Branch:` names only the current work branch; branch history goes to LOG.md (one run line per run, see PHASE 4). Long verify instructions belong in the repo's CLAUDE.md or a `## Verify` section, not the header.
- Status values: todo | in-progress | blocked | done | dropped. Status rows and specs are in **ascending ID order** (`$BL sort`).
- **One** Traceability table: new rows go into it (in order), never into new `## ... traceability (appended)` sections. Every fragment of a dump gets a row.
- Specs stay short (the template above, no essays); decisions and findings go to LOG.md.

## OVERLAPPING DUMPS (second and later dumps)

A new dump extends the backlog; it never restarts or rewrites it. Nothing is implemented in the intake turn.
1. **Append** the dump to `inbox.md` under `## Dump N (<date -u>)`, fragment IDs from `$BL next`.
2. **Classify** only the new fragments (outcomes as in PHASE 1), against all existing fragments, tasks and specs, archives included (grep them). Same idea as an existing fragment -> MERGED (name it; if that task is done, say so and don't recreate it).
3. **Place** each TASK fragment: fits a `todo` task -> add it to that task's Source and adjust the spec; fits an `in-progress`/`done`/`blocked` task -> never touch it, make a new task (Depends on the old one if it builds on it); otherwise a new task (ID from `$BL next`); contradicts a `todo` spec or the code -> CONFLICT, ask. Unless `yolo`, run the CLARIFY step first.
4. **Order**: re-sort only `todo` tasks by dependency, then value/effort; never change other rows, IDs, statuses or hashes. Then `$BL sort`.
5. **Approval**: present only the delta (NEW / CHANGED) and open questions. With `oneshot`: present it and continue.
6. Execution continues from the first runnable `todo` task on the recorded branch (or a new one if that branch is merged: PHASE 3).

## PHASE 1: Intake (no code changes)

1. Save the raw dump verbatim to `inbox.md`, split into atomic fragments (one idea each, the user's wording), IDs from `$BL next`.
2. Explore the repo enough to ground the plan: structure, conventions, the files each idea touches, the CLAUDE.md files, the real verification commands (never invent them).
3. Classify every fragment: TASK, MERGED (name the other), CONFLICT (explain), UNCLEAR (needs a decision), REJECTED (reason; also an `ABANDONED.md` entry). Every fragment gets a traceability row.
   **CLARIFY step (default; skipped with `yolo`):** do not assume anything. Prepare questions for every real gap: scope, behaviour and edge cases, approach, naming, acceptance criteria, priority, out of scope, every CONFLICT/UNCLEAR. At least one per TASK fragment that has a choice in it (none: say so in one line). Each: 2-4 concrete options, the recommended one first and marked. Ask with `AskUserQuestion` (4 per call, repeat), then STOP. Record answers in the specs and in LOG.md under "Decisions (clarify)". At most one follow-up round.
4. Group TASK fragments into tasks: one coherent, reviewable change each (one commit, under ~300 changed lines, under ~8 files). Split larger ones, don't bundle unrelated ideas. Order by dependency, then value/effort; risky refactors first. Mark independent tasks `parallel-safe`.
5. Write the rows and specs into `BACKLOG.md`, then `$BL sort`.
6. Ask only about CONFLICT/UNCLEAR items that block planning, in one message with a recommended default each.
7. STOP and present: the task list (ID, title, size, depends), the traceability summary, the open questions, and `Reply go [agent] [lean] [marathon] [silent] [parallel=N] to run (current: <flags or none>)`. With `oneshot`: no wait; end with `oneshot: running <N> tasks (<flags or none>)` and go to PHASE 3.

## PHASE 2: Approval gate

With `oneshot` it is auto-passed. Otherwise execute only after the user approves (`go`, "approved", "looks good") or amends the plan; flag words in the reply replace the invocation's. Apply amendments first. Default: all approved tasks in order, stopping on a failure.

## PHASE 3: Execute (one task at a time)

Confirm repo and branch (`git branch --show-current`, `git remote -v`). If on main/master, or the recorded branch is already merged into main, create a new work branch `backlog/<YYYYMMDD-HHMM>` (from `date +%Y%m%d-%H%M`, never hand-typed; append `-2`, `-3` on a clash) and write it into the `Branch:` line. **Never commit to main/master** (backlog bookkeeping included). Respect uncommitted changes in the tree: never stash, restore or reset; stage only the task's own files by path (never `git add -A`). If unrelated uncommitted changes overlap a task's files, set it `blocked` and ask. Before any package install, check the runtime against the project's version files; on a mismatch, stop and ask.

For each task in order, skipping `done`/`dropped` and tasks with unfinished dependencies:
1. `$BL set T-xx in-progress`.
2. Read the task's spec (grep + sed) and the files it names. Work only on its scope; something outside it becomes a new inbox fragment (ID from `$BL next`), not a fix.
3. Implement the smallest change that meets the acceptance criteria, following the repo's conventions; add or update tests for behaviour changes.
4. Verify: the task's verification plus the project's lint/build/test commands; read the real output.
   - Pass: continue.
   - Blocked by permissions or sandbox (install, network, denied command): do not retry or work around it; `blocked`, log the exact error, and give the blocked report (`reference/execution-modes.md`).
   - Other failure: fix and retry, at most 3 attempts; then `blocked`, log the error, move on to the next independent task. Never mark done on a failing or unrun check.
5. Review `git diff` against each acceptance criterion: scope creep, debug leftovers, unrelated formatting.
6. Stage by path, check the staged diff, commit: `<type>(T-xx): <message>` (type: feat, fix, refactor, docs, test, chore, perf, build, ci, style; no emojis; a repo's own rules on task IDs in messages win). Do not push. A later fix to an unpushed earlier task amends or squashes into it; no fixup commits.
7. `$BL set T-xx done <hash>` and `$BL log "- T-xx <hash>: <files>; <checks and result>; <deviation if any>"` (one line; more only for a deviation or a block). Unless `silent`, print one line: `[<done>/<total>] T-xx done  <hash>  <title>` (or `blocked  <reason>`). Nothing else per task. With TODO sync, apply its ticking rule.
8. If the task changed an assumption of a later task, update that spec now and log it.

**MAIN mode** implements and verifies in the main thread; a subagent only for read-heavy investigation (model rules in `reference/execution-modes.md`). AGENT, LEAN and MARATHON: follow `reference/execution-modes.md`.

Context hygiene (all but MARATHON): if the context grows large, finish the current task, make sure status and log are current, and tell the user to `/compact` or start a fresh session and `/backlog resume`.

## PHASE 4: Final audit (when no runnable `todo` task is left)

1. For each fragment of this run's dumps: its task is `done` (the commit exists and touches the expected files: `git show --stat`), or MERGED/REJECTED/dropped with a reason, or still open.
2. Run the full project verification once more.
3. `$BL log "run <date> <branch> T-a..T-b: <n> done, <n> blocked; gate <pass/fail>"` (the branch history lives here, not in the header). If the done count is over `clear_after` (CONFIG, default 20), run `$BL clear`. Then `$BL check`.
4. With `tracked=true`: commit the backlog files on the work branch: `docs(backlog): <summary>`.
5. Report: completed (with commits), blocked (reason, what is needed), dropped/rejected/unclear (reasons), new fragments found during the work, not verified (and why), the page or story to check by hand for UI changes. State plainly whether every fragment is accounted for; list any gaps. To land the work: `/backlog-merge`.

## Hard rules

- Never claim something is done without its verification run and passed.
- `clear` archives only `done` tasks; abandoned ideas go to `ABANDONED.md`, never the archive.
- Never delete or reword inbox fragments, never lose a traceability row (`clear` moves rows, it does not drop them). IDs are never reused.
- Never expand scope silently: new work is a new fragment.
- Never push, force-push, merge to main/master (that is `/backlog-merge`, on request), rewrite pushed history, or touch files outside the repo.
- By default ask instead of assuming, at intake and mid-run (a task whose spec leaves a choice open is `blocked` with the question; the run goes on). With `yolo`/`oneshot`: decide, log the assumption, continue.
- Reports are short: the status table, then exceptions. No narration of routine steps.
