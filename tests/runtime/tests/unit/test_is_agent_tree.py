# codechi:test zut
import pytest


@pytest.mark.parametrize("path,branch,expected", [
    ("/r/.claude/worktrees/agent-a123", "", True),
    ("/r/wo/z/item", "req/z/rwt-agent-a123", True),
    ("/r/wo/z/item", "req/z/rwt-item", False),
    ("/r/agent-", "", False),
    ("wo/z/item", "", False),
], ids=["agent-folder", "rwt-agent-branch", "item", "empty-id", "ccwuji-folder"])
def test_is_agent_tree(path, branch, expected):
    from dan.runtime.api_resume.is_agent_tree import is_agent_tree

    assert is_agent_tree(path, branch) is expected
