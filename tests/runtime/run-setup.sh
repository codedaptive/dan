# Shared setup of codeteam's bash case runners, sourced first by tests/run.sh and tests/runtime/run-tail-*.sh. It ends
# the run before any setup when CODETEAM_RIT_SELECTOR picks none of the runner's cases, makes the runner's scratch
# folder scratchpad/tests-$$ in this repo and cds into it, sets the environment that keeps codeteam inside it, and
# defines ok, bad, check, step, G and run_end. CT and T come from this file's place (tests/runtime/), so each runner
# gets the same paths.
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export LC_ALL=C
CT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/bin/codeteam"
T="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/scratchpad/tests-$$"
# CODETEAM_RIT_SELECTOR runs the cases it names plus every setup step before the last of them (see step below), and
# ends once they have all reported when cases_start could count them; naming none ends here, before any setup.
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/cases_start.sh"
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/case_picked.sh"
cases_start "$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
# Remove the folders of runs that are gone: tests-<pid> and fake-zone-<pid> whose pid no longer exists. A pid kill -0
# may not signal ("not permitted") is alive, so its folder stays.
for d in "$(dirname "$T")"/tests-* "$(dirname "$T")"/fake-zone-*; do
  [[ -d "$d" && "$(basename "$d")" =~ ^(tests|fake-zone)-([0-9]+)$ ]] || continue
  err="$(kill -0 "${BASH_REMATCH[2]}" 2>&1)" || [[ "$err" == *"not permitted"* ]] || rm -rf "$d"
done
rm -rf "$T"; mkdir -p "$T"; cd "$T"
# Keep every git command inside the test folder: it lives in the codeteam repo,
# and a vanished worktree would otherwise let git walk up into codeteam itself.
export GIT_CEILING_DIRECTORIES="$T"
# Trust flags go to a test file, never to the real ~/.claude.json.
export CODETEAM_CLAUDE_JSON="$T/claude.json"; echo '{}' > "$CODETEAM_CLAUDE_JSON"
# Window groups come from a test file, never from codeteam's own windows.toml.
export CODETEAM_WINDOWS="$T/no-windows.toml"
# Mail stays in the sandbox: share/codeteam_mail_route.py routes by team name through the real
# ~/devlop/.codeteam-hosts.json, where a sandbox team named like a live one (moot) would be queued in the real
# ~/devlop/.codeteam-mail-outbox for another machine. A forwarded command is always delivered where it runs.
export CODETEAM_MAIL_FORWARDED=1
# CodeGraph: teardown unregisters team worktrees. codegraph honours CODEGRAPH_STATE_DIR, so even the real
# CLI reads and writes this folder, never ~/.codegraph. CODETEAM_CODEGRAPH points codeteam at a stub that keeps a plain
# registry file here. A PATH stub would lose: bin/codeteam puts /opt/homebrew/bin first on PATH.
export CODEGRAPH_STATE_DIR="$T/codegraph-state" CODETEAM_CODEGRAPH="$T/codegraph-stub"
cat > "$CODETEAM_CODEGRAPH" <<'EOS'
#!/bin/bash
# codegraph stand-in: one absolute path per line in codegraph-registry, beside this script.
D=$(cd "$(dirname "$0")" && pwd)
REG="$D/codegraph-registry"
echo "$*" >> "$D/codegraph-calls"
case "$1 $2" in
  "project remove") if [ -f "$REG" ]; then grep -vxF -- "$3" "$REG" > "$REG.tmp"; mv "$REG.tmp" "$REG"; fi ;;
  "project list")
    out=""
    if [ -f "$REG" ]; then while IFS= read -r p; do out="$out${out:+, }{\"root\": \"$p\"}"; done < "$REG"; fi
    echo "[$out]" ;;
esac
exit 0
EOS
chmod +x "$CODETEAM_CODEGRAPH"
# Init's hand steps and its herdr step read the person's machine. CTI runs codeteam with HOME=$T/home, which holds
# settings that pass step 9 (moot memory allowed, none asked) and a catalog generate.py that installs nothing (step 8);
# CODETEAM_GH is a gh that is signed in (step 2); HERDR_PLUGIN_CONFIG_DIR keeps the herdr plugin's teams.toml here, never
# in the real ~/.config.
mkdir -p "$T/home/.claude" "$T/home/dev_docs/simple-machines-docs/shared/agent_catalog/v4" "$T/herdr-config"
echo '{"permissions": {"allow": ["mcp__plugin_mootx01_memory__moot_memory_search"], "ask": []}}' > "$T/home/.claude/settings.json"
echo '# generate.py stand-in: installs nothing and exits 0.' > "$T/home/dev_docs/simple-machines-docs/shared/agent_catalog/v4/generate.py"
export CODETEAM_GH="$T/gh-stub" HERDR_PLUGIN_CONFIG_DIR="$T/herdr-config"
printf '#!/bin/bash\nexit 0\n' > "$CODETEAM_GH"; chmod +x "$CODETEAM_GH"
# CODETEAM_TEST_GROUP=validation runs the checks that need the real machine: the real tmutil and tmux, and the
# watch tests that wait on a timer (the wake checks via arrive, and --also).
VAL=; [ "$CODETEAM_TEST_GROUP" = validation ] && VAL=1
# Time Machine: init excludes each new scratchpad with `tmutil addexclusion`. A PATH stub would lose (bin/codeteam puts
# /usr/sbin and /usr/bin ahead of it on PATH), so CTI runs codeteam under a recorder that swaps subprocess.run: tmutil
# calls are appended to $T/tmutil-calls and succeed; every other call runs for real. It runs under Homebrew's python3
# because bin/codeteam re-executes itself on an older Python, which would drop the recorder. Validation uses the real
# tmutil.
cat > "$T/ct-tmstub.py" <<'EOS'
import runpy, subprocess, sys
log, ct, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
real_run = subprocess.run
def run(argv, *a, **kw):
    if isinstance(argv, (list, tuple)) and argv and argv[0] == "tmutil":
        with open(log, "a") as fh:
            fh.write(" ".join(argv[1:]) + "\n")
        return subprocess.CompletedProcess(argv, 0, "", "")
    return real_run(argv, *a, **kw)
subprocess.run = run
sys.argv = [ct, *rest]
runpy.run_path(ct, run_name="__main__")
EOS
if [ -n "$VAL" ]; then CTI="env HOME=$T/home $CT"
else CTI="env HOME=$T/home /opt/homebrew/bin/python3 $T/ct-tmstub.py $T/tmutil-calls $CT"; fi
PASS=0; FAIL=0; REPORTED=0
ok()  { PASS=$((PASS+1)); echo "  PASS $1"; }
bad() { FAIL=$((FAIL+1)); echo "  FAIL $1"; }
# run_end: the run's end. It stops this run's background jobs still running (a sleep a later line would kill holds the
# caller's output pipe open), removes $T and, when the runner set one, its fake zone $FZ, prints the summary and exits
# non-zero when a case failed.
run_end() {
  kill $(jobs -pr) 2>/dev/null
  cd /; rm -rf "$T" ${FZ:+"$FZ"}
  echo "== $PASS passed, $FAIL failed"
  [ $FAIL = 0 ]; exit
}
# check NAME BODY: an unpicked check is skipped, body and all. step NAME BODY: setup, a body that leaves state a later case
# reads (moot decision 8d13ec34); it runs and only a picked step's result is reported. No selector: every case reports.
# Each reported case counts; when the count reaches CASES_PICKED (cases_start.sh's count of the names the selector picks,
# empty with no selector or when they cannot be counted), no later case is picked, the steps left feed none, and the run ends there.
picked_end() { REPORTED=$((REPORTED+1)); [ "$REPORTED" = "$CASES_PICKED" ] && run_end; return 0; }
check() { case_picked "$1" || return 0; if eval "$2"; then ok "$1"; else bad "$1"; fi; picked_end; }
step() { if eval "$2"; then case_picked "$1" && ok "$1" && picked_end; else case_picked "$1" && bad "$1" && picked_end; fi; return 0; }
G() { git -c user.email=t@t -c user.name=t "$@"; }
