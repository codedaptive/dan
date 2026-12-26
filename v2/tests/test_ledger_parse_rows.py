# codechi:test zut
import pytest

from dan.policy.ledger import parse_rows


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
