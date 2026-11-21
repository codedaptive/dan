#!/bin/bash
# zone/tests/zone-guard-doc-exception.sh: the zone guard's subagent notice (zone-guard.py `subagent`, the
# SubagentStart rule_text) names the paths for the zone's own SPEC and INTERFACE exception
# from REQUEST #947: `docs/reference`, `docs/internal/reference` and their `docs/_public` copies.
# Checks a zoned lane (AKit, zone
# packages/kits/AKit) on a team folder named team-x (the non-MOOT notice). Runs the worktree's own
# zone-guard.py by its own path (never $CODETEAM_HOME), in a throwaway folder under scratchpad/ that is
# removed on exit. One check, one python3 run for the guard: well under a second. No sleeps, no network.
source "$(dirname "$0")/zone-guard-setup.sh"
T="$root/scratchpad/zone-guard-doc-exception-test-$$"
trap 'rm -rf "$T"' EXIT
rm -rf "$T"
# Same result from a lane session as from a plain shell: clear every CODETEAM_* and CT_* the caller
# exported, then set the lane's own facts per run (zone-guard-orc-owns.sh does the same).
for v in $(compgen -e); do case "$v" in CODETEAM_*|CT_*) unset "$v";; esac; done
mkdir -p "$T/team-x/workcrews/AKit/repo-AKit/packages/kits/AKit" "$T/home"
export GIT_CEILING_DIRECTORIES="$T"
export CODETEAM_BIN=/usr/bin/true
export CODETEAM_HOME="$T/home"
# The subagent notice for the AKit lane in the team folder $1 (the product is the folder's name after team-).
notice() {
  printf '{}' | CODETEAM_SWT="$1/workcrews/AKit/repo-AKit" CODETEAM_SESSION=AKit CODETEAM_ZONE=packages/kits/AKit \
    /opt/homebrew/bin/python3 "$G" subagent
}
NON_MOOT="$(notice "$T/team-x")"
row() {   # $1 = 0 when the check passed, $2 = the row's name
  if [ "$1" = 0 ]; then PASS=$((PASS+1)); echo "  PASS $2"; else FAIL=$((FAIL+1)); echo "  FAIL $2"; fi
}
if printf '%s' "$NON_MOOT" | grep -qF -- '`docs/reference`' && printf '%s' "$NON_MOOT" | grep -qF -- '`docs/internal/reference`' && printf '%s' "$NON_MOOT" | grep -qF -- '`docs/_public`'; then r=0; else r=1; fi
row $r "zoned non-MOOT: the subagent notice names the SPEC and INTERFACE exception in docs/reference or docs/internal/reference"
echo "== zone-guard-doc-exception: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
