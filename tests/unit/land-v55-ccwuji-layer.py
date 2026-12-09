"""Land's ccwuji contracts: repository setup (zone and lane jin.toml paths), unknown revisions, manifest
environment and ZIT lock evidence."""
import importlib
import os
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_layer", run=None)


@pytest.mark.parametrize("git_rc", [0, 5], ids=["unset-ok", "unset-absent"])
@pytest.mark.parametrize("already_setup,root_files,disk_files,zones,kwargs,lanes,unsets", [
    (False, ["jin.toml", "scripts"], [], {"app": ["app", "scripts/x"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "scripts/x"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "scripts"], "build_dirs": ["app/target", "target"], "runs_ccjin": True}, [], True),
    (False, [], [], {"app": ["app"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app"], "lib": ["lib"], "orc": ["."]},
      "root_files": [], "build_dirs": ["app/target", "target"], "runs_ccjin": False}, [], True),
    (True, [], [], {"app": ["app"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app"], "lib": ["lib"], "orc": ["."]},
      "root_files": [], "build_dirs": ["app/target", "target"], "runs_ccjin": False}, [], True),
    (False, ["jin.toml", "root-*.lock", "extras/*.txt", "root-a.lock", "missing.literal", "root-*.lock"],
     ["root-b.lock", "root-a.lock", "extras/one.txt"],
     {"app": ["app", "extras/*.txt", "root-a.lock"], "lib": ["lib", "root-b.lock"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "root-a.lock", "root-b.lock", "extras/one.txt", "missing.literal"],
      "build_dirs": ["app/target", "target"], "runs_ccjin": True}, [], True),
    (False, ["before.ini", "extras/item-?.txt", "extras/item-[ab].txt", "unmatched-*.txt", "after.ini"],
     ["extras/item-b.txt", "extras/item-a.txt", "extras/item-xx.txt"],
     {"app": ["app", "extras/item-?.txt", "extras/item-xx.txt"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "extras/item-xx.txt"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["before.ini", "extras/item-a.txt", "extras/item-b.txt", "after.ini"],
      "build_dirs": ["app/target", "target"], "runs_ccjin": False}, [], True),
    (False, ["only/*.txt"], ["only/a.txt"], {"app": ["only/*.txt"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": [], "lib": ["lib"], "orc": ["."]}, "root_files": ["only/a.txt"],
      "build_dirs": ["app/target", "target"], "runs_ccjin": False}, [], True),
    (False, ["jin.toml", "scripts"], ["app/jin.toml"],  # the lane jin.toml is kept only when present
     {"app": ["app", "scripts", "scripts/x"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "scripts/x", "app/jin.toml"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "scripts"], "build_dirs": ["app/target", "target"], "runs_ccjin": True},
     [{"name": "app", "path": "app"}, {"name": "lib", "path": "."}], True),
    (False, ["jin.toml", "scripts"], [],
     {"app": ["app", "scripts", "scripts/x"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "scripts/x"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "scripts"], "build_dirs": ["app/target", "target"], "runs_ccjin": True},
     [{"name": "app", "path": "app"}, {"name": "lib", "path": "."}], True),
    ("ccwuji", [], [], {"app": ["app"]}, {}, [], False),
    ("ccwuji-worktree", [], [], {"app": ["app"]}, {}, [], False),
], ids=["ccwuji-first-setup-with-ccjin", "ccwuji-first-setup-without-ccjin", "ccwuji-switched-jj-team",
        "ccwuji-globs-deduplicate", "ccwuji-glob-forms-unmatched", "ccwuji-glob-empties-zone",
        "ccwuji-lane-jin-and-exact-root-removal", "ccwuji-lane-jin-missing", "ccwuji-already-setup",
        "already-set-up-worktree"])
def test_ensure_jj_repo(tmp_path, monkeypatch, already_setup, root_files, disk_files, zones, kwargs, lanes, unsets,
                        git_rc):
    repo = tmp_path / "repo"
    if already_setup == "ccwuji-worktree":      # the repo is itself a worktree: its .git is a file
        repo.mkdir()
        (repo / ".git").write_text("gitdir: /elsewhere/.git/worktrees/repo\n")
    else:
        (repo / ".git").mkdir(parents=True)
    for name in disk_files:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    land = tmp_path / "land"
    land.mkdir()
    if already_setup in ("ccwuji", "ccwuji-worktree"):
        (land / "ccwuji-setup.json").write_text('{}')
    elif already_setup:
        (repo / ".jj").mkdir()
        (land / "jj-setup.json").write_text('{}')
    team = SimpleNamespace(repo=repo, dir=land, integration="integration-team", zones=zones,
                           m={"base": "trunk", "lanes": lanes},
                           c=lambda key, default: root_files if key == "root_files" else default)
    monkeypatch.setattr(cl.codeteam_tm, "build_dirs",
                        lambda tree: [repo / "app" / "target", repo / "target"] if tree == team.repo else [])
    events = Mock()
    setup_repo = events.setup
    events.git.return_value = SimpleNamespace(returncode=git_rc)
    monkeypatch.setattr(cl, "git", events.git, raising=False)
    def file_list(repo_, rev, *, config):
        assert repo_ == repo and rev == "trunk"
        return disk_files
    monkeypatch.setattr(cl.codeteam_jj, "file_list", file_list)
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "config.toml"))
    monkeypatch.setattr(cl.codeteam_jj, "STATE_FOLDER", {"ccwuji": ".git"})
    monkeypatch.setattr(cl.codeteam_jj, "setup_repo", setup_repo)
    monkeypatch.setattr(cl, "ccwuji_folders", events.folders)
    cfg = tmp_path / "config.toml"

    cl.ensure_jj_repo(team, cfg)
    cl.ensure_jj_repo(team, cfg)

    if already_setup is True:
        assert (land / "jj-setup.json").read_text() == '{}'
    assert (land / "ccwuji-setup.json").is_file()
    expected = [] if already_setup in ("ccwuji", "ccwuji-worktree") else [call.setup(repo, config=cfg, **kwargs)]
    if unsets:
        expected += [call.git(repo, "config", "--local", "--unset", "hook.codeteam-land.event", check=False),
                     call.git(repo, "config", "--local", "--unset", "hook.codeteam-land.command", check=False),
                     call.folders(team, cfg)]
    assert events.mock_calls == expected


@pytest.mark.parametrize("worktree", [False, True], ids=["repo", "repo-is-a-worktree"])
def test_folder_lock_path(tmp_path, monkeypatch, worktree):
    repo, common = tmp_path / "repo", tmp_path / "main" / ".git"
    repo.mkdir()
    if worktree:
        (repo / ".git").write_text(f"gitdir: {common}/worktrees/repo\n")
    else:
        (repo / ".git").mkdir()
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout=f"{common}\n"))
    monkeypatch.setattr(cl, "git", git, raising=False)
    lock = cl.folder_lock_path(SimpleNamespace(repo=repo))
    assert lock == (common if worktree else repo / ".git") / cl.codeteam_jj.LOCK_NAME
    if worktree:
        git.assert_called_once_with(repo, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False)


@pytest.mark.parametrize("key", ["hook.codeteam-land.event", "hook.codeteam-land.command"], ids=["event", "command"])
def test_ensure_jj_repo_unset_failure(tmp_path, monkeypatch, capsys, key):
    repo = tmp_path / "repo"
    repo.mkdir()
    team = SimpleNamespace(repo=repo, dir=tmp_path, integration="integration", zones={}, m={})
    monkeypatch.setattr(cl.codeteam_jj, "setup_repo", Mock())
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=False))
    monkeypatch.setattr(cl, "root_file_paths", Mock(return_value=[]))
    monkeypatch.setattr(cl, "v55_zones", Mock(return_value=[]))
    monkeypatch.setattr(cl.codeteam_tm, "build_dirs", Mock(return_value=[]))
    monkeypatch.setattr(cl, "ccwuji_folders", Mock())
    monkeypatch.setattr(cl, "git", Mock(side_effect=lambda *args, **kw: SimpleNamespace(
        returncode=1 if args[-1] == key else 0)), raising=False)
    with pytest.raises(SystemExit):
        cl.ensure_jj_repo(team, tmp_path / "config")
    assert key in capsys.readouterr().err
    assert not (tmp_path / "ccwuji-setup.json").exists()
    cl.ccwuji_folders.assert_not_called()


@pytest.mark.parametrize("prune_rc", [0, 1], ids=["prune-ok", "prune-fails"])
def test_ccwuji_folders(tmp_path, monkeypatch, prune_rc):
    team = SimpleNamespace(root=tmp_path, repo=tmp_path / "repo", integration="integration-branch")
    cfg = tmp_path / "config"
    app, lib, integration = tmp_path / "zwt" / "app", tmp_path / "zwt" / "lib", tmp_path / "integration"
    for folder in (app, lib, integration):
        (folder / ".jj").mkdir(parents=True)
    events = Mock()
    events.git.return_value = SimpleNamespace(returncode=prune_rc)
    monkeypatch.setattr(cl, "v55_zones", Mock(return_value=["app", "lib"]))
    monkeypatch.setattr(cl, "INTEGRATION_FOLDER", "integration")
    monkeypatch.setattr(cl, "folder_lock_path", Mock(return_value=tmp_path / "lock"))
    monkeypatch.setattr(cl.codeteam_jj, "_exclusive", Mock(return_value=nullcontext()))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", Mock(return_value=SimpleNamespace(stdout="")))
    monkeypatch.setattr(cl.codeteam_jj, "drop_jj_folder", events.drop)
    monkeypatch.setattr(cl.codeteam_jj, "add_zone_folder", events.add)
    monkeypatch.setattr(cl, "ensure_zone_folder", events.ensure)
    monkeypatch.setattr(cl.codeteam_tm, "build_dirs", Mock(return_value=[]))
    monkeypatch.setattr(cl.codeteam_tm, "exclude", events.exclude)
    monkeypatch.setattr(cl, "git", events.git, raising=False)

    cl.ccwuji_folders(team, cfg)

    assert events.mock_calls == [
        call.drop(team.repo, app, config=cfg), call.drop(team.repo, lib, config=cfg),
        call.drop(team.repo, integration, config=cfg), call.git(team.repo, "worktree", "prune", check=False),
        call.ensure(team, "app", cfg), call.ensure(team, "lib", cfg),
        call.add(team.repo, integration, "integration", "integration-branch", ["."], config=cfg), call.exclude([]),
    ]


@pytest.mark.parametrize("message, expected", [
    ("change abc names 0 squashes at refs/wuji/squash/, not one", True),
    ("change abc names 0 squashes at refs/mortar/squash/, not one", False),
], ids=["wuji", "old-mortar"])
def test_unknown_revision(message, expected):
    assert cl.unknown_revision(cl.codeteam_jj.JjError(message)) is expected


@pytest.mark.parametrize("previous, exits", [(None, False), ("other.toml", False), (None, True), ("other.toml", True)],
                         ids=["unset-return", "set-return", "unset-exit", "set-exit"])
def test_main_manifest_environment(tmp_path, monkeypatch, previous, exits):
    monkeypatch.chdir(tmp_path)
    if previous is None:
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    else:
        monkeypatch.setenv("CODETEAM_MANIFEST", previous)
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n[land]\nv55 = true\n')
    observed = []

    def write_config(*args, **kwargs):
        observed.append(os.environ.get("CODETEAM_MANIFEST"))
        if exits:
            raise SystemExit(7)

    monkeypatch.setattr(cl.codeteam_jj, "write_config", write_config)
    monkeypatch.setattr(cl, "drain_items", Mock(return_value=[]))
    try:
        cl.main(["team.toml", "drain-check"])
    except SystemExit as exc:
        assert exits and exc.code == 7

    assert (observed, os.environ.get("CODETEAM_MANIFEST")) == ([str(manifest)], previous)


@pytest.mark.parametrize("outcome", [None, "refused", "busy"], ids=["ccwuji", "ccwuji-refused", "ccwuji-busy"])
def test_land_under_zit_lock_evidence(tmp_path, monkeypatch, outcome):
    team = SimpleNamespace(repo=tmp_path / "repo", dir=tmp_path, integration="integration")
    cfg, folder = tmp_path / "config", tmp_path / "integration"
    events = Mock()
    events.land.return_value = SimpleNamespace(landed=True)
    if outcome:
        error = cl.codeteam_jj.JjError(f"evidence {outcome}")
        error.answer = {"verb": "evidence", "ok": False, "outcome": outcome, "exit": 3 if outcome == "refused" else 4}
        events.evidence.side_effect = error
    monkeypatch.setattr(cl.codeteam_jj, "codeteam_ccwuji", events.evidence, raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "land", events.land)
    monkeypatch.setattr(cl, "zone_squash_commit", Mock(return_value="SQUASH-COMMIT"))
    monkeypatch.setattr(cl, "zone_squash", Mock(return_value="CHANGE-ID"))
    monkeypatch.setattr(cl, "check_landing_approval", events.approval)
    monkeypatch.setattr(cl, "integration_folder", Mock(return_value=folder))
    monkeypatch.setattr(cl, "integration_onto_base", Mock())
    monkeypatch.setattr(cl, "landing_hold_lock", lambda *args: nullcontext())
    monkeypatch.setattr(cl, "json_or_none", Mock(return_value=None))
    monkeypatch.setattr(cl, "save_record", Mock())

    if outcome == "refused":
        with pytest.raises(SystemExit) as exc:
            cl.land_under_zit_lock(team, "change", "CHANGE-ID", "app", cfg)
        assert exc.value.code == 3
    elif outcome == "busy":
        with pytest.raises(cl.codeteam_jj.JjError):
            cl.land_under_zit_lock(team, "change", "CHANGE-ID", "app", cfg)
    else:
        cl.land_under_zit_lock(team, "change", "CHANGE-ID", "app", cfg)

    expected = [call.approval(team, "change", "CHANGE-ID", "app", "SQUASH-COMMIT", cfg),
                call.evidence(["evidence", "add", "approval", "SQUASH-COMMIT"], team.repo, config=cfg)]
    if outcome:
        events.land.assert_not_called()
    else:
        expected.append(call.land(team.repo, folder, "integration", "SQUASH-COMMIT",
                                  "land CHANGE-ID (zone/app)", config=cfg))
    assert events.mock_calls == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
