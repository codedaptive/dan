"""codeteam_jj calls that touch the real filesystem.

These cases use the real filesystem: the autouse fixture writes a real
settings.toml that share/codeteam_jj.py's _run checks with is_file(); the
squash_out cases create and read a real .jj folder and record file; the
write_config cases create, read and replace real files. That makes them
integration tests (rule 11), not unit tests. No real jj or flock runs: the
public-call cases use a fake runner and a fake lock (none of those calls takes
a lock; a real flock would fail the test), the config-home cases a fake
runner, and the write_config cases start no process.
"""

import importlib.machinery
import importlib.util
from contextlib import contextmanager
from pathlib import Path
import os
import subprocess
import tomllib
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


@pytest.fixture
def public_call_events(jj, monkeypatch):
    events = []
    monkeypatch.setattr(jj, "_exclusive", fake_lock(events))

    def no_flock(*args):
        raise AssertionError("public call attempted a real flock")

    monkeypatch.setattr(jj.fcntl, "flock", no_flock)
    return events


def test_jj_config_home_uses_team_folder(jj, tmp_path, monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    fake = FakeRunner()
    jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path)]
    assert fake.events[0][2]["env"]["XDG_CONFIG_HOME"] == str(tmp_path / "jj-config-home")


def test_jj_config_home_overrides_inherited_value(jj, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", "/elsewhere")
    fake = FakeRunner()
    jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path)]
    assert fake.events[0][2]["env"]["XDG_CONFIG_HOME"] == str(tmp_path / "jj-config-home")


def test_git_config_home_preserves_inherited_value(jj, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", "/elsewhere")
    fake = FakeRunner()
    jj.union_paths(tmp_path, ["a.txt"], config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [call_event(["/opt/homebrew/bin/git", "check-attr", "-z", "merge", "--", "a.txt"], tmp_path)]
    assert fake.events[0][2]["env"]["XDG_CONFIG_HOME"] == "/elsewhere"


def test_git_config_home_not_added_when_unset(jj, tmp_path, monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    fake = FakeRunner()
    jj.union_paths(tmp_path, ["a.txt"], config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [call_event(["/opt/homebrew/bin/git", "check-attr", "-z", "merge", "--", "a.txt"], tmp_path)]
    assert "XDG_CONFIG_HOME" not in fake.events[0][2]["env"]


def test_jj_config_home_from_relative_config_is_absolute(jj, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", "settings.toml")
    fake = FakeRunner()
    jj.require_version(Path.cwd(), config="settings.toml", run=fake)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], Path.cwd())]
    assert fake.events[0][2]["env"]["XDG_CONFIG_HOME"] == str(Path.cwd() / "jj-config-home")
    assert Path(fake.events[0][2]["env"]["XDG_CONFIG_HOME"]).is_absolute()


def test_missing_binary_becomes_jj_error(jj, tmp_path):
    def missing(argv, **kwargs):
        assert argv == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"]
        assert kwargs == {"cwd": str(tmp_path), "env": {**os.environ, "JJ_CONFIG": str(tmp_path / "settings.toml"),
                                                       "XDG_CONFIG_HOME": str(tmp_path / "jj-config-home")},
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL}
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError, match="/opt/homebrew/bin/jj"):
        jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=missing)


def test_write_config_writes_expected_toml_without_jj(jj, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("write_config started a process")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main", auto_track=["zone/**", "share/*.py"]) is True
    assert path.read_text() == jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="main", auto_track=["zone/**", "share/*.py"])
    assert tomllib.loads(path.read_text()) == {
        "user": {"name": "Alice", "email": "alice@example.invalid"},
        "snapshot": {"auto-update-stale": True, "auto-track": 'glob:"zone/**" | glob:"share/*.py"'},
        "ui": {"editor": "sh -c 'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1'"},
        "revset-aliases": {"immutable_heads()": 'present(trunk()) | tags() | bookmarks(exact:"main") | remote_bookmarks(exact:"main")'},
        "merge-tools": {"union": {"program": "sh", "merge-args": ["-c", 'git merge-file -p --union "$0" "$1" "$2" > "$3"', "$left", "$base", "$right", "$output"], "merge-tool-edits-conflict-markers": False}},
    }


def test_write_config_rejects_empty_base(jj, tmp_path):
    path = tmp_path / "written.toml"
    with pytest.raises(ValueError, match="base bookmark"):
        jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="")
    assert not path.exists()


def test_write_config_requires_base(jj, tmp_path):
    with pytest.raises(TypeError, match="base_bookmark"):
        jj.write_config(tmp_path / "written.toml", user_name="Alice", user_email="alice@example.invalid")


def test_write_config_writes_exact_text(jj, tmp_path):
    path = tmp_path / "written.toml"
    expected = (
        '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
        '[snapshot]\nauto-update-stale = true\n\n'
        '[ui]\neditor = "sh -c \'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1\'"\n\n'
        '[revset-aliases]\n"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\\"main\\") | remote_bookmarks(exact:\\"main\\")"\n\n'
        '[merge-tools.union]\nprogram = "sh"\n'
        'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
        'merge-tool-edits-conflict-markers = false\n'
    )
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") is True
    assert path.read_text() == expected


def test_write_config_new_text_is_idempotent(jj, tmp_path):
    path = tmp_path / "written.toml"
    expected = (
        '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
        '[snapshot]\nauto-update-stale = true\n\n'
        '[ui]\neditor = "sh -c \'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1\'"\n\n'
        '[revset-aliases]\n"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\\"main\\") | remote_bookmarks(exact:\\"main\\")"\n\n'
        '[merge-tools.union]\nprogram = "sh"\n'
        'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
        'merge-tool-edits-conflict-markers = false\n'
    )
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") is True
    assert path.read_text() == expected
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") is False
    assert path.read_text() == expected


def test_write_config_rewrites_old_text_once(jj, tmp_path):
    path = tmp_path / "written.toml"
    old_text = (
        '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
        '[snapshot]\nauto-update-stale = true\n\n'
        '[merge-tools.union]\nprogram = "sh"\n'
        'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
        'merge-tool-edits-conflict-markers = false\n'
    )
    expected = (
        '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
        '[snapshot]\nauto-update-stale = true\n\n'
        '[ui]\neditor = "sh -c \'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1\'"\n\n'
        '[revset-aliases]\n"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\\"main\\") | remote_bookmarks(exact:\\"main\\")"\n\n'
        '[merge-tools.union]\nprogram = "sh"\n'
        'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
        'merge-tool-edits-conflict-markers = false\n'
    )
    path.write_text(old_text)
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") is True
    assert path.read_text() == expected
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") is False
    assert path.read_text() == expected


def test_write_config_empty_auto_track_and_idempotence(jj, tmp_path):
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") is True
    first = path.read_text()
    assert tomllib.loads(first)["snapshot"] == {"auto-update-stale": True}
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") is False
    assert path.read_text() == first


def test_write_config_rewrites_changed_email(jj, tmp_path):
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name="Alice", user_email="old@example.invalid", base_bookmark="main") is True
    assert jj.write_config(path, user_name="Alice", user_email="new@example.invalid", base_bookmark="main") is True
    assert tomllib.loads(path.read_text())["user"] == {"name": "Alice", "email": "new@example.invalid"}


def test_write_config_escapes_name_and_globs(jj, tmp_path):
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name='Bo "B" \\x', user_email="b@example.invalid", base_bookmark="main", auto_track=['a"b', "it's/**", r"c\d"]) is True
    parsed = tomllib.loads(path.read_text())
    assert parsed["user"] == {"name": 'Bo "B" \\x', "email": "b@example.invalid"}
    assert parsed["snapshot"] == {"auto-update-stale": True, "auto-track": 'glob:"a\\"b" | glob:"it\'s/**" | glob:"c\\\\d"'}


def test_squash_out_missing_record(jj, tmp_path, public_call_events):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "zone"
    result = jj.squash_out(tmp_path, folder, "origin", "zone-a", config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events))
    assert result is None
    assert public_call_events == [jj_event(folder, "--version")]


def test_squash_out_blank_record(jj, tmp_path, public_call_events):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text(" \n\t")
    folder = tmp_path / "zone"
    result = jj.squash_out(tmp_path, folder, "origin", "zone-a", config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events))
    assert result is None
    assert public_call_events == [jj_event(folder, "--version")]


def test_squash_out_returns_recorded_id_when_outstanding(jj, tmp_path, public_call_events):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("  wuoxstorfull \n")
    folder = tmp_path / "zone"
    fake = FakeRunner(events=public_call_events, responses={
        ("log", "--no-graph", "-r", "present(wuoxstorfull) ~ ::origin", "-T", 'change_id ++ "\\n"'): (0, "wuoxstorfull\n", ""),
    })
    assert jj.squash_out(tmp_path, folder, "origin", "zone-a", config=tmp_path / "settings.toml", run=fake) == "wuoxstorfull"
    assert public_call_events == [
        jj_event(folder, "--version"),
        jj_event(folder, "log", "--no-graph", "-r", "present(wuoxstorfull) ~ ::origin", "-T", 'change_id ++ "\\n"'),
    ]


@pytest.mark.parametrize("output", ["", " \n\t"])
def test_squash_out_stale_record(jj, tmp_path, public_call_events, output):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("wuoxstorfull\n")
    folder = tmp_path / "zone"
    fake = FakeRunner(events=public_call_events, responses={
        ("log", "--no-graph", "-r", "present(wuoxstorfull) ~ ::origin", "-T", 'change_id ++ "\\n"'): (0, output, ""),
    })
    assert jj.squash_out(tmp_path, folder, "origin", "zone-a", config=tmp_path / "settings.toml", run=fake) is None
    assert public_call_events == [
        jj_event(folder, "--version"),
        jj_event(folder, "log", "--no-graph", "-r", "present(wuoxstorfull) ~ ::origin", "-T", 'change_id ++ "\\n"'),
    ]


def test_squash_out_quotes_zone_path(jj, tmp_path, public_call_events):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone%2Fzone-a").write_text("recordedchange\n")
    folder = tmp_path / "zone"
    fake = FakeRunner(events=public_call_events, responses={
        ("log", "--no-graph", "-r", "present(recordedchange) ~ ::base", "-T", 'change_id ++ "\\n"'): (0, "some output\n", ""),
    })
    assert jj.squash_out(tmp_path, folder, "base", "zone/zone-a", config=tmp_path / "settings.toml", run=fake) == "recordedchange"
    assert public_call_events == [
        jj_event(folder, "--version"),
        jj_event(folder, "log", "--no-graph", "-r", "present(recordedchange) ~ ::base", "-T", 'change_id ++ "\\n"'),
    ]


@pytest.mark.parametrize("origin,zone,repo_case,message", [
    ("origin", "zone-a", "missing", "no jj repository"),
    ("origin", "zone-a", "file", "no jj repository"),
])
def test_squash_out_validation_before_calls(jj, tmp_path, public_call_events, origin, zone, repo_case, message):
    if repo_case == "file":
        (tmp_path / ".jj").touch()
    with pytest.raises(jj.JjError if message == "no jj repository" else ValueError) as error:
        jj.squash_out(tmp_path, tmp_path / "zone", origin, zone, config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events))
    assert str(error.value) == (f"no jj repository at {tmp_path}" if message == "no jj repository" else message)
    assert public_call_events == []


def test_squash_out_log_failure(jj, tmp_path, public_call_events):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text("wuoxstorfull\n")
    folder = tmp_path / "zone"
    fake = FakeRunner(events=public_call_events, fail_command=["log", "--no-graph", "-r", "present(wuoxstorfull) ~ ::origin", "-T", 'change_id ++ "\\n"'])
    with pytest.raises(jj.JjError) as error:
        jj.squash_out(tmp_path, folder, "origin", "zone-a", config=tmp_path / "settings.toml", run=fake)
    assert str(error.value) == "jj log --no-graph exited 7: operation failed"
    assert public_call_events == [
        jj_event(folder, "--version"),
        jj_event(folder, "log", "--no-graph", "-r", "present(wuoxstorfull) ~ ::origin", "-T", 'change_id ++ "\\n"'),
    ]


def test_resolve_revision_returns_two_ids(jj, tmp_path, public_call_events):
    folder = tmp_path / "folder"
    fake = FakeRunner(events=public_call_events, responses={
        ("log", "--no-graph", "-r", "zone-a", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'): (0, "  aaa111\tbbb222  \n", ""),
    })
    assert jj.resolve_revision(folder, "zone-a", config=tmp_path / "settings.toml", run=fake) == ("aaa111", "bbb222")
    assert public_call_events == [
        jj_event(folder, "--version"),
        jj_event(folder, "log", "--no-graph", "-r", "zone-a", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'),
    ]


@pytest.mark.parametrize("revision,output,message", [
    ("none()", "", "cannot resolve none() to one change: ''"),
    ("x", "aaa 111\nbbb 222\n", "cannot resolve x to one change: 'aaa 111\\nbbb 222'"),
    ("x", "aaa 111 extra\n", "cannot resolve x to one change: 'aaa 111 extra'"),
    ("x", "aaa\n111\n", "cannot resolve x to one change: 'aaa\\n111'"),
    ("x", "aaa\n", "cannot resolve x to one change: 'aaa'"),
])
def test_resolve_revision_rejects_invalid_output(jj, tmp_path, public_call_events, revision, output, message):
    fake = FakeRunner(events=public_call_events, responses={
        ("log", "--no-graph", "-r", revision, "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'): (0, output, ""),
    })
    with pytest.raises(jj.JjError) as error:
        jj.resolve_revision(tmp_path, revision, config=tmp_path / "settings.toml", run=fake)
    assert str(error.value) == message
    assert public_call_events == [
        jj_event(tmp_path, "--version"),
        jj_event(tmp_path, "log", "--no-graph", "-r", revision, "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'),
    ]


def test_resolve_revision_log_failure(jj, tmp_path, public_call_events):
    fake = FakeRunner(events=public_call_events, fail_command=["log", "--no-graph", "-r", "x", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'])
    with pytest.raises(jj.JjError) as error:
        jj.resolve_revision(tmp_path, "x", config=tmp_path / "settings.toml", run=fake)
    assert str(error.value) == "jj log --no-graph exited 7: operation failed"
    assert public_call_events == [
        jj_event(tmp_path, "--version"),
        jj_event(tmp_path, "log", "--no-graph", "-r", "x", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"'),
    ]


def test_put_folder_on_creates_new_at_revision(jj, tmp_path, public_call_events):
    folder = tmp_path / "folder"
    assert jj.put_folder_on(folder, "target", config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events)) is None
    assert public_call_events == [jj_event(folder, "--version"), jj_event(folder, "new", "target")]


def test_put_folder_on_new_failure(jj, tmp_path, public_call_events):
    fake = FakeRunner(events=public_call_events, fail_command=["new", "target"])
    with pytest.raises(jj.JjError) as error:
        jj.put_folder_on(tmp_path, "target", config=tmp_path / "settings.toml", run=fake)
    assert str(error.value) == "jj new target exited 7: operation failed"
    assert public_call_events == [jj_event(tmp_path, "--version"), jj_event(tmp_path, "new", "target")]
