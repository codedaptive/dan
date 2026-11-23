#!/bin/bash
# zone/tests/slot-record.sh: bin/codeteam-slot submits a slot job (kind "slot", class "dev") to the build
# queue (contract section 5; settled S-16). The job file is the record the deck reads: its pid is the tool's (execv
# keeps it), its worktree, team and session come from the build's folder and CODETEAM_SESSION. Setup: buildq-lib.
# Checks 1-4 and 16 are validation-only (R-29, R-33 item 1): each starts a fresh queue and buildq-lib's fake runner;
# in 1-4 it grants the job on its first tick, and the check polls until it does; in 16 it holds every job. Any runner
# start requested by codeteam-slot goes through fake-launchctl, never the live launchd job.
# Checks 5-15 run in the unit group too. Run with CODETEAM_TEST_GROUP=validation make zone-test-one
# DIR=zone/tests/slot-record.sh for all sixteen.
#  1. A gated `cargo build` from a team-x worktree writes Q/<ticket>.json: kind "slot", class "dev", pid
#     the tool's, team "team-x", session "s1", worktree the git top level, tool "cargo", command
#     ["cargo","build"], key "slot cargo", env {} (written at submit, and kept once the fake runner grants
#     the job), file mode 0600. The tool runs once, with exit 7.
#  2. CODETEAM_SESSION unset: session null.
#  3. A gated build from a folder outside any git repo: worktree and team null. Exit 7.
#  4. A git that exits 1 on PATH: worktree and team null. Exit 7.
#  5. An ungated `cargo --version` writes no job file and exits 7.
#  6. CODETEAM_SLOT_HELD=1 on a gated build: no job file, exit 7, the tool sees CODETEAM_SLOT_HELD.
#  7. CODETEAM_BUILDQ_TICKET=x on a gated build: no job file, exit 7, the tool runs.
#  8. Time Machine: a gated build that creates Q (no Q before) makes no tmutil call, and Q is created 0700.
#  9. Time Machine: a gated build on an existing Q makes no tmutil call.
# 10. `cargo clippy --version` runs, writes no job file and exits 7.
# 11. `cargo build --help` runs, writes no job file and exits 7.
# 12. `cargo check -V` runs, writes no job file and exits 7.
# 13. `cargo +nightly clippy --version` runs, writes no job file and exits 7.
# 14. `cargo run -- --version` writes a job file and exits 7.
# 15. `cargo test -- --help` writes a job file and exits 7.
# 16. With the runner holding every job, `cargo clippy --version` runs at once: no job file, exit 7.
# Checks 5 to 15 run with no runner (CODETEAM_BUILDQ=/nonexistent): 5 to 7 and 10 to 13 guard that a call which
# needs no turn writes no job, since an unexpected submission falls back at once but leaves a job file; in 8 and 9
# the build falls back at once, and only Q's creation is under test; 14 and 15 must leave a job file.
. "$(dirname "$0")/buildq-lib"
slot="$here/bin/codeteam-slot"
path="$tmp/stub:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
trap fake_cleanup EXIT
write_pylib </dev/null
fake_runners
proj="$tmp/team-x/proj"
plain="$tmp/team-x/plain"
mkdir -p "$proj" "$plain"
git -C "$proj" init -q
tm_stub "$tmp/stub"
tm_stub "$tmp/gitstub"
# The tool stand-in: prints its pid, the session-held flag, the ticket, then exits 7.
printf '#!/bin/sh\necho "pid=$$"\necho "held=${CODETEAM_SLOT_HELD:-unset}"\necho "ticket=${CODETEAM_BUILDQ_TICKET:-unset}"\nexit 7\n' > "$tmp/stub/cargo"
printf '#!/bin/sh\nexit 1\n' > "$tmp/gitstub/git"
chmod +x "$tmp/stub/cargo" "$tmp/gitstub/git"

# fresh_q: no runner, and an empty Q.
fresh_q() { stop_runner; rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"; }
# slotenv DIR PATH VAR=VALUE... ARGS...: codeteam-slot run from DIR with the scratch queue under env -i.
slotenv() {
  local dir=$1 p=$2
  shift 2
  (cd "$dir" && env -i PATH="$p" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
    CODETEAM_BUILDQ_LAUNCH="$here/zone/tests/fake-launchctl" CODETEAM_BUILDQ_TICK=0.05 "$@" </dev/null)
}
no_job() { ! ls "$Q"/*.json >/dev/null 2>&1; }

if [ "${CODETEAM_TEST_GROUP:-unit}" = validation ]; then
# Each gated run is under /usr/bin/timeout 300: a grant takes one 0.05 s tick, and codeteam-slot's queue wait ends
# only on a stale heartbeat, so the guard only turns a hang into a failure (exit 124, which no check expects).
# gated N LABEL DIR PATH WANT VAR=VALUE...: case N's run from DIR in a fresh queue with the fake runner; ok when it
# exits 7 and its job file has each KEY=JSON line of WANT (case 1 also: pid the tool's, one tool run, mode 0600).
gated() {
  local n=$1 label=$2 dir=$3 p=$4 want=$5 rc jf kv wrong=""
  shift 5
  fresh_q
  start_runner '{}' 120
  slotenv "$dir" "$p" /usr/bin/timeout 300 env "$@" "$slot" cargo build >"$tmp/c$n.out" 2>"$tmp/c$n.err"
  rc=$?
  [ "$rc" = 124 ] && bad "$label" "its slot run (codeteam-slot cargo build) did not return within 300 s (its hang guard ended it)"
  jf="$(newest_job)"
  if [ "$n" = 1 ]; then
    want="$want
pid=$(sed -n 's/^pid=//p' "$tmp/c1.out")"
    [ "$(grep -c '^pid=' "$tmp/c1.out")" = 1 ] || wrong="$wrong tool-runs=$(grep -c '^pid=' "$tmp/c1.out")"
    [ "$(stat -f %Lp "$jf" 2>/dev/null)" = 600 ] || wrong="$wrong mode=$(stat -f %Lp "$jf" 2>/dev/null)"
  fi
  while IFS= read -r kv; do
    [ "$(job_field "$jf" "${kv%%=*}")" = "${kv#*=}" ] || wrong="$wrong ${kv%%=*}=$(job_field "$jf" "${kv%%=*}")"
  done <<< "$want"
  if [ "$rc" = 7 ] && [ -n "$jf" ] && [ -z "$wrong" ]; then ok "$label"
  else bad "$label" "exit $rc, job [$jf], wrong [$wrong], stdout [$(cat "$tmp/c$n.out")], stderr [$(cat "$tmp/c$n.err")]"; fi
}
gated 1 "gated cargo build writes a slot job file and exits 7" "$proj" "$path" 'kind="slot"
class="dev"
team="team-x"
session="s1"
worktree="'"$proj"'"
tool="cargo"
command=["cargo", "build"]
key="slot cargo"
env={}' CODETEAM_SESSION=s1
gated 2 "CODETEAM_SESSION unset: session is null" "$proj" "$path" "session=null"
gated 3 "cwd outside git: worktree and team null, exit 7" "$plain" "$path" $'worktree=null\nteam=null' CODETEAM_SESSION=s1
gated 4 "failing git: worktree and team null, exit 7" "$proj" "$tmp/gitstub:$path" $'worktree=null\nteam=null' \
  CODETEAM_SESSION=s1
# 16: the runner holds every job, so a submission would wait; the 60 s timeout turns that wait into exit 124.
fresh_q
start_runner '{"hold":["*"],"delay":0}' 120
slotenv "$proj" "$path" /usr/bin/timeout 60 env CODETEAM_SESSION=s1 "$slot" cargo clippy --version >"$tmp/c16.out" 2>"$tmp/c16.err"
rc=$?
if [ "$rc" = 7 ] && no_job && grep -q '^pid=' "$tmp/c16.out"; then ok "held queue: cargo clippy --version runs at once without a job, exit 7"
else bad "held queue: cargo clippy --version runs at once without a job, exit 7" "exit $rc, jobs [$(ls "$Q")], stdout [$(cat "$tmp/c16.out")], stderr [$(cat "$tmp/c16.err")]"; fi
stop_runner
else
  for l in "1 gated cargo build writes a slot job file and exits 7" "2 CODETEAM_SESSION unset: session is null" \
           "3 cwd outside git: worktree and team null, exit 7" "4 failing git: worktree and team null, exit 7" \
           "16 held queue: cargo clippy --version runs at once without a job, exit 7"; do
    echo "skip $l: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/slot-record.sh"
  done
fi

# 5-7, 10-13: no runner; the call writes no job file, exits 7, and (when WANT is set) its output has the line WANT.
# N|VAR=VALUE|ARGS|WANT|LABEL
while IFS='|' read -r n var args want label; do
  fresh_q
  slotenv "$proj" "$path" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_SESSION=s1 $var "$slot" $args >"$tmp/c$n.out" 2>"$tmp/c$n.err"
  rc=$?
  if [ "$rc" = 7 ] && no_job && { [ -z "$want" ] || grep -q "$want" "$tmp/c$n.out"; }; then ok "$label"
  else bad "$label" "exit $rc, jobs [$(ls "$Q")], stdout [$(cat "$tmp/c$n.out")]"; fi
done <<'T'
5||cargo --version||ungated cargo --version writes no job, exit 7
6|CODETEAM_SLOT_HELD=1|cargo build|^held=1$|CODETEAM_SLOT_HELD=1 passes straight through: no job, exit 7
7|CODETEAM_BUILDQ_TICKET=x|cargo build|^ticket=x$|CODETEAM_BUILDQ_TICKET set passes straight through: no job, exit 7
10||cargo clippy --version|^pid=|cargo clippy --version runs without a job, exit 7
11||cargo build --help|^pid=|cargo build --help runs without a job, exit 7
12||cargo check -V|^pid=|cargo check -V runs without a job, exit 7
13||cargo +nightly clippy --version|^pid=|cargo +nightly clippy --version runs without a job, exit 7
T

# 14-15: flags after -- belong to the program; the call stays gated and leaves a job on fallback.
while IFS='|' read -r n args label; do
  fresh_q
  slotenv "$proj" "$path" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_SESSION=s1 \
    "$slot" $args >"$tmp/c$n.out" 2>"$tmp/c$n.err"
  rc=$?
  if [ "$rc" = 7 ] && ! no_job; then ok "$label"
  else bad "$label" "exit $rc, jobs [$(ls "$Q")], stdout [$(cat "$tmp/c$n.out")]"; fi
done <<'T'
14|cargo run -- --version|cargo run -- --version writes a job, exit 7
15|cargo test -- --help|cargo test -- --help writes a job, exit 7
T

# 8 and 9 (Time Machine): bare N runs a gated build that falls back at once; 8 creates Q, 9 finds it there.
bare() {
  rm -f "$tmp/tm.log"
  slotenv "$proj" "$path" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_SESSION=s1 \
    "$slot" cargo build >"$tmp/c$1.out" 2>"$tmp/c$1.err"
}
stop_runner
rm -rf "$tmp/run"
bare 8; rc=$?
mode="$(stat -f %Lp "$Q" 2>/dev/null)"
if [ "$rc" = 7 ] && [ "$mode" = 700 ] && [ ! -e "$tmp/tm.log" ]; then
  ok "a gated build that creates Q makes no tmutil call, exit 7, Q is 0700"
else bad "a gated build that creates Q makes no tmutil call, exit 7, Q is 0700" "exit $rc, Q mode [$mode], tm.log [$(cat "$tmp/tm.log" 2>/dev/null)], stderr [$(cat "$tmp/c8.err")]"; fi
bare 9; rc=$?
if [ "$rc" = 7 ] && [ ! -e "$tmp/tm.log" ]; then ok "an existing Q gets no tmutil call, exit 7"
else bad "an existing Q gets no tmutil call, exit 7" "exit $rc, tm.log [$(cat "$tmp/tm.log" 2>/dev/null)]"; fi
exit $fail
