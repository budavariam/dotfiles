#!/usr/bin/env bash

input=$(cat)

# Extract fields from JSON input
model=$(echo "$input" | jq -r '.model.display_name // "unknown"')
used_pct=$(echo "$input" | jq -r '.context_window.used_percentage // empty')
cwd=$(echo "$input" | jq -r '.workspace.current_dir // "."')

# Current folder basename from working directory
folder=$(basename "$cwd")

# Colors matching oxide.zsh-theme (256-color ANSI)
C_TURQUOISE=$'\033[38;5;73m'   # branch name
C_ORANGE=$'\033[38;5;179m'     # ● unstaged
C_LIMEGREEN=$'\033[38;5;107m'  # ✚ staged
C_RED=$'\033[38;5;167m'        # ● untracked
C_RESET=$'\033[0m'

# Git branch + status indicators (skip optional locks to avoid blocking)
git_branch=$(git -C "$cwd" --no-optional-locks branch --show-current 2>/dev/null)
if [ -z "$git_branch" ]; then
  git_section="git:?"
else
  git_indicators=""
  porcelain=$(git -C "$cwd" --no-optional-locks status --porcelain 2>/dev/null)
  echo "$porcelain" | grep -qm1 '^.[MADRCU]' 2>/dev/null && git_indicators="${git_indicators} ${C_ORANGE}●${C_RESET}"
  echo "$porcelain" | grep -qm1 '^[MADRCU]'  2>/dev/null && git_indicators="${git_indicators} ${C_LIMEGREEN}✚${C_RESET}"
  echo "$porcelain" | grep -qm1 '^??'        2>/dev/null && git_indicators="${git_indicators} ${C_RED}●${C_RESET}"
  ahead=$(git -C "$cwd" --no-optional-locks rev-list @{upstream}..HEAD --count 2>/dev/null)
  behind=$(git -C "$cwd" --no-optional-locks rev-list HEAD..@{upstream} --count 2>/dev/null)
  [ -n "$behind" ] && [ "$behind" -gt 0 ] && git_indicators="${git_indicators} ${C_ORANGE}↓${behind}${C_RESET}"
  [ -n "$ahead"  ] && [ "$ahead"  -gt 0 ] && git_indicators="${git_indicators} ${C_LIMEGREEN}↑${ahead}${C_RESET}"
  # Local-only marker: no upstream and no same-named remote branch (nothing shown once pushed)
  if ! git -C "$cwd" --no-optional-locks rev-parse --verify --quiet '@{upstream}' >/dev/null 2>&1 \
    && [ -z "$(git -C "$cwd" --no-optional-locks for-each-ref --count=1 --format=x "refs/remotes/*/${git_branch}" 2>/dev/null)" ]; then
    git_indicators="${git_indicators} ${C_RED}⌂local${C_RESET}"
  fi
  git_section="git:${C_TURQUOISE}${git_branch}${C_RESET}${git_indicators}"
fi

# Context progress bar (10 chars wide)
if [ -n "$used_pct" ]; then
  filled=$(echo "$used_pct" | awk '{printf "%d", int($1 / 10 + 0.5)}')
  [ "$filled" -lt 0 ] 2>/dev/null && filled=0
  [ "$filled" -gt 10 ] 2>/dev/null && filled=10
  empty=$((10 - filled))
  bar=""
  for i in $(seq 1 "$filled"); do bar="${bar}█"; done
  for i in $(seq 1 "$empty"); do bar="${bar}░"; done
  pct_display=$(echo "$used_pct" | awk '{printf "%.0f%%", $1}')
  context_section="${bar} ${pct_display}"
else
  context_section="░░░░░░░░░░ -"
fi

# Subagent info: shown only when the agent field is present in the JSON input
# Note: Claude Code statusLine JSON does not expose aggregate task/agent counts,
# so the [tasks | agents] section is built from what is available.
agent_name=$(echo "$input" | jq -r '.agent.name // empty')
if [ -n "$agent_name" ]; then
  agent_section=" | [agent: ${agent_name}]"
else
  agent_section=""
fi

# Backlog skill progress: shown only when docs/backlog/BACKLOG.md exists
backlog_section=""
backlog_file="$cwd/docs/backlog/BACKLOG.md"
if [ -f "$backlog_file" ]; then
  backlog_stats=$(awk -F'|' '/^\| *T-[0-9]+ *\|/ {
    gsub(/ /, "", $2); gsub(/ /, "", $6); total++
    if ($6 == "done" || $6 == "dropped") done++
    else if ($6 == "in-progress") cur = $2
    else if ($6 == "blocked") blocked++
  } END { if (total) printf "%d/%d %s %d", done, total, cur, blocked }' "$backlog_file")
  if [ -n "$backlog_stats" ]; then
    read -r b_prog b_cur b_blocked <<< "$backlog_stats"
    [ -z "$b_blocked" ] && { b_blocked="$b_cur"; b_cur=""; }
    b_color="$C_TURQUOISE"
    [ "${b_prog%/*}" = "${b_prog#*/}" ] && b_color="$C_LIMEGREEN"
    backlog_section=" | backlog:${b_color}${b_prog}${C_RESET}"
    [ -n "$b_cur" ] && backlog_section="${backlog_section} ${C_ORANGE}${b_cur}${C_RESET}"
    [ "${b_blocked:-0}" -gt 0 ] 2>/dev/null && backlog_section="${backlog_section} ${C_RED}!${b_blocked}${C_RESET}"
  fi
fi

# Snapshot for the sketchybar claude dropdown (tiny write, one file per session)
session_id=$(echo "$input" | jq -r '.session_id // empty')
if [ -n "$session_id" ]; then
  mkdir -p /tmp/claude-sl
  printf '{"model":"%s","used_pct":"%s"}\n' "$model" "$used_pct" > "/tmp/claude-sl/${session_id}.json"
fi

# Build the final output
printf "%s | %s | %s | %s%s" "$folder" "$git_section" "$model" "$context_section" "$backlog_section$agent_section"
