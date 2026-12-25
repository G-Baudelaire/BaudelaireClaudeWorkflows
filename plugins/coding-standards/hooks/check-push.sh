#!/bin/sh
. "$(dirname "$0")/common.sh"
command=$(field .tool_input.command)
push='(^|[;&|(]) *([A-Za-z_]+=[^ ]* +)*git( +-[^ ]+( +[^ ]+)?)* +push([^A-Za-z-]|$)'
printf '%s\n' "$command" | grep -qE "$push" || exit 0
if printf '%s\n' "$command" | grep -qE 'git .*commit'; then
  echo "Commit first, then push in a separate command, so the checks can see the commit." >&2
  exit 2
fi
printf '%s' "$input" | sh "$hooks/check-done.sh" > /dev/null || exit 2
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

find_committed_secrets() {
  "$CLAUDE_PLUGIN_DATA/tools/gitleaks" git . --log-opts="HEAD --not --remotes" --no-banner --redact --exit-code 0 \
    --report-format json --report-path - 2>/dev/null > "$work/report" || echo "gitleaks could not run" >> "$work/skipped"
  jq -r '.[] | "\(.File): Remove this secret from commit \(.Commit[:8]): \(.RuleID)"' "$work/report"
}

find_committed_secrets > "$work/failed"
run_team_checks "${push_checks:-}"
if [ -s "$work/failed" ]; then
  { echo "Fix these before pushing:"; cat "$work/failed"; } >&2
  exit 2
fi
[ ! -s "$work/skipped" ] || jq -n --rawfile skipped "$work/skipped" '{systemMessage: "coding-standards checks skipped before pushing:\n\($skipped)"}'
