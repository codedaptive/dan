# codechi:test zit
import json
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.approval.storage import approved_commit, save_approval
from dan.landing.approval.verify import standing_approval
from dan.landing.documents.squash import cmd_docs_land
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing import documentation, membership
from dan.landing.landing.change import cmd_land_change
from dan.landing.landing.integration import zone_squash_commit
from dan.landing.shared.records import save_record
from tests.unit.landing_cases import landing_case  # noqa: F401
from test_landing_sets_held import make_held_set_case

KEY = "docs:docs-follow-107"
SQUASH = ["squash", "orc", "--only", "rwt-docs-follow-107", "--message=docs: land docs-follow-107"]


@pytest.mark.parametrize(
    "ref_commit, prior, comment_only, expected_exit, approved, refusal, expected_calls",
    [
        pytest.param("commit-2", None, True, 5, None, f"{KEY}'s squash moved from commit-1 to commit-2",
                     [SQUASH], id="moved"),
        pytest.param("commit-1", None, True, None, "commit-1", None, [SQUASH], id="current"),
        pytest.param("commit-1", "commit-0", False, 5, None, None,
                     [SQUASH, ["withdraw", "orc", "--only", "rwt-docs-follow-107"]], id="refused-drops-approval"),
        pytest.param("commit-1", None, False, 5, None, None,
                     [SQUASH, ["withdraw", "orc", "--only", "rwt-docs-follow-107"]], id="refused-no-approval"),
    ],
)
def test_docs_land_approves_only_the_current_squash(
    landing_case, monkeypatch, capsys, ref_commit, prior, comment_only, expected_exit, approved, refusal, expected_calls
):
    ports, team = landing_case
    team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107", "zone_boundary": "base"})
    if prior:
        save_approval(ports, team, KEY, prior, "docs-seat", None)
    assert approved_commit(ports, team, KEY) == prior
    calls = []

    def wuji(args, repo):
        calls.append(args)
        return {"change_id": "change-1", "commit": "commit-1"}

    def git(args, repo):
        if args[0] == "for-each-ref":
            return SimpleNamespace(stdout=f"refs/wuji/request-squash/orc/rwt-docs-follow-107 {ref_commit}\n")
        if args[:2] == ["log", "-1"]:
            return SimpleNamespace(stdout="change-1\n")
        if args[0] == "rev-list":
            return SimpleNamespace(stdout="")
        return SimpleNamespace(stdout="docs: follow squash x\n")

    ports.workflow = SimpleNamespace(codeteam_ccwuji=wuji, zit_lock=lambda *args: nullcontext())
    ports.commit_header = Mock(return_value=(["parent"], ["Wuji-Squash-Of: source"]))
    ports.history_git = git
    ports.history.would_merge = Mock(return_value=SimpleNamespace(clean=True))
    monkeypatch.setattr(documentation, "comment_only_squash", lambda *a: comment_only)
    ports.docs_seat_squash = partial(membership.docs_seat_squash, ports)
    ports.output = Mock()
    queue = SimpleNamespace(note_docs_land=Mock())
    ports.docs_queue = lambda: queue
    ports.error = Mock()
    exit_code = None
    try:
        cmd_docs_land(ports, team, SimpleNamespace(wo="docs-follow-107"))
    except SystemExit as exc:
        exit_code = exc.code

    assert exit_code == expected_exit
    assert calls == expected_calls
    queue.note_docs_land.assert_called_once_with(team.root, "change-1", None)
    ports.error.assert_not_called()
    assert approved_commit(ports, team, KEY) == approved
    landable = standing_approval(ports, team, KEY, zone_squash_commit(ports, team, KEY))
    assert (landable or {}).get("commit_id") == approved
    if refusal:
        assert refusal in capsys.readouterr().err


def test_land_change_lands_docs_request_squash(tmp_path, monkeypatch):
    ports, team, git, repo, app, _, _, _ = make_held_set_case(
        tmp_path, monkeypatch, "outside_set", Path(__file__).resolve().parents[3] / "bin"
    )
    team.m["land"]["jin"] = 2
    save_record(ports, team.dir / "ccwuji-setup.json", {})
    git(app, "commit", "--amend", "-m", "docs request\n\nWuji-Change-Id: kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk")
    commit = git(app, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/wuji/request-squash/orc/rwt-docs-follow-107", commit)
    assert git(repo, "for-each-ref", "--format=%(refname)", "refs/wuji/squash/") == ""
    save_approval(ports, team, "docs:docs-follow-107", commit, "review", None)

    cmd_land_change(ports, team, SimpleNamespace(change="kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"))

    record = json.loads(ports.files.read_text(team.dir / LANDING_FILE))
    assert record["zone"] == "docs:docs-follow-107"
    assert record["commit"] == commit
    assert record["change_id"] == "kkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk"
    assert git(repo, "show", "refs/heads/integration:app/file") == "app"
