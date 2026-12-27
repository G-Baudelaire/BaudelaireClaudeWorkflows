#!/bin/sh
export CLAUDE_PLUGIN_DATA="$1"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
jq -n --arg cwd "$PWD" '{cwd: $cwd}' > "$work/event"
. "$(dirname "$0")/common.sh" < "$work/event"
find_similar
