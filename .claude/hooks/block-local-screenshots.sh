#!/bin/sh
# PreToolUse guard for Bash and PowerShell. It keeps screenshot rendering in GitHub Actions by blocking
# a command that sets GITHUB_ACTIONS or gives Gradle a Roborazzi task or property.
# A guard against accidents, not a security boundary. Unreadable input passes.
#
# The text is matched without a shell parser. Quoted text with spaces, comment lines and here-documents
# pass, so messages, search patterns and notes may name these commands. The script of `sh -c` or
# `sh <<EOF` is checked. Script files, aliases, abbreviated task names and other ways to reach Gradle
# are out of reach.

# The command is the JSON string after the first "command" key. A quote inside any other string
# is escaped, so a path or a description cannot imitate that key.
command=$(tr '\r\n' '  ' | sed 's/"command"[[:space:]]*:[[:space:]]*"/\
/' | sed -n -E '2s/^(([^"\\]|\\.)*)".*$/\1/p')
[ -n "$command" ] || exit 0

# Undo the JSON escapes, with / for a backslash, and join the lines that a shell would run with semicolons.
# Then drop the text in quotes and put each simple command on its own line.
commands=$(printf '%s\n' "$command" | awk '{
  gsub(/\\\\/, "\001"); gsub(/\001(\\n|\\"|\047)/, ""); gsub(/\001/, "/")
  gsub(/\\[nr]/, "\n"); gsub(/\\t/, "\t"); gsub(/\\"/, "\"")
  count = split($0, lines, "\n")
  for (i = 1; i <= count; i++) {
    line = lines[i]
    if (end != "") {
      sub(/^\t+/, "", line)
      if (line == end) end = ""
      if (end == "" || !shell) continue
    } else if (match(line, /<<-?[ \t]*["\047]?[A-Za-z_][A-Za-z0-9_]*/) && substr(line, RSTART - 1, 1) !~ /[<0-9]/) {
      end = substr(line, RSTART, RLENGTH)
      sub(/.*[^A-Za-z0-9_]/, "", end)
      shell = substr(line, 1, RSTART - 1) ~ /(^|[^A-Za-z])(ba|da|k|z)?sh([ \t]+-[^ \t]*)*[ \t]*$/
    }
    if (line !~ /^[ \t]*#/) printf "%s;", line
  }
}' | sed -E '
  s/"([^"'\''[:space:];&|]*)"/\1/g
  s/'\''([^"'\''[:space:];&|]*)'\''/\1/g
  s,(sh|shell|cmd)(\.exe)?[[:space:]]([^"'\'';&|]*[[:space:]])?[-/][A-Za-z]*[cC](ommand)?[[:space:]]+["'\''],;,g
  s,"[^"]*/gradlew(\.bat)?",gradlew,g
  s,'\''[^'\'']*/gradlew(\.bat)?'\'',gradlew,g
  s/"[^"]*"/ /g
  s/'\''[^'\'']*'\''/ /g
  s/["'\'']/ /g
' | tr ';&|()`' '\n\n\n\n\n\n')

# An empty or false value is harmless. Excluded tasks, help about a task and a dry run render nothing.
first='^[[:space:]]*(([{!]|if|then|elif|else|while|until|do|time)[[:space:]]+)*([A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+)*'
after='(^|[[:space:]])(env|sudo|export|declare|typeset|set)[[:space:]]([^[:space:]]+[[:space:]]+)*'
if printf '%s\n' "$commands" | grep -i -E -q \
  -e "${first}GITHUB_ACTIONS=[^[:space:]f0]" -e "${after}GITHUB_ACTIONS=[^[:space:]f0]" \
  -e '(^|[[:space:]])export[[:space:]]+([^-#[:space:]][^[:space:]]*[[:space:]]+)*GITHUB_ACTIONS([[:space:]]|$)' \
  -e '\$env:GITHUB_ACTIONS[[:space:]]*=[[:space:]]*[^$[:space:]f0]'; then
  blocked='the command sets GITHUB_ACTIONS, which makes local tests run the screenshot cases as CI does'
elif printf '%s\n' "$commands" | sed -E '
  /[[:space:]]--dry-run/d
  s/[[:space:]](-x|--exclude-task|--task)[[:space:]=]+[^[:space:]]+//g
' | grep -i -E -q \
  -e '(^|[[:space:]/])gradlew?(\.bat)?[[:space:]](.*[[:space:]:])?[a-z${}]+roborazzi[a-z]*([[:space:]]|$)' \
  -e '(^|[[:space:]/])gradlew?(\.bat)?[[:space:]](.*[[:space:]])?-([PD]|[-a-z]*prop[[:space:]=])roborazzi'; then
  blocked='the command runs Roborazzi through Gradle, which renders or rewrites reference images'
else
  exit 0
fi
echo "Blocked: $blocked. Render and compare screenshots only in GitHub Actions." >&2
echo 'See "Screenshot tests" in AGENTS.md and .agents/skills/screenshot-workflow/SKILL.md.' >&2
exit 2
