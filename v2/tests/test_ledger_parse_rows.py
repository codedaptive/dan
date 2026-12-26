# codechi:test zut
import pytest

from dan.policy.ledger import parse_rows
from dan.policy.stage_lead_tokens import stage_lead_tokens


@pytest.mark.parametrize("text, expected", [
    pytest.param("alpha · queued · -", [["alpha", "queued", "-"]], id="row"),
    pytest.param("kept: /t/wo/x 2026-12-24 waits · review · later", [], id="kept-two-dots"),
    pytest.param(
        "kept: /t/wo/x 2026-12-24 waits · review · later\nalpha · queued · -",
        [["alpha", "queued", "-"]],
        id="mixed",
    ),
])
def test_parse_rows(text, expected):
    assert parse_rows(text) == expected


@pytest.mark.parametrize("stage, expected", [
    pytest.param("lead a9d388fea00d62fcf (12-26)", ["agent-a9d388fea00d62fcf"], id="lead-at-start"),
    pytest.param("waits for shared publish: a new joining lead after shared publishes", [], id="lead-mid-stage"),
    pytest.param("building", [], id="building"),
    pytest.param("queued", [], id="queued"),
])
def test_stage_lead_tokens(stage, expected):
    assert stage_lead_tokens(stage) == expected
