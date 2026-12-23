#!/usr/bin/env bash
# BMAD Planning & Orchestrator — keep secrets out of what a discovery script prints (stdin → stdout).
#
#   ... | bash "${CLAUDE_PLUGIN_ROOT}/scripts/mask-filter.sh"
#
# Every discover script that prints grep lines from the code (setup-discover, prereq-discover,
# bpm-discover) pipes them through here. A line that may carry a secret prints only as
# "path:line: [secret line hidden: NAMES]" (scripts/mask.py, the one list of secret words).
# With no Python, a wider word list is used and the line is hidden the same way (no names).
# PLANNING ONLY: reads stdin, never a file.

HERE=$(cd "$(dirname "$0")" && pwd)
if bash "$HERE/py.sh" -c 'pass' >/dev/null 2>&1; then
  exec bash "$HERE/py.sh" "$HERE/mask.py" "$@"
fi
# No Python (Windows without it, a bare container): one wider word list, no names printed.
# Stricter than mask.py where a miss leaks (any pass / pw / mk name, any e-mail or admin row with
# another quoted value), looser where it only hides (no bare "key" / "pin" / "private").
LC_ALL=C awk '
{
  sub(/\r$/, "")
  low = tolower($0)
  hide = 0
  if (low ~ /(secret|token|passw|pwd|passphrase|passcode|credential|dsn|salt|signature|(private|api|secret|access|auth|app|jwt|encryption|encrypt|signing|master|session|client|license|webhook|hmac)_?key|authorization[" \047]*:|bearer |-----begin)/) hide = 1
  else if (low ~ /(^|[^a-z0-9])(pass|pw|mk|pin|mat_?khau|matkhau)([^a-z0-9]|$)/ || low ~ /(mật kh|mẬt kh|MẬT KH)/ || $0 ~ /MẬT KHẨU/) hide = 1
  else if (low ~ /(hash::make|bcrypt|argon2|hashpw|hashsync|password_hash|create_?superuser|create_?user|set_?password|make_password|insert into)/) hide = 1
  else if (low ~ /(mysql|mariadb|mongosh|mongo|sqlcmd|redis-cli|sshpass|psql|pg_dump)[^|]* -/) hide = 1
  else if (low ~ /(^|[ =])(-u|--user)[ =]+[^ :]+:[^ ]/ && low !~ /(-u|--user)[ =]+[0-9]+:[0-9]+/) hide = 1
  else if (low ~ /:\/\/[^\/ ]*@/) hide = 1
  else if ((low ~ /[a-z0-9._+-]+@[a-z0-9-]+\.[a-z]/ || low ~ /["\047](admin|root|sa|superuser|administrator)["\047]/) && gsub(/["\047][^"\047]+["\047]/, "&", low) >= 2) hide = 1
  else if (low ~ /(^|[^a-z0-9_])key[" \047]*[:=][ ]*["\047][^"\047]*[0-9][^"\047]*["\047]/) hide = 1
  if (hide) {
    pre = ""
    if (match($0, /^([A-Za-z]:[\\\/])?[^:]+:[0-9]+:/)) pre = substr($0, 1, RLENGTH)
    print pre " [secret line hidden]"
  } else print
}'
