#!/bin/sh
# PreToolUse guard for Bash. It keeps screenshot rendering in GitHub Actions by blocking a command
# that assigns or exports GITHUB_ACTIONS or gives Gradle a Roborazzi task or property.
# A guard against accidents, not a security boundary. Unreadable input passes.
#
# The text is matched without a shell parser.
# - Quoted text is skipped, so messages and search patterns pass. A quoted task or assignment
#   passes too, except in the script of `sh -c`.
# - Unquoted text is matched wherever it stands, also after echo or in a here-document.
#   `gradle` as a bare word followed by roborazzi in the same simple command counts as a Gradle run.
# - Scripts, aliases, abbreviated task names and other ways to reach Gradle are out of reach.

# The command is the JSON string after the first "command" key. A quote inside any other string
# is escaped, so a path or a description cannot imitate that key.
command=$(tr '\r\n' '  ' | sed 's/"command"[[:space:]]*:[[:space:]]*"/\
/' | sed -n -E '2s/^(([^"\\]|\\.)*)".*$/\1/p')
[ -n "$command" ] || exit 0

# Undo the JSON escapes that matter, drop quoted text and put each simple command on its own line.
commands=$(printf '%s\n' "$command" | sed -E '
  s/\\\\\\n/ /g
  s/\\[nr]/;/g
  s/\\t/ /g
  s/\\\\\\"//g
  s/\\"/"/g
  s/sh[[:space:]]+-[A-Za-z]*c[[:space:]]+["'\'']/sh ; /g
  s/"[^"]*"/"/g
  s/'\''[^'\'']*'\''/'\''/g
' | tr ';&|' '\n\n\n')

start='(^|[[:space:](])'
if printf '%s\n' "$commands" | grep -i -E -q \
  -e "${start}GITHUB_ACTIONS=" \
  -e "${start}export[[:space:]](.*[[:space:]])?GITHUB_ACTIONS([^[:alnum:]_]|\$)"; then
  blocked='the command sets GITHUB_ACTIONS, which makes local tests render screenshots as CI does'
elif printf '%s\n' "$commands" | grep -i -E -q \
  -e '(^|[[:space:](/\\])gradlew?(\.bat)?[[:space:]].*roborazzi'; then
  blocked='the command runs Roborazzi through Gradle, which renders or rewrites reference images'
else
  exit 0
fi
echo "Blocked: $blocked. Render and compare screenshots only in GitHub Actions." >&2
echo 'See "Screenshot tests" in AGENTS.md and .agents/skills/screenshot-workflow/SKILL.md.' >&2
exit 2
