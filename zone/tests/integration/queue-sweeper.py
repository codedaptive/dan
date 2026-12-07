#!/opt/homebrew/bin/python3 -u
"""codeteam-watchdog's queue sweep: a queued build job whose process is gone is cancelled; of the same build running
twice in one tree, the older is stopped; test jobs are left alone (2026-11-08); a job file the build queue pruned
between the sweep listing it and reading it is skipped and the rest are still swept (D418). A throwaway queue folder."""
import importlib, json, os, runpy, signal, subprocess, sys, tempfile, time
from pathlib import Path
wd = runpy.run_path(str(Path(__file__).resolve().parents[1] / "buildq-pysetup.py"))["load"]("codeteam-watchdog", "wd")
importlib.import_module("buildq.watchdog.sweep_queue").notify = lambda *a: None
q = Path(tempfile.mkdtemp(prefix="sweep-")); fails = 0
def t(label, cond, detail=""):
    global fails; print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]")); fails += not cond
def job(ticket, state, pid, cmd=("cargo", "check"), kind="slot", wt="/w/a", sub=0.0, tool="sleep"):
    (q / f"{ticket}.json").write_text(json.dumps({"ticket": ticket, "kind": kind, "class": "dev", "state": state,
        "pid": pid, "command": list(cmd), "worktree": wt, "submitted": sub, "key": "slot cargo", "test_flags": [], "record": None, "tool": tool}))
dead = subprocess.Popen(["true"]); dead.wait()
old = subprocess.Popen(["sleep", "60"]); new = subprocess.Popen(["sleep", "60"]); other = subprocess.Popen(["sleep", "60"])
# stale job files whose pids now belong to other programs: never counted, never signalled. Their stamps are taken
# before s1 and s2 start, so pid_alive(pid, started=submitted) reads each as a reused pid; their command lines name
# the job's tool, so only that reuse check keeps them from being counted
before = time.time() - 3
# each in its own process group, so the clean-up below stops the shell's sleep too
s1, s2 = (subprocess.Popen(["sh", "-c", "sleep 60; : cargo"], start_new_session=True) for _ in range(2))
# a live pid stamped after it started whose command is not the job's tool: only the tool check keeps it from being
# counted as the older copy of old and new's build, and stopped
s3 = subprocess.Popen(["sleep", "60"])
# the live builds' stamps come after every process above started, as a client's do; the offsets sit ahead of the
# clock and only fix the order the sweep compares
base = time.time()
job("20261108-000001-aaaaaa", "queued", dead.pid)
job("20261108-000002-bbbbbb", "running", old.pid, sub=base + 1)
job("20261108-000003-cccccc", "running", new.pid, sub=base + 2)
job("20261108-000004-dddddd", "running", other.pid, cmd=("cargo", "test"), sub=base + 3)
job("20261108-000005-eeeeee", "queued", dead.pid, kind="run")
job("20261108-000006-ffffff", "running", s1.pid, wt="/w/b", sub=before + 1, tool="cargo")
job("20261108-000007-gggggg", "running", s2.pid, wt="/w/b", sub=before + 2, tool="cargo")
job("20261108-000009-iiiiii", "running", s3.pid, sub=base + 0.5, tool="cargo")
# a dangling link is listed and fails to read as a pruned file does, with no timing involved; the listing hands it
# over first, so a sweep that stopped at it would leave every check on the other jobs below failing
GONE = "20261108-000008-hhhhhh.json"
(q / GONE).symlink_to(q / "pruned.json")
listed, glob = [], Path.glob
def gone_first(self, pattern, *args, **kwargs):
    found = sorted(glob(self, pattern, *args, **kwargs), key=lambda p: p.name != GONE)
    listed.extend(p.name for p in found)
    return iter(found)
Path.glob = gone_first
try:
    lines = wd.sweep_queue(q)
finally:
    Path.glob = glob
t("the gone file was listed first, ahead of the jobs still to sweep", listed[:1] == [GONE] and len(listed) == 9, listed)
# the sweep only sends SIGTERM to the older build; wait (bounded) for it to exit before the checks
deadline = time.monotonic() + 30
while old.poll() is None and time.monotonic() < deadline:
    time.sleep(0.05)
t("a queued build whose process is gone is cancelled", json.loads((q / "20261108-000001-aaaaaa.json").read_text())["state"] == "broken", lines)
t("the older of two identical running builds is stopped", old.poll() is not None)
t("the newer one runs on", new.poll() is None)
t("a different build in the same tree runs on", other.poll() is None)
t("a test job is left alone", json.loads((q / "20261108-000005-eeeeee.json").read_text())["state"] == "queued")
t("a pid that started after its job was stamped is never stopped", s1.poll() is None and s2.poll() is None)
t("a process that is not the job's tool is never stopped", s3.poll() is None)
t("a job file gone before it is read is skipped", not any("hhhhhh" in line for line in lines), lines)
for p in (new, other, s3):
    p.kill()
for p in (s1, s2):
    os.killpg(p.pid, signal.SIGKILL)
print("all passed" if not fails else f"{fails} failed"); sys.exit(1 if fails else 0)
