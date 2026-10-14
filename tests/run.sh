#!/bin/bash
# codeteam test suite. Runs entirely under ~/devlop/codeteam/scratchpad/tests.
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
CT="$(cd "$(dirname "$0")/.." && pwd)/bin/codeteam"
T="$(cd "$(dirname "$0")/.." && pwd)/scratchpad/tests"
rm -rf "$T"; mkdir -p "$T"; cd "$T"
# Keep every git command inside the test folder: it lives in the codeteam repo,
# and a vanished worktree would otherwise let git walk up into codeteam itself.
export GIT_CEILING_DIRECTORIES="$T"
# Trust flags go to a test file, never to the real ~/.claude.json.
export CODETEAM_CLAUDE_JSON="$T/claude.json"; echo '{}' > "$CODETEAM_CLAUDE_JSON"
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); echo "  PASS $1"; }
bad() { FAIL=$((FAIL+1)); echo "  FAIL $1"; }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi; }
G() { git -c user.email=t@t -c user.name=t "$@"; }

# --- product repo: bare, develop checked out next door, named like the real one
git init -q --bare -b develop repos/mootx01-ee.git
git clone -q repos/mootx01-ee.git seed 2>/dev/null
( cd seed && git checkout -q -b develop && mkdir -p kits/AKit kits/BKit bench \
  && echo a > kits/AKit/a && echo b > kits/BKit/b && echo h > bench/h && echo s > README \
  && G add -A && G commit -qm init && git push -q origin develop )
git -C repos/mootx01-ee.git worktree add -q "$T/develop-checkout" develop
mkdir -p "$T/bp"; echo orders > "$T/bp/BACKPORTER.md"
fp() { { git -C repos/mootx01-ee.git worktree list --porcelain | grep -E '^(worktree|locked)'
         git -C repos/mootx01-ee.git config --list --local | sort; ls repos/mootx01-ee.git/hooks; } | shasum | cut -c1-12; }
BEFORE=$(fp)

cat > moot.toml <<EOT
product = "moot"
repo = "$T/repos/mootx01-ee.git"
base = "develop"
worktree_root = "$T/devlop/moot-team"
model = "claude-opus-5-5"
lane_permission_mode = "auto"
orc_permission_mode = "bypassPermissions"
builder = "Nagatha"
guard = "Kong"
links = ["lab"]
sleep_clean = "touch CLEANED"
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
path = "bench"
role = "verifier"
job = "Benchmark harness"
[[assistants]]
name = "Designer-Test"
role = "designer"
folder = "designer"
worktree = "own"
start = "exchange"
branch = "designer"
[[assistants]]
name = "Nagatha"
worktree = "integration"
permission_mode = "bypassPermissions"
[[assistants]]
name = "Kong"
folder = "spec-review"
worktree = "own"
start = "exchange"
[[assistants]]
name = "Perkins"
folder = "security-review"
worktree = "own"
start = "integration"
[[assistants]]
name = "Backporter"
worktree = "$T/bp"
external = true
EOT

echo "== layout"
check "init" "$CT init moot.toml --all-lanes >/dev/null"
R="$T/devlop/moot-team"
check "top level is the six folders plus the pin" "[ \"\$(ls $R | tr '\n' ' ')\" = 'designer integration orchestrator prodpin security-review spec-review team workcrews ' ]"
check "orchestrator worktree name" "[ -d $R/orchestrator/mootx01-ee-develop-orchestrator ]"
check "integration worktree name" "[ -d $R/integration/mootx01-ee-develop-integration ]"
check "spec-review worktree name" "[ -d $R/spec-review/mootx01-ee-exchange-spec-review ]"
check "security-review worktree name" "[ -d $R/security-review/mootx01-ee-integration-security-review ]"
check "lane worktree name" "[ -d $R/workcrews/AKit/mootx01-ee-exchange-AKit ]"
check "lane ledger contents" "[ \"\$(ls $R/workcrews/AKit/ledger | tr '\n' ' ')\" = 'channel.log issues.md memory reports todo.md ' ]"
check "scratchpad excluded from Time Machine" "tmutil isexcluded $R/workcrews/AKit/scratchpad | grep -q Excluded"
check "no dot folders outside worktrees" "[ -z \"\$(find $R/team $R/*/ledger $R/*/scratchpad $R/workcrews/*/ledger $R/workcrews/*/scratchpad -name '.*' 2>/dev/null)\" ]"
check "team-links in ~/devlop" "[ -f $T/devlop/team-links/lab--moot.log ]"
check "Backporter channel in team/" "[ -f $R/team/Backporter.log ]"
check "agent memory links into the ledger" "[ \"\$(readlink $R/workcrews/AKit/mootx01-ee-exchange-AKit/kits/AKit/.claude/agent-memory)\" = '$R/workcrews/AKit/ledger/memory' ]"

check "pin folder and current link" "[ -d $R/prodpin/mootx01-ee-develop-pin ] && [ \"\$(readlink $R/prodpin/current)\" = '$R/prodpin/mootx01-ee-develop-pin' ]"
check "session link in a lane folder" "[ \"\$(readlink $R/workcrews/AKit/benchmark-work)\" = '$R/data' ]"
check "session link in the orchestrator folder" "[ -L $R/orchestrator/benchmark-work ]"
echo "== launch and roles"
$CT launch moot.toml all --dry-run > launch.out
check "Backporter is not launched" "! grep -q Backporter launch.out"
check "lane session name" "grep -q 'Coord-AKit: would launch' launch.out"
check "TMPDIR points at the scratchpad" "grep -q \"TMPDIR='$R/workcrews/AKit/scratchpad/'\" $R/team/launch/AKit.sh"
check "session commits under its own name" "grep -q \"GIT_AUTHOR_NAME='Coord-AKit'\" $R/team/launch/AKit.sh && grep -q \"GIT_COMMITTER_NAME='Coord-AKit'\" $R/team/launch/AKit.sh"
check "own auto memory per session" "grep -q 'autoMemoryDirectory' $R/team/launch/AKit.sh && grep -q 'workcrews/AKit/ledger/memory/auto' $R/team/launch/AKit.sh"
check "Claude Code temp in the scratchpad" "grep -q \"CLAUDE_CODE_TMPDIR='$R/workcrews/AKit/scratchpad'\" $R/team/launch/AKit.sh"
check "model passed" "grep -q \"model' 'claude-opus-5-5\" $R/team/launch/AKit.sh"
check "role lists folders" "grep -q 'mootx01-ee-AKit-coderN' $R/team/roles/AKit.md && grep -q '## Housekeeping' $R/team/roles/AKit.md"
check "no unrendered placeholders" "! grep -l '{{' $R/team/roles/*.md >/dev/null"

echo "== doors"
( cd $R/workcrews/AKit/mootx01-ee-exchange-AKit && echo a2 >> kits/AKit/a && G commit -qam "A1" )
check "push-up" "$CT push-up moot.toml AKit -m 'AKit change' >/dev/null"
check "Kong asked to review" "grep -q 'REQUEST Kong' $R/spec-review/ledger/channel.log"
( cd $R/workcrews/BKit/mootx01-ee-exchange-BKit && echo b2 >> kits/BKit/b && G commit -qam "B1" )
check "stale push-up refused" "! $CT push-up moot.toml BKit -m x >/dev/null 2>&1"
check "pull-down then push-up" "$CT pull-down moot.toml BKit >/dev/null && $CT push-up moot.toml BKit -m 'BKit change' >/dev/null"
check "integrate" "$CT integrate moot.toml --all >/dev/null"
check "promote into the checked-out develop" "$CT promote moot.toml -m 'Promote' >/dev/null && [ \"\$(git -C develop-checkout log -1 --format=%s)\" = Promote ] && [ -z \"\$(git -C develop-checkout status --porcelain)\" ]"
check "develop merged back into exchange" "git -C repos/mootx01-ee.git merge-base --is-ancestor develop exchange"
check "promotion announced in general.log" "grep -q 'PUSHED all' $R/team/general.log"
check "snapshot inside the lane folder" "[ \"\$($CT snapshot moot.toml bench develop --name run1 2>/dev/null)\" = '$R/workcrews/bench/mootx01-ee-develop-run1' ]"
check "drop" "$CT drop moot.toml bench run1 >/dev/null && [ ! -d $R/workcrews/bench/mootx01-ee-develop-run1 ]"

check "env expands {root}" "grep -q \"DATA_DIR='$R/data'\" $R/team/launch/AKit.sh"
P0=$(git -C $R/prodpin/mootx01-ee-develop-pin rev-parse HEAD)
check "repin same ref follows the new tip" "$CT repin moot.toml prodpin >/dev/null && [ \"\$(git -C $R/prodpin/mootx01-ee-develop-pin rev-parse HEAD)\" = \"\$(git -C repos/mootx01-ee.git rev-parse develop)\" ] && [ \"\$(git -C repos/mootx01-ee.git rev-parse develop)\" != \"$P0\" ]"
check "repin to another ref swaps folder and link" "$CT repin moot.toml prodpin --ref exchange >/dev/null && [ -d $R/prodpin/mootx01-ee-exchange-pin ] && [ ! -d $R/prodpin/mootx01-ee-develop-pin ] && [ \"\$(readlink $R/prodpin/current)\" = '$R/prodpin/mootx01-ee-exchange-pin' ]"
check "designer worktree on its own branch" "[ \"\$(git -C $R/designer/mootx01-ee-exchange-designer rev-parse --abbrev-ref HEAD)\" = designer ]"
( cd $R/designer/mootx01-ee-exchange-designer && echo spec > SPEC_NOTE.md && G add -A && G commit -qm "spec edit" )
check "designer push-up" "$CT pull-down moot.toml Designer-Test >/dev/null && $CT push-up moot.toml Designer-Test -m 'Spec update' >/dev/null && [ \"\$(git -C repos/mootx01-ee.git log -1 --format=%s exchange)\" = 'Spec update' ]"
check "Kong's spec authority names the designer" "grep -q 'from Bob, Designer-Test, Orc-Moot' $R/team/roles/Kong.md"
check "orchestrator prompt names the designer" "grep -q 'Bob and Designer-Test' $R/team/roles/orc.md"
check "PATH puts Homebrew first in sessions" "grep -q 'export PATH=\"/opt/homebrew/bin' $R/team/launch/AKit.sh"
check "role lists the session links" "grep -q 'Link to' $R/team/roles/AKit.md"
check "roles use codeteam watch" "grep -q 'watch' $R/team/roles/AKit.md && ! grep -q 'Monitor' $R/team/roles/AKit.md"
check "assistants get the watch command" "grep -q 'watch moot.toml Kong\\|watch .*moot.toml Kong' $R/team/roles/Kong.md && grep -q 'watch .*Backporter' $R/team/roles/Backporter.md"
check "Backporter answers CLEAR or BLOCK" "grep -q 'CLEAR' $R/team/roles/Backporter.md && grep -q 'when Bob asks' $R/team/roles/Backporter.md"
check "orchestrator refreshes its detached worktree" "grep -q 'git checkout --detach' $R/team/roles/orc.md"
check "roles re-renders a removed role file" "rm $R/team/roles/Kong.md && $CT roles moot.toml >/dev/null && [ -f $R/team/roles/Kong.md ]"
( sleep 4; $CT say moot.toml AKit Orc-Moot REQUEST AKit "please do the thing" >/dev/null ) &
W=$($CT watch moot.toml AKit --timeout 30)
check "watch wakes on a line from someone else" "echo \"$W\" | grep -q 'please do the thing'"
$CT say moot.toml AKit AKit NOTE Orc-Moot "my own line" >/dev/null
W2=$($CT watch moot.toml AKit --timeout 5)
check "watch ignores the session's own lines" "echo \"$W2\" | grep -q 'no new lines'"
( cd $R/workcrews/AKit/mootx01-ee-exchange-AKit && $CT pull-down $T/moot.toml AKit >/dev/null 2>&1; echo guide > kits/AKit/AGENTS.md && G add -A && G commit -qm "guide" )
check "link-guides adds CLAUDE.md as the lane" "$CT link-guides moot.toml >/dev/null && [ -L $R/workcrews/AKit/mootx01-ee-exchange-AKit/kits/AKit/CLAUDE.md ] && [ \"\$(git -C $R/workcrews/AKit/mootx01-ee-exchange-AKit log -1 --format=%an)\" = Coord-AKit ]"
( sleep 3; $CT say moot.toml general Orc-Moot PUSHED all "develop abc123 promoted" >/dev/null ) &
WB=$($CT watch moot.toml Backporter --timeout 20)
check "external assistant watch sees General; markers stay out of its home" "echo \"$WB\" | grep -q 'promoted' && [ -f $R/team/Backporter.seen.json ] && [ ! -e $T/bp/ledger ]"
echo "== sleep"
SID=$(python3 -c "import json;print(json.load(open('$R/team/sessions.json'))['AKit']['id'])")
bash -c "exec -a 'claude --session-id $SID' sleep 120" & sleep 1
$CT sleep moot.toml AKit >/dev/null
check "sleep runs the clean command" "[ -f $R/workcrews/AKit/mootx01-ee-exchange-AKit/CLEANED ]"
check "sleep stops the session" "! pgrep -f $SID >/dev/null"
check "external assistant cannot be slept" "$CT sleep moot.toml Backporter 2>&1 | grep -q external"

git clone -q repos/mootx01-ee.git renamed-folder 2>/dev/null
check "repo name comes from origin, not the folder" "[ \"\$(python3 $(dirname "$CT")/../tests/name_of.py renamed-folder)\" = mootx01-ee ]"
echo "== lab"
git init -q -b main repos/kgf-model-lab; ( cd repos/kgf-model-lab && echo t > t && G add -A && G commit -qm i )
mkdir -p data/p1; echo d > data/p1/x.jsonl
cat > lab.toml <<EOT
product = "lab"
mode = "lab"
repo = "$T/repos/kgf-model-lab"
base = "main"
worktree_root = "$T/devlop/lab-team"
links = ["moot"]
[[lanes]]
name = "training"
path = "."
[[lanes]]
name = "data"
path = "."
workdir = "$T/data/p1"
EOT
check "lab init" "$CT init lab.toml --all-lanes >/dev/null"
check "lab worktree name" "[ -d $T/devlop/lab-team/workcrews/training/kgf-model-lab-main-training ]"
check "lab has no integration folder" "[ ! -d $T/devlop/lab-team/integration ]"
( cd $T/devlop/lab-team/workcrews/training/kgf-model-lab-main-training && echo x >> t && G commit -qam w )
check "lab push-up lands on main" "$CT push-up lab.toml training -m 'lab push' >/dev/null && [ \"\$(git -C repos/kgf-model-lab log -1 --format=%s main)\" = 'lab push' ]"
check "data lane starts in its data folder" "$CT launch lab.toml data --dry-run >/dev/null && grep -q \"^cd '$T/data/p1'\" $T/devlop/lab-team/team/launch/data.sh"

mkdir -p $R/keep-me-data; echo precious > $R/keep-me-data/file
echo "== teardown"
$CT teardown lab.toml >/dev/null; $CT teardown moot.toml >/dev/null
check "codeteam folders removed" "[ ! -d $R/team ] && [ ! -d $R/workcrews ] && [ ! -d $R/orchestrator ] && [ ! -d $R/prodpin ] && [ ! -d $T/devlop/lab-team ]"
check "other folders in the team folder survive teardown" "[ -f $R/keep-me-data/file ]"
check "lab data untouched" "[ -f $T/data/p1/x.jsonl ]"
check "external home untouched" "[ -f $T/bp/BACKPORTER.md ]"
check "product repo fingerprint unchanged" "[ \"$BEFORE\" = \"\$(fp)\" ]"
check "team branches removed" "[ -z \"\$(git -C repos/mootx01-ee.git branch --list 'lane/*' exchange integration)\" ]"

cd /; rm -rf "$T"
echo "== $PASS passed, $FAIL failed"
[ $FAIL = 0 ]
