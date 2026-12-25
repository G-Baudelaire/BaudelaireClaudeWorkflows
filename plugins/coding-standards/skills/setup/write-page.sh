#!/bin/sh
set -eu
standards=$(cd "$(dirname "$0")/../../standards" && pwd)
folder=$(git rev-parse --path-format=absolute --git-common-dir)
. "$folder/coding-standards.sh"
repo=$(basename "$(dirname "$folder")")

escape() { sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }

list() {
  [ -n "$1" ] || { echo "<p>None</p>"; return; }
  printf '<ul>%s</ul>\n' "$(printf '%s\n' "$1" | grep . | escape | sed "s|.*|<li>$2&$3</li>|")"
}

commands() { list "$1" "<code>" "</code>"; }

cat > "$folder/coding-standards.html" <<PAGE
<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Coding standards: $(echo "$repo" | escape)</title>
<style>
  :root { color-scheme: light dark; }
  body { font: 16px/1.5 system-ui, sans-serif; max-width: 44rem; margin: 3rem auto; padding: 0 1rem; }
  h2 { margin-top: 2.5rem; border-top: 1px solid #8886; padding-top: 1rem; font-size: 1.2rem; }
  h3 { margin-bottom: 0; font-size: 1rem; }
  code { font-size: .9em; overflow-wrap: anywhere; }
</style>
<h1>Coding standards: $(echo "$repo" | escape)</h1>
<p>These checks run only when Claude works, and only on this computer. They cover everything changed on your branch. The team's own git hooks and CI are unchanged.
Problems that were already on <code>$(echo "$base" | escape)</code> are ignored by your checks, but not by the team's.</p>

<h2>1. When Claude edits a file</h2>
<p>Your linters check the file, and Claude must fix any new problems: functions over 10 lines, deep nesting, comments, and JSON layout.
Claude asks you before ignoring a linter rule or changing linter settings.</p>

<h2>2. When Claude finishes</h2>
<p>Claude can't finish while these fail. It pauses for you after 3 attempts without progress, or 10 in total.</p>
<h3>Your checks</h3>
<ul><li>The linters again, on every changed file, plus Clippy for Rust</li><li>New secrets</li><li>New vulnerable dependencies</li></ul>
<h3>The team's quick checks</h3>
$(commands "${checks:-}")

<h2>3. Before Claude pushes</h2>
<p>The push is blocked while these fail.</p>
<h3>Your checks</h3>
<ul><li>Secrets in any commit not pushed yet</li></ul>
<h3>The team's full pipeline</h3>
$(commands "${push_checks:-}")

<h2>Left out of the team's pipeline</h2>
$(list "${left_out:-}" "" "")

<h2>Rules Claude is given</h2>
<ol>$(sed -n 's/^[0-9]*\. \(.*\)/<li>\1<\/li>/p' "$standards/rules.md")</ol>

<h2>Changing this</h2>
<ul>
<li>Refresh after the team changes its pipelines: <code>/coding-standards:setup</code></li>
<li>Work without any of it: <code>CODING_STANDARDS=off claude</code></li>
<li>Edit or delete the settings: <code>$(echo "$folder" | escape)/coding-standards.sh</code></li>
</ul>
<p>Written on $(date '+%-d %B %Y').</p>
</html>
PAGE
echo "$folder/coding-standards.html"
