#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"

main() {
  export CLAUDE_PLUGIN_DATA="$1"
  cd "$2" && enter_repo || refuse "$2 is not a worktree"
  require_committed_work
  { checks_are_on && load_config; } || { echo "Finish checks: could not run. They are off or not set up here"; exit 0; }
  make_work_folder || exit 1
  report_finish_checks
}

require_committed_work() {
  uncommitted=$(git status --porcelain) || refuse "git status failed in $PWD"
  [ -z "$uncommitted" ] || refuse "Commit or remove these first:
$uncommitted"
}

refuse() {
  printf 'Do not merge. %s\n' "$1"
  exit 1
}

report_finish_checks() {
  event=$(jq -n --arg cwd "$PWD" '{cwd: $cwd, hook_event_name: "Review"}')
  failures=$(printf '%s' "$event" | sh "$hooks/check-done.sh" 2>&1 > "$work/result") || refuse "$failures"
  echo "Finish checks: nothing failed"
  jq -r '.systemMessage // empty' "$work/result"
}

main "$@"
