#!/usr/bin/env bats
# Tests for claude/.claude/sketchybar-claude-loops.py (loop state files for the sketchybar AI item)
# Run: bats _mac/tests/claude     (brew install bats-core jq python3)

SCRIPT="$BATS_TEST_DIRNAME/../../claude/.claude/sketchybar-claude-loops.py"

setup() {
  export LOOP_DIR="$BATS_TEST_TMPDIR/loops"
  export SB_LOG="$BATS_TEST_TMPDIR/sb.log"
  export SKETCHYBAR="$BATS_TEST_TMPDIR/sketchybar-stub"
  printf '#!/bin/sh\necho "$@" >> "$SB_LOG"\n' > "$SKETCHYBAR"
  chmod +x "$SKETCHYBAR"
}

# post <tool> <tool_input json> [tool_response json] [session]: a PostToolUse event on stdin
post() {
  printf '{"session_id":"%s","hook_event_name":"PostToolUse","tool_name":"%s","tool_input":%s,"tool_response":%s}' \
    "${4:-abc}" "$1" "$2" "${3:-{\}}" | python3 -I "$SCRIPT"
}
wake() { post ScheduleWakeup "{\"delaySeconds\":${2:-120},\"prompt\":\"$1\",\"reason\":\"r\"}" '{}' "${3:-abc}"; }
field() { jq -r ".$2" "$LOOP_DIR/$1"; }

@test "plain /loop wakeups count iterations themselves" {
  wake "/loop check ci"
  wake "/loop check ci"
  [ "$(field abc.json done)" = "2" ]
  [ "$(field abc.json max)" = "null" ]
  [ "$(field abc.json mode)" = "dynamic" ]
}

@test "/bv-loop takes done from --iter and the cap from --max" {
  wake "/bv-loop 5m --max 10 --iter 3 check ci"
  [ "$(field abc.json done)" = "3" ]
  [ "$(field abc.json max)" = "10" ]
}

@test "next_at is now + delay, clamped to 60..3600" {
  before=$(date +%s)
  wake "/loop x" 10
  [ "$(field abc.json next_at)" -ge $((before + 60)) ]
  wake "/loop x" 99999
  [ "$(field abc.json next_at)" -le $(( $(date +%s) + 3600 )) ]
  [ "$(field abc.json next_at)" -ge $((before + 3600)) ]
}

@test "state is compact JSON (the bar greps it)" {
  wake "/loop x" 120
  grep -q '"mode":"dynamic"' "$LOOP_DIR/abc.json"
  grep -Eq '"next_at":[0-9]+' "$LOOP_DIR/abc.json"
}

@test "stop removes the session's dynamic loop" {
  wake "/loop x"
  post ScheduleWakeup '{"stop":true}'
  [ ! -e "$LOOP_DIR/abc.json" ]
}

@test "sessions are tracked separately" {
  wake "/loop a" 120 one
  wake "/loop b" 120 two
  post ScheduleWakeup '{"stop":true}' '{}' one
  [ ! -e "$LOOP_DIR/one.json" ]
  [ -e "$LOOP_DIR/two.json" ]
}

@test "recurring CronCreate writes a cron file, CronDelete removes it" {
  post CronCreate '{"cron":"*/5 * * * *","prompt":"check"}' '{"id":"j1","nextFireAt":1798773420000}'
  [ "$(field abc.cron-j1.json mode)" = "cron" ]
  [ "$(field abc.cron-j1.json schedule)" = "*/5 * * * *" ]
  [ "$(field abc.cron-j1.json next_at)" = "1798773420" ]
  post CronDelete '{"id":"j1"}' '{"id":"j1"}'
  [ ! -e "$LOOP_DIR/abc.cron-j1.json" ]
}

@test "one-shot CronCreate (a reminder, not a loop) is ignored" {
  post CronCreate '{"cron":"17 4 1 1 *","prompt":"x","recurring":false}' '{"id":"j2"}'
  [ ! -e "$LOOP_DIR/abc.cron-j2.json" ]
}

@test "SessionEnd removes every loop of that session only" {
  wake "/loop a"
  post CronCreate '{"cron":"*/5 * * * *","prompt":"c"}' '{"id":"j1"}'
  wake "/loop b" 120 other
  printf '{"session_id":"abc","hook_event_name":"SessionEnd"}' | python3 -I "$SCRIPT"
  [ ! -e "$LOOP_DIR/abc.json" ]
  [ ! -e "$LOOP_DIR/abc.cron-j1.json" ]
  [ -e "$LOOP_DIR/other.json" ]
}

@test "path characters in session or job ids cannot escape LOOP_DIR" {
  post CronCreate '{"cron":"* * * * *","prompt":"c"}' '{"id":"../../evil"}' '../x'
  [ -e "$LOOP_DIR/x.cron-evil.json" ]
  [ -z "$(ls "$BATS_TEST_TMPDIR" | grep evil)" ]
}

@test "triggers claude_update; malformed input does nothing" {
  wake "/loop x"
  grep -q -- '--trigger claude_update' "$SB_LOG"
  : > "$SB_LOG"
  printf 'not json' | python3 -I "$SCRIPT"
  [ ! -s "$SB_LOG" ]
}
