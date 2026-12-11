#!/bin/bash
# Subagent notices name the zone, extra owned paths and the applicable test commands.
source "$(dirname "$0")/zone-guard-setup.sh"
notice() (
  for key in $(compgen -e); do case "$key" in CODETEAM_*|CT_*) unset "$key";; esac; done
  export CODETEAM_ZONE=packages/kits/AKit CODETEAM_SESSION=AKit
  export CODETEAM_SWT="/nonexistent/$1/workcrews/AKit/repo-AKit" CODETEAM_HOME=/nonexistent/home
  if [ "$2" = owns ]; then export CODETEAM_OWNS='packages/libs/ALib:packages/libs/BLib'; fi
  printf '{}' | /opt/homebrew/bin/python3 "$G" subagent | /opt/homebrew/bin/python3 -c 'import json,sys; print(json.load(sys.stdin)["hookSpecificOutput"]["additionalContext"])'
)
MOOT_OWNS="$(notice team-moot owns)"
MOOT_NO_OWNS="$(notice team-moot no-owns)"
NON_MOOT="$(notice team-x owns)"
row() {
  if [ "$1" = 0 ]; then PASS=$((PASS+1)); echo "  PASS $2"; else FAIL=$((FAIL+1)); echo "  FAIL $2"; fi
}
for text in "$MOOT_OWNS" "$NON_MOOT"; do
  if [[ "$text" == *'`packages/kits/AKit`'* && "$text" == *'`packages/libs/ALib`'* && "$text" == *'`packages/libs/BLib`'* && "$text" == *'`docs/reference`'* && "$text" == *'`docs/internal/reference`'* && "$text" == *'`docs/_public`'* ]]; then r=0; else r=1; fi
  row "$r" 'notice names owned paths and documentation paths'
done
if [[ "$MOOT_OWNS" == *'make zone-test-one DIR=packages/kits/AKit[/...]'*'DIR=packages/libs/ALib[/...]'*'DIR=packages/libs/BLib[/...]'*'make test-one DIR=packages/kits/AKit[/...]'*'DIR=packages/libs/ALib[/...]'*'DIR=packages/libs/BLib[/...]'* ]]; then r=0; else r=1; fi
row "$r" 'notice names both test commands and all DIR choices'
if [[ "$MOOT_NO_OWNS" == *'`packages/kits/AKit`'* && "$MOOT_NO_OWNS" == *'make zone-test-one DIR=packages/kits/AKit[/...]'* && "$MOOT_NO_OWNS" == *'make test-one DIR=packages/kits/AKit[/...]'* && "$MOOT_NO_OWNS" != *'packages/libs/ALib'* && "$MOOT_NO_OWNS" != *'packages/libs/BLib'* ]]; then r=0; else r=1; fi
row "$r" 'without extra owns only the zone path and test commands are named'
echo "== zone-guard-moot-owns: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
