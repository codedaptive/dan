"""Restart targets for the v5.5 split: runners restart, and session files also restart loops, but not buildq."""
import importlib
import sys

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_split")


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
