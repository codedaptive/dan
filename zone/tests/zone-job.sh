#!/bin/bash
# zone/tests/zone-job.sh: zone-tool job submit, wait and status (the build queue, #1189), run through zone-tool
# itself against a fake runner this test writes and starts through fake-launchctl. No real runner and no live queue:
# every case has its own scratch repo and queue, and a runner where it needs one, and the cases run side by side.
# zone-tool runs under env -i with a stub PATH, a stub tmutil first on it (zone/docs/TESTING.md), so no case reaches
# the real Time Machine. zone-job-mk.sh checks the make targets, wait-defaults.sh the seconds of --wait.
# ZONE_JOB_RUNNER_DELAY delays fake runners' start, ZONE_JOB_FINISH_DELAY their finishing a job after its child exits
# (seconds; unset or empty, none), to expose races. The EXIT trap prints a case summary on stderr.
# Each row of CASES is one case: its number, what it proves, the runner's mode (- none), the extra environment (ZX),
# the steps, the exit of the last zone-tool call (o), a pattern for that call's last line of output (TK its ticket,
# TICKET any ticket), and a check after.
# Cases 01, 03-06, 08-10, 12-22 and 24-35 are validation group only (R-29: each needs a real zone-tool child, a
# copied git repo and a fake runner or test child) and print a skip line otherwise (CODETEAM_TEST_GROUP=validation
# runs them).
set -u
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES MAKEFILES CODETEAM_ZONE CODETEAM_OWNS DIR \
      GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE CODETEAM_BUILDQ_TICKET CODETEAM_SLOT_HELD
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
# export -n keeps the outer values available to this script without exporting them.
export -n GROUP CODETEAM_TEST_GROUP
here="$(cd "$(dirname "$0")/../.." && pwd)"
ZT="$here/bin/zone-tool"
PY=/opt/homebrew/bin/python3
# /tmp, not TMPDIR: a session's TMPDIR can sit under a team-<x> folder, and a job records the first one of those.
setup() {
tmp="$(mktemp -d /tmp/zone-job.XXXXXX)"
stage="setup"
summary=""
cleanup() {
  local rc=$?
  trap - EXIT
  kill $(jobs -p) $(cat "$tmp"/c*/pids 2>/dev/null) 2>/dev/null
  rm -rf "$tmp"
  printf '%s\n' "${summary:-zone-job: FAIL: no case summary ($stage, exit $rc)}" >&2
  exit "$rc"
}
trap cleanup EXIT
[ -z "${ZONE_JOB_RUNNER_DELAY:-}" ] || printf 'info: fake runners start %s s late (ZONE_JOB_RUNNER_DELAY)\n' "$ZONE_JOB_RUNNER_DELAY"
[ -z "${ZONE_JOB_FINISH_DELAY:-}" ] || printf 'info: fake runners finish jobs %s s late (ZONE_JOB_FINISH_DELAY)\n' "$ZONE_JOB_FINISH_DELAY"
export GIT_CEILING_DIRECTORIES="$tmp"
mkdir -p "$tmp/home" "$tmp/stub"
res="$tmp/results"; mkdir -p "$res"
FAKE="$tmp/fake-runner.py"
# The stub tmutil appends its argv to $TMUTIL_LOG and exits 0: a case that finds the log non-empty saw a tmutil call.
P="$tmp/stub:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
printf '#!/bin/sh\necho "$*" >> "$TMUTIL_LOG"\n' > "$tmp/stub/tmutil"
chmod +x "$tmp/stub/tmutil"
cat > "$FAKE" <<'PY'
# Fake build-queue runner for zone-job.sh, standing in for codeteam-buildq; argv[1] is the mode. run: starts queued
# jobs one at a time and finishes each from its record. claim: as run, its beat stale from the start (a runner that
# claims late). never: a fresh beat, no starts. break: marks each queued job broken. stale: a stale beat, no starts.
# nobeat: a state with no beat, no starts. fifo-hang: one fresh state read through a FIFO, then stale ones; no starts.
# hold-hang: a fresh beat until the case creates hang, then one stale beat (and hung) and no more; no starts.
# The hang modes age the beat by 1000 s to exceed STALE without waiting for real time to pass.
import fcntl, json, os, subprocess, sys, time
from pathlib import Path

mode, q = sys.argv[1], Path(os.environ["CODETEAM_QUEUE_DIR"])
root, tick = q.parent, float(os.environ.get("CODETEAM_BUILDQ_TICK", "1"))
idle_exit = float(os.environ.get("CODETEAM_BUILDQ_IDLE_EXIT", "0"))
q.mkdir(parents=True, exist_ok=True)
lock, deadline = open(q / ".runner.lock", "a"), time.monotonic() + 0.5
while True:   # a client probe (brief LOCK_NB) may hold it for an instant: retry, as bin/codeteam-buildq does
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        break
    except BlockingIOError:
        if time.monotonic() >= deadline:
            sys.exit(0)
        time.sleep(0.02)


def write(path, obj):
    tmp = path.with_name("." + path.name + ".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def update(path, **changes):
    with open(q / ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        job = json.loads(path.read_text())
        job.update(changes)
        write(path, job)
    return job


def start(p):
    job = update(p, state="running", started=time.time(), pid=None)
    env = dict(job["env"], CODETEAM_SLOT_HELD="1", CODETEAM_BUILDQ_TICKET=job["ticket"])
    child = subprocess.Popen([job["tool"], "test", *job["test_flags"], "--", *job["command"]],
                             cwd=job["worktree"], env=env, stdin=subprocess.DEVNULL,
                             stdout=open(q / (job["ticket"] + ".log"), "w"), stderr=subprocess.STDOUT,
                             start_new_session=True)
    update(p, pid=child.pid)
    return p, child


def finish(p, child):
    record = Path(json.loads(p.read_text())["record"])
    rec = json.loads(record.read_text()) if record.exists() else {}
    update(p, state="done", exit=rec.get("exit", child.returncode), result=rec.get("result"),
           finished=time.time(), pid=None)


running, last_busy, beaten, hung = None, time.time(), False, False
if mode == "fifo-hang":
    os.mkfifo(root / "queue-runner.json", 0o600)
while True:
    state = {"pid": os.getpid(), "beat": 0 if mode in ("claim", "stale") else time.time(),
             "budget": 6, "used": 0, "swap": 0.0, "swap_max": 0.9, "swap_hold": False}
    if mode == "nobeat":
        del state["beat"]
    if mode == "fifo-hang":
        try:
            with (root / "queue-runner.json").open("w") as pipe:
                # Compute freshness after the reader arrives, not before the blocking open.
                state["beat"] = time.time() - (1000 if beaten else 0)
                if beaten:
                    (root.parent / "hung").touch()
                json.dump(state, pipe)
        except BrokenPipeError:
            pass
        beaten = True
    elif not hung:
        hung = mode == "hold-hang" and (root.parent / "hang").exists()
        if hung:
            state["beat"] = time.time() - 1000
        write(root / "queue-runner.json", state)
        if hung:
            (root.parent / "hung").touch()
    pending = [p for p in sorted(q.glob("*.json")) if json.loads(p.read_text()).get("state") == "queued"]
    if mode == "break":
        for p in pending:
            update(p, state="broken", reason="fake runner could not start it", finished=time.time())
    elif mode in ("run", "claim"):
        if running is None and pending:
            running = start(pending[0])
        elif running is not None and running[1].poll() is not None:
            time.sleep(float(os.environ.get("ZONE_JOB_FINISH_DELAY") or 0))
            finish(*running)
            running = None
    if running is not None or pending or mode not in ("run", "claim", "break"):
        last_busy = time.time()
    elif idle_exit and time.time() - last_busy >= idle_exit:
        break
    time.sleep(tick)
PY
# No auto maintenance: a detached one would write .git/objects/maintenance.lock while launch copies the template.
mkdir -p "$tmp/template/pkg" && echo a > "$tmp/template/pkg/a.txt" && echo r > "$tmp/template/README" \
  && git -C "$tmp/template" init -q && git -C "$tmp/template" add -A \
  && git -C "$tmp/template" -c user.email=t@t -c user.name=t -c maintenance.auto=false -c gc.auto=0 commit -qm init
}
setup

# zone-tool as a submitter runs it: env -i, a stub PATH, this case's queue and runner. ZX adds variables.
# START_WAIT 120 is a generous budget for a fake runner's first fresh beat (and for case 22's runner to claim its
# job), not a claim on speed: a submit reaches the runner unless it has not beaten fresh within those 120 s, when
# the submitter runs the test itself unless the runner has claimed the job first or a live job holds the worktree. The fallback cases set their own.
zt() {
  env -i PATH="$P" HOME="$tmp/home" TMPDIR="$tmp" GIT_CEILING_DIRECTORIES="$tmp" TMUTIL_LOG="$c/tmutil.log" \
    CODETEAM_QUEUE_DIR="$Q" CODETEAM_BUILDQ="$BQ" CODETEAM_BUILDQ_LAUNCH="$here/zone/tests/fake-launchctl" CODETEAM_BUILDQ_TICK=0.05 CODETEAM_BUILDQ_IDLE_EXIT=1 \
    CODETEAM_BUILDQ_START_WAIT=120 CODETEAM_BUILDQ_STALE=2 CODETEAM_SESSION=S1 $ZX \
    "$PY" "$ZT" "$@"
}
# o: the call a case's exit and last line are read from, stdout to o.out and stderr to o.err, under a hang guard of
# G seconds (300 unless the row sets it): /usr/bin/timeout's exit 124 is one no case expects, so the guard only turns
# a hang into a failure, and a wait with no budget (--wait 0, --max 0) reads the job's outcome however long a loaded
# machine takes. zt is a function, so it and what it reads are exported to the bash that timeout starts.
o() {
  export -f zt
  export P tmp c Q BQ ZX PY ZT here
  /usr/bin/timeout "${G:-300}" /bin/bash -c 'zt "$@"' _ "$@" > "$c/o.out" 2> "$c/o.err"
  rc=$?
}
sub() { zt job submit "$@" > "$c/s.out" 2>&1; tk=$(ticket "$c/s.out"); }   # a submit before o; tk its ticket
# A runner of this case: a wrapper that records its pid and that it started, then runs FAKE in mode $1.
mkbq() {
  printf '#!/bin/sh\necho $$ >> %s\n: > %s\n' "$c/pids" "$c/started" > "$BQ"
  # The delay sleeps in the background so the wrapper's trap stops it when the case kills the wrapper's pid.
  if [ -n "${ZONE_JOB_RUNNER_DELAY:-}" ]; then
    printf '/bin/sleep %q &\nd=$!\ntrap "kill $d 2>/dev/null; exit 143" TERM INT\nwait "$d"\ntrap - TERM INT\n' \
      "$ZONE_JOB_RUNNER_DELAY" >> "$BQ"
  fi
  printf 'export ZONE_JOB_FINISH_DELAY=%q\nexec %s -I %s %s\n' "${ZONE_JOB_FINISH_DELAY:-}" "$PY" "$FAKE" "$1" >> "$BQ"
  chmod +x "$BQ"
}
# Wait for a runner's file event, allowing loaded machines two minutes without delaying a ready event.
wait_file() {
  "$PY" -I -c 'import sys,time; from pathlib import Path
p, deadline = Path(sys.argv[1]), time.monotonic() + 120
while not p.exists():
    if time.monotonic() >= deadline:
        sys.exit(1)
    time.sleep(0.05)
' "$1"
}
start_runner() {  # start in the background, then wait for its first state file (even a stale or beatless one)
  CODETEAM_QUEUE_DIR="$Q" CODETEAM_BUILDQ_TICK=0.05 CODETEAM_BUILDQ_IDLE_EXIT=1 "$BQ" > /dev/null 2>&1 &
  wait_file "$Q/../queue-runner.json"
}
ck()    { local l=$1; shift; if "$@" > /dev/null 2>&1; then echo "ok   $cn $l"; else echo "FAIL $cn $l"; fi >> "$res/$cn"; }
eq()    { if [ "$2" = "$3" ]; then echo "ok   $cn $1"; else echo "FAIL $cn $1: got [$2], want [$3]"; fi >> "$res/$cn"; }
# jx FILE EXPR [ARG...]: EXPR on the JSON at FILE as d (f its path, a the ARGs); exit 0 when it is true. An EXPR that
# returns None (d.update(...), print(...)) writes d back, through a file the *.json glob of the queue never matches.
jx() { "$PY" -I -c 'import hashlib,json,os,pathlib,sys,time; f=sys.argv[1]; d=json.load(open(f)); a=sys.argv[3:]; r=eval(sys.argv[2])
if r is None: pathlib.Path(f + ".t").write_text(json.dumps(d)); os.replace(f + ".t", f)
sys.exit(0 if r is None or r else 1)' "$@"; }
ran1() { [ $(wc -l < "$c/ran") -eq 1 ]; }   # the test command, which appends a line to ran, ran once
mtime() { "$PY" -I -c 'import os,sys; print(os.path.getmtime(sys.argv[1]))' "$1"; }
ticket() {  # the ticket a submit printed, or "none" when its output is not one (so the checks after it fail)
  if grep -Eq '^[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$' "$1"; then cat "$1"; else echo none; fi
}
zr() { zt test "$@" -- sh -c "echo ran >> $c/ran"; }   # zone-tool test of a command that counts its runs
# The fallback cases' test: it copies the job file as the submitter claimed it, prints here, exits $1.
fbrun() { local code=$1; shift; o job submit "$@" -- sh -c "cat $Q/*.json > $c/claimed.json; echo here; exit $code"; }
# The fallback ran the test here with exit $1: stderr says the queue is unavailable, and the job file (with no runner
# at all there may be none) ends done with fallback true, keeping the submitter's env once claimed (Bob Q-18: the
# test's own command reads it while it runs) and emptying it once done (D560).
fb() {
  local code=$1; set -- "$Q"/*.json
  grep -q 'build queue unavailable' "$c/o.err" && grep -qx here "$c/o.out" || return 1
  [ ! -e "$1" ] && [ "$BQ" = /nonexistent ] && return 0
  jx "$1" "d['state'] == 'done' and d['fallback'] is True and d['exit'] == $code and d['env'] == {}" \
    && jx "$c/claimed.json" 'd["state"] == "running" and d["fallback"] is True and d["env"].get("CODETEAM_SESSION") == "S1" and d["env"].get("PATH") == a[0]' "$P"
}
fields() {  # case 01: the ticket alone on stdout, the runner started, the job file with the contract's fields
  [ $(wc -l < "$c/o.out") -eq 1 ] && [ -e "$c/started" ] || return 1
  jx "$Q/$tk.json" '(d["kind"] == "run" and d["class"] == "dev" and d["key"] == "one pkg" and d["command"] == ["true"]
    and d["test_flags"] == ["--key", "one pkg", "--scope", "pkg", "--timeout", "5400"] and d["state"] == "queued"
    and d["session"] == "S1" and d["team"] == "team-x" and os.stat(f).st_mode & 0o777 == 0o600
    and os.path.realpath(d["worktree"]) == os.path.realpath(a[0]) and os.path.realpath(d["tool"]) == os.path.realpath(a[1])
    and d["env"].get("CODETEAM_SESSION") == "S1" and "PATH" in d["env"]
    and os.path.realpath(d["record"]) == os.path.realpath(a[0]) + "/.test-record-" + hashlib.sha256(b"one pkg").hexdigest()[:12] + ".json"
    and os.path.realpath(d["warm_lock"]) == os.path.realpath(a[0] + "/.git/codeteam-warm.lock"))' "$R" "$ZT"
}
validation_only() {  # validation_only WHAT: outside the validation group, write the case's skip line and fail
  [ "${CODETEAM_TEST_GROUP:-unit}" = validation ] && return 0
  echo "skip $cn $1: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation" >> "$res/$cn"
  return 1
}
row() {  # one row of CASES: $1 label, $2 runner mode, $3 ZX, $4 steps, $5 exit, $6 last line pattern, $7 check after
  local tk=none rc=none T='[0-9]{8}-[0-9]{6}-[0-9a-f]{6}' last
  case $cn in 02|07|11) ;; *) validation_only "$1" || return 0 ;; esac
  if [ "$2" = - ]; then BQ=/nonexistent; else mkbq "$2"; fi
  ZX=$3
  eval "$4" > /dev/null 2>&1
  eq "$1: exit" "$rc" "$5"
  last=${6//TICKET/$T}
  [ -z "$6" ] || ck "$1: last line $6" grep -Eq -- "${last//TK/$tk}" <(tail -n 1 "$c/o.out")
  [ -z "$7" ] || ck "$1: $7" eval "$7"
}

# launch adds "<number>:<pid>" for each case to $cases, for the bounded wait on all of them.
cases=""
nums=""
launch() {  # $1 the case's number, then its function: a repo (a copy of the template) and a queue of its own
  (
    cn=$1; c="$tmp/c$1"; R="$c/team-x/repo"; Q="$c/run/queue"; BQ="$c/buildq"; ZX=""
    mkdir -p "$c/team-x" && cp -R "$tmp/template" "$R" && cd "$R" || exit 1
    shift
    "$@"
    kill $(cat "$c/pids" 2>/dev/null) 2>/dev/null
  ) &
  cases="$cases $1:$!"
  nums="$nums $1"
}

stage="cases running"
# STALE=60 (03, 04, 26) keeps a never-starting runner off the stale-runner branch, and zt's START_WAIT the job off
# the run-here fallback, so only the wait's own budget ends it: the job stays queued and the wait expires. Case 04's
# --wait 1 also caps the runner's start, so it starts the runner first and the submit finds it beating.
# Case 22's runner never beats fresh, so its submit waits out zt's 120 s START_WAIT before its fallback finds the job
# claimed: G=600 exceeds that, so the guard never decides the result.
while IFS='~' read -r n label mode zx steps want last post <&3; do
  launch "$n" row "$label" "$mode" "$zx" "$steps" "$want" "$last" "$post"
done 3<<'CASES'
01~submit prints its ticket, writes the job file and starts the runner~never~~o job submit --class dev --key "one pkg" --scope pkg --timeout 5400 -- true; tk=$(ticket $c/o.out)~0~^TICKET$~fields
02~submit of an unknown class~never~~o job submit --class bogus -- true~2~~! ls $Q/*.json
03~job wait on a queued job~never~CODETEAM_BUILDQ_STALE=60~sub -- true; o job wait $tk --max 1~4~^WAITING: zone-tool job wait TK$~grep -Eq '^WAITING: queued, number [0-9]+ in class dev' $c/o.out
04~submit --wait 1 on a queued job names a queued ticket~never~CODETEAM_BUILDQ_STALE=60~start_runner && o job submit --wait 1 -- true~4~^WAITING: zone-tool job wait TICKET$~jx $Q/$(tail -n 1 $c/o.out | cut -d' ' -f5).json 'd["state"] == "queued"'
05~submit --single: an identical queued job answers with its ticket, another command gets its own~never~~sub --single -- true; t1=$tk; sub --single -- true; t2=$tk; o job submit --single -- sh -c 'echo other'~0~^TICKET$~[ $t1 != none ] && [ $t2 = $t1 ] && [ "$(ticket $c/o.out)" != $t1 ] && [ $(ls $Q | grep -c '\.json$') = 2 ]
06~job status: a budget and swap header, no load, a line per queued job; job status <ticket>~never~~sub -- true; zt job status > $c/st.out; o job status $tk~0~^TK dev queued~head -n 1 $c/st.out | grep -Eq '^budget [0-9]+/[0-9]+ swap [0-9.]+/[0-9.]+' && ! head -n 1 $c/st.out | grep -q load && [ $(wc -l < $c/st.out) = 2 ] && grep -Eq "^$tk dev queued .*queued [0-9]+ s" $c/st.out
07~job status with no runner~-~~o job status~0~~[ "$(head -n 1 $c/o.out)" = "runner: not running" ]
08~job wait on a passing run prints its log and record~run~~sub -- sh -c 'echo log-line; exit 0'; o job wait $tk --max 0~0~^zone-test: PASS \(exit 0\); record /.+\.test-record\.json$~grep -qx log-line $c/o.out && [ -f $R/.test-record.json ]
09~job wait on a failing run still exits 0 and prints its log~run~~sub -- sh -c 'echo nope-log; exit 1'; o job wait $tk --max 0~0~^zone-test: FAIL \(exit 1\); record /~grep -qx nope-log $c/o.out
10~job wait on a broken job~break~~sub -- true; o job wait $tk --max 0~3~~grep -q '^BROKEN: .' $c/o.out
11~job wait on an unknown ticket~-~~o job wait 20990101-000000-abcdef --max 1~2~~
12~submit --wait on a passing test~run~~o job submit --wait 0 -- true~0~^zone-test: PASS \(exit 0\); record /~
13~submit --wait, the test exits 1~run~~o job submit --wait 0 -- sh -c 'exit 1'~1~~grep -qF 'zone-test: FAIL (exit 1); record /' $c/o.out
14~submit --wait, the test exits 3: exit 1, never 3~run~~o job submit --wait 0 -- sh -c 'exit 3'~1~~grep -qF 'zone-test: FAIL (exit 3); record /' $c/o.out
15~submit --wait, the test exits 4: exit 1, never 4~run~~o job submit --wait 0 -- sh -c 'exit 4'~1~~grep -qF 'zone-test: FAIL (exit 4); record /' $c/o.out
16~submit --wait on a broken job~break~~o job submit --wait 0 -- true~3~~grep -q '^BROKEN: .' $c/o.out
17~test --cached and submit --cached on unchanged code answer from the record: no run, no job~-~~zr; zr --cached > $c/k.out && o job submit --cached -- sh -c "echo ran >> $c/ran"~0~~cmp -s $c/o.out $c/k.out && ran1 && ! ls $Q/*.json
18~submit --cached --wait answers a PASS record with 0 and a FAIL record with 1~-~~zt test -- true; zt job submit --cached --wait 5 -- true && zt test --key f -- false; o job submit --cached --wait 5 --key f -- false~1~~grep -q 'zone-test: FAIL at .* already recorded' $c/o.out
19~a nested submit (CODETEAM_BUILDQ_TICKET set) runs the test here~never~CODETEAM_BUILDQ_TICKET=20990101-000000-abcdef~o job submit -- sh -c 'echo here; exit 6'~6~~grep -qx here $c/o.out && ! ls $Q/*.json && [ ! -e $c/started ] && [ -f $R/.test-record.json ]
20~no runner: the submitter runs the test here~-~~fbrun 5~5~~fb 5
21~a stale heartbeat: the same fallback~stale~CODETEAM_BUILDQ_START_WAIT=1 CODETEAM_BUILDQ_STALE=1~start_runner && fbrun 7~7~~fb 7
22~a runner that claimed the job runs it; the submitter's fallback does not~claim~CODETEAM_BUILDQ_STALE=1~start_runner && G=600 o job submit --wait 0 -- sh -c "echo x >> $c/ran"~0~~ran1 && jx $Q/*.json 'd["state"] == "done" and d["fallback"] is False'
24~test --scope: a change outside the scope restamps the record, and covered reads it as current~-~~touch pkg/Package.swift; echo a > NOTES.md; zr --cached --key "k pkg" --scope pkg; echo b > NOTES.md; zr --cached --key "k pkg" --scope pkg && o covered~0~~ran1
25~the runner submit starts is nobody's descendant: its parent is init~never~~o job submit -- true~0~~[ "$(ps -o ppid= -p "$(head -n 1 $c/pids)" | tr -d ' ')" = 1 ]
26~job wait on a held job names the hold~never~CODETEAM_BUILDQ_STALE=60~sub -- true; jx $Q/$tk.json 'd.update(hold="warm")'; o job wait $tk --max 1~4~~grep -Eq '^WAITING: queued, number [0-9]+ in class dev, .*, held: warm$' $c/o.out
27~the fallback marks its job started and record_mtime (the record's mtime before the run)~stale~CODETEAM_BUILDQ_START_WAIT=1 CODETEAM_BUILDQ_STALE=1~start_runner && zt test -- true && m=$(mtime $R/.test-record.json) && o job submit -- true~0~~jx $Q/*.json 'd["state"] == "done" and d["fallback"] is True and isinstance(d["started"], float) and abs(d["record_mtime"] - float(a[0])) < 0.001' $m
28~a runner state with no beat: the same fallback, no traceback~nobeat~CODETEAM_BUILDQ_START_WAIT=1 CODETEAM_BUILDQ_STALE=1~start_runner && fbrun 9~9~~fb 9 && ! grep -q Traceback $c/o.err
29~a foreign file in the queue: submit --wait runs the job, status skips the file~run~~mkdir -p $Q && echo '{}' > $Q/x.json && o job submit --wait 0 -- sh -c "echo y >> $c/ran"~0~~ran1 && zt job status > $c/st.out 2> $c/st.err && ! grep -q Traceback $c/st.err && ! grep -q '^x' $c/st.out
30~a runner serving one fresh state, then stale ones through its FIFO: the submit runs the test here~fifo-hang~CODETEAM_BUILDQ_START_WAIT=120 CODETEAM_BUILDQ_STALE=30~fbrun 8 --wait 30~8~~fb 8 && grep -q 'the runner is not responding' $c/o.err && ! grep -q 'the runner is not alive' $c/o.err && [ -e $c/hung ]
31~job wait on a runner that stopped beating~hold-hang~CODETEAM_BUILDQ_START_WAIT=120 CODETEAM_BUILDQ_STALE=30~sub -- true && touch $c/hang && wait_file $c/hung && o job wait $tk --max 5~4~^WAITING: zone-tool job wait TK$~grep -Eq '^WAITING: the runner is not responding \(last beat [0-9]+ s ago\)$' $c/o.out
32~submit --wait auto (a day's shell limit)~run~BASH_DEFAULT_TIMEOUT_MS=86400000~o job submit --wait auto -- true~0~~
33~a submit that creates the queue makes it 0700 with no tmutil call~never~~o job submit -- true~0~~[ "$(/usr/bin/stat -f %Lp $Q)" = 700 ] && [ ! -e $c/tmutil.log ]
34~a submit into an existing queue makes no tmutil call~never~~mkdir -p $Q && o job submit -- true~0~~[ ! -s $c/tmutil.log ]
35~job wait on a job answered from its record says so~never~~sub -- true; jx $Q/$tk.json 'd.update(state="done", exit=0, result="PASS", finished=time.time(), answered=True)'; o job wait $tk --max 0~0~~[ "$(tail -n 1 $c/o.out)" = "zone-test: PASS (exit 0); answered from record $(jx $Q/$tk.json 'print(d["record"])')" ]
CASES
# The cases run side by side, so the longest one sets the bound: case 22, start_runner's 120 s wait_file then its
# 600 s guard, 720 s. Twice that, 1440 s, ends only a case that hangs: each case still running then gets a FAIL line
# in its result, and is killed (its children first) and reaped.
end=$((SECONDS + 1440))
# case_alive PID: PID is a live child of this shell: ps names this shell as its parent and it is not a zombie, so a
# pid the system has reused for another process never counts. $$ is the top shell's pid, the parent of every case.
case_alive() {
  local ppid st
  read -r ppid st <<< "$(/bin/ps -o ppid=,stat= -p "$1" 2>/dev/null)"
  [ "$ppid" = "$$" ] && [ "${st#Z}" = "$st" ]
}
running() { local e; for e in $cases; do case_alive "${e#*:}" && return 0; done; return 1; }
while running && [ "$SECONDS" -lt "$end" ]; do sleep 0.2; done
for e in $cases; do
  case_alive "${e#*:}" || continue
  echo "FAIL ${e%%:*} the case was still running after 1440 s, the bound on all cases; killed" >> "$res/${e%%:*}"
  pkill -P "${e#*:}" 2>/dev/null
  kill "${e#*:}" 2>/dev/null
done
wait

stage="collecting results"
failed=""
for n in $nums; do
  if [ ! -s "$res/$n" ]; then
    echo "FAIL case $n printed no result"
    failed="$failed $n"
    continue
  fi
  cat "$res/$n"
  if grep -q '^FAIL' "$res/$n"; then
    failed="$failed $n"
    tail -n 3 "$tmp/c$n"/*.out "$tmp/c$n"/*.err 2>/dev/null | sed 's/^/      /'
  fi
done
if [ -z "$failed" ]; then summary="zone-job: all $(wc -w <<< "$nums" | tr -d ' ') cases ok"; exit 0; fi
summary="zone-job: FAIL:$failed"
exit 1
