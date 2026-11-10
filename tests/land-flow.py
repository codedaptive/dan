#!/opt/homebrew/bin/python3 -u
"""test-flow for codeteam-land (branch flow v5, phase 1). A throwaway repo with three zones, C depends on B, B on A
(Cargo path dependencies, which is what the reach closure follows). Nothing outside a temp folder is touched."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LAND = str(Path(__file__).resolve().parents[1] / "bin" / "codeteam-land")
W = Path(tempfile.mkdtemp(prefix="land-flow-"))
REPO = W / "repo"
fails = 0


def sh(cmd, cwd=REPO, env=None, check=True):
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"setup failed: {cmd}\n{r.stdout}{r.stderr}")
    return r


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


def land(*args, env=None):
    e = dict(os.environ, **(env or {}))
    e.pop("CODETEAM_SESSION", None) if not (env and "CODETEAM_SESSION" in env) else None
    return subprocess.run([LAND, str(W / "team.toml"), *args], capture_output=True, text=True, env=e)


def gate_runs():
    p = W / "gate.log"
    return p.read_text().splitlines() if p.exists() else []


def integ(path):
    return sh(f"git show integration:{path}").stdout.strip()


def edit(wo, path, text, msg=None):
    tree = Path(json.loads((W / "team" / "land" / "wo" / f"{wo}.json").read_text())["tree"])
    (tree / path).parent.mkdir(parents=True, exist_ok=True)
    (tree / path).write_text(text + "\n")
    sh(f"git add -A && git -c user.email=t@t -c user.name=lead commit -qm {msg or wo}", cwd=tree)
    return tree


def cut(zone, wo):
    r = land("wo-cut", zone, wo)
    assert r.returncode == 0, r.stderr
    return Path(r.stdout.strip())


def kong(wo, verdict="land", reason="ok"):
    r = land("verdict", wo, verdict, "--reason", reason, env={"CODETEAM_SESSION": "Kong"})
    assert r.returncode == 0, r.stderr


# ---- the repo
REPO.mkdir()
for z, dep in (("A", None), ("B", "A"), ("C", "B")):
    (REPO / z).mkdir()
    (REPO / z / "Cargo.toml").write_text(f'[package]\nname = "{z.lower()}"\n' +
                                         (f'[dependencies]\n{dep.lower()} = {{ path = "../{dep}" }}\n' if dep else ""))
    (REPO / z / "value").write_text("1\n")
(REPO / "C" / "notes").write_text("1\n2\n3\n4\n5\n")
(REPO / "check.sh").write_text("! grep -rq SYNTAX A B C\n")
# a zone's test: its own value is a number, and every value it depends on is below 100
(REPO / "run-tests.sh").write_text(
    'echo "$1" >> "$GATE_LOG"\n'
    'case "$1" in A) deps="A";; B) deps="A B";; C) deps="A B C";; esac\n'
    'for d in $deps; do v=$(cat $d/value); case "$v" in *[!0-9]*|"") exit 1;; esac; [ "$v" -lt 100 ] || exit 1; done\n')
sh("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init && git branch integration")
(W / "team.toml").write_text(f'''repo = "{REPO}"
integration = "integration"
worktree_root = "{W / 'team'}"
guard = "Kong"
[[lanes]]
name = "A"
path = "A"
[[lanes]]
name = "B"
path = "B"
[[lanes]]
name = "C"
path = "C"
[land]
check = "sh check.sh"
test = "sh run-tests.sh {{zone}}"
gates = ""
seed_index = false
interface = false
notify = "echo {{kind}} {{to}} {{text}} >> {W / 'notify.log'}"
''')
os.environ["GATE_LOG"] = str(W / "gate.log")
os.environ.pop("CODETEAM_SESSION", None)
r = land("install-hook")
assert r.returncode == 0, r.stderr

print("== landing")
cut("A", "a1"); edit("a1", "A/value", "2")
cut("C", "c1"); edit("c1", "C/value", "3")
t("land queues and pulls integration first", land("land", "a1").returncode == 0 and land("land", "c1").returncode == 0)
t("nothing lands before Kong answers", (land("queue-run", "--once"), integ("A/value"))[1] == "1")
kong("a1"); kong("c1")
cut("B", "b-open")                 # B has a work order open, so it is told; a zone with none is not (#1900)
before = len(gate_runs())
land("queue-run", "--once")
runs = gate_runs()[before:]
t("two work orders land as one batch", integ("A/value") == "2" and integ("C/value") == "3", integ("A/value"))
t("the batch was gated once: reach of A is A, B, C; nothing ran twice", sorted(runs) == ["A", "B", "C"], runs)
log = [json.loads(l) for l in (W / "team" / "land" / "landed.log").read_text().splitlines()]
t("one squashed commit per work order, in order", [r["wos"] for r in log if r.get("hash")] == [["a1"], ["c1"]] and
  sh("git log --format=%s integration -2").stdout.split("\n")[:2] == ["c1 (C)", "a1 (A)"])
t("each commit carries the trailer", "Landed-By: codeteam land-one" in sh("git log -1 --format=%B integration").stdout)
t("the work order tree is deleted; history kept under refs/landed", not (W / "team" / "wo" / "A" / "a1").exists() and
  sh("git rev-parse -q --verify refs/landed/a1", check=False).returncode == 0)
t("zones the change reached with a work order open were told", "Coord-B" in (W / "notify.log").read_text())

print("== reach")
cut("C", "c2"); edit("c2", "C/value", "4"); land("land", "c2"); kong("c2")
before = len(gate_runs()); land("queue-run", "--once")
t("a change in C runs C only", gate_runs()[before:] == ["C"], gate_runs()[before:])

print("== the gate")
cut("A", "bad"); tree = edit("bad", "A/value", "200")
(tree / ".test-record-x.json").write_text('{"result": "PASS"}')
land("land", "bad"); kong("bad")
r = land("land-one", "bad")
t("a work order that breaks another zone does not land (exit 3)", r.returncode == 3 and integ("A/value") == "2", r.returncode)
t("a lead's PASS record in its tree changes nothing", integ("A/value") == "2")
t("--untested is refused", land("land", "bad", "--untested").returncode == 5)
cut("B", "syn"); edit("syn", "B/value", "SYNTAX"); land("land", "syn"); kong("syn")
t("the whole-repo type check runs first", land("land-one", "syn").returncode == 3 and
  "type check" in (W / "team" / "land" / "wo" / "syn.bounce.txt").read_text())

print("== batch and bisect")
for wo, z, v in (("b1", "B", "5"), ("b2", "A", "300"), ("b3", "C", "6")):
    cut(z, wo); edit(wo, f"{z}/value", v); land("land", wo); kong(wo)
land("queue-run", "--once")
t("a batch with a broken middle entry lands the other two in order", integ("B/value") == "5" and integ("C/value") == "6"
  and integ("A/value") == "2", (integ("A/value"), integ("B/value"), integ("C/value")))
t("the broken one is bounced to its zone", (W / "team" / "land" / "wo" / "b2.bounce.txt").exists())

print("== conflicts, Kong")
cut("A", "x1"); cut("A", "x2")
edit("x1", "A/value", "7"); edit("x2", "A/value", "8")
land("land", "x1"); kong("x1"); land("queue-run", "--once")
r = land("land", "x2")
t("a conflict with landed work goes back at land (exit 2), files named", r.returncode == 2 and "A/value" in r.stdout, r.stdout)
tree = Path(json.loads((W / "team" / "land" / "wo" / "x2.json").read_text())["tree"])
(tree / "A" / "value").write_text("8\n"); sh("git add -A && git -c user.email=t@t -c user.name=l commit -qm fix", cwd=tree)
land("land", "x2"); kong("x2"); land("queue-run", "--once")
t("after the lead resolves it, it lands", integ("A/value") == "8")
cut("B", "k1"); edit("k1", "B/value", "9"); land("land", "k1"); kong("k1", "back", "not this way")
land("queue-run", "--once")
t("Kong's send-back bounces it; integration unchanged", integ("B/value") == "5" and
  (W / "team" / "land" / "wo" / "k1.bounce.txt").exists())
cut("C", "s1"); cut("C", "s3"); cut("A", "s2")
edit("s1", "C/notes", "one-changed\n2\n3\n4\n5"); edit("s3", "C/notes", "1\n2\n3\n4\nfive-changed")
edit("s2", "A/value", "11")
land("land", "s3"); kong("s3"); land("land", "s2"); kong("s2")
land("land", "s1"); kong("s1"); land("land-next", "s1")
r = land("land-one", "s1")
reviews_before = (W / "notify.log").read_text().count("Landing review s3")
land("queue-run", "--once")
t("integration moved on a file s3 touches: Kong re-reviews it, it waits", "s3" in land("queue").stdout and
  (W / "notify.log").read_text().count("Landing review s3") == reviews_before + 1, land("queue").stdout)
t("Kong's verdict stands for s2, whose files did not move: it landed", integ("A/value") == "11")
kong("s3"); land("queue-run", "--once")
t("after the re-review, s3 lands on top of s1", integ("C/notes").splitlines() == ["one-changed", "2", "3", "4", "five-changed"])

print("== Kong down, --with, hook, revert")
cut("B", "d1"); edit("d1", "B/value", "14"); land("land", "d1")
t("--skip-review by anyone but the orchestrator is refused", land("land-one", "d1", "--skip-review").returncode == 5)
r = land("land-one", "d1", "--skip-review", env={"CODETEAM_SESSION": "orc"})
t("--skip-review by the orchestrator lands, logged as skipped", r.returncode == 0 and integ("B/value") == "14" and
  json.loads((W / "team" / "land" / "landed.log").read_text().splitlines()[-1])["review"] == "skipped", r.stderr)
cut("A", "w1"); cut("B", "w2"); edit("w1", "A/value", "15"); edit("w2", "B/value", "400")
land("land", "w1", "--with", "w2"); kong("w1"); kong("w2"); land("queue-run", "--once")
t("--with: one fails, neither lands", integ("A/value") == "11" and integ("B/value") == "14")
cut("A", "w3"); cut("B", "w4"); edit("w3", "A/value", "16"); edit("w4", "B/value", "17")
land("land", "w3", "--with", "w4"); kong("w3"); kong("w4"); land("queue-run", "--once")
t("--with: both pass, both land", integ("A/value") == "16" and integ("B/value") == "17")
r = sh("git update-ref refs/heads/integration main", check=False)
t("a direct move of integration is refused by the hook", r.returncode != 0 and integ("A/value") == "16", r.stderr)
r = sh("git branch -f integration main", check=False)
t("so is git branch -f", r.returncode != 0 and integ("A/value") == "16")
t("base (main) is guarded too: a direct commit on it is refused", sh("git -c user.email=t@t -c user.name=t commit -q --allow-empty -m direct",
                                                                    check=False).returncode != 0)
t("an ordinary commit in a work order tree is not refused",
  sh("git -c user.email=t@t -c user.name=t commit -q --allow-empty -m x", cwd=cut("C", "plain"), check=False).returncode == 0)
r = land("revert", "w4"); kong("revert-w4"); land("queue-run", "--once")
t("revert lands as a landing of its own and restores the value", integ("B/value") == "14" and integ("A/value") == "16",
  (r.stdout, r.stderr, integ("B/value")))
cut("C", "h1"); cut("C", "h2"); edit("h1", "C/value", "20"); edit("h2", "C/doc", "x")
land("land", "h1"); land("land", "h2"); land("land-next", "h2"); land("land-hold", "h1")
q = land("queue").stdout.splitlines()
t("land-next puts it first; land-hold parks it", q and "h2" in q[0] and "HELD" in q[1], q)

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
