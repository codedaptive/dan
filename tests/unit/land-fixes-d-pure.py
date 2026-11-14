#!/opt/homebrew/bin/python3 -u
"""codeteam fixes, fourth set, the checks that touch no files: walls ask about the landing's own zone; output naming
no record does not pass; mail that is not for the creator is never written. Pure: no git, no files."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

# Never created: the checks reach no queue, and a mistaken path fails there instead of reaching the live queue.
os.environ["CODETEAM_QUEUE_DIR"] = "/nonexistent/land-queue"

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_fixes_d_pure", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
# Import runs launchctl otherwise.
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)
sys.path.insert(0, str(ROOT / "v2"))
from codeteam2 import cli  # noqa: E402

# for_creator makes the inbox's folder before it writes, so a check that reaches the write fails at the mkdir.
cli.CREATOR_INBOX = Mock(**{"parent.mkdir.side_effect": AssertionError("for_creator wrote the creator inbox")})
fails = 0


def t(label, cond, detail=""):
    global fails
    print(("  PASS " if cond else "  FAIL ") + label + ("" if cond else f"  [{detail}]"))
    fails += not cond


print("== walls ask about the landing's own zone (#1885)")
team = SimpleNamespace(zones={"data": ["."], "training": ["."], "A": ["pkg/A"]})
t("a file in two whole-repo zones is inside the second one too", cl.in_zone(team, "x.py", "training"))
t("a file outside a path zone is outside it", not cl.in_zone(team, "x.py", "A"))

print("== output naming no record does not pass (#1981)")
t("output naming no record does not", not cl.records_pass("FAIL something\n"))

print("== mail that is not for the creator is never written (2026-11-08)")
a = SimpleNamespace(sender="Orc-Codeteam")
t("a patrol ANSWER to codeteam is not", not cli.for_creator(a, "ANSWER", "codeteam", "BRANCHES: all mirrored"))
t("codeteam's own messages are not", not cli.for_creator(SimpleNamespace(sender="codeteam"), "NOTE", "codeteam", "x"))

print(f"\n{'all passed' if not fails else f'{fails} failed'}")
sys.exit(1 if fails else 0)
