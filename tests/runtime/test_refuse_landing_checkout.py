# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.runtime.worktrees import Worktrees


@pytest.mark.parametrize("branch", ["integration", "release-custom"])
def test_refuses_landing_branches_with_explanation(branch):
    t = SimpleNamespace(repo=Path("/repo"), integration="integration", m={"land": {"enabled": True, "landing": "release-custom"}})
    module = Worktrees(SimpleNamespace())
    with pytest.raises(SystemExit) as exc:
        module.refuse_landing_checkout(t, branch, Path("/repo"))
    message = str(exc.value.code)
    assert f"'{branch}'" in message or f'"{branch}"' in message
    assert "codeteam-land" in message
    assert "queue" in message and "worktree" in message
    assert "moves" in message and "refus" in message


@pytest.mark.parametrize(("landing", "branch", "repo"), [
    (False, "integration", "/repo"),
    (True, "lane/x", "/repo"),
    (True, "integration", "/pin"),
], ids=["non-landing", "lane", "pin"])
def test_other_checkouts_are_allowed(landing, branch, repo):
    t = SimpleNamespace(repo=Path("/repo"), integration="integration", m={"land": {"enabled": landing}})
    module = Worktrees(SimpleNamespace())
    assert module.refuse_landing_checkout(t, branch, Path(repo)) is None
