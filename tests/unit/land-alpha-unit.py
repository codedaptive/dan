#!/opt/homebrew/bin/python3 -u
"""Stage 6's validation findings: a failure with no named test still gives a suite finding."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_alpha_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


failed = [{"name": "suite", "result": "fail", "seconds": 1}]
t("a failure with no named test still produces a suite finding", cl.validation_tests(
  {"result": "fail", "seconds": 1, "tail": "nothing recognisable"}, None, []) == failed)

sys.exit(1 if fails else 0)
