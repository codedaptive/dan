#!/bin/bash
# zone/tests/zone-guard-brief-pending-moot.sh: the active zone's startup brief names the absolute
# pending moot file in backticks and says its parked pairs wait for moot when it has content. Missing,
# empty and whitespace-only files are not named. A control checks all briefs have the zone heading.
# Each brief runs this worktree's zone-guard.py with source "startup" (never "compact"), using only
# temporary files under scratchpad/ and a scratch HOME, removed on exit. Five checks on four briefs;
# no sleeps, no network.
root="$(cd "$(dirname "$0")/../.." && pwd)"
G="$root/share/claude-hooks/zone-guard.py"
T="$(mktemp -d "$root/scratchpad/zone-guard-brief-pending-moot.XXXXXX")"
trap 'rm -rf "$T"' EXIT
for v in $(compgen -e); do case "$v" in CODETEAM_*|CT_*) unset "$v";; esac; done
mkdir -p "$T/userhome" "$T/codeteam-home"
export HOME="$T/userhome"
export GIT_CEILING_DIRECTORIES="$T"
export CODETEAM_BIN=/usr/bin/true
export CODETEAM_HOME="$T/codeteam-home"
export PYTHONDONTWRITEBYTECODE=1

make_team() {
  local team="$1" w="$1/workcrews/Widget/repo-Widget"
  mkdir -p "$team/team" "$w/packages/Widget" "$team/workcrews/Widget/ledger/memory"
  printf '%s\n' '{"lanes": {"Widget": {"path": "packages/Widget"}}}' > "$team/team/team.json"
}
make_team "$T/team-full"
make_team "$T/team-empty"
make_team "$T/team-missing"
make_team "$T/team-whitespace"
PENDING="$T/team-full/workcrews/Widget/ledger/memory/pending-moot.md"
printf 'A parked memory pair.\n' > "$PENDING"
: > "$T/team-empty/workcrews/Widget/ledger/memory/pending-moot.md"
printf ' \t\n' > "$T/team-whitespace/workcrews/Widget/ledger/memory/pending-moot.md"

brief() {
  printf '%s' '{"source":"startup"}' | CODETEAM_SWT="$1/workcrews/Widget/repo-Widget" CODETEAM_SESSION=Widget \
    CODETEAM_ZONE=packages/Widget /opt/homebrew/bin/python3 "$G" start
}
FULL="$(brief "$T/team-full")"; full_rc=$?
EMPTY="$(brief "$T/team-empty")"; empty_rc=$?
MISSING="$(brief "$T/team-missing")"; missing_rc=$?
WHITESPACE="$(brief "$T/team-whitespace")"; whitespace_rc=$?
PASS=0; FAIL=0
row() {
  if [ "$1" = 0 ]; then PASS=$((PASS+1)); echo "  PASS $2"; else FAIL=$((FAIL+1)); echo "  FAIL $2"; fi
}
if printf '%s\n' "$FULL" | /opt/homebrew/bin/python3 -c '
import re, sys
path = "`" + sys.argv[1] + "`"
for line in sys.stdin:
    if path not in line:
        continue
    words = line.replace(path, "").lower()
    if (re.search(r"\b(?:pair\w*|park\w*)\b", words)
            and re.search(r"\b(?:wait\w*|await\w*|pending)\b", words)
            and re.search(r"\bmoot\b", words)):
        sys.exit(0)
sys.exit(1)
' "$PENDING"; then r=0; else r=1; fi
row $r "content: brief names the backticked absolute pending path and says parked pairs wait for moot"
if printf '%s' "$EMPTY" | grep -qF -- 'pending-moot.md'; then r=1; else r=0; fi
row $r "empty: brief does not name pending-moot.md"
if printf '%s' "$MISSING" | grep -qF -- 'pending-moot.md'; then r=1; else r=0; fi
row $r "missing: brief does not name pending-moot.md"
if printf '%s' "$WHITESPACE" | grep -qF -- 'pending-moot.md'; then r=1; else r=0; fi
row $r "whitespace only: brief does not name pending-moot.md"
if [ "$full_rc" -eq 0 ] && [ "$empty_rc" -eq 0 ] && [ "$missing_rc" -eq 0 ] && [ "$whitespace_rc" -eq 0 ] \
  && ! grep -q error_fail_open "$T/userhome/.claude/audit/hook-events.log" 2>/dev/null \
  && printf '%s' "$FULL" | grep -qF -- '## Your zone: `packages/Widget`' \
  && printf '%s' "$EMPTY" | grep -qF -- '## Your zone: `packages/Widget`' \
  && printf '%s' "$MISSING" | grep -qF -- '## Your zone: `packages/Widget`' \
  && printf '%s' "$WHITESPACE" | grep -qF -- '## Your zone: `packages/Widget`'; then r=0; else r=1; fi
row $r "control: all briefs are non-empty and carry the zone heading, without guard errors"
echo "== zone-guard-brief-pending-moot: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
