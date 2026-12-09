from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def fix_diff(load_share):
    return load_share("codeteam_jj_fix_diff.py", SimpleNamespace(_ccwuji_commit=Mock(), _git=Mock()))


@pytest.mark.parametrize("reviewed,fix", [("", "F"), ("R", "")], ids=["empty-reviewed", "empty-fix"])
def test_fix_diff_rejects_empty_revision(fix_diff, reviewed, fix):
    with pytest.raises(ValueError):
        fix_diff.fix_diff("folder", reviewed, fix, config="cfg")
    fix_diff.host._ccwuji_commit.assert_not_called()
    fix_diff.host._git.assert_not_called()
