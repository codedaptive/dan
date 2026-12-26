# codechi:test zut
import pytest

from dan.policy.stage_only_row import stage_only_row


@pytest.mark.parametrize("trees,tree_exists,expected", [
    pytest.param("-", False, True, id="dash"),
    pytest.param("-", True, False, id="dash-tree-present"),
    pytest.param("", False, True, id="empty"),
    pytest.param("tree-id", True, False, id="tree-id"),
    pytest.param("tree-id", False, True, id="tree-id-gone"),
    pytest.param("agent-lead42", False, False, id="agent-token"),
    pytest.param("agent-lead42", True, False, id="agent-token-tree"),
    pytest.param("wo/hooks/ff-wuv-ssh", True, False, id="tree-path"),
    pytest.param("-,agent-lead42", False, False, id="dash-and-agent"),
])
def test_stage_only_row(trees, tree_exists, expected):
    assert stage_only_row(trees, tree_exists) is expected
