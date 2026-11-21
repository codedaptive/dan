#!/bin/bash
# zone/tests/zone-job-mk.sh: zone.mk's zone-test-one submits to the build queue (#1189), run through make, with the
# real zone.mk and this checkout's zone-tool, against a fake runner this test writes, started through
# fake-launchctl (zone-job.sh checks the verbs themselves). Each case has its own scratch repo, queue and runner,
# and the cases run side by side. No real runner, no live queue; a stub tmutil first on the PATH
# (zone/docs/TESTING.md), so no case reaches the real Time Machine. ZONE_MK may name another zone.mk to check.
# Each row of CASES: its number, the runner's mode, the test command, ZONE_JOB_WAIT (default: not given, so auto
# with no shell limit set), make's exit, and the summary line make prints. Case 01 also reads the job file: class
# dev, and done when make returns. With ZONE_JOB_WAIT=0, make waits for the job with no budget of its own, under
# the hang guard; with 1 on a runner that never starts, it fails with zone-tool's exit 4 and the wait command.
set -u
# Validation only (R-29): every case runs real nested make and zone-tool commands.
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  echo "skip zone-job-mk.sh: every case runs real nested make and zone-tool commands: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/zone-job-mk.sh"
  exit 0
fi
unset MAKEFLAGS MFLAGS MAKELEVEL MAKEOVERRIDES MAKEFILES CODETEAM_ZONE CODETEAM_OWNS DIR \
      GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE ZONE ZONE_ROOT ZONE_TOOL ZONE_TEST ZONE_TEST_FLAGS \
      CODETEAM_BUILDQ_TICKET CODETEAM_SLOT_HELD
# Stage 2 (v5.2) sets GROUP and CODETEAM_TEST_GROUP: children must not inherit them or their record keys change.
# export -n keeps the outer values available to this script without exporting them.
export -n GROUP CODETEAM_TEST_GROUP
here="$(cd "$(dirname "$0")/../.." && pwd)"
ZONE_MK="${ZONE_MK:-$here/zone/zone.mk}"
PY=/opt/homebrew/bin/python3
setup() {
tmp="$(mktemp -d /tmp/zone-job-mk.XXXXXX)"
trap 'kill $(jobs -p) $(cat "$tmp"/c*/pids 2>/dev/null) 2>/dev/null; rm -rf "$tmp"' EXIT
export GIT_CEILING_DIRECTORIES="$tmp"
mkdir -p "$tmp/home" "$tmp/stub"
res="$tmp/results"; mkdir -p "$res"
FAKE="$tmp/fake-runner.py"
# The stub tmutil, first on the PATH of every make and zone-tool call, appends its argv to $TMUTIL_LOG and exits 0.
P="$tmp/stub:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
printf '#!/bin/sh\necho "$*" >> "$TMUTIL_LOG"\n' > "$tmp/stub/tmutil"
chmod +x "$tmp/stub/tmutil"
cat > "$FAKE" <<'PY'
# Fake build-queue runner for zone-job-mk.sh. argv[1]: run (starts queued run jobs, one at a time, and finishes each
# from its record) or never (a fresh heartbeat and no starts).
import fcntl, json, os, subprocess, sys, time
from pathlib import Path

mode, q = sys.argv[1], Path(os.environ["CODETEAM_QUEUE_DIR"])
tick, idle_exit = float(os.environ.get("CODETEAM_BUILDQ_TICK", "1")), float(os.environ.get("CODETEAM_BUILDQ_IDLE_EXIT", "0"))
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


running, last_busy = None, time.time()
while True:
    write(q.parent / "queue-runner.json", {"pid": os.getpid(), "beat": time.time(), "budget": 6, "used": 0,
                                           "swap": 0.0, "swap_max": 0.9, "swap_hold": False})
    pending = [p for p in sorted(q.glob("*.json")) if json.loads(p.read_text()).get("state") == "queued"]
    if mode == "run" and running is None and pending:
        job = update(pending[0], state="running", started=time.time(), pid=None)
        child = subprocess.Popen([job["tool"], "test", *job["test_flags"], "--", *job["command"]],
                                 cwd=job["worktree"], stdin=subprocess.DEVNULL, start_new_session=True,
                                 env=dict(job["env"], CODETEAM_SLOT_HELD="1", CODETEAM_BUILDQ_TICKET=job["ticket"]),
                                 stdout=open(q / (job["ticket"] + ".log"), "w"), stderr=subprocess.STDOUT)
        running = pending[0], child
        update(pending[0], pid=child.pid)
    elif mode == "run" and running is not None and running[1].poll() is not None:
        record = Path(json.loads(running[0].read_text())["record"])
        rec = json.loads(record.read_text()) if record.exists() else {}
        update(running[0], state="done", exit=rec.get("exit", running[1].returncode), result=rec.get("result"),
               finished=time.time(), pid=None)
        running = None
    if running is not None or pending or mode == "never":
        last_busy = time.time()
    elif idle_exit and time.time() - last_busy >= idle_exit:
        break
    time.sleep(tick)
PY
# Auto-maintenance and gc are off in the template: a commit's detached auto-maintenance would race the cases' cp -R of its .git.
mkdir -p "$tmp/template/pkg" && echo a > "$tmp/template/pkg/a.txt" \
  && git -C "$tmp/template" init -q \
  && git -C "$tmp/template" config maintenance.auto false && git -C "$tmp/template" config gc.auto 0 \
  && git -C "$tmp/template" add -A \
  && git -C "$tmp/template" -c user.email=t@t -c user.name=t commit -qm init
}
setup

# make in this case's repo, through zone.mk, with this checkout's zone-tool and the case's queue and runner.
mk() {
  env -i PATH="$P" HOME="$tmp/home" TMPDIR="$tmp" GIT_CEILING_DIRECTORIES="$tmp" MAKEFILES="$ZONE_MK" TMUTIL_LOG="$c/tmutil.log" \
    CODETEAM_HOME="$here" CODETEAM_ZONE=pkg CODETEAM_QUEUE_DIR="$Q" CODETEAM_BUILDQ="$BQ" CODETEAM_BUILDQ_LAUNCH="$here/zone/tests/fake-launchctl" \
    CODETEAM_BUILDQ_TICK=0.05 CODETEAM_BUILDQ_IDLE_EXIT=1 CODETEAM_BUILDQ_START_WAIT=10 CODETEAM_BUILDQ_STALE=2 \
    /usr/bin/make --no-print-directory -C "$R" "$@"
}
# Hang guard: mk under /usr/bin/timeout 600 s, far above one make run plus the submit's 10 s START_WAIT, so the guard
# only turns a hang into a failure: its exit 124 is one no case expects. mk is a function, so it and what it reads
# are exported to the bash that timeout starts.
mkg() {
  export -f mk
  export P tmp c Q BQ R ZONE_MK here
  /usr/bin/timeout 600 /bin/bash -c 'mk "$@"' _ "$@"
}
ck() { local l=$1; shift; if "$@" 2>/dev/null; then echo "ok   $cn $l"; else echo "FAIL $cn $l"; fi >> "$res/$cn"; }
jf() { "$PY" -I -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$1" "$2"; }

run_case() {  # one row of CASES: $1 runner mode, $2 test command, $3 ZONE_JOB_WAIT, $4 make's exit, $5 summary pattern
  printf '#!/bin/sh\necho $$ >> %s\nexec %s -I %s %s\n' "$c/pids" "$PY" "$FAKE" "$1" > "$BQ"
  chmod +x "$BQ"
  mkg zone-test-one DIR=pkg "ZONE_TEST_ONE_CMD=$2" ${3:+"ZONE_JOB_WAIT=$3"} > "$c/m.out" 2>&1
  local rc=$? want=$4
  if [ "$want" = 0 ]; then ck "make exit 0, got $rc" [ "$rc" = 0 ]
  else ck "make fails with zone-tool's exit $want (Error $want), got $rc" eval '[ "$rc" != 0 ] && grep -q "Error $want" "$c/m.out"'; fi
  ck "make prints $5" grep -Eq "$5" "$c/m.out"
  [ "$cn" = 01 ] || return 0
  set -- "$Q"/*.json
  ck "one job, class dev, done when make returns" [ "$(jf "$1" class) $(jf "$1" state)" = "dev done" ]
}

# launch adds "<number>:<pid>" for each case to $cases, for the bounded wait on all of them.
cases=""
launch() {  # $1 the case's number, then its row: a repo (a copy of the template), a queue and a runner of its own
  (
    cn=$1; c="$tmp/c$1"; R="$c/team-x/repo"; Q="$c/run/queue"; BQ="$c/buildq"
    mkdir -p "$c/team-x" && cp -R "$tmp/template" "$R" && cd "$R" || exit 1
    shift
    run_case "$@"
    kill $(cat "$c/pids" 2>/dev/null) 2>/dev/null
  ) &
  cases="$cases $1:$!"
}
while IFS='|' read -r n mode command wait want summary <&3; do
  launch "$n" "$mode" "$command" "$wait" "$want" "$summary"
done 3<<'CASES'
01|run|true|0|0|^zone-test: PASS \(exit 0\)
04|never|true|1|4|WAITING: zone-tool job wait [0-9]{8}-[0-9]{6}-[0-9a-f]{6}$
05|run|false|0|1|^zone-test: FAIL \(exit 1\)
06|run|true||0|^zone-test: PASS \(exit 0\)
CASES
# The cases run side by side, so the longest one sets the bound: one make run under mkg's 600 s guard. Twice that,
# 1200 s, ends only a case that hangs: each case still running then gets a FAIL line in its result, and is killed
# (its children first) and reaped.
end=$((SECONDS + 1200))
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
  echo "FAIL ${e%%:*} the case was still running after 1200 s, the bound on all cases; killed" >> "$res/${e%%:*}"
  pkill -P "${e#*:}" 2>/dev/null
  kill "${e#*:}" 2>/dev/null
done
wait

fail=0
for e in $cases; do
  n=${e%%:*}
  if [ ! -s "$res/$n" ]; then echo "FAIL case $n printed no result"; fail=1; continue; fi
  cat "$res/$n"
  if grep -q '^FAIL' "$res/$n"; then
    fail=1
    tail -n 3 "$tmp/c$n"/*.out 2>/dev/null | sed 's/^/      /'
  fi
done
exit $fail
