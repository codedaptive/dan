import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_jj_git_noise import jj_git_noise


@pytest.mark.parametrize("path,sparse,untracked,expected", [
    ("docs/b.txt", ("src",), False, True),
    ("src/a.txt", ("src",), False, False),
    ("src", ("src",), False, False),
    ("srcx/a.txt", ("src",), False, True),
    ("docs/b.txt", (".",), False, False),
    ("x", (), False, True),
    ("cargo-target/debug/out", (".",), True, True),
    ("cargo-target/debug/out", (".",), False, False),
    ("cargo-targets/x", (".",), True, False),
    ("src/cargo-target/x", (".",), True, False),
])
def test_jj_git_noise(path, sparse, untracked, expected):
    assert jj_git_noise(path, sparse, untracked) is expected
