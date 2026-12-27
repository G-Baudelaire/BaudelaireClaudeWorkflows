#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/team-checks.sh"

main() {
  checks_are_on || exit 0
  read_event
  enter_event_folder && load_config && enter_repo || exit 0
  is_push || exit 0
  reject_unready
  run_finish_checks || exit 2
  make_work_folder || exit 1
  find_committed_secrets > "$work/failed"
  run_team_checks "${team_pipeline:-}"
  if [ -s "$work/failed" ]; then report_failures; else report_skipped; fi
}

is_push() {
  command=$(read_field .tool_input.command)
  push='(^|[;&|(]) *([A-Za-z_]+=[^ ]* +)*git( +-[^ ]+( +[^ ]+)?)* +push([^A-Za-z-]|$)'
  printf '%s\n' "$command" | grep -qE "$push"
}

reject_unready() {
  ! includes_commit || reject "Commit first, then push in a separate command, so the checks can see the commit."
  ! uses_old_names || reject "$(explain_old_names)"
}

includes_commit() { printf '%s\n' "$command" | grep -qE 'git .*commit'; }

reject() {
  echo "$1" >&2
  exit 2
}

run_finish_checks() { printf '%s' "$input" | sh "$hooks/check-done.sh" > /dev/null; }

find_committed_secrets() {
  "$CLAUDE_PLUGIN_DATA/tools/gitleaks" git . --log-opts="HEAD --not --remotes" --no-banner --redact --exit-code 0 \
    --report-format json --report-path - 2>/dev/null > "$work/report" || echo "gitleaks could not run" >> "$work/skipped"
  jq -r '.[] | "\(.File): Remove this secret from commit \(.Commit[:8]): \(.RuleID)"' "$work/report"
}

report_failures() {
  { echo "Fix these before pushing:"; cat "$work/failed"; } >&2
  exit 2
}

report_skipped() {
  [ ! -s "$work/skipped" ] || jq -n --rawfile skipped "$work/skipped" '{systemMessage: "Workflow checks skipped before pushing:\n\($skipped)"}'
}

main
