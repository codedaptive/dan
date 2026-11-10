#!/opt/homebrew/bin/python3 -u
"""A red integration (Bob, 2026-11-08: moot's integration failed its own type check and every code landing failed
all day): the gate asks integration alone; when it is red too, queued work stays queued and unblamed, the orchestrator
is told once, only a work order marked fixes-base lands, its builds go ahead of dev, and the fix's landing reopens the
queue. A batch that breaks a green integration still fails as before. A throwaway repo."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

HOME = Path(__file__).resolve().parents[1]
LAND = str(HOME / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="land-base-red-"))
REPO, ROOT, Q = W / "repo", W / "team", W / "buildq"
Q.mkdir()
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


def sh(cmd, cwd=REPO):
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"setup failed: {cmd}\n{r.stdout}{r.stderr}")
    return r


def land(*args, session="orc"):
    e = {k: v for k, v in os.environ.items() if not k.startswith("CODETEAM_")}
    e.update(CODETEAM_SESSION=session, CODETEAM_QUEUE_DIR=str(Q))
    return subprocess.run([LAND, str(W / "team.toml"), *args], capture_output=True, text=True, env=e)


def wo(name, change):
    tree = Path(land("wo-cut", "A", name).stdout.strip())
    change(tree)
    sh("git add -A && git -c user.email=t@t -c user.name=l commit -qm " + name, cwd=tree)
    r = land("land", name)
    assert r.returncode == 0, r.stdout + r.stderr
    land("verdict", name, "land", "--reason", "ok", session="Kong")
    return tree


def integ(path):
    return subprocess.run(["git", "show", f"integration:{path}"], cwd=REPO, capture_output=True, text=True).stdout


def queued():
    return land("queue").stdout


def log():
    return [json.loads(x) for x in (ROOT / "land" / "landed.log").read_text().splitlines() if x.strip()]


REPO.mkdir()
(REPO / "A").mkdir()
(REPO / "A" / "value").write_text("1\n")
(REPO / "A" / "broken").write_text("integration is red\n")
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init && git branch integration")
(W / "team.toml").write_text(f'''repo = "{REPO}"
integration = "integration"
worktree_root = "{ROOT}"
[[lanes]]
name = "A"
path = "A"
[[lanes]]
name = "B"
path = "B"
[land]
check = "test ! -f A/broken || {{ echo 'broken is here'; exit 1; }}"
test = "true"
gates = ""
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
bob_notify = "true"
''')
land("install-hook")

print("== integration red on its own: the batch waits, unblamed")
wo("w1", lambda tr: (tr / "A" / "value").write_text("2\n"))
land("queue-run", "--once")
t("w1 is still queued", " w1:" in queued(), queued())
t("w1 was not failed", not any(r.get("result") for r in log()), log())
t("the red integration is recorded", any(r.get("base_red") for r in log()), log())
t("queue shows integration RED", "RED" in queued(), queued())
import time
time.sleep(1)
note = (W / "notify.log").read_text() if (W / "notify.log").exists() else ""
t("the orchestrator is told", "orc" in note and "fails on its own" in note, note)
t("w1's zone is not told it failed", "did not land" not in note, note)
land("queue-run", "--once")
time.sleep(1)
t("told once per integration hash", (W / "notify.log").read_text().count("fails on its own") == 1)
t("still not failed on a second pass", not any(r.get("result") for r in log()))

print("== only the fix lands, and its builds go ahead")
fix = wo("fix", lambda tr: (tr / "A" / "broken").unlink())
r = land("fixes-base", "fix")
t("fixes-base marks it", r.returncode == 0 and json.loads((ROOT / "land" / "wo" / "fix.json").read_text())["fixes_base"],
  r.stdout + r.stderr)
gd = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-dir"], cwd=fix, capture_output=True,
                    text=True).stdout.strip()
t("its tree asks for class pre", (Path(gd) / "codeteam-class").read_text().strip() == "pre")
ld = importlib.machinery.SourceFileLoader("zt", str(HOME / "bin" / "zone-tool"))
sp = importlib.util.spec_from_loader("zt", ld)
zt = importlib.util.module_from_spec(sp)
ld.exec_module(zt)
here = os.getcwd()
os.chdir(fix)
t("zone-tool raises a dev request there to pre", zt.tree_class("dev") == "pre" and zt.tree_class("full") == "full")
os.chdir(REPO)
t("and leaves other trees at dev", zt.tree_class("dev") == "dev")
os.chdir(here)
land("queue-run", "--once")
t("the fix landed", integ("A/broken") == "", integ("A/broken"))
t("w1 waited for it", integ("A/value") == "1\n")
t("the queue no longer shows RED", "RED" not in queued(), queued())
land("queue-run", "--once")
t("then w1 lands", integ("A/value") == "2\n", queued())

print("== a batch that breaks a green integration fails as before")
wo("w2", lambda tr: (tr / "A" / "broken").write_text("x\n"))
land("queue-run", "--once")
t("w2 is failed by the gate", any(r.get("result") == "the gate failed" and r["wos"] == ["w2"] for r in log()), log()[-2:])
t("and integration is not marked red", "RED" not in queued(), queued())

print("== Kong's findings on the first try")
ld = importlib.machinery.SourceFileLoader("cl", LAND)
sp = importlib.util.spec_from_loader("cl", ld)
cl = importlib.util.module_from_spec(sp)
ld.exec_module(cl)
team = cl.Team(str(W / "team.toml"))
base = subprocess.run(["git", "rev-parse", "integration"], cwd=REPO, capture_output=True, text=True).stdout.strip()
(team.dir / "base-ok").unlink(missing_ok=True)
real_gate = cl.gate
cl.gate = lambda *a, **k: (False, ["FAIL type check (5 s)", "  | timed out after 5 s ([land] step_timeout_s)"])
t("a base check that timed out does not mark integration red (F-1)",
  not cl.check_base(team, str(team.landing), base) and cl.base_red(team) is None)
cl.gate = real_gate
(team.dir / "base-red.json").write_text(json.dumps({"hash": base, "since": "x", "lines": []}))
t("base-clear forgets a red recorded by mistake (F-1)", land("base-clear").returncode == 0 and "RED" not in queued())
src = lambda f: (lambda s: s[s.index("def tree_class"):s.index("\n\n\n", s.index("def tree_class"))])(
    (HOME / "bin" / f).read_text())
t("tree_class is the same in zone-tool and codeteam-slot (F-3)", src("zone-tool") == src("codeteam-slot"))
R2 = W / "r2"
(R2 / "v2").mkdir(parents=True)
(R2 / "v2" / "DECISIONS.md").write_text("1. one\n")
(R2 / "B").mkdir()
(R2 / "B" / "y").write_text("1\n")
sh("git init -q && git add -A && git -c user.email=t@t -c user.name=t commit -qm a", cwd=R2)
c1 = sh("git rev-parse HEAD", cwd=R2).stdout.strip()
(R2 / "v2" / "DECISIONS.md").write_text("1. one\n2. two\n")
(R2 / "B" / "y").write_text("2\n")
sh("git -c user.email=t@t -c user.name=t commit -qam b", cwd=R2)
c2 = sh("git rev-parse HEAD", cwd=R2).stdout.strip()
ns = SimpleNamespace(repo=R2)
t("a review stands when integration moved on a file the work order touches (same tip)",
  not cl.stale_review(ns, c2, {"files": ["B/y"], "tip": "t1"}, {"base": c1, "tip": "t1"}))
t("a review of another tip does not stand", cl.stale_review(ns, c2, {"files": ["B/y"], "tip": "t2"}, {"base": c1, "tip": "t1"}))

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
