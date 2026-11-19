#!/usr/bin/env bash
# PreToolUse(Bash) hook: block JS tooling when the active Node major differs from the project's pin.
# Pin: nearest .nvmrc / .node-version walking up from cwd (numeric versions only).
INPUT=$(cat)
CMD=$(jq -r '.tool_input.command // empty' <<<"$INPUT")
CWD=$(jq -r '.cwd // empty' <<<"$INPUT")
[[ -z "$CMD" || -z "$CWD" ]] && exit 0

grep -Eq '(^|[;&|[:space:]])(pnpm|npm|npx|yarn|node|vitest|tsc)([[:space:]]|$)' <<<"$CMD" || exit 0
# command already switches version itself
grep -Eq 'nvm (use|exec|run)|fnm (use|exec)|volta run' <<<"$CMD" && exit 0

dir="$CWD"; pin=""
while [[ "$dir" != "/" && -n "$dir" ]]; do
  for f in .nvmrc .node-version; do
    [[ -f "$dir/$f" ]] && { pin=$(tr -d 'v \n\r' < "$dir/$f"); break 2; }
  done
  dir=$(dirname "$dir")
done
[[ "$pin" =~ ^[0-9]+ ]] || exit 0
want=${pin%%.*}
have=$(node --version 2>/dev/null | tr -d 'v'); have=${have%%.*}
[[ -z "$have" || "$have" == "$want" ]] && exit 0

echo "Blocked: active Node $(node --version) but project pins $pin ($f in $dir). Prefix the command with: source ~/.nvm/nvm.sh && nvm use && <command>. Never skip the gate because of this." >&2
exit 2
