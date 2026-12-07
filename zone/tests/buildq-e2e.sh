#!/bin/bash
# zone/tests/buildq-e2e.sh: the real runner, `zone-tool job` and codeteam-slot together, on a scratch git repo
# (SPEC-build-queue acceptance 1, 2 and 7; contract sections 4 and 5). The zone-tool and slot commands run under
# env -i with the stub PATH and scratch queue; fake-launchctl starts the scratch runner, never the live job.
#  1. (acceptance 1) budget 1: hold job 1 on a gate until `job wait --max 1` sees WAITING (4) with job 2 queued;
#     release the gate, then see DONE (0) with the record and output.
#  2. (acceptance 2) gate the job, wait for its ticket, kill its waiting submitter, then release the gate and wait
#     for the job's PASS record.
#     The gated jobs of cases 1, 2 and 6 wait for their gate file with no time limit; a submitter in case 1 or 6 that
#     falls back to running its gated job itself fails that case.
#  3. (acceptance 7) after case 2 passes, `job submit --cached` repeats its command and matches the nonempty output
#     of `zone-tool test --cached`, exits 0 and leaves the queue entry count unchanged.
#  4. A gated `cargo build` through codeteam-slot outside a job writes a slot job file (kind slot, class dev), and the
#     tool runs with CODETEAM_SLOT_HELD=1 and exits 0.
#  5. The same build inside a job (a run job whose command calls codeteam-slot) passes straight through: no slot job
#     file is written, and the tool runs under the job's ticket.
#  6. A gate-held run job keeps env while running (Q-18); once done its env is emptied (D560).
# Cases 1-6 run only in the validation group (R-29, R-33 item 1): each waits on the real runner, and case 3 on case
# 2's PASS record; a unit run prints six skips before buildq-lib is sourced, so it makes no scratch folder.
# Time Machine is never touched: a stub tmutil (first on PATH) records its argv and exits 0. Setup: buildq-lib.
L1="1 job wait --max loop: WAITING (4) while queued, then DONE (0) with the record and output"
L2="2 the job survives its submitter being killed: DONE with the PASS record and output"
L3="3 a repeat on unchanged code is answered at submit time with no job file"
L4="4 a gated cargo build outside a job gets a slot job (dev) and runs held"
L5="5 a build inside a job passes straight through, under the job's ticket"
L6="6 a run job the real runner starts keeps its env while running and empties it once done"
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  for l in "$L1" "$L2" "$L3" "$L4" "$L5" "$L6"; do
    echo "skip $l: validation group only (R-29); run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/buildq-e2e.sh"
  done
  exit 0
fi
. "$(dirname "$0")/buildq-lib"
zt="$here/bin/zone-tool"
slot="$here/bin/codeteam-slot"
runner="$here/bin/codeteam-buildq"
repo="$tmp/repo"
path="$tmp/stub:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
trap 'stop_all; rm -rf "$tmp"' EXIT
write_pylib </dev/null

mkdir -p "$tmp/slots" "$tmp/run/queue" "$repo"
printf 'budget = 1\n' > "$tmp/run/queue.toml"
printf '0.5\n0\n' > "$tmp/load"
tm_stub "$tmp/stub"
# The stub cargo: records what ran, and the ticket it ran under.
printf '#!/bin/sh\necho "cargo ran held=${CODETEAM_SLOT_HELD:-unset} ticket=${CODETEAM_BUILDQ_TICKET:-unset}" >> "%s"\n' \
  "$tmp/cargo.mark" > "$tmp/stub/cargo"
chmod +x "$tmp/stub/cargo"

# The environment every command here runs in: the stub PATH, the scratch queue, a 0.05 s tick and a
# one-second idle exit for the runner, and the scratch load file.
GITENV="GIT_AUTHOR_NAME=frey GIT_AUTHOR_EMAIL=frey@example.invalid GIT_COMMITTER_NAME=frey GIT_COMMITTER_EMAIL=frey@example.invalid"
ENVLIST="PATH=$path HOME=$tmp CODETEAM_SESSION=s-e2e CODETEAM_QUEUE_DIR=$Q CODETEAM_BUILDQ_LAUNCH=$here/zone/tests/fake-launchctl CODETEAM_BUILDQ=$runner CODETEAM_BUILDQ_TICK=0.05 CODETEAM_BUILDQ_IDLE_EXIT=1 CODETEAM_BUILDQ_LOAD_FILE=$tmp/load CODETEAM_SLOT_DIR=$tmp/slots $GITENV"
# ztool ARGS: zone-tool in the scratch repo. EXEC=exec makes it replace the calling subshell, so $! is its pid.
ztool() { ${EXEC:-} env -i $ENVLIST "$zt" "$@"; }
# slotrun ARGS: codeteam-slot in the scratch queue.
slotrun() { env -i $ENVLIST "$slot" "$@"; }
g() { env -i PATH="$path" HOME="$tmp" $GITENV git -C "$repo" "$@"; }
# st TICKET: the job file's state as JSON, never its env; in_state TICKET STATE: the job file is in STATE.
st() { job_field "$Q/$1.json" state; }
in_state() { [ "$(st "$1")" = "\"$2\"" ]; }
# has TEXT FIXED: TEXT contains the fixed string FIXED.
has() { printf '%s\n' "$1" | grep -qF "$2"; }
# gated N WORD: a job script that waits for $tmp/gateN, then prints WORD.
gated() {
  printf "while [ ! -e '%s' ]; do sleep 0.05; done; echo %s" "$tmp/gate$1" "$2"
}
# key_ticket KEY: the ticket of the job file that names KEY, or nothing.
key_ticket() {
  local f
  f="$(grep -lF "\"$1\"" "$Q"/*.json 2>/dev/null | head -1)"
  [ -z "$f" ] || basename "$f" .json
}
# findticket: sets t3 to the ticket of the job file whose key is e2e-two, once one exists.
findticket() {
  t3="$(key_ticket e2e-two)"
  [ -n "$t3" ]
}
# ticket_or_exited: the submitter has made its job file, or it has exited.
ticket_or_exited() { findticket || exited "$sub"; }
# The gated submits give the runner they start 120 s to come alive (CODETEAM_BUILDQ_START_WAIT). A submitter that
# gives up on it falls back: it runs the gated job itself and blocks on the gate, so gated_run never waits on the
# submit returning before it can touch the gate.
startwait="$ENVLIST CODETEAM_BUILDQ_START_WAIT=120"
# fell_back N: job N's submitter is running the job itself: zone-tool's run_here says so on stderr before it runs.
fell_back() { grep -qF 'running the test here' "$tmp/e$1.err"; }
# exited_or_fell_back PID N: the submitter PID has exited, or it has fallen back to running job N.
exited_or_fell_back() { exited "$1" || fell_back "$2"; }
# gated_run N KEY WORD LABEL: submits gated job N (key KEY, printing WORD; ticket on e<N>.out, stderr on e<N>.err) in
# the background and waits until the submitter has exited or has fallen back. On a fallback it reads the job's state,
# touches gate N, waits for the submitter, writes a FAIL for LABEL naming the fallback, that state and the stderr, and
# returns 1. Else it reads the ticket and waits for the runner to start the job, then sets ticket and returns 0; when
# the submit gave no valid ticket it touches gate N, writes a FAIL for LABEL and returns 1.
gated_run() {
  local n=$1 key=$2 label=$4 gsub ft why
  ( ENVLIST="$startwait" EXEC=exec ztool job submit --class dev --key "$key" -- sh -c "$(gated "$n" "$3")" ) \
    > "$tmp/e$n.out" 2> "$tmp/e$n.err" &
  gsub=$!
  wait_until exited_or_fell_back "$gsub" "$n"
  if fell_back "$n"; then
    ft="$(key_ticket "$key")"
    why="job $n's submitter fell back and ran the job itself (job [$ft], state $(st "$ft"), fallback $(job_field "$Q/$ft.json" fallback)"
    touch "$tmp/gate$n"
    wait "$gsub"
    bad "$label" "$why, stderr [$(cat "$tmp/e$n.err")])"
    return 1
  fi
  wait "$gsub"
  ticket="$(cat "$tmp/e$n.out")"
  if [ -z "$ticket" ] || [ ! -f "$Q/$ticket.json" ]; then
    bad "$label" "job $n's submit returned no valid ticket with a job file (output [$ticket], stderr [$(cat "$tmp/e$n.err")])"
    touch "$tmp/gate$n"
    return 1
  fi
  wait_until in_state "$ticket" running
}

cd "$repo" || exit 1
g init -q
printf 'hello\n' > "$repo/a.txt"
g add a.txt
g commit -q -m init

# 1. Budget 1 holds job 2 queued behind gated job 1. The test touches gate1 after the first `job wait --max 1` that
# answers WAITING (4) with job 2 queued, then repeats the wait until it answers something else.
if gated_run 1 e2e-one-a first "$L1"; then
  t2="$(ztool job submit --class dev --key e2e-one-b -- sh -c 'echo second')"
  codes="" out="" rc="" waited=no
  while :; do
    out="$(ztool job wait "$t2" --max 1)"
    rc=$?
    codes="$codes $rc"
    [ "$rc" = 4 ] || break
    if [ "$waited" = no ]; then
      in_state "$t2" queued || break
      waited=yes
      touch "$tmp/gate1"
    fi
  done
  missing=""
  [ "$waited" = yes ] || missing="$missing no WAITING (4) with job 2 queued;"
  [ "$rc" = 0 ] || missing="$missing no DONE (0);"
  has "$out" "zone-test: PASS (exit 0); record " || missing="$missing no PASS record summary;"
  has "$out" second || missing="$missing no second in output;"
  if [ -z "$missing" ]; then ok "$L1"; else bad "$L1" "$missing codes [$codes], last output [$out]"; fi
fi
touch "$tmp/gate1"

# 2. Gate the job until its waiting submitter is killed: the test touches gate2 once the job file exists (or the
# submitter has exited) and the submitter is killed. Case 3 repeats this exact command text, so it stays one variable.
case2_cmd="$(gated 2 survived)"
case2_ready=no
case2_ok=no
( ENVLIST="$startwait" EXEC=exec ztool job submit --class dev --key e2e-two --wait 0 -- sh -c "$case2_cmd" ) > "$tmp/e2.out" 2>&1 &
sub=$!
t3=""
wait_until ticket_or_exited
if findticket && ! exited "$sub"; then
  case2_ready=yes
else
  bad "$L2" "submitter exited before it was killed (ticket [$t3], output [$(cat "$tmp/e2.out")])"
fi
kill -9 "$sub" 2>/dev/null
wait "$sub" 2>/dev/null
touch "$tmp/gate2"
if [ "$case2_ready" = yes ]; then
  out="$(ztool job wait "$t3" --max 0)"
  rc=$?
  if [ "$rc" = 0 ] && has "$out" survived && has "$out" "zone-test: PASS (exit 0); record "; then
    ok "$L2"
    case2_ok=yes
  else
    bad "$L2" "ticket [$t3], exit $rc, output [$out]"
  fi
fi

# 3. Only after case 2 passes, repeat its command: compare cached output and the queue entry count.
if [ "$case2_ok" = yes ]; then
  n1="$(ls "$Q" | wc -l | tr -d ' ')"
  cached="$(ztool job submit --cached --key e2e-two -- sh -c "$case2_cmd")"
  crc=$?
  direct="$(ztool test --cached --key e2e-two -- sh -c "$case2_cmd")"
  n2="$(ls "$Q" | wc -l | tr -d ' ')"
  if [ "$crc" = 0 ] && [ -n "$cached" ] && [ "$cached" = "$direct" ] && [ "$n1" = "$n2" ]; then ok "$L3"
  else bad "$L3" "exit $crc, submit [$cached], test --cached [$direct], job files $n1 then $n2"; fi
else
  bad "$L3" "not run: case 2 left no PASS record for e2e-two (see case 2)"
fi

# 4. A gated cargo build outside a job takes a slot job: the job file is kind slot, class dev, and the tool runs held.
slotrun cargo build
rc4=$?
if [ "$rc4" = 0 ] && grep -qF 'cargo ran held=1' "$tmp/cargo.mark" && pyl jobs "$Q" | grep -q '^slot dev '; then
  ok "$L4"
else
  bad "$L4" "exit $rc4, slot jobs [$(pyl jobs "$Q" | grep '^slot ')]"
fi

# 5. The same build inside a run job passes straight through: no new slot job, and it runs under the job's ticket.
s_before="$(pyl jobs "$Q" | grep -c '^slot ')"
t5="$(ztool job submit --class dev --key e2e-nested -- sh -c "$slot cargo build")"
out5="$(ztool job wait "$t5" --max 0)"
rc5=$?
s_after="$(pyl jobs "$Q" | grep -c '^slot ')"
if [ -n "$t5" ] && [ "$rc5" = 0 ] && [ "$s_before" = "$s_after" ] && grep -qF "ticket=$t5" "$tmp/cargo.mark"; then ok "$L5"
else bad "$L5" "job $t5, exit $rc5, output [$out5], slot jobs $s_before then $s_after"; fi

# 6. A gate holds the job running to check its submitted session (ENVLIST sets CODETEAM_SESSION=s-e2e); release it
#    and check its env is empty once done (D560). The test releases the gate once the job is running.
if gated_run 6 e2e-six six "$L6"; then
  t6=$ticket
  running_env_ok=no
  [ "$(job_field "$Q/$t6.json" env.CODETEAM_SESSION)" = '"s-e2e"' ] && running_env_ok=yes
  touch "$tmp/gate6"
  out6="$(ztool job wait "$t6" --max 0)"
  rc6=$?
  if [ "$running_env_ok" = yes ] && in_state "$t6" done && [ "$(job_field "$Q/$t6.json" env)" = '{}' ] && [ "$rc6" = 0 ]; then
    ok "$L6"
  else
    bad "$L6" "running env check $running_env_ok, wait exit $rc6, final state [$(st "$t6")]"
  fi
fi
exit $fail
