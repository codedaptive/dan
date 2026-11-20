import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
from lane_rel_path import lane_rel_path


@pytest.mark.parametrize("path, expected", [
    ("./x", "x"), ("x/", "x"), ("x/./y", "x/y"), (".", "."), ("./", "."),
])
def test_relative_paths_are_normalized(tmp_path, path, expected):
    assert lane_rel_path(path, tmp_path) == expected


def test_absolute_child_becomes_relative(tmp_path):
    assert lane_rel_path(str(tmp_path / "x" / "y"), tmp_path) == "x/y"


def test_absolute_root_becomes_dot(tmp_path):
    assert lane_rel_path(str(tmp_path), tmp_path) == "."


def test_absolute_outside_root_remains_absolute_and_normalized(tmp_path):
    assert lane_rel_path(str(tmp_path.parent / "other" / "." / "x") + "/", tmp_path) == str(tmp_path.parent / "other" / "x")


def test_resolved_child_matches_unresolved_root(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    assert lane_rel_path(str(real.resolve() / "x"), link) == "x"

