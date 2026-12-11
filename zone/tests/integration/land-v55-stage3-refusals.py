import importlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_stage3_refusals")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="zone integration group only"
)


def team_with_records(root, state):
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                        'guard = "Kong"\n[[lanes]]\nname = "A"\npath = "A"\n'
                        '[[lanes]]\nname = "B"\npath = "B"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    if state == "landed":
        (team.dir / "wo" / "w.landed.json").write_text(json.dumps(
            {"wo": "w", "feature": "original", "landed_at": "2026-11-20T12:00:00Z"}))
    if state in {"sent-back", "sent-back-security", "security-other-feature", "set-member", "pass-recorded",
                 "set-finding", "passed-lone", "passed-set-member", "pending-set-member-other-feature"}:
        row = {"stage": 3, "wo": "w", "zone": "A", "feature": "w", "tip": "0123456789abcdef",
               "reviewers": {}, "commits": {}, "seen": {"Kong": []},
               "requested": "2026-11-19T12:00:00Z", "state": "land"}
        if state in {"sent-back", "sent-back-security", "security-other-feature"}:
            row.update(state="findings", sent_back="2026-11-20T12:00:00Z", reviewers={"Kong": "findings"})
        if state in {"pass-recorded", "passed-lone", "passed-set-member"}:
            row.update(reviewers={"Kong": "pass"}, seen={"Kong": ["0123456789abcdef"]})
        if state == "pending-set-member-other-feature":
            row.update(feature="G", state="pending", reviewers={"Kong": "pending"},
                       commits={"Kong": ["0123456789abcdef"]})
        if state in {"set-member", "set-finding", "passed-set-member", "pending-set-member-other-feature"}:
            row["with"] = [{"wo": "g", "zone": "B", "tip": "G"}]
        (team.dir / "reviews" / "w.json").write_text(json.dumps(row))
        if state in {"set-finding", "passed-set-member", "pending-set-member-other-feature"}:
            partner = {"stage": 3, "wo": "g", "zone": "B", "feature": "g", "tip": "G",
                       "reviewers": {}, "commits": {}, "seen": {"Kong": []},
                       "requested": "2026-11-19T12:00:00Z", "state": "land",
                       "with": [{"wo": "w", "zone": "A", "tip": "0123456789abcdef"}]}
            if state in {"set-finding", "pending-set-member-other-feature"}:
                partner.update(reviewers={"Kong": "pending"}, commits={"Kong": ["G"]}, state="pending")
            if state == "pending-set-member-other-feature":
                partner["feature"] = "G"
            (team.dir / "reviews" / "g.json").write_text(json.dumps(partner))
    return team


@pytest.mark.parametrize("state,command,code,line", [
    pytest.param("landed", "reviewed", 5, "w landed at 2026-11-20T12:00:00Z: file the finding against the landed work with finding original --wo w", id="landed-reviewed"),
    pytest.param("landed", "finding", 5, "w landed at 2026-11-20T12:00:00Z: file the finding against the landed work with finding original --wo w", id="landed-finding-wrong-feature"),
    pytest.param("sent-back", "reviewed", 5, "w was sent back at 2026-11-20T12:00:00Z and has not been queued again: nothing to record", id="sent-back-reviewed"),
    pytest.param("sent-back", "finding", 5, "w was sent back at 2026-11-20T12:00:00Z and has not been queued again: nothing to record", id="sent-back-finding"),
    pytest.param("set-member", "reviewed", 5, "w is a member of the set w + g, which holds its verdict already", id="set-member-reviewed"),
    pytest.param("pass-recorded", "reviewed", 0, "w: pass by Kong already recorded at 0123456789; nothing to record", id="pass-recorded-reviewed"),
    pytest.param("passed-lone", "finding", 0, "w#1", id="passed-lone-finding"),
    pytest.param("passed-set-member", "finding", 5, "w is a member of the set w + g, which holds its verdict already", id="passed-set-member-finding"),
    pytest.param("sent-back-security", "finding", 0, "w#1", id="sent-back-security-finding"),
    pytest.param("set-finding", "finding", 0, "w#1", id="set-member-finding-no-queue-entry"),
    pytest.param("pending-set-member-other-feature", "finding", 5, "w is under review in feature G", id="pending-set-member-other-feature"),
    pytest.param("security-other-feature", "finding", 5, None, id="security-other-feature"),
])
def test_stage3_refusals(tmp_path, monkeypatch, capsys, state, command, code, line):
    team = team_with_records(tmp_path, state)
    monkeypatch.setenv("CODETEAM_SESSION", "Kong")
    review_path = team.dir / "reviews" / "w.json"
    before = review_path.read_bytes() if state == "pass-recorded" else None
    feature = ("F" if state == "pending-set-member-other-feature" else
               "other" if state == "security-other-feature" or (state == "landed" and command == "finding") else "w")
    args = SimpleNamespace(feature=feature, wo=["w"], zone="A", where="A/value:1", severity=2,
                           kind="security" if state in {"sent-back-security", "security-other-feature"} else "spec",
                           what="wrong result", belongs="", same_as=None)
    with patch.object(subprocess, "run", side_effect=AssertionError("unexpected subprocess")):
        try:
            getattr(cl, f"cmd_{command}")(team, args)
            actual = 0
        except SystemExit as exc:
            actual = exc.code
    captured = capsys.readouterr()
    if state == "pending-set-member-other-feature":
        assert "which holds its verdict already" not in captured.err
    if state == "security-other-feature":
        assert cl.load_findings(team, "other") == []
        assert cl.load_findings(team, "w") == []
    assert actual == code
    if line is not None:
        assert line in (captured.out if code == 0 else captured.err)
    if state == "pass-recorded":
        assert review_path.read_bytes() == before
    if state in {"set-finding", "passed-lone", "sent-back-security"}:
        assert [item["id"] for item in cl.load_findings(team, "w")] == ["w#1"]
        if state == "set-finding":
            team.notify.assert_not_called()
        else:
            team.notify.assert_called_once()
    if state == "passed-set-member":
        assert cl.load_findings(team, "w") == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
