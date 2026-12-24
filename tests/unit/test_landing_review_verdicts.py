# codechi:test zit
"""Stage 3 verdicts and notification destinations for lone and grouped orders."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review import verdicts
from dan.landing.review.filing import notify_finding
from dan.landing.review import filing as review_filing
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case


def finding(fid, kind, wo="W1"):
    return {"id": fid, "kind": kind, "wos": [wo], "zone": "app", "where": "a.py:3", "severity": 2,
            "what": "broken", "by": "Kong", "also": [], "state": "open", "time": "2026-01-02"}


@pytest.fixture
def setup(monkeypatch, shared_files):
    team, ports = review_case(shared_files)
    team.manifest = "team.toml"
    team.m["seats"] = {"orchestrator": "Skippy"}
    row = {"wo": "W1", "zone": "app", "feature": "feat", "tip": "tip", "seen": {},
           "reviewers": {"Kong": "pending"}, "requested": "2026-01-01", "state": "pending"}
    mocks = SimpleNamespace(**{name: Mock() for name in ("send_review_back", "partner_review_back",
                              "release_reviewed_entry", "review_entry_notice", "update_finding")})
    mocks.review_entry_notice.return_value = "queued"
    for name, mock in vars(mocks).items():
        monkeypatch.setattr(verdicts, name, mock)
    return team, row, mocks, ports


@pytest.mark.parametrize("case", ["set-security", "partner-mixed", "partner-security"])
def test_stage3_verdict(setup, case):
    team, row, mocks, ports = setup
    if case == "set-security":
        row["with"] = [{"wo": "W2", "zone": "app", "tip": "tip2"}]
        security = finding("feat#1", "security")
        security["wos"] = ["W1", "W2"]
        findings = [security]
    else:
        row["with"] = [{"wo": "W2"}]
        findings = [finding("feat#1", "security", "W2")]
        if case == "partner-mixed":
            spec = finding("feat#2", "spec", "W2")
            findings.append(spec)
    ports.save_record(team.dir / "findings" / "feat.json", findings)
    verdicts.stage3_verdict(team, team.dir / "review.json", row, "Kong", ports=ports)
    if case == "set-security":
        assert (row["reviewers"]["Kong"], row["state"]) == ("pass", "land")
        mocks.partner_review_back.assert_not_called()
        mocks.send_review_back.assert_not_called()
    elif case == "partner-mixed":
        mocks.partner_review_back.assert_called_once_with(team, "W2", [spec], "Kong", "W1", ports=ports)
    else:
        mocks.partner_review_back.assert_not_called()
        mocks.release_reviewed_entry.assert_called_once_with(team, "W1", ports=ports)


def test_accept_closes_only_nonsecurity(setup):
    team, row, mocks, ports = setup
    row["seen"] = {"Kong": ["tip"]}
    ports.save_record(team.dir / "findings" / "feat.json", [finding("feat#1", "security"), finding("feat#2", "spec")])
    ports.now = lambda: "now"
    verdicts.accept_stage3(team, row, ports=ports)
    assert row["state"] == "land"
    mocks.update_finding.assert_called_once_with(team, "feat#2", state="closed", reason="fixed before landing", closed="now", ports=ports)


def test_notify_nonsecurity_still_routes_as_before(setup):
    team, _, _, _ = setup
    args = SimpleNamespace(wo=["W1"], zone="app", where="a.py:3", severity=2, kind="spec", what="broken", belongs=None)
    notify_finding(team, args, "feat#1", "Kong")
    team.notify.assert_called_once_with("Coordinator-app", "REQUEST", "FIX-FORWARD feat#1 | zone app | work orders W1 | sev 2 spec | a.py:3: broken | from Kong. Route as a work order; it lands with codeteam-land team.toml land <wo> --fixes feat#1. Not real: codeteam-land team.toml finding-drop feat#1 --reason <why>.")


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, review_filing, 'now')
    isolate(monkeypatch, verdicts, 'now', 'save_record')


@pytest.mark.parametrize("mixed", [False, True], ids=["security", "security-and-spec"])
def test_single_order_holds_only_the_spec_finding(setup, mixed):
    team, row, mocks, ports = setup
    row["tip"] = "doc-fix"
    findings = [finding("feat#1", "security")]
    if mixed:
        findings.append(finding("feat#2", "spec"))
    ports.save_record(team.dir / "findings/feat.json", findings)
    verdicts.stage3_verdict(team, team.dir / "reviews/W1.json", row, "Kong", ports=ports)
    assert row["seen"] == {"Kong": ["doc-fix"]}
    mocks.update_finding.assert_not_called()
    if mixed:
        assert row["state"] == row["reviewers"]["Kong"] == "findings" and row["sent_back"]
        mocks.send_review_back.assert_called_once_with(team, row, findings[1:], "Kong", ports=ports)
        mocks.release_reviewed_entry.assert_not_called()
    else:
        assert (row["state"], row["reviewers"]["Kong"]) == ("land", "pass")
        mocks.release_reviewed_entry.assert_called_once_with(team, "W1", ports=ports)
        mocks.send_review_back.assert_not_called()


def test_security_request_goes_directly_to_orchestrator(setup):
    team, _, _, _ = setup
    args = SimpleNamespace(wo=["W1"], zone="app", where="a.py:3", severity=2, kind="security", what="broken", belongs=None)
    notify_finding(team, args, "feat#1", "Kong")
    [notice] = team.notify.call_args_list
    to, kind, text = notice.args
    assert (to, kind) == ("Skippy", "REQUEST")
    assert text.startswith("FIX-FORWARD feat#1 | zone app | work orders W1 | sev 2 security")
    assert "holds nothing" in text and "Route to Coordinator-app as a fix-forward work order" in text
