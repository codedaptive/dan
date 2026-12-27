# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.hooks.zone_guard.lane_copy import lane_copy


@pytest.mark.parametrize("path,lane_dir,swt,cwd,expected", [
    pytest.param("/t/workcrews/other/codeteam-jj-exchange-other/.claude/worktrees/agent-x/a",
                 "/t/workcrews/hooks", "/t/workcrews/hooks/codeteam-jj-exchange-hooks", "/t",
                 False, id="other-lane-worktree"),
    pytest.param("/t/shared/.claude/worktrees/one/a", "/t/workcrews/hooks",
                 "/t/workcrews/hooks/codeteam-jj-exchange-hooks", "/t", False, id="shared-worktree"),
    pytest.param("/t/workcrews/hooks/codeteam-jj-exchange-hooks/.claude/worktrees/agent-x/a",
                 "/t/workcrews/hooks", "/t/workcrews/hooks/codeteam-jj-exchange-hooks", "/t",
                 True, id="own-standing-worktree"),
    pytest.param("/t/zwt/hooks/.claude/worktrees/agent-x/a", "/t/workcrews/hooks",
                 "/t/workcrews/hooks/codeteam-jj-exchange-hooks", "/t", True, id="own-zone-worktree"),
    pytest.param("/t/wo/hooks/req/.claude/worktrees/agent-x/a", "/t/workcrews/hooks",
                 "/t/workcrews/hooks/codeteam-jj-exchange-hooks", "/t", True, id="own-request-worktree"),
    pytest.param("/t/wo/other/req/.claude/worktrees/agent-x/a", "/t/workcrews/hooks",
                 "/t/workcrews/hooks/codeteam-jj-exchange-hooks", "/t", False, id="other-request-worktree"),
    pytest.param("/t/shared/.claude/worktrees/one/a", None,
                 "/t/workcrews/hooks/codeteam-jj-exchange-hooks", "/t", False, id="no-lane-dir"),
    pytest.param("/t/zwt/requests/agent-x/a", "/t/workcrews/hooks", "/t/zwt/hooks",
                 "/t/zwt/requests/agent-x", True, id="own-agent-request"),
    pytest.param("/t/zwt/requests/agent-y/a", "/t/workcrews/hooks", "/t/zwt/hooks",
                 "/t/zwt/requests/agent-x", False, id="other-agent-request"),
    pytest.param("/t/zwt/requests/agent-x/a", "/t/workcrews/hooks", "/t/zwt/hooks",
                 "/t/zwt/hooks", False, id="agent-request-from-lane"),
])
def test_lane_copy(path, lane_dir, swt, cwd, expected):
    ctx = SimpleNamespace(
        LANE="hooks",
        LANE_DIR=Path(lane_dir) if lane_dir is not None else None,
        SWT=swt,
        TEAM_ROOT=Path("/t"),
        cwd=cwd,
    )
    assert lane_copy(ctx, path) is expected
