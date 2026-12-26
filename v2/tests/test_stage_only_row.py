# codechi:test zut
import pytest

from dan.policy.stage_only_row import stage_only_row


@pytest.mark.parametrize("trees,expected", [
    pytest.param("-", True, id="dash"),
    pytest.param("", True, id="empty"),
    pytest.param("tree-id", False, id="tree-id"),
    pytest.param("agent-lead42", False, id="agent-token"),
    pytest.param("/Users/bob/devlop/team-dan/wo/hooks/ff-wuv-ssh", False, id="tree-path"),
    pytest.param("-,agent-lead42", False, id="dash-and-agent"),
])
def test_stage_only_row(trees, expected):
    assert stage_only_row(trees) is expected
