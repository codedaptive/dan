# codechi:test zut
import pytest

from dan.landing.folders.unheld_findings import unheld_findings


@pytest.mark.parametrize("rec,findings,expected", [
    pytest.param({},
                 [{"where": "a:1", "text": "first"}, {"where": "b:2", "text": "second"}],
                 [{"where": "a:1", "text": "first"}, {"where": "b:2", "text": "second"}],
                 id="no-held-key"),
    pytest.param({"findings_held": [["b:2", "second"]]},
                 [{"where": "a:1", "text": "first"}, {"where": "b:2", "text": "second"},
                  {"where": "c:3", "text": "third"}],
                 [{"where": "a:1", "text": "first"}, {"where": "c:3", "text": "third"}],
                 id="some-held"),
    pytest.param({"findings_held": [["a:1", "first"], ["b:2", "second"]]},
                 [{"where": "a:1", "text": "first"}, {"where": "b:2", "text": "second"}],
                 [], id="all-held"),
])
def test_unheld_findings(rec, findings, expected):
    assert unheld_findings(rec, findings) == expected
