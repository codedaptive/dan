import pytest
from dan.landing.folders.paths import lane_jin_toml


@pytest.mark.parametrize("path,ccjin,expected", [
    ("app", True, ["app/jin.toml"]),
    ("app/sub/", True, ["app/sub/jin.toml"]),
    (".", True, []),
    (None, True, []),
    ("app", False, []),
])
def test_lane_jin_toml(path, ccjin, expected):
    assert lane_jin_toml(path, ccjin) == expected
