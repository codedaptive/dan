#!/bin/bash
# codeteam test suite. Runs entirely under scratchpad/tests-$$ and scratchpad/fake-zone-$$ (this run's pid) in the repo
# this script lives in. A run removes only its own two folders and those of runs whose pid is gone; it removes its own
# at the end of the file or, under a selector whose picked names cases_start.sh can count, once its last picked case
# has reported (run_end).
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
CT="$(cd "$(dirname "$0")/.." && pwd)/bin/codeteam"
T="$(cd "$(dirname "$0")/.." && pwd)/scratchpad/tests-$$"
# The fake zone (made further down). A physical path: push-up's TOOL_DIR is resolved, and the walls table compares it
# with the guard's CODETEAM_HOME.
FZ="$(cd "$(dirname "$CT")/.." && pwd -P)/scratchpad/fake-zone-$$"
# CODETEAM_RIT_SELECTOR runs the cases it names plus every setup step before the last of them (see step below), and
# ends once they have all reported when cases_start could count them; naming none ends here, before any setup.
source "$(cd "$(dirname "$0")" && pwd)/runtime/cases_start.sh"
source "$(cd "$(dirname "$0")" && pwd)/runtime/case_picked.sh"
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
# CodeGraph: init pins worktrees and teardown unregisters them. codegraph honours CODEGRAPH_STATE_DIR, so even the real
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
  "project pin") grep -qxF -- "$3" "$REG" 2>/dev/null || echo "$3" >> "$REG" ;;
  "project remove") if [ -f "$REG" ]; then grep -vxF -- "$3" "$REG" > "$REG.tmp"; mv "$REG.tmp" "$REG"; fi ;;
  "project list")
    out=""
    if [ -f "$REG" ]; then while IFS= read -r p; do out="$out${out:+, }{\"root\": \"$p\"}"; done < "$REG"; fi
    echo "[$out]" ;;
esac
exit 0
EOS
chmod +x "$CODETEAM_CODEGRAPH"
reg_has() { grep -qxF -- "$1" "$T/codegraph-registry"; }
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
if [ -n "$VAL" ]; then CTI="$CT"; else CTI="/opt/homebrew/bin/python3 $T/ct-tmstub.py $T/tmutil-calls $CT"; fi
PASS=0; FAIL=0; REPORTED=0
ok()  { PASS=$((PASS+1)); echo "  PASS $1"; }
bad() { FAIL=$((FAIL+1)); echo "  FAIL $1"; }
# run_end: the run's end. It stops this run's background jobs still running (a sleep a later line would kill holds the
# caller's output pipe open), removes its two folders, prints the summary and exits non-zero when a case failed.
run_end() {
  kill $(jobs -pr) 2>/dev/null
  cd /; rm -rf "$T" "$FZ"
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

# --- product repo: github (origin), a bare anchor cloned from it, and the
#     develop checkout in design/, named like the real one
git init -q --bare -b develop repos/github/mootx01-ee.git
git clone -q repos/github/mootx01-ee.git seed 2>/dev/null
( cd seed && git checkout -q -b develop && mkdir -p kits/AKit kits/BKit bench \
  && echo a > kits/AKit/a && echo b > kits/BKit/b && echo h > bench/h && echo s > README \
  && mkdir -p .claude && echo p > .claude/PROJECT.md \
  && G add -A && G commit -qm init && git push -q origin develop )
git clone -q --bare repos/github/mootx01-ee.git repos/mootx01-ee.git
R="$T/devlop/moot-team"
git -C repos/mootx01-ee.git worktree add -q "$R/design/mootx01-ee-develop" develop
D="$R/design/mootx01-ee-develop"
mkdir -p "$T/bp"; echo orders > "$T/bp/BACKPORTER.md"
GH0=$(git -C repos/github/mootx01-ee.git rev-parse develop)
fp() { { git -C repos/mootx01-ee.git worktree list --porcelain | grep -E '^(worktree|locked)'
         git -C repos/mootx01-ee.git config --list --local | sort; ls repos/mootx01-ee.git/hooks; } | shasum | cut -c1-12; }
BEFORE=$(fp)

cat > moot.toml <<EOT
product = "moot"
repo = "$D"
base = "develop"
worktree_root = "$R"
model = "claude-opus-5-5"
lane_permission_mode = "auto"
orc_permission_mode = "bypassPermissions"
builder = "Nagatha"
guard = "Kong"
links = ["lab"]
sleep_clean = "touch CLEANED"
leadership_profile = "Homebrew"
workcrew_profile = "Clear Dark"
[env]
DATA_DIR = "{root}/data"
[session_links]
benchmark-work = "{root}/data"
[[pins]]
name = "prodpin"
repo = "$T/repos/mootx01-ee.git"
ref = "develop"
[[lanes]]
glob = "kits/*"
[[lanes]]
name = "tooling"
path = "."
owns = ["README", "bench"]
guide = "TOOLING.md"
[[lanes]]
path = "bench"
role = "verifier"
job = "Benchmark harness"
[[assistants]]
name = "Designer-Test"
role = "designer"
tier = "design"
[[assistants]]
name = "Nagatha"
tier = "integration"
permission_mode = "bypassPermissions"
[[assistants]]
name = "Kong"
tier = "exchange"
[[assistants]]
name = "Perkins"
tier = "integration"
[[assistants]]
name = "Backporter"
home = "$T/bp"
external = true
links = ["lab"]
EOT

ls_() { ls "$1" | tr '\n' ' '; }
echo "== layout"
step "init" "$CTI init moot.toml --all-lanes >/dev/null"
check "init pins the team's new standing worktrees in CodeGraph (the two tier checkouts and the lanes)" "reg_has $R/integration/mootx01-ee-develop-integration && reg_has $R/exchange/mootx01-ee-integration-exchange && reg_has $R/workcrews/AKit/mootx01-ee-exchange-AKit && reg_has $R/workcrews/BKit/mootx01-ee-exchange-BKit && reg_has $R/workcrews/tooling/mootx01-ee-exchange-tooling && reg_has $R/workcrews/bench/mootx01-ee-exchange-bench"
check "top level: design, integration, exchange, workcrews, team, the pin, the restart file" "[ \"\$(ls_ $R)\" = 'design exchange integration prodpin restart-orchestrator.command team workcrews ' ]"
check "design: the develop checkout (its own .claude kept) and the two sessions' records" "[ \"\$(ls_ $R/design)\" = 'Designer-Test Orc-Moot mootx01-ee-develop ' ]"
check "integration: its checkout, Nagatha and Perkins" "[ \"\$(ls_ $R/integration)\" = 'Nagatha Perkins agent-memory mootx01-ee-develop-integration ' ]"
check "exchange: its checkout and Kong" "[ \"\$(ls_ $R/exchange)\" = 'Kong agent-memory mootx01-ee-integration-exchange ' ]"
check "session records" "[ \"\$(ls_ $R/integration/Nagatha)\" = 'benchmark-work ledger scratchpad ' ]"
check "lane worktree name" "[ -d $R/workcrews/AKit/mootx01-ee-exchange-AKit ]"
check "lane ledger contents" "[ \"\$(ls_ $R/workcrews/AKit/ledger)\" = 'channel.log issues.md memory reports ' ]"
if [ "$CODETEAM_TEST_GROUP" != validation ]; then
  check "init's Time Machine calls go to the recorder, not the real tmutil" "grep -Fxq -- 'addexclusion $R/workcrews/AKit/scratchpad' '$T/tmutil-calls' && [ \"\$(wc -l < '$T/tmutil-calls' | tr -d ' ')\" = 9 ]"
else
  check "scratchpad excluded from Time Machine" "tmutil isexcluded $R/workcrews/AKit/scratchpad | grep -q Excluded"
fi
check "team-links in ~/devlop" "[ -f $T/devlop/team-links/lab--moot.log ]"
check "Backporter channel in team/" "[ -f $R/team/Backporter.log ]"
check "agent memory links into the ledger" "[ \"\$(readlink $R/workcrews/AKit/mootx01-ee-exchange-AKit/kits/AKit/.claude/agent-memory)\" = '$R/workcrews/AKit/ledger/memory' ]"
A() { git -C repos/mootx01-ee.git merge-base --is-ancestor "$1" "$2"; }
check "branch line: develop -> integration -> exchange -> lane" "A develop integration && A integration exchange && A exchange lane/AKit"
check "every checkout is on its tier's branch" "[ \"\$(git -C $R/integration/mootx01-ee-develop-integration branch --show-current)\" = integration ] && [ \"\$(git -C $R/exchange/mootx01-ee-integration-exchange branch --show-current)\" = exchange ]"
check "no detached checkouts anywhere" "! git -C repos/mootx01-ee.git worktree list --porcelain | grep -q '^detached'"
check "pin on its own branch, current link" "[ \"\$(git -C $R/prodpin/mootx01-ee-develop-pin branch --show-current)\" = pin/moot ] && [ \"\$(readlink $R/prodpin/current)\" = '$R/prodpin/mootx01-ee-develop-pin' ]"
check "integration and exchange backed up to origin" "git -C repos/github/mootx01-ee.git rev-parse -q --verify integration >/dev/null && git -C repos/github/mootx01-ee.git rev-parse -q --verify exchange >/dev/null"
check "session link in a lane folder" "[ \"\$(readlink $R/workcrews/AKit/benchmark-work)\" = '$R/data' ]"
check "status reports no detached checkouts" "! $CT status moot.toml | grep -q DETACHED"
echo "== launch and roles"
$CT launch moot.toml all --dry-run > launch.out
check "Backporter is not launched" "! grep -q Backporter launch.out"
check "leadership windows use the leadership profile" "grep -q 'Orc-Moot: would launch.*in Homebrew' launch.out && grep -q 'Kong: would launch.*in Homebrew' launch.out"
check "workcrew windows use the workcrew profile" "grep -q 'Coord-AKit: would launch.*in Clear Dark' launch.out"
check "restart file at the team root launches the orchestrator here" "[ -x $R/restart-orchestrator.command ] && grep -q 'launch .*moot.toml. orc --here' $R/restart-orchestrator.command"
check "orchestrator starts in the develop checkout" "grep -q \"^cd '$D'\" $R/team/launch/orc.sh"
check "designer starts in the develop checkout" "grep -q \"^cd '$D'\" $R/team/launch/Designer-Test.sh"
check "Kong starts in the exchange checkout" "grep -q \"^cd '$R/exchange/mootx01-ee-integration-exchange'\" $R/team/launch/Kong.sh"
check "Perkins starts in the integration checkout" "grep -q \"^cd '$R/integration/mootx01-ee-develop-integration'\" $R/team/launch/Perkins.sh"
check "staff records in their tier" "grep -q \"TMPDIR='$R/design/Orc-Moot/scratchpad/'\" $R/team/launch/orc.sh && grep -q \"TMPDIR='$R/integration/Perkins/scratchpad/'\" $R/team/launch/Perkins.sh"
check "TMPDIR points at the scratchpad" "grep -q \"TMPDIR='$R/workcrews/AKit/scratchpad/'\" $R/team/launch/AKit.sh"
check "session commits under its own name" "grep -q \"GIT_AUTHOR_NAME='Coord-AKit'\" $R/team/launch/AKit.sh && grep -q \"GIT_COMMITTER_NAME='Coord-AKit'\" $R/team/launch/AKit.sh"
check "own auto memory per session" "grep -q 'workcrews/AKit/ledger/memory/auto' $R/team/launch/AKit.sh && grep -q 'design/Designer-Test/ledger/memory/auto' $R/team/launch/Designer-Test.sh"
check "Claude Code temp in the scratchpad" "grep -q \"CLAUDE_CODE_TMPDIR='$R/workcrews/AKit/scratchpad'\" $R/team/launch/AKit.sh"
check "settings.local.json removed only from codeteam's .claude" "grep -q 'gitignore 2>/dev/null)\" = .\\*. ] && rm -f' $R/team/launch/orc.sh"
check "model passed" "grep -q -- \"--model claude-opus-5-5\" $R/team/launch/AKit.sh"
check "role lists feature worktrees" "grep -q 'mootx01-ee-AKit-<feature>' $R/team/roles/AKit.md && grep -q '## Housekeeping' $R/team/roles/AKit.md"
check "orchestrator role lists every checkout below" "grep -q 'mootx01-ee-integration-exchange' $R/team/roles/orc.md && grep -q 'Shared with Designer-Test' $R/team/roles/orc.md"
check "a whole-repo lane gets the agent links beside a tracked .claude file" "[ -L $R/workcrews/tooling/mootx01-ee-exchange-tooling/.claude/agent-memory ] && [ -f $R/workcrews/tooling/mootx01-ee-exchange-tooling/.claude/PROJECT.md ]"
check "a lane can own several paths" "grep -q 'These paths: .README., .bench.' $R/team/roles/tooling.md && [ -d $R/workcrews/tooling/mootx01-ee-exchange-tooling ]"
check "no unrendered placeholders" "! grep -l '{{' $R/team/roles/*.md >/dev/null"
check "no detach anywhere in the roles" "! grep -qi 'detach' $R/team/roles/*.md"
check "Kong's spec authority names the designer" "grep -q 'from Bob, Designer-Test, Orc-Moot' $R/team/roles/Kong.md"
check "READY deciders named" "grep -q 'Orc-Moot, Nagatha, Kong all post READY' $R/team/roles/Kong.md"
check "PATH puts Homebrew first in sessions" "grep -q 'export PATH=\"/opt/homebrew/bin' $R/team/launch/AKit.sh"
check "assistants get the say command and [codeteam] delivery, no watcher" "grep -q 'say .*moot.toml Kong Kong <TYPE> <TO>' $R/team/roles/Kong.md && grep -q 'say .*moot.toml Backporter Backporter <TYPE> <TO>' $R/team/roles/Backporter.md && grep -q 'begin with .\[codeteam\]., delivered when your turn ends' $R/team/roles/Kong.md && grep -q 'begin with .\[codeteam\]., delivered when your turn ends' $R/team/roles/Backporter.md && grep -q 'Run no watcher' $R/team/roles/Kong.md && grep -q 'Run no watcher' $R/team/roles/Backporter.md"
check "Backporter ships develop" "grep -q 'You push .develop. to GitHub' $R/team/roles/Backporter.md"
check "roles re-renders a removed role file" "rm $R/team/roles/Kong.md && $CT roles moot.toml >/dev/null && [ -f $R/team/roles/Kong.md ]"
# --- claude relink (S-11): a render re-runs provision_claude for every session dir, quietly. The team's claude home gets its
#     skills after the session dirs were provisioned without them; a second render changes nothing and says nothing about links.
RLT="$R/integration/mootx01-ee-develop-integration $R/exchange/mootx01-ee-integration-exchange"
RLL="$R/workcrews/AKit/mootx01-ee-exchange-AKit/kits/AKit $R/workcrews/BKit/mootx01-ee-exchange-BKit/kits/BKit $R/workcrews/tooling/mootx01-ee-exchange-tooling $R/workcrews/bench/mootx01-ee-exchange-bench/bench"
rl_none() { for d in "$@"; do { [ ! -e "$d/.claude/skills" ] && [ ! -L "$d/.claude/skills" ]; } || return 1; done; }
rl_linked() { for d in "$@"; do [ "$(readlink "$d/.claude/skills")" = "$R/team/claude/skills" ] || return 1; done; }
rl_snap() { for d in "$D" $RLT $RLL; do stat -f '%i %N %Y' "$d"/.claude/* "$d"/.claude/.gitignore 2>/dev/null; done | sort; }
check "relink precondition: no .claude/skills in the tier checkouts or the lane cwds yet" "rl_none $RLT $RLL"
mkdir -p $R/team/claude/skills
$CT roles moot.toml > $T/relink1.out 2>&1
check "relink: the integration and exchange checkouts get .claude/skills after one render" "rl_linked $RLT"
check "relink: every lane's cwd (AKit, BKit, tooling, bench) gets .claude/skills after one render" "rl_linked $RLL"
check "relink: a render that links says so (claude links:)" "grep -q 'claude links:' $T/relink1.out"
check "relink: the base checkout's own .claude gets no skills and no .gitignore" "[ ! -e $D/.claude/skills ] && [ ! -L $D/.claude/skills ] && [ ! -e $D/.claude/.gitignore ]"
RL_A=$(rl_snap)
$CT roles moot.toml > $T/relink2.out 2>&1
RL_B=$(rl_snap)
check "relink: a second render changes no session's .claude entries" "[ -n \"\$RL_A\" ] && [ \"\$RL_A\" = \"\$RL_B\" ]"
check "relink: a render with nothing to link prints nothing about links, kept or warnings" "! grep -qi 'claude\|link\|kept\|warn' $T/relink2.out"
# own-home assistants: Broken's .claude is a dangling link (a warning, and the render goes on); Homer has an empty folder,
# Porter a real .claude of its own, Ghost no folder at all; Homer2 has a claude home linked by hand, as design/Designer-Codeteam
# is (agents a link to the team's claude agents, no .gitignore). Broken comes first, so Homer's links show the render went on.
mkdir -p $T/homer $T/porter/.claude/agents
mkdir -p $T/broken && ln -s $T/nowhere $T/broken/.claude
mkdir -p $R/team/claude/agents $T/homer2/.claude && ln -s $R/team/claude/agents $T/homer2/.claude/agents
{ cat moot.toml; cat <<EOT
[[assistants]]
name = "Broken"
home = "$T/broken"
[[assistants]]
name = "Homer"
home = "$T/homer"
[[assistants]]
name = "Porter"
home = "$T/porter"
[[assistants]]
name = "Ghost"
home = "$T/ghost"
[[assistants]]
name = "Homer2"
home = "$T/homer2"
EOT
} > relink.toml
step "relink: roles renders with five own-home assistants (exit 0)" "$CT roles relink.toml > $T/relink3.out 2>&1"
check "relink: Homer, an own-home assistant, gets .claude/skills and agent-memory in its ledger" "[ \"\$(readlink $T/homer/.claude/skills)\" = '$R/team/claude/skills' ] && [ \"\$(readlink $T/homer/.claude/agent-memory)\" = '$R/design/Homer/ledger/memory' ]"
check "relink: Porter's own .claude (a real agents folder, no .gitignore) is left alone" "[ -d $T/porter/.claude/agents ] && [ ! -L $T/porter/.claude/agents ] && [ ! -e $T/porter/.claude/skills ] && [ ! -L $T/porter/.claude/skills ] && [ ! -e $T/porter/.claude/.gitignore ]"
check "relink: Ghost's home does not exist, so it is skipped and not created" "[ ! -e $T/ghost ] && [ ! -L $T/ghost ] && [ ! -e $R/design/Ghost ]"
check "relink: Homer2, a hand-linked home, gets .claude/skills" "[ \"\$(readlink $T/homer2/.claude/skills)\" = '$R/team/claude/skills' ]"
check "relink: Homer2's .claude gets a .gitignore of *" "[ \"\$(cat $T/homer2/.claude/.gitignore)\" = '*' ]"
check "relink: Homer2's agents stays the link to the team's claude agents" "[ \"\$(readlink $T/homer2/.claude/agents)\" = '$R/team/claude/agents' ]"
check "relink: a home whose .claude cannot be linked is named in a warning (Broken)" "grep -i 'warn' $T/relink3.out | grep -qi 'broken'"
check "relink: roles writes no own-home assistant into team.json" "! grep -q 'Homer\|Porter\|Ghost\|Broken' $R/team/team.json"
rm -rf $R/design/Homer $R/design/Porter $R/design/Ghost $R/design/Homer2 $R/design/Broken $R/team/roles/Homer.md $R/team/roles/Porter.md $R/team/roles/Ghost.md $R/team/roles/Homer2.md $R/team/roles/Broken.md $T/homer $T/porter $T/homer2 $T/broken
$CT roles moot.toml >/dev/null

# --- model coordinator role, with and without branch flow v5
{ cat moot.toml; cat <<EOT
[[assistants]]
name = "Coord-Judge"
role = "model-coordinator"
tier = "design"
job = "Judge model: distinguish calibrated verdicts"
EOT
} > mc.toml
step "model-coordinator: roles renders the manifest" "$CT roles mc.toml >/dev/null"
check "model-coordinator: plain render has no unreplaced placeholders" "[ -f $R/team/roles/Coord-Judge.md ] && ! grep -qF '{{' $R/team/roles/Coord-Judge.md"
check "model-coordinator: the ledger is the Medium-term records folder" "grep -qF 'Your ledger is the folder labeled \"Medium-term records\" in \"Your folders\"' $R/team/roles/Coord-Judge.md && grep -qF '| Medium-term records: ' $R/team/roles/Coord-Judge.md"
check "model-coordinator: keeps status.md and plan.md in its ledger" "grep -qF 'Keep \`status.md\` (what is decided, what is running, what is next, what waits on Bob) and \`plan.md\` in that folder.' $R/team/roles/Coord-Judge.md"
check "model-coordinator: on start reads its job and ledger, creates what is missing, ends its turn" "grep -qxF 'Read your job and your ledger (\`status.md\`, \`plan.md\`); create either one that is missing, then end your turn.' $R/team/roles/Coord-Judge.md"
check "model-coordinator: carries the manifest job" "grep -qF 'Judge model: distinguish calibrated verdicts' $R/team/roles/Coord-Judge.md"
check "model-coordinator: never edits code, cuts work orders or starts host jobs" "grep -qF 'You never edit code, cut work orders or start host jobs.' $R/team/roles/Coord-Judge.md"
check "model-coordinator: never messages Bob; questions go through the designer" "grep -qF 'Questions for Bob go through Designer-Test. You never message Bob.' $R/team/roles/Coord-Judge.md"
check "model-coordinator: settles what the documents answer before asking" "grep -qF 'Settle what the documents answer first' $R/team/roles/Coord-Judge.md"
check "model-coordinator: requests to the orchestrator are complete" "grep -qF 'Requests to Orc-Moot are complete: what, inputs, done when' $R/team/roles/Coord-Judge.md"
check "model-coordinator: the designer sets the order when two models want one host" "grep -qF 'When two models want the same host, Designer-Test sets the order.' $R/team/roles/Coord-Judge.md"
rm -f $R/team/roles/Coord-Judge.md
step "model-coordinator: v5 render succeeds" "python3 -c \"import importlib.machinery as m, importlib.util as u; l=m.SourceFileLoader('ct','$CT'); s=u.spec_from_loader('ct',l); ct=u.module_from_spec(s); l.exec_module(ct); t=ct.Team('$T/mc.toml'); t.m['land']={'enabled': True, 'v55': True}; ct.render_roles(t, ct.load_team(t))\" >/dev/null"
check "model-coordinator: v5 render has no unreplaced placeholders" "[ -f $R/team/roles/Coord-Judge.md ] && ! grep -qF '{{' $R/team/roles/Coord-Judge.md"
check "model-coordinator: v5 render uses the model-coordinator template" "grep -qxF '# codeteam model coordinator: Coord-Judge' $R/team/roles/Coord-Judge.md"
rm -rf $R/design/Coord-Judge $R/team/roles/Coord-Judge.md $T/mc.toml
$CT roles moot.toml >/dev/null
check "branch-audit lists branches outside the rule and does not delete them" "n=\$(git -C repos/mootx01-ee.git for-each-ref refs/heads | wc -l); $CT branch-audit moot.toml >/dev/null 2>&1; rc=\$?; [ \$rc -le 1 ] && [ \"\$n\" = \"\$(git -C repos/mootx01-ee.git for-each-ref refs/heads | wc -l)\" ]"

# --- landed branches go, here and on GitHub; unlanded work and other kinds stay (Bob's rule, 2026-10-23)
B=repos/mootx01-ee.git
L0=$(git -C $B rev-parse lane/AKit); TR=$(git -C $B rev-parse 'lane/AKit^{tree}')
git -C $B branch worktree-agent-t1 $L0                                              # landed: tip in lane/AKit
git -C $B branch worktree-agent-t2 $(G -C $B commit-tree $TR -p $L0 -m 'lead work, not landed')
git -C $B branch worktree-agent-t3 $(G -C $B commit-tree $TR -p $L0 -m 'lead work, squashed')
git -C $B branch hand/made $L0                                                      # not a codeteam kind
# a unit squashed into its lane (same file contents, different commit) and one that was not
echo f9 > $T/ct-f9; F9=$(git -C $B hash-object -w $T/ct-f9)
T9=$( { printf '100644 blob %s\tf9\n' $F9; git -C $B ls-tree 'lane/AKit^{tree}'; } | git -C $B mktree)
git -C $B branch unit/AKit/f9 $(G -C $B commit-tree $T9 -p $L0 -m 'unit f9 work')
echo f8 > $T/ct-f8; F8=$(git -C $B hash-object -w $T/ct-f8)
T8=$( { printf '100644 blob %s\tf8\n' $F8; git -C $B ls-tree 'lane/AKit^{tree}'; } | git -C $B mktree)
git -C $B branch unit/AKit/f8 $(G -C $B commit-tree $T8 -p $L0 -m 'unit f8 work, never squashed')
git -C $B update-ref refs/heads/lane/AKit $(G -C $B commit-tree $T9 -p $L0 -m "$(printf 'squash of t3 and f9\n\nWorktree: agent-t3')")
git -C $B push -q origin worktree-agent-t1 worktree-agent-t2 hand/made 2>/dev/null
# a team on v2 has its branch sweep in its loop's hourly backup, where git reaches GitHub; cron's does not (D452)
H=$(python3 -c "import importlib.machinery as m, importlib.util as u; l=m.SourceFileLoader('ct','$CT'); s=u.spec_from_loader('ct',l); ct=u.module_from_spec(s); l.exec_module(ct); print(ct.Team('moot.toml').home)")
mkdir -p "$H/v2" && touch "$H/v2/up"
check "a v2 team's cron sweep leaves its branches to the loop's backup" "out=\$($CT sweep moot.toml --dry-run 2>&1) && ! echo \"\$out\" | grep -q 'would delete landed branch'"
rm -f "$H/v2/up"; rmdir "$H/v2" 2>/dev/null
check "a v1 team's cron sweep still sweeps its branches" "$CT sweep moot.toml --dry-run 2>&1 | grep -q 'would delete landed branch worktree-agent-t1'"
check "sweep-branches --dry-run deletes nothing" "$CT sweep-branches moot.toml --dry-run | grep -q '3 landed branches would be deleted' && git -C $B rev-parse -q --verify worktree-agent-t1 >/dev/null"
$CT sweep-branches moot.toml >/dev/null 2>&1
git -C $B update-ref refs/heads/lane/AKit $L0
check "a landed request branch goes here and on GitHub" "! git -C $B rev-parse -q --verify worktree-agent-t1 >/dev/null && ! git -C repos/github/mootx01-ee.git rev-parse -q --verify worktree-agent-t1 >/dev/null"
check "a squash-landed request branch goes (Worktree: trailer)" "! git -C $B rev-parse -q --verify worktree-agent-t3 >/dev/null"
check "unlanded work stays, here and on GitHub" "git -C $B rev-parse -q --verify worktree-agent-t2 >/dev/null && git -C repos/github/mootx01-ee.git rev-parse -q --verify worktree-agent-t2 >/dev/null"
check "a unit squashed into its lane goes (same contents)" "! git -C $B rev-parse -q --verify unit/AKit/f9 >/dev/null"
check "a unit never squashed stays" "git -C $B rev-parse -q --verify unit/AKit/f8 >/dev/null"
check "a branch codeteam did not make stays" "git -C $B rev-parse -q --verify hand/made >/dev/null && git -C repos/github/mootx01-ee.git rev-parse -q --verify hand/made >/dev/null"
git -C $B branch -D -q worktree-agent-t2 hand/made unit/AKit/f8; git -C $B push -q origin --delete worktree-agent-t2 hand/made 2>/dev/null

# --- accept and remove-worktree: the lane's accept and cleanup as pre-approved codeteam commands (2026-10-24)
AW=$R/workcrews/AKit/mootx01-ee-exchange-AKit
git -C $AW worktree add -q -b worktree-agent-acc1 $AW/.claude/worktrees/agent-acc1 HEAD 2>/dev/null
echo lead > $AW/.claude/worktrees/agent-acc1/acc1.txt; git -C $AW/.claude/worktrees/agent-acc1 add acc1.txt; G -C $AW/.claude/worktrees/agent-acc1 commit -q -m 'lead work'
check "remove-worktree refuses work not on the lane" "! $CT remove-worktree moot.toml AKit worktree-agent-acc1 >/dev/null 2>&1 && git -C $B rev-parse -q --verify worktree-agent-acc1 >/dev/null"
step "accept squashes and commits with Request and Worktree trailers" "$CT accept moot.toml AKit worktree-agent-acc1 -f acc-one -m 'acc one' | grep -q 'accepted worktree-agent-acc1' && git -C $AW log -1 --format=%B | grep -q '^Request: acc-one' && git -C $AW log -1 --format=%B | grep -q '^Worktree: agent-acc1' && [ -f $AW/acc1.txt ]"
check "accept twice: nothing to accept" "! $CT accept moot.toml AKit worktree-agent-acc1 -f acc-one -m again >/dev/null 2>&1"
step "remove-worktree removes a landed worktree and its branch" "$CT remove-worktree moot.toml AKit worktree-agent-acc1 >/dev/null && [ ! -d $AW/.claude/worktrees/agent-acc1 ] && ! git -C $B rev-parse -q --verify worktree-agent-acc1 >/dev/null"
check "remove-worktree touches only worktree-* branches" "! $CT remove-worktree moot.toml AKit lane/AKit >/dev/null 2>&1"
git -C $AW reset -q --hard $L0 2>/dev/null; git -C $B update-ref refs/heads/lane/AKit $L0

# --- a session whose last turn ended on an API error is found (and a later prompt clears it)
cat > $T/apierr.jsonl <<'EOJ'
{"type":"user","message":{"content":"go"},"timestamp":"2026-10-24T13:20:00Z"}
{"type":"assistant","isApiErrorMessage":true,"error":"rate_limit","timestamp":"2026-10-24T13:24:12Z","message":{"model":"<synthetic>"}}
{"type":"system","subtype":"turn_duration","timestamp":"2026-10-24T13:24:13Z"}
EOJ
APIF="import importlib.machinery as m, importlib.util as u; l=m.SourceFileLoader('ct','$CT'); s=u.spec_from_loader('ct',l); ct=u.module_from_spec(s); l.exec_module(ct)"
check "an API-error stall is found" "python3 -c \"$APIF; r=ct.api_error_stall('$T/apierr.jsonl'); assert r and r[0]=='rate_limit'\""
echo '{"type":"user","message":{"content":"resume"},"timestamp":"2026-10-24T13:40:00Z"}' >> $T/apierr.jsonl
check "a later prompt clears the stall" "python3 -c \"$APIF; assert ct.api_error_stall('$T/apierr.jsonl') is None\""
# R-7: git's PATH gets /opt/homebrew/bin ahead of /usr/local/bin, and neither directory is added twice. This Mac
# has no /usr/local/bin, so gitpath() stubs Path to say every directory exists and sets PATH to its argument. Each exact
# result also has each directory once, and Homebrew ahead of /usr/local/bin unless the caller put /usr/local/bin first.
gitpath() { python3 -c "$APIF; import os, sys; ct.Path=lambda d: type('P',(),{'is_dir':lambda s:True})(); os.environ['PATH']=sys.argv[1]; print(ct._git_env()['PATH'])" "$1"; }
check "git's PATH, neither directory on it: Homebrew, then /usr/local/bin, go first as one block (R-7)" "[ \"\$(gitpath /usr/bin:/bin)\" = '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin' ]"
check "git's PATH, Homebrew already on it: /usr/local/bin goes right after it and Homebrew stays where it is" "[ \"\$(gitpath /usr/bin:/opt/homebrew/bin:/bin)\" = '/usr/bin:/opt/homebrew/bin:/usr/local/bin:/bin' ]"
check "git's PATH, /usr/local/bin already on it: Homebrew goes ahead of it and /usr/local/bin does not move" "[ \"\$(gitpath /usr/local/bin:/usr/bin)\" = '/opt/homebrew/bin:/usr/local/bin:/usr/bin' ]"
check "git's PATH, both on it in Homebrew-first order: unchanged" "[ \"\$(gitpath /opt/homebrew/bin:/usr/local/bin:/usr/bin)\" = '/opt/homebrew/bin:/usr/local/bin:/usr/bin' ]"
check "git's PATH, both on it in /usr/local/bin-first order: unchanged, a directory already on PATH never moves" "[ \"\$(gitpath /usr/local/bin:/opt/homebrew/bin:/usr/bin)\" = '/usr/local/bin:/opt/homebrew/bin:/usr/bin' ]"
check "git's PATH on the real disk: Homebrew first, and /usr/local/bin after it if it exists" "python3 -c \"$APIF; import os; os.environ['PATH']='/usr/bin:/bin'; want='/opt/homebrew/bin:/usr/local/bin:' if os.path.isdir('/usr/local/bin') else '/opt/homebrew/bin:'; assert ct._git_env()['PATH'].startswith(want)\""

# --- lane cap: at the cap, the done lane quiet longest makes room; first come, first served
cp $R/team/registry.json reg.save 2>/dev/null || echo '{}' > reg.save
sleep 600 & SP=$!
OLD=$(( $(date +%s) - 7200 ))
msg() { mkdir -p $R/workcrews/$1/ledger/inbox; echo "{\"to\": \"$1\", \"from\": \"t\", \"text\": \"go\"}" > $R/workcrews/$1/ledger/inbox/m-$1.json; touch -t $2 $R/workcrews/$1/ledger/inbox/m-$1.json; }
python3 -c "import json,sys; json.dump({'AKit': {'state': 'awake', 'pid': $SP, 'launched_at': $OLD}, 'BKit': {'state': 'asleep'}, 'tooling': {'state': 'asleep'}}, open('$R/team/registry.json','w'))"
msg BKit 202601010000; msg tooling 202501010000
echo 1 > $R/team/max-awake-lanes
CAP=$($CT wake moot.toml --plan)
check "lane cap: a done lane is swapped out for the one waiting longest" "echo \"\$CAP\" | head -1 | grep -q 'swap: sleep AKit .*wake tooling'"
msg AKit 202601010000
CAP2=$($CT wake moot.toml --plan)
check "lane cap: a lane with unread mail is never swapped out" "echo \"\$CAP2\" | grep -q 'wait tooling: cap 1 full' && ! echo \"\$CAP2\" | grep -q swap"
rm -f $R/team/max-awake-lanes $R/workcrews/*/ledger/inbox/m-*.json
kill $SP 2>/dev/null; wait $SP 2>/dev/null
cp reg.save $R/team/registry.json

# --- patrol: a past-queued row whose worktree is "-" takes its age from its work order's mtime.
#     An order under a day old: active (never dead, never parked). An order a day or more old, or no order: parked.
PLW=$R/workcrews/AKit/mootx01-ee-exchange-AKit
PLD=$R/workcrews/AKit/ledger
cat > $PLW/.ledger.md <<'EOL'
fresh-req · lead · -
old-req · lead · -
noorder-req · lead · -
EOL
mkdir -p $PLD/orders
echo '# fresh-req' > $PLD/orders/fresh-req.md
echo '# old-req' > $PLD/orders/old-req.md
touch -t $(date -v-2d +%Y%m%d%H%M) $PLD/orders/old-req.md
check "patrol: a past-queued row with no worktree and a fresh order is active, not parked" "python3 -c \"$APIF; import time; t=ct.Team('$T/moot.toml'); team=ct.load_team(t); rows,active,dead,parked,queued=ct.lane_work(t,'AKit',team['lanes']['AKit'],time.time()); assert active==['fresh-req'] and dead==[] and parked==2, 'active=%r dead=%r parked=%r queued=%r rows=%r' % (active,dead,parked,queued,rows)\""
PO=$($CT patrol moot.toml --dry-run)
check "patrol: only rows whose order is a day old, or missing, are flagged parked" "echo \"\$PO\" | grep -qF 'AKit: 2 ledger row(s) past queued'"
check "patrol: on a team that does not land, the parked flag names the await form (D482)" "echo \"\$PO\" | grep -qF 'await its feature and stage it \"waiting <feature>\"'"
rm -f $PLW/.ledger.md $PLD/orders/fresh-req.md $PLD/orders/old-req.md
rmdir $PLD/orders

# --- patrol: a non-queued row with an awaited feature as a stage token is not active, dead or parked.
#     Its lead worktree is untouched 2 h (dead on its own); an await on another feature, or none, leaves it dead.
echo 'wait-req · waiting f9 · agent-wtest' > $PLW/.ledger.md
mkdir -p $R/workcrews/AKit/requests/agent-wtest
touch -t $(date -v-2H +%Y%m%d%H%M) $R/workcrews/AKit/requests/agent-wtest/.git
AWF=$PLD/awaits.txt
[ -e $AWF ] && cp $AWF $T/awaits.save
LW="python3 -c \"$APIF; import time; t=ct.Team('$T/moot.toml'); team=ct.load_team(t); rows,active,dead,parked,queued=ct.lane_work(t,'AKit',team['lanes']['AKit'],time.time())"
echo f9 > $AWF
check "patrol: a row waiting on an awaited feature is not active, dead or parked" "$LW; assert active==[] and dead==[] and parked==0 and queued==[], 'active=%r dead=%r parked=%r queued=%r rows=%r' % (active,dead,parked,queued,rows)\""
PW=$($CT patrol moot.toml --dry-run)
check "patrol: a row waiting on an awaited feature is never a DEAD LEAD" "! echo \"\$PW\" | grep -qF 'DEAD LEAD on wait-req'"
echo f8 > $AWF
check "patrol: an await on another feature leaves the row dead" "$LW; assert dead==['wait-req'], 'active=%r dead=%r parked=%r queued=%r' % (active,dead,parked,queued)\""
: > $AWF
check "patrol: an await cleared by push-up leaves the row dead" "$LW; assert dead==['wait-req'], 'active=%r dead=%r parked=%r queued=%r' % (active,dead,parked,queued)\""
rm -f $PLW/.ledger.md $R/workcrews/AKit/requests/agent-wtest/.git $AWF
rmdir $R/workcrews/AKit/requests/agent-wtest
[ -e $T/awaits.save ] && mv $T/awaits.save $AWF

# --- patrol reads the v5 zone-folder ledger and the v1 worktree ledger; feature lookup reads the v5 ledger.
cat > $R/workcrews/AKit/.ledger.md <<'EOL'
v5-req · lead · agent-v5x
EOL
echo 'v1-req · lead · -' > $PLW/.ledger.md
check "patrol ledger: v5 lane_work reads the zone folder" "python3 -c \"$APIF; import time; t=ct.Team('$T/moot.toml'); t.m['land']={'enabled': True}; team=ct.load_team(t); rows,*_=ct.lane_work(t,'AKit',team['lanes']['AKit'],time.time()); assert ['v5-req','lead','agent-v5x'] in rows, rows\""
check "patrol ledger: v5 feature lookup reads the zone folder" "python3 -c \"$APIF; t=ct.Team('$T/moot.toml'); t.m['land']={'enabled': True}; team=ct.load_team(t); rows=ct._ledger_rows_for(t,team,'v5-req'); assert ('AKit',['agent-v5x']) in rows, rows\""
check "patrol ledger: helper selects v5 zone and v1 worktree" "python3 -c \"$APIF; t=ct.Team('$T/moot.toml'); rec=ct.load_team(t)['lanes']['AKit']; t.m['land']={'enabled': True}; assert ct.lane_ledger_dir(t,'AKit',rec)==t.lane_dir('AKit'); t.m['land']={'enabled': False}; assert ct.lane_ledger_dir(t,'AKit',rec)==ct.lane_wt(t,'AKit',rec)\""
check "patrol ledger: v1 lane_work reads only the worktree" "python3 -c \"$APIF; import time; t=ct.Team('$T/moot.toml'); t.m['land']={'enabled': False}; team=ct.load_team(t); rows,*_=ct.lane_work(t,'AKit',team['lanes']['AKit'],time.time()); assert rows==[['v1-req','lead','-']], rows\""
check "patrol ledger: v5 lane with a ref uses its worktree" "python3 -c \"$APIF; t=ct.Team('$T/moot.toml'); t.m['land']={'enabled': True}; team=ct.load_team(t); rec=dict(team['lanes']['AKit']); rec['ref']='x'; assert ct.lane_ledger_dir(t,'AKit',rec)==ct.lane_wt(t,'AKit',rec)\""
printf 'v5-closed · agent-v5c · done\njunk\n' > $R/workcrews/AKit/.ledger-closed
printf 'v1-junk\n' > $PLW/.ledger-closed
check "patrol ledger: v5 feature lookup reads closed rows in the zone folder" "python3 -c \"$APIF; t=ct.Team('$T/moot.toml'); t.m['land']={'enabled': True}; team=ct.load_team(t); rows=ct._ledger_rows_for(t,team,'v5-closed'); assert ('AKit',['agent-v5c']) in rows, rows\""
check "patrol ledger: v5 closed sweep rewrites the zone ledger and leaves the v1 ledger untouched" "python3 -c \"$APIF; t=ct.Team('$T/moot.toml'); t.m['land']={'enabled': True}; team=ct.load_team(t); ct.sweep_closed_requests(t,team,False,'AKit',[(t.exchange,t.exchange),(t.integration,t.integration),(t.base,t.base)]); assert (t.lane_dir('AKit')/'.ledger-closed').read_text()=='v5-closed · agent-v5c · done\\n'; assert (ct.lane_wt(t,'AKit',team['lanes']['AKit'])/'.ledger-closed').read_text()=='v1-junk\\n'\""
echo 'v5-sweep · lead · agent-v5s' >> $R/workcrews/AKit/.ledger.md
git -C $PLW worktree add -q -b worktree-agent-v5s $PLW/.claude/worktrees/agent-v5s HEAD
check "patrol ledger: v5 sweep reports a zone-ledger worktree to its lane" "python3 -c \"$APIF; import contextlib,io,types; t=ct.Team('$T/moot.toml'); t.m['land']={'enabled': True}; out=io.StringIO(); exec('with contextlib.redirect_stdout(out):\\n ct.cmd_sweep(t,types.SimpleNamespace(dry_run=True))'); assert 'AKit: would report agent-v5s' in out.getvalue(), out.getvalue()\""
git -C $PLW worktree remove -f $PLW/.claude/worktrees/agent-v5s
git -C $PLW branch -D worktree-agent-v5s
rm -f $R/workcrews/AKit/.ledger.md $PLW/.ledger.md $R/workcrews/AKit/.ledger-closed $PLW/.ledger-closed

# --- the fake zone side. Push-ups (CTF) run a copy of bin/codeteam in $FZ, so their TOOL_DIR is $FZ: lane_walls and
#     zone-tool there are fakes this suite writes, and these cases test cli's own code. Zone's real lane_walls and zone-tool
#     behind push-up are covered by tests/integration/test_push_up_zone_interfaces.py. The copy carries bin/land_v55/session/
#     (loaded at import), share/claude-hooks ($FZW: zone-guard.py and its modules, for the walls table) and every
#     share/*.py but the real lane_walls.py and its lane_walls_*.py helpers, so each share/ module the guard imports is
#     there. The real lane_walls is left out so that `import lane_walls` finds only the fake below, in $FZ/share ($FZS),
#     where push-up's walls_refusals and zone-guard.py (whose zone_guard/config.py appends share/ to sys.path after
#     the hooks folder) both find it. $FZ is set at the top.
FZS=$FZ/share
FZW=$FZS/claude-hooks
CTF=$FZ/bin/codeteam
rm -rf "$FZ"; mkdir -p "$FZ/bin/land_v55" "$FZW" "$FZ/tests/runtime/tests"
cp -p "$CT" "$CTF"
cp -pR "$(dirname "$CT")/land_v55/session" "$FZ/bin/land_v55/session"
for f in "$(dirname "$CT")/../share/claude-hooks/"*; do
  [ "${f##*/}" != lane_walls.py ] && [ "${f##*/}" != __pycache__ ] && cp -pR "$f" "$FZW/"
done
for f in "$(dirname "$CT")/../share/"*.py; do
  [ "${f##*/}" != lane_walls.py ] && [[ "${f##*/}" != lane_walls_*.py ]] && cp -p "$f" "$FZS/"
done
# The fake lane_walls: the names and signatures bin/codeteam and zone-guard.py call, and the Walls attributes they
# read (owns, the owns load_walls got; orchestrator_owns). Every verdict comes from
# walls-table.json beside it, a row per fact-set (lane, zone, owns, manifest; "*" matches any). Each load_walls appends
# the facts it got to walls-calls.log. A fact-set, or a path of one, the table lacks goes to walls-miss.log and gets the
# refusing answer (others alone has none: it gives []); no row answers a path it does not list. zone-guard.py fails
# open on its own errors, except a ValueError or RecursionError a check raises on its input (a path or command line it
# cannot read), which refuses the call (share/claude-hooks/zone-guard.py:124-125, zone_guard/decide.py:20-21,
# zone_guard/check_command.py:129-139); pretool also refuses stdin JSON nested past json's recursion limit, at the stdin
# read (zone_guard/main.py:35-47); so the suite asserts walls-miss.log is empty. The log is found by __file__: the
# guard's callers clear CODETEAM_*.
cat > "$FZS/lane_walls.py" <<'EOS'
import json
from pathlib import Path

ORCHESTRATOR = "orchestrator"
OWNED_DOC_DIRS = ("docs/reference", "docs/_public/reference", "docs/internal/reference")
HERE = Path(__file__).resolve().parent
MISS = "fake-miss"   # the owner a miss is refused by


def _log(name, rec):
    with open(HERE / name, "a") as f:
        f.write(json.dumps(rec) + "\n")


class Walls:
    """One table row's answers. On a fact-set miss (row None) every answer is the refusing one, but others() is []."""
    def __init__(self, facts, row):
        self.facts, self.row = facts, row
        self.owns = tuple(facts["owns"])
        self.orchestrator_owns = tuple(row["orchestrator_owns"]) if row else (MISS,)

    def _ask(self, query, rel, refusing):
        answers = (self.row or {}).get(query, {})
        if rel in answers:
            return answers[rel]
        _log("walls-miss.log", {"facts": self.facts, "query": query, "path": rel})
        return refusing

    def walled(self):
        return self.row["walled"] if self.row else True

    def others(self):
        return [tuple(x) for x in self.row["others"]] if self.row else []

    def in_area(self, rel):
        return self._ask("area", rel, False)

    def owns_doc(self, rel):
        return self._ask("docs", rel, False)

    def orchestrator_owned(self, rel):
        return self._ask("orc", rel, True)


def refused_by(rel, walls):
    return walls._ask("refused", rel, MISS)


def _fits(row, facts):
    return all(row[k] in ("*", facts[k]) for k in ("lane", "zone", "owns", "manifest"))


def load_walls(*, lane, zone, owns, team_json, codeteam_home, manifest=None):
    facts = {"lane": lane, "zone": zone, "owns": list(owns), "team_json": str(team_json),
             "codeteam_home": str(codeteam_home), "manifest": None if manifest is None else str(manifest)}
    _log("walls-calls.log", facts)
    row = next((r for r in json.loads((HERE / "walls-table.json").read_text()) if _fits(r, facts)), None)
    if row is None:
        _log("walls-miss.log", {"facts": facts, "query": "load_walls", "path": None})
    return Walls(facts, row)
EOS
: > "$FZS/walls-calls.log"
# The table. Push-up's fact-sets: AKit, BKit and tooling under moot.toml, tooling under orc.toml (orchestrator_owns
# teams), AKit under gate.toml and rec.toml, and the lab's training. zone-guard.sh's: its fixture's AKit (with and without
# owns, and at zone .) and bench, under the manifest the guard derives from its default CODETEAM_HOME.
ZGM="$HOME/devlop/codeteam/teams/x.toml"
cat > "$FZS/walls-table.json" <<EOT
[
 {"lane": "AKit", "zone": "kits/AKit", "owns": [], "manifest": "$T/moot.toml", "walled": false, "orchestrator_owns": [],
  "others": [["BKit", "kits/BKit"], ["tooling", "README"], ["tooling", "bench"], ["bench", "bench"]],
  "refused": {"kits/AKit/a": null, "kits/AKit/p1": null, "kits/AKit/p2": null, "kits/AKit/ga": null, "kits/AKit/b2": null,
              "docs/reference/AKIT_SPEC.md": null, "kits/AKit/Sources/x.swift": null,
              "kits/BKit/z": "BKit", "kits/akit/x": "AKit", "kits/BKit/ga": "BKit", "kits/BKit/b": "BKit", "kits/BKit/q": "BKit",
              "notes/x": "orchestrator", "kits/BKit/z6": "BKit", "kits/BKit/Sources/x.swift": "BKit"}},
 {"lane": "BKit", "zone": "kits/BKit", "owns": [], "manifest": "$T/moot.toml", "walled": false, "orchestrator_owns": [],
  "others": [["AKit", "kits/AKit"], ["tooling", "README"], ["tooling", "bench"], ["bench", "bench"]],
  "refused": {"kits/BKit/b": null, "kits/BKit/q": null}},
 {"lane": "tooling", "zone": ".", "owns": ["README", "bench"], "manifest": "$T/moot.toml", "walled": true, "orchestrator_owns": [],
  "others": [["AKit", "kits/AKit"], ["BKit", "kits/BKit"], ["bench", "bench"]],
  "refused": {"README": null, "teams/x.toml": null, "Bench/x": "bench", "kits/AKit/a": "AKit"}},
 {"lane": "tooling", "zone": ".", "owns": ["README", "bench"], "manifest": "$T/orc.toml", "walled": true, "orchestrator_owns": ["teams"],
  "others": [["AKit", "kits/AKit"], ["BKit", "kits/BKit"], ["bench", "bench"]],
  "refused": {"README": null, "teams/x.toml": "orchestrator", "kits/AKit/a": "AKit"}},
 {"lane": "AKit", "zone": "kits/AKit", "owns": [], "manifest": "$T/gate.toml", "walled": false, "orchestrator_owns": [],
  "others": [], "refused": {"kits/AKit/gate-path": null}},
 {"lane": "AKit", "zone": "kits/AKit", "owns": [], "manifest": "$T/rec.toml", "walled": false, "orchestrator_owns": [],
  "others": [], "refused": {"kits/AKit/a": null, "kits/AKit/AGENTS.md": null, "kits/AKit/CLAUDE.md": null}},
 {"lane": "training", "zone": ".", "owns": [], "manifest": "$T/lab.toml", "walled": false, "orchestrator_owns": [],
  "others": [], "refused": {"t": null}},
 {"lane": "AKit", "zone": "packages/kits/AKit", "owns": [], "manifest": "$ZGM", "walled": false, "orchestrator_owns": [],
  "others": [["BKit", "packages/kits/BKit"]],
  "refused": {"packages/kits/AKit": null, "packages/kits/AKit/Sources/x.swift": null, "docs/reference/AKIT_SPEC.md": null,
              "packages/kits/BKit/rust": "BKit", "packages/kits/BKit/Sources/x.swift": "BKit", "packages/kits/BKit/notes.md": "BKit",
              "docs/reference/BKIT_SPEC.md": "BKit", "status.md": "orchestrator"},
  "area": {"packages/kits/AKit": true, "packages/kits/AKit/rust": true}},
 {"lane": "AKit", "zone": "packages/kits/AKit", "owns": ["docs/AKIT_*.md", "tools/a.sh"], "manifest": "$ZGM", "walled": false,
  "orchestrator_owns": [], "others": [["BKit", "packages/kits/BKit"]],
  "refused": {"docs/AKIT_GUIDE.md": null, "tools/a.sh": null, "tools/b.sh": "orchestrator"}},
 {"lane": "AKit", "zone": ".", "owns": [], "manifest": "$ZGM", "walled": true, "orchestrator_owns": [],
  "others": [["BKit", "packages/kits/BKit"]]},
 {"lane": "bench", "zone": ".", "owns": [], "manifest": "$ZGM", "walled": true, "orchestrator_owns": [],
  "others": [["AKit", "packages/kits/AKit"], ["BKit", "packages/kits/BKit"]],
  "refused": {"packages/kits/AKit/Sources/x.swift": "AKit", "README": null, "packages/kits/BKit/notes.md": "BKit"}}
]
EOT
# The fake zone-tool: `covered` only. It judges the tree of HEAD (push-up has required a clean worktree), logs one line
# per call to zone-tool-calls, and answers from zone-tool-records (a line "<tree> PASS|FAIL <key>"; the last for a tree
# wins) with the real zone-tool's words for a FAIL and for no record, on stdout, which require_record relays; a PASS prints
# only `covered: <key>`.
cat > "$FZ/bin/zone-tool" <<'EOS'
#!/bin/bash
D=$(cd "$(dirname "$0")" && pwd)
[ "$1" = covered ] || { echo "fake zone-tool: only covered is faked, not: $*" >&2; exit 2; }
tree=$(git rev-parse 'HEAD^{tree}')
echo "cwd=$(pwd -P) tree=$tree DATA_DIR=${DATA_DIR-unset}" >> "$D/zone-tool-calls"
rec=$(grep "^$tree " "$D/zone-tool-records" 2>/dev/null | tail -1)
case "${rec#* }" in
  "PASS "*) echo "covered: ${rec#* PASS }"; exit 0 ;;
  "FAIL "*) echo "not covered: on this exact code, ${rec#* FAIL } (FAIL)"; exit 1 ;;
esac
echo "not covered: no test record matches this exact code"
exit 1
EOS
chmod +x "$FZ/bin/zone-tool"
# facts_since N: the facts lane_walls was given after line N of its calls log, one JSON line per load_walls.
facts_since() { tail -n +$(($1 + 1)) "$FZS/walls-calls.log"; }
facts_mark() { wc -l < "$FZS/walls-calls.log" | tr -d ' '; }

echo "== features"
UA=$($CT unit moot.toml AKit f1 2>/dev/null)
check "unit makes a feature worktree off the lane" "[ \"$UA\" = '$R/workcrews/AKit/mootx01-ee-AKit-f1' ] && [ \"\$(git -C $UA branch --show-current)\" = unit/AKit/f1 ]"
UB=$($CT unit moot.toml BKit f2 2>/dev/null)
( cd $UA && echo a2 >> kits/AKit/a && G commit -qam "A work" )
( cd $UB && echo b2 >> kits/BKit/b && G commit -qam "B work" )
step "squash worker -> lane names the feature" "$CT squash moot.toml AKit f1 -m 'AKit f1' >/dev/null && git -C repos/mootx01-ee.git log -1 --format=%B lane/AKit | grep -q 'Feature: f1'"
check "push-up needs a feature" "! $CTF push-up moot.toml AKit -m x >/dev/null 2>&1"
FN=$(facts_mark)
step "push-up lane -> exchange" "$CTF push-up moot.toml AKit -f f1 -m 'AKit f1' >/dev/null && git -C repos/mootx01-ee.git log -1 --format=%B exchange | grep -q 'Feature: f1'"
check "push-up hands lane_walls the lane's facts: its zone and owns from team.json, team.json, the tool folder and the absolute manifest" "[ \"\$(facts_since $FN)\" = '{\"lane\": \"AKit\", \"zone\": \"kits/AKit\", \"owns\": [], \"team_json\": \"$R/team/team.json\", \"codeteam_home\": \"$FZ\", \"manifest\": \"$T/moot.toml\"}' ]"
check "Kong's checkout moved with the push" "[ \"\$(git -C $R/exchange/mootx01-ee-integration-exchange rev-parse HEAD)\" = \"\$(git -C repos/mootx01-ee.git rev-parse exchange)\" ]"
check "Kong asked to review" "grep -q 'REQUEST Kong' $R/exchange/Kong/ledger/channel.log"
check "lane and exchange backed up" "[ \"\$(git -C repos/github/mootx01-ee.git rev-parse exchange)\" = \"\$(git -C repos/mootx01-ee.git rev-parse exchange)\" ] && git -C repos/github/mootx01-ee.git rev-parse -q --verify lane/AKit >/dev/null"
step "squash onto BKit" "$CT squash moot.toml BKit f2 -m 'BKit f2' >/dev/null"
step "stale push-up refused" "! $CTF push-up moot.toml BKit -f f2 -m x >/dev/null 2>&1"
step "waiting lane pulls down then pushes" "$CT pull-down moot.toml BKit >/dev/null && $CT pull-down moot.toml BKit -f f2 >/dev/null && $CTF push-up moot.toml BKit -f f2 -m 'BKit f2' >/dev/null"
check "integrate refused without READY" "! $CT integrate moot.toml -m 'f1 f2' f1 f2 >/dev/null 2>&1"
check "READY only from the deciders" "! $CT ready moot.toml Perkins integrate f1 f2 >/dev/null 2>&1"
for w in orc Nagatha; do $CT ready moot.toml $w integrate f1 f2 >/dev/null; done
check "integrate refused with two of three READY" "! $CT integrate moot.toml -m 'f1 f2' f1 f2 >/dev/null 2>&1"
$CT ready moot.toml Kong integrate f2 f1 >/dev/null
step "integrate squashes the set onto integration" "$CT integrate moot.toml -m 'Set one' f1 f2 >/dev/null && [ \"\$(git -C repos/mootx01-ee.git rev-list --count develop..integration)\" = 1 ] && git -C repos/mootx01-ee.git log -1 --format=%B integration | grep -q 'Features: f1, f2'"
check "exchange still descends from integration" "A integration exchange"
check "integration backed up" "[ \"\$(git -C repos/github/mootx01-ee.git rev-parse integration)\" = \"\$(git -C repos/mootx01-ee.git rev-parse integration)\" ]"
# push-up already retired the landed unit worktree (accepted on exchange); retire itself still needs approval.
check "retire refused before approval" "! $CT retire moot.toml AKit f1 >/dev/null 2>&1"
step "approve marks the feature approved" "$CT approve moot.toml f1 >/dev/null && python3 -c \"import json,sys;sys.exit(0 if json.load(open('$R/team/team.json'))['features']['f1'].get('approved') else 1)\""
check "retire removes the feature worktree and branch" "$CT retire moot.toml AKit f1 >/dev/null && [ ! -d $UA ] && [ -z \"\$(git -C repos/mootx01-ee.git branch --list unit/AKit/f1)\" ]"
check "promote refused without READY" "! $CT promote moot.toml -m 'Ship' >/dev/null 2>&1"
for w in orc Nagatha Kong; do $CT ready moot.toml $w promote f1 f2 >/dev/null; done
step "promote squashes integration onto develop in its checkout" "$CT promote moot.toml -m 'Ship' >/dev/null && [ \"\$(git -C $D log -1 --format=%s)\" = Ship ] && [ -z \"\$(git -C $D status --porcelain --untracked-files=no)\" ]"
check "the line is intact after promote" "A develop integration && A integration exchange"
check "promote leaves develop for the Backporter to push" "[ \"\$(git -C repos/github/mootx01-ee.git rev-parse develop)\" = '$GH0' ]"
check "promote tells the external assistant directly" "grep -q 'PUSHED Backporter | develop moved to' $R/team/Backporter.log"
check "promotion announced in general.log to the guard" "grep -q '| Nagatha | PUSHED Kong | develop' $R/team/general.log"
U3=$($CT unit moot.toml AKit f3 2>/dev/null)
$CT pull-down moot.toml AKit >/dev/null; $CT pull-down moot.toml AKit -f f3 >/dev/null
( cd $U3 && echo a3 >> kits/AKit/a && G commit -qam "A3" )
$CT await moot.toml BKit f3 >/dev/null
$CT squash moot.toml AKit f3 -m f3 >/dev/null; $CTF push-up moot.toml AKit -f f3 -m f3 >/dev/null
check "push-up tells a lane that awaits the feature" "grep -q 'NOTE Coord-BKit | feature f3 is on exchange' $R/workcrews/BKit/ledger/channel.log && [ -z \"\$(cat $R/workcrews/BKit/ledger/awaits.txt)\" ]"
for w in orc Nagatha Kong; do $CT ready moot.toml $w integrate f3 >/dev/null; done
I0=$(git -C repos/mootx01-ee.git rev-parse integration)
$CT integrate moot.toml -m f3 f3 >/dev/null
step "discard undoes the last integrate" "$CT discard moot.toml >/dev/null && [ \"\$(git -C repos/mootx01-ee.git rev-parse integration)\" = \"$I0\" ]"
# R-2: codeteam's own posts name the sessions that act on them, never all.
GL=$R/team/general.log
check "R-2: a lane's PUSHED goes to the orchestrator" "grep -q '| Coord-AKit | PUSHED Orc-Moot | AKit pushed feature f1' $GL"
check "R-2: READY goes to the other deciders" "grep -q '| Orc-Moot | READY Nagatha,Kong | integrate f1,f2' $GL && grep -q '| Nagatha | READY Orc-Moot,Kong | integrate f1,f2' $GL && grep -q '| Kong | READY Orc-Moot,Nagatha | integrate f1,f2' $GL"
check "R-2: integration PUSHED goes to the guard" "grep -q '| Nagatha | PUSHED Kong | integration' $GL"
check "R-2: the discard NOTE goes to the guard" "grep -q '| Nagatha | NOTE Kong | integration discarded' $GL"
check "R-2: nothing codeteam posts names all" "! grep -q '| [A-Z]* all |' $GL"
check "R-2: the designer is not told of moves up" "! grep -rlE 'pushed feature|READY|discarded|develop [0-9a-f]{10} features' $R/design/Designer-Test/ledger/inbox >/dev/null 2>&1"
check "R-2: sole decider, no guard and a managed backporter" "[ \"\$(python3 $(dirname "$CT")/../tests/runtime/r2_recipients.py)\" = ok ]"
X=$R/exchange/mootx01-ee-integration-exchange
( cd $X && echo d4 >> kits/AKit/a && G commit -qam "docs: direct edit (feature f4)" )
step "register records commits that name their feature" "$CT register moot.toml | grep -q 'registered .* f4' && python3 -c \"import json,sys;f=json.load(open('$R/team/team.json'))['features']['f4'];sys.exit(len(f['exchange'])!=1)\""
check "register is idempotent" "$CT register moot.toml | grep -q 'nothing to register'"
check "register refuses a commit not on exchange" "! $CT register moot.toml -f f5 \$(git -C repos/mootx01-ee.git rev-parse develop) >/dev/null 2>&1"
check "team.json writers wait for the team lock" "python3 -c \"import fcntl,time;f=open('$R/team/team.lock','a');fcntl.flock(f,fcntl.LOCK_EX);time.sleep(2)\" & sleep 0.5; s=\$(date +%s); $CT register moot.toml >/dev/null; [ \$((\$(date +%s)-s)) -ge 1 ]"
step "snapshot on its own branch inside the lane folder" "[ \"\$($CT snapshot moot.toml bench develop --name run1 2>/dev/null)\" = '$R/workcrews/bench/mootx01-ee-develop-run1' ] && [ \"\$(git -C $R/workcrews/bench/mootx01-ee-develop-run1 branch --show-current)\" = snap/bench/run1 ]"
check "drop" "$CT drop moot.toml bench run1 >/dev/null && [ ! -d $R/workcrews/bench/mootx01-ee-develop-run1 ] && [ -z \"\$(git -C repos/mootx01-ee.git branch --list snap/bench/run1)\" ]"
check "env expands {root}" "grep -q \"DATA_DIR='$R/data'\" $R/team/launch/AKit.sh"
check "repin moves the pin branch to the new tip" "$CT repin moot.toml prodpin >/dev/null && [ \"\$(git -C $R/prodpin/mootx01-ee-develop-pin rev-parse HEAD)\" = \"\$(git -C repos/mootx01-ee.git rev-parse develop)\" ] && [ \"\$(git -C $R/prodpin/mootx01-ee-develop-pin branch --show-current)\" = pin/moot ]"
check "repin to another ref swaps folder and link" "$CT repin moot.toml prodpin --ref exchange >/dev/null && [ -d $R/prodpin/mootx01-ee-exchange-pin ] && [ ! -d $R/prodpin/mootx01-ee-develop-pin ] && [ \"\$(readlink $R/prodpin/current)\" = '$R/prodpin/mootx01-ee-exchange-pin' ]"
check "still no detached checkouts" "! git -C repos/mootx01-ee.git worktree list --porcelain | grep -q '^detached'"

echo "== watch"
# Earlier steps left messages (approvals, review requests); read them first.
for x in AKit Kong orc Backporter; do $CT watch moot.toml $x --now >/dev/null; done
# Wake tests: in validation the sender runs in the background and sleeps first, so the message lands after the watch
# has started and the watch must wait and wake when it arrives (a timing wait); in the default group the message is
# sent first and the watch finds it on its first look. arrive SECONDS SAY-ARGS... sends it either way; woke ARRIVAL
# FIRST-LOOK names the check.
arrive() { local s=$1; shift; if [ -n "$VAL" ]; then ( sleep "$s"; $CT say "$@" >/dev/null ) & else $CT say "$@" >/dev/null; fi; }
woke() { if [ -n "$VAL" ]; then echo "$1"; else echo "$2"; fi; }
arrive 4 moot.toml AKit Orc-Moot REQUEST AKit "please do the thing"
W=$($CT watch moot.toml AKit --timeout 30)
check "$(woke "watch wakes on a message addressed to the lane" "watch finds a message addressed to the lane on its first look")" "echo \"$W\" | grep -q 'please do the thing'"
check "a read message is filed under inbox/read" "ls $R/workcrews/AKit/ledger/inbox/read/*.json >/dev/null 2>&1 && [ -z \"\$(ls $R/workcrews/AKit/ledger/inbox/*.json 2>/dev/null)\" ]"
$CT say moot.toml AKit AKit NOTE Orc-Moot "my own line" >/dev/null
W2=$($CT watch moot.toml AKit --timeout 1)
check "the sender gets no copy of its own message" "echo \"$W2\" | grep -q 'nothing for you'"
check "the orchestrator gets the lane's message" "grep -l 'my own line' $R/design/Orc-Moot/ledger/inbox/*.json >/dev/null"
$CT say moot.toml general Orc-Moot NOTE all "news for everyone" >/dev/null
W3=$($CT watch moot.toml AKit --timeout 1)
check "a General message for all does not reach a lane" "echo \"$W3\" | grep -q 'nothing for you' && ! grep -rl 'news for everyone' $R/workcrews/AKit/ledger/inbox >/dev/null"
arrive 3 moot.toml general Orc-Moot REQUEST Coord-AKit "your turn"
W4=$($CT watch moot.toml AKit --timeout 20)
check "$(woke "a General message addressed to the lane wakes it" "a General message addressed to the lane is found on the watch's first look")" "echo \"$W4\" | grep -q 'your turn'"
# --also counts General lines from the watch's own start, so this message is sent while it waits: a timing wait,
# so validation only.
if [ -n "$VAL" ]; then
  ( sleep 3; $CT say moot.toml general Coord-BKit PUSHED all "BKit pushed feature f9 to exchange" >/dev/null ) &
  W5=$($CT watch moot.toml AKit --also 'feature f9' --timeout 20)
  check "--also wakes a waiting lane on the feature it waits for" "echo \"$W5\" | grep -q 'feature f9'"
fi
WK2=$($CT watch moot.toml Kong --timeout 1)
check "General chatter waits in Kong's inbox without waking it" "echo \"$WK2\" | grep -q 'nothing for you' && grep -l 'lane chatter\|news for everyone' $R/exchange/Kong/ledger/inbox/*.json >/dev/null"
arrive 3 moot.toml Kong Orc-Moot REQUEST Kong "look"
WK=$($CT watch moot.toml Kong --timeout 20)
check "$(woke "Kong wakes for its request and leaves it for --now" "Kong's watch finds its request on its first look and leaves it for --now")" "echo \"$WK\" | grep -q look && echo \"$WK\" | grep -q 'left unread'"
WKN=$($CT watch moot.toml Kong --now)
check "--now files Kong's request and never prints the broadcasts" "! echo \"$WKN\" | grep -q 'news for everyone' && grep -l '\"look\"' $R/exchange/Kong/ledger/inbox/read/*.json >/dev/null"
$CT watch moot.toml orc --now >/dev/null
$CT say moot.toml AKit AKit STATUS all "lane chatter" >/dev/null
WO=$($CT watch moot.toml orc --timeout 1)
check "lane chatter waits for the orchestrator without waking it" "echo \"$WO\" | grep -q 'nothing for you'"
WN=$($CT watch moot.toml orc --now)
check "--now files chatter not addressed to the session without printing it" "echo \"$WN\" | grep -q 'nothing for you' && ! echo \"$WN\" | grep -q 'lane chatter'"
$CT say moot.toml link:lab Orc-Moot NOTE Orc-Lab "across teams" >/dev/null 2>&1 || true
( cd $R/workcrews/AKit/mootx01-ee-exchange-AKit && $CT pull-down $T/moot.toml AKit >/dev/null 2>&1; echo guide > kits/AKit/AGENTS.md && G add -A && G commit -qm "guide" )
step "link-guides adds CLAUDE.md as the lane" "$CT link-guides moot.toml >/dev/null && [ -L $R/workcrews/AKit/mootx01-ee-exchange-AKit/kits/AKit/CLAUDE.md ] && [ \"\$(git -C $R/workcrews/AKit/mootx01-ee-exchange-AKit log -1 --format=%an)\" = Coord-AKit ]"
arrive 3 moot.toml general Orc-Moot PUSHED Backporter "develop abc123 promoted"
WB=$($CT watch moot.toml Backporter --timeout 20)
check "$(woke "external assistant wakes on a General message addressed to it; its inbox stays out of its home" "external assistant's watch finds a General message addressed to it on its first look; its inbox stays out of its home")" "echo \"$WB\" | grep -q 'promoted' && ls $R/team/inboxes/Backporter/read/*.json >/dev/null 2>&1 && [ ! -e $T/bp/ledger ]"
echo "== sleep"
SID=$(python3 -c "import json;print(json.load(open('$R/team/sessions.json'))['AKit']['id'])")
# The stand-in session runs where a launch would start it: sleep checks the pid's cwd.
cd $R/workcrews/AKit/mootx01-ee-exchange-AKit/kits/AKit; bash -c "exec -a 'claude --session-id $SID' sleep 120" & cd "$T"; sleep 1
# sleep stops only the pid the registry holds (no pattern kill); procreg records it as a launch does.
$CT procreg moot.toml AKit --parent $$ >/dev/null 2>&1
$CT watch moot.toml AKit --now >/dev/null
$CT say moot.toml AKit Orc-Moot REQUEST Coord-AKit "one more thing" >/dev/null
check "sleep refused while a message waits for the session" "! $CT sleep moot.toml AKit >/dev/null 2>&1 && pgrep -f $SID >/dev/null"
$CT watch moot.toml AKit --now >/dev/null
$CT sleep moot.toml AKit >/dev/null
check "sleep runs the clean command" "[ -f $R/workcrews/AKit/mootx01-ee-exchange-AKit/CLEANED ]"
check "sleep stops the session" "! pgrep -f $SID >/dev/null"
check "external assistant cannot be slept" "$CT sleep moot.toml Backporter 2>&1 | grep -q external"

git clone -q repos/mootx01-ee.git renamed-folder 2>/dev/null
check "repo name comes from origin, not the folder" "[ \"\$(python3 $(dirname "$CT")/../tests/runtime/name_of.py renamed-folder)\" = mootx01-ee ]"
echo "== lab"
git init -q --bare -b main repos/github/kgf-model-lab.git
git clone -q repos/github/kgf-model-lab.git labseed 2>/dev/null
( cd labseed && git checkout -q -b main && echo t > t && G add -A && G commit -qm i && git push -q origin main )
LR="$T/devlop/lab-team"
git clone -q repos/github/kgf-model-lab.git "$LR/design/kgf-model-lab-main"
mkdir -p data/p1; echo d > data/p1/x.jsonl
cat > lab.toml <<EOT
product = "lab"
mode = "lab"
repo = "$LR/design/kgf-model-lab-main"
base = "main"
worktree_root = "$LR"
links = ["moot", "Backporter"]
[[lanes]]
name = "training"
path = "."
[[lanes]]
name = "data"
path = "."
workdir = "$T/data/p1"
EOT
step "lab init" "$CTI init lab.toml --all-lanes >/dev/null"
if [ "$CODETEAM_TEST_GROUP" != validation ]; then
  check "lab init records its Time Machine calls" "grep -Fxq -- 'addexclusion $LR/workcrews/training/scratchpad' '$T/tmutil-calls' && [ \"\$(wc -l < '$T/tmutil-calls' | tr -d ' ')\" = 12 ]"
fi
check "lab top level" "[ \"\$(ls_ $LR)\" = 'design restart-orchestrator.command team workcrews ' ]"
check "lab orchestrator records beside the clone" "[ -d $LR/design/Orc-Lab/ledger ]"
check "lab worktree name" "[ -d $LR/workcrews/training/kgf-model-lab-main-training ]"
UL=$($CT unit lab.toml training t1 2>/dev/null)
( cd $UL && echo x >> t && G commit -qam w )
FN=$(facts_mark)
step "lab push-up lands on main" "$CT squash lab.toml training t1 -m 'lab t1' >/dev/null && $CTF push-up lab.toml training -f t1 -m 'lab push' >/dev/null && [ \"\$(git -C $LR/design/kgf-model-lab-main log -1 --format=%s main)\" = 'lab push' ]"
check "the lab push-up hands lane_walls the training lane's facts (zone ., the lab's team.json and manifest)" "[ \"\$(facts_since $FN)\" = '{\"lane\": \"training\", \"zone\": \".\", \"owns\": [], \"team_json\": \"$LR/team/team.json\", \"codeteam_home\": \"$FZ\", \"manifest\": \"$T/lab.toml\"}' ]"
check "lab main left for its shipper" "[ \"\$(git -C repos/github/kgf-model-lab.git log -1 --format=%s main)\" = i ]"
check "Backporter has a channel to the lab" "[ -f $T/devlop/team-links/Backporter--lab.log ] && grep -q 'Backporter--lab.log' $R/team/roles/Backporter.md"
$CT say moot.toml link:lab Backporter NOTE Orc-Lab "from backporter" >/dev/null
$CT say lab.toml link:Backporter Orc-Lab ANSWER Backporter "from lab" >/dev/null
check "a link message lands in the other side's inbox" "grep -l 'from backporter' $T/devlop/lab-team/design/Orc-Lab/ledger/inbox/*.json >/dev/null && grep -l 'from lab' $R/team/inboxes/Backporter/*.json >/dev/null"
mkdir -p $R/workcrews/AKit/ledger/inbox/read; echo '{}' > $R/workcrews/AKit/ledger/inbox/read/old.json; touch -t 202601010000 $R/workcrews/AKit/ledger/inbox/read/old.json
check "rotate tars read messages older than a day" "$CT rotate moot.toml >/dev/null && [ ! -e $R/workcrews/AKit/ledger/inbox/read/old.json ] && tar tzf $R/workcrews/AKit/ledger/inbox/archive/read-*.tgz | grep -q old.json"
check "both sides post to the same Backporter channel" "grep -q 'from backporter' $T/devlop/team-links/Backporter--lab.log && grep -q 'from lab' $T/devlop/team-links/Backporter--lab.log"
check "data lane starts in its data folder" "$CT launch lab.toml data --dry-run >/dev/null && grep -q \"^cd '$T/data/p1'\" $LR/team/launch/data.sh"
check "lab orchestrator starts in the clone" "$CT launch lab.toml orc --dry-run >/dev/null && grep -q \"^cd '$LR/design/kgf-model-lab-main'\" $LR/team/launch/orc.sh"

# tmux groups start real tmux servers and sessions: validation only.
if [ -n "$VAL" ]; then
echo "== tmux groups"
cat > $T/windows.toml <<EOT
[[window]]
name = "T-Lead"
profile = "Homebrew"
members = ["moot:orc", "moot:Kong"]
[[window]]
name = "T-Work"
profile = "Novel"
members = ["moot:lanes"]
EOT
printf '#!/bin/bash\nsleep 120\n' > $T/fakeclaude; chmod +x $T/fakeclaude
export CODETEAM_WINDOWS=$T/windows.toml CODETEAM_TMUX_SOCKET=codeteam-test-$$ CODETEAM_NO_TERMINAL=1 CODETEAM_CLAUDE_BIN=$T/fakeclaude
TM() { tmux -L codeteam-test-$$ "$@"; }
$CT launch moot.toml orc Kong BKit --dry-run > tmux.out
check "listed sessions go to their tmux group" "grep -q 'Orc-Moot: would launch.*in tmux T-Lead (Homebrew)' tmux.out && grep -q 'Coord-BKit: would launch.*in tmux T-Work (Novel)' tmux.out"
$CT launch moot.toml orc Kong BKit >/dev/null; sleep 2
check "leadership tabs share one tmux session" "[ \"\$(TM list-windows -t =T-Lead -F '#W' | sort | tr '\n' ' ')\" = 'Kong Orc-Moot ' ]"
check "lane tab in the workers session" "[ \"\$(TM list-windows -t =T-Work -F '#W' | tr '\n' ' ')\" = 'Coord-BKit ' ]"
KSID=$(python3 -c "import json;print(json.load(open('$R/team/sessions.json'))['Kong']['id'])")
check "the session runs inside its tab" "pgrep -f $KSID >/dev/null"
check "mouse selection copies to the clipboard" "TM list-keys -T copy-mode | grep -q 'MouseDragEnd1Pane.*pbcopy'"
$CT say moot.toml Kong Orc-Moot REQUEST Kong "nudge me" >/dev/null
# nudge is retired (typed lines landed in the user's own typing); sessions run no watcher (decision 101); messages arrive as [codeteam] prompts when a turn ends.
check "nudge types nothing into a session's tab" "[ -z \"\$($CT nudge moot.toml)\" ] && sleep 1 && ! TM capture-pane -p -t =T-Lead:Kong | grep -q 'Messages waiting'"
check "roles tell sessions to end their turn" "grep -q 'end your turn' $R/team/roles/AKit.md && grep -q 'end your turn' $R/team/roles/Kong.md && ! grep -q 'Start your watch' $R/team/roles/orc.md"
check "a running session is not launched twice" "$CT launch moot.toml Kong | grep -q 'already running'"
TM kill-server 2>/dev/null; export CODETEAM_WINDOWS=$T/no-windows.toml; unset CODETEAM_TMUX_SOCKET CODETEAM_NO_TERMINAL CODETEAM_CLAUDE_BIN
fi

echo "== push needs a test record (TF1)"
{ echo 'push_needs_record = true'; cat moot.toml; } > rec.toml
# push-up asks $FZ's fake zone-tool; the test writes its records (ZTR) and reads its calls (ZTC).
ZTR=$FZ/bin/zone-tool-records; ZTC=$FZ/bin/zone-tool-calls
$CT pull-down moot.toml AKit >/dev/null 2>&1
LW=$(git -C repos/mootx01-ee.git worktree list --porcelain | awk '/^worktree /{w=$2} /^branch refs\/heads\/lane\/AKit$/{print w}')
U9=$($CT unit moot.toml AKit f9 2>/dev/null)
( cd $U9 && echo a9 >> kits/AKit/a && G commit -qam "A f9" )
$CT squash moot.toml AKit f9 -m f9 >/dev/null
TR9=$(git -C $LW rev-parse 'HEAD^{tree}')
step "push-up refused with no record for the tree" "! $CTF push-up rec.toml AKit -f f9 -m f9 >/dev/null 2>&1 && $CTF push-up rec.toml AKit -f f9 -m f9 2>&1 | grep -q 'no test record matches this exact code'"
ZTL="cwd=$LW tree=$TR9 DATA_DIR=$R/data"
check "zone-tool covered ran in the lane worktree with the team's [env] expanded (DATA_DIR={root}/data)" "[ -s $ZTC ] && ! grep -vqxF -- '$ZTL' $ZTC"
echo "$TR9 FAIL one kits/AKit" >> $ZTR
step "push-up refused when a record on this tree failed" "$CTF push-up rec.toml AKit -f f9 -m f9 2>&1 | grep -q 'one kits/AKit (FAIL)'"
echo "$TR9 PASS one kits/AKit" >> $ZTR
FN=$(facts_mark)
step "push-up goes through on a PASS for exactly this tree" "$CTF push-up rec.toml AKit -f f9 -m f9 >/dev/null 2>&1 && git -C repos/mootx01-ee.git log -1 --format=%B exchange | grep -q 'Feature: f9'"
check "the TF1 push-up hands lane_walls the lane's facts with rec.toml as the manifest" "[ \"\$(facts_since $FN)\" = '{\"lane\": \"AKit\", \"zone\": \"kits/AKit\", \"owns\": [], \"team_json\": \"$R/team/team.json\", \"codeteam_home\": \"$FZ\", \"manifest\": \"$T/rec.toml\"}' ]"
U10=$($CT unit moot.toml AKit f10 2>/dev/null)
( cd $U10 && echo a10 >> kits/AKit/a && G commit -qam "A f10" )
$CT squash moot.toml AKit f10 -m f10 >/dev/null
step "the PASS for the old tree does not cover the new one" "! $CTF push-up rec.toml AKit -f f10 -m f10 >/dev/null 2>&1"
ZTN=$(wc -l < $ZTC | tr -d ' ')
step "--untested pushes and says why in the commit" "$CTF push-up rec.toml AKit -f f10 -m f10 --untested 'docs only' >/dev/null 2>&1 && git -C repos/mootx01-ee.git log -1 --format=%B exchange | grep -q '^Untested: docs only'"
check "--untested does not call zone-tool" "[ \"\$(wc -l < $ZTC | tr -d ' ')\" = '$ZTN' ]"
# sleep's CLEANED is not the lane's to push: R-291 below commits with add -A, and the walls table lists no CLEANED,
# so push-up would refuse it (R-3).
rm -f $LW/CLEANED

echo "== integrate --picks (R-291)"
TJ=$R/team/team.json
fx() { python3 -c "import json,sys;r=json.load(open('$TJ'))['features']['$1'];print($2)"; }
for l in AKit BKit; do $CT pull-down moot.toml $l >/dev/null 2>&1; done
U=$($CT unit moot.toml AKit f11 2>/dev/null); ( cd $U && echo p1 > kits/AKit/p1 && G add -A && G commit -qm "A f11 one" )
$CT squash moot.toml AKit f11 -m f11a >/dev/null; $CTF push-up moot.toml AKit -f f11 -m f11a >/dev/null
( cd $LW && echo p2 > kits/AKit/p2 && G add -A && G commit -qm "A f11 two" )
$CTF push-up moot.toml AKit -f f11 -m f11b >/dev/null
$CT pull-down moot.toml BKit >/dev/null 2>&1
U=$($CT unit moot.toml BKit f12 2>/dev/null); ( cd $U && echo q > kits/BKit/q && G add -A && G commit -qm "B f12" )
$CT squash moot.toml BKit f12 -m f12 >/dev/null; $CTF push-up moot.toml BKit -f f12 -m f12 >/dev/null
F11A=$(fx f11 "r['exchange'][0]"); F11B=$(fx f11 "r['exchange'][1]"); F12=$(fx f12 "r['exchange'][0]")
check "f11 has two exchange commits" "[ \"$(fx f11 "len(r['exchange'])")\" = 2 ]"
for w in orc Nagatha Kong; do $CT ready moot.toml $w integrate f11 f12 >/dev/null; done
printf '%s  # f11 one\n\n%s\n' "${F11A:0:10}" "$F12" > picks.txt
echo "$F11A" > stray.txt; echo "$GH0" >> stray.txt
check "a pick outside the named features is refused" "$CT integrate moot.toml -m x --picks stray.txt f11 f12 2>&1 | grep -q 'not commits of f11, f12'"
check "a named feature with no picks is refused" "printf '%s\n' $F12 > only12.txt && $CT integrate moot.toml -m x --picks only12.txt f11 f12 2>&1 | grep -q 'no picks for f11'"
I1=$(git -C repos/mootx01-ee.git rev-parse integration)
step "integrate --picks takes only the picks" "$CT integrate moot.toml -m 'Set P' --picks picks.txt f11 f12 >/dev/null && git -C repos/mootx01-ee.git show integration:kits/AKit/p1 >/dev/null 2>&1 && git -C repos/mootx01-ee.git show integration:kits/BKit/q >/dev/null 2>&1 && ! git -C repos/mootx01-ee.git show integration:kits/AKit/p2 >/dev/null 2>&1"
check "the commit names what it held back" "git -C repos/mootx01-ee.git log -1 --format=%B integration | grep -q '^Partly integrated: f11' && git -C repos/mootx01-ee.git log -1 --format=%B integration | grep -q 'A f11 two\|f11b'"
check "a fully taken feature moves to integration" "[ \"$(fx f12 "r['state']")\" = integration ]"
check "a partly taken feature stays on exchange with its taken commit recorded" "[ \"\$(fx f11 \"r['state']\")\" = lanes ] && [ \"\$(fx f11 \"r['integrated']\")\" = \"['$F11A']\" ]"
step "discard restores a partial integrate" "$CT discard moot.toml >/dev/null && [ \"\$(git -C repos/mootx01-ee.git rev-parse integration)\" = \"$I1\" ] && [ \"\$(fx f11 \"r.get('integrated')\")\" = None ] && [ \"\$(fx f12 \"r['state']\")\" = lanes ]"
for w in orc Nagatha Kong; do $CT ready moot.toml $w integrate f11 f12 >/dev/null; done
$CT integrate moot.toml -m 'Set P' --picks picks.txt f11 f12 >/dev/null
for w in orc Nagatha Kong; do $CT ready moot.toml $w integrate f11 >/dev/null; done
step "the next set takes only the held commit" "$CT integrate moot.toml -m 'Set Q' f11 >/dev/null && git -C repos/mootx01-ee.git show integration:kits/AKit/p2 >/dev/null 2>&1 && [ \"\$(git -C repos/mootx01-ee.git log -1 --format=%B integration | sed -n '/^Squashes:/,\$p' | grep -c .)\" = 2 ] && [ \"\$(fx f11 \"r['state']\")\" = integration ] && [ \"\$(fx f11 \"r.get('integrated')\")\" = None ]"
check "discard after completing keeps the earlier set's commit taken" "$CT discard moot.toml >/dev/null && [ \"\$(fx f11 \"r['state']\")\" = lanes ] && [ \"\$(fx f11 \"r['integrated']\")\" = \"['$F11A']\" ]"
rm -f picks.txt stray.txt only12.txt

echo "== push-up walls (R-3)"
# wall_refused WORKTREE LANE FEATURE PRE-SHA LINE...: push-up must exit non-zero, print `push-up refused`, `Nothing was
# pushed` and each LINE as `  LINE` (a LINE starting with - must NOT be listed), move neither exchange nor the lane (the
# test's commit stays on the lane), and post nothing. The test's commit is then undone with reset --keep (never --hard).
# WALLX adds push-up arguments (--untested); WALLM is the manifest push-up is given (moot.toml unless a check sets it, S-8).
WALLX=""
WALLM=moot.toml
wall_refused() {
  local wt=$1 lane=$2 f=$3 pre=$4 c x0 l good=1
  shift 4
  c=$(git -C "$wt" rev-parse HEAD); x0=$(git -C repos/mootx01-ee.git rev-parse exchange)
  $CTF push-up "$WALLM" "$lane" -f "$f" -m "$f" $WALLX >"$T/wall.out" 2>&1 && good=0
  grep -q 'push-up refused' "$T/wall.out" && grep -q 'Nothing was pushed' "$T/wall.out" || good=0
  [ "$(git -C repos/mootx01-ee.git rev-parse exchange)" = "$x0" ] && [ "$(git -C "$wt" rev-parse HEAD)" = "$c" ] || good=0
  grep -q "pushed feature $f to" "$R/team/general.log" && good=0
  for l in "$@"; do
    case $l in
      -*) grep -q "^  ${l#-}:" "$T/wall.out" && good=0 ;;
      *) grep -qFx -- "  $l" "$T/wall.out" || good=0 ;;
    esac
  done
  git -C "$wt" reset -q --keep "$pre"
  [ $good = 1 ]
}
# push-up asks lane_walls (the fake, so the verdicts are the table's) about every path git lists for the lane's work,
# both names of a rename and a deletion too: it pushes when every path is allowed, and otherwise refuses whole, listing
# each refused path with the owner lane_walls names.
$CT pull-down moot.toml AKit >/dev/null 2>&1
( cd $LW && echo ga > kits/AKit/ga && G add kits/AKit/ga && G commit -qm 'A adds ga' )
step "push-up goes up for an in-zone change (new file under kits/AKit)" "$CTF push-up moot.toml AKit -f wa -m 'A ga' >/dev/null 2>&1 && git -C repos/mootx01-ee.git show exchange:kits/AKit/ga >/dev/null 2>&1"
$CT pull-down moot.toml AKit >/dev/null 2>&1
( cd $LW && mkdir -p docs/reference && echo spec > docs/reference/AKIT_SPEC.md && G add docs/reference/AKIT_SPEC.md && G commit -qm 'A reference doc' )
step "push-up goes up for the zone's own reference doc (docs/reference/AKIT_SPEC.md)" "$CTF push-up moot.toml AKit -f wb -m 'A spec' >/dev/null 2>&1 && git -C repos/mootx01-ee.git show exchange:docs/reference/AKIT_SPEC.md >/dev/null 2>&1"
# 1. an out-of-zone file
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
( cd $LW && echo z > kits/BKit/z && G add kits/BKit/z && G commit -qm 'A adds BKit/z' )
step "push-up refuses an out-of-zone file (kits/BKit/z names BKit)" "wall_refused $LW AKit wr1 $P 'kits/BKit/z: BKit'"
# 2. a mixed-case path: recorded exactly through the index; APFS folds case on disk, so the file lands as kits/AKit/x
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
BLOB=$(echo x | git -C $LW hash-object -w --stdin)
git -C $LW update-index --add --cacheinfo 100644,$BLOB,kits/akit/x
echo x > $LW/kits/akit/x
G -C $LW commit -qm 'A adds kits/akit/x'
check "the commit records the path exactly (kits/akit/x)" "git -C $LW ls-tree -r --name-only HEAD | grep -qFx kits/akit/x"
step "push-up refuses a mixed-case path (kits/akit/x names AKit, its own zone)" "wall_refused $LW AKit wr2 $P 'kits/akit/x: AKit'"
# 3. a rename out of the zone: the new name is BKit's, the old name is AKit's and not listed
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
( cd $LW && G mv kits/AKit/ga kits/BKit/ga && G commit -qm 'A moves ga out of its zone' )
step "push-up refuses a rename out of the zone (kits/BKit/ga names BKit; the old name is not listed)" "wall_refused $LW AKit wr3 $P 'kits/BKit/ga: BKit' '-kits/AKit/ga'"
# 3b. a rename into the zone: the old name is BKit's and is counted
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
( cd $LW && G mv kits/BKit/b kits/AKit/b2 && G commit -qm 'A moves BKit/b into its zone' )
step "push-up refuses a rename into the zone (the old name kits/BKit/b names BKit; the new name is not listed)" "wall_refused $LW AKit wr3b $P 'kits/BKit/b: BKit' '-kits/AKit/b2'"
# 4. a deletion out of the zone
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
( cd $LW && G rm -q kits/BKit/q && G commit -qm 'A deletes BKit/q' )
step "push-up refuses a deletion out of the zone (kits/BKit/q names BKit)" "wall_refused $LW AKit wr4 $P 'kits/BKit/q: BKit'"
# 5. a path no lane owns: the orchestrator
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
( cd $LW && mkdir -p notes && echo x > notes/x && G add notes/x && G commit -qm 'A adds notes/x' )
step "push-up refuses a path no lane owns (notes/x names the orchestrator)" "wall_refused $LW AKit wr5 $P 'notes/x: orchestrator (Orc-Moot)'"
# 6. --untested is not an override
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
( cd $LW && echo z > kits/BKit/z6 && G add kits/BKit/z6 && G commit -qm 'A adds BKit/z6' )
WALLX="--untested why"
step "--untested does not bypass the walls (kits/BKit/z6 names BKit)" "wall_refused $LW AKit wr6 $P 'kits/BKit/z6: BKit'"
WALLX=""
# 7. a walled whole-repo lane (tooling): a case-folded path of another lane's folder
$CT pull-down moot.toml tooling >/dev/null 2>&1
TLW=$R/workcrews/tooling/mootx01-ee-exchange-tooling; P=$(git -C $TLW rev-parse HEAD)
BLOB=$(echo x | git -C $TLW hash-object -w --stdin)
git -C $TLW update-index --add --cacheinfo 100644,$BLOB,Bench/x
echo x > $TLW/Bench/x
G -C $TLW commit -qm 'tooling adds Bench/x'
check "the tooling commit records Bench/x exactly" "git -C $TLW ls-tree -r --name-only HEAD | grep -qFx Bench/x"
step "push-up refuses a walled lane's case-folded path (Bench/x names bench)" "wall_refused $TLW tooling wr7 $P 'Bench/x: bench'"
# 8. fail closed: push-up refuses and pushes nothing when lane_walls cannot be imported. The copy of bin/codeteam finds
# lane_walls beside itself (TOOL_DIR is $FC, the folder above the copy's bin/), so the copy's share/ is the one that is broken.
# The copy also carries bin/land_v55/session/, which bin/codeteam loads from TOOL_DIR at import.
fc_commit() { ( cd $LW && echo fc > kits/AKit/fc && G add kits/AKit/fc && G commit -qm 'A adds fc' ); }
fc_case() { # NAME: the copy's push-up of the lane's fc commit must refuse, move neither exchange nor the lane, and post nothing
  local x0 h0 rc
  x0=$(git -C repos/mootx01-ee.git rev-parse exchange); h0=$(git -C $LW rev-parse HEAD)
  $FC/bin/codeteam push-up moot.toml AKit -f wfc -m wfc >$T/fc.out 2>&1; rc=$?
  check "$1: push-up exits non-zero when lane_walls cannot be imported" "[ $rc -ne 0 ]"
  check "$1: push-up says lane_walls unavailable and nothing was pushed" "grep -q 'lane_walls unavailable' $T/fc.out && grep -q 'nothing was pushed' $T/fc.out"
  check "$1: exchange did not move" "[ \"\$(git -C repos/mootx01-ee.git rev-parse exchange)\" = '$x0' ]"
  check "$1: the lane's commit stays where it was" "[ \"\$(git -C $LW rev-parse HEAD)\" = '$h0' ]"
  check "$1: no push announced on General" "! grep -q 'pushed feature wfc to' $R/team/general.log"
  git -C $LW reset -q --keep $P
}
$CT pull-down moot.toml AKit >/dev/null 2>&1; P=$(git -C $LW rev-parse HEAD)
FC=$T/ctcopy; rm -rf $FC; mkdir -p $FC/bin/land_v55 $FC/share; cp -p $CT $FC/bin/codeteam
cp -pR "$(dirname $CT)/land_v55/session" $FC/bin/land_v55/session
fc_commit; echo 'raise RuntimeError("broken for the test")' > $FC/share/lane_walls.py
fc_case broken-lane_walls
fc_commit; rm -f $FC/share/lane_walls.py
fc_case absent-lane_walls
rm -rf $FC
# 9. orchestrator_owns (S-8): under orc.toml the fake lane_walls' table row names the orchestrator for teams/x.toml (the
# real lane_walls reads the key), push-up refuses it, and nothing moves. orc.toml is moot.toml with the key before its first
# table; moot.toml has no key.
{ echo 'orchestrator_owns = ["teams"]'; cat moot.toml; } > orc.toml
$CT pull-down moot.toml tooling >/dev/null 2>&1; P=$(git -C $TLW rev-parse HEAD)
( cd $TLW && mkdir -p teams && echo a > teams/x.toml && G add teams/x.toml && G commit -qm 'tooling adds teams/x.toml' )
WALLM=orc.toml
step "push-up refuses a path the manifest's orchestrator_owns lists (teams/x.toml names the orchestrator)" "wall_refused $TLW tooling wr8o $P 'teams/x.toml: orchestrator (Orc-Moot)'"
WALLM=moot.toml
# The same path goes up under the manifest without the key. The commit is made again with other content: if a run's
# push of "a" had reached exchange, the same content would leave nothing to commit.
$CT pull-down moot.toml tooling >/dev/null 2>&1; P=$(git -C $TLW rev-parse HEAD)
( cd $TLW && mkdir -p teams && echo b > teams/x.toml && G add teams/x.toml && G commit -qm 'tooling changes teams/x.toml' )
step "push-up via moot.toml (no orchestrator_owns) takes teams/x.toml up to exchange" "$CTF push-up moot.toml tooling -f wr8m -m wr8m >/dev/null 2>&1 && [ \"\$(git -C repos/mootx01-ee.git show exchange:teams/x.toml)\" = b ]"
$CT pull-down moot.toml tooling >/dev/null 2>&1
check "tooling's worktree tracks teams/ after its pull-down (the guard reads a folder only when git tracks it)" "git -C $TLW ls-files -- teams | grep -qx teams/x.toml"
# TABLE: push-up's walls_refusals and zone-guard.py's pretool give lane_walls the same facts for a lane, and each follows
# lane_walls' verdict. lane_walls here is the fake, so this proves cli's two wirings, not zone's rule: push-up builds the
# lane's facts from team.json and its own folder, the guard from the launch environment (CODETEAM_ZONE, _SESSION, _OWNS, _SWT,
# _HOME, _MANIFEST), and both must log the same facts and turn the table's answer into the same allowed or refused. Every row gives
# both sides the same absolute manifest and owns, and the guard's CODETEAM_HOME is $FZ, push-up's TOOL_DIR. Each path's top
# folder or file is tracked in its worktree, so the guard's own carve-outs (_untracked_root_file and the rest) do not decide it.
GUARD=$FZW/zone-guard.py
WPY="import importlib.machinery as m, importlib.util as u, json, sys; l=m.SourceFileLoader('ct','$CTF'); s=u.spec_from_loader('ct',l); ct=u.module_from_spec(s); l.exec_module(ct); tj='$R/team/team.json'; lanes=json.load(open(tj))['lanes']; print('refused' if ct.walls_refusals(tj, lanes, sys.argv[1], [sys.argv[2]], manifest=sys.argv[3]) else 'allowed')"
push_verdict() { # LANE PATH MANIFEST: push-up's walls_refusals verdict
  /opt/homebrew/bin/python3 -c "$WPY" "$1" "$2" "$3" 2>/dev/null || echo error
}
guard_verdict() { # LANE ZONE OWNS SWT PATH MANIFEST: zone-guard.py's pretool verdict for an Edit of SWT/PATH, as its hook sees it
  (
    for v in $(compgen -e); do case "$v" in CODETEAM_*|CT_*) unset "$v";; esac; done
    export CODETEAM_ZONE="$2" CODETEAM_SESSION="$1" CODETEAM_SWT="$4" CODETEAM_HOME="$FZ" CODETEAM_MANIFEST="$6"
    if [ -n "$3" ]; then export CODETEAM_OWNS="$3"; fi
    echo "{\"tool_name\":\"Edit\",\"tool_input\":{\"file_path\":\"$4/$5\"},\"cwd\":\"$4\"}" | /opt/homebrew/bin/python3 "$GUARD" pretool >/dev/null 2>&1
    case $? in 0) echo allowed ;; 2) echo refused ;; *) echo error ;; esac
  )
}
# facts_same N: the calls log holds exactly two facts lines after line N, push-up's and the guard's, and they are equal.
facts_same() { [ "$(facts_since $1 | wc -l | tr -d ' ')" = 2 ] && [ "$(facts_since $1 | sort -u | wc -l | tr -d ' ')" = 1 ]; }
ROW() { # WANT LANE ZONE OWNS SWT PATH MANIFEST
  local pv gv n
  n=$(facts_mark)
  pv=$(push_verdict "$2" "$6" "$7"); gv=$(guard_verdict "$2" "$3" "$4" "$5" "$6" "$7")
  check "walls table: $2 $6 under ${7##*/} is $1" "[ '$pv' = '$1' ] && [ '$gv' = '$1' ] || { echo '    push-up $pv, guard $gv'; false; }"
  check "walls table: push-up and the guard gave lane_walls the same facts for $2 under ${7##*/}" "facts_same $n"
}
# AKit, a zoned lane
ROW allowed AKit kits/AKit "" "$LW" kits/AKit/Sources/x.swift "$T/moot.toml"
ROW refused AKit kits/AKit "" "$LW" kits/BKit/Sources/x.swift "$T/moot.toml"
# tooling, a walled whole-repo lane with owns, under moot.toml (no orchestrator_owns): teams/x.toml is allowed there
ROW allowed tooling . "README:bench" "$TLW" README "$T/moot.toml"
ROW allowed tooling . "README:bench" "$TLW" teams/x.toml "$T/moot.toml"
ROW refused tooling . "README:bench" "$TLW" kits/AKit/a "$T/moot.toml"
# S-8: tooling under orc.toml, whose orchestrator_owns names teams: lane_walls gives teams/x.toml to the orchestrator
ROW refused tooling . "README:bench" "$TLW" teams/x.toml "$T/orc.toml"
ROW allowed tooling . "README:bench" "$TLW" README "$T/orc.toml"
check "walls table: lane_walls was asked nothing its table lacks (a miss gets the refusing answer, a verdict the table never gave)" "[ ! -s $FZS/walls-miss.log ]"

# --- gate PATH (R-5, R-6, S-10): a real push-up on this throwaway team, under cron's bare PATH, goes through a gate that
#     asserts python3 resolves to Homebrew's at 3.11+. The gate asserts on `command -v`, not sys.executable: Homebrew's
#     python3 is a symlink into the Cellar, so sys.executable never reads /opt/homebrew/bin/ and the check would stay red.
$CT pull-down moot.toml AKit >/dev/null 2>&1
( cd $LW && echo gp > kits/AKit/gate-path && G add kits/AKit/gate-path && G commit -qm 'A adds gate-path' )
{ cat <<'EOG'
gate = "test \"$(command -v python3)\" = /opt/homebrew/bin/python3 && python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'"
EOG
  cat moot.toml; } > gate.toml
step "push-up under cron's bare PATH goes through a gate that wants Homebrew's python3 at 3.11+" "env PATH=/usr/bin:/bin $CTF push-up gate.toml AKit -f gatepath -m gatepath >/dev/null 2>&1 && git -C repos/mootx01-ee.git show exchange:kits/AKit/gate-path >/dev/null 2>&1"
# The push-up record names the python3 and git versions the gate ran with, as resolved on bin/codeteam's PATH first, then in ~/.local/bin (R-5, tool_versions).
check "the push-up record names the python3 and git versions the gate ran with (R-5)" "python3 -c \"import json,sys;v=json.load(open('$TJ'))['features']['gatepath']['tool_versions'][-1];sys.exit(0 if 'Python 3.' in v['python3'] and '/opt/homebrew/bin/python3' in v['python3'] and 'git version' in v['git'] else 1)\""

mkdir -p $R/keep-me-data; echo precious > $R/keep-me-data/file
echo "== teardown"
# CodeGraph: a request worktree CodeGraph registered itself under the team's workcrews, and a project outside every team.
echo "$R/workcrews/requests/agent-req1" >> "$T/codegraph-registry"
echo "$T/outside-project" >> "$T/codegraph-registry"
cp "$T/codegraph-registry" "$T/registry.before"
check "teardown --dry-run says it would unregister a team root and changes no registration" "$CT teardown moot.toml --dry-run | grep -qF 'would unregister $R/integration/mootx01-ee-develop-integration' && cmp -s '$T/codegraph-registry' '$T/registry.before'"
check "the lab's lane worktree is registered in CodeGraph before teardown (lab init pinned it)" "reg_has $LR/workcrews/training/kgf-model-lab-main-training"
$CT teardown lab.toml >/dev/null; $CT teardown moot.toml >/dev/null
check "teardown unregisters every CodeGraph root under the moot team (its worktrees and workcrews)" "! grep -qF -- '$R/' '$T/codegraph-registry'"
check "teardown unregisters every CodeGraph root under the lab team" "! grep -qF -- '$LR/' '$T/codegraph-registry'"
check "teardown leaves a project outside every team registered" "reg_has $T/outside-project"
check "codeteam folders removed" "[ ! -e $R/restart-orchestrator.command ] && [ ! -d $R/team ] && [ ! -d $R/workcrews ] && [ ! -d $R/integration ] && [ ! -d $R/exchange ] && [ ! -d $R/prodpin ] && [ ! -d $R/design/Orc-Moot ] && [ ! -d $LR/team ]"
check "the develop checkout survives teardown" "[ \"\$(ls_ $R/design)\" = 'mootx01-ee-develop ' ] && [ -f $D/README ]"
check "the lab clone survives teardown" "[ -f $LR/design/kgf-model-lab-main/t ]"
check "other folders in the team folder survive teardown" "[ -f $R/keep-me-data/file ]"
check "lab data untouched" "[ -f $T/data/p1/x.jsonl ]"
check "external home untouched" "[ -f $T/bp/BACKPORTER.md ]"
check "product repo fingerprint unchanged" "[ \"$BEFORE\" = \"\$(fp)\" ]"
check "team branches removed" "[ -z \"\$(git -C repos/mootx01-ee.git branch --list 'lane/*' 'unit/*' 'pin/*' exchange integration)\" ]"

# --- v5.5 branch audit distinguishes a lagging backup from divergent or missing copies, and reports a backup whose
# branch is gone; the sweep deletes such a backup once it has landed
BA_DIR="$T/backup-audit"
BA_REPO="$BA_DIR/clone"
BA_ORIGIN="$BA_DIR/origin.git"
BA_ROOT="$BA_DIR/worktree-root"
mkdir -p "$BA_DIR" "$BA_ROOT/team"
git init -q --bare -b develop "$BA_ORIGIN"
git clone -q "$BA_ORIGIN" "$BA_REPO" 2>/dev/null
git -C "$BA_REPO" checkout -q -b develop
echo base > "$BA_REPO/file"
git -C "$BA_REPO" add file
G -C "$BA_REPO" commit -qm base
git -C "$BA_REPO" push -q origin develop
git -C "$BA_REPO" branch zone/x
BA_BASE=$(git -C "$BA_REPO" rev-parse develop)
cat > "$BA_ROOT/team/team.json" <<'EOJ'
{"lanes": {"x": {"path": "."}}}
EOJ
cat > "$BA_DIR/v54.toml" <<EOT
product = "backup-audit"
repo = "$BA_REPO"
base = "develop"
worktree_root = "$BA_ROOT"
EOT
{ cat "$BA_DIR/v54.toml"; printf '\n[land]\nv55 = true\n'; } > "$BA_DIR/v55.toml"
git -C "$BA_REPO" push -q origin refs/heads/zone/x:refs/backup/zone/x

git -C "$BA_REPO" checkout -q zone/x
echo behind > "$BA_REPO/file"
G -C "$BA_REPO" commit -qam behind
git -C "$BA_REPO" checkout -q develop
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/behind.out" 2>&1; BA_RC=$?
check "backup audit behind: exit 0" "[ $BA_RC = 0 ]"
check "backup audit behind: heading and branch" "grep -Fxq 'backup behind, next push due: 1' '$BA_DIR/behind.out' && grep -Fxq '  zone/x' '$BA_DIR/behind.out'"
check "backup audit behind: no differs heading" "! grep -Fq 'allowed but GitHub differs' '$BA_DIR/behind.out'"
$CT patrol "$BA_DIR/v55.toml" --dry-run > "$BA_DIR/patrol.out" 2>&1; BA_RC=$?
check "backup audit behind patrol: succeeds with nothing to act on" "[ $BA_RC = 0 ] && grep -Fxq 'nothing to act on' '$BA_DIR/patrol.out'"
check "backup audit behind patrol: no BRANCHES or skipped audit" "! grep -Fq 'BRANCHES' '$BA_DIR/patrol.out' && ! grep -Fq 'skipped' '$BA_DIR/patrol.out'"

# Backup is "original"; the local tip is its amended rewrite, so the backup is no ancestor of it.
git -C "$BA_REPO" update-ref refs/heads/zone/x "$BA_BASE"
git -C "$BA_REPO" checkout -q zone/x
echo original > "$BA_REPO/file"
G -C "$BA_REPO" commit -qam original
git -C "$BA_REPO" push -q --force origin refs/heads/zone/x:refs/backup/zone/x
G -C "$BA_REPO" commit -q --amend -m rewritten
git -C "$BA_REPO" checkout -q develop
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/diverged.out" 2>&1; BA_RC=$?
check "backup audit not ancestor: exit 1" "[ $BA_RC = 1 ]"
check "backup audit not ancestor: differs and branch" "grep -Fxq 'allowed but GitHub differs (or lacks it): 1' '$BA_DIR/diverged.out' && grep -Fxq '  zone/x' '$BA_DIR/diverged.out'"
check "backup audit not ancestor: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/diverged.out'"

# The backup holds a commit that only a second clone has: $BA_REPO lacks the object, so merge-base cannot show an ancestor.
git -C "$BA_REPO" update-ref refs/heads/zone/x "$BA_BASE"
git clone -q "$BA_ORIGIN" "$BA_DIR/other"
echo remote > "$BA_DIR/other/file"
G -C "$BA_DIR/other" commit -qam remote
git -C "$BA_DIR/other" push -q --force origin HEAD:refs/backup/zone/x
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/unknown.out" 2>&1; BA_RC=$?
check "backup audit backup object not present locally: exit 1" "[ $BA_RC = 1 ]"
check "backup audit backup object not present locally: differs and branch" "grep -Fxq 'allowed but GitHub differs (or lacks it): 1' '$BA_DIR/unknown.out' && grep -Fxq '  zone/x' '$BA_DIR/unknown.out'"
check "backup audit backup object not present locally: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/unknown.out'"

git -C "$BA_REPO" push -q origin :refs/backup/zone/x
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/missing.out" 2>&1; BA_RC=$?
check "backup audit missing: exit 1" "[ $BA_RC = 1 ]"
check "backup audit missing: differs and branch" "grep -Fxq 'allowed but GitHub differs (or lacks it): 1' '$BA_DIR/missing.out' && grep -Fxq '  zone/x' '$BA_DIR/missing.out'"
check "backup audit missing: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/missing.out'"

# Without [land] v55, zone/<lane> is not a kept name, so the local zone/x is a leftover.
$CT branch-audit "$BA_DIR/v54.toml" > "$BA_DIR/v54.out" 2>&1; BA_RC=$?
check "backup audit v5.4: exit 1" "[ $BA_RC = 1 ]"
check "backup audit v5.4: local branch not allowed" "grep -Fxq 'here, not allowed: 1' '$BA_DIR/v54.out' && grep -Fxq '  zone/x' '$BA_DIR/v54.out'"
check "backup audit v5.4: no behind heading" "! grep -Fq 'backup behind' '$BA_DIR/v54.out'"

# A backup whose local branch is gone is a GitHub leftover (Orc #5083).
git -C "$BA_REPO" branch -q -D zone/x
git -C "$BA_REPO" push -q origin "$BA_BASE:refs/backup/zone/x"
$CT branch-audit "$BA_DIR/v55.toml" > "$BA_DIR/gone.out" 2>&1; BA_RC=$?
check "backup audit branch gone here, backup on GitHub: exit 1" "[ $BA_RC = 1 ]"
check "backup audit branch gone here, backup on GitHub: whole output" "[ \"\$(cat '$BA_DIR/gone.out')\" = \"\$(printf '%s\n' 'branches: 1 here, 1 on GitHub; allowed by the rule: 1 here' 'on GitHub, not allowed: 1' '  refs/backup/zone/x')\" ]"

# The v5.5 sweep deletes landed orphan backups but preserves unlanded and non-sweep names.
git -C "$BA_REPO" branch worktree-agent-ob1 "$BA_BASE"
git -C "$BA_REPO" push -q origin refs/heads/worktree-agent-ob1:refs/backup/worktree-agent-ob1
git -C "$BA_REPO" branch -D worktree-agent-ob1 >/dev/null
git -C "$BA_REPO" checkout -q -b worktree-agent-ob2 "$BA_BASE"
echo unlanded > "$BA_REPO/file"
G -C "$BA_REPO" commit -qam unlanded
git -C "$BA_REPO" push -q origin refs/heads/worktree-agent-ob2:refs/backup/worktree-agent-ob2
git -C "$BA_REPO" checkout -q develop
git -C "$BA_REPO" branch -D worktree-agent-ob2 >/dev/null
$CT sweep-branches "$BA_DIR/v55.toml" > "$BA_DIR/sweep55.out" 2>&1
check "backup sweep v5.5 deletes landed orphan" "! git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/worktree-agent-ob1 >/dev/null"
check "backup sweep v5.5 keeps unlanded orphan" "git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/worktree-agent-ob2 >/dev/null"
check "backup sweep v5.5 keeps zone backup" "git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/zone/x >/dev/null"

git -C "$BA_REPO" push -q origin "$BA_BASE:refs/backup/worktree-agent-ob3"
$CT sweep-branches "$BA_DIR/v54.toml" > "$BA_DIR/sweep54.out" 2>&1
check "backup sweep v5.4 keeps landed orphan" "git -C '$BA_ORIGIN' rev-parse -q --verify refs/backup/worktree-agent-ob3 >/dev/null"

# --- v5.5 init on a colocated jj checkout, entirely inside this test's scratch folder.
JJT="$T/jjt"; JJR="$JJT/repo"; JJROOT="$JJT/team-root"
mkdir -p "$JJR/crates/a" "$JJR/crates/b" "$JJT/xdg"
git init -q -b main "$JJR"
echo a > "$JJR/crates/a/file"; echo b > "$JJR/crates/b/file"
git -C "$JJR" add .; G -C "$JJR" commit -qm initial
cat > "$JJT/jj.toml" <<'EOT'
[user]
name = "Test User"
email = "test@example.invalid"
EOT
cat > "$JJT/team.toml" <<EOT
product = "jjtest"
repo = "$JJR"
base = "main"
worktree_root = "$JJROOT"
[[lanes]]
name = "a"
path = "crates/a"
[[lanes]]
name = "b"
path = "crates/b"
[land]
enabled = true
v55 = true
EOT
cat > "$JJT/git-team.toml" <<EOT
product = "gittest"
repo = "$JJR"
base = "main"
worktree_root = "$JJT/git-root"
[[lanes]]
name = "a"
path = "crates/a"
EOT
step "jj init fixture: colocate and start at main" "(git -C '$JJR' checkout -q --detach main && cd '$JJR' && env JJ_CONFIG='$JJT/jj.toml' XDG_CONFIG_HOME='$JJT/xdg' jj git init --colocate >/dev/null 2>>'$JJT/jj.err' && env JJ_CONFIG='$JJT/jj.toml' XDG_CONFIG_HOME='$JJT/xdg' jj new main >/dev/null 2>>'$JJT/jj.err') || { cat '$JJT/jj.err'; false; }"
check "jj init fixture: git HEAD is detached at main" "{ ! git -C '$JJR' symbolic-ref -q HEAD >/dev/null && [ \"\$(git -C '$JJR' rev-parse HEAD)\" = \"\$(git -C '$JJR' rev-parse refs/heads/main)\" ]; } || { cat '$JJT/jj.err'; false; }"
git init -q --bare "$JJT/origin.git"
git -C "$JJR" remote add origin "$JJT/origin.git"
$CTI init "$JJT/team.toml" --lanes a > "$JJT/a.out" 2>&1; JJ_A_RC=$?
check "jj init: detached checkout at base is accepted" "[ $JJ_A_RC = 0 ]"
check "jj init: lane a has a zone folder with its records and claude home" "[ -d '$JJROOT/workcrews/a/ledger' ] && [ -d '$JJROOT/workcrews/a/scratchpad' ] && [ -d '$JJROOT/workcrews/a/.claude' ]"
check "jj init: no tier or lane worktrees" "[ \"\$(git -C '$JJR' worktree list --porcelain | grep -c '^worktree ')\" = 1 ] && [ \"\$(git -C '$JJR' worktree list --porcelain | head -1)\" = 'worktree $JJR' ] && [ ! -d '$JJROOT/integration/repo-main-integration' ] && [ ! -d '$JJROOT/exchange/repo-integration-exchange' ]"
check "jj init: no lane a branch" "! git -C '$JJR' show-ref --verify --quiet refs/heads/lane/a"
check "jj init: no exchange branch" "! git -C '$JJR' show-ref --verify --quiet refs/heads/exchange"
check "jj init: no exchange backup" "! git -C '$JJT/origin.git' show-ref --verify --quiet refs/backup/exchange"
check "jj init: integration backup exists" "git -C '$JJT/origin.git' show-ref --verify --quiet refs/backup/integration"
[ -d "$JJROOT/workcrews/a/ledger" ] && echo preserved > "$JJROOT/workcrews/a/ledger/marker"
JJ_EXCHANGE_SHA=$(G -C "$JJR" commit-tree 'main^{tree}' -p main -m 'existing exchange')
git -C "$JJR" branch -f exchange "$JJ_EXCHANGE_SHA"
git -C "$JJT/origin.git" update-ref -d refs/backup/exchange
$CTI init "$JJT/team.toml" --lanes b > "$JJT/b.out" 2>&1; JJ_B_RC=$?
check "jj init: adding lane b succeeds" "[ $JJ_B_RC = 0 ]"
check "jj init: existing exchange branch unchanged" "[ \"\$(git -C '$JJR' rev-parse --verify refs/heads/exchange)\" = '$JJ_EXCHANGE_SHA' ]"
check "jj init: existing exchange is not backed up" "! git -C '$JJT/origin.git' show-ref --verify --quiet refs/backup/exchange"
check "jj init: team records both lanes" "python3 -c \"import json; t=json.load(open('$JJROOT/team/team.json')); assert set(t['lanes']) == {'a', 'b'}\""
check "jj init: adding b preserves a's ledger" "[ \"\$(cat '$JJROOT/workcrews/a/ledger/marker' 2>/dev/null)\" = preserved ]"
check "jj init: adding b makes no worktree or lane branch" "[ \"\$(git -C '$JJR' worktree list --porcelain | grep -c '^worktree ')\" = 1 ] && ! git -C '$JJR' show-ref --verify --quiet refs/heads/lane/b"
# [land] v55 without enabled cuts from integration (S-42).
cat > "$JJT/noenabled-team.toml" <<EOT
product = "jjtest"
repo = "$JJR"
base = "main"
worktree_root = "$JJT/noenabled-root"
[[lanes]]
name = "a"
path = "crates/a"
[land]
v55 = true
EOT
JJ_INTEGRATION_SHA=$(G -C "$JJR" commit-tree 'main^{tree}' -p main -m 'advance integration')
git -C "$JJR" branch -f integration "$JJ_INTEGRATION_SHA"
$CTI init "$JJT/noenabled-team.toml" --lanes a > "$JJT/noenabled.out" 2>&1; JJ_NOENABLED_RC=$?
JJ_NOENABLED_WT=$(git -C "$JJR" worktree list --porcelain | awk '/^worktree / {path = substr($0, 10)} /^branch refs\/heads\/lane\/a$/ {print path}')
check "jj init without enabled: succeeds" "[ $JJ_NOENABLED_RC = 0 ]"
check "jj init without enabled: lane starts at integration" "[ -n '$JJ_NOENABLED_WT' ] && [ \"\$(git -C '$JJ_NOENABLED_WT' rev-parse HEAD)\" = \"\$(git -C '$JJR' rev-parse refs/heads/integration)\" ]"
$CTI status "$JJT/noenabled-team.toml" > "$JJT/noenabled-status.out" 2>&1; JJ_NOENABLED_STATUS_RC=$?
check "jj init without enabled: status reports only integration" "[ $JJ_NOENABLED_STATUS_RC = 0 ] && grep -Fxq 'jjtest: integration is 1 ahead of main' '$JJT/noenabled-status.out' && ! grep -Fq 'exchange is' '$JJT/noenabled-status.out'"
echo beyond > "$JJR/crates/a/extra"
step "jj init fixture: commit beyond main" "{ env JJ_CONFIG='$JJT/jj.toml' XDG_CONFIG_HOME='$JJT/xdg' jj --repository '$JJR' commit -m beyond >/dev/null 2>>'$JJT/jj.err' && ! git -C '$JJR' merge-base --is-ancestor HEAD refs/heads/main; } || { cat '$JJT/jj.err'; false; }"
$CTI init "$JJT/team.toml" --lanes a > "$JJT/beyond.out" 2>&1; JJ_BEYOND_RC=$?
check "jj init: head beyond base is refused with repo, base and head" "[ $JJ_BEYOND_RC != 0 ] && grep -Fq '$JJR' '$JJT/beyond.out' && grep -Fq main '$JJT/beyond.out' && grep -Fq \"\$(git -C '$JJR' rev-parse --short=8 HEAD)\" '$JJT/beyond.out'"
$CTI init "$JJT/git-team.toml" --lanes a > "$JJT/git.out" 2>&1; JJ_GIT_RC=$?
check "git init: detached checkout keeps the existing refusal" "[ $JJ_GIT_RC != 0 ] && grep -Fq 'must be the checkout of main' '$JJT/git.out'"

# Init must reject unowned code before writing state, including on a dry run.
init_package_case() {
  local d="$T/init-packages" repo="$T/init-packages/repo" root="$T/init-packages/team-root" rc dry_rc good_rc result=0
  mkdir -p "$repo/crates/cli" "$repo/docs" "$d/xdg"
  git init -q -b main "$repo"
  echo package > "$repo/crates/cli/Cargo.toml"; echo docs > "$repo/docs/x"
  git -C "$repo" add .; G -C "$repo" commit -qm initial
  printf '[user]\nname = "Test"\nemail = "test@example.invalid"\n' > "$d/jj.toml"
  cat > "$d/team.toml" <<EOT
product = "packagetest"
repo = "$repo"
base = "main"
worktree_root = "$root"
[[lanes]]
name = "docs"
path = "docs"
EOT
  env JJ_CONFIG="$d/jj.toml" XDG_CONFIG_HOME="$d/xdg" $CTI init "$d/team.toml" --lanes docs > "$d/init.out" 2>&1; rc=$?
  [ "$rc" != 0 ] && grep -Fq 'crates/cli has no lane; its code would fall to the orc zone' "$d/init.out" || result=1
  [ ! -e "$root/team/team.json" ] && [ "$(git -C "$repo" worktree list --porcelain | grep -c '^worktree ')" = 1 ] || result=1
  env JJ_CONFIG="$d/jj.toml" XDG_CONFIG_HOME="$d/xdg" $CTI init "$d/team.toml" --lanes docs --dry-run > "$d/dry.out" 2>&1; dry_rc=$?
  [ "$dry_rc" != 0 ] && grep -Fq 'crates/cli has no lane; its code would fall to the orc zone' "$d/dry.out" || result=1
  [ ! -e "$root/team/team.json" ] && [ "$(git -C "$repo" worktree list --porcelain | grep -c '^worktree ')" = 1 ] || result=1
  cat >> "$d/team.toml" <<EOT
[[lanes]]
name = "cli"
path = "crates/cli"
EOT
  env JJ_CONFIG="$d/jj.toml" XDG_CONFIG_HOME="$d/xdg" $CTI init "$d/team.toml" --lanes docs --dry-run > "$d/covered.out" 2>&1; good_rc=$?
  [ "$good_rc" = 0 ] || result=1
  [ "$result" = 0 ]
}
check "init rejects unowned packages before writing and accepts owned packages" "init_package_case"

cd /; rm -rf "$T"
# zone-guard.sh runs from a copy in $FZ/tests/runtime/tests/: its G is then $FZ's zone-guard.py, which imports the fake lane_walls in $FZS,
# and its fixture goes under $FZ/scratchpad/. The table has rows for the fixture's fact-sets (AKit at packages/kits/AKit
# with and without owns, AKit at zone ., and bench) under the manifest the guard derives from its default CODETEAM_HOME.
cp -p "$(dirname "$CT")/../tests/runtime/tests/zone-guard.sh" "$FZ/tests/runtime/tests/zone-guard.sh"
step "zone guard self-test (tests/runtime/tests/zone-guard.sh, on the fake lane_walls)" "bash '$FZ/tests/runtime/tests/zone-guard.sh' >/dev/null 2>&1"
check "zone-guard.sh asked lane_walls nothing its table lacks (a miss gets the refusing answer, a verdict the table never gave)" "[ ! -s '$FZS/walls-miss.log' ]"
rm -rf "$FZ"
CF="$(cd "$(dirname "$CT")/.." && pwd)/tests/runtime/tests/codegraph-first.sh"
# hooks' next codegraph-first.sh runs its cases only in the integration group (this tree's reads no group), so the group is set on its command;
# the check fails on a failing case and on a summary with no passes (its cases skipped).
cf_cases() { local out rc; out=$(CODETEAM_TEST_GROUP=integration bash "$CF" 2>&1); rc=$?; printf '%s\n' "$out"; [ "$rc" = 0 ] && [[ "$out" =~ "== codegraph-first: "[1-9][0-9]*" passed, 0 failed" ]]; }
check "a code-symbol rg/grep asks CodeGraph first (tests/runtime/tests/codegraph-first.sh)" "cf_cases"
run_end
