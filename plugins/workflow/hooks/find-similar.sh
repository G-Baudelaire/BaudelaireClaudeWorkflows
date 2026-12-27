#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"

main() {
  checks_are_on || exit 0
  export CLAUDE_PLUGIN_DATA="$1"
  load_config && enter_repo || exit 0
  make_work_folder || exit 1
  find_similar
}

main "$@"
