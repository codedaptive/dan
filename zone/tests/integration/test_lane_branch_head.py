"""Read local branch heads: git is not run without a branch name; a branch git cannot resolve gives None."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from lane_branch_head import lane_branch_head


@pytest.mark.parametrize("branch,answer,expected", [
    pytest.param(None, None, None, id="no-branch"),
    pytest.param("", None, None, id="empty-branch"),
    pytest.param("wo/A/w", SimpleNamespace(returncode=0, stdout=" abc123 \n"), "abc123", id="stripped-head"),
    pytest.param("wo/A/w", SimpleNamespace(returncode=1, stdout="stale\n"), None, id="rev-parse-fails"),
])
def test_lane_branch_head(tmp_path, branch, answer, expected):
    with patch("lane_branch_head.subprocess.run", return_value=answer) as run:
        assert lane_branch_head(tmp_path, branch) == expected
    if answer is None:
        run.assert_not_called()
    else:
        run.assert_called_once_with(["git", "-C", str(tmp_path), "rev-parse", "-q", "--verify", "refs/heads/wo/A/w"],
                                    capture_output=True, text=True)
