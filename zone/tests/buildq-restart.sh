#!/bin/bash
# Nine parallel scenarios cover restart, settlement and pruning, using scratch processes and queues.
# zone/tests/buildq-restart.sh: the runner can die and come back, and it settles every job it finds from the files
# alone (contract section 3 reconcile, rulings 5, 9 and 10; SPEC-build-queue acceptance 6). Each scenario is a folder
# under a scratch dir with its own queue (setup: buildq-lib). Running jobs are stub zone-tools; a pid the scenario
# needs dead is one that has exited and been reaped, and a live one is a stub that keeps its tool name on its command
# line. The scenarios run side by side; then one checker reads the snapshots. Nothing here reads ~/devlop/codeteam:
# every runner runs under env -i with CODETEAM_QUEUE_DIR set to its scratch queue. BUILDQ_RESTART_PS_DELAY
# delays only the runners' ps calls for load-race reproduction. Snapshots record safety-bound outcomes, checked
# before job assertions; the EXIT trap prints a check summary on stderr.
# The checks are CHECKS below, numbered 1-8, 10-14 and 19-25; each label says the input and the outcome.
# Time Machine is never touched: a stub tmutil (first on PATH) stands in for it.
# Rule 11: every check here starts real processes (a runner, a fake runner or a stub tool), so none is a unit test.
if [ "${CODETEAM_TEST_GROUP:-unit}" = unit ]; then echo "skip $0: integration and validation groups only; run with CODETEAM_TEST_GROUP=integration make zone-test-one DIR=$0"; exit 0; fi
. "$(dirname "$0")/buildq-lib"
suite=buildq-restart
runner="$here/bin/codeteam-buildq"
path="$tmp/stub:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
once_cap=120
trap scen_cleanup EXIT

write_pylib <<'PY'

def c01():
    j, k = job(S("r1-end"), "J1"), job(S("r1-killed"), "J1")
    need(j["state"] == "done" and j["exit"] == 0 and j["result"] == "PASS",
         "state %r exit %r result %r" % (j["state"], j["exit"], j["result"]))
    need(j["pid"] == k["pid"], "pid %r before the restart, %r after" % (k["pid"], j["pid"]))
    need(os.path.exists(j["record"]), "no record at %r" % j["record"])

def not_started(name):
    need(not S(name)["marks"].get("NP"), "the job was started: %r" % S(name)["marks"].get("NP"))

def c11():
    s = S("r6")
    need(s["hb"] is not None and job(s, "SL")["state"] in ("queued", "running"),
         "runner %r, state %r" % (s["hb"] is not None, job(s, "SL")["state"]))

def pruned(t, kept):
    s = S("r8")
    need(s["hb"] is not None or not kept, "the runner wrote no heartbeat")
    need((t in s["jobs"], t + ".log" in s["files"]) == (kept, kept),
         "job %r, log %r" % (t in s["jobs"], t + ".log" in s["files"]))

def c23():
    j = job(S("r12"), "AX")
    need(j["state"] == "broken" and not j.get("answered") and "without a fresh record" in (j.get("reason") or ""),
         "state %r, answered %r, reason %r" % (j["state"], j.get("answered"), j.get("reason")))

CHECKS = [
    (1, "a killed runner's running job is adopted: same pid, done with its record (PASS, exit 0)", c01),
    (2, "the queued jobs run after the restart", lambda: (has("r1-end", "J2", state="done"),
                                                           has("r1-end", "J3", state="done"))),
    (3, "each job's marker appears exactly once",
     lambda: need(all(len(S("r1-end")["marks"].get(t, [])) == 1 for t in ("J1", "J2", "J3")),
                  "marker lines %r" % S("r1-end")["marks"])),
    (4, "a running job with pid null is broken (the runner died between marking and spawning)",
     lambda: (broken("r2-1", "NP"), not_started("r2-1"))),
    (5, "a broken job with pid null is not started on a later decision",
     lambda: (has("r2-2", "NP", state="broken"), not_started("r2-2"))),
    (6, "a running job whose pid is gone without a record is broken", lambda: broken("r3", "G1")),
    (7, "a running job whose pid is gone, with a record newer than its start, is done with the record's result",
     lambda: has("r4", "FR", state="done", result="FAIL", exit=1)),
    (8, "a running job whose pid is gone, with a record older than its start, is broken",
     lambda: has("r4", "FS", state="broken")),
    (10, "a queued slot job whose pid is gone is broken", lambda: broken("r6", "SD")),
    (11, "a queued slot job whose pid is alive is not broken", c11),
    (12, "a running slot job whose pid is gone is done, exit null", lambda: has("r7", "SR", state="done", exit=None)),
    (13, "a finished job older than retention_hours is pruned with its log", lambda: pruned("OLD", False)),
    (14, "a finished job younger than retention_hours is kept with its log", lambda: pruned("YOUNG", True)),
    (19, "an adopted job whose pid is gone without a record is broken: without a fresh record",
     lambda: broken("r3", "G1", "process gone without a fresh record")),
] + [(n, label, lambda t=t: answered_from_record(S("r12"), t)) for n, label, t in [
    (20, "an adopted job answered from an older record is done: answered, PASS, no history line", "AA"),
    (21, "an adopted job answered with a restamp is done: answered, PASS, no history line", "AR"),
    (24, "an answered line after --single's wait line is zone-tool's: done, answered", "AW"),
]] + [
    (22, "an adopted running job keeps its env, as submitted, after the first decision",
     lambda: has("r11", "AE", state="running", env=SUBMITTED_ENV)),
    (23, "an answered line after other output is not zone-tool's: broken, not answered", c23),
    (25, "an adopted job that then finishes has empty env", lambda: has("r1-end", "J1", state="done", env={})),
]
PY

# Exercise the load-bound race by delaying the runners' ps calls. The delay sleeps in the background so the
# stub's trap stops it when cleanup's pkill reaches the stub: no sleep outlives it.
mkdir -p "$tmp/stub"
if [ "${BUILDQ_RESTART_PS_DELAY+x}" ]; then
  printf '#!/bin/sh\n/bin/sleep %s &\nc=$!\ntrap "kill $c 2>/dev/null; exit 143" TERM INT\nwait "$c"\nexec /bin/ps "$@"\n' \
    "$BUILDQ_RESTART_PS_DELAY" > "$tmp/stub/ps"
  chmod +x "$tmp/stub/ps"
  printf "info: runners' ps delayed %s s (BUILDQ_RESTART_PS_DELAY)\n" "$BUILDQ_RESTART_PS_DELAY"
fi
tm_stub "$tmp/stub"
# The hold cap: sc_r1's J1 starts during its first 120 s wait, and the release follows the restarted runner's
# heartbeat wait (120 s) inside that runner's 120 s cap, so it comes at the latest about 360 s after the hold starts
# and 600 s ends only a hold nothing will release.
zone_tool_stub 600
# A build/test stand-in stays alive until signaled. Its trap stops and reaps the current sleep,
# including when cleanup finds the stub by its scratch path; no child sleep outlives the stub.
cat > "$tmp/stub/keep" <<'SH'
#!/bin/sh
c=
trap '[ -z "$c" ] || { kill "$c" 2>/dev/null; wait "$c" 2>/dev/null; }; exit 0' TERM INT
while :; do
  sleep 120 &
  c=$!
  wait "$c"
done
SH
chmod +x "$tmp/stub/keep"

# dead_pid prints a reaped orphan pid and its exit-wait outcome, not an age-based guess.
dead_pid() {
  local pid
  pid="$( ( /usr/bin/true >/dev/null 2>&1 & echo $! ) )"
  within 120 gone "$pid"
  printf '%s %s\n' "$pid" "$wait_outcome"
}
# live_pid TOOL NAME prints an orphan pid and its exec-wait outcome. The tool name must be visible to ps
# before a runner sees its job. Redirecting the child also closes the $( ) pipe.
live_pid() {
  local pid
  pid="$( ( "$1" >/dev/null 2>&1 & echo $! ) )"
  within 120 named "$pid" "$2"
  printf '%s %s\n' "$pid" "$wait_outcome"
}
named() { [[ "$(/bin/ps -o command= -p "$1" 2>/dev/null)" == *"$2"* ]]; }
# gone PID: PID has exited (an orphan, so it is reaped and kill -0 fails).
gone() { ! kill -0 "$1" 2>/dev/null; }
# pid_or_exited FILE PID: the job file has a pid, or PID has exited.
pid_or_exited() { grep -Eq '"pid": *[0-9]' "$1" 2>/dev/null || exited "$2"; }
# A slot job's fields; the scenario adds ticket, state, pid and timing.
SLOT='"kind":"slot","class":"dev","tool":"cargo","record":null,"env":{},"key":"slot cargo","command":["cargo","build"]'
# running_job [PID [RECORD_MTIME]]: the fields of a run job adopted as running since 900, as JSON members.
running_job() { printf '"state":"running","started":900,"submitted":800,"pid":%s%s' "${1:-null}" "${2:+,\"record_mtime\":$2}"; }
PASSREC='{"result": "PASS", "exit": 0, "cpu_seconds": 1, "seconds": 1}'

sc_r1() {
  local a b pid_wait adopt_wait
  pyl mkjobs "$sc" '[{"ticket":"J1","submitted":1000,"sleep":"hold"},{"ticket":"J2","submitted":1001,"sleep":0.2},{"ticket":"J3","submitted":1002,"sleep":0.2}]'
  ( EXEC=exec RUNENV="CODETEAM_BUILD_BUDGET=1 CODETEAM_BUILDQ_IDLE_EXIT=0" rn "$sc" >/dev/null 2>&1 ) &
  a=$!
  within 120 pid_or_exited "$sc/run/queue/J1.json" "$a"
  pid_wait=$wait_outcome
  kill -9 "$a" 2>/dev/null
  wait "$a" 2>/dev/null
  snap r1-killed "$sc" pid_wait="$pid_wait"
  # A new heartbeat follows the restart's first complete decision, while J1 is still held.
  rm -f "$sc/run/queue-runner.json"
  RUNENV="CODETEAM_BUILD_BUDGET=1" loop "$sc" &
  b=$!
  within 120 test -e "$sc/run/queue-runner.json"
  adopt_wait=$wait_outcome
  touch "$sc/release/J1"
  wait "$b"
  runner_rc=$? runner_mode=loop
  snap r1-end "$sc" pid_wait="$pid_wait" adopt_wait="$adopt_wait"
}

sc_r2() {
  pyl mkjobs "$sc" "[{\"ticket\":\"NP\",$(running_job)}]"
  once "$sc"
  snap r2-1 "$sc"
  once "$sc"
  snap r2-2 "$sc"
}

sc_r3() {
  local dp dead_wait
  read -r dp dead_wait <<< "$(dead_pid)"
  pyl mkjobs "$sc" "[{\"ticket\":\"G1\",$(running_job "$dp")}]"
  once "$sc"
  snap r3 "$sc" dead_wait="$dead_wait"
}

sc_r4() {
  local dp dead_wait now
  read -r dp dead_wait <<< "$(dead_pid)"
  now="$(date +%s)"
  printf '{"result": "FAIL", "exit": 1, "cpu_seconds": 2, "seconds": 3}\n' > "$sc/records/FR.json"
  printf '{"result": "PASS", "exit": 0, "cpu_seconds": 2, "seconds": 3}\n' > "$sc/records/FS.json"
  pyl mkjobs "$sc" "[{\"ticket\":\"FR\",$(running_job "$dp" $((now - 100)))},{\"ticket\":\"FS\",$(running_job "$dp" $((now + 100)))}]"
  once "$sc"
  snap r4 "$sc" dead_wait="$dead_wait"
}

sc_r6() {
  local dp lp dead_wait keep_exec_wait
  read -r dp dead_wait <<< "$(dead_pid)"
  read -r lp keep_exec_wait <<< "$(live_pid "$tmp/stub/keep" keep)"
  pyl mkjobs "$sc" "[{\"ticket\":\"SD\",$SLOT,\"pid\":$dp},{\"ticket\":\"SL\",$SLOT,\"pid\":$lp}]"
  once "$sc"
  snap r6 "$sc" dead_wait="$dead_wait" keep_exec_wait="$keep_exec_wait"
  kill "$lp" 2>/dev/null
}

sc_r7() {
  local dp dead_wait
  read -r dp dead_wait <<< "$(dead_pid)"
  pyl mkjobs "$sc" "[{\"ticket\":\"SR\",$SLOT,\"state\":\"running\",\"started\":900,\"pid\":$dp}]"
  once "$sc"
  snap r7 "$sc" dead_wait="$dead_wait"
}

sc_r8() {
  local now
  now="$(date +%s)"
  printf 'retention_hours = 1\n' > "$sc/run/queue.toml"
  pyl mkjobs "$sc" "[{\"ticket\":\"OLD\",\"state\":\"done\",\"exit\":0,\"result\":\"PASS\",\"submitted\":$((now - 7400)),\"started\":$((now - 7300)),\"finished\":$((now - 7200))},{\"ticket\":\"YOUNG\",\"state\":\"done\",\"exit\":0,\"result\":\"PASS\",\"submitted\":$((now - 130)),\"started\":$((now - 120)),\"finished\":$((now - 60))}]"
  printf 'old output\n' > "$sc/run/queue/OLD.log"
  printf 'young output\n' > "$sc/run/queue/YOUNG.log"
  once "$sc"
  snap r8 "$sc"
}

# An adopted run job whose pid is alive: the first decision leaves its env as submitted.
sc_r11() {
  local lp keep_exec_wait now
  read -r lp keep_exec_wait <<< "$(live_pid "$tmp/stub/keep" keep)"
  now="$(date +%s)"
  pyl mkjobs "$sc" "[{\"ticket\":\"AE\",\"state\":\"running\",\"started\":$now,\"submitted\":800,\"pid\":$lp}]"
  once "$sc"
  snap r11 "$sc" keep_exec_wait="$keep_exec_wait"
  kill "$lp" 2>/dev/null
}

# Adopted run jobs whose pid is gone, each with an older PASS record: AA's log has the already-recorded line and its
# record predates record_mtime; AR's log has the restamp line and its record is newer than record_mtime. AX: the
# answered line is not zone-tool's own: a crashed test printed it later in its output (or a nested
# `zone-tool job submit --cached` did). AW: --single waited for a run that was already going, which is zone-tool's
# own first line, and the answered line comes second.
sc_r12() {
  local dp dead_wait now t
  read -r dp dead_wait <<< "$(dead_pid)"
  now="$(date +%s)"
  for t in AA AR AX AW; do printf '%s\n' "$PASSREC" > "$sc/records/$t.json"; done
  printf 'zone-test: PASS at 12:00 already recorded for this exact code; not run again\n' > "$sc/run/queue/AA.log"
  printf 'zone-test: PASS at 12:00 already recorded; nothing these tests touch has changed since; not run again\n' \
    > "$sc/run/queue/AR.log"
  printf 'some test output\nzone-test: PASS at 12:00 already recorded for this exact code; not run again\nTraceback (most recent call last):\n' \
    > "$sc/run/queue/AX.log"
  printf 'zone-test: a run is already going in this worktree; waiting for its result\nzone-test: PASS at 12:00 already recorded for this exact code; not run again\n' \
    > "$sc/run/queue/AW.log"
  pyl mkjobs "$sc" "[{\"ticket\":\"AA\",$(running_job "$dp" $((now + 100)))},{\"ticket\":\"AR\",$(running_job "$dp" $((now - 100)))},{\"ticket\":\"AX\",$(running_job "$dp" $((now + 100)))},{\"ticket\":\"AW\",$(running_job "$dp" $((now + 100)))}]"
  once "$sc"
  snap r12 "$sc" dead_wait="$dead_wait"
}

for s in r1 r2 r3 r4 r6 r7 r8 r11 r12; do
  ( sc="$tmp/$s"; trap - EXIT; newsc "$sc"; "sc_$s" ) &
  scen="$scen sc_$s=$!"
done
# 720 s is twice the longest scenario's own bounds summed: sc_r6 waits up to 120 s for a dead pid, 120 s for a live
# one, then runs a runner capped at 120 s (360 s); sc_r1 counts the same 360 s (120 s for J1's pid, 120 s for the
# heartbeat, the restarted runner's 120 s cap). A scenario still running then is killed and named.
check_scenarios 720
