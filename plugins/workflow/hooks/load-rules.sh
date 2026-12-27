#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"

main() {
  read_event
  enter_event_folder && load_config && enter_repo || exit 0
  print_context
}

print_context() {
  standards=$hooks/../standards
  rules=$standards/rules.md
  checks_are_on || rules=/dev/null
  files=$(list_private_docs)
  jq -n --arg event "$(read_field .hook_event_name)" --arg folder "$private" --arg files "${files:-None yet}" \
    --rawfile rules "$rules" --rawfile docs "$standards/docs.md" \
    '{hookSpecificOutput: {hookEventName: $event, additionalContext: "\($rules)\n\($docs | split("FOLDER") | join($folder))\n\($files)"}}'
}

list_private_docs() {
  cd "$private" && find . -name '*.md' -not -path './.scratch/*' | sed 's|^\./|- |' | sort | head -n 50
}

main
