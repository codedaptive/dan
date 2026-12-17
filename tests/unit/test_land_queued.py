# codechi:test zut
"""Queue wait and run times in job output."""
import pytest

from dan.landing.landing.outcomes import queued_seconds

SUMMARY = "zone-test: PASS (exit 0); record /t/.test-record.json"


@pytest.mark.parametrize("text,expected", [
    pytest.param(f"log line\nzone-tool: queued 612 s, ran 2 s (job 20261113-180437-ea3aee)\n{SUMMARY}\n", 612, id="one"),
    pytest.param(f"zone-tool: queued 10 s, ran 5 s (job a)\n{SUMMARY}\n"
                 f"zone-tool: queued 7 s, ran 1 s (job b)\n{SUMMARY}\n", 17, id="two"),
    pytest.param("zone-tool: queued 99 s, ran 1 s (job x)\nmore output\n", None, id="not-before-summary"),
    pytest.param(f"{SUMMARY}\n", None, id="no-wait"),
])
def test_queued_seconds(text, expected):
    assert queued_seconds(text) == expected
