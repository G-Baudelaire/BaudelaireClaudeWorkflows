#!/bin/sh
. "$(dirname "$0")/common.sh"
standards=$hooks/../standards
rules=$standards/rules.md
[ "${CODING_STANDARDS:-on}" != off ] || rules=/dev/null
files=$(cd "$private" && find . -name '*.md' -not -path './.scratch/*' | sed 's|^\./|- |' | sort | head -n 50)
jq -n --arg event "$(field .hook_event_name)" --arg folder "$private" --arg files "${files:-None yet}" \
  --rawfile rules "$rules" --rawfile docs "$standards/docs.md" \
  '{hookSpecificOutput: {hookEventName: $event, additionalContext: "\($rules)\n\($docs | split("FOLDER") | join($folder))\n\($files)"}}'
