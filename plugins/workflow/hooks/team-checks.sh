run_quick_checks() {
  ! uses_old_names || explain_old_names >> "$work/skipped"
  if only_tests_are_uncommitted; then forget_result; else run_team_checks "${quick_checks:-}"; fi
}

run_team_checks() {
  printf '%s\n' "$1" | grep . | while IFS= read -r check; do
    output=$(sh -c "$check" 2>&1 < /dev/null) && continue
    case $? in
      126 | 127) echo "$check could not run" >> "$work/skipped" ;;
      *) record_failure ;;
    esac
  done
}

only_tests_are_uncommitted() {
  test_files='(^|/)(tests?|__tests__)/|(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$|\.(test|spec)\.[cm]?tsx?$'
  uncommitted=$(list_changed HEAD)
  [ -n "$uncommitted" ] && ! printf '%s\n' "$uncommitted" | grep -qvE "$test_files"
}

record_failure() {
  printf '%s failed:\n%s\n' "$check" "$(printf '%s' "$output" | tail -n 60)" >> "$work/failed"
  printf '%s\n' "$output" | count_failures >> "$work/counts"
}

count_failures() {
  grep -oiE '[0-9]+ (failed|failures?|errors?|problems?)' | awk '{ total += $1 } END { print total ? total : 1 }'
}
