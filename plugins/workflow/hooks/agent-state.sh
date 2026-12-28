is_subagent() { [ "$(read_field .hook_event_name)" = SubagentStop ]; }

find_start() { started=$(git rev-parse --absolute-git-dir)/coding-standards-start-$(read_field .agent_id); }

save_start() {
  ! is_unfinished || return 0
  write_tree > "$work/start"
  mv "$work/start" "$started"
}

is_unfinished() { [ -f "$started" ] && ! grep -q '^done$' "$started"; }

remove_old_files() { find "$(dirname "$started")" -maxdepth 1 -name 'coding-standards-*-*' -mtime +30 -delete; }

changed_since_start() {
  find_start
  [ -f "$started" ] || return
  tree=$(write_tree)
  [ "$tree" != "$(head -n 1 "$started")" ]
}

mark_done() { [ ! -f "${started:-}" ] || printf '%s\ndone\n' "$tree" > "$started"; }

forget_start() { started=; }
