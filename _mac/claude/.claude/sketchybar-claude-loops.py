#!/usr/bin/env python3
"""Track Claude Code loops (/loop, /bv-loop) for the SketchyBar AI item, from hook events.

Hooks pipe JSON on stdin. Handled events:
  PostToolUse ScheduleWakeup  self-paced loop: write/update LOOP_DIR/<session_id>.json; stop=true removes it
  PostToolUse CronCreate      recurring job: write LOOP_DIR/<session_id>.cron-<job id>.json (one-shots are ignored)
  PostToolUse CronDelete      remove that job's file
  SessionEnd                  remove every loop file of the session
State files are compact JSON (the bar's shell plugin greps them):
  {"mode":"dynamic"|"cron","prompt":..,"done":N,"max":N|null,"next_at":epoch|null,"schedule":..,"updated_at":epoch}
"done" counts finished iterations. For /bv-loop it comes from "--iter K" in the wakeup prompt and the cap from
"--max N"; for a plain /loop it is counted here. Cron firings make no tool call, so cron loops have no count.
LOOP_DIR / SKETCHYBAR are overridable for tests.
"""
import glob
import json
import os
import re
import subprocess
import sys
import time

LOOP_DIR = os.environ.get("LOOP_DIR", "/tmp/claude-loops.d")
SKETCHYBAR = os.environ.get("SKETCHYBAR", "/opt/homebrew/bin/sketchybar")


def flag(prompt, name):
    m = re.search(r"--%s[ =](\d+)" % name, prompt or "")
    return int(m.group(1)) if m else None


def read(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write(path, state):
    os.makedirs(LOOP_DIR, exist_ok=True)
    state["updated_at"] = int(time.time())
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, separators=(",", ":"))
    os.replace(tmp, path)  # atomic: the bar never reads a half-written file


def remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def handle(event):
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("session_id") or "")) or "unknown"
    base = os.path.join(LOOP_DIR, sid)
    if event.get("hook_event_name") == "SessionEnd":
        for path in glob.glob(base + ".json") + glob.glob(base + ".cron-*.json"):
            remove(path)
        return
    tool = event.get("tool_name")
    inp = event.get("tool_input") or {}
    resp = event.get("tool_response") if isinstance(event.get("tool_response"), dict) else {}
    now = int(time.time())

    if tool == "ScheduleWakeup":
        path = base + ".json"
        if inp.get("stop"):
            remove(path)
            return
        prev = read(path)
        prompt = str(inp.get("prompt") or prev.get("prompt") or "")
        done = flag(prompt, "iter")
        if done is None:
            done = int(prev.get("done") or 0) + 1
        cap = flag(prompt, "max")
        delay = min(3600, max(60, int(inp.get("delaySeconds") or 60)))  # the runtime clamps the same way
        write(path, {"mode": "dynamic", "prompt": prompt, "done": done,
                     "max": cap if cap is not None else prev.get("max"),
                     "next_at": now + delay, "schedule": None})
    elif tool == "CronCreate":
        job = re.sub(r"[^A-Za-z0-9_-]", "", str(resp.get("id") or ""))
        if not job or inp.get("recurring") is False:
            return
        next_ms = resp.get("nextFireAt")
        write(base + ".cron-%s.json" % job, {
            "mode": "cron", "prompt": str(inp.get("prompt") or ""), "done": None, "max": None,
            "next_at": int(next_ms) // 1000 if isinstance(next_ms, (int, float)) else None,
            "schedule": str(inp.get("cron") or "")})
    elif tool == "CronDelete":
        job = re.sub(r"[^A-Za-z0-9_-]", "", str(inp.get("id") or ""))
        if job:
            remove(base + ".cron-%s.json" % job)


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if isinstance(event, dict):
        handle(event)
    try:
        subprocess.run([SKETCHYBAR, "--trigger", "claude_update"], capture_output=True, timeout=5)
    except Exception:
        pass


if __name__ == "__main__":
    main()
