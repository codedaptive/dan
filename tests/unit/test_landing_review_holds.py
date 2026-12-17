# codechi:test zit
"""Security findings bypass the hold and stay open during rereview."""
from unittest.mock import patch

import pytest
from dan.landing.review import rereview
from dan.landing.review.filing import held_for_verdict
from dan.landing.review import filing as review_filing
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case

TIP = "t" * 40
REC = {"wo": "w1", "tip": TIP}
PREVIOUS = {"reviewers": {"Kong": "findings"}, "seen": {"Kong": [TIP]}}


def finding(kind, state="open", by="Kong", wo="w1", fid="f#1", time="2026-11-17T12:00:00"):
    return {"id": fid, "kind": kind, "state": state, "by": by, "also": [], "wos": [wo], "time": time,
            "zone": "cli", "where": "a.py:1", "what": "x"}


@pytest.mark.parametrize("other", [False, True], ids=["security-only", "alongside-spec"])
def test_open_security_never_holds_but_spec_does(shared_files, other):
    team, ports = review_case(shared_files)
    items = [finding("security")]
    if other:
        items.append(finding("spec", fid="f#2"))
    ports.save_record(team.dir / "findings" / "f.json", items)
    with patch.object(rereview, "own_commits", return_value=[]):
        if other:
            with pytest.raises(SystemExit) as refused:
                rereview.reviewer_ranges(team, REC, PREVIOUS, ["Kong"], ports=ports)
            assert refused.value.code == 3
        else:
            assert rereview.reviewer_ranges(team, REC, PREVIOUS, ["Kong"], ports=ports) == {}


def test_open_holding_findings_leave_out_security_dropped_and_other_work_orders(shared_files):
    team, ports = review_case(shared_files)
    items = [finding("security"), finding("spec", state="dropped", fid="f#2"), finding("layer", wo="w2", fid="f#3"),
             finding("test", fid="f#4")]
    ports.save_record(team.dir / "findings" / "f.json", items)
    assert [f["id"] for f in rereview.open_holding_findings(team, "w1", ports=ports)] == ["f#4"]


def test_a_finding_waits_for_the_verdict_unless_it_is_a_security_finding():
    pending = {"w1": {}, "w2": {}}
    assert held_for_verdict(["w1", "w2"], pending, finding("spec")) is True
    assert held_for_verdict(["w1"], pending, finding("security")) is False
    assert held_for_verdict(["w1", "w3"], pending, finding("spec")) is False      # w3 is not under review
    assert held_for_verdict([], pending, finding("spec")) is False


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, review_filing, 'now')
