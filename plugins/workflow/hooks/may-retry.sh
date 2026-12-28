#!/bin/sh
main() {
  state=$(git rev-parse --absolute-git-dir)/coding-standards-attempts${3:+-$3}
  failures=$1
  continuing=$2
  load_attempts
  count_attempt
  echo "$attempts $stuck $lowest" > "$state"
  [ "$stuck" -lt 3 ] && [ "$attempts" -lt 10 ]
}

load_attempts() {
  attempts=0 stuck=0 lowest=
  if [ "$continuing" = true ] && [ -f "$state" ]; then read -r attempts stuck lowest < "$state"; fi
}

count_attempt() {
  attempts=$((attempts + 1))
  if [ -z "$lowest" ] || [ "$failures" -lt "$lowest" ]; then
    stuck=1 lowest=$failures
  else
    stuck=$((stuck + 1))
  fi
}

main "$@"
