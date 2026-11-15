#!/opt/homebrew/bin/python3 -u
"""codeteam-land for a lab team (mode = "lab": base is its integration, checked out in the base checkout) with a
local validate tier ([land.validate], no second machine): alpha-install creates the local clone and the hook refuses a
direct move of base. Nothing outside a temp folder is touched."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LAND = str(Path(__file__).resolve().parents[3] / "bin" / "codeteam-land")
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
    # The validation clone's land-check keeps its log under HOME; keep it inside the fixture.
    e["HOME"] = str(W / "home")
    # That HOME has no .gitconfig, and git refuses even a conflicting merge without a committer identity.
    for k, v in (("GIT_AUTHOR_NAME", "t"), ("GIT_AUTHOR_EMAIL", "t@t"), ("GIT_COMMITTER_NAME", "t"),
                 ("GIT_COMMITTER_EMAIL", "t@t")):
        e.setdefault(k, v)
    e.update(env or {})
    return subprocess.run([LAND, str(W / "team.toml"), *args], capture_output=True, text=True, env=e)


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
''')
land("install-hook")
t("alpha-install for a local validate tier creates its clone", land("alpha-install").returncode == 0 and
  (W / "validate" / ".git" / "land-check").exists(), land("alpha-install").stderr)

print("== the hook refuses a direct move of main")
t("a direct move of main is refused by the hook", sh("git -c user.email=t@t -c user.name=t commit -q --allow-empty -m x",
                                                      check=False).returncode != 0)

print(f"\n{'all passed' if not fails else f'{fails} failed'}  ({W})")
sys.exit(1 if fails else 0)
