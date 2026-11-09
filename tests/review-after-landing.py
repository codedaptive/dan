#!/opt/homebrew/bin/python3 -u
"""Review after landing (Bob, 2026-11-09): a work order lands on the gate; a feature is reviewed once after it lands;
findings name work orders and come back as fix-forward requests; risky work orders still wait for review. A
throwaway repo, a stand-in codegraph."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LAND = str(Path(__file__).resolve().parents[1] / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="review-after-"))
REPO, ROOT, BIN = W / "repo", W / "team", W / "bin"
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


BIN.mkdir()
(BIN / "codegraph").write_text('#!/bin/sh\nif [ -f "$CG_MODE" ] && [ "$(cat "$CG_MODE")" = broken ]; then echo "no index"; exit 1; fi\n'
                               'case "$1" in blast) echo \'{"changed": [], "seeds": []}\';; *) echo \'[]\';; esac\n')
(BIN / "codegraph").chmod(0o755)
MODE = W / "cg-mode"


def land(*args, session="orc"):
    e = {k: v for k, v in os.environ.items() if not k.startswith("CODETEAM_")}
    e.update(CODETEAM_SESSION=session, PATH=f"{BIN}:{os.environ['PATH']}", CG_MODE=str(MODE), CODETEAM_CODEGRAPH=str(BIN / "codegraph"))
    return subprocess.run([LAND, str(W / "team.toml"), *args], capture_output=True, text=True, env=e)


def wo(name, path, text="x\n", tag=()):
    tree = Path(land("wo-cut", "A", name).stdout.strip())
    (tree / path).parent.mkdir(parents=True, exist_ok=True)
    (tree / path).write_text(text)
    sh("git add -A && git -c user.email=t@t -c user.name=l commit -qm " + name, cwd=tree)
    return land("land", name, *tag)


def notes():
    time.sleep(0.5)
    f = W / "notify.log"
    return f.read_text() if f.exists() else ""


def landed(name):
    return (ROOT / "land" / "wo" / f"{name}.landed.json").exists()


def run():
    land("queue-run", "--once")


REPO.mkdir()
(REPO / "A").mkdir()
(REPO / "A" / "v.py").write_text("1\n")
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init && git branch integration")
(W / "ledger" / "changelog").mkdir(parents=True)
(W / "team.toml").write_text(f'''repo = "{REPO}"
integration = "integration"
worktree_root = "{ROOT}"
guard = "Kong"
[[lanes]]
name = "A"
path = "A"
[[assistants]]
name = "Perkins"
[[assistants]]
name = "Nagatha"
[layers]
order = ["A/libs", "A/kits"]
[land]
check = ""
test = "true"
gates = ""
guard_ledger = "{W / 'ledger'}"
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
bob_notify = "true"
bisect_max_load = 100000
''')
land("install-hook")

print("== an ordinary work order lands on the gate and is reviewed after")
r = wo("w1", "A/v.py", "2\n")
t("land says it lands on the gate", "lands on the gate" in r.stdout, r.stdout + r.stderr)
run()
t("it landed with no verdict", landed("w1"), land("queue").stdout)
row = [json.loads(x) for x in (ROOT / "land" / "landed.log").read_text().splitlines() if '"hash"' in x][-1]
t("landed.log records review after, its feature (itself) and no blocking reason",
  row["review"] == "after" and row["feature"] == "w1" and row["blocking"] == [], row)
n = notes()
t("Kong, Perkins and Nagatha are each asked to review feature w1 after landing",
  all(f"REQUEST {o} Review after landing" in n and "feature w1 round 1" in n for o in ("Kong", "Perkins", "Nagatha")), n[-600:])
t("Nagatha's request names the layer check", "layers" in n.split("REQUEST Nagatha", 1)[-1].split("\n")[0])
t("no per-work-order landing review was asked", "Landing review w1" not in n)

print("== the interface check cannot run: wait for Kong (condition 3)")
MODE.write_text("broken")
r = wo("w2", "A/v.py", "3\n")
MODE.write_text("ok")
t("land says it waits for Kong, interface check could not run", "waits for Kong" in r.stdout and
  "interface check could not run" in r.stdout, r.stdout)
run()
t("it does not land without Kong", not landed("w2"))
land("verdict", "w2", "land", "--reason", "ok", session="Kong")
run()
t("it lands with Kong's verdict", landed("w2"))

t("w2's round did not ask Kong again (he cleared it before landing)", "REQUEST Kong Review after landing (1 feature): feature w2 " not in notes())

print("== re-queueing a work order keeps another's verdict whose name starts the same (Kong F-1)")
MODE.write_text("broken")
wo("q-2", "A/q2.py")
land("verdict", "q-2", "land", "--reason", "ok", session="Kong")
wo("q", "A/q.py")
MODE.write_text("ok")
t("q-2's verdict is still there", (ROOT / "land" / "reviews" / "q-2.json").exists())
land("verdict", "q", "land", "--reason", "ok", session="Kong")
run()

print("== a security path waits for Kong and Perkins")
r = wo("w3", "A/crypto_keys.py")
t("land names the security path", "Kong and Perkins" in r.stdout and "security path A/crypto_keys.py" in r.stdout, r.stdout)
land("verdict", "w3", "land", "--reason", "ok", session="Kong")
run()
t("Kong alone does not land it", not landed("w3"))
land("verdict", "w3", "land", "--reason", "ok", session="Perkins")
run()
t("with Perkins too it lands", landed("w3"))

print("== a tagged feature is reviewed when its last work order lands")
wo("f1", "A/f1.py", tag=("--feature", "feat-x"))
tree2 = Path(land("wo-cut", "A", "f2").stdout.strip())
land("wo-tag", "f2", "--feature", "feat-x")
run()
fr = json.loads((ROOT / "land" / "features" / "feat-x.json").read_text())
t("after f1 lands, f2 is still open: no round yet", landed("f1") and fr["rounds"] == [], fr)
(tree2 / "A" / "f2.py").write_text("x\n")
sh("git add -A && git -c user.email=t@t -c user.name=l commit -qm f2", cwd=tree2)
land("land", "f2")
run()
fr = json.loads((ROOT / "land" / "features" / "feat-x.json").read_text())
t("after f2 lands, with no feature-done, the round waits (feature_wait_hours)", fr["rounds"] == [], fr)
r = land("feature-done", "feat-x")
fr = json.loads((ROOT / "land" / "features" / "feat-x.json").read_text())
t("feature-done starts one round holding both", "review started" in r.stdout and len(fr["rounds"]) == 1
  and fr["rounds"][0]["wos"] == ["f1", "f2"], (r.stdout, fr))

print("== findings name work orders and come back as fix-forward requests (condition 1)")
r = land("finding", "feat-x", "--zone", "A", "--where", "A/f1.py:1", "--severity", "2", "--kind", "spec", "--what", "x",
         session="Kong")
t("a finding with no work order is refused", r.returncode != 0 and "--wo" in r.stderr + r.stdout, r.stdout + r.stderr)
r = land("finding", "feat-x", "--wo", "w1", "--zone", "A", "--where", "A/f1.py:1", "--severity", "2", "--kind", "spec",
         "--what", "x", session="Kong")
t("a work order outside the feature is refused", r.returncode != 0 and "not landed work orders of feature" in r.stderr, r.stderr)
r = land("finding", "feat-x", "--wo", "f1", "--wo", "f2", "--zone", "A", "--where", "A/f1.py:1", "--severity", "2",
         "--kind", "boundary", "--what", "belongs in a lower kit", "--belongs", "libs/core", session="Kong")
fid = r.stdout.strip()
t("a good finding gets an id", fid == "feat-x#1", r.stdout + r.stderr)
n = notes()
t("one FIX-FORWARD REQUEST to the orchestrator names the zone and both work orders",
  n.count(f"REQUEST orc FIX-FORWARD {fid}") == 1 and "zone A" in n and "work orders f1, f2" in n, n[-500:])
r = land("finding", "feat-x", "--same-as", fid, session="Perkins")
n2 = notes()
t("--same-as adds Perkins to it with no second request", "agrees" in r.stdout and n2.count("FIX-FORWARD") == 1)
f = json.loads((ROOT / "land" / "findings" / "feat-x.json").read_text())[0]
t("the findings file holds the entry", f["wos"] == ["f1", "f2"] and f["also"] == ["Perkins"] and f["state"] == "open", f)

print("== a fix-forward closes its finding when it lands")
wo("fix1", "A/f1.py", "fixed\n", tag=("--fixes", fid))
run()
f = json.loads((ROOT / "land" / "findings" / "feat-x.json").read_text())[0]
t("the finding is closed, fixed by fix1", f["state"] == "closed" and f["fixed_by"] == "fix1", f)

print("== landed first time")
ft = {x["wo"]: x for x in json.loads(land("first-time", "--json").stdout)}
t("f1 drew a finding: not first time", ft["f1"]["first_time"] == "no" and ft["f1"]["findings"] == [fid], ft.get("f1"))
t("w1 is pending until its days pass", ft["w1"]["first_time"] == "pending", ft.get("w1"))
ft0 = {x["wo"]: x for x in json.loads(land("first-time", "--json", "--days", "0").stdout)}
t("with 0 days w1 is yes (its window has passed)", ft0["w1"]["first_time"] == "yes", ft0["w1"])
land("finding-drop", fid, "--reason", "not real")
ft = {x["wo"]: x for x in json.loads(land("first-time", "--json").stdout)}
t("a dropped finding does not count (pending again)", ft["f1"]["first_time"] == "pending", ft["f1"])

print("== Kong's changelog line is added after the review (condition 4)")
(REPO / "A" / "SPEC.md")
(ROOT / "land" / "docs").mkdir(exist_ok=True)
docs_tree = Path(land("wo-cut", "A", "d0").stdout.strip())
(docs_tree / "A" / "SPEC.md").write_text("# spec\n\n## Changelog\n\n### 1.0.1 -- today\n\nw1\n\n")
sh("git add -A && git -c user.email=t@t -c user.name=l commit -qm d0", cwd=docs_tree)
land("land", "d0")
run()
(ROOT / "land" / "docs" / "w1.json").write_text(json.dumps({"wo": "w1", "entry": "w1", "kong": False, "files": ["A/SPEC.md"]}))
(W / "ledger" / "changelog" / "w1.md").write_text("Kong: w1 sets v to 2.")
r = land("reviewed", "w1", session="Kong")
t("reviewed by Kong queues a docs work order", "docs-kong-w1-1" in r.stdout, r.stdout + r.stderr)
run()
spec = subprocess.run(["git", "show", "integration:A/SPEC.md"], cwd=REPO, capture_output=True, text=True).stdout
t("the changelog entry now carries Kong's line under the title", "w1\n\nKong: w1 sets v to 2." in spec, spec)

print("== the layer check")
def lay(name, files):
    tr = Path(land("wo-cut", "A", name).stdout.strip())
    for d, txt in files.items():
        (tr / d).parent.mkdir(parents=True, exist_ok=True)
        (tr / d).write_text(txt)
    sh("git add -A && git -c user.email=t@t -c user.name=l commit -qm " + name, cwd=tr)
    land("land", name)
    land("verdict", name, "land", "--reason", "ok", session="Kong")
    land("verdict", name, "land", "--reason", "ok", session="Perkins")
    run()
lay("lay0", {"A/libs/core/Package.swift": '.package(path: "../../kits/top")\n', "A/kits/top/x.txt": "x\n"})
lay("lay1", {"A/libs/base/Cargo.toml": '[dependencies]\ntop = { path = "../../kits/top" }\n'})
r = land("layers")
t("a lower layer depending on a higher one is named, with its manifest line", r.returncode == 1 and
  "LAYER A/libs/core (A/libs) depends on A/kits/top (A/kits): A/libs/core/Package.swift:1" in r.stdout
  and "2 violations" in r.stdout, r.stdout + r.stderr)
r = land("layers", "--feature", "lay1")
t("--feature lists only the violation its round introduced", r.returncode == 1 and "A/libs/base" in r.stdout
  and "A/libs/core" not in r.stdout and "1 violation" in r.stdout, r.stdout + r.stderr)
r = land("findings", "--zone", "nowhere")
t("findings --zone filters by zone", "no findings" in r.stdout and "feat-x#1" in land("findings", "--zone", "A").stdout,
  r.stdout)

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
