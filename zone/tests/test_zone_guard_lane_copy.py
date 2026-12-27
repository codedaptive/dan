# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.hooks.zone_guard.lane_copy import lane_copy


@pytest.mark.parametrize("path,lane_dir,expected", [
    pytest.param("/t/workcrews/other/codeteam-jj-exchange-other/.claude/worktrees/agent-x/a",
                 "/t/workcrews/hooks", False, id="other-lane-worktree"),
    pytest.param("/t/shared/.claude/worktrees/one/a", "/t/workcrews/hooks", False, id="shared-worktree"),
    pytest.param("/t/workcrews/hooks/codeteam-jj-exchange-hooks/.claude/worktrees/agent-x/a",
                 "/t/workcrews/hooks", True, id="own-standing-worktree"),
    pytest.param("/t/zwt/hooks/.claude/worktrees/agent-x/a", "/t/workcrews/hooks", True, id="own-zone-worktree"),
    pytest.param("/t/wo/hooks/req/.claude/worktrees/agent-x/a", "/t/workcrews/hooks", True, id="own-request-worktree"),
    pytest.param("/t/wo/other/req/.claude/worktrees/agent-x/a", "/t/workcrews/hooks", False, id="other-request-worktree"),
    pytest.param("/t/shared/.claude/worktrees/one/a", None, False, id="no-lane-dir"),
])
def test_lane_copy(path, lane_dir, expected):
    ctx = SimpleNamespace(
        LANE="hooks",
        LANE_DIR=Path(lane_dir) if lane_dir is not None else None,
        SWT="/t/workcrews/hooks/codeteam-jj-exchange-hooks",
        TEAM_ROOT=Path("/t"),
    )
    assert lane_copy(ctx, path) is expected
