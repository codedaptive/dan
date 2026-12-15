"""A request can leave its folder only after the relevant work has been preserved."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import changes, remove
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case()
    team = RequestTeam(ports)
    tree = team.root / "wo/app/work"
    ports.files.ensure_folder(tree)
    ports.files.write_text(tree / ".git", "worktree")
    ports.files.ensure_folder(team.dir / "queue")
    team.save_wo(dict(wo="work", zone="app", workspace="rwt-work", tree=str(tree), paths=["app"]))
    return team, ports, tree


@pytest.mark.parametrize("status,expected", [
    (" M app/a\0 D other/b\0", " M app/a"),
    (" D other/b\0", ""),
    ("?? app/new\0", "?? app/new"),
    ("R  app/new\0old\0", "R  old -> app/new"),
])
def test_sparse_status_preserves_columns_and_ignores_omitted_paths(case, monkeypatch, status, expected):
    team, ports, _ = case
    monkeypatch.setattr(changes, "git", Mock(return_value=SimpleNamespace(stdout=status)))
    assert changes.uncommitted(ports, team.wo("work")) == expected


@pytest.mark.parametrize("state", ["off", "not-workspace", "queued", "missing", "dirty", "no-reason", "drop-missing"])
def test_refusals_keep_live_record_and_never_remove(case, state, monkeypatch):
    team, ports, tree = case
    args = SimpleNamespace(wo="work", force=state == "drop-missing", drop=state in ("no-reason", "drop-missing"),
                           reason=None if state == "no-reason" else "abandoned")
    if state == "off":
        team.v55 = False
    if state == "not-workspace":
        team.save_wo(dict(wo="work", tree=str(tree)))
    if state == "queued":
        team.save_record(team.dir / "queue/a.json", dict(wo="other", wos=["other", "work"]))
    if state in ("missing", "drop-missing"):
        ports.files.remove_tree(tree)
    before = team.wo("work")
    monkeypatch.setattr(remove, "own_work_tree", Mock(return_value=True))
    monkeypatch.setattr(remove, "uncommitted", Mock(return_value=" M app/a"))
    deleted = Mock()
    monkeypatch.setattr(remove, "remove_request_tree", deleted)
    with pytest.raises(SystemExit) as stopped:
        remove.cmd_folder_remove(ports, team, args)
    assert stopped.value.code == 5 and team.wo("work") == before
    deleted.assert_not_called()


@pytest.mark.parametrize("state", ["retired", "drop", "missing", "live"])
def test_success_keeps_original_retirement_or_drop_reason(case, state, monkeypatch):
    team, ports, tree = case
    path = team.wo_file("work")
    retired = path.with_suffix(".retired.json")
    if state == "retired":
        team.save_record(retired, dict(team.wo("work"), retired="then", retired_reason="switch"))
        ports.files.remove(path)
    if state == "missing":
        ports.files.remove_tree(tree)
    args = SimpleNamespace(wo="work", drop=state == "drop", reason="abandoned", force=state == "missing")
    monkeypatch.setattr(remove, "_refuse_changes", Mock())
    deleted = Mock()
    monkeypatch.setattr(remove, "remove_request_tree", deleted)
    remove.cmd_folder_remove(ports, team, args)
    assert deleted.call_args.kwargs == {"drop": args.drop}
    row = json.loads(ports.files.read_text(retired))
    assert not ports.files.exists(path) and row["removed_by"] == "folder-remove" and row["retired"]
    if state == "retired":
        assert (row["retired"], row["retired_reason"]) == ("then", "switch")
    assert row.get("drop_reason") == ("abandoned" if args.drop else None)


@pytest.mark.parametrize("joined,saved", [(False, False), (True, False), (True, True)])
def test_force_saves_before_discard_and_never_discards_unjoined_work(case, joined, saved, monkeypatch, capsys):
    team, ports, tree = case
    rec = team.wo("work")
    monkeypatch.setattr(remove, "own_work_tree", Mock(return_value=True))
    monkeypatch.setattr(remove, "uncommitted", Mock(return_value=" M app/a"))
    jobs = Mock()
    jobs.git.return_value = SimpleNamespace(returncode=int(not joined))
    jobs.save.return_value = "discarded/work.diff"
    if not saved:
        jobs.save.side_effect = OSError("disk full")
    monkeypatch.setattr(remove, "git", jobs.git)
    monkeypatch.setattr(remove, "save_unsaved_diff", jobs.save)
    if saved:
        remove._save_and_discard(ports, team, "work", tree, rec)
        assert "discarded/work.diff" in capsys.readouterr().out
    else:
        with pytest.raises(OSError if joined else SystemExit):
            remove._save_and_discard(ports, team, "work", tree, rec)
    expected = [call.git(ports, tree, "merge-base", "--is-ancestor", "HEAD", "refs/heads/zone/app", check=False)]
    if joined:
        expected.append(call.save(ports, team, rec))
    if saved:
        expected.extend([call.git(ports, tree, "restore", "--source=HEAD", "--staged", "--worktree", "--", "app"),
                         call.git(ports, tree, "clean", "-fd", "--", "app")])
    assert jobs.mock_calls == expected
