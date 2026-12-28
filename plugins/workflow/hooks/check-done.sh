#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/changes.sh"
. "$hooks/saved-result.sh"
. "$hooks/team-checks.sh"
. "$hooks/agent-state.sh"

main() {
  checks_are_on || exit 0
  read_event
  enter_event_folder && load_config && enter_repo || exit 0
  find_changes
  has_changes || exit 0
  make_work_folder || exit 1
  needs_checks || { mark_done; exit 0; }
  run_checks
  ! is_pushing || count_skipped_as_failed
  if [ -s "$work/failed" ]; then report_failures; else report_success; fi
}

needs_checks() {
  ! is_subagent || changed_since_start || return
  uses_old_names || ! already_passed
}

run_checks() {
  note_old_names >> "$work/skipped"
  explain_unready >> "$work/skipped"
  [ -z "$commit" ] || [ -z "$changed" ] || run_my_checks
  run_quick_checks
}

note_old_names() { ! uses_old_names || explain_old_names; }

run_my_checks() {
  IFS='
'
  set -f
  check_code >> "$work/failed" 2>> "$work/skipped"
  "$hooks/new-security-problems.sh" "$commit" $changed >> "$work/failed" 2>> "$work/skipped"
  wc -l < "$work/failed" > "$work/counts"
  unset IFS
}

check_code() {
  "$hooks/new-problems.sh" "$base" $changed
  check_rust
  check_python_types
  check_typescript_types
}

check_rust() {
  list_rust_workspaces | while IFS= read -r folder; do
    folder=${folder#"$root"}
    folder=${folder#/}
    "$hooks/new-rust-problems.sh" "$commit" "${folder:-.}"
  done
}

list_rust_workspaces() {
  for folder in $(printf '%s\n' "$changed" | grep '\.rs$' | sed 's|^|./|; s|[^/]*$||' | sort -u); do
    if manifest=$(cd "$folder" && cargo locate-project --workspace --message-format=plain 2> "$work/errors"); then
      dirname "$manifest"
    else
      is_outside_a_package || explain_not_run "cargo clippy in $folder" < "$work/errors"
    fi
  done | sort -u
}

is_outside_a_package() { grep -q 'could not find `Cargo.toml`' "$work/errors"; }

check_python_types() {
  files=$(printf '%s\n' "$changed" | grep -E '\.pyi?$') || return
  "$hooks/new-type-problems.sh" "$commit" $files
}

check_typescript_types() {
  files=$(printf '%s\n' "$changed" | grep -E '\.[cm]?tsx?$') || return
  "$hooks/new-typescript-problems.sh" "$commit" "$work/left_out" $files
}

report_failures() {
  note_old_names >> "$work/failed"
  if may_continue; then
    send_back
    exit 2
  fi
  jq -n --rawfile failed "$work/failed" '{continue: false, stopReason: "Paused: no progress on these checks. Take a look before continuing.\n\($failed)"}'
  exit 0
}

may_continue() {
  failures=$(awk '{ total += $1 } END { print total }' "$work/counts")
  is_pushing || [ "$(read_field .hook_event_name)" = Review ] ||
    "$hooks/may-retry.sh" "$failures" "$(read_field .stop_hook_active)" "$(read_field '.agent_id // .session_id')"
}

send_back() {
  reason="Fix these first:
$(cat "$work/failed")"
  printf '%s\n' "$reason" >&2
  jq -n --arg reason "$reason" '{decision: "block", reason: $reason}'
}

report_success() {
  not_run=$(cat "$work/skipped" "$work/left_out" 2> /dev/null)
  [ -n "$not_run" ] || { save_result; mark_done; }
  notice=$(printf '%s' "${not_run:+Workflow checks skipped:
$not_run
}"; list_silenced)
  [ -z "$notice" ] || jq -n --arg notice "$notice" '{systemMessage: $notice}'
}

main
