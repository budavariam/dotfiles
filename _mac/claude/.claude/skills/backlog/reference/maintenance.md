# Maintenance commands: list, inbox, clear, clear all, todo-sync, migrate

Read this file only when the input is one of these commands. `backlog.py` is in the skill's own folder (`~/.claude/skills/backlog/backlog.py`); call it as `python3 <skill dir>/backlog.py <command>` from the repo root (`--dir` for another backlog folder).

## LIST (`list`, `list all`)

Read-only. `backlog.py status`, grouped by status in this order: in-progress, blocked, todo, done, dropped (skip empty groups). One line per task: `T-xx  [size]  title  (deps: T-yy)  [commit]`. Then, under "Open fragments", the traceability rows with outcome UNCLEAR, CONFLICT or open (`I-xx  excerpt`). With `list all`, also the tasks in `archive/*.md` (and a legacy `ARCHIVE.md`) and `ABANDONED.md`: grep them for `^| T-`, do not read them whole. Backlog NONE: say so.

## INBOX (`inbox`, `inbox plan`)

Pending fragments: `backlog.py pending` (inbox and inbox-archive IDs that no backlog, archive or abandoned file mentions).
- `inbox` (read-only): print each pending fragment as `I-xx  [tag]  text  (date)`, found with `grep -n 'I-NN' docs/backlog/inbox.md`. None: say so. The pending count is also mentioned on `status`, `list` and `resume`.
- `inbox plan`: turn the pending fragments into tasks. They are already in the inbox, so do not append or reword them. Backlog NONE: PHASE 1 from step 2. Backlog exists: OVERLAPPING DUMPS from step 2. The CLARIFY step and approval gate apply as usual; a `[bug|idea|error]` tag is context for the spec only.

## CLEAR (`clear`)

`backlog.py clear` (try `--dry-run` first when unsure). It:
1. moves every `done` row and its `### T-xx` spec to `archive/YYYY-MM.md` under `## Cleared <date>`, together with the traceability rows whose tasks are all finished (rows of open tasks and UNCLEAR/CONFLICT/open rows stay);
2. moves `dropped` rows and specs to `ABANDONED.md` (reason: see LOG), together with the traceability rows whose tasks are all abandoned and the REJECTED rows;
3. rotates LOG.md into `log/YYYY-MM.md`; the new LOG.md carries over the lines that mention still-open tasks;
4. moves inbox dumps whose fragments are all accounted for (none pending, none tied to open work) to `inbox-archive/YYYY-MM.md`;
5. sorts what is left.
`todo`, `in-progress` and `blocked` tasks stay. A remaining task that depends on an archived `done` task keeps the Depends entry (satisfied). A dependency on a `dropped` task stays unsatisfied: mark that dependent `blocked` and ask.
Report its one-line result. If nothing was `done` or `dropped`, it says so and changes nothing.

## CLEAR ALL (`clear all`)

Only when the input is exactly that. `backlog.py clear --all`: `done` -> archive as above; every other task (`todo`, `in-progress`, `blocked`, `dropped`) -> `ABANDONED.md` with `abandoned from: <status>`. For `in-progress`, mention any uncommitted changes in the tree and leave them alone (never stash, restore or reset). IDs are never reused afterwards. Report its one-line result.

## TODO SYNC (`todo-sync [path]`, explicit opt-in only)

`TODO.md` is never read, written, or used as intake unless the input starts with `todo-sync`.
1. Read `TODO.md` at the repo root (or the given path). Missing: say so and stop.
2. Collect unchecked checkbox lines (`- [ ] ...`, nested too) with no `[backlog:...]` tag. None: report and stop.
3. Treat them as a new dump: save them verbatim to the inbox as new fragments, then PHASE 1 (the approval gate still applies).
4. After the plan is written, tag each source line in place: ` [backlog:T-03]` (several: `[backlog:T-03,T-04]`); a non-TASK fragment gets `[backlog:I-05 UNCLEAR]` (or MERGED/REJECTED/CONFLICT). Change nothing else.
5. Ticking: when a task becomes `done`, flip `- [ ]` to `- [x]` on lines tagged with it only when every task on the line is `done` or `dropped`. Non-TASK tags and untagged lines are never ticked.
6. `TODO.md` edits are working state: never stage them in task commits. Report which lines were tagged and ticked.

## MIGRATE (one time, for a backlog made by an older version of this skill)

Easiest: the `/backlog-migrate` skill (or `backlog.py upgrade`, which does CONFIG, migrate, clear and lists stray files in one go). By hand, when `backlog.py check` reports a long header line or appended traceability sections: `backlog.py migrate --dry-run`, then `backlog.py migrate`. It keeps only the current branch in the `Branch:` line (the old line goes to LOG.md), moves a long `Verify:` to a `## Verify` section, folds `## Dump N traceability (appended)` sections into the one Traceability table, and sorts. Then run `clear` to archive finished work. A legacy single `ARCHIVE.md` stays where it is and is still read; new clears go to `archive/`.
