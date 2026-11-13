---
description: Like /loop, with an optional iteration cap and progress shown in the SketchyBar AI item
argument-hint: "[interval] [--max N] <prompt or /command>"
---

Run a prompt repeatedly, self-paced or on a fixed interval, optionally capped at N iterations. Arguments: $ARGUMENTS

Progress is tracked by the `ScheduleWakeup` PostToolUse hook (`~/.claude/sketchybar-claude-loops.py`), which reads `--iter` and `--max` from the wakeup prompt. So the wakeup prompt must carry them exactly as below; never track the count anywhere else.

1. Parse the arguments, in this order, each optional except the task:
   - **interval**: a leading token like `90s`, `5m`, `1h`. Convert to seconds. Valid range 60–3600 s (the `ScheduleWakeup` limit); round anything shorter up to 60 s. Over 1h: stop and tell me to use `/loop` (cron) instead, which the bar shows without a count.
   - **`--max N`**: iteration cap, N ≥ 1.
   - **`--iter K`**: iterations already done; internal, written by this command into the wakeup prompt. Missing means 0.
   - **task**: everything left (a prompt or a `/command`). Empty: stop and ask what to loop.
2. Run the task once now: this is iteration K+1. Do the work fully, as if I had typed the task.
3. Decide whether to continue:
   - `--max N` given and K+1 ≥ N: call `ScheduleWakeup` with `stop: true` and report `Loop finished: N/N`.
   - The task's own goal is reached (e.g. "until CI is green" and it is green), or I asked to stop: call `ScheduleWakeup` with `stop: true` and say why.
   - Otherwise call `ScheduleWakeup` with:
     - `prompt`: `/bv-loop [interval] [--max N] --iter <K+1> <task>`, the original interval and cap unchanged, task verbatim.
     - `delaySeconds`: the interval if given; else pick one yourself following the tool's own guidance (cache window, what is being waited on).
     - `reason`: one short sentence, including the progress (e.g. `iteration 3/10, waiting for CI`).
     - `noop`: true if this iteration changed nothing worth reporting.
4. End each iteration with one line: `Loop <K+1>[/N]: <result>`, then the next wakeup time or "finished".

If I say "stop the loop" (or similar) between iterations, call `ScheduleWakeup` with `stop: true`; that also clears it from the bar.
