# codechi:test zit
import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from dan.landing.folders import setup
from dan.landing.folders import zones as zone_folders
from dan.model.history import LOCK_NAME
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("git_rc", [0, 5], ids=["unset-ok", "unset-absent"])
@pytest.mark.parametrize("already_setup,root_files,disk_files,zones,kwargs,lanes,unsets,jin_land", [
    (False, ["jin.toml", "scripts"], [], {"app": ["app", "scripts/x"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "scripts/x"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "scripts"], "build_dirs": ["app/target", "target"], "runs_ccjin": True}, [], True, {"jin": 2}),
    (False, [], [], {"app": ["app"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app"], "lib": ["lib"], "orc": ["."]},
      "root_files": [], "build_dirs": ["app/target", "target"], "runs_ccjin": False}, [], True, {}),
    (False, ["jin.toml", "root-*.lock", "extras/*.txt", "root-a.lock", "missing.literal", "root-*.lock"],
     ["root-b.lock", "root-a.lock", "extras/one.txt"],
     {"app": ["app", "extras/*.txt", "root-a.lock"], "lib": ["lib", "root-b.lock"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "root-a.lock", "root-b.lock", "extras/one.txt", "missing.literal"],
      "build_dirs": ["app/target", "target"], "runs_ccjin": True}, [], True, {"jin": 2}),
    (False, ["before.ini", "extras/item-?.txt", "extras/item-[ab].txt", "unmatched-*.txt", "after.ini"],
     ["extras/item-b.txt", "extras/item-a.txt", "extras/item-xx.txt"],
     {"app": ["app", "extras/item-?.txt", "extras/item-xx.txt"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "extras/item-xx.txt"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["before.ini", "extras/item-a.txt", "extras/item-b.txt", "after.ini"],
      "build_dirs": ["app/target", "target"], "runs_ccjin": False}, [], True, {}),
    (False, ["only/*.txt"], ["only/a.txt"], {"app": ["only/*.txt"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": [], "lib": ["lib"], "orc": ["."]}, "root_files": ["only/a.txt"],
      "build_dirs": ["app/target", "target"], "runs_ccjin": False}, [], True, {}),
    (False, ["jin.toml", "scripts"], ["app/jin.toml"],
     {"app": ["app", "scripts", "scripts/x"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "scripts/x"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "scripts"], "build_dirs": ["app/target", "target"], "runs_ccjin": True},
     [{"name": "app", "path": "app"}, {"name": "lib", "path": "."}], True, {"jin": 2}),
    (False, ["jin.toml", "scripts"], [],
     {"app": ["app", "scripts", "scripts/x"], "lib": ["lib"]},
     {"base": "trunk", "integration": "integration-team",
      "zones": {"app": ["app", "scripts/x"], "lib": ["lib"], "orc": ["."]},
      "root_files": ["jin.toml", "scripts"], "build_dirs": ["app/target", "target"], "runs_ccjin": True},
     [{"name": "app", "path": "app"}, {"name": "lib", "path": "."}], True, {"jin": 2}),
    ("ccwuji", [], [], {"app": ["app"]}, {}, [], False, {}),
    ("ccwuji-worktree", [], [], {"app": ["app"]}, {}, [], False, {}),
], ids=["ccwuji-first-setup-with-ccjin", "ccwuji-first-setup-without-ccjin",
        "ccwuji-globs-deduplicate", "ccwuji-glob-forms-unmatched", "ccwuji-glob-empties-zone",
        "ccwuji-lane-jin-and-exact-root-removal", "ccwuji-lane-jin-missing", "ccwuji-already-setup",
        "already-set-up-worktree"])
def test_ensure_ccwuji_repo(tmp_path, monkeypatch, already_setup, root_files, disk_files, zones, kwargs, lanes, unsets, jin_land,
                            git_rc):
    ports = folder_case(tmp_path)
    repo = tmp_path / "repo"
    if already_setup == "ccwuji-worktree":      # the repo is itself a worktree: its .git is a file
        ports.files.ensure_folder(repo)
        ports.files.write(repo / ".git", "gitdir: /elsewhere/.git/worktrees/repo\n")
    else:
        ports.files.ensure_folder((repo / ".git"))
    for name in disk_files:
        path = repo / name
        ports.files.ensure_folder(path.parent)
        ports.files.write(path, b"")
    land = tmp_path / "land"
    ports.files.ensure_folder(land)
    if already_setup in ("ccwuji", "ccwuji-worktree"):
        ports.files.write(land / "ccwuji-setup.json", '{}')
    team = SimpleNamespace(repo=repo, dir=land, integration="integration-team", zones=zones,
                           m={"base": "trunk", "lanes": lanes, **({"land": jin_land} if jin_land else {})},
                           c=lambda key, default: root_files if key == "root_files" else default)
    ports.build_dirs = lambda tree: [repo / "app" / "target", repo / "target"] if tree == team.repo else []
    ports.v55_zones = lambda team: [*team.zones, "orc"]
    ports.lane_rec = lambda team, zone: next((lane for lane in lanes if lane["name"] == zone), {})
    ports.now = lambda: "now"
    ports.save_record = lambda path, data: ports.files.write_atomic(path, json.dumps(data))
    events = Mock()
    setup_repo = events.setup
    events.git.return_value = SimpleNamespace(returncode=git_rc)
    ports.git = events.git
    def file_list(repo_, rev):
        assert repo_ == repo and rev == "trunk"
        return [*disk_files, "app/main.py", "lib/main.py", "scripts/x"]   # the zones' literal owns are in the tree
    ports.history.file_list = file_list
    ports.history.setup_repo = setup_repo

    setup.ensure_ccwuji_repo(ports, team)
    setup.ensure_ccwuji_repo(ports, team)

    assert ports.files.info(land / "ccwuji-setup.json").is_file
    expected = [] if already_setup in ("ccwuji", "ccwuji-worktree") else [call.setup(repo, **kwargs)]
    if unsets:
        expected += [call.git(repo, "config", "--local", "--unset", "hook.codeteam-land.event", check=False),
                     call.git(repo, "config", "--local", "--unset", "hook.codeteam-land.command", check=False)]
    assert events.mock_calls == expected


@pytest.mark.parametrize("worktree", [False, True], ids=["repo", "repo-is-a-worktree"])
def test_folder_lock_path(tmp_path, monkeypatch, worktree):
    ports = folder_case(tmp_path)
    repo, common = tmp_path / "repo", tmp_path / "main" / ".git"
    ports.files.ensure_folder(repo)
    if worktree:
        ports.files.write(repo / ".git", f"gitdir: {common}/worktrees/repo\n")
    else:
        ports.files.ensure_folder((repo / ".git"))
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout=f"{common}\n"))
    ports.git = git
    lock = zone_folders.folder_lock_path(ports, SimpleNamespace(repo=repo))
    assert lock == (common if worktree else repo / ".git") / LOCK_NAME
    if worktree:
        git.assert_called_once_with(repo, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False)


@pytest.mark.parametrize("key", ["hook.codeteam-land.event", "hook.codeteam-land.command"], ids=["event", "command"])
def test_ensure_ccwuji_repo_unset_failure(tmp_path, monkeypatch, capsys, key):
    ports = folder_case(tmp_path)
    repo = tmp_path / "repo"
    ports.files.ensure_folder(repo)
    team = SimpleNamespace(repo=repo, dir=tmp_path, integration="integration", zones={}, m={})
    team.c = lambda key, default: default
    ports.history.setup_repo = Mock()
    ports.v55_zones = Mock(return_value=[])
    ports.build_dirs = Mock(return_value=[])
    ports.git = Mock(side_effect=lambda *args, **kw: SimpleNamespace(returncode=1 if args[-1] == key else 0))
    with pytest.raises(SystemExit):
        setup.ensure_ccwuji_repo(ports, team)
    assert key in capsys.readouterr().err
    assert not ports.files.exists(tmp_path / "ccwuji-setup.json")


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, setup, 'git', 'now', 'save_record')
    isolate(monkeypatch, zone_folders, 'git')
