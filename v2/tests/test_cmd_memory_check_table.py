# codechi:test zut
from dan.contracts.test_memory_check import test_memory_check  # noqa: F401

import pytest


@pytest.mark.parametrize("seat,expected", [
    ("lead", "lead (request-lead) cannot use read for handoff in repo: granted none"),
    ("orc", "ghost is not a seat in /scratch/team.toml"),
])
def test_memory_check_target_refusal_order(memory_check, seat, expected):
    check = memory_check(seat)
    result = check("repo", "handoff", "read", target="ghost")
    if seat == "lead":
        assert result == check("repo", "handoff", "read", target="peer")
    assert result == expected
