#!/opt/homebrew/bin/python3 -u
"""codeteam-land, phase 1 second step: alphallm validation (a second clone on this machine stands in for alphallm),
green-only promote, bisect-and-revert of a red landing, the toolchain check, Kong-late, and the interface rule's
declaration test. Nothing outside a temp folder is touched."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
LAND = str(HERE / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="land-alpha-"))
REPO, ALPHA = W / "repo", W / "alpha"
LAND_DIR = W / "team" / "land"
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


def wo(zone, name, path, text, review=True):
    tree = Path(land("wo-cut", zone, name).stdout.strip())
    (tree / path).write_text(text + "\n")
    sh(f"git add -A && git -c user.email=t@t -c user.name=l commit -qm {name}", cwd=tree)
    land("land", name)
    if review:
        land("verdict", name, "land", "--reason", "ok", env={"CODETEAM_SESSION": "Kong"})


def results():
    p = LAND_DIR / "results.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


def wait_for(cond, secs=240):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(2)
    return False


def integ(path):
    return sh(f"git show integration:{path}").stdout.strip()


def notes():
    p = W / "notify.log"
    return p.read_text() if p.exists() else ""


REPO.mkdir()
(REPO / "A").mkdir()
(REPO / "A" / "Cargo.toml").write_text('[package]\nname = "a"\n')
(REPO / "A" / "value").write_text("1\n")
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init && git branch integration")
sh(f"git clone -q {REPO} {ALPHA}", cwd=W)
MANIFEST = f'''repo = "{REPO}"
integration = "integration"
worktree_root = "{W / 'team'}"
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
review_timeout_min = 0.05
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
bob_notify = "echo BOB {{title}} {{body}} >> {W / 'notify.log'}"
[land.alphallm]
local = true
host = "local"
path = "{ALPHA}"
suite = "test $(cat A/value) -lt 50"
toolchain = ["echo tc-$LAND_TC"]
timeout_s = 120
'''
(W / "team.toml").write_text(MANIFEST)
os.environ["LAND_TC"] = "same"
land("install-hook")
t("alpha-install puts land-check in the clone", land("alpha-install").returncode == 0 and
  (ALPHA / ".git" / "land-check").exists())

print("== green, promote")
wo("A", "g1", "A/value", "2"); land("queue-run", "--once")
t("a landing sends its hash to alphallm, which runs the full suite",
  wait_for(lambda: len(results()) >= 1) and results()[0]["result"] == "pass", results())
land("queue-run", "--once")
t("a pass marks the hash green", (LAND_DIR / "green").exists())
r = land("promote")
t("promote takes the green hash to main", r.returncode == 0 and sh("git show main:A/value").stdout.strip() == "2", r.stderr)
r = land("promote", sh("git rev-parse integration~0").stdout.strip() + "0")
t("promote refuses a hash that is not green", r.returncode == 5)

print("== red: bisect and revert")
wo("A", "r1", "A/value", "4"); land("queue-run", "--once")
wait_for(lambda: len(results()) >= 2)
land("queue-run", "--once")
wo("A", "bad", "A/value", "60"); land("queue-run", "--once")
t("a landing that breaks the full suite comes back red",
  wait_for(lambda: any(x["result"] == "fail" for x in results())), results())
land("queue-run", "--once")                    # results-watch starts the bisect in the background
t("the bisect names the culprit and queues its revert, already approved",
  wait_for(lambda: "revert-bad:land" in land("queue").stdout, 300), land("queue").stdout)
land("queue-run", "--once")
t("the revert lands: integration is back to the last good value", integ("A/value") == "4", integ("A/value"))
t("the culprit's zone and Bob were told", "bad broke integration" in notes() and "BOB" in notes())

print("== toolchain")


def alpha_idle():
    import fcntl
    with open(LAND_DIR / "alpha.lock", "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f, fcntl.LOCK_UN)
            return True
        except BlockingIOError:
            return False


tip0 = sh("git rev-parse integration").stdout.strip()
wait_for(lambda: alpha_idle() and any(x["hash"] == tip0 for x in results()))    # the revert's own check is done
(W / "team.toml").write_text(MANIFEST.replace("[land.alphallm]\n", '[land.alphallm]\nremote_env = { LAND_TC = "other" }\n'))
tip = sh("git rev-parse integration").stdout.strip()
(LAND_DIR / "results.jsonl").write_text("".join(json.dumps(x) + "\n" for x in results() if x["hash"] != tip))
(LAND_DIR / "results.seen").write_text(str(len(results())))
(LAND_DIR / "alpha-latest").write_text(tip + "\n")
land("alpha-run")
last = next((x for x in reversed(results()) if x["hash"] == tip), {})
t("a toolchain mismatch refuses the run and says why", last.get("result") == "toolchain" and
  "toolchain differs" in last.get("detail", ""), last)
land("queue-run", "--once")
t("and the orchestrator and Bob are told it was not run", "could not run on" in notes())
(W / "team.toml").write_text(MANIFEST)

print("== Kong late")
wo("A", "late", "A/value", "5", review=False)
time.sleep(4)
land("queue-run", "--once")
t("a review past the time limit is told to the orchestrator and Bob", "Kong has not answered on late" in notes())

print("== interface rule (A1)")
loader = importlib.machinery.SourceFileLoader("cl", LAND)
spec = importlib.util.spec_from_loader("cl", loader)
cl = importlib.util.module_from_spec(spec)
loader.exec_module(cl)
src = ["pub fn open(path: &str,", "           timeout: u32) -> Store {", "    let x = 1;", "    x", "}"]
seed = {"path": "s.rs", "span": "L1-L5", "kind": "function", "name": "open"}
t("a changed signature line is a declaration change", cl.declaration_changed(seed, {"s.rs": {2}}, lambda p: src))
t("a body-only edit is not", not cl.declaration_changed(seed, {"s.rs": {3}}, lambda p: src))
blast_changed = [{"path": "s.rs", "hunks": [{"lines": [{"n": 2, "sign": "+"}, {"n": None, "sign": "-"}]}]}]
t("blast's changed hunks give the new-side lines", cl.plus_lines(blast_changed) == {"s.rs": {2}})

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
