#!/bin/bash
# Over 300 lines on purpose: the 22 scenarios run side by side and one checker reads all their snapshots, so the whole
# drive takes one scenario's time; split into two files, they would run as two drives, one after the other.
# Validation group (a full drive: R-29, R-33 item 1): 22 scenarios run side by side, each starting a real runner with several Python and stub-process starts, short jobs, event-held jobs and a one-second idle exit.
# zone/tests/buildq-sched.sh: bin/codeteam-buildq decides which job starts, and in what order (contract sections
# 1 to 3 and rulings 1, 2, 7, 8, 11, 12; SPEC-build-queue acceptance 3, 4 and 5). Each scenario is a folder under a
# scratch dir with its own queue, load file, worktrees and records (setup: buildq-lib). The stub zone-tool marks its
# start, waits for a duration or a release file, then writes its record and exits. Parallel scenarios snapshot their
# queues and record failed steps and exit status; the checker names failures, and the EXIT trap prints a summary.
# Checks 31 and 32 start no runner: they load the runner as a module and call Runner.refresh_queued on a scratch
# queue whose running job has an injected start time, so the estimate they check never depends on the clock.
# Nothing here reads ~/devlop/codeteam: every runner process runs under env -i with CODETEAM_QUEUE_DIR set to its
# scratch queue, and the Runner of checks 31 and 32 is built on its own scratch queue.
# The checks are CHECKS below, numbered 1-50 and 52-64; each label says the input and the outcome.
# The stub tmutil records its argv in $tmp/tm.log; check 63 reads that log. No check reaches the real Time Machine.
# Validation only (R-29, R-33 item 1): every scenario starts a real bin/codeteam-buildq: `once` is capped at 60 s, `loop`
# at 120 s, one sc_one run at 30 s; sc_one's two background runners are uncapped and the scenario kills them. The
# other checks read those snapshots; checks 31 and 32 join the real Runner, Queue and History on scratch files.
# Outside the validation group it prints one skip line per check.
if [ "${CODETEAM_TEST_GROUP:-unit}" != validation ]; then
  for n in $(seq 1 50) $(seq 52 64); do
    echo "skip $n validation group only (R-29): every scenario runs a real codeteam-buildq; checks 31 and 32 join the real Runner, Queue and History; run with CODETEAM_TEST_GROUP=validation make zone-test-one DIR=zone/tests/buildq-sched.sh"
  done
  echo "buildq-sched: all 63 checks skipped: validation group only (R-29)" >&2
  exit 0
fi
. "$(dirname "$0")/buildq-lib"
suite=buildq-sched
runner="$here/bin/codeteam-buildq"
path="$tmp/stub:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
once_cap=60
trap scen_cleanup EXIT

write_pylib <<'PY'
import importlib.machinery
import importlib.util
import pathlib

S16 = ["ticket", "kind", "class", "key", "command", "worktree", "env", "team", "session", "submitted",
       "started", "finished", "pid", "state", "record", "cost", "estimated_start", "warm_lock", "test_flags",
       "tool", "record_mtime", "exit", "result", "reason", "fallback", "position"]
HEARTBEAT = ["pid", "beat", "budget", "used", "swap", "swap_max", "swap_hold"]
NO_LOAD = ["load", "load_max", "load_hold"]
# The running job's start in checks 31 and 32: a fixed time, so the estimate's expected value is known in advance.
T = 1000000.0

def many(prefix, count, sleep, cls):
    return json.dumps([{"ticket": "%s%d" % (prefix, i), "class": cls, "team": "team-a",
                        "submitted": 1000 + i, "sleep": float(sleep)} for i in range(1, int(count) + 1)])

def donejobs(sc, count):
    """Writes count finished run jobs (F01, F02, ...) into scenario folder sc's queue, finished just now."""
    now = time.time()
    for i in range(1, int(count) + 1):
        t = "F%02d" % i
        write_json(os.path.join(sc, "run", "queue", t + ".json"), {
            "ticket": t, "kind": "run", "class": "dev", "key": "k-" + t, "command": ["x"], "worktree": sc,
            "team": "team-a", "submitted": now - 100, "started": now - 90, "finished": now, "pid": None,
            "state": "done", "exit": 0, "result": "PASS", "record": None, "reason": None, "fallback": False,
        })

SUITE_COMMANDS = {"many": lambda a: print(many(*a)), "done": lambda a: donejobs(a[0], a[1])}

def T1():
    return job(S("basic"), "T1")

def marker(t="T1"):
    lines = S("basic")["marks"].get(t, [])
    return dict(tok.split("=", 1) for tok in lines[0].split() if "=" in tok) if lines else {}

def nrun(name, n):
    need(len(running(S(name))) == n, "running %r" % running(S(name)))

def started(name, a, b, cmp):
    """cmp(a's started, b's finished or started) holds in snapshot name; b is "D1.finished" or "D2.started"."""
    s = S(name)
    t, k = b.split(".")
    need(cmp(job(s, a)["started"], job(s, t)[k]), "%s started %r, %s %r" % (a, job(s, a)["started"], b, job(s, t)[k]))

def c01():
    missing = [k for k in S16 if k not in T1()]
    need(not missing, "missing " + ", ".join(missing))
    need(T1()["env"] == {}, "settled env was not empty")

def c04():
    s = S("basic")
    need(not [n for n in s["files"] if n.endswith(".tmp")], "a temporary file is left")
    need(not [t for t, j in s["jobs"].items() if "unreadable" in j], "a job file does not parse")
    need(T1().get("started") is not None, "the runner has not written T1")

def c09():
    s = S("basic")
    hb = s["hb"]
    need(isinstance(hb, dict), "no queue-runner.json beside the queue")
    need(not [k for k in HEARTBEAT if k not in hb], "heartbeat lacks some of %r: %r" % (HEARTBEAT, hb))
    need(not [k for k in NO_LOAD if k in hb], "heartbeat has a load field: %r" % hb)
    need(not s["hb_in_queue"], "the heartbeat is inside the queue")
    need(abs(s["now"] - hb["beat"]) < 60, "beat %r is not current" % hb["beat"])

def c16():
    s = S("full-final")
    first = min(job(s, "D1")["finished"], job(s, "D2")["finished"])
    need(job(s, "F1")["started"] <= first, "F1 started %r, first dev finish %r" % (job(s, "F1")["started"], first))

def c23():
    s = S("rr-1")
    need(running(s) == ["A1", "B1"], "running %r" % running(s))
    got = (job(s, "A2")["position"], job(s, "B2")["position"], job(s, "A3")["position"])
    need(got == (1, 2, 3), "positions A2, B2, A3 are %r" % (got,))

def est_queue(name):
    """bin/codeteam-buildq loaded as a module (its main does not run), and a Runner on a scratch queue under the
    check root: E1 running since T with key k-est1, E2 queued behind it with key k-est2. The runner's queue.toml
    does not exist, so its config is the defaults."""
    loader = importlib.machinery.SourceFileLoader("buildq", os.environ["BUILDQ"])
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("buildq", loader))
    loader.exec_module(mod)
    sc = os.path.join(os.path.dirname(SNAP), name)
    mkjobs(sc, json.dumps([{"ticket": "E1", "key": "k-est1", "state": "running", "started": T, "submitted": 1000},
                           {"ticket": "E2", "key": "k-est2", "submitted": 1001}]))
    q = pathlib.Path(sc, "run", "queue")
    return mod, mod.Runner(q, q.parent / "queue.toml")

def forecast(mod, runner):
    """One forecast as a decision makes it, from a fresh read of the history and the job files; E2's file after it."""
    runner.history = mod.History(runner.q.parent / "queue-history.jsonl")
    runner.jobs = {j["ticket"]: j for j in runner.queue.all()}
    runner.refresh_queued(mod.load_config(runner.conf), mod.Guard(0.0, 0.9))
    return runner.queue.read("E2")

def c31():
    j = forecast(*est_queue("est31"))
    need(j["state"] == "queued" and j.get("position") == 1 and j["estimated_start"] is None,
         "state %r, position %r, estimated_start %r" % (j["state"], j.get("position"), j["estimated_start"]))

def c32():
    mod, runner = est_queue("est32")
    forecast(mod, runner)
    with open(runner.q.parent / "queue-history.jsonl", "a") as f:
        f.write(json.dumps({"hkey": "k-est1", "class": "dev", "cpu_seconds": 2, "wall_seconds": 5, "finished": 1}) + "\n")
    got = forecast(mod, runner)["estimated_start"]
    need(got is not None and abs(got - (T + 5)) <= 0.5, "estimated_start %r, want about %r" % (got, T + 5))

def swap(name, st, hold):
    s = S(name)
    need(job(s, "D1")["state"] == st and s["hb"]["swap_hold"] is hold,
         "D1 %r, swap_hold %r" % (job(s, "D1")["state"], s["hb"]["swap_hold"]))

def c38():
    s = S("warm-1")
    need(s["warm_ready"] == "0", "warm.ready did not appear before the readiness deadline")
    j = job(s, "W1")
    need(s["hb"] is not None and j["state"] == "queued" and j.get("position") == 1,
         "runner %r, W1 %r at position %r" % (s["hb"] is not None, j["state"], j.get("position")))

def heartbeat_of(name, ready_key, want, pid_key):
    s = S(name)
    need(s[ready_key] == want, "readiness outcome: %s" % s[ready_key])
    need(s["hb"] is not None and s["hb"]["pid"] == int(s[pid_key]),
         "heartbeat pid %r, %s %r" % (s["hb"] and s["hb"].get("pid"), pid_key, s[pid_key]))

def untouched(t):
    """Job file t of the noenv scenario is byte-for-byte as written, and the runner ran (it wrote its heartbeat)."""
    need(S("noenv")["hb"] is not None, "the runner wrote no heartbeat")
    sc = os.path.join(os.path.dirname(SNAP), "noenv")
    before = open(os.path.join(sc, "before", t + ".json"), "rb").read()
    p = os.path.join(sc, "run", "queue", t + ".json")
    after = open(p, "rb").read() if os.path.exists(p) else None
    need(after == before, "%s.json was %s" % (t, "removed" if after is None else "changed"))

def big(name):
    s = S(name)
    need(s["brc"] == "0", "runner exit %r" % s["brc"])
    need(running(s) == ["D1"], "running %r" % running(s))

def tm_lines():
    """The argv lines the stub tmutil has recorded, one per call."""
    p = os.path.join(os.path.dirname(SNAP), "tm.log")
    return open(p).read().splitlines() if os.path.exists(p) else []

CHECKS = [
    (1, "a finished run job has every S-16 field and empty env", c01),
    (2, "a finished run job reads done, exit 0, result PASS from its record; no record at its start",
     lambda: has("basic", "T1", state="done", exit=0, result="PASS", record_mtime=None)),
    (3, "the job's command runs once: one marker line",
     lambda: need(len(S("basic")["marks"].get("T1", [])) == 1, "marker lines %r" % S("basic")["marks"].get("T1"))),
    (4, "no temporary job file is left and every job file parses", c04),
    (5, "the child sees CODETEAM_SLOT_HELD=1, CODETEAM_BUILDQ_TICKET and the submitter's environment",
     lambda: need((marker().get("held"), marker().get("ticket"), marker().get("foo")) == ("1", "T1", "bar"),
                  "child saw %r" % marker())),
    (6, "the child of a dev job runs at nice 10", lambda: need(marker().get("nice") == "10", "marker %r" % marker())),
    (7, "the child's pid is the job's pid",
     lambda: need(marker().get("pid") == str(T1().get("pid")), "child %r, job pid %r" % (marker(), T1().get("pid")))),
    (8, "the child's working directory is the job's worktree",
     lambda: need(marker().get("cwd") == os.path.realpath(T1()["worktree"]),
                  "child %r, worktree %r" % (marker(), T1()["worktree"]))),
    (9, "queue-runner.json is the heartbeat beside the queue, with its fields, a current beat and no load fields", c09),
    (10, "a finished job has position null", lambda: has("basic", "T1", position=None)),
    (11, "budget 1: a post job starts while a newer dev job waits",
     lambda: (has("order-2", "P1", state="running"), has("order-2", "D2", state="queued"))),
    (12, "the post job starts before the newer dev job",
     lambda: started("order-final", "P1", "D2.started", lambda a, b: a < b)),
    (13, "the post job starts no later than the first dev job's finish",
     lambda: started("order-final", "P1", "D1.finished", lambda a, b: a <= b)),
    (14, "the newer dev job starts after the first dev job finishes (the budget)",
     lambda: started("order-final", "D2", "D1.finished", lambda a, b: a >= b)),
    (15, "budget 2: two dev jobs run at once",
     lambda: (need(running(S("full-1")) == ["D1", "D2"], "running %r" % running(S("full-1"))),
              has("full-1", "D3", state="queued"))),
    (16, "a full job starts no later than the next dev finish", c16),
    (17, "a dev job queued behind the full job starts after it",
     lambda: started("full-final", "D3", "F1.started", lambda a, b: a > b)),
    (18, "budget 6: six dev jobs run at once (dev has no ceiling)", lambda: nrun("six", 6)),
    (19, "post ceiling 2: two post jobs run, the third waits",
     lambda: (need(len([t for t in running(S("ceiling")) if t.startswith("P")]) == 2,
                   "running %r" % running(S("ceiling"))), has("ceiling", "P3", state="queued"))),
    (20, "queue.toml's budget beats CODETEAM_BUILD_BUDGET", lambda: nrun("budget_toml", 3)),
    (21, "CODETEAM_BUILD_BUDGET is the budget when queue.toml has none", lambda: nrun("budget_env", 2)),
    (22, "the budget is 6 when neither is set", lambda: nrun("budget_default", 6)),
    (23, "round-robin among running teams: places A2 1, B2 2, A3 3, not submission order", c23),
    (24, "round-robin among running teams: A2 and B2 take the room, A3 waits",
     lambda: (need(running(S("rr-final")) == ["A1", "A2", "B1", "B2"], "running %r" % running(S("rr-final"))),
              has("rr-final", "A3", state="queued"))),
    (25, "cost is the median of the last 5 cpu/wall ratios (3.0, not the 4.0 of all seven)",
     lambda: need(abs(job(S("cost-1"), "M1")["cost"] - 3.0) < 1e-9, "M1 cost %r" % job(S("cost-1"), "M1")["cost"])),
] + [(n, label, lambda t=t, c=c: has("cost-1", t, cost=c)) for n, label, t, c in [
    (26, "cost clamps up to 1 below a ratio of 1", "L1", 1),
    (27, "cost clamps down to the budget above it", "H1", 6),
    (28, "an empty key takes its history from the \"suite <command>\" line (cost 2)", "S1", 2),
    (29, "a dev job with no record costs 1", "N1", 1),
    (30, "a full job with no record costs 4", "F1", 4),
]] + [
    (31, "a queued job with no history has a null estimated_start", c31),
    (32, "a queued job's estimated_start is the running start plus its median wall, refreshed each decision", c32),
] + [(n, "load 500 over load_max 10 never holds a %s start" % cls, lambda t=t: has("load", t, state="running"))
     for n, cls, t in [(33, "dev", "D1"), (34, "pre", "P1"), (35, "full", "F1")]] + [
    (36, "swap over swap_max holds a dev start", lambda: swap("swap-1", "queued", True)),
    (37, "when swap drops, the held dev job starts", lambda: swap("swap-2", "running", False)),
    (38, "a warm lock held by flock holds its job", c38),
    (39, "when the warm lock is released, its job starts", lambda: has("warm-2", "W1", state="running")),
    (40, "a second runner exits 0 at once, silently",
     lambda: need(S("one-b")["brc"] == "0" and S("one-b")["bout"].strip() == "",
                  "exit %r, output %r" % (S("one-b")["brc"], S("one-b")["bout"]))),
    (41, "the second runner leaves the first runner's heartbeat", lambda: heartbeat_of("one-b", "ready", "beat", "apid")),
    (42, "--standby waits while another runner holds the queue",
     lambda: (heartbeat_of("one-s1", "ready", "beat", "apid"),
              need(S("one-s1")["salive"] == "yes", "standby alive %r" % S("one-s1")["salive"]))),
    (43, "--standby takes over when the runner holding the queue dies",
     lambda: heartbeat_of("one-s2", "takeover", "took_over", "spid")),
    (44, "the runner creates the queue folder 0700",
     lambda: need(S("mode-1").get("q_mode") == "700", "queue folder mode %r" % S("mode-1").get("q_mode"))),
    (45, "files the runner writes in the queue are 0600",
     lambda: need(all(m == "600" for m in S("mode-2")["files"].values()) and "M1.json" in S("mode-2")["files"],
                  "modes %r" % S("mode-2")["files"])),
    (46, "a queued job behind a held warm lock has hold warm", lambda: has("warm-1", "W1", hold="warm")),
    (47, "no job is held by load: dev, pre and full started under load have hold null",
     lambda: [has("load", t, hold=None) for t in ("D1", "P1", "F1")]),
    (48, "a dev job held by swap has hold swap", lambda: has("swap-1", "D1", hold="swap")),
    (49, "hold is null once the job starts", lambda: (has("warm-2", "W1", hold=None), has("swap-2", "D1", hold=None))),
    (50, "a wrong-typed queue.toml gives defaults, load_max is ignored, and a job file missing its keys is skipped",
     lambda: (nrun("cfg", 6), need(S("cfg")["hb"]["budget"] == 6, "budget %r" % S("cfg")["hb"]["budget"]),
              need(job(S("cfg"), "BAD") == {"ticket": "BAD"}, "BAD became %r" % job(S("cfg"), "BAD")))),
    (52, "a running slot job keeps its env ({})", lambda: has("env", "S", state="running", env={})),
    (53, "a run job whose tool cannot start is broken, with a reason and empty env",
     lambda: (broken("env", "B"), has("env", "B", env={}))),
] + [(n, "a %s run job with no env is skipped and left byte-for-byte" % st, lambda t=t: untouched(t))
     for n, st, t in [(54, "running", "NR"), (55, "done", "ND"), (56, "broken", "NB")]] + [
    (57, "a 400-digit budget does not stop the runner: exit 0, the queued job starts",
     lambda: (need(isinstance(S("bigbudget")["hb"], dict), "no queue-runner.json beside the queue"), big("bigbudget"))),
    (58, "a 400-digit budget gives the heartbeat budget 6; load_max is ignored (not in the heartbeat)",
     lambda: need(S("bigbudget")["hb"].get("budget") == 6 and "load_max" not in S("bigbudget")["hb"],
                  "heartbeat %r" % S("bigbudget")["hb"])),
    (59, "a 400-digit guaranteed share gives dev its default: one dev job starts at budget 1", lambda: big("bigclass")),
    (60, "a child that exits 0 with no fresh record is broken: process gone without a fresh record",
     lambda: broken("settle", "SIL", "process gone without a fresh record")),
    (61, "a child answering from an older record is done: answered, PASS, no history line",
     lambda: answered_from_record(S("settle"), "ANS")),
    (62, "a child answering with a restamp is done: answered, PASS, no history line",
     lambda: answered_from_record(S("settle"), "RST")),
    (63, "the runner makes no tmutil call, including the one that creates the queue folder",
     lambda: (need(S("mode-1")["q_exists"] is True, "the runner did not create the queue folder"),
              need(not tm_lines(), "tmutil was called: %r" % tm_lines()))),
    (64, "fifty finished job files and two queued dev jobs: one --once starts both",
     lambda: need(running(S("done50")) == ["Q1", "Q2"] and
                  len([j for j in S("done50")["jobs"].values() if j.get("state") == "done"]) == 50,
                  "running %r" % running(S("done50")))),
]
PY

tm_stub "$tmp/stub"
# The hold cap: sc_order and sc_full release their held jobs after two --once runners capped at 60 s each, about
# 120 s after the hold starts, so 300 s ends only a hold nothing will release.
zone_tool_stub 300
# Tools for the child-exit checks: one writes nothing, one answers from an older record, one restamps its record.
printf '#!/bin/sh\nexit 0\n' > "$tmp/stub/zone-silent"
printf '#!/bin/sh\necho "zone-test: PASS at 12:00 already recorded for this exact code; not run again"\nexit 0\n' \
  > "$tmp/stub/zone-answer-old"
cat > "$tmp/stub/zone-restamp" <<'SH'
#!/bin/sh
while [ $# -gt 0 ] && [ "$1" != "--" ]; do shift; done
[ $# -gt 0 ] && shift
echo "zone-test: PASS at 12:00 already recorded; nothing these tests touch has changed since; not run again"
printf '{"result": "PASS", "exit": 0, "cpu_seconds": 1, "seconds": 1}\n' > "$3"
exit 0
SH
chmod +x "$tmp/stub/zone-silent" "$tmp/stub/zone-answer-old" "$tmp/stub/zone-restamp"

# Stop polling on readiness or exit, keeping the outcome distinct for the snapshot's checks.
hb_or_exited() {
  if test -e "$1/run/queue-runner.json"; then ready=beat
  elif exited "$2"; then ready=exited
  else return 1; fi
}
took_over() {
  if grep -Eq "\"pid\": *$2[^0-9]" "$1/run/queue-runner.json" 2>/dev/null; then takeover=took_over
  elif exited "$2"; then takeover=exited
  else return 1; fi
}
# Each scenario runs in $sc, a fresh scenario folder named after it (run_scenario); sc_mode removes its queue folder.
B1="CODETEAM_BUILD_BUDGET=1" B2="CODETEAM_BUILD_BUDGET=2" B6="CODETEAM_BUILD_BUDGET=6"

# simple NAME BUDGET TOML PREFIX COUNT CLASS: queue.toml from the printf format TOML (its %s is 399 zeros), COUNT
# 3-second jobs of CLASS, one --once (with CODETEAM_BUILD_BUDGET=BUDGET when BUDGET is set), then a snapshot with
# the runner's exit as brc.
simple() {
  local brc
  [ -z "$3" ] || printf "$3" "$(printf '%0399d' 0)" > "$sc/run/queue.toml"
  pyl mkjobs "$sc" "$(pyl many "$4" "$5" 3 "$6")"
  RUNENV="${2:+CODETEAM_BUILD_BUDGET=$2}" once "$sc"
  brc=$?
  snap "$1" "$sc" brc="$brc"
}

sc_basic() {
  pyl mkjobs "$sc" '[{"ticket":"T1","submitted":1000,"sleep":0.3}]'
  loop "$sc"
  snap basic "$sc"
}

sc_order() {
  pyl mkjobs "$sc" '[{"ticket":"D1","team":"team-a","submitted":1000,"sleep":"hold"}]'
  RUNENV=$B1 once "$sc"
  # One team throughout: a team with nothing running would start at once under the team guarantee (D555), and
  # this scenario is about the class order and the budget.
  pyl mkjobs "$sc" '[{"ticket":"P1","class":"post","team":"team-a","submitted":1001,"sleep":0.2},{"ticket":"D2","team":"team-a","submitted":1002,"sleep":0.2}]'
  RUNENV=$B1 once "$sc"
  snap order-2 "$sc"
  touch "$sc/release/D1"
  RUNENV=$B1 loop "$sc"
  snap order-final "$sc"
}

sc_full() {
  pyl mkjobs "$sc" '[{"ticket":"D1","team":"team-a","submitted":1000,"sleep":"hold"},{"ticket":"D2","team":"team-a","submitted":1001,"sleep":"hold"},{"ticket":"D3","team":"team-a","submitted":1002,"sleep":0.2}]'
  RUNENV=$B2 once "$sc"
  snap full-1 "$sc"
  pyl mkjobs "$sc" '[{"ticket":"F1","class":"full","team":"team-b","submitted":1003,"sleep":0.3}]'
  RUNENV=$B2 once "$sc"
  snap full-2 "$sc"
  touch "$sc/release/D1" "$sc/release/D2"
  RUNENV=$B2 loop "$sc"
  snap full-final "$sc"
}

sc_rr() {
  # Round robin decides only among teams that already run a job: a team with nothing running starts at once under
  # the team guarantee (D555). A1 and B1 start that way (A1 first, so team-a's last start is the older one).
  pyl mkjobs "$sc" '[{"ticket":"A1","team":"team-a","submitted":1000,"sleep":"hold"},{"ticket":"B1","team":"team-b","submitted":1001,"sleep":"hold"}]'
  RUNENV=$B2 once "$sc"
  pyl mkjobs "$sc" '[{"ticket":"A2","team":"team-a","submitted":1002,"sleep":"hold"},{"ticket":"A3","team":"team-a","submitted":1003,"sleep":"hold"},{"ticket":"B2","team":"team-b","submitted":1004,"sleep":"hold"}]'
  RUNENV=$B2 once "$sc"
  snap rr-1 "$sc"
  RUNENV="CODETEAM_BUILD_BUDGET=4" once "$sc"
  snap rr-final "$sc"
  touch "$sc/release/A1" "$sc/release/A2" "$sc/release/A3" "$sc/release/B1" "$sc/release/B2"
}

sc_cost() {
  local hist="$sc/run/queue-history.jsonl" c
  # k-med: seven lines, ratios 5 6 1 2 3 4 5; the median of the last five is 3.
  for c in 50 60 10 20 30 40 50; do
    printf '{"hkey": "k-med", "class": "dev", "cpu_seconds": %s, "wall_seconds": 10, "finished": 1}\n' "$c" >> "$hist"
  done
  printf '%s\n' '{"hkey": "k-low", "class": "dev", "cpu_seconds": 2, "wall_seconds": 10, "finished": 1}' >> "$hist"
  printf '%s\n' '{"hkey": "k-high", "class": "dev", "cpu_seconds": 90, "wall_seconds": 10, "finished": 1}' >> "$hist"
  printf '{"hkey": "suite 0.1 %s %s", "class": "dev", "cpu_seconds": 20, "wall_seconds": 10, "finished": 1}\n' \
    "$sc/marks/S1" "$sc/records/S1.json" >> "$hist"
  pyl mkjobs "$sc" '[{"ticket":"M1","key":"k-med","submitted":1001},{"ticket":"L1","key":"k-low","submitted":1002},{"ticket":"H1","key":"k-high","submitted":1003},{"ticket":"S1","key":"","sleep":0.1,"submitted":1004},{"ticket":"N1","submitted":1005},{"ticket":"F1","class":"full","key":"k-fnone","submitted":1006}]'
  RUNENV=$B6 once "$sc"
  snap cost-1 "$sc"
}

sc_load() {
  # The first word is ignored and swap is 0; the scenario also gives the jobs room in the budget.
  printf 'load_max = 10\n' > "$sc/run/queue.toml"
  printf '500\n0\n' > "$sc/load"
  pyl mkjobs "$sc" '[{"ticket":"D1","submitted":1000},{"ticket":"P1","class":"pre","team":"team-b","submitted":1001},{"ticket":"F1","class":"full","team":"team-c","submitted":1002}]'
  RUNENV=$B6 once "$sc"
  snap load "$sc"
}

sc_swap() {
  printf 'swap_max = 0.9\n' > "$sc/run/queue.toml"
  printf '1\n0.95\n' > "$sc/load"
  pyl mkjobs "$sc" '[{"ticket":"D1","submitted":1000}]'
  RUNENV=$B6 once "$sc"
  snap swap-1 "$sc"
  printf '1\n0.1\n' > "$sc/load"
  RUNENV=$B6 once "$sc"
  snap swap-2 "$sc"
}

sc_warm() {
  local lock="$sc/warm.lock" hold warm_ready
  pyl mkjobs "$sc" "[{\"ticket\":\"W1\",\"submitted\":1000,\"warm_lock\":\"$lock\"}]"
  "$py" -I -c 'import fcntl, os, sys, time
fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o600)
fcntl.flock(fd, fcntl.LOCK_EX)
open(sys.argv[2], "w").close()
time.sleep(600)' "$lock" "$sc/warm.ready" >/dev/null 2>&1 &
  hold=$!
  within 30 test -e "$sc/warm.ready"
  warm_ready=$?
  once "$sc"
  snap warm-1 "$sc" warm_ready="$warm_ready"
  kill "$hold" 2>/dev/null || :
  wait "$hold" 2>/dev/null || :
  once "$sc"
  snap warm-2 "$sc"
}

sc_one() {
  local a s out brc ready=timeout takeover=timeout
  ( EXEC=exec RUNENV="CODETEAM_BUILDQ_IDLE_EXIT=0" rn "$sc" >/dev/null 2>&1 ) &
  a=$!
  within 30 hb_or_exited "$sc" "$a"
  out="$(RUNWRAP="/usr/bin/timeout 30" rn "$sc" 2>&1)"
  brc=$?
  snap one-b "$sc" brc="$brc" bout="$out" apid="$a" ready="$ready"
  ( EXEC=exec RUNENV="CODETEAM_BUILDQ_IDLE_EXIT=1" rn "$sc" --standby >/dev/null 2>&1 ) &
  s=$!
  # Negative window: standby must not exit; slowness cannot fail it. This alone does not prove it reached the lock.
  sleep 0.3
  snap one-s1 "$sc" apid="$a" spid="$s" ready="$ready" salive="$(kill -0 "$s" 2>/dev/null && echo yes || echo no)"
  kill -9 "$a" 2>/dev/null || :
  wait "$a" 2>/dev/null || :
  within 30 took_over "$sc" "$s"
  snap one-s2 "$sc" spid="$s" takeover="$takeover"
  kill "$s" 2>/dev/null || :
}

sc_mode() {
  rm -rf "$sc/release" "$sc/run/queue"
  once "$sc"
  snap mode-1 "$sc"
  pyl mkjobs "$sc" '[{"ticket":"M1","submitted":1000,"sleep":0.2}]'
  loop "$sc"
  snap mode-2 "$sc"
}

sc_cfg() {
  printf 'classes = 3\nbudget = "x"\nload_max = [1]\n' > "$sc/run/queue.toml"
  pyl mkjobs "$sc" "$(pyl many D 7 3 dev)"
  printf '{"ticket": "BAD"}' > "$sc/run/queue/BAD.json"
  once "$sc"
  snap cfg "$sc"
}

sc_env() {
  local live
  # Keep the slot alive across the decision; the scratch argument also lets cleanup find it on failure.
  "$py" -I -c 'import time; time.sleep(600)' "$sc/slot" >/dev/null 2>&1 &
  live=$!
  pyl mkjobs "$sc" "[{\"ticket\":\"R\",\"submitted\":1000,\"sleep\":3},{\"ticket\":\"B\",\"submitted\":1001,\"tool\":\"$sc/nonexistent\"},{\"ticket\":\"S\",\"kind\":\"slot\",\"tool\":\"cargo\",\"command\":[\"cargo\",\"build\"],\"key\":\"slot cargo\",\"record\":null,\"env\":{},\"submitted\":1002,\"pid\":$live}]"
  once "$sc"
  snap env "$sc"
  kill "$live" 2>/dev/null || :
  wait "$live" 2>/dev/null || :
}

sc_settle() {
  printf '{"result": "PASS", "exit": 0, "cpu_seconds": 1, "seconds": 1}\n' | tee "$sc/records/ANS.json" > "$sc/records/RST.json"
  pyl mkjobs "$sc" "[{\"ticket\":\"SIL\",\"tool\":\"$tmp/stub/zone-silent\",\"submitted\":1000},{\"ticket\":\"ANS\",\"tool\":\"$tmp/stub/zone-answer-old\",\"submitted\":1001},{\"ticket\":\"RST\",\"tool\":\"$tmp/stub/zone-restamp\",\"submitted\":1002}]"
  loop "$sc"
  snap settle "$sc"
}

sc_noenv() {
  local t
  mkdir -p "$sc/before"
  printf 'retention_hours = 1\n' > "$sc/run/queue.toml"
  pyl mkjobs "$sc" '[{"ticket":"NR","state":"running","pid":null,"started":900,"submitted":800,"noenv":true},{"ticket":"ND","state":"done","exit":0,"result":"PASS","started":1,"finished":1,"submitted":1,"noenv":true},{"ticket":"NB","state":"broken","reason":"x","started":1,"finished":1,"submitted":1,"noenv":true}]'
  for t in NR ND NB; do cp "$sc/run/queue/$t.json" "$sc/before/$t.json"; done
  once "$sc"
  snap noenv "$sc"
}

sc_done50() {
  pyl done "$sc" 50
  pyl mkjobs "$sc" '[{"ticket":"Q1","team":"team-a","submitted":1000,"sleep":3},{"ticket":"Q2","team":"team-b","submitted":1001,"sleep":3}]'
  once "$sc"
  snap done50 "$sc"
}

# run_scenario NAME COMMAND...: runs COMMAND in a fresh $tmp/NAME and writes its exit to $tmp/status/NAME. ERR
# inheritance keeps a failed intermediate step (including a command substitution) from being masked by a later
# successful snapshot. Expected failures, such as waiting for a killed child, are explicitly ignored.
run_scenario() {
  trap - EXIT
  local name=$1 sc="$tmp/$1" rc
  shift
  newsc "$sc"
  set -E
  trap 'printf "%s\n" "$?" > "$tmp/status/$name.failed"' ERR
  "$@"
  rc=$?
  trap - ERR
  if [ -f "$tmp/status/$name.failed" ]; then read -r rc < "$tmp/status/$name.failed"; fi
  printf '%s\n' "$rc" > "$tmp/status/$name"
  return "$rc"
}

mkdir -p "$tmp/status"
names=""
for s in basic order cfg full rr cost load swap warm one mode env settle noenv done50; do
  run_scenario "$s" "sc_$s" &
  scen="$scen $s=$!" names="$names $s"
done
# The one-runner scenarios: NAME|BUDGET|queue.toml format|job prefix|count|class (see simple).
while IFS='|' read -r s budget toml prefix count cls; do
  run_scenario "$s" simple "$s" "$budget" "$toml" "$prefix" "$count" "$cls" </dev/null &
  scen="$scen $s=$!" names="$names $s"
done <<'T'
six|6||S|6|dev
ceiling|6|[classes.post]\nguaranteed = 1\nceiling = 2\n|P|3|post
budget_toml|5|budget = 3\n|D|5|dev
budget_env|2||D|4|dev
budget_default|||D|7|dev
bigbudget||budget = 1%s\nload_max = 10\n|D|1|dev
bigclass|1|[classes.dev]\nguaranteed = 1%s\n|D|2|dev
T
# 480 s is twice the longest scenario's own bounds summed: sc_order and sc_full each run two --once runners capped
# at 60 s and a loop capped at 120 s (240 s); sc_rr is 180 s, sc_warm 150 s, sc_one 90 s. A scenario still running
# then is killed and named; it leaves no status, so the checker fails it too.
check_scenarios 480 $names
