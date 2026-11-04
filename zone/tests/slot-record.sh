#!/bin/bash
# zone/tests/slot-record.sh: bin/codeteam-slot submits a slot job (kind "slot", class "dev") to the build
# queue (contract section 5; settled S-16). The job file is the
# record the deck reads: its pid is the tool's (execv keeps it), its worktree, team and session come from
# the build's folder and CODETEAM_SESSION. A fake runner (never the live one) grants the job at once.
#  1. A gated `cargo build` from a team-x worktree writes Q/<ticket>.json: kind "slot", class "dev", pid
#     the tool's, team "team-x", session "s1", worktree the git top level, tool "cargo", command
#     ["cargo","build"], key "slot cargo", env {} (written at submit; the fake runner never drops env, so
#     the granted job keeps it here; the runner's drop on start is its own), submitted now, file mode 0600.
#     The tool runs with its output and exit 7.
#  2. CODETEAM_SESSION unset: session null.
#  3. A gated build from a folder outside any git repo: worktree and team null. Exit 7.
#  4. A git that exits 1 on PATH: worktree and team null. Exit 7.
#  5. An ungated `cargo --version` writes no job file and exits 7.
#  6. CODETEAM_SLOT_HELD=1 on a gated build: no job file, exit 7, the tool sees CODETEAM_SLOT_HELD.
#  7. CODETEAM_BUILDQ_TICKET=x on a gated build: no job file, exit 7, the tool runs.
#  8. Kong F-1, Time Machine: a gated build that creates Q (no Q before) runs `tmutil addexclusion <Q>` once, with exactly that argv.
#  9. Kong F-1, Time Machine: a gated build on an existing Q runs no tmutil.
# 10. Kong F-1, Time Machine: a tmutil that exits 1: one stderr line "codeteam-slot: could not exclude <Q> from Time Machine (...)",
#     the build still runs, exit 7.
# Checks 5 to 7 guard that a call which needs no turn (ungated, or already holding one) writes no job.
# Checks 8 to 10 run with no runner (CODETEAM_BUILDQ=/nonexistent): the build falls back at once, and only Q's
# creation is under test. Every PATH here starts with a stub tmutil (zone/docs/TESTING.md): no run reaches the real Time Machine.
# slow: 10 real codeteam-slot runs, each restarting a fake runner (checks 1 to 7) or none (8 to 10, a 0.3 s START_WAIT),
# and starting git and a python; 9 s on a machine at load 50+.
set -u
here="$(cd "$(dirname "$0")/../.." && pwd)"
slot="$here/bin/codeteam-slot"
py=/opt/homebrew/bin/python3
tmp="$(cd "$(mktemp -d)" && pwd -P)"
runner_pid=""
trap 'kill "$runner_pid" 2>/dev/null; rm -rf "$tmp"' EXIT
path="$tmp/stub:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
fail=0
ok()  { echo "ok   $1"; }
bad() { echo "FAIL $1: $2"; fail=1; }

# tm_stub DIR EXIT: a stub tmutil in DIR that appends its argv to $tmp/tm.log and exits EXIT.
tm_stub() {
  printf '#!/bin/sh\necho "$*" >> "%s"\nexit %s\n' "$tmp/tm.log" "$2" > "$1/tmutil"
  chmod +x "$1/tmutil"
}

proj="$tmp/team-x/proj"
plain="$tmp/team-x/plain"
Q="$tmp/run/queue"
mkdir -p "$proj" "$plain" "$tmp/stub" "$tmp/gitstub" "$tmp/fake"
git -C "$proj" init -q
# The tool stand-in: prints its pid, the session-held flag, the ticket, then exits 7.
printf '#!/bin/sh\necho "pid=$$"\necho "held=${CODETEAM_SLOT_HELD:-unset}"\necho "ticket=${CODETEAM_BUILDQ_TICKET:-unset}"\nexit 7\n' > "$tmp/stub/cargo"
printf '#!/bin/sh\nexit 1\n' > "$tmp/gitstub/git"
chmod +x "$tmp/stub/cargo" "$tmp/gitstub/git"
tm_stub "$tmp/stub" 0
tm_stub "$tmp/gitstub" 0

# The fake runner: holds Q/.runner.lock, keeps a fresh heartbeat in run/queue-runner.json and marks every
# queued slot job running at once. It never reads or writes the live ~/devlop/codeteam/run.
cat > "$tmp/fake/runner.py" <<'PY'
import fcntl, json, os, sys, time
q = sys.argv[1]
lock = open(os.path.join(q, ".runner.lock"), "a+")
import time as _t
_deadline = _t.monotonic() + 0.5
while True:   # a client probe (brief LOCK_NB) may hold it for an instant: retry, as bin/codeteam-buildq does
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        break
    except BlockingIOError:
        if _t.monotonic() >= _deadline:
            raise SystemExit(0)
        _t.sleep(0.02)
state = os.path.join(q, "..", "queue-runner.json")
while True:
    with open(state + ".tmp", "w") as f:
        json.dump({"pid": os.getpid(), "beat": time.time()}, f)
    os.replace(state + ".tmp", state)
    for name in os.listdir(q):
        if not name.endswith(".json") or name.startswith("."):
            continue
        p = os.path.join(q, name)
        job = json.load(open(p))
        if job.get("kind") == "slot" and job.get("state") == "queued":
            job.update(state="running", started=time.time(), position=None)
            with open(p + ".tmp", "w") as f:
                json.dump(job, f)
            os.replace(p + ".tmp", p)
    time.sleep(0.05)
PY

# job_field JOB_FILE FIELD: one field of a job file as JSON, or <missing>.
job_field() {
  "$py" -I -c 'import json, sys
job = json.load(open(sys.argv[1]))
print(json.dumps(job.get(sys.argv[2], "<missing>")))' "$1" "$2" 2>/dev/null || echo "<unreadable>"
}

# The first slot job file in Q, or nothing.
job_file() { ls "$Q"/*.json 2>/dev/null | head -n 1; }

# start_runner: starts the fake runner for the queue in $Q and waits for its heartbeat; the EXIT trap kills it.
start_runner() {
  if [ -n "$runner_pid" ]; then kill "$runner_pid" 2>/dev/null; wait "$runner_pid" 2>/dev/null; fi
  "$py" -I "$tmp/fake/runner.py" "$Q" >/dev/null 2>&1 &
  runner_pid=$!
  local i=0
  until [ -s "$tmp/run/queue-runner.json" ] || [ "$i" -gt 60 ]; do i=$((i + 1)); sleep 0.05; done
}

# 1. A gated build from a team-x worktree.
rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"
start_runner
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
  CODETEAM_BUILDQ_TICK=0.05 CODETEAM_SESSION=s1 \
  "$slot" cargo build >"$tmp/c1.out" 2>"$tmp/c1.err")
rc=$?
jf="$(job_file)"
pid_tool="$(sed -n 's/^pid=//p' "$tmp/c1.out")"
if [ "$rc" = 7 ] && [ -n "$jf" ] \
   && [ "$(job_field "$jf" kind)" = '"slot"' ] \
   && [ "$(job_field "$jf" class)" = '"dev"' ] \
   && [ "$(job_field "$jf" pid)" = "$pid_tool" ] \
   && [ "$(job_field "$jf" team)" = '"team-x"' ] \
   && [ "$(job_field "$jf" session)" = '"s1"' ] \
   && [ "$(job_field "$jf" worktree)" = "\"$proj\"" ] \
   && [ "$(job_field "$jf" tool)" = '"cargo"' ] \
   && [ "$(job_field "$jf" command)" = '["cargo", "build"]' ] \
   && [ "$(job_field "$jf" key)" = '"slot cargo"' ] \
   && [ "$(job_field "$jf" env)" = '{}' ] \
   && [ "$(grep -c '^pid=' "$tmp/c1.out")" = 1 ] \
   && [ "$(stat -f %Lp "$jf" 2>/dev/null)" = 600 ]; then
  ok "gated cargo build writes a slot job file and exits 7"
else
  bad "gated cargo build writes a slot job file and exits 7" "exit $rc, job [$jf], stdout [$(cat "$tmp/c1.out")], stderr [$(cat "$tmp/c1.err")]"
fi

# 2. CODETEAM_SESSION unset: session null.
rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"
start_runner
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
  CODETEAM_BUILDQ_TICK=0.05 "$slot" cargo build >"$tmp/c2.out" 2>"$tmp/c2.err")
rc=$?
jf="$(job_file)"
if [ "$rc" = 7 ] && [ -n "$jf" ] && [ "$(job_field "$jf" session)" = null ]; then
  ok "CODETEAM_SESSION unset: session is null"
else bad "CODETEAM_SESSION unset: session is null" "exit $rc, job [$jf], session $(job_field "$jf" session 2>/dev/null)"; fi

# 3. A folder outside any git repo: worktree and team null.
rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"
start_runner
(cd "$plain" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
  CODETEAM_BUILDQ_TICK=0.05 CODETEAM_SESSION=s1 "$slot" cargo build >"$tmp/c3.out" 2>"$tmp/c3.err")
rc=$?
jf="$(job_file)"
if [ "$rc" = 7 ] && [ -n "$jf" ] && [ "$(job_field "$jf" worktree)" = null ] && [ "$(job_field "$jf" team)" = null ]; then
  ok "cwd outside git: worktree and team null, exit 7"
else bad "cwd outside git: worktree and team null, exit 7" "exit $rc, job [$jf]"; fi

# 4. A git that fails, in a real repo: worktree and team null.
rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"
start_runner
(cd "$proj" && env -i PATH="$tmp/gitstub:$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
  CODETEAM_BUILDQ_TICK=0.05 CODETEAM_SESSION=s1 "$slot" cargo build >"$tmp/c4.out" 2>"$tmp/c4.err")
rc=$?
jf="$(job_file)"
if [ "$rc" = 7 ] && [ -n "$jf" ] && [ "$(job_field "$jf" worktree)" = null ] && [ "$(job_field "$jf" team)" = null ]; then
  ok "failing git: worktree and team null, exit 7"
else bad "failing git: worktree and team null, exit 7" "exit $rc, job [$jf]"; fi

# 5. Ungated cargo --version: no job file, exit 7.
rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"
start_runner
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
  CODETEAM_BUILDQ_TICK=0.05 CODETEAM_SESSION=s1 "$slot" cargo --version >"$tmp/c5.out" 2>"$tmp/c5.err")
rc=$?
if [ "$rc" = 7 ] && [ -z "$(job_file)" ]; then ok "ungated cargo --version writes no job, exit 7"
else bad "ungated cargo --version writes no job, exit 7" "exit $rc, jobs [$(ls "$Q")]"; fi

# 6. CODETEAM_SLOT_HELD=1 on a gated build: no job file, the tool sees the flag.
rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"
start_runner
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
  CODETEAM_BUILDQ_TICK=0.05 CODETEAM_SESSION=s1 CODETEAM_SLOT_HELD=1 "$slot" cargo build >"$tmp/c6.out" 2>"$tmp/c6.err")
rc=$?
if [ "$rc" = 7 ] && [ -z "$(job_file)" ] && grep -q '^held=1$' "$tmp/c6.out"; then
  ok "CODETEAM_SLOT_HELD=1 passes straight through: no job, exit 7"
else bad "CODETEAM_SLOT_HELD=1 passes straight through: no job, exit 7" "exit $rc, jobs [$(ls "$Q")], stdout [$(cat "$tmp/c6.out")]"; fi

# 7. CODETEAM_BUILDQ_TICKET=x on a gated build: no job file, the tool runs.
rm -rf "$tmp/run"; mkdir -p "$Q"; chmod 700 "$Q"
start_runner
(cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
  CODETEAM_BUILDQ_TICK=0.05 CODETEAM_SESSION=s1 CODETEAM_BUILDQ_TICKET=x "$slot" cargo build >"$tmp/c7.out" 2>"$tmp/c7.err")
rc=$?
if [ "$rc" = 7 ] && [ -z "$(job_file)" ] && grep -q '^ticket=x$' "$tmp/c7.out"; then
  ok "CODETEAM_BUILDQ_TICKET set passes straight through: no job, exit 7"
else bad "CODETEAM_BUILDQ_TICKET set passes straight through: no job, exit 7" "exit $rc, jobs [$(ls "$Q")], stdout [$(cat "$tmp/c7.out")]"; fi

# slot_bare OUT ERR: a gated cargo build from the team-x worktree with no runner (CODETEAM_BUILDQ=/nonexistent), so the
# build falls back at once; the only thing it does to Q is create it, when Q is absent.
slot_bare() {
  (cd "$proj" && env -i PATH="$path" HOME="$HOME" GIT_CEILING_DIRECTORIES="$tmp" CODETEAM_QUEUE_DIR="$Q" \
    CODETEAM_BUILDQ=/nonexistent CODETEAM_BUILDQ_START_WAIT=0.3 CODETEAM_BUILDQ_TICK=0.05 CODETEAM_SESSION=s1 \
    "$slot" cargo build >"$1" 2>"$2")
}

# 8. Kong F-1, Time Machine: the build creates Q, so it runs tmutil addexclusion <Q> once.
if [ -n "$runner_pid" ]; then kill "$runner_pid" 2>/dev/null; wait "$runner_pid" 2>/dev/null; runner_pid=""; fi
rm -rf "$tmp/run" "$tmp/tm.log"
slot_bare "$tmp/c8.out" "$tmp/c8.err"; rc=$?
if [ "$rc" = 7 ] && [ -d "$Q" ] && [ "$(cat "$tmp/tm.log" 2>/dev/null)" = "addexclusion $Q" ]; then
  ok "creating Q runs tmutil addexclusion <Q> once, exact argv, exit 7"
else bad "creating Q runs tmutil addexclusion <Q> once, exact argv, exit 7" "exit $rc, tm.log [$(cat "$tmp/tm.log" 2>/dev/null)], stderr [$(cat "$tmp/c8.err")]"; fi

# 9. Kong F-1, Time Machine: Q exists already, so the build runs no tmutil.
rm -f "$tmp/tm.log"
slot_bare "$tmp/c9.out" "$tmp/c9.err"; rc=$?
if [ "$rc" = 7 ] && [ ! -e "$tmp/tm.log" ]; then
  ok "an existing Q is not excluded again: no tmutil call, exit 7"
else bad "an existing Q is not excluded again: no tmutil call, exit 7" "exit $rc, tm.log [$(cat "$tmp/tm.log" 2>/dev/null)]"; fi

# 10. Kong F-1, Time Machine: tmutil fails: one stderr line says so, and the build still runs.
rm -rf "$tmp/run"
tm_stub "$tmp/stub" 1
slot_bare "$tmp/c10.out" "$tmp/c10.err"; rc=$?
tm_stub "$tmp/stub" 0
if [ "$rc" = 7 ] && [ "$(grep -c 'could not exclude' "$tmp/c10.err")" = 1 ] \
   && grep -qF "codeteam-slot: could not exclude $Q from Time Machine (" "$tmp/c10.err" \
   && grep -q '^pid=' "$tmp/c10.out"; then
  ok "a failing tmutil prints one could-not-exclude line, and the build runs, exit 7"
else bad "a failing tmutil prints one could-not-exclude line, and the build runs, exit 7" "exit $rc, stderr [$(cat "$tmp/c10.err")], stdout [$(cat "$tmp/c10.out")]"; fi

exit $fail
