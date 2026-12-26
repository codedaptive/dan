# codechi:test zut
import pytest
from dan.policy.stage_lead_tokens import stage_lead_tokens


@pytest.mark.parametrize("stage, expected", [
    pytest.param("lead a9d388fea00d62fcf (12-26)", ["agent-a9d388fea00d62fcf"], id="lead-at-start"),
    pytest.param("waits for shared publish: a new joining lead after shared publishes", [], id="lead-mid-stage"),
    pytest.param("building", [], id="building"),
    pytest.param("queued", [], id="queued"),
])
def test_stage_lead_tokens(stage, expected):
    assert stage_lead_tokens(stage) == expected
