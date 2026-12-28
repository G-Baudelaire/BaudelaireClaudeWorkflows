run_quick_checks() {
  if needs_quick_checks; then run_team_checks "${quick_checks:-}"; else forget_result; forget_start; fi
}

needs_quick_checks() {
  if is_pushing; then ! has_team_pipeline; else ! only_tests_are_uncommitted; fi
}

has_team_pipeline() { printf '%s' "${team_pipeline:-}" | grep -q '[^[:space:]]'; }

run_team_checks() {
  printf '%s\n' "$1" | grep . | while IFS= read -r check; do
    ! lacks_files || continue
    output=$(sh -c "$check" 2>&1 < /dev/null) && continue
    case $? in
      126 | 127) printf '%s\n' "$output" | explain_not_run "$check" 2>> "$work/skipped" ;;
      *) record_failure ;;
    esac
  done
}

lacks_files() {
  [ -z "$changed" ] || return
  case $check in *'$changed'* | *'${changed'*) ;; *) return 1 ;; esac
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
