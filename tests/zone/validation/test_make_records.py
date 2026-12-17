# codechi:test zit
"""Ownership and key salts isolate cached results on unchanged code."""
import pytest
from dan.model.process import Result
from dan.zone.cmd_test_run import cmd_test


@pytest.mark.parametrize("option,first,other", [
    ("--key", "one . owns=a", "one . owns=b"),
    ("--salt", "env:MOOT_X=1", "env:MOOT_X=2"),
    ("--key", "one pkg", "one pkg group=integration"),
])
def test_record_identity(checkout, option, first, other):
    calls = []
    def count(call):
        calls.append(call.argv)
        return 0, Result(0)
    checkout.ports.proc.programs["test-one"] = count
    for value in (first, first, other, other):
        result = checkout.run(cmd_test, "--cached", option, value, "--", "test-one")
        assert result.returncode == 0
    assert len(calls) == 2
