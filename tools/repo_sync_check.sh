#!/usr/bin/env bash
# Hourly repository sync check for the Claude <-> Codex workflow.
#
# Fetches every remote branch, compares it with the state recorded on the
# previous run and prints a short report of what changed: new branches, new
# commits (author, subject, files) and edits to the shared coordination files
# (handoff notes, I/O register, software interface, plan and status).
#
# Read-only with respect to the working tree: it only runs `git fetch` and
# never checks out, merges, rebases or pushes.
#
# Usage:  tools/repo_sync_check.sh [REPO_DIR] [STATE_FILE]
#   REPO_DIR    clone to inspect (default: the repo containing this script)
#   STATE_FILE  where branch heads are remembered
#               (default: $REPO_DIR/.git/claude-sync-state)
#
# Exit codes: 0 = no remote changes, 10 = changes found, 1 = error.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="${1:-$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel)}"
STATE_FILE="${2:-$REPO_DIR/.git/claude-sync-state}"
WATCH_PATHS=(
  "agent-sync/"
  "docs/hardware/io-register.md"
  "docs/software-interface.md"
  "PROJECT_PLAN.md"
  "STATUS.md"
)

cd "$REPO_DIR"
now="$(date -u +%Y-%m-%dT%H:%MZ)"

# Bounded fetch keeps shallow clones shallow-ish and avoids huge downloads.
if ! git fetch --prune --depth=200 origin '+refs/heads/*:refs/remotes/origin/*' >/dev/null 2>&1; then
  echo "[$now] ERROR: git fetch failed in $REPO_DIR" >&2
  exit 1
fi

declare -A old
if [[ -f "$STATE_FILE" ]]; then
  while read -r ref sha; do old["$ref"]="$sha"; done <"$STATE_FILE"
fi

changes=0
report=""
new_state=""
while read -r ref sha; do
  [[ "$ref" == "origin/HEAD" ]] && continue
  new_state+="$ref $sha"$'\n'
  prev="${old[$ref]:-}"
  [[ "$prev" == "$sha" ]] && continue
  changes=1
  if [[ -z "$prev" ]]; then
    report+=$'\n'"## NEW BRANCH $ref @ ${sha:0:8}"$'\n'
    report+="$(git log -5 --format='  %h %ad %an: %s' --date=short "$ref")"$'\n'
    continue
  fi
  report+=$'\n'"## $ref ${prev:0:8} -> ${sha:0:8}"$'\n'
  if git cat-file -e "$prev^{commit}" 2>/dev/null && git merge-base --is-ancestor "$prev" "$sha" 2>/dev/null; then
    range="$prev..$sha"
  else
    report+="  (history rewritten or old head not available; showing last 5 commits)"$'\n'
    range="-5 $sha"
  fi
  # shellcheck disable=SC2086
  report+="$(git log $range --format='  %h %ad %an: %s' --date=short)"$'\n'
  # shellcheck disable=SC2086
  files="$(git diff --stat=100 ${range/-5 /$sha~1 } 2>/dev/null | tail -25 || true)"
  [[ -n "$files" ]] && report+="$files"$'\n'
  # shellcheck disable=SC2086
  watched="$(git diff --name-only ${range/-5 /$sha~1 } -- "${WATCH_PATHS[@]}" 2>/dev/null || true)"
  if [[ -n "$watched" ]]; then
    report+="  !! Coordination files changed:"$'\n'
    report+="$(sed 's/^/     - /' <<<"$watched")"$'\n'
  fi
done < <(git for-each-ref --format='%(refname:lstrip=2) %(objectname)' refs/remotes/origin)

# Branches that disappeared since the last run.
for ref in "${!old[@]}"; do
  if ! grep -q "^$ref " <<<"$new_state"; then
    changes=1
    report+=$'\n'"## DELETED BRANCH $ref (was ${old[$ref]:0:8})"$'\n'
  fi
done

printf '%s' "$new_state" >"$STATE_FILE"

if [[ $changes -eq 0 ]]; then
  echo "[$now] No remote changes since last check."
  exit 0
fi
echo "[$now] Remote changes detected:"
printf '%s\n' "$report"
exit 10
