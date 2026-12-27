#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/changes.sh"
. "$hooks/team-checks.sh"

main() {
  checks_are_on || exit 0
  read_event
  is_push || exit 0
  enter_event_folder && load_config && enter_repo || exit 0
  reject_unready
  make_work_folder || reject "The checks could not run: no temporary folder could be made"
  run_finish_checks || exit 2
  find_committed_secrets > "$work/failed" 2> "$work/skipped"
  run_team_checks "${team_pipeline:-}"
  block_on_skipped
  [ ! -s "$work/failed" ] || reject "Fix these before pushing:
$(cat "$work/failed")"
}

is_push() {
  command=$(read_field .tool_input.command)
  push='(^|[;&|(]) *([A-Za-z_]+=[^ ]* +)*git( +-[^ ]+( +[^ ]+)?)* +push([^A-Za-z-]|$)'
  printf '%s\n' "$command" | grep -qE "$push"
}

reject_unready() {
  ! includes_commit || reject "Commit first, then push in a separate command, so the checks can see the commit."
  sh -n "$config" || reject "The checks could not run: $config has the mistake above"
  ! uses_old_names || reject "$(explain_old_names)"
  find_branch_point || reject "The checks could not run: no commit is shared with $base, the base branch in $config"
}

includes_commit() { printf '%s\n' "$command" | grep -qE 'git .*commit'; }

reject() {
  echo "$1" >&2
  exit 2
}

run_finish_checks() {
  printf '%s' "$input" | sh "$hooks/check-done.sh" > /dev/null && return
  [ $? = 2 ] || echo "The finish checks could not run" >&2
  return 1
}

find_committed_secrets() {
  "$CLAUDE_PLUGIN_DATA/tools/gitleaks" git . --log-opts="HEAD --not --remotes" --no-banner --redact --exit-code 0 \
    --report-format json --report-path - 2> "$work/errors" > "$work/report" || explain_not_run gitleaks < "$work/errors"
  jq -r '.[] | "\(.File): Remove this secret from commit \(.Commit[:8]): \(.RuleID)"' "$work/report"
}

main
