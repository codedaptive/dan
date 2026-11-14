"""Rework message tests touch the filesystem (S-27).

The tmp_path and settings.toml fixture use real files, which _run stats,
and _jj_dir checks the repository. A fake runner and lock avoid real jj and flock.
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


def load_jj(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj.py"))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


@pytest.fixture(autouse=True)
def configured_environment(tmp_path, monkeypatch):
    (tmp_path / "settings.toml").write_text("[user]\nname = 'test'\n")
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", str(tmp_path / "settings.toml"))
    monkeypatch.setenv("JJ_CONFIG", "must-be-overridden")


@pytest.fixture
def jj():
    return load_jj("codeteam_jj_under_test")


class FakeRunner:
    def __init__(self, version="jj 0.47.1\n", fail_command=None, events=None, responses=None):
        self.version = version
        self.fail_command = fail_command
        self.events = events if events is not None else []
        self.responses = responses if responses is not None else {}

    def __call__(self, argv, **kwargs):
        self.events.append(("run", list(argv), kwargs))
        if argv[0] == "/opt/homebrew/bin/git":
            command = argv[1:]
        else:
            assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
            assert argv[3] != "config"
            command = argv[3:]
        assert set(kwargs) == {"cwd", "env", "capture_output", "text", "stdin"}
        assert kwargs["env"]["CODETEAM_JJ_TEST_MARKER"] == "preserved"
        assert kwargs["env"]["JJ_CONFIG"] == os.environ["CODETEAM_EXPECTED_CONFIG"]
        expected_env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
        if argv[0] == "/opt/homebrew/bin/jj":
            expected_env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
        assert kwargs["env"] == expected_env
        assert kwargs["env"] is not os.environ
        assert isinstance(kwargs["cwd"], str)
        assert kwargs["capture_output"] is True
        assert kwargs["text"] is True
        assert kwargs["stdin"] == subprocess.DEVNULL
        if command == self.fail_command:
            return SimpleNamespace(returncode=7, stdout="", stderr="  operation failed \n")
        if command == ["--version"]:
            return SimpleNamespace(returncode=0, stdout=self.version, stderr="")
        response = self.responses.get(tuple(command), (0, "", ""))
        if isinstance(response, list):
            response = response.pop(0)
        code, stdout, stderr = response
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def fake_lock(events):
    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield
        finally:
            events.append(("exit", path))
    return lock


def call_event(argv, cwd):
    env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
    if argv[0] == "/opt/homebrew/bin/jj":
        env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
    return ("run", argv, {"cwd": str(cwd), "env": env,
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


def jj_event(cwd, *args):
    return call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', *args], cwd)


@pytest.mark.parametrize("message", ["", "   ", "\n"])
def test_rework_message_empty_rejected_before_repo_or_calls(jj, tmp_path, message):
    events = []
    fake = FakeRunner(events=events)
    with pytest.raises(ValueError) as caught:
        jj.rework(tmp_path, tmp_path / "zone", "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message=message)
    assert str(caught.value) == "a rework message must not be empty"
    assert events == []


@pytest.mark.parametrize("origin,zone,error", [
    ("", "", "an origin revision is required"),
    ("main", "", "a zone name is required"),
])
def test_rework_message_empty_after_required_arguments(jj, tmp_path, origin, zone, error):
    events = []
    fake = FakeRunner(events=events)
    with pytest.raises(ValueError) as caught:
        jj.rework(tmp_path, tmp_path / "zone", origin, zone, config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message="")
    assert str(caught.value) == error
    assert events == []


@pytest.mark.parametrize("parent", ["nxrrlxty", "other"])
def test_rework_message_folds_then_describes(jj, tmp_path, parent):
    (tmp_path / ".jj").mkdir()
    record = tmp_path / ".jj" / "codeteam-squash-zone%2Fa"
    record.write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'): (0, "01c62237\n", ""),
        ("log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'): (0, parent + "\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "nxrrlxty 3c3883ea clean\n", ""),
    })
    assert jj.rework(tmp_path, folder, "main", "zone/a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message="land wo-x") == jj.Squash("nxrrlxty", "3c3883ea", False)
    expected = [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        jj_event(folder, "squash", "--from", "nxrrlxty..zone/a", "--into", "nxrrlxty", "-u"),
        jj_event(folder, "bookmark", "set", "zone/a", "-r", "nxrrlxty"),
        jj_event(folder, "log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'),
    ]
    if parent == "other":
        expected.append(jj_event(folder, "new", "nxrrlxty"))
    expected.extend([
        jj_event(folder, "describe", "nxrrlxty", "--message=land wo-x"),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
    ])
    assert events == expected
    assert record.read_text() == "nxrrlxty\n"


@pytest.mark.parametrize("parent", ["nxrrlxty", "other"])
@pytest.mark.parametrize("message", ["land wo-x", "-x relabel"])
def test_rework_message_describes_without_fold(jj, tmp_path, message, parent):
    (tmp_path / ".jj").mkdir()
    record = tmp_path / ".jj" / "codeteam-squash-zone-a"
    record.write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
        ("log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'): (0, parent + "\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "nxrrlxty 3c3883ea conflicted\n", ""),
    })
    assert jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message=message) == jj.Squash("nxrrlxty", "3c3883ea", True)
    expected = [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        jj_event(folder, "bookmark", "set", "zone-a", "-r", "nxrrlxty"),
        jj_event(folder, "log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'),
    ]
    if parent == "other":
        expected.append(jj_event(folder, "new", "nxrrlxty"))
    expected.extend([
        jj_event(folder, "describe", "nxrrlxty", "--message=land wo-x" if message == "land wo-x" else "--message=-x relabel"),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ])
    assert events == expected
    assert record.read_text() == "nxrrlxty\n"


def test_rework_message_none_without_fold_refuses(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message=None)
    assert str(caught.value) == "zone zone-a has nothing to fold into nxrrlxty"
    assert events == [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ]


@pytest.mark.parametrize("case,error", [
    ("missing", "zone zone-a has no squash to rework"),
    ("published", "zone zone-a has no squash out to rework: nxrrlxty"),
])
def test_rework_message_earlier_refusals(jj, tmp_path, case, error):
    (tmp_path / ".jj").mkdir()
    if case == "published":
        (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events)
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message="land wo-x")
    assert str(caught.value) == error
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]
    if case == "published":
        expected.append(jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'))
    expected.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"))
    assert events == expected


def test_rework_message_none_with_fold_keeps_events(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'): (0, "01c62237\n", ""),
        ("log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "nxrrlxty 3c3883ea clean\n", ""),
    })
    assert jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events)) == jj.Squash("nxrrlxty", "3c3883ea", False)
    assert events == [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        jj_event(folder, "squash", "--from", "nxrrlxty..zone-a", "--into", "nxrrlxty", "-u"),
        jj_event(folder, "bookmark", "set", "zone-a", "-r", "nxrrlxty"),
        jj_event(folder, "log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ]


def test_rework_message_describe_failure_exits_lock(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, fail_command=["describe", "nxrrlxty", "--message=land wo-x"], responses={
        ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
        ("log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
    })
    with pytest.raises(jj.JjError, match="operation failed"):
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message="land wo-x")
    assert events == [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        jj_event(folder, "bookmark", "set", "zone-a", "-r", "nxrrlxty"),
        jj_event(folder, "log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "describe", "nxrrlxty", "--message=land wo-x"),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ]


@pytest.mark.parametrize("pending", ["", "01c62237\n"], ids=["nothing-to-fold", "something-to-fold"])
def test_rework_message_refuses_open_folders(jj, tmp_path, pending):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'): (0, pending, ""),
        ("log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'): (0, "WO-a-1\n", ""),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events), message="land wo-x")
    assert isinstance(caught.value, jj.FoldersOpen)
    assert caught.value.folders == ("WO-a-1",)
    assert str(caught.value) == "zone zone-a has folders open on the commits it would rewrite: WO-a-1; it waits until they have joined and zit has passed"
    assert events == [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ]
