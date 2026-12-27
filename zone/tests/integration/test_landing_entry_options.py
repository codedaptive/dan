# codechi:test zit
"""The packaged parser and manifest reader own argument and default handling."""
from types import SimpleNamespace
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock
import pytest
from dan.landing.main.cli import main, parser
from dan.landing.shared.records import team_type
from dan.landing.positions.guard import record_positions, positions_hold
from dan.paths.env_name import env_name
from dan.paths.queue import queue_path
from dan.testing.landing_folders import memory


@pytest.mark.parametrize("argv, cmd, attr, expected", [
    (["m", "land", "a", "--with", "b", "c"], "land", "with_", ["b", "c"]),
    (["m", "land", "a", "--with", "b", "--with", "c"], "land", "with_", ["b", "c"]),
    (["m", "fix-folder", "X"], "fix-folder", "change", "X"),
    (["m", "file-fix-forwards", "a", "b"], "file-fix-forwards", "changes", ["a", "b"]),
    (["m", "fold", "app", "--fix", "fix-123456789abc"], "fold", "fix", "fix-123456789abc"),
    (["m", "send-back", "X", "C", "--finding", "a.py:3", "2", "boom", "--finding", "b.py:4-6", "1", "x y"],
     "send-back", "finding", [["a.py:3", "2", "boom"], ["b.py:4-6", "1", "x y"]]),
    (["m", "layers", "--change", "X"], "layers", "change", "X"),
    (["m", "finding", "X", "--zone", "z", "--kind", "convention"], "finding", "kind", "convention"),
    (["m", "squash", "z", "--fixes", "a", "--fixes", "b", "-m", "m"], "squash", "fixes", ["a", "b"]),
    (["m", "recheck-run"], "recheck-run", "once", False),
    (["m", "recheck-run", "--once"], "recheck-run", "once", True),
    (["<manifest>", "wo-cut", "tooling", "X", "--paths", "tools", "--paths", "tools/AGENTS.md",
      "--paths", "scripts/repo_sync"], "wo-cut", "paths", ["tools", "tools/AGENTS.md", "scripts/repo_sync"]),
    (["<manifest>", "migrate", "adopt", "--only", "lane", "--only", "exchange"],
     "migrate", "only", ["lane", "exchange"]),
    (["<manifest>", "migrate", "adopt", "--known-failing", "app", "--known-failing", "lib"],
     "migrate", "known_failing", ["app", "lib"]),
    (["team.toml", "zone-moves"], "zone-moves", "manifest", "team.toml"),
])
def test_main_repeated_flags(argv, cmd, attr, expected):
    ports = memory()
    ports.manifest_scope = nullcontext
    run = Mock()
    ports.dispatch = lambda: (lambda manifest, create: object(), {cmd: run})
    main(lambda: ports, argv)
    args = run.call_args.args[1]
    assert args.cmd == cmd and getattr(args, attr) == expected
    if cmd == "fold":
        assert args.zone == "app"
    if cmd == "send-back":
        assert (args.change, args.commit) == ("X", "C")


@pytest.mark.parametrize("argv,option", [
    (["fold", "app"], "--fix"), (["send-back", "X", "C"], "--finding"),
    (["squash-withdraw", "app"], "--reason"), (["sent-back-drop", "X"], "--reason"),
    (["sent-back-drop", "X", "--reason", ""], "--reason"),
    (["sent-back-drop", "X", "--reason", "  "], "--reason"),
])
def test_missing_review_arguments_fail_before_dispatch(argv, option, capsys):
    with pytest.raises(SystemExit) as failure:
        main(lambda: pytest.fail("opened ports before parsing"), ["team.toml", *argv])
    assert failure.value.code == 2
    error = capsys.readouterr().err
    assert option in error and "required" in error


@pytest.mark.parametrize("argv", [
    ["promote", "abc", "--force"], ["verdict", "wo1", "land"], ["fixes-base", "wo1"], ["base-clear"],
    ["land-one", "wo1", "--skip-review"], ["promote", "abc", "--accept", "reason"],
])
def test_removed_options_fail_before_team_lookup(argv):
    with pytest.raises(SystemExit) as exc:
        parser().parse_args(["m.toml", *argv])
    assert exc.value.code == 2


@pytest.mark.parametrize("land,expected,override", [
    ("", False, False), ("enabled = true", True, False),
    ("v55 = 1", False, False), ('v55 = "yes"', False, False), ("v55 = true", True, False),
    pytest.param("v55 = 1", True, True, id="uses-v55-reader"),
])
def test_team_home_and_switch(land, expected, override, monkeypatch):
    if override:
        from dan.landing.shared import records

        uses_v55 = Mock(return_value=True)
        monkeypatch.setattr(records, "uses_v55", uses_v55)
    ports = memory()
    home = ports.files.home
    ports.files.ensure_folder(home)
    ports.files.write_text(home / "m.toml", 'repo = "~/repo"\nworktree_root = "~/worktrees"\n[land]\n' + land)
    team = team_type(ports)("~/m.toml", create=False)
    assert (team.repo, team.root, team.manifest) == (home / "repo", home / "worktrees", home / "m.toml")
    assert team.v55 is expected and team.landing == "landing"
    if override:
        uses_v55.assert_called_once_with({"repo": "~/repo", "worktree_root": "~/worktrees", "land": {"v55": 1}})


def test_main_refuses_feature_done_when_landing_lock_times_out(capsys):
    from dan.landing.landing.workspace import Lock
    from dan.program.landing_commands import commands

    ports = memory()
    ports.home, ports.pid = Path("/home/test"), 101
    team = SimpleNamespace(dir=Path("/tree"), cfg={}, c={}.get, m={"land": {"lock_wait_deadline_s": 5}})
    ports.files.ensure_folder(team.dir / "features")
    ports.files.ensure_folder(team.dir / "wo")
    path = team.dir / "features/example.json"
    record = '{"feature":"example","done":false,"landed":[],"rounds":[]}\n'
    ports.files.write_text(path, record)
    ports.manifest_scope = nullcontext
    ports.dispatch = lambda: (lambda manifest, create: team, commands(ports))
    holder = Lock(ports, team)
    holder.__enter__()
    ports.clock.call_later(6, lambda: holder.__exit__(None, None, None))

    with pytest.raises(SystemExit) as exc:
        main(lambda: ports, ["team.toml", "feature-done", "example"])
    assert exc.value.code == 5
    output = capsys.readouterr()
    assert len(output.err.splitlines()) == 1 and str(team.dir / "lock") in output.err
    assert "Traceback" not in output.out + output.err
    assert ports.files.read_text(path) == record


def test_disabled_guard_has_no_effects():
    ports = memory()
    team = SimpleNamespace(v55=False)
    record_positions(ports, team, {"refs/heads/main": "new"}, "test")
    assert not positions_hold(ports, team)
    assert not ports.proc.processes


def test_build_queue_expands_home():
    ports = memory()
    assert queue_path({env_name("CODETEAM_QUEUE_DIR"): "~/q"}, ports.files.expanduser, Mock(side_effect=AssertionError)) == ports.files.home / "q"
    assert queue_path({}, ports.files.expanduser, lambda: ports.here.parent) == ports.here.parent / "run/queue"


@pytest.mark.parametrize("exits", [False, True])
def test_read_only_dispatch_releases_manifest_scope_even_on_exit(exits):
    from contextlib import contextmanager

    ports = memory()
    events = []

    @contextmanager
    def manifest_scope(name):
        events.append(("enter", name))
        try:
            yield
        finally:
            events.append(("exit", name))

    def make_team(name, *, create):
        events.append(("team", name, create))
        return "team"

    def run(team, args):
        events.append((team, args.cmd))
        if exits:
            raise SystemExit(7)

    ports.manifest_scope = manifest_scope
    ports.dispatch = lambda: (make_team, {"findings-count": run})
    if exits:
        with pytest.raises(SystemExit) as failure:
            main(lambda: ports, ["m.toml", "findings-count"])
        assert failure.value.code == 7
    else:
        main(lambda: ports, ["m.toml", "findings-count"])
    assert events == [("enter", "m.toml"), ("team", "m.toml", False), ("team", "findings-count"), ("exit", "m.toml")]


@pytest.mark.parametrize("argv", [["--help"], ["team.toml", "--help"], ["team.toml", "service", "--help"]])
def test_help_needs_no_ports(argv, capsys):
    with pytest.raises(SystemExit) as result:
        main(lambda: pytest.fail("opened ports for help"), argv)
    assert result.value.code == 0
    assert capsys.readouterr().out.startswith("usage: codeteam-land")
