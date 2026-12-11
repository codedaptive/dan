#!/opt/homebrew/bin/python3 -u
"""codeteam-land's default validation tier: a landing team with no tier gets a local clone running
validate-suite at class full."""
import importlib
import sys
import tempfile
from pathlib import Path

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_lab_unit")
W = Path(tempfile.mkdtemp(prefix="land-lab-unit-"))
REPO = W / "repo"
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


(W / "bare.toml").write_text(f'repo = "{REPO}"\nworktree_root = "{W / "t2"}"\n[[lanes]]\nname = "A"\npath = "A"\n[land]\nenabled = true\nv55 = false\n')
a = cl.alpha_cfg(cl.Team(str(W / "bare.toml"), create=False))
t("enabled with no tier: a local clone running validate-suite at class full", a and a.get("local")
  and "validate-suite" in a["suite"] and a.get("steps") is True, a)

sys.exit(1 if fails else 0)
