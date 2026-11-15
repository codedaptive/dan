#!/opt/homebrew/bin/python3 -u
"""codeteam-land's default validation tier: a landing team with no tier gets a local clone running
validate-suite at class full."""
import importlib.machinery
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_lab_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)
W = Path(tempfile.mkdtemp(prefix="land-lab-unit-"))
REPO = W / "repo"
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


(W / "bare.toml").write_text(f'repo = "{REPO}"\nworktree_root = "{W / "t2"}"\n[[lanes]]\nname = "A"\npath = "A"\n[land]\nenabled = true\n')
a = cl.alpha_cfg(cl.Team(str(W / "bare.toml"), create=False))
t("enabled with no tier: a local clone running validate-suite at class full", a and a.get("local")
  and "validate-suite" in a["suite"] and a.get("steps") is True, a)

sys.exit(1 if fails else 0)
