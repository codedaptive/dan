"""Restart targets for v5.5 split paths and shared lane modules."""
import importlib
import sys

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_split")


@pytest.mark.parametrize("path, expected", [
    pytest.param("bin/land_v55/cmd_join.py", {"loops": False, "runners": True, "buildq": False}, id="function"),
    pytest.param("bin/land_v55/__init__.py", {"loops": False, "runners": True, "buildq": False}, id="package-init"),
    pytest.param("bin/land_v55/session/session_env.py", {"loops": True, "runners": True, "buildq": False}, id="session"),
    pytest.param("bin/land_v55x/a.py", {"loops": False, "runners": False, "buildq": False}, id="similar-folder"),
    pytest.param("bin/buildq/runner/runner.py", {"loops": False, "runners": False, "buildq": True}, id="buildq-package"),
    pytest.param("bin/buildqx/a.py", {"loops": False, "runners": False, "buildq": False}, id="buildq-similar-folder"),
    pytest.param("share/codeteam_jj_fix_diff.py", {"loops": False, "runners": True, "buildq": False}, id="jj-piece"),
    pytest.param("share/codeteam_jjx.py", {"loops": False, "runners": False, "buildq": False}, id="jj-similar-name"),
    pytest.param("share/lane_walls.py", {"loops": False, "runners": True, "buildq": False}, id="lane-walls"),
    pytest.param("share/lane_walls_area.py", {"loops": False, "runners": True, "buildq": False}, id="lane-walls-piece"),
    pytest.param("share/lane_path_matches.py", {"loops": False, "runners": True, "buildq": False}, id="lane-path-matches"),
    pytest.param("share/lane_count_lines.py", {"loops": False, "runners": True, "buildq": False}, id="lane-prefix"),
    pytest.param("share/codeteam_launchd_plist.py", {"loops": True, "runners": False, "buildq": False},
                 id="launchd-piece"),
    pytest.param("share/codeteam_launchdx.py", {"loops": False, "runners": False, "buildq": False},
                 id="launchd-similar-name"),
])
def test_restart_targets_v55_paths(path, expected):
    assert cl.restart_targets([path]) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
