# codechi:test zit
"""A late finding may be actionable even when the reviewer has no verdict to give."""
import json
from types import SimpleNamespace

import pytest
from dan.landing.review import filing, reviewed
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files):
    team, ports = review_case(shared_files)
    ports.session = "Kong"
    team.zones = {"A": ["A"], "B": ["B"]}
    row = dict(stage=3, wo="w", zone="A", feature="w", tip="0123456789abcdef", state="land",
               reviewers={"Kong": "pass"}, seen={"Kong": ["0123456789abcdef"]})
    return team, ports, row


@pytest.mark.parametrize("state,line", [
    ("landed", "w landed at then: file the finding against the landed work with finding original --wo w"),
    ("sent-back", "w was sent back at then and has not been queued again: nothing to record"),
    ("set", "w is a member of the set w + g, which holds its verdict already"),
])
def test_refusal_names_the_recorded_state(case, state, line):
    team, ports, row = case
    if state == "landed":
        ports.save_record(team.dir / "wo/w.landed.json", dict(wo="w", feature="original", landed_at="then"))
    if state == "sent-back":
        row.update(state="findings", sent_back="then")
    if state == "set":
        row["with"] = [dict(wo="g")]
    ports.save_record(team.dir / "reviews/w.json", row)
    assert reviewed.review_refusal(team, "w", ports=ports) == line


def test_an_existing_pass_does_not_rewrite_the_record(case, capsys):
    team, ports, row = case
    path = team.dir / "reviews/w.json"
    text = json.dumps(row)
    ports.files.write_text(path, text)
    reviewed.guard_reviewed(team, "w", "Kong", ports=ports)
    assert capsys.readouterr().out == "w: pass by Kong already recorded at 0123456789; nothing to record\n"
    assert ports.files.read_text(path) == text


@pytest.mark.parametrize("state,kind,feature,expected", [
    ("lone", "spec", "w", "notify"), ("returned", "security", "w", "notify"),
    ("returned", "security", "other", "no work orders under review"),
    ("returned", "spec", "w", "was sent back"), ("passed-set", "spec", "w", "holds its verdict already"),
    ("pending-partner", "spec", "w", "hold"), ("landed", "spec", "other", "finding original --wo w"),
])
def test_late_finding_respects_held_partner_and_feature(case, capsys, state, kind, feature, expected):
    team, ports, row = case
    if state == "returned":
        row.update(state="findings", sent_back="then", reviewers={"Kong": "findings"})
    if state in ("passed-set", "pending-partner"):
        row["with"] = [dict(wo="g")]
        partner = dict(row, wo="g", feature="g", zone="B")
        partner["with"] = [dict(wo="w")]
        if state == "pending-partner":
            partner.update(state="pending", reviewers={"Kong": "pending"})
        ports.save_record(team.dir / "reviews/g.json", partner)
    if state == "landed":
        ports.save_record(team.dir / "wo/w.landed.json", dict(wo="w", feature="original", landed_at="then"))
    else:
        ports.save_record(team.dir / "reviews/w.json", row)
    args = SimpleNamespace(feature=feature, wo=["w"], zone="A", where="A/x:1", severity=2, kind=kind,
                           what="broken", belongs="", same_as=None)
    if expected in ("notify", "hold"):
        filing.cmd_finding(team, args, ports=ports)
        assert capsys.readouterr().out == "w#1\n"
        [record] = json.loads(ports.files.read_text(team.dir / "findings/w.json"))
        assert record["id"] == "w#1" and record["state"] == "open"
        assert team.notify.call_count == int(expected == "notify")
    else:
        with pytest.raises(SystemExit) as refusal:
            filing.cmd_finding(team, args, ports=ports)
        assert refusal.value.code == 5 and expected in capsys.readouterr().err
        assert not list(ports.files.glob(team.dir / "findings", "*.json"))
        team.notify.assert_not_called()
