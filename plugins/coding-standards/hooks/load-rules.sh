#!/bin/sh
. "$(dirname "$0")/common.sh"
jq -n --arg event "$(field .hook_event_name)" --rawfile rules "$hooks/../standards/rules.md" \
  '{hookSpecificOutput: {hookEventName: $event, additionalContext: $rules}}'
