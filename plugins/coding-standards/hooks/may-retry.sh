#!/bin/sh
state=$(git rev-parse --absolute-git-dir)/coding-standards-attempts
failures=$1
continuing=$2
attempts=0 stuck=0 lowest=
if [ "$continuing" = true ] && [ -f "$state" ]; then read -r attempts stuck lowest < "$state"; fi

attempts=$((attempts + 1))
if [ -z "$lowest" ] || [ "$failures" -lt "$lowest" ]; then
  stuck=1 lowest=$failures
else
  stuck=$((stuck + 1))
fi
echo "$attempts $stuck $lowest" > "$state"
[ "$stuck" -lt 3 ] && [ "$attempts" -lt 10 ]
