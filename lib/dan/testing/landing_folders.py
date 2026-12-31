"""Folder tests share one in-memory file store, command table and timeline per case."""
import os
import subprocess
import sys
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.launchd import FakeLaunchctl
from dan.fakes.proc import FakeProc
from dan.fakes.wuji import FakeWuji
from dan.integration.loose_owned import loose_owned_tests
from dan.landing.feature_store import FeatureStore
from dan.landing.local_feature_results import LocalFeatureResults
from dan.landing.local_features import LocalFeatures
from dan.landing.moves.locks import file_lock
from dan.model.process import Result
from dan.program.zone_rules import ZoneRules
from dan.testing.landing_open_orders import MemoryOpenOrders


def refuse(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def install_make(ports):
    ports.bin_dir = Path("/repo/bin")
    ports.child_env = dict

    def make(call):
        zone_mk = getattr(ports, "here", Path("/repo/bin")).parent / "zone" / "zone.mk"
        if {"clean", "zone-clean"} & set(call.argv) and ports.files.exists(zone_mk):
            for line in ports.files.read_text(zone_mk).splitlines():
                name, sep, words = line.partition("?=")
                if sep and name.strip() == "CLEAN_DIRS":
                    for name in words.split():
                        path = Path(call.cwd) / name
                        if ports.files.is_dir(path):
                            ports.files.remove_tree(path)
        return 0, Result(0)
    ports.proc.programs["make"] = make


def literal_git_program(history):
    """The git program behind literal_git, answered from the in-memory history. It refuses a call without
    GIT_LITERAL_PATHSPECS=1."""
    def git(call):
        assert call.env.get("GIT_LITERAL_PATHSPECS") == "1", call.argv
        _, _, tree, verb, *words = call.argv
        paths = tuple(words[words.index("--") + 1:])
        output = b""
        if verb == "diff":
            output = history.patch(tree, "HEAD", paths=paths, binary=True)
        elif verb == "ls-files":
            output = "".join(f"{path}\0" for path in history.files(tree, untracked=True, paths=paths)).encode()
        elif verb == "restore":
            history.restore(tree, paths)
        elif verb == "clean":
            history.clean(tree, paths)
        else:
            raise AssertionError(call.argv)
        return 0, Result(0, output)
    return git


def folder_case(*roots, pid=101, home=Path("/home/test"), **services):
    clock = FakeClock(100)
    files = FakeFiles(*roots, clock=clock)
    proc = FakeProc(clock, files=files)
    proc.programs["lsof"] = lambda call: (0, Result(0, b""))
    ports = SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, clock=clock, files=files, proc=proc,
                            git_history=FakeGit(clock, files=files), history=SimpleNamespace(wuji=FakeWuji(clock)), env={}, die=refuse,
                            GATE=3, CONFLICT=2, pid=pid, home=home,
                            zone_ports=lambda: SimpleNamespace(files=files, rules=ZoneRules(files)), **services)
    vars(ports).setdefault("jin_operation", lambda identity: nullcontext())
    vars(ports).setdefault("loose_owned_tests", partial(loose_owned_tests, ports=ports))
    vars(ports).setdefault("file_lock", partial(file_lock, ports))
    vars(ports).setdefault("features", LocalFeatures(FeatureStore(files, Path("/features.json"), ports.file_lock)))
    vars(ports).setdefault("feature_results", LocalFeatureResults(
        FeatureStore(files, Path("/feature-results.json"), ports.file_lock)))
    vars(ports).setdefault("open_orders", MemoryOpenOrders(ports))
    install_make(ports)
    return ports


def memory():
    clock = FakeClock()
    files = FakeFiles("/repo", "/repo/bin", "/repo/zone", "/tree", "/gitdir", clock=clock)
    proc = FakeProc(clock, files=files)
    launchd = FakeLaunchctl(clock)
    launchd.files = files
    ports = SimpleNamespace(
        files=files,
        clock=clock,
        proc=proc,
        launchd=launchd,
        git_index=SimpleNamespace(files=lambda tree, *, untracked=False, paths=(), literal=False: []),
        uid=501,
        here=Path("/repo/bin"),
        python="/bin/python",
        environment=dict,
        emit=print,
        stderr=lambda: sys.stderr,
        zone_ports=lambda: SimpleNamespace(files=files, rules=ZoneRules(files)),
    )
    ports.open_orders = MemoryOpenOrders(ports)
    return ports


def scope_team(selector=None):
    values = {"rit_selector": selector}
    return SimpleNamespace(
        zones={"owner": ["src", "tests/unit/land-*.py"], "caller": ["caller"], "other": ["other"]},
        m={
            "lanes": [
                {"name": "owner", "path": "src"},
                {"name": "caller", "path": "caller"},
                {"name": "other", "path": "other"},
            ]
        },
        cfg={},
        c=lambda key, default=None: values.get(key, default),
    )


def publish_heads_case(tmp_path: Path, monkeypatch, bin_dir: Path) -> SimpleNamespace:
    from dan.paths.env_prefix import env_prefix
    from dan.program.landing import open_landing

    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                       "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
                       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}.items():
        monkeypatch.setenv(key, value)

    def git(cwd, *args):
        return subprocess.run(["git", *map(str, args)], cwd=cwd, check=True,
                              capture_output=True, text=True).stdout.strip()

    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "commit", "--allow-empty", "-m", "base")
    old = git(repo, "rev-parse", "HEAD")
    for name in ("origin", "github"):
        remote = tmp_path / f"{name}.git"
        git(tmp_path, "init", "--bare", remote)
        git(repo, "remote", "add", name, remote)
        git(repo, "push", name, "HEAD:refs/heads/main")
    git(repo, "commit", "--allow-empty", "-m", "landed")
    commit = git(repo, "rev-parse", "HEAD")
    git(repo, "branch", "integration", commit)
    team = SimpleNamespace(repo=repo, heads_remote="github", local_only=False,
                           m={"base": "main", "land": {"jin": 0}}, integration="integration")
    return SimpleNamespace(ports=open_landing(bin_dir), team=team, git=git, repo=repo,
                           remote=tmp_path / "github.git", old=old, commit=commit)


def zone_push_case(tmp_path: Path, monkeypatch, bin_dir: Path, *, feature: bool = False) -> SimpleNamespace:
    """With feature, Wuji also knows orc and setup is marked done, so a cut installs no guard on the push path."""
    from dan.landing.checks.command import tool_check
    from dan.paths.env_prefix import env_prefix
    from dan.program.landing import open_landing

    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {"GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                       "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
                       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}.items():
        monkeypatch.setenv(key, value)

    def git(cwd, *args):
        return subprocess.run(["git", *map(str, args)], cwd=cwd, check=True,
                              capture_output=True, text=True).stdout.strip()

    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "develop-1.x")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    for zone in ("app", "web"):
        (repo / zone).mkdir()
        (repo / zone / "base").write_text("base\n")
    git(repo, "add", "app/base", "web/base")
    git(repo, "commit", "-m", "base")
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--bare", remote)
    git(repo, "remote", "add", "backup", "ssh://checkpoints.invalid/backup.git")
    git(repo, "config", f"url.{remote}.insteadOf", "ssh://checkpoints.invalid/backup.git")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "develop-1.x"\n'
                        'heads_remote = "backup"\n[land]\nenabled = true\nv55 = true\n'
                        'jin = 0\n[[lanes]]\nname = "app"\npath = "app"\n'
                        '[[lanes]]\nname = "web"\npath = "web"\n')
    ports = open_landing(bin_dir)
    ports.home = tmp_path / "home"
    team = ports.team(manifest)
    team.m["land"]["check_command"] = ["sh", "-c", "printf '%s' '{\"exit\":0,\"findings\":[]}'"]
    zones = {**team.zones, "orc": ["."]} if feature else team.zones
    ports.history.wuji.initialize(repo, "develop-1.x", "integration", zones)
    if feature:
        ports.files.write_atomic(team.dir / "ccwuji-setup.json", "{}\n")
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    tree = tmp_path / "wo/app/APP"
    ports.history.wuji.request_folder(repo, "app", "rwt-APP", tree, ("app",))
    (tree / "app/file").write_text("work\n")
    ports.history.wuji.save(tree, ("app/file",), "request work")
    team.save_wo({"wo": "APP", "zone": "app", "workspace": "rwt-APP", "bookmark": "zone/app",
                  "tree": str(tree), "paths": ["app"]})
    assert tool_check(ports, team, tree, "APP", []) == 0
    return SimpleNamespace(ports=ports, team=team, git=git, repo=repo, tree=tree, remote=remote)


def joined(c, capsys) -> tuple[str, Path]:
    from dan.landing.folders.join import cmd_join

    request_tip = c.git(c.tree, "rev-parse", "HEAD")
    assert exit_code(cmd_join, c.ports, c.team, SimpleNamespace(wo="APP")) == 0
    assert "joined APP: zone/app" in capsys.readouterr().out
    tip = c.git(c.repo, "rev-parse", "zone/app")
    assert tip == request_tip
    assert c.tree.exists() and c.team.wo_file("APP").exists()
    assert c.team.wo("APP")["joined_tip"] == tip
    assert "joined" in c.team.wo("APP")
    retired = c.team.wo_file("APP").with_suffix(".retired.json")
    assert not retired.exists()
    return tip, retired


def exit_code(call, *args):
    try:
        result = call(*args)
    except SystemExit as exc:
        return exc.code
    return result or 0


def fault_lines(c) -> list:
    from dan.failures.parse_fault_line import parse_fault_line
    from dan.paths.fault_log import fault_log_path

    path = fault_log_path(c.ports.home)
    return [parse_fault_line(line) for line in path.read_text().splitlines()] if path.exists() else []


def remote_refs(c) -> dict:
    rows = c.git(c.remote, "for-each-ref", "--format=%(refname) %(objectname)").splitlines()
    return dict(row.split() for row in rows)
