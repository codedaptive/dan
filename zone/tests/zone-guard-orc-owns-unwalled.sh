#!/bin/bash
# zone/tests/zone-guard-orc-owns-unwalled.sh: the zone guard refuses an unwalled '.' lane's write to a path the
# manifest's top-level `orchestrator_owns` names (REQUEST #1015; ruling R-3 Q-6; Kong's F-1). The lane is Widget,
# zone '.', and team/team.json names only Widget, so no other lane has an area here: unwalled. zone-guard.py's main
# runs pretool for such a lane when the manifest's orchestrator_owns is non-empty. Checks: an Edit to teams/x.toml,
# and shell writes to it by echo >, by tee, by cp into the owned folder and by rm, are refused (exit 2); the refusal's
# stderr names Orc-X and the orchestrator and not "outside zone". Controls: an Edit to bin/foo and to docs/x.md is
# allowed; so are a shell write to bin/foo (echo > bin/foo) and git rm teams/x.toml (git is not checked for an
# unwalled lane; push-up refuses the push), and make test-one, cargo test and make build, which a zoned lane is
# refused (nothing more is refused for an unwalled lane); with a manifest without the key, the Edit to teams/x.toml
# is allowed. Fourteen checks: thirteen python3 runs of the worktree's zone-guard.py in pretool mode, each with its
# own JSON on stdin (check 2 reads the stderr of check 1's run, so it is not a run of its own). Nothing is executed:
# every command is only the JSON the guard reads. The team folder team-x and its Widget worktree are throwaway
# folders under scratchpad/, removed on exit; HOME is a scratch folder too (the guard logs to $HOME/.claude/audit).
# No sleeps, no network: about a second. The guard runs by its own path (never $CODETEAM_HOME's copy).
root="$(cd "$(dirname "$0")/../.." && pwd)"
G="$root/share/claude-hooks/zone-guard.py"
T="$root/scratchpad/zone-guard-orc-owns-unwalled-test-$$"
trap 'rm -rf "$T"' EXIT
rm -rf "$T"
# Same result from a lane session as from a plain shell: clear every CODETEAM_* and CT_* the caller
# exported, then set the lane's own facts (zone-guard-orc-owns.sh does the same).
for v in $(compgen -e); do case "$v" in CODETEAM_*|CT_*) unset "$v";; esac; done
# Widget, not a *Kit name: an AKit lane gives owns_doc the stem "A".
L="$T/team-x/workcrews/Widget"; W="$L/repo-Widget"
mkdir -p "$T/team-x/team" "$W/teams" "$W/bin" "$W/docs" "$T/home"
export GIT_CEILING_DIRECTORIES="$T"
git -C "$W" init -q
echo x > "$W/teams/x.toml"
echo x > "$W/bin/foo"
echo x > "$W/docs/x.md"
# Tracked to match production: a lane under ~/devlop, where an untracked top-level entry is the lane's own
# (classify "own"). Under this scratch HOME the worktree classifies "free" instead, so an untracked owned path is
# refused here too; the tracking changes nothing in these checks.
git -C "$W" add -A; git -C "$W" -c user.email=t@t -c user.name=t commit -qm init
git -C "$W" ls-files --error-unmatch teams/x.toml bin/foo docs/x.md >/dev/null 2>&1 \
  || { echo "  FAIL setup: lane repo not created"; exit 1; }
echo '{"lanes": {"Widget": {"path": "."}}}' > "$T/team-x/team/team.json"
# The manifests: one with the key (top level, before the [[lanes]] table), one without it.
cat > "$T/orc.toml" <<'TOML'
product = "codeteam"
orchestrator_owns = ["teams"]

[[lanes]]
name = "Widget"
path = "."
TOML
cat > "$T/no-key.toml" <<'TOML'
product = "codeteam"

[[lanes]]
name = "Widget"
path = "."
TOML
export HOME="$T/home" CODETEAM_HOME="$root" CODETEAM_BIN=/usr/bin/true
export CODETEAM_ZONE=. CODETEAM_SESSION=Widget CODETEAM_SWT="$W"
export PYTHONDONTWRITEBYTECODE=1
ERR="$T/stderr.txt"
PASS=0; FAIL=0
# One pretool run of the guard: prints its exit code; its stderr is left in $ERR.
run() { echo "{\"tool_name\":\"$1\",\"tool_input\":$2,\"cwd\":\"$W\"}" | /opt/homebrew/bin/python3 "$G" pretool >/dev/null 2>"$ERR"; echo $?; }
expect() { got=$(run "$2" "$3"); if [ "$got" = "$1" ]; then PASS=$((PASS+1)); echo "  PASS $4"; else FAIL=$((FAIL+1)); echo "  FAIL $4 (exit $got, wanted $1)"; fi; }
# 1. Refused: an Edit to teams/x.toml, which orchestrator_owns names (the lane is unwalled, zone '.').
CODETEAM_MANIFEST="$T/orc.toml" expect 2 Edit "{\"file_path\":\"$W/teams/x.toml\"}" "unwalled: an edit to teams/x.toml, which orchestrator_owns names, is refused (exit 2)"
# 2. The refusal (check 1's run, its stderr) names the orchestrator Orc-X and is not the zoned "outside zone" text.
if grep -q "Orc-X" "$ERR" && grep -q "orchestrator" "$ERR" && ! grep -q "outside zone" "$ERR"; then
  PASS=$((PASS+1)); echo "  PASS unwalled: the refusal's stderr names Orc-X and the orchestrator, and not 'outside zone'"
else
  FAIL=$((FAIL+1)); echo "  FAIL unwalled: the refusal's stderr names Orc-X and the orchestrator, and not 'outside zone' (stderr: $(head -c 200 "$ERR" | tr '\n' ' '))"
fi
# 3. Refused: a shell write to the same path, a redirect.
CODETEAM_MANIFEST="$T/orc.toml" expect 2 Bash '{"command":"echo x > teams/x.toml"}' "unwalled: a shell write, echo x > teams/x.toml, is refused (exit 2)"
# 4. Refused: a shell write by rm, a write-command branch of the guard.
CODETEAM_MANIFEST="$T/orc.toml" expect 2 Bash '{"command":"rm teams/x.toml"}' "unwalled: rm teams/x.toml is refused (exit 2)"
# 5. Refused: a copy into the owned folder, the cp branch (its destination is teams/).
CODETEAM_MANIFEST="$T/orc.toml" expect 2 Bash '{"command":"cp bin/foo teams/"}' "unwalled: cp bin/foo teams/ (a copy into the owned folder) is refused (exit 2)"
# 6. Refused: a pipe into tee, the tee branch.
CODETEAM_MANIFEST="$T/orc.toml" expect 2 Bash '{"command":"echo x | tee teams/x.toml"}' "unwalled: echo x | tee teams/x.toml is refused (exit 2)"
# 7-8. Controls: an edit to any other path is allowed for an unwalled lane.
CODETEAM_MANIFEST="$T/orc.toml" expect 0 Edit "{\"file_path\":\"$W/bin/foo\"}" "unwalled control: an edit to bin/foo, not orchestrator_owns, is allowed (exit 0)"
CODETEAM_MANIFEST="$T/orc.toml" expect 0 Edit "{\"file_path\":\"$W/docs/x.md\"}" "unwalled control: an edit to docs/x.md, not orchestrator_owns, is allowed (exit 0)"
# 9. Control: a shell write to a path not orchestrator_owns is allowed.
CODETEAM_MANIFEST="$T/orc.toml" expect 0 Bash '{"command":"echo x > bin/foo"}' "unwalled control: echo x > bin/foo, a shell write to a path not orchestrator_owns, is allowed (exit 0)"
# 10. Control: git is not checked for an unwalled lane (INTERFACE); push-up refuses the push, not the guard.
CODETEAM_MANIFEST="$T/orc.toml" expect 0 Bash '{"command":"git rm teams/x.toml"}' "unwalled control: git rm teams/x.toml is allowed (exit 0): git is not checked for an unwalled lane"
# 11-13. Controls: the make and build commands a zoned lane is refused are allowed for an unwalled lane.
CODETEAM_MANIFEST="$T/orc.toml" expect 0 Bash '{"command":"make test-one DIR=bin"}' "unwalled control: make test-one DIR=bin is allowed (exit 0)"
CODETEAM_MANIFEST="$T/orc.toml" expect 0 Bash '{"command":"cargo test"}' "unwalled control: cargo test is allowed (exit 0)"
CODETEAM_MANIFEST="$T/orc.toml" expect 0 Bash '{"command":"make build"}' "unwalled control: make build is allowed (exit 0)"
# 14. Control: the same Edit to teams/x.toml is allowed with a manifest that has no orchestrator_owns.
CODETEAM_MANIFEST="$T/no-key.toml" expect 0 Edit "{\"file_path\":\"$W/teams/x.toml\"}" "unwalled control: the edit to teams/x.toml is allowed with a manifest that has no orchestrator_owns (exit 0)"
echo "== zone-guard-orc-owns-unwalled: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
