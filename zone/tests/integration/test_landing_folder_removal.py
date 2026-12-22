# codechi:test zit
"""A request can leave its folder only after the relevant work has been preserved."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import changes, remove
from dan.model.errors import GitError, JjError, WujiRefused
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow
from dan.testing.landing_folders import folder_case
from dan.testing.wujiflow import history_store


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


@pytest.mark.parametrize("scenario", ["remade", "unregistered", "symlink", "outside-cache", "registered-lock", "drop"])
def test_remove_request_tree_names_leftovers(tmp_path, monkeypatch, capsys, scenario):
    repo, ports, team, wuji, tree, base, git = _real_request(tmp_path, monkeypatch)
    rec = {"wo": "R", "zone": "app", "workspace": "rwt-R", "tree": str(tree), "paths": ["app"]}
    tokens = []
    if scenario == "remade":
        real_remove = ports.history.remove_folder

        def remove_and_remake(*args):
            real_remove(*args)
            tree.mkdir(parents=True)
            (tree / "stray.txt").write_text("left")

        monkeypatch.setattr(ports.history, "remove_folder", remove_and_remake)
        tokens = ["left: stray.txt", "no branch", "not a registered git worktree",
                  "removal: ccwuji folder remove answered ok, and the folder was still there after it"]
    elif scenario in ("unregistered", "symlink", "outside-cache"):
        tree = tmp_path / "outside"
        rec.update(tree=str(tree), workspace="rwt-missing")
        if scenario == "symlink":
            target = tmp_path / "target"
            target.mkdir()
            tree.symlink_to(target, target_is_directory=True)
            tokens = [f"a symlink to {target}"]
        else:
            tree.mkdir()
            if scenario == "outside-cache":
                (tree / "__pycache__").mkdir()
                tokens = ["left: __pycache__", f"outside {team.root / 'wo'}"]
            else:
                (tree / "stray.txt").write_text("left")
                (tree / "app").mkdir()
                tokens = ["left: app, stray.txt"]
        tokens += ["no branch", "not a registered git worktree",
                   "removal: no git worktree on req/app/rwt-missing, so nothing was removed"]
    else:
        if scenario == "registered-lock":
            lock = Path(git(tree, "rev-parse", "--absolute-git-dir")) / "index.lock"
            lock.touch()
            monkeypatch.setattr(ports.history, "remove_folder", lambda *args: None)
            tokens = [f"{lock}", "removal: ccwuji folder remove answered ok, and the folder was still there after it"]
        else:
            monkeypatch.setattr(wuji, "remove", lambda *args, **kwargs: None)
            tokens = ["removal: ccwuji folder remove --drop answered ok"]
        tokens += ["left: .git, app", "branch refs/heads/req/app/rwt-R", "registered as a git worktree"]
    with pytest.raises(SystemExit) as stopped:
        remove.remove_request_tree(ports, team, rec, drop=scenario == "drop")
    output = capsys.readouterr().err
    assert stopped.value.code == 5
    assert str(tree) in output and "still there; nothing recorded" in output
    assert not [token for token in tokens if token not in output]
    if scenario != "registered-lock":
        assert "index.lock" not in output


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


@pytest.mark.parametrize("state", ["plain", "unjoined", "full-refs", "dirty", "retry", "blocked", "other-zone",
                                   "no-force", "no-zone"])
def test_only_forced_unjoined_refusal_retries_with_backup(request_tree, monkeypatch, capsys, state):
    team, ports, tree = request_tree
    rec = team.wo("work")
    history = ports.git_history
    tip = _commit(history, tree, b"unique")
    if state == "no-zone":
        history.delete_branch(team.repo, "zone/app")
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
        reason = {"blocked": "permission denied", "other-zone": UNJOINED.replace("app", "lib"),
                  "full-refs": "branch refs/heads/req/app/rwt-work is not contained in refs/heads/zone/app"}.get(
            state, UNJOINED)
        plain.side_effect = WujiRefused({"verb": "folder", "outcome": "refused", "lines": [reason]})
    if state == "no-force":
        with pytest.raises((SystemExit, JjError)) as stopped:
            remove._remove_folder(ports, team, rec, tree, force=False, drop=False)
        assert isinstance(stopped.value, SystemExit)
        assert stopped.value.code == 1
        output = capsys.readouterr()
        assert "--drop --reason" in output.out + output.err
        assert ports.files.is_dir(tree)
    elif state in ("blocked", "other-zone", "no-zone"):
        with pytest.raises(JjError):
            remove._remove_folder(ports, team, rec, tree, force=True, drop=False)
        assert ports.files.is_dir(tree)
    else:
        remove._remove_folder(ports, team, rec, tree, force=True, drop=False)
    plain.assert_called_once_with(team.repo, "rwt-work")
    if state in ("unjoined", "full-refs", "dirty", "retry"):
        drop.assert_called_once_with(team.repo, tree, drop=True)
        assert history.resolve(team.repo, BACKUP) == tip
        assert not ports.files.is_dir(tree)
        assert BACKUP in capsys.readouterr().out
        expected_reason = f"folder-remove: work never joined, tip kept at {BACKUP}"
        if patch:
            expected_reason += f", unsaved work at {patch}"
        assert rec["drop_reason"] == expected_reason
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


def _real_request(tmp_path, monkeypatch, *, lock=False, extra=False):
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/own.txt").write_text("before\n")
    (repo / "app/zone.txt").write_text("before\n")
    if lock:
        (repo / "app/Cargo.lock").write_text("original lock\n")
    git(repo, "add", "app")
    if extra:
        (repo / "other").mkdir()
        (repo / "other/x.txt").write_text("outside\n")
        git(repo, "add", "other")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    remote = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\njin = 2\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    team = ports.team(manifest)
    wuji = ports.history.wuji
    wuji.initialize(repo, "main", "integration", {"app": ["app"]})
    wuji.zone_folder(repo, "app", tmp_path / "zone-app")
    request = tmp_path / "wo/app/rwt-R"
    wuji.request_folder(repo, "app", "rwt-R", request, ("app",))
    return repo, ports, team, wuji, request, base, git


@pytest.mark.parametrize("scenario", ["replayed-off-zone", "unjoined-superseded", "unsaved-off-zone",
                                     "superseded-drop", "superseded-dirty-drop", "superseded-refusal",
                                     "picked-plain"])
def test_folder_remove_off_zone_request(tmp_path, monkeypatch, capsys, scenario):
    repo, ports, team, wuji, request, base, git = _real_request(tmp_path, monkeypatch)
    (request / "app/own.txt").write_text("request change\n")
    wuji.save(request, ("app/own.txt",), "request change")
    tip = git(request, "rev-parse", "HEAD")
    rec = {"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(request), "zone_boundary": base, "paths": ["app"]}
    if scenario == "replayed-off-zone":
        wuji.join(request)
        rec["joined"] = "2026-01-01T00:00:00Z"
        joined = git(repo, "rev-parse", "zone/app")
        assert subprocess.run(["git", "merge-base", "--is-ancestor", tip, joined], cwd=repo).returncode == 0
    team.save_wo(rec)
    (repo / "app/zone.txt").write_text("new base\n")
    git(repo, "add", "app/zone.txt")
    git(repo, "commit", "-m", "new base")
    if scenario == "replayed-off-zone":
        git(repo, "cherry-pick", joined)
    else:
        text = "superseding change\n" if scenario.startswith("superseded-") else "request change\n"
        (repo / "app/own.txt").write_text(text)
        git(repo, "add", "app/own.txt")
        git(repo, "commit", "-m", "superseding change")
    git(repo, "update-ref", "refs/heads/zone/app", "HEAD")
    assert subprocess.run(["git", "merge-base", "--is-ancestor", tip, "zone/app"], cwd=repo).returncode == 1
    marker = "+" if scenario.startswith("superseded-") else "-"
    assert git(repo, "cherry", "zone/app", "req/app/rwt-R") == f"{marker} {tip}"
    if scenario in ("unsaved-off-zone", "superseded-dirty-drop"):
        (request / "app/own.txt").write_text("unsaved edit\n")
        (request / "app/new.txt").write_text("untracked\n")

    dropping = scenario in ("superseded-drop", "superseded-dirty-drop")
    force = scenario not in ("superseded-drop", "superseded-refusal", "picked-plain")
    try:
        remove.cmd_folder_remove(ports, team, SimpleNamespace(
            wo="R", force=force, drop=dropping, reason="superseded" if dropping else None))
        result = 0
    except SystemExit as error:
        result = error.code
    assert result == (1 if scenario in ("unsaved-off-zone", "superseded-refusal") else 0)
    retired = team.wo_file("R").with_suffix(".retired.json")
    dropped = git(repo, "for-each-ref", "--format=%(objectname)", "refs/wuji/dropped/").splitlines()
    assert not git(repo, "for-each-ref", "refs/backup/folder-remove/")
    if scenario == "unsaved-off-zone":
        assert request.is_dir()
        assert (request / "app/own.txt").read_text() == "unsaved edit\n"
        assert (request / "app/new.txt").is_file()
        assert not list((team.dir / "discarded").rglob("*"))
        assert team.wo("R") == rec and not retired.exists()
        assert not dropped
    elif scenario == "superseded-refusal":
        assert request.is_dir()
        assert team.wo("R") == rec and not retired.exists()
        assert not dropped
        output = capsys.readouterr()
        assert "--drop --reason" in output.out + output.err
    elif dropping:
        assert not request.exists()
        assert tip in dropped
        assert json.loads(retired.read_text())["drop_reason"] == "superseded"
        if scenario == "superseded-dirty-drop":
            assert any("unsaved edit" in path.read_text() for path in (team.dir / "discarded").rglob("*.diff"))
    else:
        assert not request.exists()
        refs = git(repo, "for-each-ref", "--format=%(refname) %(objectname)", "refs/wuji/dropped/").splitlines()
        assert len(refs) == 1
        assert re.fullmatch(r"refs/wuji/dropped/app/rwt-R/[^/]+/branch " + tip, refs[0])
        assert "drop_reason" not in json.loads(retired.read_text())


@pytest.mark.parametrize("paths,setup", [
    (["app", "app/planned.txt"], "not-in-head"),
    (["app", "other/x.txt"], "outside-cone"),
    (["app/planned.txt"], "untracked-only"),
    (["app", "app/staged.txt"], "staged-only"),
], ids=["not-in-head", "outside-cone", "untracked-only", "staged-only"])
def test_forced_drop_restores_only_held_paths(tmp_path, monkeypatch, paths, setup):
    repo, ports, team, wuji, request, base, git = _real_request(tmp_path, monkeypatch, extra=setup == "outside-cone")
    if setup == "outside-cone":
        assert git(request, "ls-files", "-t", "--", "other/x.txt") == "S other/x.txt"
    (request / "app/own.txt").write_text("request change\n")
    wuji.save(request, ("app/own.txt",), "request change")
    team.save_wo({"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
                  "tree": str(request), "zone_boundary": base, "paths": paths})
    if setup == "untracked-only":
        (request / "app/planned.txt").write_text("planned\n")
    else:
        (request / "app/own.txt").write_text("unsaved edit\n")
    if setup == "staged-only":
        (request / "app/staged.txt").write_text("staged\n")
        git(request, "add", "app/staged.txt")
    try:
        remove.cmd_folder_remove(ports, team, SimpleNamespace(wo="R", force=True, drop=True, reason="abandoned"))
        outcome = None
    except (SystemExit, GitError) as error:
        outcome = error
    assert outcome is None
    assert not request.exists()
    retired = team.wo_file("R").with_suffix(".retired.json")
    assert json.loads(retired.read_text())["drop_reason"] == "abandoned"
    diffs = list((team.dir / "discarded").rglob("*.diff"))
    assert len(diffs) == 1
    assert ("planned" if setup == "untracked-only" else "unsaved edit") in diffs[0].read_text()
    if setup == "staged-only":
        assert "+staged\n" in diffs[0].read_text()


@pytest.mark.parametrize("scenario", ["lock-only", "lock-and-other", "never-joined-lock-only"])
def test_folder_remove_lock_only(tmp_path, monkeypatch, scenario):
    repo, ports, team, wuji, request, base, git = _real_request(tmp_path, monkeypatch, lock=True)
    (request / "app/own.txt").write_text("joined change\n")
    wuji.save(request, ("app/own.txt",), "joined change")
    rec = {"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(request), "zone_boundary": base, "paths": ["app"]}
    if scenario != "never-joined-lock-only":
        wuji.join(request)
        rec["joined"] = "2026-01-01T00:00:00Z"
    assert subprocess.run(["git", "merge-base", "--is-ancestor", "HEAD", "zone/app"],
                          cwd=request).returncode == (1 if scenario == "never-joined-lock-only" else 0)
    team.save_wo(rec)
    live = team.wo_file("R")
    before = live.read_bytes()
    retired = live.with_suffix(".retired.json")
    (request / "app/Cargo.lock").write_text("edited lock\n")
    if scenario == "lock-and-other":
        (request / "app/own.txt").write_text("other edit\n")
    try:
        remove.cmd_folder_remove(ports, team, SimpleNamespace(wo="R", force=False, drop=False, reason=None))
        result = 0
    except SystemExit as error:
        result = error.code
    assert result == (0 if scenario == "lock-only" else 5)
    if scenario == "lock-only":
        assert not request.exists()
        assert not live.exists()
        assert json.loads(retired.read_text())["removed_by"] == "folder-remove"
        diffs = list((team.dir / "discarded").rglob("*.diff"))
        assert len(diffs) == 1
        assert "edited lock" in diffs[0].read_text()
    else:
        assert request.is_dir()
        assert (request / "app/Cargo.lock").read_text() == "edited lock\n"
        if scenario == "lock-and-other":
            assert (request / "app/own.txt").read_text() == "other edit\n"
        assert live.read_bytes() == before
        assert not retired.exists()
        assert not list((team.dir / "discarded").rglob("*"))
