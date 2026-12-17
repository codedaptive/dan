# codechi:test zut
"""finding_holds (dan.review.findings; rule 12, D552): a security finding holds nothing, every other kind
holds as before."""

import pytest

from dan.review.findings import finding_holds


@pytest.mark.parametrize("finding,expected", [
    pytest.param({"id": "f#1", "kind": "security", "severity": 1}, False, id="security"),
    pytest.param({"id": "f#1", "kind": "spec"}, True, id="spec"),
    pytest.param({"id": "f#1"}, True, id="no-kind"),
])
def test_finding_holds(finding, expected):
    assert finding_holds(finding) is expected
