#!/opt/homebrew/bin/python3 -u
"""codeteam-land for a lab team (mode = "lab": base is its integration, checked out in the base checkout) with the
full suite in a local clone ([land.validate], no second machine). Nothing outside a temp folder is touched."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LAND = str(Path(__file__).resolve().parents[1] / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="land-lab-"))
REPO, ROOT = W / "repo", W / "team"
fails = 0


def sh(cmd, cwd=REPO, check=True):
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"setup failed: {cmd}\n{r.stdout}{r.stderr}")
    return r


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


def land(*args, env=None):
    e = {k: v for k, v in os.environ.items() if k != "CODETEAM_SESSION"}
    e.update(env or {})
    return subprocess.run([LAND, str(W / "team.toml"), *args], capture_output=True, text=True, env=e)


def wait_for(cond, secs=120):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(2)
    return False


REPO.mkdir()
(REPO / "A").mkdir()
(REPO / "A" / "value").write_text("1\n")
(REPO / "notes.md").write_text("orchestrator's notes\n")
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init && git branch lane/A")
sh(f"git worktree add -q {ROOT / 'workcrews/A/repo-main-A'} lane/A")
(W / "team.toml").write_text(f'''mode = "lab"
repo = "{REPO}"
base = "main"
lane_branch_prefix = "lane/"
worktree_root = "{ROOT}"
[[lanes]]
name = "A"
path = "A"
[land]
bisect_max_load = 100000   # the test machine's load is no reason to skip bisect here
check = ""
test = "true"
gates = ""
seed_index = false
interface = false
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
bob_notify = "true"
[land.validate]
local = true
path = "{W / 'validate'}"
suite = "test $(cat A/value) -lt 50"
toolchain = ["echo same"]
timeout_s = 60
''')
land("install-hook")
t("alpha-install for a local validate tier creates its clone", land("alpha-install").returncode == 0 and
  (W / "validate" / ".git" / "land-check").exists(), land("alpha-install").stderr)

print("== a lab team lands on base, in its base checkout")
(REPO / "notes.md").write_text("orchestrator's notes, edited and not committed\n")
tree = Path(land("wo-cut", "A", "w1").stdout.strip())
(tree / "A" / "value").write_text("2\n")
sh("git add -A && git -c user.email=t@t -c user.name=l commit -qm w1", cwd=tree)
land("land", "w1"); land("verdict", "w1", "land", env={"CODETEAM_SESSION": "Kong"})
land("queue-run", "--once")
t("main moved by fast-forward and the base checkout's files follow", sh("git show main:A/value").stdout.strip() == "2"
  and (REPO / "A" / "value").read_text().strip() == "2", sh("git log --oneline -2").stdout)
t("the orchestrator's uncommitted edit in another file is kept", "not committed" in (REPO / "notes.md").read_text())
t("a direct move of main is refused by the hook", sh("git -c user.email=t@t -c user.name=t commit -q --allow-empty -m x",
                                                      check=False).returncode != 0)

print("== the local full suite")
t("the landing's hash is checked in the local clone and comes back green",
  wait_for(lambda: (ROOT / "land" / "results.jsonl").exists() and "pass" in (ROOT / "land" / "results.jsonl").read_text()))
land("queue-run", "--once")
t("green is recorded", (ROOT / "land" / "green").exists())

print("== migrate on a lab layout")
r = land("migrate", "plan")
t("plan runs with base as exchange and integration", r.returncode == 0 and "1 standing lane worktrees" in r.stdout, r.stdout + r.stderr)
r = land("migrate", "retire")
t("retire removes the lane worktree and never the base checkout", r.returncode == 0 and REPO.exists() and
  not (ROOT / "workcrews/A/repo-main-A").exists(), r.stdout + r.stderr)

print("== the default tier for a landing team without one")
import importlib.machinery, importlib.util
loader = importlib.machinery.SourceFileLoader("cl", LAND)
spec = importlib.util.spec_from_loader("cl", loader); cl = importlib.util.module_from_spec(spec); loader.exec_module(cl)
(W / "bare.toml").write_text(f'repo = "{REPO}"\nworktree_root = "{W / "t2"}"\n[[lanes]]\nname = "A"\npath = "A"\n[land]\nenabled = true\n')
a = cl.alpha_cfg(cl.Team(str(W / "bare.toml"), create=False))
t("enabled with no tier: a local clone running full-suite at class full", a and a.get("local") and "full-suite" in a["suite"], a)

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
