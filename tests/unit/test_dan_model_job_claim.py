# codechi:test zut
import pytest

from dan.model.job_claim import JobClaim


@pytest.mark.parametrize("claim, text", [
    pytest.param(JobClaim(4242, "alpha", 1700000000.5), None, id="alpha"),
    pytest.param(JobClaim(1, "host.local", 0.0), None, id="zero-time"),
    pytest.param(JobClaim(99999, "with space", 1700000123.0), None, id="host-with-space"),
    pytest.param(None, "", id="empty"),
    pytest.param(None, "not a claim", id="not-a-claim"),
])
def test_job_claim(claim, text):
    assert JobClaim.parse(claim.format() if claim is not None else text) == claim
