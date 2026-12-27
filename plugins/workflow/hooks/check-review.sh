#!/bin/sh
export CLAUDE_PLUGIN_DATA="$1"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
jq -n --arg cwd "$PWD" '{cwd: $cwd, hook_event_name: "Review"}' > "$work/event"
. "$(dirname "$0")/common.sh" < "$work/event"
. "$hooks/changes.sh"

echo "Branch point: ${commit:-not found} (where this branch left $base)"
if failures=$(sh "$hooks/check-done.sh" < "$work/event" 2>&1 > "$work/result"); then
  echo "Finish checks: nothing failed"
else
  printf 'Finish checks: failed\n%s\n' "$failures"
fi
message=$(jq -r '.systemMessage // empty' "$work/result")
printf '%s\n' "${message:-$(list_silenced)}"
if since=$(git merge-base "${2:-${commit:-$base}}" HEAD 2>&1); then
  find_similar "$since"
else
  printf 'Similar functions: could not run. %s\n' "$since"
fi
