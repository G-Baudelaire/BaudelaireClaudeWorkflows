#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/changes.sh"
. "$hooks/finish-report.sh"

main() {
  export CLAUDE_PLUGIN_DATA="$1"
  cd "$2" && enter_repo || refuse "$2 is not a worktree"
  require_committed_work
  { checks_are_on && load_config; } || { echo "Finish checks: could not run. They are off or not set up here"; exit 0; }
  find_changes
  make_work_folder || exit 1
  run_finish_checks || refuse "$failures"
  report_nothing_failed
  read_notice
}

refuse() {
  printf 'Do not merge. %s\n' "$1"
  exit 1
}

require_committed_work() {
  uncommitted=$(list_uncommitted) || refuse "git status failed in $PWD"
  [ -z "$uncommitted" ] || refuse "Commit or remove these first:
$uncommitted"
}

main "$@"
