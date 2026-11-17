"""Stage 3 security findings hold nothing while other findings still hold."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_stage3_security", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def finding(fid, kind, wo="W1"):
    return {"id": fid, "kind": kind, "wos": [wo], "zone": "app", "where": "a.py:3", "severity": 2,
            "what": "broken", "by": "Kong", "also": [], "state": "open", "time": "2026-01-02"}


@pytest.fixture
def setup(monkeypatch, tmp_path):
    team = SimpleNamespace(manifest="team.toml", repo=tmp_path, landing="landing", m={},
                           c=lambda key, default: "Skippy" if key == "orchestrator" else default, notify=Mock())
    row = {"wo": "W1", "zone": "app", "feature": "feat", "tip": "tip", "seen": {},
           "reviewers": {"Kong": "pending"}, "requested": "2026-01-01", "state": "pending"}
    mocks = SimpleNamespace(**{name: Mock() for name in ("security_fix_forward", "send_review_back", "partner_review_back",
                              "save_record", "release_reviewed_entry", "review_entry_notice", "update_finding")})
    mocks.review_entry_notice.return_value = "queued"
    for name, mock in vars(mocks).items():
        monkeypatch.setattr(cl, name, mock, raising=False)
    return team, row, mocks


def test_security_only_passes_lands_and_raises_each(setup, monkeypatch, capsys):
    team, row, mocks = setup
    findings = [finding("feat#1", "security"), finding("feat#2", "security")]
    monkeypatch.setattr(cl, "all_findings", lambda team: findings)
    cl.stage3_verdict(team, Path("review.json"), row, "Kong")
    assert (row["reviewers"]["Kong"], row["state"]) == ("pass", "land")
    assert mocks.security_fix_forward.call_args_list == [
        call(team, findings[0], "work orders W1", "codeteam-land team.toml land <wo> --fixes feat#1"),
        call(team, findings[1], "work orders W1", "codeteam-land team.toml land <wo> --fixes feat#2")]
    mocks.send_review_back.assert_not_called()
    mocks.update_finding.assert_not_called()
    mocks.release_reviewed_entry.assert_called_once_with(team, "W1")
    output = capsys.readouterr().out
    assert "feat#1" in output and "feat#2" in output and "holding nothing" in output


def test_set_security_finding_is_raised_once(setup, monkeypatch):
    team, row, mocks = setup
    row["with"] = [{"wo": "W2", "zone": "app", "tip": "tip2"}]
    security = finding("feat#1", "security")
    security["wos"] = ["W1", "W2"]
    monkeypatch.setattr(cl, "all_findings", lambda team: [security])
    cl.stage3_verdict(team, Path("review.json"), row, "Kong")
    mocks.security_fix_forward.assert_called_once_with(
        team, security, "work orders W1, W2", "codeteam-land team.toml land <wo> --fixes feat#1")
    assert (row["reviewers"]["Kong"], row["state"]) == ("pass", "land")
    mocks.partner_review_back.assert_not_called()
    mocks.send_review_back.assert_not_called()


def test_mixed_verdict_holds_only_nonsecurity(setup, monkeypatch):
    team, row, mocks = setup
    security, spec = finding("feat#1", "security"), finding("feat#2", "spec")
    monkeypatch.setattr(cl, "all_findings", lambda team: [security, spec])
    cl.stage3_verdict(team, Path("review.json"), row, "Kong")
    assert (row["reviewers"]["Kong"], row["state"]) == ("findings", "findings")
    mocks.send_review_back.assert_called_once_with(team, row, [spec], "Kong")
    mocks.security_fix_forward.assert_called_once_with(team, security, "work orders W1", "codeteam-land team.toml land <wo> --fixes feat#1")


def test_partner_security_and_spec_are_split(setup, monkeypatch):
    team, row, mocks = setup
    row["with"] = [{"wo": "W2"}]
    security, spec = finding("feat#1", "security", "W2"), finding("feat#2", "spec", "W2")
    monkeypatch.setattr(cl, "all_findings", lambda team: [security, spec])
    cl.stage3_verdict(team, Path("review.json"), row, "Kong")
    mocks.partner_review_back.assert_called_once_with(team, "W2", [spec], "Kong", "W1")
    mocks.security_fix_forward.assert_called_once_with(team, security, "work orders W2", "codeteam-land team.toml land <wo> --fixes feat#1")


def test_partner_security_alone_does_not_send_partner_back(setup, monkeypatch):
    team, row, mocks = setup
    row["with"] = [{"wo": "W2"}]
    security = finding("feat#1", "security", "W2")
    monkeypatch.setattr(cl, "all_findings", lambda team: [security])
    cl.stage3_verdict(team, Path("review.json"), row, "Kong")
    mocks.partner_review_back.assert_not_called()
    mocks.security_fix_forward.assert_called_once_with(team, security, "work orders W2", "codeteam-land team.toml land <wo> --fixes feat#1")
    mocks.release_reviewed_entry.assert_called_once_with(team, "W1")


def test_accept_closes_only_nonsecurity(setup, monkeypatch):
    team, row, mocks = setup
    row["seen"] = {"Kong": ["tip"]}
    monkeypatch.setattr(cl, "all_findings", lambda team: [finding("feat#1", "security"), finding("feat#2", "spec")])
    monkeypatch.setattr(cl, "now", lambda: "now")
    cl.accept_stage3(team, row)
    assert row["state"] == "land"
    mocks.update_finding.assert_called_once_with(team, "feat#2", state="closed", reason="fixed before landing", closed="now")


def test_reviewer_ranges_skips_open_security(setup, monkeypatch):
    team, _, _ = setup
    monkeypatch.setattr(cl, "review_range", lambda *args: [])
    monkeypatch.setattr(cl, "all_findings", lambda team: [finding("feat#1", "security")])
    try:
        result = cl.reviewer_ranges(team, {"wo": "W1", "tip": "tip"}, {"reviewers": {"Kong": "findings"}, "seen": {}}, ["Kong"])
    except SystemExit:
        result = "refused"
    assert result == {}


def test_notify_security_routes_only_to_shared_router(setup):
    team, _, mocks = setup
    args = SimpleNamespace(wo=["W1", "W2"], zone="app", where="a.py:3", severity=2, kind="security", what="broken", belongs=None)
    cl.notify_finding(team, args, "feat#1", "Perkins")
    mocks.security_fix_forward.assert_called_once_with(team, {"id": "feat#1", "zone": "app", "where": "a.py:3", "severity": 2, "what": "broken", "by": "Perkins"}, "work orders W1, W2", "codeteam-land team.toml land <wo> --fixes feat#1")
    team.notify.assert_not_called()


def test_notify_nonsecurity_still_routes_as_before(setup):
    team, _, mocks = setup
    args = SimpleNamespace(wo=["W1"], zone="app", where="a.py:3", severity=2, kind="spec", what="broken", belongs=None)
    cl.notify_finding(team, args, "feat#1", "Kong")
    team.notify.assert_called_once_with("Coord-app", "REQUEST", "FIX-FORWARD feat#1 | zone app | work orders W1 | sev 2 spec | a.py:3: broken | from Kong. Route as a work order; it lands with codeteam-land team.toml land <wo> --fixes feat#1. Not real: codeteam-land team.toml finding-drop feat#1 --reason <why>.")
    mocks.security_fix_forward.assert_not_called()


def test_request_explains_security_does_not_hold(setup, monkeypatch):
    team, row, _ = setup
    row["recipient"] = "Kong"
    monkeypatch.setattr(cl, "landed_refs", lambda *args: ["refs/heads/landing"])
    assert "A finding of --kind security holds nothing (rule 12)" in cl.stage3_request(team, [row])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
