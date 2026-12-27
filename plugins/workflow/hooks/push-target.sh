find_pushes() {
  case $input in *push*) ;; *) return 1 ;; esac
  read_field .cwd > /dev/null 2>&1 || reject_unreadable jq
  pushes=$(printf '%s' "$input" | node "$hooks/find_pushes.mjs" 2> /dev/null) || reject_unreadable node
  [ -n "$pushes" ]
}

reject_unreadable() {
  looks_like_push || exit 0
  load_config || exit 0
  reject "The checks could not run: this command mentions a push, and $1 could not read it. Get \`$1 --version\` to work, or ask the user to, then try again."
}

looks_like_push() {
  before='"command" *: *"(([^"\\]|\\.)*([^"\\[:alnum:]_.-]|\\.))?'
  value='(\\"[^"]*"|[^ ;&|"])+'
  with_value='(-[Cc]|--(attr-source|config-env|git-dir|namespace|work-tree))'
  printf '%s' "$input" | LC_ALL=C grep -qE "${before}git( +$with_value +$value| +-$value)* +push([^[:alnum:]_-]|\$)"
}

reject() {
  echo "$1" >&2
  exit 2
}

reject_unseen_commits() {
  while IFS='	' read -r kind value; do
    reject_unseen "$kind" "$value"
  done <<EOF
$pushes
EOF
}

reject_unseen() {
  case $1 in
    after) reject "Run \`git $2\` first, then push in a separate command, so the checks can see the commit." ;;
    folder) is_this_checkout "$2" || reject_other_checkout "$2" ;;
    repository) is_this_repository "$2" || reject_other_checkout "$2" ;;
    every) reject_other_commits "$2 can send branches that are not checked." ;;
    tags) has_only_seen_tags || reject_other_commits "Some tags are on commits that are not checked." ;;
    ref) is_seen "$2" || reject_other_commits "$2 is another commit, or can't be found." ;;
  esac
}

is_this_checkout() { [ "$(git -C "$1" rev-parse --show-toplevel 2> /dev/null)" = "$root" ]; }

is_this_repository() { [ "$(git --git-dir="$1" rev-parse --absolute-git-dir 2> /dev/null)" = "$(git rev-parse --absolute-git-dir)" ]; }

reject_other_checkout() {
  reject "Only $root is checked here, and this pushes from $1. To push another checkout, \`cd\` into it in a separate command first, or have an agent that works there push it."
}

has_only_seen_tags() { [ -z "$(git rev-list --max-count=1 --tags --not --remotes HEAD)" ]; }

is_seen() {
  [ "$(git rev-parse -q --verify "$1^{commit}")" != "$(git rev-parse HEAD)" ] || return 0
  unsent=$(git rev-list --max-count=1 "$1" --not --remotes 2> /dev/null) && [ -z "$unsent" ]
}

reject_other_commits() {
  reject "$1 Only the commit checked out in $root is checked. Push it by name, such as with \`git push -u origin HEAD\`. Push another branch from its own worktree, and create a new branch or tag in a separate command first."
}
