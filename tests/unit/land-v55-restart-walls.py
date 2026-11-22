"""A change to share/lane_walls*, or to share/lane_path_matches.py, restarts the runners and nothing else."""
import importlib
import sys

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_v55_restart_walls")


@pytest.mark.parametrize("path, expected", [
    ("share/lane_walls.py", {"loops": False, "runners": True, "buildq": False}),
    ("share/lane_walls_area.py", {"loops": False, "runners": True, "buildq": False}),
    ("share/lane_path_matches.py", {"loops": False, "runners": True, "buildq": False}),
])
def test_restart_targets_lane_walls(path, expected):
    assert cl.restart_targets([path]) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
