#!/bin/bash
# Sourced by the pretool shell tests; discovery may also run this file alone.
if [ "${BASH_SOURCE[0]}" = "$0" ]; then exit 0; fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
G="$root/share/claude-hooks/zone-guard.py"
PASS=0; FAIL=0
run() { echo "{\"tool_name\":\"$1\",\"tool_input\":$2,\"cwd\":\"$W\"}" | /opt/homebrew/bin/python3 "$G" pretool >/dev/null 2>&1; echo $?; }
expect() { got=$(run "$2" "$3"); if [ "$got" = "$1" ]; then PASS=$((PASS+1)); echo "  PASS $4"; else FAIL=$((FAIL+1)); echo "  FAIL $4 (exit $got, wanted $1)"; fi; }
