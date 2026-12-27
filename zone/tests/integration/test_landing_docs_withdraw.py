# codechi:test zit
import json
from types import SimpleNamespace as Args
from unittest.mock import Mock

import pytest

from dan.landing.approval import storage, withdraw
from dan.model.errors import JjError
from test_landing_backout_record import _batch, _git


@pytest.mark.parametrize(
    "squash_out, code_cut, behaviour, expected_exit, retired, recipients",
    [
        pytest.param(True, False, "success", 0, True, ["Kong", "Nagatha"], id="docs-squash-out"),
        pytest.param(False, False, "success", 5, False, [], id="docs-no-squash"),
        pytest.param(True, True, "success", 5, False, [], id="non-docs-request"),
        pytest.param(True, False, "still-out", 1, False, [], id="withdraw-fails-still-out"),
        pytest.param(True, False, "retired", 1, True, ["Kong", "Nagatha"], id="withdraw-fails-retired"),
    ],
)
def test_squash_withdraw_docs_request(
    tmp_path, monkeypatch, capsys, squash_out, code_cut, behaviour, expected_exit, retired, recipients
):
    ports, team, repo, _, record_file, _ = _batch(tmp_path, monkeypatch, 0)
    record_file.unlink()
    team.notify = Mock()
    zone_folder = Mock()
    monkeypatch.setattr(withdraw, "existing_zone_folder", zone_folder)
    request = {"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107"}
    if code_cut:
        request.update(goal="implement feature", done=["feature works"])
    team.save_wo(request)
    change = "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"
    _git(repo, "checkout", "-b", "docs-work")
    _git(repo, "commit", "--allow-empty", "-m", f"docs squash\n\nWuji-Change-Id: {change}")
    commit = _git(repo, "rev-parse", "HEAD")
    ref = "refs/wuji/request-squash/orc/rwt-docs-follow-107"
    if squash_out:
        _git(repo, "update-ref", ref, commit)
    storage.save_approval(ports, team, "docs:docs-follow-107", commit, "review", None)
    review = team.dir / "sent-back" / f"{change}.json"
    ports.files.ensure_folder(review.parent)
    ports.files.write_text(review, json.dumps({"change_id": change}))
    calls = []

    def wuji(args, cwd):
        calls.append(args)
        if behaviour != "still-out":
            _git(cwd, "update-ref", "-d", ref)
        if behaviour != "success":
            raise JjError("withdraw failed")
        return {"change_id": change, "commit": commit}

    monkeypatch.setattr(ports.workflow, "codeteam_ccwuji", wuji)
    exit_code = 0
    try:
        withdraw.cmd_squash_withdraw(ports, team, Args(zone="docs:docs-follow-107", reason="conflict"))
    except SystemExit as exc:
        exit_code = exc.code

    assert exit_code == expected_exit
    zone_folder.assert_not_called()
    assert calls == ([["withdraw", "orc", "--only", "rwt-docs-follow-107"]] if squash_out and not code_cut else [])
    path = team.dir / "withdrawn" / f"{change}.json"
    assert path.exists() is retired
    assert storage.approved_commit(ports, team, "docs:docs-follow-107") == (None if retired else commit)
    assert review.exists() is not retired
    notifications = [call.args for call in team.notify.call_args_list]
    assert [who for who, _, _ in notifications] == recipients
    assert all(kind == "NOTE" and change in text and "conflict" in text for _, kind, text in notifications)
    if retired:
        record = json.loads(path.read_text())
        assert (record["zone"], record["commit_id"], record["reason"]) == ("docs:docs-follow-107", commit, "conflict")
        assert _git(repo, "for-each-ref", "--format=%(objectname)", f"refs/archive/squash/{change}") == commit
    if behaviour == "success" and retired:
        assert f"withdrew {change} {commit}; kept as refs/archive/squash/{change}" in capsys.readouterr().out
