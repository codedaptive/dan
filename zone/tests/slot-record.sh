#!/bin/bash
# zone/tests/slot-record.sh: bin/codeteam-slot submits a slot job (kind "slot", class "dev") to the build
# queue. The job file is the record the deck reads: its pid is the slot parent of cargo, its worktree, team and
# session come from the build's folder and CODETEAM_SESSION. Setup: buildq-lib.
# Validation group only (R-29, R-33 item 1), every check: each runs the real codeteam-slot. Checks 1-3 also start a
# fresh queue and buildq-lib's fake runner, which grants the job on its first tick, and poll until it does; 15-18 run
# run_tool.py and real child processes, and 18 runs zone-tool. Any runner start requested by codeteam-slot goes
# through fake-launchctl, never the live launchd job. Outside the validation group the file prints one skip line per
# check and sets nothing up; run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/slot-record.sh.
#  1. A gated `cargo build` from a team-x worktree writes Q/<ticket>.json: kind "slot", class "dev", pid
#     the tool's parent, team "team-x", session "s1", worktree the git top level, tool "cargo", command
#     ["cargo","build"], key "slot cargo", env {} (written at submit, and kept once the fake runner grants
#     the job), file mode 0600. The tool runs once, with exit 7, and the job ends done with exit 7.
#  2. CODETEAM_SESSION unset: session null.
#  3. A gated build from a folder outside any git repo: worktree and team null. Exit 7.
#  6. CODETEAM_SLOT_HELD=1 on a gated build: no job file, exit 7, the tool sees CODETEAM_SLOT_HELD.
#  7. CODETEAM_BUILDQ_TICKET=x on a gated build: no job file, exit 7, the tool runs.
#  8. Time Machine: a gated build that creates Q (no Q before) makes no tmutil call, and Q is created 0700.
# 10. `cargo clippy --version` runs, writes no job file and exits 7.
# 11. `cargo build --help` runs, writes no job file and exits 7.
# 12. `cargo check -V` runs, writes no job file and exits 7.
# 14. `cargo run -- --version` writes a job file and exits 7.
# 15-17. A gated build records exit 0, exit 7 or SIGTERM and ends the same way as the tool.
# 18. `zone-tool job wait` prints exit 0 for the clean job and exits 0.
# Checks 6-8, 10-12 and 14-18 run with no runner (CODETEAM_BUILDQ=/nonexistent): 6, 7 and 10 to 12 guard that a call
# which needs no turn writes no job, since an unexpected submission falls back at once but leaves a job file; in 8
# the build falls back at once, and only Q's creation is under test; 14 must leave a job file.
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  for l in "1 gated cargo build writes a slot job file and exits 7" "2 CODETEAM_SESSION unset: session is null" \
           "3 cwd outside git: worktree and team null, exit 7" \
           "6 CODETEAM_SLOT_HELD=1 passes straight through: no job, exit 7" \
           "7 CODETEAM_BUILDQ_TICKET set passes straight through: no job, exit 7" \
           "8 a gated build that creates Q makes no tmutil call, exit 7, Q is 0700" \
           "10 cargo clippy --version runs without a job, exit 7" "11 cargo build --help runs without a job, exit 7" \
           "12 cargo check -V runs without a job, exit 7" "14 cargo run -- --version writes a job, exit 7" \
           "15 fallback slot records exit 0" "16 fallback slot records exit 7" "17 fallback slot records SIGTERM" \
           "18 job wait reports the clean slot exit"; do
    echo "skip $l: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/slot-record.sh"
  done
  echo "slot-record: all 14 checks skipped: validation group only (R-29)" >&2
  exit 0
fi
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
# The tool stand-in: prints its pid and parent, the session-held flag, the ticket, then exits 7.
printf '#!/bin/sh\necho "pid=$$"\necho "ppid=$PPID"\necho "held=${CODETEAM_SLOT_HELD:-unset}"\necho "ticket=${CODETEAM_BUILDQ_TICKET:-unset}"\nexit 7\n' > "$tmp/stub/cargo"
chmod +x "$tmp/stub/cargo"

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

# gated N LABEL DIR PATH WANT VAR=VALUE...: case N's run from DIR in a fresh queue with the fake runner; ok when it
# exits 7 and its job file has each KEY=JSON line of WANT (case 1 also: pid the tool's parent, one run, mode 0600).
gated() {
  local n=$1 label=$2 dir=$3 p=$4 want=$5 rc jf kv got i=0 keys=() vals=() wrong=""
  shift 5
  fresh_q
  start_runner '{}'
  slotenv "$dir" "$p" "$@" "$slot" cargo build >"$tmp/c$n.out" 2>"$tmp/c$n.err"
  rc=$?
  jf="$(newest_job)"
  if [ "$n" = 1 ]; then
    want="$want
pid=$(sed -n 's/^ppid=//p' "$tmp/c1.out")"
    [ "$(grep -c '^pid=' "$tmp/c1.out")" = 1 ] || wrong="$wrong tool-runs=$(grep -c '^pid=' "$tmp/c1.out")"
    [ "$(stat -f %Lp "$jf" 2>/dev/null)" = 600 ] || wrong="$wrong mode=$(stat -f %Lp "$jf" 2>/dev/null)"
  fi
  while IFS= read -r kv; do
    keys+=("${kv%%=*}")
    vals+=("${kv#*=}")
  done <<< "$want"
  while IFS= read -r got; do
    [ "$got" = "${vals[$i]}" ] || wrong="$wrong ${keys[$i]}=$got"
    i=$((i + 1))
  done <<< "$(job_fields "$jf" "${keys[@]}")"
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
env={}
state="done"
exit=7' CODETEAM_SESSION=s1
gated 2 "CODETEAM_SESSION unset: session is null" "$proj" "$path" "session=null"
gated 3 "cwd outside git: worktree and team null, exit 7" "$plain" "$path" $'worktree=null\nteam=null' CODETEAM_SESSION=s1

# 6, 7, 10-12: no runner; the call writes no job file, exits 7, and (when WANT is set) its output has the line WANT.
# N|VAR=VALUE|ARGS|WANT|LABEL
while IFS='|' read -r n var args want label; do
  fresh_q
  slotenv "$proj" "$path" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_SESSION=s1 $var "$slot" $args >"$tmp/c$n.out" 2>"$tmp/c$n.err"
  rc=$?
  if [ "$rc" = 7 ] && no_job && { [ -z "$want" ] || grep -q "$want" "$tmp/c$n.out"; }; then ok "$label"
  else bad "$label" "exit $rc, jobs [$(ls "$Q")], stdout [$(cat "$tmp/c$n.out")]"; fi
done <<'T'
6|CODETEAM_SLOT_HELD=1|cargo build|^held=1$|CODETEAM_SLOT_HELD=1 passes straight through: no job, exit 7
7|CODETEAM_BUILDQ_TICKET=x|cargo build|^ticket=x$|CODETEAM_BUILDQ_TICKET set passes straight through: no job, exit 7
10||cargo clippy --version|^pid=|cargo clippy --version runs without a job, exit 7
11||cargo build --help|^pid=|cargo build --help runs without a job, exit 7
12||cargo check -V|^pid=|cargo check -V runs without a job, exit 7
T

# 14: flags after -- belong to the program; the call stays gated and leaves a job on fallback.
while IFS='|' read -r n args label; do
  fresh_q
  slotenv "$proj" "$path" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_SESSION=s1 \
    "$slot" $args >"$tmp/c$n.out" 2>"$tmp/c$n.err"
  rc=$?
  if [ "$rc" = 7 ] && ! no_job; then ok "$label"
  else bad "$label" "exit $rc, jobs [$(ls "$Q")], stdout [$(cat "$tmp/c$n.out")]"; fi
done <<'T'
14|cargo run -- --version|cargo run -- --version writes a job, exit 7
T

# 8 (Time Machine): bare N runs a gated build that falls back at once and creates Q.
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

# A fallback slot records the tool's outcome and propagates its status to its caller.
while IFS='|' read -r n action status code reason label; do
  fresh_q
  printf '#!/bin/sh\n%s\n' "$action" > "$tmp/stub/cargo"
  slotenv "$proj" "$path" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_SESSION=s1 \
    "$slot" cargo build >"$tmp/c$n.out" 2>"$tmp/c$n.err"
  rc=$?
  jf="$(newest_job)"
  { read -r state; read -r actual_exit; read -r actual_reason; } <<< "$(job_fields "$jf" state exit exit_reason)"
  if [ "$rc" = "$status" ] && [ "$state" = '"done"' ] && [ "$actual_exit" = "$code" ] && [ "$actual_reason" = "$reason" ]; then
    ok "$label"
  else bad "$label" "slot exit $rc, state $state, exit $actual_exit, exit_reason $actual_reason"; fi
  if [ "$n" = 15 ]; then
    ticket="${jf##*/}"; ticket="${ticket%.json}"
    slotenv "$proj" "$path" CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 \
      "$here/bin/zone-tool" job wait "$ticket" --max 1 >"$tmp/c18.out" 2>"$tmp/c18.err"
    wait_rc=$?
    if [ "$wait_rc" = 0 ] && grep -Fq '(exit 0)' "$tmp/c18.out"; then
      ok "job wait reports the clean slot exit"
    else bad "job wait reports the clean slot exit" "exit $wait_rc, stdout [$(cat "$tmp/c18.out")], stderr [$(cat "$tmp/c18.err")]"; fi
  fi
done <<'T'
15|exit 0|0|0|null|fallback slot records exit 0
16|exit 7|7|7|null|fallback slot records exit 7
17|kill -TERM $$|143|-15|"killed by SIGTERM"|fallback slot records SIGTERM
T
exit $fail
