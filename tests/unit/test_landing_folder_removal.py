# codechi:test zit
"""A request can leave its folder only after the relevant work has been preserved."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import changes, remove
from dan.model.errors import GitError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from dan.testing.wujiflow import history_store
from dan.wujiflow.api import Workflow


@pytest.fixture
def case():
    ports = folder_case()
    ports.proc.programs["make"] = lambda _: (0, Result(0))
    team = RequestTeam(ports)
    team.m["land"] = {"enabled": True}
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


@pytest.mark.parametrize("state", ["not-workspace", "queued", "missing", "dirty", "no-reason", "drop-missing"])
def test_refusals_keep_live_record_and_never_remove(case, state, monkeypatch):
    team, ports, tree = case
    args = SimpleNamespace(wo="work", force=state == "drop-missing", drop=state in ("no-reason", "drop-missing"),
                           reason=None if state == "no-reason" else "abandoned")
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
def test_success_keeps_original_retirement_or_drop_reason(request_tree, state, monkeypatch):
    team, ports, tree = request_tree
    ports.proc.programs["git"] = lambda inv: (0, Result(0, str(tree).encode() if "--show-toplevel" in inv.argv else b""))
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


@pytest.mark.parametrize("change", ["ancestor", "revert", "empty", "squash", "cherry", "partial", "unique",
                                    "no-remote-ref", "unknown-remote-sha", "local-only"])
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
    remote = "/remote"
    history.init(remote)
    if change == "unknown-remote-sha":
        history.commit(remote, "remote only", allow_empty=True)
        history.update_ref(remote, "refs/heads/zone/2.x/app", "HEAD")
    elif change != "no-remote-ref":
        history.push_ref(str(team.repo), remote, "refs/heads/zone/2.x/app", zone)
    if change == "local-only":
        history.update_ref(str(team.repo), zone, tip)
    expected = tip if change in ("partial", "unique", "no-remote-ref", "unknown-remote-sha", "local-only") else None
    assert changes.uncontained_tip(history, str(team.repo), tip, "app", remote) == expected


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



@pytest.mark.parametrize("mode", ["plain", "force", "drop"])
@pytest.mark.parametrize("remote_state", ["unique", "contained", "unset", "refused", "joined-unset", "no-unique-unset"])
def test_folder_remove_remote_checkpoint(request_tree, monkeypatch, capsys, mode, remote_state):
    team, ports, tree = request_tree
    history = ports.git_history
    remote = "/remote"
    history.init(remote)
    tip = history.resolve(str(tree)) if remote_state == "no-unique-unset" else _commit(history, tree, b"unique")
    if remote_state == "joined-unset":
        history.update_ref(str(team.repo), "refs/heads/zone/app", tip)
        team.save_wo(dict(team.wo("work"), joined="now"))
    source = tip if remote_state == "contained" else "refs/heads/zone/app"
    history.push_ref(str(team.repo), remote, "refs/heads/zone/2.x/app", source)
    if remote_state not in ("unset", "joined-unset", "no-unique-unset"):
        team.m["land"]["zone_remote"] = remote
    push = Mock(side_effect=GitError("push refused")) if remote_state == "refused" else Mock(wraps=history.push_ref)
    monkeypatch.setattr(history, "push_ref", push)
    readbacks = []
    remote_refs = history.remote_refs

    def observe_remote(*args, **kwargs):
        refs = remote_refs(*args, **kwargs)
        if any(ref.startswith("refs/heads/checkpoint/2.x/app/") and sha == tip for ref, sha in refs.items()):
            readbacks.append(ports.files.is_dir(tree))
        return refs

    monkeypatch.setattr(history, "remote_refs", observe_remote)
    ports.history = Workflow(history, history, ports.history.wuji, ports.files, ports.clock, ports.proc,
                             lambda: "", lambda: (1, "test"), team.root, {})
    ports.here = team.root / "tool/bin"
    ports.zone_tool = lambda: SimpleNamespace(review_findings=lambda _: [])
    ports.files.write_text(tree / "Makefile", "clean:\n")
    ports.proc.programs["git"] = lambda inv: (0, Result(0, str(tree).encode() if "--show-toplevel" in inv.argv else b""))
    args = SimpleNamespace(wo="work", force=mode == "force", drop=mode == "drop",
                           reason="abandoned" if mode == "drop" else None)
    failed = remote_state in ("unset", "refused", "joined-unset")
    if failed:
        with pytest.raises(SystemExit) as error:
            remove.cmd_folder_remove(ports, team, args)
        assert error.value.code == 1
    else:
        remove.cmd_folder_remove(ports, team, args)
    output = capsys.readouterr()
    assert ports.files.is_dir(tree) == failed
    assert ports.files.exists(team.wo_file("work")) == failed
    if remote_state == "unique":
        assert readbacks and all(readbacks)
    assert not history.refs(str(team.repo), ("refs/backup/",))
    checkpoints = history.remote_refs(str(team.repo), remote, ("refs/heads/checkpoint/2.x/app/*",))
    if remote_state == "unique":
        assert len(checkpoints) == 1
        ref, sha = next(iter(checkpoints.items()))
        assert sha == tip and ref.endswith("-" + tip[:12])
        assert ref in output.out and sha in output.out
    else:
        assert not checkpoints
    if remote_state == "refused":
        assert "push refused" in output.out + output.err
    if remote_state in ("unset", "joined-unset"):
        assert any("zone_remote" in line for line in (output.out + output.err).splitlines())
    if remote_state == "joined-unset":
        assert team.wo("work")["joined"] == "now"
    if remote_state in ("contained", "unset", "joined-unset", "no-unique-unset"):
        push.assert_not_called()
