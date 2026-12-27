#!/bin/sh
set -eu
. "$(dirname "$0")/../../hooks/common.sh"
standards=$(cd "$(dirname "$0")/../../standards" && pwd)
flowchart=$(cd "$(dirname "$0")/flowchart" && pwd)

main() {
  require_current_config || exit 1
  checkout=$(dirname "$private")
  repo=$(basename "$checkout" | escape)
  chart=$(describe_chart)
  print_page > "$private/workflow.html"
  echo "$private/workflow.html"
}

escape() { sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }

describe_chart() {
  jq --arg quick "${quick_checks:-}" --arg pipeline "${team_pipeline:-}" --arg install "${install_command:-}" '
    def list_lines: split("\n") | map(select(test("\\S")));
    . + {commands: ({quick_checks: $quick, team_pipeline: $pipeline, install_command: $install} | map_values(list_lines))}
  ' "$flowchart/routes.json"
}

print_page() {
  print_opening
  print_flowchart
  print_install
  print_checks
  print_permissions
  print_left_out
  print_rules
  print_private_files
  print_changing
}

print_opening() {
  print_head
  print_introduction
  print_steps
}

print_head() {
  cat <<HTML
<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Workflow: $repo</title>
HTML
  print_styles
}

print_styles() {
  cat <<HTML
<style>
  :root { color-scheme: light dark; }
  body { font: 16px/1.5 system-ui, sans-serif; max-width: 44rem; margin: 3rem auto; padding: 0 1rem; }
  h2 { margin-top: 2.5rem; border-top: 1px solid #8886; padding-top: 1rem; font-size: 1.2rem; }
  h3 { margin-bottom: 0; font-size: 1rem; }
  code { font-size: .9em; overflow-wrap: anywhere; }
$(cat "$flowchart/chart.css")
</style>
HTML
}

print_introduction() {
  cat <<HTML
<h1>Workflow: $repo</h1>
<p>Everything here runs only when Claude works, and only on this computer. The team's files, git hooks and CI are unchanged.</p>

<h2>From idea to shipped</h2>
<p>You start each step, except the review and pull request, which Claude can also start.</p>
HTML
}

print_steps() {
  echo "<ol>"
  print_planning_steps
  print_building_steps
  cat <<HTML
</ol>
<p><code>/workflow:find-duplicates</code> compares every Python function in the repo, whenever you like.</p>
<p>Not sure which to use? Ask <code>/workflow:ask-matt</code>. The skills are by <a href="https://github.com/mattpocock/skills">Matt Pocock</a>.</p>

HTML
}

print_planning_steps() {
  cat <<HTML
<li><code>/workflow:grill-with-docs</code> sharpens the idea by interviewing you</li>
<li><code>/workflow:to-spec</code> and <code>/workflow:to-tickets</code> write it down, if it needs more than one session</li>
HTML
}

print_building_steps() {
  cat <<HTML
<li><code>/workflow:implement</code> builds one ticket, or <code>/workflow:implement-spec</code> builds them all</li>
<li><code>/workflow:code-review</code> runs the finish checks, looks for existing Python functions similar to new ones, and reviews the branch, so everything is fixed in one go</li>
<li><code>/workflow:pr</code> writes the pull request</li>
<li><code>/workflow:retro</code> suggests what to improve next time</li>
HTML
}

print_flowchart() {
  cat "$flowchart/chart.html"
  echo '<script type="application/json" id="flowchart-data">'
  printf '%s\n' "$chart" | sed 's/</\\u003c/g'
  echo "</script>"
  echo '<script type="module">'
  cat "$flowchart/chart.js"
  echo "</script>"
}

print_install() {
  cat <<HTML
<h2>In each new worktree (<code>install_command</code>)</h2>
<p><code>/workflow:implement-spec</code> builds each ticket in its own worktree, and installs that worktree's own packages with this before work starts.</p>
$(list_commands "${install_command:-}")

HTML
}

print_checks() {
  cat <<HTML
<h2>What gets checked</h2>
<p>The checks cover everything changed since your branch left <code>$(echo "$base" | escape)</code>. Older problems are ignored by your checks, but not by the team's.</p>

HTML
  print_finish_checks
  print_push_checks
}

print_finish_checks() {
  cat <<HTML
<h2>1. When Claude or a subagent finishes</h2>
<p>Your checks run first, then the team's, and Claude gets both lists together. It can't finish while any fail. It pauses for you after 3 attempts without progress, or 10 in total.
When they pass, it lists any new suppressions and changed linter settings on your branch. A check that can't run is only a notice here, but it blocks a push. The same goes for a mistake in <code>checks.sh</code>, or a base branch that can't be found.</p>
<p>A subagent that changed code must pass the same checks in its own folder, including work it has committed. It stops at the same limits, and its work stays where it is. Subagents that changed nothing, such as reviewers, finish without checks.</p>
<p>Before <code>/workflow:implement-spec</code> merges a ticket, the same checks run again in its worktree. Work that fails is not merged. One fresh subagent takes over in the same worktree, and if it also gets stuck, Claude asks you. Other tickets carry on. Checks that couldn't run don't stop a merge, but are listed in the final report.</p>
HTML
  print_my_finish_checks
  print_quick_checks
}

print_my_finish_checks() {
  cat <<HTML
<h3>Your checks</h3>
<ul><li>New problems in changed files: functions over 10 lines, deep nesting, comments, and JSON layout</li><li>Missing type hints on new Python and TypeScript functions</li><li>New type problems in Python and TypeScript, including <code>Any</code>, even when the team checks types too. Python needs the project's packages in <code>.venv</code>. TypeScript needs a <code>tsconfig.json</code> and packages in <code>node_modules</code></li><li>New secrets</li><li>New vulnerable dependencies</li></ul>
HTML
}

print_quick_checks() {
  cat <<HTML
<h3>The team's quick checks (<code>quick_checks</code>)</h3>
$(list_commands "${quick_checks:-}")
<p>When the branch only deletes files, these are the only checks that run, without the commands that use <code>\$changed</code>.</p>

HTML
}

list_commands() { list "$1" "<code>" "</code>"; }

list() {
  [ -n "$1" ] || { echo "<p>None</p>"; return; }
  printf '<ul>%s</ul>\n' "$(printf '%s\n' "$1" | grep . | escape | sed "s|.*|<li>$2&$3</li>|")"
}

print_push_checks() {
  cat <<HTML
<h2>2. Before Claude pushes</h2>
<p>The push is blocked while any of these fail or can't run, and Claude is told which and why. This is the same in a worktree, and for a subagent.</p>
$(print_push_target)
<h3>Your checks</h3>
<ul><li>Everything under "Your checks" above, unless this code already passed when Claude finished</li><li>Secrets in any commit not pushed yet</li></ul>
<h3>The team pipeline (<code>team_pipeline</code>)</h3>
$(list_commands "${team_pipeline:-}")
<p>The team's quick checks run here only when there is no team pipeline, so that nothing runs twice.</p>

HTML
}

print_push_target() {
  cat <<HTML
<p>Only the commit checked out in the folder where Claude works is checked, so Claude can push only that commit. It must commit everything first, in a separate command, and the same goes for a merge, pull, rebase or reset. It is told to push another branch from that branch's own worktree. Deleting a remote branch sends no code, so it isn't checked.</p>
HTML
}

print_permissions() {
  print_allowed
  print_banned
}

print_allowed() {
  cat <<HTML
<h2>What Claude may do without asking</h2>
<p>The rules below. For everything else, your own Claude Code permission mode decides.</p>
$(list_commands "$(list_rules allow)")
<h3>Always asks you first</h3>
$(list_commands "$(list_rules ask)")

HTML
}

list_rules() { jq -r ".permissions.$1 // [] | .[]" "$checkout/.claude/settings.local.json" 2>/dev/null || true; }

print_banned() {
  cat <<HTML
<h2>Files Claude can't read</h2>
$(list_commands "$(list_rules deny)")
<h3>Suggested, not banned yet</h3>
$(list_commands "$(suggest_bans)")
<p>To ban one, add it to <code>permissions.deny</code> in <code>.claude/settings.local.json</code>, or ask Claude to.</p>

HTML
}

suggest_bans() {
  printf '%s\n' "${secret_files:-}" | sed '/./!d; s|.*|Read(/&)|' | while IFS= read -r rule; do
    list_rules deny | grep -qxF "$rule" || echo "$rule"
  done
}

print_left_out() {
  cat <<HTML
<h2>Left out of the team's pipeline</h2>
$(list "${left_out:-}" "" "")

HTML
}

print_rules() {
  cat <<HTML
<h2>Rules Claude is given</h2>
<ol>$(sed -n 's/^[0-9]*\. \(.*\)/<li>\1<\/li>/p' "$standards/rules.md")</ol>

HTML
}

print_private_files() {
  cat <<HTML
<h2>Your private files</h2>
<p>They are in <code>.claude.local</code>, which git ignores. Nothing backs them up: a fresh clone or <code>git clean -fdx</code> loses them.</p>
HTML
  print_file_list
  echo
}

print_file_list() {
  cat <<HTML
<ul>
<li><code>checks.sh</code>: the checks above</li>
<li><code>GLOSSARY.md</code> and <code>docs/adr</code>: the project's words and decisions</li>
<li><code>functions.db</code>: saved results for finding similar functions. Safe to delete, since the next review rebuilds it</li>
<li><code>docs/agents</code>: where issues are tracked, and the labels used</li>
</ul>
HTML
}

print_changing() {
  echo "<h2>Changing this</h2>"
  print_change_list
  cat <<HTML
<p>Written on $(date '+%-d %B %Y').</p>
</html>
HTML
}

print_change_list() {
  cat <<HTML
<ul>
<li>Refresh after the team changes its pipelines: <code>/workflow:setup</code></li>
<li>Work without the checks and rules: <code>CODING_STANDARDS=off claude</code></li>
<li>Edit the checks, or delete them to stop: <code>.claude.local/checks.sh</code></li>
<li>Edit the permissions: <code>.claude/settings.local.json</code></li>
</ul>
HTML
}

main
