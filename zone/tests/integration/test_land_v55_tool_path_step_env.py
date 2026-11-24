"""Every step environment's PATH includes the user's local bin directory."""
import importlib
import os
from pathlib import Path
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]


def ran(*args, **kwargs):
    raise AssertionError(f"team_env ran a command: {args[0] if args else kwargs}")


def test_step_env_path(tmp_path, monkeypatch):
    # Restart markers and stage admissions live beside the queue; keep them out of the checkout.
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    (tmp_path / "repo").mkdir(exist_ok=True)
    (tmp_path / "path.toml").write_text(
        f'repo = "{tmp_path / "repo"}"\nworktree_root = "{tmp_path / "root"}"\n'
        f'[env]\nTMPDIR = "{tmp_path / "tmp"}/"\n')
    cases = [("local_bin_added", "/x/bin:/usr/bin",
              [str(ROOT / "bin"), str(ROOT / "v2" / "bin"), str(home / ".cargo" / "bin"),
               "/opt/homebrew/bin", str(home / ".local" / "bin"), "/x/bin", "/usr/bin", "/bin"])]
    failed = []
    for name, inherited, expected in cases:
        try:
            with patch.dict(os.environ, {"PATH": inherited, "HOME": str(home)}):
                fresh = setup.load_entry("cl_step_path", run={"stdout": "", "stderr": "", "returncode": 0})
                with (patch("subprocess.run", side_effect=ran), patch("subprocess.Popen", side_effect=ran)):
                    team = fresh.Team(str(tmp_path / "path.toml"), create=False)
                    got = fresh.team_env(team)["PATH"].split(":")
                assert got == expected, f"got {got!r}, expected {expected!r}"
        except (Exception, SystemExit) as exc:
            failed.append(name)
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {name}")
    assert not failed, failed
