"""codeteam_jj calls that touch the real filesystem.

These cases use the real filesystem: the autouse fixture writes a real settings.toml that codeteam_jj._run
(share/codeteam_jj_run.py) checks with is_file(), and the squash_out, rework and move_zones cases create and read a real .jj folder and
record file. That makes them integration tests (rule 11), not unit tests. No real jj or flock runs: the jj calls go to FakeRunner, which records each one with
its cwd and environment, and the locks are fakes (a real flock in a public_call_events case fails the test).
"""

import importlib.machinery
import importlib.util
from contextlib import contextmanager
from pathlib import Path
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
JJ = "/opt/homebrew/bin/jj"
GIT = "/opt/homebrew/bin/git"
RESOLVE = 'change_id ++ " " ++ commit_id ++ "\\n"'


@pytest.fixture(autouse=True)
def configured_environment(tmp_path, monkeypatch):
    (tmp_path / "settings.toml").write_text("[user]\nname = 'test'\n")
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", str(tmp_path / "settings.toml"))
    monkeypatch.setenv("JJ_CONFIG", "must-be-overridden")


@pytest.fixture
def jj():
    # A fresh load per test, so a name another test replaced on a shared codeteam_jj never reaches these.
    name = "codeteam_jj_under_test"
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj.py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


class FakeRunner:
    """Records each call in the shape call_event builds; answers --version, a failing command (exit 7) and
    responses, and an empty success for anything else."""

    def __init__(self, fail_command=None, events=None, responses=None):
        self.fail_command = fail_command
        self.events = [] if events is None else events
        self.responses = responses or {}

    def __call__(self, argv, **kwargs):
        self.events.append(("run", list(argv), kwargs))
        assert kwargs["env"] is not os.environ
        command = argv[1:] if argv[0] == GIT else argv[3:]
        if command == self.fail_command:
            return SimpleNamespace(returncode=7, stdout="", stderr="  operation failed \n")
        if command == ["--version"]:
            return SimpleNamespace(returncode=0, stdout="jj 0.47.1\n", stderr="")
        code, stdout, stderr = self.responses.get(tuple(command), (0, "", ""))
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def fake_lock(events):
    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield True
        finally:
            events.append(("exit", path))
    return lock


def call_event(argv, cwd):
    # The environment the contract gives: the caller's, JJ_CONFIG set to the config, and for jj only
    # XDG_CONFIG_HOME at jj-config-home beside the config.
    env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
    if argv[0] == JJ:
        env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
    return ("run", argv, {"cwd": str(cwd), "env": env,
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


def jj_event(cwd, *args):
    return call_event([JJ, "--config", 'ui.editor="false"', *args], cwd)


def place_read(change, origin):
    # The one jj log that rework and squash_out make to place a squash's commits against origin.
    return ("log", "--no-graph", "-r", f"change_id({change})", "-T",
            f'commit_id ++ " " ++ if(self.contained_in("::{origin}"), "published", '
            f'if(self.contained_in("{origin}::"), "current", "behind")) ++ "\\n"')


@pytest.fixture
def public_call_events(jj, monkeypatch):
    events = []
    monkeypatch.setattr(jj, "_exclusive", fake_lock(events))

    def no_flock(*args):
        raise AssertionError("public call attempted a real flock")

    monkeypatch.setattr(jj.fcntl, "flock", no_flock)
    return events


@pytest.mark.parametrize("tool,inherited,relative,expected", [
    pytest.param("jj", None, False, "{tmp}/jj-config-home", id="jj-team-folder"),
    pytest.param("jj", "/elsewhere", False, "{tmp}/jj-config-home", id="jj-overrides-inherited"),
    pytest.param("jj", None, True, "{tmp}/jj-config-home", id="jj-relative-config-absolute"),
    pytest.param("git", "/elsewhere", False, "/elsewhere", id="git-keeps-inherited"),
    pytest.param("git", None, False, None, id="git-not-added-when-unset"),
])
def test_config_home(jj, tmp_path, monkeypatch, tool, inherited, relative, expected):
    if inherited:
        monkeypatch.setenv("XDG_CONFIG_HOME", inherited)
    else:
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    config = tmp_path / "settings.toml"
    if relative:
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", "settings.toml")
        config = "settings.toml"
    fake = FakeRunner()
    if tool == "jj":
        jj.require_version(tmp_path, config=config, run=fake)
        argv = [JJ, "--config", 'ui.editor="false"', "--version"]
    else:
        jj.union_paths(tmp_path, ["a.txt"], config=config, run=fake)
        argv = [GIT, "check-attr", "-z", "merge", "--", "a.txt"]
    assert fake.events == [call_event(argv, tmp_path)]
    assert fake.events[0][2]["env"].get("XDG_CONFIG_HOME") == (expected and expected.format(tmp=tmp_path))


def test_missing_binary_becomes_jj_error(jj, tmp_path):
    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError, match=JJ):
        jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=missing)


@pytest.mark.parametrize("zone,filename,record,origin,change,output,expected", [
    pytest.param("zone-a", "zone-a", None, "origin", None, "", None, id="missing-record"),
    pytest.param("zone-a", "zone-a", "  wuoxstorfull \n", "origin", "wuoxstorfull", "c0ffee current\n", "wuoxstorfull", id="outstanding"),
    pytest.param("zone-a", "zone-a", "wuoxstorfull\n", "origin", "wuoxstorfull", "", None, id="stale-empty"),
    pytest.param("zone-a", "zone-a", "wuoxstorfull\n", "origin", "wuoxstorfull", " \n\t", None, id="stale-blank"),
])
def test_squash_out_record(jj, tmp_path, public_call_events, zone, filename, record, origin, change, output, expected):
    (tmp_path / ".jj").mkdir()
    if record is not None:
        (tmp_path / ".jj" / f"codeteam-squash-{filename}").write_text(record)
    folder = tmp_path / "zone"
    responses = {place_read(change, origin): (0, output, "")} if change else {}
    fake = FakeRunner(events=public_call_events, responses=responses)
    assert jj.squash_out(tmp_path, folder, origin, zone, config=tmp_path / "settings.toml", run=fake) == expected
    events = [jj_event(folder, "--version")]
    if change:
        events.append(jj_event(folder, *place_read(change, origin)))
    assert public_call_events == events


@pytest.mark.parametrize("jj_is_file", [False, True], ids=["missing", "file"])
def test_squash_out_without_jj_repository_calls_nothing(jj, tmp_path, public_call_events, jj_is_file):
    if jj_is_file:
        (tmp_path / ".jj").touch()
    with pytest.raises(jj.JjError) as error:
        jj.squash_out(tmp_path, tmp_path / "zone", "origin", "zone-a", config=tmp_path / "settings.toml",
                      run=FakeRunner(events=public_call_events))
    assert str(error.value) == f"no jj repository at {tmp_path}"
    assert public_call_events == []


@pytest.mark.parametrize("call,command,message", [
    pytest.param(lambda jj, root, folder, **kw: jj.squash_out(root, folder, "origin", "zone-a", **kw),
                 place_read("wuoxstorfull", "origin"), "jj log --no-graph exited 7: operation failed", id="squash-out-log"),
    pytest.param(lambda jj, root, folder, **kw: jj.resolve_revision(folder, "x", **kw),
                 ("log", "--no-graph", "-r", "x", "-T", RESOLVE), "jj log --no-graph exited 7: operation failed",
                 id="resolve-revision-log"),
    pytest.param(lambda jj, root, folder, **kw: jj.put_folder_on(folder, "target", **kw),
                 ("new", "target"), "jj new target exited 7: operation failed", id="put-folder-on-new"),
])
def test_failed_jj_command_raises_after_one_call(jj, tmp_path, public_call_events, call, command, message):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("wuoxstorfull\n")
    folder = tmp_path / "zone"
    fake = FakeRunner(events=public_call_events, fail_command=list(command))
    with pytest.raises(jj.JjError) as error:
        call(jj, tmp_path, folder, config=tmp_path / "settings.toml", run=fake)
    assert str(error.value) == message
    assert public_call_events == [jj_event(folder, "--version"), jj_event(folder, *command)]


@pytest.mark.parametrize("revision,output,expected", [
    pytest.param("zone-a", "  aaa111\tbbb222  \n", ("aaa111", "bbb222"), id="two-ids"),
    pytest.param("none()", "", "cannot resolve none() to one change: ''", id="empty"),
    pytest.param("x", "aaa 111\nbbb 222\n", "cannot resolve x to one change: 'aaa 111\\nbbb 222'", id="two-lines"),
    pytest.param("x", "aaa 111 extra\n", "cannot resolve x to one change: 'aaa 111 extra'", id="three-fields"),
    pytest.param("x", "aaa\n", "cannot resolve x to one change: 'aaa'", id="one-field"),
])
def test_resolve_revision(jj, tmp_path, public_call_events, revision, output, expected):
    folder = tmp_path / "folder"
    command = ("log", "--no-graph", "-r", revision, "-T", RESOLVE)
    fake = FakeRunner(events=public_call_events, responses={command: (0, output, "")})
    if isinstance(expected, tuple):
        assert jj.resolve_revision(folder, revision, config=tmp_path / "settings.toml", run=fake) == expected
    else:
        with pytest.raises(jj.JjError) as error:
            jj.resolve_revision(folder, revision, config=tmp_path / "settings.toml", run=fake)
        assert str(error.value) == expected
    assert public_call_events == [jj_event(folder, "--version"), jj_event(folder, *command)]


def test_put_folder_on_creates_new_at_revision(jj, tmp_path, public_call_events):
    folder = tmp_path / "folder"
    assert jj.put_folder_on(folder, "target", config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events)) is None
    assert public_call_events == [jj_event(folder, "--version"), jj_event(folder, "new", "target")]


@pytest.mark.parametrize("case", ["published", "nothing"])
def test_rework_refusals_read_under_the_zit_lock(jj, tmp_path, case):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={place_read("nxrrlxty", "main"): (0, "c0ffee current\n" if case == "nothing" else "c0ffee published\n", "")})
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    messages = {"published": "zone zone-a has no squash out to rework: nxrrlxty", "nothing": "zone zone-a has nothing to fold into nxrrlxty"}
    assert str(caught.value) == messages[case]
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
                jj_event(folder, *place_read("nxrrlxty", "main"))]
    if case == "nothing":
        expected.append(jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'))
    expected.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"))
    assert events == expected


def test_move_zones_fails_divergent_squash_before_rebase_and_moves_the_rest(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone%2Fa").write_text("zvkzwmto\n")
    events = []
    folders = {"zone/a": tmp_path / "a", "zone/b": tmp_path / "b"}
    origin = "5eed0a1c5eed"
    pin = ("log", "--no-graph", "-r", "main", "-T", 'commit_id ++ "\\n"')
    fake = FakeRunner(events=events, responses={
        pin: (0, f"{origin}\n", ""),
        place_read("zvkzwmto", origin): (0, "1111aaaa behind\n2222bbbb current\n", ""),
    })
    result = jj.move_zones(tmp_path, "main", folders, config=tmp_path / "settings.toml", run=fake, try_lock=fake_lock(events))
    failure = result["zone/a"]
    assert failure.status == "failed"
    assert (failure.conflicts, failure.squash, failure.squash_commit) == ({}, None, None)
    assert all(token in failure.error for token in
               ("zvkzwmto", "1111aaaa", "2222bbbb", "jj abandon <commit>", "run squash again"))
    assert result["zone/b"] == jj.ZoneMove("moved", {}, None, None, None)
    assert set(result) == {"zone/a", "zone/b"}
    work = f"{origin}..(zone/b | @)"
    assert events == [jj_event(tmp_path, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        jj_event(folders["zone/a"], *pin),
        jj_event(folders["zone/a"], *place_read("zvkzwmto", origin)),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock"),
        jj_event(folders["zone/b"], *pin),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", f"roots({work}):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", f"roots({work})::", "-T",
                 'commit_id ++ " " ++ change_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", "zone/b", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", "@", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", f"roots({work})::", "-T", 'commit_id ++ " " ++ change_id ++ "\\n"'),
        jj_event(folders["zone/b"], "rebase", "-s", f"roots({work})", "-o", origin),
        jj_event(folders["zone/b"], "log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, change_id ++ "\\n")'),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", f"{origin}..zone/b", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/b"], "bookmark", "move", "zone/b", "--to", origin),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock")]
