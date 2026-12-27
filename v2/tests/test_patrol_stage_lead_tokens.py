# codechi:test zut
import pytest
from dan.policy.ledger import parse_rows
from dan.policy.stage_lead_tokens import stage_lead_tokens


@pytest.mark.parametrize("stage, expected", [
    pytest.param("lead a9d388fea00d62fcf (12-26)", ["agent-a9d388fea00d62fcf"], id="lead-at-start"),
    pytest.param("waits for shared publish: a new joining lead after shared publishes", [], id="lead-mid-stage"),
    pytest.param("building", [], id="building"),
    pytest.param("queued", [], id="queued"),
])
def test_stage_lead_tokens(stage, expected):
    assert stage_lead_tokens(stage) == expected


def test_stage_lead_tokens_of_a_parsed_ledger_row():
    [[_, stage, _]] = parse_rows(
        "ff-wuv-ssh · lead a9d388fea00d62fcf (12-26) · /home/fixture/devlop/team-dan/wo/hooks/ff-wuv-ssh\n")
    assert stage_lead_tokens(stage) == ["agent-a9d388fea00d62fcf"]
