#!/bin/sh
hooks=$(cd "$(dirname "$0")" && pwd)
. "$hooks/common.sh"
. "$hooks/saved-result.sh"
. "$hooks/agent-state.sh"

main() {
  checks_are_on || exit 0
  read_event
  enter_event_folder && load_config && enter_repo || exit 0
  make_work_folder || exit 1
  find_start
  save_start
  remove_old_files
}

main
