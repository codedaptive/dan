#!/opt/homebrew/bin/python3 -u
"""The v5.5 switch of the guarded-position contract: only boolean true turns it on, and with it off the guard
reads no git and records nothing."""
import contextlib
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_guard_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

BASE = "refs/heads/main"
FIRST = "1111111111111111111111111111111111111111"
SECOND = "2222222222222222222222222222222222222222"


@contextlib.contextmanager
def fixture(v55):
    with tempfile.TemporaryDirectory(prefix="land-v55-guard-unit-") as tmp:
        root = Path(tmp)
        manifest = root / "sample.toml"
        switch = "" if v55 is None else f"v55 = {v55}\n"
        manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                            f'[land]\norchestrator = "Skippy"\n{switch}')
        with patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(root / "build-queue")}):
            team = cl.Team(manifest)
            team.notify = Mock()
            yield team, FIRST, SECOND


def test_switch_requires_boolean_true_not_string_or_integer():
    failures = []
    for row, value in (("string", '"yes"'), ("integer", "1"), ("false", "false")):
        try:
            with fixture(value) as (team, first, second):
                assert team.v55 is False
                with patch.object(cl, "git", wraps=cl.git) as call_git:
                    cl.record_positions(team, {BASE: first}, "test")
                    assert cl.positions_hold(team) is False
                call_git.assert_not_called()
                assert not (team.dir / "v55-positions.json").exists()
            print(f"PASS {row}")
        except (Exception, SystemExit) as exc:
            failures.append(row)
            print(f"FAIL {row}: {type(exc).__name__}: {exc}")
    assert not failures, failures


if __name__ == "__main__":
    failed = 0
    for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
        if len(sys.argv) > 1 and test.__name__ not in sys.argv[1:]:
            continue
        try:
            test()
            print(f"  PASS {test.__name__}")
        except Exception as exc:
            print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
            failed += 1
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
