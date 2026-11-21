"""own_work_time: when a work order's tree last moved, by its own commits (D580's extraction from
patrol.stalled_work_orders). Unit tests: git is faked by patching subprocess.run."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.own_work_time import own_work_time  # noqa: E402


def fake_git(count, ct="1700000000\n"):
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(stdout=count if "rev-list" in args else ct)
    return run, calls


class OwnWorkTimeTests(unittest.TestCase):
    def test_git_failing_is_none(self):
        with patch("subprocess.run", side_effect=OSError("no git")):
            self.assertIsNone(own_work_time(Path("/tree"), "abc"))


@pytest.mark.parametrize("base, count, expected, expected_calls", [
    pytest.param("", "2\n", None, [], id="no-base"),
    pytest.param("abc", "0\n", None, None, id="no-commits"),
    pytest.param("abc", "", None, None, id="empty-count"),
    pytest.param("abc", "2\n", 1700000000.0,
                 [["git", "-C", "/tree", "rev-list", "--count", "abc..HEAD"],
                  ["git", "-C", "/tree", "log", "-1", "--format=%ct"]], id="own-commits"),
])
def test_own_work_time(base, count, expected, expected_calls):
    run, calls = fake_git(count)
    with patch("subprocess.run", side_effect=run):
        actual = own_work_time(Path("/tree"), base)
    if expected is None:
        assert actual is None
    else:
        assert actual == expected
    if expected_calls is not None:
        assert calls == expected_calls


if __name__ == "__main__":
    unittest.main()
