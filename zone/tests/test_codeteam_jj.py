import fcntl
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


ROOT = Path(__file__).resolve().parents[2]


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
        assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
        assert argv[3] != "config"
        assert set(kwargs) == {"cwd", "env", "capture_output", "text", "stdin"}
        assert kwargs["env"]["CODETEAM_JJ_TEST_MARKER"] == "preserved"
        assert kwargs["env"]["JJ_CONFIG"] == os.environ["CODETEAM_EXPECTED_CONFIG"]
        assert kwargs["env"] is not os.environ
        assert isinstance(kwargs["cwd"], str)
        assert kwargs["capture_output"] is True
        assert kwargs["text"] is True
        assert kwargs["stdin"] == subprocess.DEVNULL
        if argv[3:] == self.fail_command:
            return SimpleNamespace(returncode=7, stdout="", stderr="  operation failed \n")
        if argv[3:] == ["--version"]:
            return SimpleNamespace(returncode=0, stdout=self.version, stderr="")
        code, stdout, stderr = self.responses.get(tuple(argv[3:]), (0, "", ""))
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
    return ("run", argv, {"cwd": str(cwd), "env": {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]},
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


def test_constants(jj):
    assert jj.JJ == "/opt/homebrew/bin/jj"
    assert jj.MIN_VERSION == (0, 47, 1)
    assert jj.NO_EDITOR == ("--config", 'ui.editor="false"')
    assert jj.LOCK_NAME == "codeteam-folder-add.lock"
    assert issubclass(jj.JjError, Exception)
    assert jj.ZIT_LOCK_PREFIX == "codeteam-zit-"
    assert jj.SQUASH_PREFIX == "codeteam-squash-"


@pytest.mark.parametrize("output,expected", [
    ("jj 0.47.1\n", (0, 47, 1)),
    ("jj 0.48.0-abc123\n", (0, 48, 0)),
    ("jj 0.100.0\n", (0, 100, 0)),
])
def test_require_version_parses_numeric_versions(jj, tmp_path, output, expected):
    fake = FakeRunner(version=output)
    assert jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake) == expected
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path)]


@pytest.mark.parametrize("version", ["0.47.0", "0.46.9"])
def test_require_version_rejects_old_version_with_diagnostic(jj, tmp_path, version):
    fake = FakeRunner(version=f"jj {version}\n")
    with pytest.raises(jj.JjError) as error:
        jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake)
    assert version in str(error.value)
    assert "0.47.1" in str(error.value)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path)]


def test_require_version_rejects_unparseable_output(jj, tmp_path):
    fake = FakeRunner(version="garbage")
    with pytest.raises(jj.JjError):
        jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path)]


def test_missing_binary_becomes_jj_error(jj, tmp_path):
    def missing(argv, **kwargs):
        assert argv == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"]
        assert kwargs == {"cwd": str(tmp_path), "env": {**os.environ, "JJ_CONFIG": str(tmp_path / "settings.toml")},
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL}
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError, match="/opt/homebrew/bin/jj"):
        jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=missing)


def test_missing_cwd_becomes_jj_error_naming_folder(jj, tmp_path):
    cwd = tmp_path / "missing"

    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError) as error:
        jj.require_version(cwd, config=tmp_path / "settings.toml", run=missing)
    assert "no folder" in str(error.value)
    assert str(cwd) in str(error.value)

def test_default_runner_is_resolved_at_call_time(jj, tmp_path, monkeypatch):
    fake = FakeRunner()
    monkeypatch.setattr(subprocess, "run", fake)
    assert jj.require_version(tmp_path, config=tmp_path / "settings.toml") == (0, 47, 1)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path)]


def test_setup_initializes_and_tracks_default_remote(jj, tmp_path):
    fake = FakeRunner()
    assert jj.setup_repo(tmp_path, base="main", config=tmp_path / "settings.toml", run=fake) is True
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "git", "init", "--colocate"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "bookmark", "track", "main@origin"], tmp_path),
    ]


def test_setup_existing_repo_tracks_custom_remote_without_init(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    fake = FakeRunner()
    assert jj.setup_repo(tmp_path, base="trunk", remote="upstream", config=tmp_path / "settings.toml", run=fake) is False
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "bookmark", "track", "trunk@upstream"], tmp_path),
    ]


def test_setup_treats_jj_file_as_not_a_directory(jj, tmp_path):
    (tmp_path / ".jj").touch()
    fake = FakeRunner()
    assert jj.setup_repo(tmp_path, base="main", config=tmp_path / "settings.toml", run=fake) is True
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "git", "init", "--colocate"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "bookmark", "track", "main@origin"], tmp_path),
    ]


@pytest.mark.parametrize("kind", ["zone", "request"])
def test_add_folder_orders_commands_and_holds_lock(jj, tmp_path, kind):
    (tmp_path / ".jj").mkdir()
    zone_folder = tmp_path / "zone-folder"
    folder = tmp_path / "new-folder"
    events = []
    fake = FakeRunner(events=events)
    if kind == "zone":
        result = jj.add_zone_folder(tmp_path, folder, "new-name", "zone-bookmark", ["src", "docs"], config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
        version_cwd = tmp_path
        workspace_cwd = tmp_path
    else:
        result = jj.add_request_folder(tmp_path, zone_folder, folder, "new-name", "zone-bookmark", ["src", "docs"], config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
        version_cwd = events[0][2]["cwd"]
        assert version_cwd == str(tmp_path)
        workspace_cwd = zone_folder
    assert result is None
    assert events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], version_cwd),
        ("enter", tmp_path / ".jj" / "codeteam-folder-add.lock"),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "add", str(folder), "--name", "new-name", "-r", "zone-bookmark", "--sparse-patterns", "empty"], workspace_cwd),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "sparse", "set", "--add", "src", "--add", "docs"], folder),
        ("exit", tmp_path / ".jj" / "codeteam-folder-add.lock"),
    ]


@pytest.mark.parametrize("kind", ["zone", "request"])
def test_add_folder_empty_paths_refused_before_jj(jj, tmp_path, kind):
    fake = FakeRunner()
    with pytest.raises(ValueError):
        if kind == "zone":
            jj.add_zone_folder(tmp_path, tmp_path / "folder", "name", "zone", [], config=tmp_path / "settings.toml", run=fake)
        else:
            jj.add_request_folder(tmp_path, tmp_path / "zone", tmp_path / "folder", "name", "zone", [], config=tmp_path / "settings.toml", run=fake)
    assert fake.events == []


@pytest.mark.parametrize("kind", ["zone", "request"])
@pytest.mark.parametrize("jj_file", [False, True])
def test_add_folder_requires_repo_directory_before_jj(jj, tmp_path, kind, jj_file):
    if jj_file:
        (tmp_path / ".jj").touch()
    fake = FakeRunner()
    with pytest.raises(jj.JjError, match="no jj repository"):
        if kind == "zone":
            jj.add_zone_folder(tmp_path, tmp_path / "folder", "name", "zone", ["src"], config=tmp_path / "settings.toml", run=fake)
        else:
            jj.add_request_folder(tmp_path, tmp_path / "zone", tmp_path / "folder", "name", "zone", ["src"], config=tmp_path / "settings.toml", run=fake)
    assert fake.events == []


@pytest.mark.parametrize("kind", ["zone", "request"])
@pytest.mark.parametrize("failed", ["workspace", "sparse"])
def test_add_failure_reports_command_and_releases_lock(jj, tmp_path, kind, failed):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "folder"
    zone_folder = tmp_path / "zone-folder"
    workspace = ["workspace", "add", str(folder), "--name", "name", "-r", "zone", "--sparse-patterns", "empty"]
    sparse = ["sparse", "set", "--add", "src"]
    events = []
    fake = FakeRunner(fail_command=workspace if failed == "workspace" else sparse, events=events)
    with pytest.raises(jj.JjError) as error:
        if kind == "zone":
            jj.add_zone_folder(tmp_path, folder, "name", "zone", ["src"], config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
        else:
            jj.add_request_folder(tmp_path, zone_folder, folder, "name", "zone", ["src"], config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert ("workspace add" if failed == "workspace" else "sparse set") in str(error.value)
    assert "7" in str(error.value)
    assert "operation failed" in str(error.value)
    version_cwd = events[0][2]["cwd"]
    assert version_cwd == str(tmp_path)
    expected = [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], version_cwd),
        ("enter", tmp_path / ".jj" / "codeteam-folder-add.lock"),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "add", str(folder), "--name", "name", "-r", "zone", "--sparse-patterns", "empty"], tmp_path if kind == "zone" else zone_folder),
    ]
    if failed == "sparse":
        expected.append(call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "sparse", "set", "--add", "src"], folder))
    expected.append(("exit", tmp_path / ".jj" / "codeteam-folder-add.lock"))
    assert events == expected


def test_remove_folder_rejects_empty_name_without_call(jj, tmp_path):
    fake = FakeRunner()
    with pytest.raises(ValueError):
        jj.remove_folder(tmp_path, "", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == []


def test_remove_folder_checks_version_then_removes(jj, tmp_path):
    fake = FakeRunner()
    assert jj.remove_folder(tmp_path, "obsolete", config=tmp_path / "settings.toml", run=fake) is None
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "obsolete"], tmp_path),
    ]


def test_remove_failure_reports_command_exit_and_stderr(jj, tmp_path):
    fake = FakeRunner(fail_command=["workspace", "remove", "obsolete"])
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, "obsolete", config=tmp_path / "settings.toml", run=fake)
    assert "workspace remove" in str(error.value)
    assert "7" in str(error.value)
    assert "operation failed" in str(error.value)
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "obsolete"], tmp_path),
    ]


@pytest.mark.parametrize("operation", ["setup", "zone", "request", "remove"])
def test_operations_reject_old_jj_before_mutation(jj, tmp_path, operation):
    (tmp_path / ".jj").mkdir()
    fake = FakeRunner(version="jj 0.47.0\n")
    with pytest.raises(jj.JjError):
        if operation == "setup":
            jj.setup_repo(tmp_path, base="main", config=tmp_path / "settings.toml", run=fake)
        elif operation == "zone":
            jj.add_zone_folder(tmp_path, tmp_path / "folder", "name", "zone", ["src"], config=tmp_path / "settings.toml", run=fake)
        elif operation == "request":
            jj.add_request_folder(tmp_path, tmp_path / "zone-folder", tmp_path / "folder", "name", "zone", ["src"], config=tmp_path / "settings.toml", run=fake)
        else:
            jj.remove_folder(tmp_path, "name", config=tmp_path / "settings.toml", run=fake)
    version_cwd = fake.events[0][2]["cwd"]
    assert version_cwd == str(tmp_path)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], version_cwd)]


@pytest.mark.parametrize("fail", [False, True])
def test_default_lock_is_exclusive_and_released(jj, tmp_path, fail):
    (tmp_path / ".jj").mkdir()
    lock_path = tmp_path / ".jj" / "codeteam-folder-add.lock"
    folder = tmp_path / "folder"
    events = []
    fake = FakeRunner(fail_command=["sparse", "set", "--add", "src"] if fail else None, events=events)
    checked = []

    def run(argv, **kwargs):
        if argv[3] != "--version":
            with lock_path.open("a") as other:
                with pytest.raises(BlockingIOError):
                    fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            checked.append(argv[3:5])
        return fake(argv, **kwargs)

    if fail:
        with pytest.raises(jj.JjError):
            jj.add_zone_folder(tmp_path, folder, "name", "zone", ["src"], config=tmp_path / "settings.toml", run=run)
    else:
        assert jj.add_zone_folder(tmp_path, folder, "name", "zone", ["src"], config=tmp_path / "settings.toml", run=run) is None
    assert checked == [["workspace", "add"], ["sparse", "set"]]
    assert events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "add", str(folder), "--name", "name", "-r", "zone", "--sparse-patterns", "empty"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "sparse", "set", "--add", "src"], folder),
    ]
    with lock_path.open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(other.fileno(), fcntl.LOCK_UN)


@pytest.mark.parametrize("operation", ["version", "setup", "zone", "request", "remove"])
def test_config_is_required(jj, tmp_path, operation):
    fake = FakeRunner()
    with pytest.raises(TypeError):
        if operation == "version":
            jj.require_version(tmp_path, run=fake)
        elif operation == "setup":
            jj.setup_repo(tmp_path, base="main", run=fake)
        elif operation == "zone":
            jj.add_zone_folder(tmp_path, tmp_path / "folder", "name", "zone", ["src"], run=fake)
        elif operation == "request":
            jj.add_request_folder(tmp_path, tmp_path / "zone", tmp_path / "folder", "name", "zone", ["src"], run=fake)
        else:
            jj.remove_folder(tmp_path, "name", run=fake)
    assert fake.events == []


@pytest.mark.parametrize("operation", ["version", "setup", "zone", "request", "remove"])
@pytest.mark.parametrize("config_is_directory", [False, True])
def test_missing_config_refused_before_jj(jj, tmp_path, operation, config_is_directory):
    (tmp_path / ".jj").mkdir()
    config = tmp_path / "absent-config"
    if config_is_directory:
        config.mkdir()
    fake = FakeRunner()
    with pytest.raises(jj.JjError) as error:
        if operation == "version":
            jj.require_version(tmp_path, config=config, run=fake)
        elif operation == "setup":
            jj.setup_repo(tmp_path, config=config, base="main", run=fake)
        elif operation == "zone":
            jj.add_zone_folder(tmp_path, tmp_path / "folder", "name", "zone", ["src"], config=config, run=fake)
        elif operation == "request":
            jj.add_request_folder(tmp_path, tmp_path / "zone", tmp_path / "folder", "name", "zone", ["src"], config=config, run=fake)
        else:
            jj.remove_folder(tmp_path, "name", config=config, run=fake)
    assert "no jj config" in str(error.value)
    assert str(config) in str(error.value)
    assert fake.events == []


def test_write_config_writes_expected_toml_without_jj(jj, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("write_config started a process")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", auto_track=["zone/**", "share/*.py"]) is True
    assert tomllib.loads(path.read_text()) == {
        "user": {"name": "Alice", "email": "alice@example.invalid"},
        "snapshot": {"auto-update-stale": True, "auto-track": 'glob:"zone/**" | glob:"share/*.py"'},
        "merge-tools": {"union": {"program": "sh", "merge-args": ["-c", 'git merge-file -p --union "$0" "$1" "$2" > "$3"', "$left", "$base", "$right", "$output"], "merge-tool-edits-conflict-markers": False}},
    }


def test_write_config_empty_auto_track_and_idempotence(jj, tmp_path):
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid") is True
    first = path.read_text()
    assert tomllib.loads(first)["snapshot"] == {"auto-update-stale": True}
    assert jj.write_config(path, user_name="Alice", user_email="alice@example.invalid") is False
    assert path.read_text() == first


def test_write_config_rewrites_changed_email(jj, tmp_path):
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name="Alice", user_email="old@example.invalid") is True
    assert jj.write_config(path, user_name="Alice", user_email="new@example.invalid") is True
    assert tomllib.loads(path.read_text())["user"] == {"name": "Alice", "email": "new@example.invalid"}


def test_write_config_escapes_name_and_globs(jj, tmp_path):
    path = tmp_path / "written.toml"
    assert jj.write_config(path, user_name='Bo "B" \\x', user_email="b@example.invalid", auto_track=['a"b', "it's/**", r"c\d"]) is True
    parsed = tomllib.loads(path.read_text())
    assert parsed["user"] == {"name": 'Bo "B" \\x', "email": "b@example.invalid"}
    assert parsed["snapshot"] == {"auto-update-stale": True, "auto-track": 'glob:"a\\"b" | glob:"it\'s/**" | glob:"c\\\\d"'}


def test_import_does_not_start_processes(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("process started during import")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    module = load_jj("codeteam_jj_import_test")
    assert module.JJ == "/opt/homebrew/bin/jj"


@pytest.mark.parametrize("kind", ["zone", "request"])
def test_add_folder_empty_name_refused_before_calls(jj, tmp_path, kind):
    (tmp_path / ".jj").mkdir()
    events = []
    fake = FakeRunner(events=events)
    with pytest.raises(ValueError, match="^a folder name is required$"):
        if kind == "zone":
            jj.add_zone_folder(tmp_path, tmp_path / "folder", "", "zone-a", ["src"], config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
        else:
            jj.add_request_folder(tmp_path, tmp_path / "zone", tmp_path / "folder", "", "zone-a", ["src"], config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert events == []


def test_zit_lock_quoted_path_and_exit_on_exception(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    events = []
    with pytest.raises(RuntimeError, match="^body$"):
        with jj.zit_lock(tmp_path, "team/zone-a", lock=fake_lock(events)):
            events.append("body")
            raise RuntimeError("body")
    assert events == [("enter", tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock"), "body", ("exit", tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock")]


def test_zit_lock_default_exclusive_and_released(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    path = tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock"
    with jj.zit_lock(tmp_path, "team/zone-a"):
        with path.open("a") as other:
            with pytest.raises(BlockingIOError):
                fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    with path.open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(other.fileno(), fcntl.LOCK_UN)


@pytest.mark.parametrize("case", ["empty", "missing", "file"])
def test_zit_lock_rejects_invalid_input(jj, tmp_path, case):
    if case == "file":
        (tmp_path / ".jj").touch()
    events = []
    error = ValueError if case == "empty" else jj.JjError
    message = "a zone name is required" if case == "empty" else f"no jj repository at {tmp_path}"
    with pytest.raises(error) as caught:
        with jj.zit_lock(tmp_path, "" if case == "empty" else "zone-a", lock=fake_lock(events)):
            events.append("body")
    assert str(caught.value) == message
    assert events == []


def test_result_dataclasses_are_frozen_and_equal(jj):
    from dataclasses import FrozenInstanceError
    result = jj.JoinResult("conflicted", {"aaa111": ("a.py",)})
    assert result == jj.JoinResult(status="conflicted", conflicts={"aaa111": ("a.py",)})
    assert jj.Squash("change", "commit", True) == jj.Squash(change_id="change", commit_id="commit", conflicted=True)
    assert jj.MergeCheck(False, ("a.py",)) == jj.MergeCheck(clean=False, paths=("a.py",))
    with pytest.raises(FrozenInstanceError):
        result.status = "joined"
    with pytest.raises(FrozenInstanceError):
        jj.Squash("change", "commit", False).conflicted = True
    with pytest.raises(FrozenInstanceError):
        jj.MergeCheck(True, ()).clean = False


def jj_event(cwd, *args):
    return call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', *args], cwd)


def test_join_joined_moves_bookmark_under_lock(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "request"
    events = []
    fake = FakeRunner(events=events)
    assert jj.join(tmp_path, folder, "@-", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events)) == jj.JoinResult("joined", {})
    assert events == [
        jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "@-..zone-a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "zone-a..@-", "-T", 'if(conflict, commit_id ++ "\\n")'),
        jj_event(folder, "bookmark", "move", "zone-a", "--to", "@-"),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ]


@pytest.mark.parametrize("diverged,scan,expected", [
    ("c0ffee\n", "aaa111\nbbb222\n", "moved"),
    ("c0ffee\n", "", "moved"),
    ("", "aaa111\nbbb222\n", "conflicted"),
])
def test_join_scan_conflicts_and_rebase(jj, tmp_path, diverged, scan, expected):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "request"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "@-..zone-a", "-T", 'commit_id ++ "\\n"'): (0, diverged, ""),
        ("log", "--no-graph", "-r", "zone-a..@-", "-T", 'if(conflict, commit_id ++ "\\n")'): (0, scan, ""),
        ("resolve", "--list", "-r", "aaa111"): (0, "DECISIONS.md    2-sided conflict\nzone a/b c.py    3-sided conflict including 1 deletion\n", ""),
        ("resolve", "--list", "-r", "bbb222"): (0, "zone_a/a.py    2-sided conflict\n", ""),
    })
    conflicts = {"aaa111": ("DECISIONS.md", "zone a/b c.py"), "bbb222": ("zone_a/a.py",)} if scan else {}
    result = jj.join(tmp_path, folder, "@-", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert result == jj.JoinResult(expected, conflicts)
    assert list(result.conflicts) == (["aaa111", "bbb222"] if scan else [])
    expected_events = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"), jj_event(folder, "log", "--no-graph", "-r", "@-..zone-a", "-T", 'commit_id ++ "\\n"')]
    if diverged:
        expected_events.append(jj_event(folder, "rebase", "-b", "@-", "-o", "zone-a"))
    expected_events.append(jj_event(folder, "log", "--no-graph", "-r", "zone-a..@-", "-T", 'if(conflict, commit_id ++ "\\n")'))
    if scan:
        expected_events.extend([jj_event(folder, "resolve", "--list", "-r", "aaa111"), jj_event(folder, "resolve", "--list", "-r", "bbb222")])
    expected_events.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"))
    assert events == expected_events


def test_join_rebase_failure_releases_lock(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "request"
    events = []
    fake = FakeRunner(events=events, fail_command=["rebase", "-b", "@-", "-o", "zone-a"], responses={("log", "--no-graph", "-r", "@-..zone-a", "-T", 'commit_id ++ "\\n"'): (0, "c0ffee\n", "")})
    with pytest.raises(jj.JjError, match="operation failed"):
        jj.join(tmp_path, folder, "@-", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert events == [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"), jj_event(folder, "log", "--no-graph", "-r", "@-..zone-a", "-T", 'commit_id ++ "\\n"'), jj_event(folder, "rebase", "-b", "@-", "-o", "zone-a"), ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]


def test_join_rejects_unparseable_resolve_line(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    events = []
    fake = FakeRunner(events=events, responses={("log", "--no-graph", "-r", "zone-a..@-", "-T", 'if(conflict, commit_id ++ "\\n")'): (0, "aaa111\n", ""), ("resolve", "--list", "-r", "aaa111"): (0, "unrecognized output\n", "")})
    with pytest.raises(jj.JjError, match="unrecognized output"):
        jj.join(tmp_path, tmp_path / "request", "@-", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert events[-1] == ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")


@pytest.mark.parametrize("revision,zone,repo_case,message", [("", "zone-a", "dir", "a request revision is required"), ("@-", "", "dir", "a zone name is required"), ("@-", "zone-a", "missing", "no jj repository"), ("@-", "zone-a", "file", "no jj repository")])
def test_join_validation_before_calls(jj, tmp_path, revision, zone, repo_case, message):
    if repo_case == "dir":
        (tmp_path / ".jj").mkdir()
    if repo_case == "file":
        (tmp_path / ".jj").touch()
    events = []
    with pytest.raises(jj.JjError if message == "no jj repository" else ValueError) as caught:
        jj.join(tmp_path, tmp_path / "request", revision, zone, config=tmp_path / "settings.toml", run=FakeRunner(events=events), lock=fake_lock(events))
    assert str(caught.value) == (f"no jj repository at {tmp_path}" if message == "no jj repository" else message)
    assert events == []


@pytest.mark.parametrize("word,stale", [("clean", False), ("conflicted", False), ("clean", True)])
def test_squash_creates_commit_and_records_full_change(jj, tmp_path, word, stale):
    (tmp_path / ".jj").mkdir()
    state = tmp_path / ".jj" / "codeteam-squash-team%2Fzone-a"
    if stale:
        state.write_text("oldchange\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "origin..team/zone-a", "-T", 'commit_id ++ "\\n"'): (0, "c0ffee\n", ""),
        ("new", "origin", "--no-edit", "-m", "zone-a squash"): (0, "", "Created new commit wuoxstor 9c557ab6 (empty) zone-a squash\n"),
        ("log", "--no-graph", "-r", "wuoxstor", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'): (0, f"wuoxstorqmysrksmzztlsyskztssszqq 9c557ab6 {word}\n", ""),
    })
    assert jj.squash(tmp_path, folder, "origin", "team/zone-a", "zone-a squash", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events)) == jj.Squash("wuoxstorqmysrksmzztlsyskztssszqq", "9c557ab6", word == "conflicted")
    assert state.read_text() == "wuoxstorqmysrksmzztlsyskztssszqq\n"
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock")]
    if stale:
        expected.append(jj_event(folder, "log", "--no-graph", "-r", "present(oldchange) ~ ::origin", "-T", 'change_id ++ "\\n"'))
    expected.extend([
        jj_event(folder, "log", "--no-graph", "-r", "origin..team/zone-a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "new", "origin", "--no-edit", "-m", "zone-a squash"),
        jj_event(folder, "squash", "--from", "origin..team/zone-a", "--into", "wuoxstor", "-u"),
        jj_event(folder, "log", "--no-graph", "-r", "wuoxstor", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'),
        jj_event(folder, "bookmark", "set", "team/zone-a", "-r", "wuoxstor"),
        jj_event(folder, "new", "wuoxstor"),
        ("exit", tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock"),
    ])
    assert events == expected


def test_squash_refuses_outstanding_change(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    state = tmp_path / ".jj" / "codeteam-squash-zone-a"
    state.write_text("wuoxstorqmysrksmzztlsyskztssszqq\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={("log", "--no-graph", "-r", "present(wuoxstorqmysrksmzztlsyskztssszqq) ~ ::origin", "-T", 'change_id ++ "\\n"'): (0, "wuoxstorqmysrksmzztlsyskztssszqq\n", "")})
    with pytest.raises(jj.JjError) as caught:
        jj.squash(tmp_path, folder, "origin", "zone-a", "squash", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert str(caught.value) == "zone zone-a already has a squash out: wuoxstorqmysrksmzztlsyskztssszqq"
    assert state.read_text() == "wuoxstorqmysrksmzztlsyskztssszqq\n"
    assert events == [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"), jj_event(folder, "log", "--no-graph", "-r", "present(wuoxstorqmysrksmzztlsyskztssszqq) ~ ::origin", "-T", 'change_id ++ "\\n"'), ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]


def test_squash_nothing_to_squash(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    events = []
    folder = tmp_path / "zone"
    with pytest.raises(jj.JjError) as caught:
        jj.squash(tmp_path, folder, "origin", "zone-a", "squash", config=tmp_path / "settings.toml", run=FakeRunner(events=events), lock=fake_lock(events))
    assert str(caught.value) == "zone zone-a has nothing to squash since origin"
    assert events == [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"), jj_event(folder, "log", "--no-graph", "-r", "origin..zone-a", "-T", 'commit_id ++ "\\n"'), ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]


@pytest.mark.parametrize("case", ["squash-fails", "unreadable-new"])
def test_squash_failure_abandons_only_known_commit(jj, tmp_path, case):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, fail_command=["squash", "--from", "origin..zone-a", "--into", "wuoxstor", "-u"] if case == "squash-fails" else None, responses={
        ("log", "--no-graph", "-r", "origin..zone-a", "-T", 'commit_id ++ "\\n"'): (0, "c0ffee\n", ""),
        ("new", "origin", "--no-edit", "-m", "squash"): (0, "", "Created new commit wuoxstor 9c557ab6 (empty) squash\n" if case == "squash-fails" else "unreadable\n"),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.squash(tmp_path, folder, "origin", "zone-a", "squash", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    if case == "unreadable-new":
        assert "it was left in place" in str(caught.value)
        assert "unreadable" in str(caught.value)
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"), jj_event(folder, "log", "--no-graph", "-r", "origin..zone-a", "-T", 'commit_id ++ "\\n"'), jj_event(folder, "new", "origin", "--no-edit", "-m", "squash")]
    if case == "squash-fails":
        expected.extend([jj_event(folder, "squash", "--from", "origin..zone-a", "--into", "wuoxstor", "-u"), jj_event(folder, "abandon", "wuoxstor")])
    expected.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"))
    assert events == expected
    assert not (tmp_path / ".jj" / "codeteam-squash-zone-a").exists()


def test_squash_reads_created_line_from_stdout(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "origin..zone-a", "-T", 'commit_id ++ "\\n"'): (0, "c0ffee\n", ""),
        ("new", "origin", "--no-edit", "-m", "squash"): (0, "Created new commit wuoxstor 9c557ab6 (empty) squash\n", ""),
        ("log", "--no-graph", "-r", "wuoxstor", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "wuoxstorfull 9c557ab6 clean\n", ""),
    })
    assert jj.squash(tmp_path, folder, "origin", "zone-a", "squash", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events)) == jj.Squash("wuoxstorfull", "9c557ab6", False)
    assert jj_event(folder, "squash", "--from", "origin..zone-a", "--into", "wuoxstor", "-u") in events


def test_squash_unreadable_read_back_leaves_zone_and_record(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "zone"
    events = []
    read_back = ("log", "--no-graph", "-r", "wuoxstor", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"')
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "origin..zone-a", "-T", 'commit_id ++ "\\n"'): (0, "c0ffee\n", ""),
        ("new", "origin", "--no-edit", "-m", "squash"): (0, "", "Created new commit wuoxstor 9c557ab6 (empty) squash\n"),
        read_back: (0, "wuoxstorfull 9c557ab6\n", ""),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.squash(tmp_path, folder, "origin", "zone-a", "squash", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert str(caught.value) == "cannot read the squash from 'wuoxstorfull 9c557ab6\\n'; the zone's changes were left in wuoxstor"
    assert events[-2:] == [jj_event(folder, *read_back), ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]
    assert not (tmp_path / ".jj" / "codeteam-squash-zone-a").exists()


@pytest.mark.parametrize("origin,zone,message,repo_case,error", [("", "zone-a", "squash", "dir", "an origin revision is required"), ("origin", "", "squash", "dir", "a zone name is required"), ("origin", "zone-a", "", "dir", "a squash message is required"), ("origin", "zone-a", "squash", "missing", "no jj repository"), ("origin", "zone-a", "squash", "file", "no jj repository")])
def test_squash_validation_before_calls(jj, tmp_path, origin, zone, message, repo_case, error):
    if repo_case == "dir":
        (tmp_path / ".jj").mkdir()
    if repo_case == "file":
        (tmp_path / ".jj").touch()
    events = []
    with pytest.raises(jj.JjError if error == "no jj repository" else ValueError) as caught:
        jj.squash(tmp_path, tmp_path / "zone", origin, zone, message, config=tmp_path / "settings.toml", run=FakeRunner(events=events), lock=fake_lock(events))
    assert str(caught.value) == (f"no jj repository at {tmp_path}" if error == "no jj repository" else error)
    assert events == []


@pytest.mark.parametrize("approved,command", [(None, ("show", "change")), ("approved", ("interdiff", "--from", "approved", "--to", "change"))])
def test_show_returns_unchanged_output(jj, tmp_path, approved, command):
    fake = FakeRunner(responses={command: (0, "diff\n\n", "")})
    assert jj.show(tmp_path, "change", approved=approved, config=tmp_path / "settings.toml", run=fake) == "diff\n\n"
    assert fake.events == [jj_event(tmp_path, "--version"), jj_event(tmp_path, *command)]


def test_show_rejects_empty_change_before_calls(jj, tmp_path):
    fake = FakeRunner()
    with pytest.raises(ValueError, match="^a change ID is required$"):
        jj.show(tmp_path, "", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == []


@pytest.mark.parametrize("output,expected", [("", True), (" \n\t", True), ("diff\n", False)])
def test_unchanged_since_only_blank_interdiff(jj, tmp_path, output, expected):
    fake = FakeRunner(responses={("interdiff", "--from", "approved", "--to", "change"): (0, output, "")})
    assert jj.unchanged_since(tmp_path, "change", "approved", config=tmp_path / "settings.toml", run=fake) is expected
    assert fake.events == [jj_event(tmp_path, "--version"), jj_event(tmp_path, "interdiff", "--from", "approved", "--to", "change")]


@pytest.mark.parametrize("change,approved,message", [("", "approved", "a change ID is required"), ("change", "", "an approved commit ID is required")])
def test_unchanged_since_validation_before_calls(jj, tmp_path, change, approved, message):
    fake = FakeRunner()
    with pytest.raises(ValueError) as caught:
        jj.unchanged_since(tmp_path, change, approved, config=tmp_path / "settings.toml", run=fake)
    assert str(caught.value) == message
    assert fake.events == []


@pytest.mark.parametrize("status", ["clean", "conflicted", "invalid", "log-fails"])
def test_would_merge_always_abandons_and_never_moves_bookmark(jj, tmp_path, status):
    fake = FakeRunner(fail_command=["log", "--no-graph", "-r", "vsmvyqlr", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'] if status == "log-fails" else None, responses={
        ("new", "integration", "squash", "--no-edit", "-m", "land zone-b"): (0, "", "Created new commit vsmvyqlr c4964b69 (conflict) (empty) land zone-b\n"),
        ("log", "--no-graph", "-r", "vsmvyqlr", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'): (0, status + "\n", ""),
        ("resolve", "--list", "-r", "vsmvyqlr"): (0, "DECISIONS.md    2-sided conflict\nzone a/b c.py    3-sided conflict including 1 deletion\n", ""),
    })
    if status in ("invalid", "log-fails"):
        with pytest.raises(jj.JjError):
            jj.would_merge(tmp_path, "integration", "squash", "land zone-b", config=tmp_path / "settings.toml", run=fake)
    else:
        assert jj.would_merge(tmp_path, "integration", "squash", "land zone-b", config=tmp_path / "settings.toml", run=fake) == (jj.MergeCheck(True, ()) if status == "clean" else jj.MergeCheck(False, ("DECISIONS.md", "zone a/b c.py")))
    expected = [jj_event(tmp_path, "--version"), jj_event(tmp_path, "new", "integration", "squash", "--no-edit", "-m", "land zone-b"), jj_event(tmp_path, "log", "--no-graph", "-r", "vsmvyqlr", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"')]
    if status == "conflicted":
        expected.append(jj_event(tmp_path, "resolve", "--list", "-r", "vsmvyqlr"))
    expected.append(jj_event(tmp_path, "abandon", "vsmvyqlr"))
    assert fake.events == expected
    assert all("bookmark" not in event[1][3:] for event in fake.events)


def test_would_merge_unreadable_new_does_not_abandon(jj, tmp_path):
    fake = FakeRunner(responses={("new", "integration", "squash", "--no-edit", "-m", "land"): (0, "", "odd output naming vsmvyqlr\n")})
    with pytest.raises(jj.JjError) as caught:
        jj.would_merge(tmp_path, "integration", "squash", "land", config=tmp_path / "settings.toml", run=fake)
    assert "it was left in place" in str(caught.value)
    assert "odd output naming vsmvyqlr" in str(caught.value)
    assert fake.events == [jj_event(tmp_path, "--version"), jj_event(tmp_path, "new", "integration", "squash", "--no-edit", "-m", "land")]


def test_would_merge_reads_created_line_from_stdout(jj, tmp_path):
    fake = FakeRunner(responses={
        ("new", "integration", "squash", "--no-edit", "-m", "land"): (0, "Created new commit vsmvyqlr c4964b69 land\n", ""),
        ("log", "--no-graph", "-r", "vsmvyqlr", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "clean\n", ""),
    })
    assert jj.would_merge(tmp_path, "integration", "squash", "land", config=tmp_path / "settings.toml", run=fake) == jj.MergeCheck(True, ())
    assert fake.events[-1] == jj_event(tmp_path, "abandon", "vsmvyqlr")


@pytest.mark.parametrize("integration,squash,message,error", [("", "squash", "land", "an integration revision is required"), ("integration", "", "land", "a squash revision is required"), ("integration", "squash", "", "a merge message is required")])
def test_would_merge_validation_before_calls(jj, tmp_path, integration, squash, message, error):
    fake = FakeRunner()
    with pytest.raises(ValueError) as caught:
        jj.would_merge(tmp_path, integration, squash, message, config=tmp_path / "settings.toml", run=fake)
    assert str(caught.value) == error
    assert fake.events == []


def test_new_happy_paths_are_noninteractive(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "origin..zone-a", "-T", 'commit_id ++ "\\n"'): (0, "c0ffee\n", ""),
        ("new", "origin", "--no-edit", "-m", "squash"): (0, "", "Created new commit wuoxstor 9c557ab6 (empty) squash\n"),
        ("log", "--no-graph", "-r", "wuoxstor", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "fullchange fullcommit clean\n", ""),
        ("new", "integration", "squash", "--no-edit", "-m", "land"): (0, "", "Created new commit vsmvyqlr c4964b69 (conflict) land\n"),
        ("log", "--no-graph", "-r", "vsmvyqlr", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "conflicted\n", ""),
        ("resolve", "--list", "-r", "vsmvyqlr"): (0, "a.py    2-sided conflict\n", ""),
    })
    with jj.zit_lock(tmp_path, "zone-a", lock=fake_lock(events)):
        pass
    assert jj.join(tmp_path, tmp_path, "@-", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events)) == jj.JoinResult("joined", {})
    assert jj.squash(tmp_path, tmp_path, "origin", "zone-a", "squash", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events)) == jj.Squash("fullchange", "fullcommit", False)
    assert jj.show(tmp_path, "change", config=tmp_path / "settings.toml", run=fake) == ""
    assert jj.unchanged_since(tmp_path, "change", "approved", config=tmp_path / "settings.toml", run=fake) is True
    assert jj.would_merge(tmp_path, "integration", "squash", "land", config=tmp_path / "settings.toml", run=fake) == jj.MergeCheck(False, ("a.py",))
    for event in events:
        if event[0] == "run":
            args = event[1][3:]
            assert all(arg not in args for arg in ("-i", "--interactive", "--tool", "config"))
            if args[0] == "resolve":
                assert "--list" in args
