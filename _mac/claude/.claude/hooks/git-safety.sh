#!/usr/bin/env bash
# PreToolUse(Bash) hook: block force-push, and amend of an already-pushed commit.
# Exit 2 = block; stderr is shown to Claude.
INPUT=$(cat)
CMD=$(jq -r '.tool_input.command // empty' <<<"$INPUT")
CWD=$(jq -r '.cwd // empty' <<<"$INPUT")
[[ -z "$CMD" ]] && exit 0

if grep -Eq 'git[^;&|]*[[:space:]]push([[:space:]][^;&|]*)?[[:space:]](--force|--force-with-lease|-[a-zA-Z]*f[a-zA-Z]*)([[:space:]=]|$)' <<<"$CMD"; then
  echo "Blocked: force-push. Add a new commit instead; if a force-push is really wanted, ask the user to run it with '! <command>'." >&2
  exit 2
fi

if grep -Eq 'git[^;&|]*[[:space:]]commit[^;&|]*--amend' <<<"$CMD"; then
  [[ -n "$CWD" ]] && cd "$CWD" 2>/dev/null
  if [[ -n "$(git branch -r --contains HEAD 2>/dev/null)" ]]; then
    echo "Blocked: HEAD is already pushed (git branch -r --contains HEAD). Make a new commit instead of amending." >&2
    exit 2
  fi
fi
exit 0
