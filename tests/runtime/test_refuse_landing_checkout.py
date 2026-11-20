import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("branch", ["integration", "release-custom"])
def test_refuses_landing_branches_with_explanation(load_session_module, branch):
    t = SimpleNamespace(repo=Path("/repo"), integration="integration")
    host = SimpleNamespace(landing=lambda t: True, landing_branch=lambda t: "release-custom", sys=sys)
    module = load_session_module("refuse_landing_checkout", host)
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
def test_other_checkouts_are_allowed(load_session_module, landing, branch, repo):
    t = SimpleNamespace(repo=Path("/repo"), integration="integration")
    host = SimpleNamespace(landing=lambda t: landing, landing_branch=lambda t: "release-custom", sys=sys)
    module = load_session_module("refuse_landing_checkout", host)
    assert module.refuse_landing_checkout(t, branch, Path(repo)) is None
