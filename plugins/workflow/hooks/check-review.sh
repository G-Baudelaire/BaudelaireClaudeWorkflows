#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/changes.sh"

main() {
  checks_are_on || exit 0
  export CLAUDE_PLUGIN_DATA="$1"
  event=$(jq -n --arg cwd "$PWD" '{cwd: $cwd, hook_event_name: "Review"}')
  load_config && enter_repo || exit 0
  find_changes
  make_work_folder || exit 1
  echo "Branch point: ${commit:-not found} (where this branch left $base)"
  report_finish_checks
  report_notices
  report_similar "${2:-${commit:-$base}}"
}

report_finish_checks() {
  if failures=$(printf '%s' "$event" | sh "$hooks/check-done.sh" 2>&1 > "$work/result"); then
    echo "Finish checks: nothing failed"
  else
    printf 'Finish checks: failed\n%s\n' "$failures"
  fi
}

report_notices() {
  message=$(jq -r '.systemMessage // empty' "$work/result")
  printf '%s\n' "${message:-$(list_silenced)}"
}

report_similar() {
  if since=$(git merge-base "$1" HEAD 2>&1); then
    find_similar "$since"
  else
    printf 'Similar functions: could not run. %s\n' "$since"
  fi
}

main "$@"
