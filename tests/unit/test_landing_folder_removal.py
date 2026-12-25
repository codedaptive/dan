# codechi:test zit
"""A request can leave its folder only after the relevant work has been preserved."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import changes, remove
from dan.model.errors import GitError, JjError, WujiRefused
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.wujiflow import history_store


@pytest.fixture
def case():
    ports = folder_case()
    ports.proc.programs["make"] = lambda _: (0, Result(0))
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
    assert deleted.call_args.kwargs == {"drop": args.drop, "force": args.force}
    row = json.loads(ports.files.read_text(retired))
    assert not ports.files.exists(path) and row["removed_by"] == "folder-remove" and row["retired"]
    if state == "retired":
        assert (row["retired"], row["retired_reason"]) == ("then", "switch")
    assert row.get("drop_reason") == ("abandoned" if args.drop else None)


BACKUP = "refs/backup/folder-remove/app/rwt-work"
UNJOINED = "branch req/app/rwt-work is not contained in zone/app"


@pytest.fixture
def request_tree(case):
    team, ports, tree = case
    history = ports.git_history
    repo = str(team.repo)
    history.init(repo)
    wuji = ports.history.wuji = history_store(history, team.repo, {"app/a": "base"}, remote=False)
    history.create_branch(repo, "zone/app", "main")
    wuji.initialize(team.repo, "main", "integration", {"app": ["app"]})
    wuji.request_folder(team.repo, "app", "rwt-work", tree, ("app",))
    return team, ports, tree


def _commit(history, tree, text):
    history.working(tree).files["app/a"] = text
    history.stage(tree)
    return history.commit(tree, text.decode(), allow_empty=True)


@pytest.mark.parametrize("change", ["ancestor", "revert", "empty", "squash", "cherry", "partial", "unique"])
def test_containment_requires_all_work(request_tree, change):
    team, ports, tree = request_tree
    history = ports.git_history
    zone = "refs/heads/zone/app"
    tip = _commit(history, tree, b"work")
    if change == "ancestor":
        history.update_ref(tree, zone, tip)
    elif change == "revert":
        tip = _commit(history, tree, b"base")
    elif change == "empty":
        tip = _commit(history, tree, b"base")
        tip = _commit(history, tree, b"base")
    elif change in ("squash", "cherry", "partial"):
        history.checkout(team.repo, "zone/app")
        history.working(team.repo).files["other"] = b"unrelated"
        history.stage(team.repo)
        history.commit(team.repo, "zone only")
        if change == "squash":
            tip = _commit(history, tree, b"second edit")
            _commit(history, team.repo, b"second edit")
        else:
            _commit(history, team.repo, b"work")
            _commit(history, team.repo, b"later edit")
            if change == "partial":
                tip = _commit(history, tree, b"more work")
    expected = tip if change in ("partial", "unique") else None
    assert changes.uncontained_tip(history, str(tree), "app") == expected


@pytest.mark.parametrize("fail", [True, False])
def test_force_saves_before_cleaning(request_tree, fail, monkeypatch, capsys):
    team, ports, tree = request_tree
    history = ports.git_history
    work = history.working(tree)
    work.files.update({"app/a": b"edit", "app/new": b"new", "other": b"outside"})
    monkeypatch.setattr(remove, "uncommitted", lambda *a, **kw: history.status(tree))
    saved = team.dir / "discarded/work.diff"

    def save(*args):
        assert work.files["app/a"] == b"edit" and "app/new" in work.files
        if fail:
            raise OSError("disk full")
        return saved

    monkeypatch.setattr(remove, "save_unsaved_diff", save)
    if fail:
        with pytest.raises(OSError, match="disk full"):
            remove._save_and_discard(ports, team, tree, team.wo("work"))
        assert work.files["app/a"] == b"edit" and "app/new" in work.files
    else:
        assert remove._save_and_discard(ports, team, tree, team.wo("work")) == saved
        assert str(saved) in capsys.readouterr().out
        assert work.files == {"app/a": b"base", "other": b"outside"}


@pytest.mark.parametrize("kind", ["untracked", "tracked", "link"])
def test_only_untracked_regular_harness_files_are_discarded(request_tree, kind, monkeypatch):
    team, ports, tree = request_tree
    names = (".lead-keep", "wait-pid.sh")
    for name in names:
        if kind == "link":
            ports.files.symlink(tree / name, tree / ".git")
        else:
            ports.files.write_text(tree / name, "keep")
        if kind == "tracked":
            ports.git_history.working(tree).files[name] = b"keep"
    ports.git_history.stage(tree)
    monkeypatch.setattr(remove, "uncommitted", lambda *a, **kw: "")
    assert remove._save_and_discard(ports, team, tree, team.wo("work")) is None
    assert all(ports.files.exists(tree / name) == (kind != "untracked") for name in names)


@pytest.mark.parametrize("state", ["plain", "unjoined", "dirty", "retry", "blocked", "other-zone", "no-force"])
def test_only_forced_unjoined_refusal_retries_with_backup(request_tree, monkeypatch, capsys, state):
    team, ports, tree = request_tree
    rec = team.wo("work")
    history = ports.git_history
    tip = _commit(history, tree, b"unique")
    if state == "retry":
        history.update_ref(tree, BACKUP, tip)
    patch = team.dir / "discarded/work.diff" if state == "dirty" else None
    monkeypatch.setattr(remove, "own_work_tree", lambda *a: True)
    monkeypatch.setattr(remove, "_save_and_discard", lambda *a: patch)
    plain = Mock()
    ports.history.remove_folder = plain
    drop = Mock(wraps=ports.history.wuji.remove)
    monkeypatch.setattr(ports.history.wuji, "remove", drop)
    if state != "plain":
        reason = {"blocked": "permission denied", "other-zone": UNJOINED.replace("app", "lib")}.get(state, UNJOINED)
        plain.side_effect = WujiRefused({"verb": "folder", "outcome": "refused", "lines": [reason]})
    if state in ("blocked", "other-zone", "no-force"):
        with pytest.raises(JjError):
            remove._remove_folder(ports, team, rec, tree, force=state != "no-force", drop=False)
        assert ports.files.is_dir(tree)
    else:
        remove._remove_folder(ports, team, rec, tree, force=True, drop=False)
    plain.assert_called_once_with(team.repo, "rwt-work")
    if state in ("unjoined", "dirty", "retry"):
        drop.assert_called_once_with(team.repo, tree, drop=True)
        assert history.resolve(team.repo, BACKUP) == tip
        assert not ports.files.is_dir(tree)
        assert BACKUP in capsys.readouterr().out and BACKUP in rec["drop_reason"]
        if patch:
            assert str(patch) in rec["drop_reason"]
    else:
        drop.assert_not_called()
        assert BACKUP not in history.refs(team.repo) and "drop_reason" not in rec


def test_different_backup_blocks_drop(request_tree):
    team, ports, tree = request_tree
    history = ports.git_history
    base = history.resolve(tree)
    history.update_ref(tree, BACKUP, base)
    tip = _commit(history, tree, b"new")
    with pytest.raises(GitError):
        remove._back_up(ports, tree, team.wo("work"), tip, None)
    assert history.resolve(tree, BACKUP) == base and ports.files.is_dir(tree)


def test_moved_request_is_kept(request_tree):
    team, ports, tree = request_tree
    history = ports.git_history
    tip = history.resolve(tree)
    _commit(history, tree, b"concurrent edit")
    with pytest.raises(SystemExit) as error:
        remove._back_up(ports, tree, team.wo("work"), tip, None)
    assert error.value.code == 1 and BACKUP not in history.refs(tree)


@pytest.mark.parametrize("change", ["ancestor", "same-patch", "no-zone"])
def test_contained_folder_uses_plain_remove_only(request_tree, monkeypatch, change):
    team, ports, tree = request_tree
    history = ports.git_history
    if change == "no-zone":
        history.delete_branch(team.repo, "zone/app")
    if change == "same-patch":
        _commit(history, tree, b"work")
        history.checkout(team.repo, "zone/app")
        history.commit(team.repo, "other", allow_empty=True)
        _commit(history, team.repo, b"work")
        _commit(history, team.repo, b"later")
    monkeypatch.setattr(remove, "own_work_tree", lambda *a: True)
    monkeypatch.setattr(remove, "_save_and_discard", lambda *a: None)
    ports.history.remove_folder = Mock()
    rec = team.wo("work")
    remove._remove_folder(ports, team, rec, tree, force=True, drop=False)
    ports.history.remove_folder.assert_called_once_with(team.repo, "rwt-work")
    assert BACKUP not in history.refs(team.repo) and "drop_reason" not in rec
