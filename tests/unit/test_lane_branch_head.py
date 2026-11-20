"""Read local branch heads: git is not run without a branch name; a branch git cannot resolve gives None."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from lane_branch_head import lane_branch_head


@pytest.mark.parametrize("branch", [None, ""])
def test_no_branch_returns_none_without_subprocess(branch, tmp_path):
    with patch("lane_branch_head.subprocess.run") as run:
        assert lane_branch_head(tmp_path, branch) is None
    run.assert_not_called()


def test_existing_branch_returns_stripped_head_and_uses_local_ref(tmp_path):
    with patch("lane_branch_head.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=" abc123 \n")) as run:
        assert lane_branch_head(tmp_path, "wo/A/w") == "abc123"
    run.assert_called_once_with(
        ["git", "-C", str(tmp_path), "rev-parse", "-q", "--verify", "refs/heads/wo/A/w"],
        capture_output=True, text=True,
    )


def test_failed_rev_parse_returns_none_even_with_stdout(tmp_path):
    with patch("lane_branch_head.subprocess.run", return_value=SimpleNamespace(returncode=1, stdout="stale\n")):
        assert lane_branch_head(tmp_path, "missing") is None
