#!/usr/bin/env bash
# PostToolUse hook: mirrors Claude Code worktrees as symlinks in
# ~/project/.claude/worktrees/<repo>/<name> so VS Code can detect them
# outside the gitignored .claude/ directory.

INPUT=$(cat)
TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name')
CWD=$(echo "$INPUT" | jq -r '.cwd')

# First entry in worktree list is always the main repo
MAIN_REPO=$(git -C "$CWD" worktree list --porcelain 2>/dev/null | awk 'NR==1{print $2}')
[[ -z "$MAIN_REPO" ]] && exit 0

REPO_NAME=$(basename "$MAIN_REPO")

case "$TOOL_NAME" in
  EnterWorktree)
    while IFS= read -r wt_path; do
      wt_name=$(basename "$wt_path")
      mkdir -p "$HOME/project/.claude/worktrees"
      ln -sfn "$wt_path" "$HOME/project/.claude/worktrees/${REPO_NAME}-${wt_name}"
    done < <(git -C "$CWD" worktree list --porcelain \
      | awk '/^worktree /{print $2}' \
      | grep "${MAIN_REPO}/.claude/worktrees/")
    ;;
  ExitWorktree)
    if [[ -d "$HOME/project/.claude/worktrees" ]]; then
      while IFS= read -r link; do
        [[ -d "$link" ]] || rm "$link"
      done < <(find "$HOME/project/.claude/worktrees" -maxdepth 1 -type l -name "${REPO_NAME}-*")
    fi
    ;;
esac
