#!/opt/homebrew/bin/python3 -u
"""Stage 6 pieces in a second local clone that need no landing drive: alpha-install puts land-check in the clone,
validation findings are requested once per failure and a nameless failure gives a suite finding, and the
interface rule's declaration test. Nothing outside a temp folder is touched."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[3]
LAND = str(HERE / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="land-alpha-"))
REPO, ALPHA = W / "repo", W / "alpha"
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
    # land-check writes its log under HOME, including when the tier is local.
    e["HOME"] = str(W / "home")
    # That HOME has no .gitconfig, and git refuses even a conflicting merge without a committer identity.
    for k, v in (("GIT_AUTHOR_NAME", "t"), ("GIT_AUTHOR_EMAIL", "t@t"), ("GIT_COMMITTER_NAME", "t"),
                 ("GIT_COMMITTER_EMAIL", "t@t")):
        e.setdefault(k, v)
    e.update(env or {})
    return subprocess.run([LAND, str(W / "team.toml"), *args], capture_output=True, text=True, env=e)


REPO.mkdir()
(REPO / "A").mkdir()
(REPO / "A" / "Cargo.toml").write_text('[package]\nname = "a"\n')
(REPO / "A" / "value").write_text("1\n")
(REPO / "A" / "limit").write_text("50\n")
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init && git branch integration && git branch landing")
sh(f"git clone -q {REPO} {ALPHA}", cwd=W)
MANIFEST = f'''repo = "{REPO}"
integration = "integration"
worktree_root = "{W / 'team'}"
[[lanes]]
name = "A"
path = "A"
[land]
check = ""
test = "true"
gates = ""
seed_index = false
interface = false
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
bob_notify = "echo BOB {{title}} {{body}} >> {W / 'notify.log'}"
[land.alphallm]
local = true
host = "local"
path = "{ALPHA}"
suite = "test $(cat A/value) -lt $(cat A/limit)"
toolchain = ["echo tc-$LAND_TC"]
'''
(W / "team.toml").write_text(MANIFEST)
os.environ["LAND_TC"] = "same"
land("install-hook")
t("alpha-install puts land-check in the clone", land("alpha-install").returncode == 0 and
  (ALPHA / ".git" / "land-check").exists())

loader = importlib.machinery.SourceFileLoader("cl", LAND)
spec = importlib.util.spec_from_loader("cl", loader)
cl = importlib.util.module_from_spec(spec)
loader.exec_module(cl)
team = cl.Team(str(W / "team.toml"))
sent = []
team.notify = lambda to, kind, text: sent.append(text)
tip = sh("git rev-parse integration").stdout.strip()
failed = [{"name": "suite", "result": "fail", "seconds": 1}]
cl.apply_validation_findings(team, tip, failed, "t1")
cl.apply_validation_findings(team, tip, failed, "t2")
t("the same failure is requested once", len(sent) == 1, sent)
cl.apply_validation_findings(team, tip, [{"name": "suite", "result": "pass", "seconds": 1}], "t3")
cl.apply_validation_findings(team, tip, failed, "t4")
t("a failure after a pass gets a new request", len(sent) == 2, sent)
cl.apply_validation_findings(team, tip, [{"name": "suite", "result": "pass", "seconds": 1}], "t5")
t("a failure with no named test still produces a suite finding", cl.validation_tests(
  {"result": "fail", "seconds": 1, "tail": "nothing recognisable"}, None, []) == failed)

print("== interface rule (A1)")
src = ["pub fn open(path: &str,", "           timeout: u32) -> Store {", "    let x = 1;", "    x", "}"]
seed = {"path": "s.rs", "span": "L1-L5", "kind": "function", "name": "open"}
t("a changed signature line is a declaration change", cl.declaration_changed(seed, {"s.rs": {2}}, lambda p: src))
t("a body-only edit is not", not cl.declaration_changed(seed, {"s.rs": {3}}, lambda p: src))
blast_changed = [{"path": "s.rs", "hunks": [{"lines": [{"n": 2, "sign": "+"}, {"n": None, "sign": "-"}]}]}]
t("blast's changed hunks give the new-side lines", cl.plus_lines(blast_changed) == {"s.rs": {2}})

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
