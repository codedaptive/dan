# codechi:test zut
import pytest

from dan.buildq.runner.claimed_tickets import claimed_tickets


@pytest.mark.parametrize("names, expected", [
    pytest.param([], set(), id="empty"),
    pytest.param(["a.claim", "b.claim", "a.claim"], {"a", "b"}, id="claims"),
    pytest.param(["x.json", "x.log", "x.claim.tmp", ".claim", ".hidden.claim"], set(), id="other-names"),
    pytest.param(["job.claim", ".job.claim", "job.json", "other.claim.tmp"], {"job"}, id="mixed"),
])
def test_claimed_tickets(names, expected):
    assert claimed_tickets(iter(names)) == expected
