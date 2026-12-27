#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../../standards" && pwd)
main=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")
folder=$main/.claude.local
. "$folder/checks.sh"
repo=$(basename "$main")

escape() { sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }

list() {
  [ -n "$1" ] || { echo "<p>None</p>"; return; }
  printf '<ul>%s</ul>\n' "$(printf '%s\n' "$1" | grep . | escape | sed "s|.*|<li>$2&$3</li>|")"
}

commands() { list "$1" "<code>" "</code>"; }

list_rules() { jq -r ".permissions.$1 // [] | .[]" "$main/.claude/settings.local.json" 2>/dev/null || true; }

suggest_bans() {
  printf '%s\n' "${secret_files:-}" | sed '/./!d; s|.*|Read(/&)|' | while IFS= read -r rule; do
    list_rules deny | grep -qxF "$rule" || echo "$rule"
  done
}

cat > "$folder/workflow.html" <<PAGE
<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Workflow: $(echo "$repo" | escape)</title>
<style>
  :root { color-scheme: light dark; }
  body { font: 16px/1.5 system-ui, sans-serif; max-width: 44rem; margin: 3rem auto; padding: 0 1rem; }
  h2 { margin-top: 2.5rem; border-top: 1px solid #8886; padding-top: 1rem; font-size: 1.2rem; }
  h3 { margin-bottom: 0; font-size: 1rem; }
  code { font-size: .9em; overflow-wrap: anywhere; }
</style>
<h1>Workflow: $(echo "$repo" | escape)</h1>
<p>Everything here runs only when Claude works, and only on this computer. The team's files, git hooks and CI are unchanged.</p>

<h2>From idea to shipped</h2>
<p>You start each step, except the review and pull request, which Claude can also start.</p>
<ol>
<li><code>/workflow:grill-with-docs</code> sharpens the idea by interviewing you</li>
<li><code>/workflow:to-spec</code> and <code>/workflow:to-tickets</code> write it down, if it needs more than one session</li>
<li><code>/workflow:implement</code> builds one ticket, or <code>/workflow:implement-spec</code> builds them all</li>
<li><code>/workflow:code-review</code> runs the finish checks, looks for existing Python functions similar to new ones, and reviews the branch, so everything is fixed in one go</li>
<li><code>/workflow:pr</code> writes the pull request</li>
<li><code>/workflow:retro</code> suggests what to improve next time</li>
</ol>
<p><code>/workflow:find-duplicates</code> compares every Python function in the repo, whenever you like.</p>
<p>Not sure which to use? Ask <code>/workflow:ask-matt</code>. The skills are by <a href="https://github.com/mattpocock/skills">Matt Pocock</a>.</p>

<h2>What gets checked</h2>
<p>The checks cover everything changed since your branch left <code>$(echo "$base" | escape)</code>. Older problems are ignored by your checks, but not by the team's.</p>

<h2>1. When Claude finishes</h2>
<p>Claude can't finish while these fail. It pauses for you after 3 attempts without progress, or 10 in total.
When they pass, it lists any new suppressions and changed linter settings on your branch.</p>
<h3>Your checks</h3>
<ul><li>New problems in changed files: functions over 10 lines, deep nesting, comments, and JSON layout</li><li>New type problems in Python, including <code>Any</code>, unless the team's quick checks run basedpyright. Needs the project's packages in <code>.venv</code></li><li>New secrets</li><li>New vulnerable dependencies</li></ul>
<h3>The team's quick checks</h3>
$(commands "${checks:-}")

<h2>2. Before Claude pushes</h2>
<p>The push is blocked while these fail.</p>
<h3>Your checks</h3>
<ul><li>Secrets in any commit not pushed yet</li></ul>
<h3>The team's full pipeline</h3>
$(commands "${push_checks:-}")

<h2>What Claude may do without asking</h2>
<p>The rules below. For everything else, your own Claude Code permission mode decides.</p>
$(commands "$(list_rules allow)")
<h3>Always asks you first</h3>
$(commands "$(list_rules ask)")

<h2>Files Claude can't read</h2>
$(commands "$(list_rules deny)")
<h3>Suggested, not banned yet</h3>
$(commands "$(suggest_bans)")
<p>To ban one, add it to <code>permissions.deny</code> in <code>.claude/settings.local.json</code>, or ask Claude to.</p>

<h2>Left out of the team's pipeline</h2>
$(list "${left_out:-}" "" "")

<h2>Rules Claude is given</h2>
<ol>$(sed -n 's/^[0-9]*\. \(.*\)/<li>\1<\/li>/p' "$standards/rules.md")</ol>

<h2>Your private files</h2>
<p>They are in <code>.claude.local</code>, which git ignores. Nothing backs them up: a fresh clone or <code>git clean -fdx</code> loses them.</p>
<ul>
<li><code>checks.sh</code>: the checks above</li>
<li><code>GLOSSARY.md</code> and <code>docs/adr</code>: the project's words and decisions</li>
<li><code>functions.db</code>: saved results for finding similar functions. Safe to delete, since the next review rebuilds it</li>
<li><code>docs/agents</code>: where issues are tracked, and the labels used</li>
</ul>

<h2>Changing this</h2>
<ul>
<li>Refresh after the team changes its pipelines: <code>/workflow:setup</code></li>
<li>Work without the checks and rules: <code>CODING_STANDARDS=off claude</code></li>
<li>Edit the checks, or delete them to stop: <code>.claude.local/checks.sh</code></li>
<li>Edit the permissions: <code>.claude/settings.local.json</code></li>
</ul>
<p>Written on $(date '+%-d %B %Y').</p>
</html>
PAGE
echo "$folder/workflow.html"
