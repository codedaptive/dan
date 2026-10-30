#!/bin/bash
# zone/tests/zone-guard-scratch.sh: everything under a lane's own scratchpad/ and
# ledger/ is the lane's own, even inside a git clone kept there (a clone's .git
# made worktree_root take it for a lane worktree, so writes there were refused).
# Runs zone-guard.py's pretool mode on a throwaway team folder inside ~/devlop,
# so the guard applies; the folder is removed on exit.
root="$(cd "$(dirname "$0")/../.." && pwd)"
G="$root/share/claude-hooks/zone-guard.py"
T="$root/scratchpad/zone-guard-scratch-test-$$"
trap 'rm -rf "$T"' EXIT
rm -rf "$T"
L="$T/team-x/workcrews/AKit"; W="$L/repo-AKit"; O="$T/team-x/workcrews/BKit"
mkdir -p "$T/team-x/team" "$W/packages/kits/AKit" "$O/scratchpad"
export GIT_CEILING_DIRECTORIES="$T"
git -C "$W" init -q
# A tracked file at the repo top, outside the zone (untracked top files are the lane's own).
echo x > "$W/README"; git -C "$W" add -A; git -C "$W" -c user.email=t@t -c user.name=t commit -qm init
[ -n "$(git -C "$W" ls-files README)" ] || { echo "  FAIL setup: lane repo not created"; exit 1; }
echo '{"lanes": {"AKit": {"path": "packages/kits/AKit"}, "BKit": {"path": "packages/kits/BKit"}}}' > "$T/team-x/team/team.json"
# A clone with a tracked file in the lane's scratchpad and ledger, and one in another lane's scratchpad.
for c in "$L/scratchpad/pf-clone" "$L/ledger/replay/clone" "$O/scratchpad/pf-clone"; do
    mkdir -p "$c/src"; echo x > "$c/src/a.py"; git -C "$c" init -q
    git -C "$c" add -A; git -C "$c" -c user.email=t@t -c user.name=t commit -qm init
    [ -n "$(git -C "$c" ls-files src/a.py)" ] || { echo "  FAIL setup: clone $c not created"; exit 1; }
done
# A symlink in the lane's scratchpad to the lane repo's top, outside the zone.
ln -s "$W" "$L/scratchpad/link"
export CODETEAM_ZONE=packages/kits/AKit CODETEAM_SESSION=AKit CODETEAM_SWT="$W"
PASS=0; FAIL=0
run() { echo "{\"tool_name\":\"$1\",\"tool_input\":$2,\"cwd\":\"$W\"}" | /opt/homebrew/bin/python3 "$G" pretool >/dev/null 2>&1; echo $?; }
expect() { got=$(run "$2" "$3"); if [ "$got" = "$1" ]; then PASS=$((PASS+1)); echo "  PASS $4"; else FAIL=$((FAIL+1)); echo "  FAIL $4 (exit $got, wanted $1)"; fi; }
expect 0 Edit "{\"file_path\":\"$L/scratchpad/pf-clone/src/a.py\"}" "an edit in a clone in the lane's scratchpad is allowed"
expect 0 Bash "{\"command\":\"rm -rf $L/scratchpad/pf-clone\"}" "rm of a clone in the lane's scratchpad is allowed"
expect 0 Bash "{\"command\":\"echo y > $L/scratchpad/pf-clone/src/a.py\"}" "a shell write in a scratchpad clone is allowed"
expect 0 Edit "{\"file_path\":\"$L/ledger/replay/clone/src/a.py\"}" "an edit in a clone in the lane's ledger is allowed"
expect 2 Edit "{\"file_path\":\"$O/scratchpad/pf-clone/src/a.py\"}" "a clone in another lane's scratchpad stays outside"
expect 2 Edit "{\"file_path\":\"$L/scratchpad/link/README\"}" "a symlink in the scratchpad does not make its target own"
cwdrun() { echo "{\"tool_name\":\"Bash\",\"tool_input\":{\"command\":\"xcodebuild\"},\"cwd\":\"$L/scratchpad/link\"}" | /opt/homebrew/bin/python3 "$G" pretool >/dev/null 2>&1; echo $?; }
got=$(cwdrun); if [ "$got" = 2 ]; then PASS=$((PASS+1)); echo "  PASS a build from a scratchpad symlink to the repo is refused"; else FAIL=$((FAIL+1)); echo "  FAIL a build from a scratchpad symlink to the repo is refused (exit $got, wanted 2)"; fi
echo "  $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
