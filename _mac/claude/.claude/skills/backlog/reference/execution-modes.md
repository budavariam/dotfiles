# Execution modes (AGENT, LEAN, MARATHON) and the blocked report

Read this file only when the run uses `agent`, `lean`, `marathon` or `parallel=N`, or when a task is blocked by the environment.

## Model for spawned agents (all modes)

Set the Agent `model` from the task's Size:
- S -> `haiku`, M -> `sonnet`, L -> `sonnet`. In LEAN mode: S -> `haiku`, M -> `haiku`, L -> `sonnet`.
- Never above `sonnet`, whatever model the main thread runs on. Read-only investigation agents: `haiku` for simple lookups, else `sonnet`.
- An optional `Model:` line in the task spec overrides the default, still capped at `sonnet`.
- If a `haiku` attempt fails verification, the next attempt uses `sonnet`. There is no escalation beyond `sonnet`.

## AGENT mode

Every task's implementation is delegated to a subagent, to save main-thread tokens and run independent work in parallel. The main thread only orchestrates.
1. Pick the runnable tasks (status `todo`, all dependencies `done`). Tasks marked `parallel-safe` whose Scope files do not overlap may run together in one message (several Agent calls), but never more than `parallel=N` at once (default 1: one at a time, in order).
2. Per task: `backlog.py set T-xx in-progress`, then spawn a fresh `general-purpose` agent (not `fork`: it ignores the model override). Its prompt is self-contained: the full task spec, the repo conventions and verify commands, and these constraints: touch only the Scope files, do not commit or stage, do not touch `docs/backlog/`, report files changed and the commands it ran with results.
3. When agents return, the main thread does PHASE 3 steps 4-8 itself, task by task: run verification and read the real output, review `git diff` limited to that task's paths, stage by path, commit, set `done`, log. Never trust the agent's own "tests pass"; re-run.
4. If a parallel task fails because of another task's uncommitted changes, commit the others first, then re-verify. A genuine failure goes back to a new agent run (counts toward the 3 attempts, with escalation).
5. Blocked agents or environment errors follow the same blocked rules as MAIN mode.

## LEAN mode (save tokens)

AGENT mode plus the following. The fewest tokens on the main model, never a lower bar for "done".
- Always delegate implementation (no main-thread coding, no investigation agents). Cheapest models per the table above.
- Intake: classify every fragment as usual, but explore only as far as needed: the CLAUDE.md files and the build/test config, then only the files a task names. No broad searches.
- Agent prompts are minimal: the task spec, verify commands and constraints. Ask for a reply under 10 lines.
- Main thread per task: re-run only the task's verification plus the fast checks (lint/typecheck); the full test suite once, at the end. Review the staged diff once. Commit, set `done`.
- LOG.md: one line per task. Don't re-read files you just wrote or specs already in context. Don't print command output unless it failed.
- Checkpoint after every task (status, log, commit). A task you can't finish stays `in-progress` with a log line saying what is left. When a run ends early, the last line is `stopped: <done>/<total> done, remaining: T-xx, T-yy; /backlog resume continues`, also logged.

## MARATHON mode (long runs)

LEAN mode, except the main thread also hands off verification, diff review and the commit, so it never sees source, diffs or command output; it holds only the status table and one-line agent replies.
- Per task, two fresh `general-purpose` agents, one after the other:
  1. **Implementer** (model per the LEAN column): task spec, verify commands, constraints (Scope files only, no staging or committing, no `docs/backlog/`). Reply: one line, `files: <paths>`.
  2. **Verifier** (`haiku` for S, else `sonnet`; never the implementer): gets the task ID, acceptance criteria, Scope paths, verification commands plus fast checks, and the exact commit message. It runs the checks, reviews `git diff -- <Scope paths>` against each criterion, and only if everything passes stages by path and commits. It must not edit files. Reply exactly one line: `PASS <hash>`, `FAIL <reason>`, or `ENV <exact error>`.
- On `PASS`: `git show --stat --format=%h <hash>`; only Scope paths -> `done`, else treat as `FAIL`. On `FAIL`: a new implementer with the reason (counts toward the 3 attempts). On `ENV`: `blocked`, logged under `## Blockers` in the report format below; mid-run only the one-line progress line.
- `parallel=N`: implementers may run in parallel; verifiers one at a time, so each commit holds only its own task.
- The main thread's only file edits are through `backlog.py` (status, log).
- Never stop for context size and never ask for `/compact`: after a compaction, read `backlog.py status --open` and `tail -30 docs/backlog/LOG.md`, then continue. Do not re-plan.
- The run ends when no task is runnable. PHASE 4's full verification is delegated to one `sonnet` verifier replying `PASS` or `FAIL <check>`. The report adds a **Blockers** section: one `! <command>` line per unique command, with every task it unblocks, in the order to run them. Last line: `run the commands above, then /backlog marathon resume` (keep `oneshot` if it was passed).

## Blocked-by-environment report

Never ask whether to proceed and never write a vague line like "you'll need to run the install yourself". Continue with tasks that don't depend on the blocked one. In the same message, and again in the final report, give each blocker as:
- Blocked task(s) and what the command unblocks (e.g. "T-01; unblocks T-02, T-05").
- The exact command in a copyable `! <command>` line, with the real package manager (from the lockfile: `pnpm-lock.yaml` -> `pnpm`, `package-lock.json` -> `npm`, `yarn.lock` -> `yarn`; never guess) and exact package names/versions for an add. Prefix `cd <dir> &&` for a subdirectory, and the runtime switch (`nvm use &&`) when needed.
- Why it was blocked, quoting the error in one line.
- How to resume: "run it, then `/backlog resume`".

Example: `T-01 blocked: sandbox cannot reach registry.npmjs.org (ENOTFOUND). Unblocks T-02, T-05. Run: ! cd web && nvm use && pnpm install   then: /backlog resume`
