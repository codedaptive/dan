#!/opt/homebrew/bin/python3 -u
"""2026-11-09 (Bob: tessera used 540 GB of disk; moot's gate ran two hours and timed out): the watchdog removes the
build output of idle work order trees when the disk runs low; the build queue gives the landing gate's jobs more
compile threads and the CPU ahead of leads' own builds. Throwaway folders only."""
import json
import os
import runpy
import subprocess
import sys
import tempfile
import time
from pathlib import Path

load = runpy.run_path(str(Path(__file__).resolve().parents[1] / "buildq-pysetup.py"))["load"]
wd = load("codeteam-watchdog", "wd")
bq = load("codeteam-buildq", "bq")
W = Path(tempfile.mkdtemp(prefix="disk-and-gate-"))
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


teams, q, root = W / "teams", W / "queue", W / "team-x"
teams.mkdir(); q.mkdir(); (root / "land" / "wo").mkdir(parents=True)
(teams / "x.toml").write_text(f'repo = "{W}"\nworktree_root = "{root}"\n[land]\n')
old = time.time() - 7200


def tree(name, age, busy=False, landed=False):
    tr = root / "wo" / "z" / name
    tr.mkdir(parents=True)
    subprocess.run(f"git init -q && git -c user.email=t@t -c user.name=t commit -q --allow-empty -m i "
                   f"--date=@{int(age)}", shell=True, cwd=tr, env=dict(os.environ, GIT_COMMITTER_DATE=f"@{int(age)}"))
    (tr / "target" / "debug").mkdir(parents=True)
    (tr / "target" / "debug" / "big").write_text("x" * 1000)
    for p in [tr / ".git" / "index", tr / "target" / "debug" / "big", tr / "target" / "debug", tr / "target"]:
        if p.exists():
            os.utime(p, (age, age))
    rec = root / "land" / "wo" / (f"{name}.landed.json" if landed else f"{name}.json")
    rec.write_text(json.dumps({"wo": name, "tree": str(tr)}))
    if busy:
        (q / f"{name}.json").write_text(json.dumps({"state": "running", "worktree": str(tr)}))
    return tr


idle = tree("idle", old)
edited = tree("edited", old)
(edited / "notes.txt").write_text("a lead's edit, not built, not staged\n")
warm = tree("warm", old)
import fcntl
gd = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-dir"], cwd=warm, capture_output=True,
                    text=True).stdout.strip()
lockfd = os.open(os.path.join(gd, "codeteam-warm.lock"), os.O_RDWR | os.O_CREAT)
fcntl.flock(lockfd, fcntl.LOCK_EX)
stray = tree("stray", old)
(root / "land" / "wo" / "stray.json").unlink()      # a cancelled start: a tree with no record
recent = tree("recent", time.time())
busy = tree("busy", old, busy=True)
print("== the disk sweep")
t("nothing is removed while there is room",
  wd.sweep_disk(teams, q, min_gb=150, land_min_gb=150, idle_s=1800, free=lambda: 500,
                devlop=W / "none", agents=W / "none") == []
  and (idle / "target").is_dir())
# the sweep empties the trash with a detached process it does not wait for; record every process it starts, so
# the check below can wait for each one to end
started, popen = [], subprocess.Popen


class Spy(popen):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        started.append(self)


subprocess.Popen = Spy
try:
    lines = wd.sweep_disk(teams, q, min_gb=150, land_min_gb=150, idle_s=1800, free=lambda: 20,
                          devlop=W / "none", agents=W / "none")
finally:
    subprocess.Popen = popen
t("an idle tree's build output goes when the disk is low", not (idle / "target").exists(), lines)
t("a tree touched within the idle time keeps it", (recent / "target").is_dir())
t("a tree with a build queued or running keeps it", (busy / "target").is_dir())
t("a tree with an uncommitted edit inside the idle time keeps it (F-6)", (edited / "target").is_dir())
t("a tree whose warm build holds its lock keeps it (F-6)", (warm / "target").is_dir())
t("a tree with no work order record is swept too", not (stray / "target").exists())
t("the tree itself and its git stay", (idle / ".git").exists())
for proc in started:
    proc.wait()
t("the trash is emptied in the background", not any((root / ".trash").iterdir()),
  list((root / ".trash").iterdir()) if (root / ".trash").exists() else "")

stages = W / "restart" / "stages"
stages.mkdir(parents=True)
runner = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", str(teams / "x.toml")])
try:
    (stages / "1.json").write_text(json.dumps({"stage": "Stage 5", "pid": runner.pid}))
    for label, devlop in [("plain", W / "none"), ("placed copy", W)]:
        if devlop == W:
            placed = root / "team" / "manifest" / "x.toml"
            placed.parent.mkdir(parents=True)
            placed.write_text((teams / "x.toml").read_text())
        target = root / "land" / "itest" / "target"
        (target / "debug").mkdir(parents=True, exist_ok=True)
        (target / "debug" / "big").write_text("x" * 1000)
        for p in (target / "debug" / "big", target / "debug", target):
            os.utime(p, (old, old))
        lines = wd.sweep_disk(teams, q, min_gb=150, land_min_gb=150, idle_s=1800, free=lambda: 20,
                              devlop=devlop, agents=W / "none")
        trash = list((root / ".trash").glob("*-itest-target"))
        t(f"a Stage 5 runner holds its landing clone ({label})", target.is_dir() and not trash,
          f"manifests={[str(m) for m in wd.manifests(teams, devlop)]}, busy={wd.busy_land_clones(stages)}, "
          f"trash={trash}, lines={lines}")
finally:
    runner.terminate()
    runner.wait()

print("== the gate's jobs come first")
c = W / "queue.toml"
c.write_text("budget = 34\n")
t("land_jobs defaults to 6", bq.load_config(c).land_jobs == 6)
c.write_text("budget = 34\nland_jobs = 9\n")
t("queue.toml can set it", bq.load_config(c).land_jobs == 9)
t("the gate runs at normal priority and leads' own builds last",
  bq.CLASS_NICE["land"] == 0 and bq.CLASS_NICE["dev"] == 10 and all(c in bq.CLASS_NICE for c in bq.CLASSES))

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
