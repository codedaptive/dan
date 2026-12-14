#!/bin/bash
# zone/tests/slot-queue.sh: bin/codeteam-slot waits for the build queue's runner (contract sections 3, 5 and
# 6; settled S-16). buildq-lib's fake runner (never the live one) holds Q/.runner.lock, keeps a heartbeat in
# run/queue-runner.json and grants slot jobs as the test's control file says. codeteam-slot runs from a copy
# in a scratch folder (share's pid_alive and buildq_labels modules in its share/, where the copy looks), so anything it writes
# beside itself lands in the scratch folder.
# Runner starts requested by codeteam-slot go through fake-launchctl, never the live launchd job.
# The checks are numbered 1-7, 10-16 and 18; each one's label (L<n>) and the comment above it say its input and outcome.
# Validation group only (R-29, R-33 item 1), every check: each runs the real codeteam-slot, and most start runner
# processes and wait on them (a 0.5 s grant delay, a 0.3 s START_WAIT, a 1 s slow start in case 3); each poll goes
# through buildq-lib's wait_until, which waits until its event with no time limit, and a plain wait on a process
# waits for it to end; seen_or_exited and start_runner's beat_or_exited carry an exit arm (or the process has
# exited) and the check reads the outcome after. Outside the validation group the file prints one skip line
# per check and sets nothing up. The timings the checks need are inputs: START_WAIT 0.3 s (16), the 0.5 s grant delay (1), and
# STALE 30 s: the fake runner's stale heartbeat is the epoch-old beat 1.0, so checks 10 and 18 see it stale under any
# STALE, while a live heartbeat stays fresh however slow a loaded machine makes the runner's ticks. Setup: buildq-lib.
L1="1 the tool starts after the runner grants the job (not before)"
L2="2 position 2 prints the full message with its place, then the free message, then runs"
L3="3 no runner running: codeteam-slot starts the runner and the build runs"
L4="4 a held warm lock does not hold the build: the tool runs at once"
L5="5 warm_lock is the git dir's lock file, null under CODETEAM_WARMING=1"
L6="6 CODETEAM_JOBS_PER_SLOT sets CARGO_BUILD_JOBS (3), default 4"
L7="7 CODETEAM_BUILDQ=/nonexistent: build queue unavailable, the tool runs, job fallback true"
L10="10 a job the runner already granted is not re-marked fallback; the tool runs, exit 7"
L11="11 unwritable Q: build queue unavailable, the tool runs, exit 7, no job file"
L12="12 /usr/bin/python3 runs a gated build (exit 7, a slot job) and the file parses at (3, 9)"
L13="13 no run/slots folder is created"
L14="14 hold warm: the warm message once, then the start message, then the tool runs"
L15="15 the runner the build started has ppid 1 and survives a kill of the build's tree"
L16="16 a fallback claim on a runner that never came alive keeps the job's env {}"
L18="18 a fallback claim after a stale heartbeat keeps the job's env {}"
# R-29, R-33 item 1: real codeteam-slot and runner processes are shell drives, validation; rule 11: a unit test
# spawns no real process and waits on no clock.
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  for l in "$L1" "$L2" "$L3" "$L4" "$L5" "$L6" "$L7" "$L10" "$L11" "$L12" "$L13" "$L14" "$L15" "$L16" "$L18"; do
    echo "skip $l: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/slot-queue.sh"
  done
  echo "slot-queue: all 15 checks skipped: validation group only (R-29)" >&2
  exit 0
fi
. "$(dirname "$0")/buildq-lib"
path="$tmp/stub:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
trap fake_cleanup EXIT
write_pylib </dev/null
fake_runners
proj="$tmp/team-x/proj"
mkdir -p "$proj" "$tmp/bin"
git -C "$proj" init -q
gitdir="$(git -C "$proj" rev-parse --path-format=absolute --git-dir)"
tm_stub "$tmp/stub"
# The tool stand-in: its pid, the session flag, the jobs count, and its start time (epoch, from python).
printf '#!/bin/sh\necho "pid=$$"\necho "held=${CODETEAM_SLOT_HELD:-unset}"\necho "jobs=${CARGO_BUILD_JOBS:-unset}"\necho "t=$(%s -c "import time; print(time.time())")"\nexit 7\n' "$py" > "$tmp/stub/cargo"
chmod +x "$tmp/stub/cargo"
slot="$tmp/bin/codeteam-slot"
cp "$here/bin/codeteam-slot" "$slot"
ln -s "$here/lib" "$tmp/lib"
chmod +x "$slot"
mkdir -p "$tmp/share"
cp "$here/share/codeteam_pid_alive.py" "$here/share/codeteam_buildq_labels.py" "$tmp/share/"
# A gated call execs buildq/slot/run_tool.py beside the client once its job is running; it finds bin/ and share/ from
# its resolved path, so a link to this checkout's buildq package is enough.
ln -s "$here/bin/buildq" "$tmp/bin/buildq"

# in_dir OUT ERR DIR CMD...: runs CMD in DIR with output in OUT and ERR; returns CMD's exit.
in_dir() {
  local out=$1 err=$2 dir=$3
  shift 3
  (cd "$dir" && exec "$@") >"$out" 2>"$err"
}
ENVBASE="PATH=$path HOME=$HOME GIT_CEILING_DIRECTORIES=$tmp CODETEAM_QUEUE_DIR=$Q CODETEAM_BUILDQ_LAUNCH=$here/zone/tests/fake-launchctl CODETEAM_BUILDQ=$tmp/fake/runner CODETEAM_BUILDQ_TICK=0.05 CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_BUILDQ_STALE=30 FAKE_CTL=$tmp/fake/ctl FAKE_PIDS=$tmp/fake/pids FAKE_MARK=$tmp/fake/mark"
# run N [VAR=VALUE...]: codeteam-slot cargo build in the worktree, output in c<N>.out and c<N>.err;
# rc is its exit and jf the newest job file after it.
run() {
  local n=$1
  shift
  in_dir "$tmp/c$n.out" "$tmp/c$n.err" "$proj" env -i $ENVBASE "$@" "$slot" cargo build
  rc=$?
  jf="$(newest_job)"
}
# ran N: the tool ran in run N (its pid line).
ran() { grep -q '^pid=' "$tmp/c$1.out"; }
# seen_or_exited PID COND...: COND holds, or PID has exited.
seen_or_exited() {
  local p=$1
  shift
  "$@" || exited "$p"
}
# held N COND...: run N in the background, wait for COND or for the run to exit (a run that falls back, say on a
# heartbeat older than STALE, runs the tool and exits without printing COND, and the check then fails on its stderr),
# wait 0.3 s more so a repeated message would show (check 14 counts the warm message), then grant every job and wait
# for the run.
held() {
  local n=$1 b
  shift
  in_dir "$tmp/c$n.out" "$tmp/c$n.err" "$proj" env -i $ENVBASE CODETEAM_SESSION=s1 "$slot" cargo build &
  b=$!
  wait_until seen_or_exited "$b" "$@"
  sleep 0.3
  set_ctl '{"hold":[],"delay":0}'
  wait "$b"
  rc=$?
  jf="$(newest_job)"
}
# fallback N LABEL WANT_ENV VAR=VALUE...: run N falls back: exit 7, "build queue unavailable", the tool runs, and the
# job ends done (the slot records the tool's end) with fallback true (and env {} when WANT_ENV is yes).
fallback() {
  local n=$1 label=$2 want_env=$3
  shift 3
  local state fb env
  run "$n" CODETEAM_SESSION=s1 "$@"
  { read -r state; read -r fb; read -r env; } <<< "$(job_fields "$jf" state fallback env)"
  if [ "$rc" = 7 ] && grep -q 'build queue unavailable' "$tmp/c$n.err" && ran "$n" \
     && [ "$state" = '"done"' ] && [ "$fb" = true ] \
     && { [ "$want_env" = no ] || [ "$env" = '{}' ]; }; then ok "$label"
  else bad "$label" "exit $rc, stderr [$(cat "$tmp/c$n.err")], job [$jf] state $state fallback $fb env $env"; fi
}

# 7. CODETEAM_BUILDQ=/nonexistent: no runner comes alive, so the build falls back.
fallback 7 "$L7" no CODETEAM_BUILDQ=/nonexistent

# 11. Q unwritable: no job file, the tool runs.
before="$(ls "$Q" | wc -l | tr -d ' ')"
chmod 500 "$Q"
run 11 CODETEAM_SESSION=s1
after="$(ls "$Q" | wc -l | tr -d ' ')"
chmod 700 "$Q"
if [ "$rc" = 7 ] && grep -q 'build queue unavailable' "$tmp/c11.err" && ran 11 && [ "$before" = "$after" ]; then
  ok "$L11"
else bad "$L11" "exit $rc, stderr [$(cat "$tmp/c11.err")], files before $before after $after"; fi

# 1. The grant: a delayed grant; the tool starts after the job's started, and the job waited the 0.5 s delay.
start_runner '{"hold":[],"delay":0.5}'
run 1 CODETEAM_SESSION=s1
t_tool="$(sed -n 's/^t=//p' "$tmp/c1.out")"
{ read -r started; read -r submitted; } <<< "$(job_fields "$jf" started submitted)"
if [ "$rc" = 7 ] && [ -n "$jf" ] && [ -n "$t_tool" ] && "$py" -I -c 'import sys
t, s, b = map(float, sys.argv[1:4])
sys.exit(0 if t >= s and s - b >= 0.4 else 1)' "$t_tool" "$started" "$submitted" 2>/dev/null; then ok "$L1"
else bad "$L1" "exit $rc, tool t [$t_tool], started $started, submitted $submitted"; fi

# 2. A job at position 2 waits behind a held job.
set_ctl '{"hold":["*"],"delay":0}'
printf '%s' '{"ticket":"seeded-a","kind":"slot","class":"dev","state":"queued","submitted":1,"pid":1,"team":"team-y","session":null,"worktree":null,"tool":"cargo","command":["cargo","build"],"key":"slot cargo","env":{},"record":null,"test_flags":[],"warm_lock":null,"reason":null,"cost":1,"exit":null,"result":null,"record_mtime":null,"finished":null,"started":null,"estimated_start":null,"position":1,"fallback":false}' > "$Q/seeded-a.json"
held 2 grep -qs 'queue is full' "$tmp/c2.err"
if [ "$rc" = 7 ] && grep -q 'The build queue is full.*number 2' "$tmp/c2.err" \
   && grep -q 'A build share is free. Starting.' "$tmp/c2.err" && ran 2; then ok "$L2"
else bad "$L2" "exit $rc, stderr [$(cat "$tmp/c2.err")]"; fi
rm -f "$Q/seeded-a.json"    # the later checks read only the job files their own runs wrote

# 3. No runner running: codeteam-slot starts the slow CODETEAM_BUILDQ wrapper. CODETEAM_BUILDQ_START_WAIT=120 gives
# that runner time to start under load (ensure_runner returns when it sees the runner's lock), then the build runs.
stop_runner
: > "$tmp/fake/mark"
in_dir "$tmp/c3.out" "$tmp/c3.err" "$proj" env -i $ENVBASE CODETEAM_BUILDQ="$tmp/fake/slow" CODETEAM_BUILDQ_START_WAIT=120 "$slot" cargo build; rc=$?
if [ "$rc" = 7 ] && grep -q '^started$' "$tmp/fake/mark" && ran 3; then ok "$L3"
else bad "$L3" "exit $rc, mark [$(cat "$tmp/fake/mark" 2>/dev/null)], stderr [$(cat "$tmp/c3.err")]"; fi

# 4. A held warm lock does not hold the build. The holder keeps the lock until it is killed after check 5.
stop_runner
start_runner '{"hold":[],"delay":0}'
: > "$gitdir/codeteam-warm.lock"
"$py" -I -c 'import fcntl, sys, time
f = open(sys.argv[1], "a+")
fcntl.flock(f, fcntl.LOCK_EX)
print("held", flush=True)
time.sleep(600)' "$gitdir/codeteam-warm.lock" >"$tmp/holder.out" 2>&1 &
echo $! > "$tmp/fake/holder"
wait_until grep -qs '^held' "$tmp/holder.out"
run 4
if [ "$rc" = 7 ] && ran 4; then ok "$L4"
else bad "$L4" "exit $rc, stdout [$(cat "$tmp/c4.out")], stderr [$(cat "$tmp/c4.err")]"; fi

# 5. warm_lock: the git dir's lock file (run 4's job), null when CODETEAM_WARMING=1.
got="$(job_field "$jf" warm_lock)"
run 5 CODETEAM_WARMING=1
if [ "$got" = "\"$gitdir/codeteam-warm.lock\"" ] && [ "$(job_field "$jf" warm_lock)" = null ]; then ok "$L5"
else bad "$L5" "warm_lock [$got], warming job [$(job_field "$jf" warm_lock)]"; fi
kill "$(cat "$tmp/fake/holder")" 2>/dev/null
wait "$(cat "$tmp/fake/holder")" 2>/dev/null
rm -f "$gitdir/codeteam-warm.lock"

# 6. CODETEAM_JOBS_PER_SLOT sets CARGO_BUILD_JOBS.
run 6 CODETEAM_JOBS_PER_SLOT=3
run 6b
three="$(sed -n 's/^jobs=//p' "$tmp/c6.out")" four="$(sed -n 's/^jobs=//p' "$tmp/c6b.out")"
if [ "$three" = 3 ] && [ "$four" = 4 ]; then ok "$L6"; else bad "$L6" "jobs [$three] and [$four]"; fi

# 10. Compare-and-swap: the runner grants the job, then its heartbeat goes stale.
stop_runner
start_runner '{"hold":[],"delay":0,"stale_after_flip":true}'
run 10 CODETEAM_SESSION=s1
{ read -r state; read -r fb; } <<< "$(job_fields "$jf" state fallback)"
if [ "$rc" = 7 ] && ran 10 && [ "$state" = '"done"' ] && [ "$fb" != true ]; then ok "$L10"
else bad "$L10" "exit $rc, job [$jf] fallback $fb, stderr [$(cat "$tmp/c10.err")]"; fi
stop_runner

# 12. Python 3.9: the copy runs under /usr/bin/python3, and the file parses at feature_version (3, 9).
start_runner '{"hold":[],"delay":0}'
in_dir "$tmp/c12.out" "$tmp/c12.err" "$proj" env -i $ENVBASE /usr/bin/python3 "$slot" cargo build; rc=$?
jf="$(newest_job)"
parse="$(/usr/bin/python3 -c 'import ast, sys
ast.parse(open(sys.argv[1]).read(), feature_version=(3, 9))
print("parsed")' "$here/bin/codeteam-slot" 2>&1)"
if [ "$rc" = 7 ] && ran 12 && [ -n "$jf" ] && [ "$parse" = parsed ]; then ok "$L12"
else bad "$L12" "exit $rc, job [$jf], parse [$parse], stderr [$(cat "$tmp/c12.err")]"; fi

# 14. A job held for the warm (the fake sets its hold to "warm").
stop_runner
start_runner '{"hold":["*"],"warm":true}'
held 14 grep -qs 'still being warmed' "$tmp/c14.err"
if [ "$rc" = 7 ] && [ "$(grep -c 'still being warmed' "$tmp/c14.err")" = 1 ] \
   && grep -q 'A build share is free. Starting.' "$tmp/c14.err" && ran 14; then ok "$L14"
else bad "$L14" "exit $rc, stderr [$(cat "$tmp/c14.err")]"; fi

# 15. The runner codeteam-slot starts is not the build's descendant. The tool is a long sleep with the tool's pid.
stop_runner
mkdir -p "$tmp/stub2"
printf '#!/bin/sh\necho "pid=$$"\nexec sleep 600\n' > "$tmp/stub2/cargo"
chmod +x "$tmp/stub2/cargo"
tm_stub "$tmp/stub2"
set_ctl '{"hold":[],"delay":0}'
: > "$tmp/fake/pids"
(cd "$proj" && exec env -i $ENVBASE CODETEAM_BUILDQ_START_WAIT=120 PATH="$tmp/stub2:$path" "$slot" cargo build) >"$tmp/c15.out" 2>"$tmp/c15.err" &
b15=$!
# Wait for the tool's pid line and the fake runner's pid.
c15_up() { ran 15 && [ -s "$tmp/fake/pids" ]; }
wait_until c15_up
tool_pid="$(sed -n 's/^pid=//p' "$tmp/c15.out")"
rpid="$(head -n 1 "$tmp/fake/pids")"
ppid="$(ps -o ppid= -p "$rpid" 2>/dev/null | tr -d ' ')"
pkill -P "$tool_pid" 2>/dev/null
kill "$tool_pid" 2>/dev/null
wait "$b15" 2>/dev/null
sleep 0.3
if [ -n "$tool_pid" ] && [ -n "$rpid" ] && [ "$ppid" = 1 ] && kill -0 "$rpid" 2>/dev/null; then ok "$L15"
else bad "$L15" "tool $tool_pid, runner [$rpid], runner ppid [$ppid], alive $(kill -0 "${rpid:-0}" 2>&1 && echo yes || echo no)"; fi

# 16. Bob Q-18, env: the runner never came alive, the fallback claims the job: the job keeps env {}.
stop_runner
fallback 16 "$L16" yes CODETEAM_BUILDQ="$tmp/fake/dead"

# 18. Bob Q-18, env: a stale heartbeat, the fallback claims the job: the job keeps env {}.
stop_runner
start_runner '{"hold":["*"],"beat":"stale"}'
fallback 18 "$L18" yes
stop_runner

# 13. No run before this (the fallback runs in 7, 16 and 18, the unwritable-queue run in 11) creates run/slots.
if [ ! -e "$tmp/run/slots" ]; then ok "$L13"
else bad "$L13" "$tmp/run/slots exists"; fi
exit $fail
