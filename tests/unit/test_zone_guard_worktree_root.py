# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.hooks.zone_guard.worktree_root import worktree_root


@pytest.mark.parametrize("path,expected", [
    pytest.param("/x\nq/.claude/worktrees/agent-a1/f", Path("/x\nq/.claude/worktrees/agent-a1"), id="newline"),
    pytest.param("/x/q/.claude/worktrees/agent-a1/f", Path("/x/q/.claude/worktrees/agent-a1"), id="worktree"),
    pytest.param("/x/q/f", None, id="outside"),
])
def test_worktree_root(path, expected):
    ctx = SimpleNamespace(LANE_DIR=None, TEAM_ROOT=None, LANE=None,
                          ports=SimpleNamespace(files=SimpleNamespace(exists=lambda p: False)))
    assert worktree_root(ctx, path, staff_position=False) == expected
