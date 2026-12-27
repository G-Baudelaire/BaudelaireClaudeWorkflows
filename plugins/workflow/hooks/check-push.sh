#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/changes.sh"
. "$hooks/push-target.sh"
. "$hooks/team-checks.sh"

main() {
  checks_are_on || exit 0
  read_event
  find_pushes || exit 0
  enter_event_folder && load_config && enter_repo || exit 0
  reject_unready
  make_work_folder || reject "The checks could not run: no temporary folder could be made. Check TMPDIR and the free disk space, then push again."
  run_finish_checks || exit 2
  run_push_checks
}

reject_unready() {
  find_changes
  unready=$(explain_unready)
  [ -z "$unready" ] || reject "The checks could not run. $unready"
  ! uses_old_names || reject "$(explain_old_names)"
  reject_unseen_commits
  reject_uncommitted
}

reject_uncommitted() {
  uncommitted=$(list_uncommitted)
  [ -z "$uncommitted" ] || reject "The checks read the files here, so these must match the commit being pushed. Commit them, then push again. If one doesn't belong in a commit, ask the user, or hide a new file with .git/info/exclude:
$uncommitted"
}

run_finish_checks() {
  printf '%s' "$input" | sh "$hooks/check-done.sh" > /dev/null && return
  [ $? = 2 ] || echo "The finish checks could not run" >&2
  return 1
}

run_push_checks() {
  find_committed_secrets > "$work/failed" 2> "$work/skipped"
  run_team_checks "${team_pipeline:-}"
  count_skipped_as_failed
  [ ! -s "$work/failed" ] || reject "Fix these before pushing:
$(cat "$work/failed")"
}

find_committed_secrets() {
  "$CLAUDE_PLUGIN_DATA/tools/gitleaks" git . --log-opts="HEAD --not --remotes" --no-banner --redact --exit-code 0 \
    --report-format json --report-path - 2> "$work/errors" > "$work/report" || explain_not_run gitleaks < "$work/errors"
  jq -r '.[] | "\(.File): Remove this secret from commit \(.Commit[:8]): \(.RuleID)"' "$work/report"
}

main
