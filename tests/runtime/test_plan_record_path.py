# codechi:test zut

import pytest
from dan.runtime.planning import Planning


@pytest.fixture
def module():
    return Planning


@pytest.mark.parametrize(
    ("tree", "expected"),
    [
        ("/w/t", "/w/t/.test-record-preflight-plan.jsonl"),
        ("/another/worktree", "/another/worktree/.test-record-preflight-plan.jsonl"),
    ],
)
def test_record_path_is_inside_tree(module, tree, expected):
    assert module.plan_record_path(tree) == expected
