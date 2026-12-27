# codechi:test zit
"""Review command decisions on an isolated team."""

import json
from contextlib import nullcontext
from types import SimpleNamespace as Args
from unittest.mock import Mock

import pytest

from dan.landing.approval import accept, fold, inspect, preview, returns, send_back, squash, storage, withdraw
from dan.landing.landing import integration
from dan.model.errors import JjError
from tests.unit.landing_cases import landing_case  # noqa: F401
from test_landing_backout_record import _batch, _git


@pytest.mark.parametrize(
    "zone,commit,landed,published",
    [
        ("app", "tip", None, True),
        ("app", "later", "tip", True),
        ("app", "other", None, False),
        ("web", "tip", None, False),
    ],
)
def test_publish_only_matching_approval(landing_case, zone, commit, landed, published):
    ports, team = landing_case
    path = team.dir / "approvals" / f"{commit}.json"
    ports.files.ensure_folder(path.parent)
    team.save_record(path, dict(zone=zone, commit_id=commit, landed=landed))
    storage.mark_approval_published(ports, team, "app", "tip")
    assert json.loads(ports.files.read_text(path)).get("published", False) is published


@pytest.mark.parametrize("commit", [None, "old"])
def test_fix_requires_current_review(landing_case, commit):
    ports, team = landing_case
    with pytest.raises(SystemExit) as exc:
        accept._approve_with_fix(ports, team, Args(change="A", commit=commit), "A", "app", "tip", None)
    assert exc.value.code == 5
    assert not ports.files.exists(team.dir / "approvals")


@pytest.mark.parametrize("status,expected", [(0, True), (1, False), (128, None)])
def test_publication_guard(landing_case, monkeypatch, status, expected):
    ports, team = landing_case
    team.m["base"] = "stable"
    git = Mock(return_value=Args(returncode=status, stderr="unreadable\nmore"))
    monkeypatch.setattr(accept, "git", git)
    if expected is None:
        with pytest.raises(SystemExit) as exc:
            accept.commit_on_base(ports, team, "tip", "send-back")
        assert exc.value.code == 1
    else:
        assert accept.commit_on_base(ports, team, "tip", "send-back") is expected
    assert git.call_args.args[-2:] == ("tip", "refs/heads/stable")


@pytest.mark.parametrize("ledger,docs", [
    pytest.param(None, False, id="default-ledger"),
    pytest.param("/guards/ledger.json", False, id="configured-ledger"),
    pytest.param(None, True, id="docs-request-squash"),
])
def test_fix_folder(landing_case, monkeypatch, ledger, docs, capsys):
    ports, team = landing_case
    ports.history.current_commit = Mock(return_value=("change", "tip"))
    parent = team.root / "exchange/Kong" if not ledger else team.root.parent / "guards"
    ports.history.fix_folder = Mock(return_value=("change", "tip", parent / "fix", "fix"))
    if docs:
        team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107"})
        ports.history.squash_out = Mock(return_value=None)
        ports.history_git = lambda args, repo: Args(stdout=(
            "refs/wuji/request-squash/orc/rwt-docs-follow-107 tip\n"
            if args[0] == "for-each-ref" else "change\n"
        ))
        with pytest.raises(SystemExit) as exc:
            inspect.cmd_fix_folder(ports, team, Args(change="old"))
        assert exc.value.code == 5
        assert capsys.readouterr().err.strip() == (
            "fix-folder old: docs:docs-follow-107 is a docs squash; the docs seat fixes it in a new docs request"
        )
        assert not ports.files.exists(parent)
        ports.history.fix_folder.assert_not_called()
        return
    monkeypatch.setattr(integration, "zone_at_commit", lambda *args: "app")
    monkeypatch.setattr(inspect, "guard_ledger", lambda *args, **kw: ledger)
    monkeypatch.setattr(inspect, "zone_folder_paths", lambda *args: ["src"])
    inspect.cmd_fix_folder(ports, team, Args(change="old"))
    ports.history.fix_folder.assert_called_once_with(team.repo, parent, "change", ["src"])
    text = capsys.readouterr().out
    assert "review it again" in text and "fold app --fix fix" in text


@pytest.mark.parametrize("status,conflicts,code", [("moved", {}, 3), ("conflict", {"tip": ["a", "b"]}, 2)])
def test_fold_refusal(landing_case, capsys, status, conflicts, code):
    ports, _ = landing_case
    with pytest.raises(SystemExit) as exc:
        fold._not_joined(ports, "fold app", "app", Args(status=status, conflicts=conflicts))
    assert exc.value.code == code
    output = capsys.readouterr()
    assert "tip a, b" in output.out if conflicts else "fold again" in output.err


def test_preview_set_in_order(landing_case, monkeypatch, capsys):
    ports, team = landing_case
    team.zones = {"app": []}
    held = {"zones": ["web", "app", "gone", "core"]}
    monkeypatch.setattr(preview.folders_membership, "landing_set", lambda *args: held)
    monkeypatch.setattr(integration, "zone_squash_commit", lambda p, t, z: None if z == "gone" else z.upper())
    assert preview._partner_squashes(ports, team, "A", "APP") == ["WEB", "CORE"]
    assert "zone gone has no squash out" in capsys.readouterr().out


@pytest.mark.parametrize("existing,message", [(False, None), (True, None), (True, "replacement")])
def test_squash_message(landing_case, monkeypatch, existing, message):
    ports, team = landing_case
    team.log({"zit": "zone/app", "commit": "T", "tip": "T", "passed": True})
    ports.history_report = Mock(return_value=Args(stdout="T\n"))
    flow = ports.history
    flow.zit_lock = Mock(return_value=nullcontext())
    flow.squash_out = Mock(return_value="A" if existing else None)
    flow.squash = Mock(return_value=Args(change_id="A", commit_id="tip"))
    flow.rework = Mock(return_value=flow.squash.return_value)
    monkeypatch.setattr(squash, "existing_zone_folder", lambda *args: team.repo)
    monkeypatch.setattr(squash, "set_member", lambda *args: False)
    monkeypatch.setattr(squash, "member_descriptions", lambda *args: "")
    monkeypatch.setattr(squash.landing_membership, "squash_member_subjects", lambda *args: [])
    monkeypatch.setattr(squash.landing_membership, "docs_seat_squash", lambda *args: False)
    monkeypatch.setattr(squash.landing_membership, "carry_squash_approval", Mock())
    monkeypatch.setattr(squash, "widen_zone_folder", Mock())
    monkeypatch.setattr(squash, "record_fixes", Mock())
    squash.cmd_squash(ports, team, Args(zone="app", message=message))
    if existing:
        flow.squash.assert_not_called()
        assert flow.rework.call_args.kwargs.get("message") == message
        assert ("message" in flow.rework.call_args.kwargs) == bool(message)
    else:
        flow.rework.assert_not_called()
        assert flow.squash.call_args.args[-1] == "squash zone/app"


def test_squash_fixes_recorded_before_widen(landing_case, monkeypatch):
    ports, team = landing_case
    fixes = ["kwokuolwxszlynvrskopnztuqwkuqmul#1", "kwokuolwxszlynvrskopnztuqwkuqmul#2"]
    findings = team.dir / "findings" / "kwokuolwxszlynvrskopnztuqwkuqmul.json"
    ports.files.ensure_folder(findings.parent)
    ports.files.write_text(findings, json.dumps([{"id": fid, "state": "open"} for fid in fixes]))
    team.log({"zit": "zone/app", "commit": "T", "tip": "T", "passed": True})
    ports.history_report = Mock(return_value=Args(stdout="T\n"))
    flow = ports.history
    flow.zit_lock = Mock(return_value=nullcontext())
    flow.squash_out = Mock(return_value=None)
    flow.squash = Mock(return_value=Args(change_id="swlpwmluusswuvozptnomwrlzymvuxnz", commit_id="9f75db1607"))
    monkeypatch.setattr(squash, "existing_zone_folder", lambda *args: team.repo)
    monkeypatch.setattr(squash, "set_member", lambda *args: False)
    monkeypatch.setattr(squash, "member_descriptions", lambda *args: "")
    monkeypatch.setattr(squash.landing_membership, "squash_member_subjects", lambda *args: [])
    monkeypatch.setattr(squash.landing_membership, "docs_seat_squash", lambda *args: False)
    monkeypatch.setattr(squash.landing_membership, "carry_squash_approval", Mock())
    monkeypatch.setattr(squash, "widen_zone_folder", Mock(side_effect=KeyboardInterrupt))
    with pytest.raises(KeyboardInterrupt):
        squash.cmd_squash(ports, team, Args(zone="app", message=None, fixes=fixes))
    path = team.dir / "v55-fixes.json"
    assert json.loads(ports.files.read_text(path) if ports.files.exists(path) else "{}") == {
        "swlpwmluusswuvozptnomwrlzymvuxnz": [
            "kwokuolwxszlynvrskopnztuqwkuqmul#1", "kwokuolwxszlynvrskopnztuqwkuqmul#2"
        ],
        "commit/9f75db1607": ["kwokuolwxszlynvrskopnztuqwkuqmul#1", "kwokuolwxszlynvrskopnztuqwkuqmul#2"],
    }


@pytest.mark.parametrize("state", ["open", "closed", "dropped"])
def test_mixed_fixes(landing_case, monkeypatch, state):
    ports, team = landing_case
    monkeypatch.setattr(squash, "load_slow_tests", lambda *a, **kw: [{"id": "slow#1", "state": state}])
    monkeypatch.setattr(squash, "find_finding", lambda *a, **kw: {"state": "open"})
    args = Args(zone="app", fixes=["finding#1", "slow#1"])
    if state == "open":
        assert squash._open_fixes(ports, team, args) == args.fixes
    else:
        with pytest.raises(SystemExit) as exc:
            squash._open_fixes(ports, team, args)
        assert exc.value.code == 1


def test_squash_conflict(landing_case, capsys):
    ports, _ = landing_case
    error = JjError("refused")
    squash._exit_on_conflict(ports, "app", error)
    error.answer = {"outcome": "conflict", "files": ["a", "b"]}
    with pytest.raises(SystemExit) as exc:
        squash._exit_on_conflict(ports, "app", error)
    assert exc.value.code == 2
    assert capsys.readouterr().out.splitlines() == ["squash app: conflicted", "  a", "  b"]


@pytest.mark.parametrize("where,severity", [("src", "1"), ("src:3-5", "4"), ("a b:3", "2")])
def test_bad_finding(landing_case, where, severity):
    ports, _ = landing_case
    with pytest.raises(SystemExit) as exc:
        send_back._check_findings(ports, Args(change="A", finding=[(where, severity, "fix")]))
    assert exc.value.code == 5


def test_comments_never_send_back(landing_case):
    ports, _ = landing_case
    comment = ("src:1", "3", "Kind: comment")
    bug = ("src:2-5", "1", "wrong result")
    args = Args(change="A", finding=[comment, bug])
    assert send_back._sendable(ports, args) == [bug]
    args.finding.pop()
    with pytest.raises(SystemExit) as exc:
        send_back._sendable(ports, args)
    assert exc.value.code == 5


def review_round(commit, **fields):
    return (
        dict(
            zone="app",
            commit_id=commit,
            findings=[dict(where="src:3", severity=1, what=commit)],
            time="2026-12-14T10:00:00+00:00",
            previous_approval=None,
        )
        | fields
    )


def test_send_back_preserves_dropped_round(landing_case):
    ports, team = landing_case
    path = team.dir / "sent-back/A.json"
    ports.files.ensure_folder(path.parent)
    rounds = [review_round("first"), review_round("second", dropped={"reason": "done"})]
    team.save_record(path, dict(change_id="A", earlier=rounds[:1], **rounds[1]))
    assert send_back._earlier(ports, Args(change="A"), path) == {"earlier": rounds}
    ports.files.write_text(path, "bad")
    with pytest.raises(SystemExit):
        send_back._earlier(ports, Args(change="A"), path)
    assert ports.files.read_text(path) == "bad"


@pytest.mark.parametrize(
    "previous,dropped,expected",
    [(None, False, ["first", "second"]), ("old", False, ["second"]), (None, True, ["first"]), ("old", True, [])],
)
def test_open_rounds(landing_case, previous, dropped, expected):
    ports, team = landing_case
    path = team.dir / "sent-back/A.json"
    ports.files.ensure_folder(path.parent)
    latest = review_round("second", previous_approval=previous)
    if dropped:
        latest["dropped"] = {"reason": "done"}
    team.save_record(path, dict(change_id="A", earlier=[review_round("first")], **latest))
    assert [r["what"] for r in returns.sent_back_open(ports, team, "app")] == expected
    assert returns.sent_back_open(ports, team, "web") == []


@pytest.mark.parametrize("squash_out,expected_exit", [
    pytest.param(True, 0, id="docs-squash-out"),
    pytest.param(False, 5, id="docs-no-squash"),
])
def test_squash_withdraw_docs_request(tmp_path, monkeypatch, capsys, squash_out, expected_exit):
    ports, team, repo, _, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    team.notify = Mock()
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107"})
    change = "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"
    _git(repo, "checkout", "-b", "docs-work")
    _git(repo, "commit", "--allow-empty", "-m", f"docs squash\n\nWuji-Change-Id: {change}")
    commit = _git(repo, "rev-parse", "HEAD")
    ref = "refs/wuji/request-squash/orc/rwt-docs-follow-107"
    if squash_out:
        _git(repo, "update-ref", ref, commit)
    storage.save_approval(ports, team, "docs:docs-follow-107", commit, "review", None)
    calls = []

    def wuji(args, cwd):
        calls.append(args)
        _git(cwd, "update-ref", "-d", ref)
        return {"change_id": change, "commit": commit}

    monkeypatch.setattr(ports.workflow, "codeteam_ccwuji", wuji)
    exit_code = 0
    try:
        withdraw.cmd_squash_withdraw(ports, team, Args(zone="docs:docs-follow-107", reason="conflict"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == expected_exit
    if not squash_out:
        assert calls == []
        assert storage.approved_commit(ports, team, "docs:docs-follow-107") == commit
        assert not (team.dir / "withdrawn" / f"{change}.json").exists()
        return
    assert calls == [["withdraw", "orc", "--only", "rwt-docs-follow-107"]]
    assert _git(repo, "for-each-ref", "--format=%(objectname)", f"refs/archive/squash/{change}") == commit
    assert _git(repo, "for-each-ref", "--format=%(refname)", ref) == ""
    assert all(
        record.get("zone") != "docs:docs-follow-107" or record.get("published")
        for record in (json.loads(path.read_text()) for path in (team.dir / "approvals").glob("*.json"))
    )
    path = team.dir / "withdrawn" / f"{change}.json"
    assert path.exists()
    record = json.loads(path.read_text())
    assert (record["zone"], record["commit_id"], record["reason"]) == ("docs:docs-follow-107", commit, "conflict")
    assert f"withdrew {change} {commit}; kept as refs/archive/squash/{change}" in capsys.readouterr().out


def test_withdraw_requires_reason(landing_case):
    ports, team = landing_case
    with pytest.raises(SystemExit) as exc:
        withdraw.cmd_squash_withdraw(ports, team, Args(zone="app", reason="  "))
    assert exc.value.code == 2


@pytest.mark.parametrize("approved,recipients", [(None, ["Kong"]), ("tip", ["Kong", "Nagatha"])])
def test_withdraw_recipients(landing_case, approved, recipients):
    _, team = landing_case
    withdraw._tell_withdrawn(team, "app", "A", "tip", "wrong target", approved)
    assert [
        who for who, kind, text in team.notifications if kind == "NOTE" and "wrong target" in text
    ] == recipients
