import importlib
import sys

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_lane_jin_toml")


@pytest.mark.parametrize("path,ccjin,expected", [
    ("app", True, ["app/jin.toml"]),
    ("app/sub/", True, ["app/sub/jin.toml"]),
    (".", True, []),
    (None, True, []),
    ("app", False, []),
])
def test_lane_jin_toml(path, ccjin, expected):
    assert cl.lane_jin_toml(path, ccjin) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
