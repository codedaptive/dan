"""Session-specific review verdicts and findings through the landing command."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_findings_by_test", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected command")))
    return SimpleNamespace(dir=tmp_path, v55=False, c=lambda key, default: default,
                           m={}, manifest="team.toml")


def write(team, folder, key, value):
    path = team.dir / folder / f"{key}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(value))


def args(key="wo-one", by="Kong", **kwargs):
    return SimpleNamespace(feature=key, by=by, open=kwargs.get("open", False),
                           zone=kwargs.get("zone"), json=kwargs.get("json", False))


def finding(fid, by, also, state, zone, wos, where, what):
    return {"id": fid, "by": by, "also": also, "state": state, "zone": zone,
            "wos": wos, "severity": 2, "kind": "bug", "where": where, "what": what}


def test_findings_parser_accepts_by(monkeypatch):
    handler = Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=object()))
    monkeypatch.setattr(cl, "cmd_findings", handler)
    cl.main(["team.toml", "findings", "wo-one", "--by", "Kong"])
    assert handler.call_args.args[1].feature == "wo-one"
    assert handler.call_args.args[1].by == "Kong"


def test_v54_pass_lists_own_and_agreed_open_and_closed_findings(team, capsys):
    write(team, "reviews", "wo-one", {"reviewers": {"Kong": "pass", "Alice": "findings"},
                                      "tip": "1234567890abcdef"})
    own = finding("wo-one#1", "Kong", [], "open", "app", ["wo-one"], "a.py:1", "own")
    other = finding("wo-one#2", "Alice", [], "open", "app", ["wo-one"], "b.py:2", "other")
    agreed = finding("feature#1", "Alice", ["Kong"], "closed", "app", ["wo-one"], "c.py:3", "agreed")
    unrelated = finding("feature#2", "Kong", [], "open", "app", ["wo-two"], "d.py:4", "unrelated")
    write(team, "findings", "wo-one", [own, other])
    write(team, "findings", "feature", [own, agreed, unrelated])
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out.splitlines() == [
        "verdict by Kong: pass at 1234567890ab",
        "wo-one#1  open  sev 2 bug  zone app  wos wo-one  by Kong  a.py:1: own",
        "feature#1  closed  sev 2 bug  zone app  wos wo-one  by Alice+Kong  c.py:3: agreed",
    ]


def test_v54_pending_verdict(team, capsys):
    write(team, "reviews", "wo-one", {"reviewers": {"Kong": "pending"}, "tip": "abcdef1234567890"})
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == "verdict by Kong: pending at abcdef123456\nno findings\n"


def test_no_recorded_verdict(team, capsys):
    write(team, "reviews", "wo-one", {"reviewers": {"Alice": "pass"}, "tip": "abcdef1234567890"})
    cl.cmd_findings(team, args())
    assert capsys.readouterr().out == "verdict by Kong: none recorded\nno findings\n"


def test_v55_approval_is_guard_pass(team, capsys):
    team.v55 = True
    write(team, "approvals", "changealpha", {"commit_id": "1234567890abcdef", "approved": "2026-11-20T10:00:00+00:00"})
    cl.cmd_findings(team, args("change"))
    assert capsys.readouterr().out == "verdict by Kong: pass at 1234567890ab\nno findings\n"


def test_v55_guard_sees_all_sent_back_rounds_and_latest_verdict(team, capsys):
    team.v55 = True
    write(team, "sent-back", "changealpha", {
        "change_id": "changealpha", "commit_id": "bbbbbbbbbbbb2222", "zone": "app", "time": "2026-11-20T12:00:00",
        "findings": [{"where": "new.py:2", "severity": 1, "what": "new problem"}],
        "earlier": [{"commit_id": "aaaaaaaaaaaa1111", "zone": "app", "time": "2026-11-19T09:00:00",
                     "findings": [{"where": "old.py:1", "severity": 2, "what": "old problem"}]}]})
    cl.cmd_findings(team, args("change"))
    assert capsys.readouterr().out == (
        "verdict by Kong: findings at bbbbbbbbbbbb\n"
        "sent-back changealpha at aaaaaaaaaaaa  2026-11-19T09:00:00  sev 2  zone app  old.py:1: old problem\n"
        "sent-back changealpha at bbbbbbbbbbbb  2026-11-20T12:00:00  sev 1  zone app  new.py:2: new problem\n")


def test_v55_sent_back_round_without_time_says_so(team, capsys):
    team.v55 = True
    write(team, "sent-back", "changealpha", {
        "change_id": "changealpha", "commit_id": "bbbbbbbbbbbb2222", "zone": "app",
        "findings": [{"where": "new.py:2", "severity": 1, "what": "new problem"}]})
    cl.cmd_findings(team, args("change"))
    assert capsys.readouterr().out.splitlines()[1] == (
        "sent-back changealpha at bbbbbbbbbbbb  time not recorded  sev 1  zone app  new.py:2: new problem")


def test_v55_post_publish_findings_print_by_their_by(team, capsys, monkeypatch):
    team.v55 = True
    monkeypatch.setattr(cl, "published_change", lambda team, key: {"change_id": "changealpha"})
    mine = dict(finding("changealpha#1", "Nagatha", [], "open", "app", [], "a.py:1", "mine"), change_id="changealpha")
    kongs = dict(finding("changealpha#2", "Kong", [], "closed", "app", [], "b.py:2", "kongs"), change_id="changealpha")
    write(team, "findings", "changealpha", [mine, kongs])
    cl.cmd_findings(team, args("change", by="Nagatha"))
    assert capsys.readouterr().out.splitlines() == [
        "verdict by Nagatha: none recorded",
        "changealpha#1  open  sev 2 bug  zone app  change changealpha  by Nagatha  a.py:1: mine",
    ]


def test_v55_ambiguous_change_prefix_is_refused(team, capsys):
    team.v55 = True
    write(team, "approvals", "changealpha", {"commit_id": "1111111111111111", "approved": "2026-11-20"})
    write(team, "sent-back", "changebeta", {"change_id": "changebeta", "commit_id": "2222222222222222",
                                           "zone": "app", "findings": []})
    with pytest.raises(SystemExit) as exc:
        cl.cmd_findings(team, args("change"))
    assert exc.value.code != 0
    output = capsys.readouterr()
    assert "changealpha" in output.out + output.err
    assert "changebeta" in output.out + output.err


@pytest.mark.parametrize("v55", [False, True], ids=["v54", "v55-guard"])
def test_by_without_a_work_order_or_change_is_refused(team, capsys, v55):
    team.v55 = v55
    with pytest.raises(SystemExit) as exc:
        cl.cmd_findings(team, args(None))
    assert exc.value.code != 0
    output = capsys.readouterr()
    assert "findings <wo|change> --by <session>" in output.out + output.err


def test_json_contains_verdict_findings_and_sent_back(team, capsys):
    write(team, "reviews", "wo-one", {"reviewers": {"Kong": "findings"}, "tip": "1234567890abcdef"})
    item = finding("wo-one#1", "Kong", [], "closed", "app", ["wo-one"], "a.py:1", "own")
    write(team, "findings", "wo-one", [item])
    cl.cmd_findings(team, args(json=True))
    assert json.loads(capsys.readouterr().out) == {
        "verdict": {"by": "Kong", "verdict": "findings", "tip": "1234567890abcdef"},
        "findings": [item], "sent_back": []}


def test_json_has_null_verdict_when_session_has_no_review(team, capsys):
    cl.cmd_findings(team, args(json=True))
    assert json.loads(capsys.readouterr().out) == {"verdict": None, "findings": [], "sent_back": []}


def test_open_and_zone_filter_session_findings(team, capsys):
    write(team, "findings", "wo-one", [
        finding("wo-one#1", "Kong", [], "open", "app", ["wo-one"], "a.py:1", "keep"),
        finding("wo-one#2", "Kong", [], "closed", "app", ["wo-one"], "b.py:2", "closed"),
        finding("wo-one#3", "Kong", [], "open", "cli", ["wo-one"], "c.py:3", "other zone"),
    ])
    cl.cmd_findings(team, args(open=True, zone="app"))
    assert capsys.readouterr().out == ("verdict by Kong: none recorded\n"
        "wo-one#1  open  sev 2 bug  zone app  wos wo-one  by Kong  a.py:1: keep\n")


def test_non_guard_does_not_see_guard_sent_back(team, capsys):
    team.v55 = True
    write(team, "sent-back", "changealpha", {"change_id": "changealpha", "commit_id": "1234567890abcdef",
        "zone": "app", "findings": [{"where": "a.py:1", "severity": 1, "what": "guard only"}]})
    cl.cmd_findings(team, args("change", by="Alice"))
    assert capsys.readouterr().out == "verdict by Alice: none recorded\nno findings\n"


def test_without_by_keeps_existing_output(team, capsys):
    write(team, "findings", "wo-one", [
        finding("wo-one#1", "Alice", [], "open", "app", ["wo-one"], "a.py:1", "existing"),
    ])
    cl.cmd_findings(team, SimpleNamespace(feature="wo-one", open=False, zone=None, json=False))
    assert capsys.readouterr().out == "wo-one#1  open  sev 2 bug  zone app  wos wo-one  by Alice  a.py:1: existing\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
