run_finish_checks() {
  event=$(jq -n --arg cwd "$PWD" '{cwd: $cwd, hook_event_name: "Review"}')
  failures=$(printf '%s' "$event" | sh "$hooks/check-done.sh" 2>&1 > "$work/result")
}

report_nothing_failed() {
  if [ -n "$(explain_unready)" ]; then
    echo "Finish checks: could not run"
  else
    echo "Finish checks: nothing failed"
  fi
}

read_notice() { jq -r '.systemMessage // empty' "$work/result"; }
