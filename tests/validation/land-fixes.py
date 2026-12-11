#!/opt/homebrew/bin/python3 -u
"""Measures problem 24 of team-codeteam's problems report (codeteam-land fixes of 2026-11-08): notify and tell_bob
return at once while the configured notice commands take 20 s. A throwaway team; nothing outside a temp folder is
touched."""
import importlib.machinery
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LAND = str(Path(__file__).resolve().parents[2] / "bin" / "codeteam-land")
loader = importlib.machinery.SourceFileLoader("cl", LAND)
spec = importlib.util.spec_from_loader("cl", loader)
cl = importlib.util.module_from_spec(spec)
loader.exec_module(cl)

W = Path(tempfile.mkdtemp(prefix="land-fixes-validation-"))
REPO, ROOT = W / "repo", W / "team"
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


REPO.mkdir()
(REPO / "x.py").write_text("x = 1\n")
r = subprocess.run("git init -q -b main && git add -A && git -c user.email=t@t -c user.name=t commit -qm init",
                   shell=True, cwd=REPO, capture_output=True, text=True)
if r.returncode:
    raise SystemExit(f"setup failed: git init\n{r.stdout}{r.stderr}")
# Both notice keys are set: unset, notify defaults to the live `codeteam2 say` and bob_notify to `herdr notification show`.
(W / "team.toml").write_text(f'''repo = "{REPO}"
integration = "integration"
worktree_root = "{ROOT}"
[[lanes]]
name = "whole"
path = "."
[land]
check = ""
gates = ""
notify = "sleep 20"
bob_notify = "sleep 20"
''')
team = cl.Team(str(W / "team.toml"), create=True)

print("== 24: a notice never blocks or kills the caller")
s = time.time()
team.notify("Kong", "NOTE", "a slow notice")
cl.tell_bob(team, "title", "body")
t("notify and tell_bob return at once though the notice takes 20 s", time.time() - s < 3, time.time() - s)

if fails:
    print(f"\n{fails} failed  ({W} kept for a look)")
else:
    # Left in the landing tool's TMPDIR every run otherwise (Orc-Codeteam-jj #4091, D395): kept only on a failure.
    shutil.rmtree(W, ignore_errors=True)
    print("\nall passed")
sys.exit(1 if fails else 0)
