#!/opt/homebrew/bin/python3 -u
"""A test run that a time limit ends is not a failure (Bob, 2026-11-09): the landing check goes on without it, and
the orchestrator is told once. A test that gave a wrong answer still fails. A throwaway repo."""
import importlib.machinery
import importlib.util
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
ld = importlib.machinery.SourceFileLoader("cl", str(HOME / "bin" / "codeteam-land"))
sp = importlib.util.spec_from_loader("cl", ld)
cl = importlib.util.module_from_spec(sp)
sys.modules["cl"] = cl
ld.exec_module(cl)
W = Path(tempfile.mkdtemp(prefix="land-unfinished-"))
REPO = W / "repo"
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


(REPO / "A").mkdir(parents=True)
(REPO / "A" / "x").write_text("1\n")
subprocess.run("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm i", shell=True, cwd=REPO)


def team(test):
    (W / "team.toml").write_text(f'''repo = "{REPO}"
worktree_root = "{W / "root"}"
[[lanes]]
name = "A"
path = "A"
[land]
check = ""
gates = ""
test = "{test}"
tests_timeout_s = 2
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
''')
    tm = cl.Team(str(W / "team.toml"), create=True)
    return tm


cl.stop_tree_jobs = lambda lt: None            # no build queue in this test
ok, lines = cl.gate(team("sleep 30"), str(REPO), ["A"])
t("a test run cut by the landing check's time limit does not fail it", ok and any(x.startswith("UNFINISHED tests A") for x in lines), lines)
time.sleep(1)
note = (W / "notify.log").read_text() if (W / "notify.log").exists() else ""
t("the orchestrator is told: not a defect for a coder, move the tests", "ran out of time" in note and "not a defect" in note, note)
cl.gate(team("sleep 30"), str(REPO), ["A"])
time.sleep(1)
t("told once a day for the same zones", (W / "notify.log").read_text().count("ran out of time") == 1)
ok, lines = cl.gate(team("echo zone-test: TIMEOUT '(exit 124)'; exit 124"), str(REPO), ["A"])
t("zone-tool's own TIMEOUT is not a failure either", ok, lines)
ok, lines = cl.gate(team("echo -- idle watch: exit 143 after 900 s; exit 143"), str(REPO), ["A"])
t("nor a run its idle watch stopped", ok, lines)
ok, lines = cl.gate(team("echo 'zone-test: FAIL (exit 1); record x.json'; exit 1"), str(REPO), ["A"])
t("a test that gave a wrong answer still fails the check", not ok and any(x.startswith("FAIL tests A") for x in lines), lines)
ok, lines = cl.gate(team("echo zone-test: TIMEOUT; echo 'zone-test: FAIL (exit 1); record x.json'; exit 1"), str(REPO), ["A"])
t("a cut run that also recorded a failing test fails", not ok, lines)
t("the allowance for tests defaults to 15 minutes", '"tests_timeout_s", 900' in (HOME / "bin" / "codeteam-land").read_text())
print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
