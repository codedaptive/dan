"""Restart targets for the v5.5 split: runners restart, and session files also restart loops, but not buildq."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_land(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / "codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
        loader.exec_module(module)
    return module


cl = load_land("cl_v55_split")


@pytest.mark.parametrize("path, expected", [
    pytest.param("bin/land_v55/cmd_join.py", {"loops": False, "runners": True, "buildq": False}, id="function"),
    pytest.param("bin/land_v55/session/session_env.py", {"loops": True, "runners": True, "buildq": False}, id="session"),
    pytest.param("bin/land_v55x/a.py", {"loops": False, "runners": False, "buildq": False}, id="similar-folder"),
    pytest.param("bin/buildq/runner/runner.py", {"loops": False, "runners": False, "buildq": True}, id="buildq-package"),
    pytest.param("bin/buildqx/a.py", {"loops": False, "runners": False, "buildq": False}, id="buildq-similar-folder"),
    pytest.param("share/codeteam_jj_fix_diff.py", {"loops": False, "runners": True, "buildq": False}, id="jj-piece"),
    pytest.param("share/codeteam_jjx.py", {"loops": False, "runners": False, "buildq": False}, id="jj-similar-name"),
    pytest.param("share/codeteam_launchd_plist.py", {"loops": True, "runners": False, "buildq": False},
                 id="launchd-piece"),
    pytest.param("share/codeteam_launchdx.py", {"loops": False, "runners": False, "buildq": False},
                 id="launchd-similar-name"),
])
def test_restart_targets_v55_paths(path, expected):
    assert cl.restart_targets([path]) == expected


def test_restart_targets_v55_package_init_restarts_runners():
    assert cl.restart_targets(["bin/land_v55/__init__.py"]) == {"loops": False, "runners": True, "buildq": False}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
