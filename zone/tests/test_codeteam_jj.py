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
    def __init__(self, version="jj 0.47.1\n", fail_command=None, events=None):
        self.version = version
        self.fail_command = fail_command
        self.events = events if events is not None else []

    def __call__(self, argv, **kwargs):
        self.events.append(("run", list(argv), kwargs))
        assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", "ui.editor=false"]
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
        return SimpleNamespace(returncode=0, stdout=self.version if argv[3:] == ["--version"] else "", stderr="")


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
    assert jj.NO_EDITOR == ("--config", "ui.editor=false")
    assert jj.LOCK_NAME == "codeteam-folder-add.lock"
    assert issubclass(jj.JjError, Exception)


@pytest.mark.parametrize("output,expected", [
    ("jj 0.47.1\n", (0, 47, 1)),
    ("jj 0.48.0-abc123\n", (0, 48, 0)),
    ("jj 0.100.0\n", (0, 100, 0)),
])
def test_require_version_parses_numeric_versions(jj, tmp_path, output, expected):
    fake = FakeRunner(version=output)
    assert jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake) == expected
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path)]


@pytest.mark.parametrize("version", ["0.47.0", "0.46.9"])
def test_require_version_rejects_old_version_with_diagnostic(jj, tmp_path, version):
    fake = FakeRunner(version=f"jj {version}\n")
    with pytest.raises(jj.JjError) as error:
        jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake)
    assert version in str(error.value)
    assert "0.47.1" in str(error.value)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path)]


def test_require_version_rejects_unparseable_output(jj, tmp_path):
    fake = FakeRunner(version="garbage")
    with pytest.raises(jj.JjError):
        jj.require_version(tmp_path, config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path)]


def test_missing_binary_becomes_jj_error(jj, tmp_path):
    def missing(argv, **kwargs):
        assert argv == ["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"]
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
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path)]


def test_setup_initializes_and_tracks_default_remote(jj, tmp_path):
    fake = FakeRunner()
    assert jj.setup_repo(tmp_path, base="main", config=tmp_path / "settings.toml", run=fake) is True
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "git", "init", "--colocate"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "bookmark", "track", "main@origin"], tmp_path),
    ]


def test_setup_existing_repo_tracks_custom_remote_without_init(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    fake = FakeRunner()
    assert jj.setup_repo(tmp_path, base="trunk", remote="upstream", config=tmp_path / "settings.toml", run=fake) is False
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "bookmark", "track", "trunk@upstream"], tmp_path),
    ]


def test_setup_treats_jj_file_as_not_a_directory(jj, tmp_path):
    (tmp_path / ".jj").touch()
    fake = FakeRunner()
    assert jj.setup_repo(tmp_path, base="main", config=tmp_path / "settings.toml", run=fake) is True
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "git", "init", "--colocate"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "bookmark", "track", "main@origin"], tmp_path),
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
        assert version_cwd in (str(tmp_path), str(zone_folder))
        workspace_cwd = zone_folder
    assert result is None
    assert events == [
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], version_cwd),
        ("enter", tmp_path / ".jj" / "codeteam-folder-add.lock"),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "workspace", "add", str(folder), "--name", "new-name", "-r", "zone-bookmark", "--sparse-patterns", "empty"], workspace_cwd),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "sparse", "set", "--add", "src", "--add", "docs"], folder),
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
    assert version_cwd in ((str(tmp_path),) if kind == "zone" else (str(tmp_path), str(zone_folder)))
    expected = [
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], version_cwd),
        ("enter", tmp_path / ".jj" / "codeteam-folder-add.lock"),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "workspace", "add", str(folder), "--name", "name", "-r", "zone", "--sparse-patterns", "empty"], tmp_path if kind == "zone" else zone_folder),
    ]
    if failed == "sparse":
        expected.append(call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "sparse", "set", "--add", "src"], folder))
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
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "workspace", "remove", "obsolete"], tmp_path),
    ]


def test_remove_failure_reports_command_exit_and_stderr(jj, tmp_path):
    fake = FakeRunner(fail_command=["workspace", "remove", "obsolete"])
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, "obsolete", config=tmp_path / "settings.toml", run=fake)
    assert "workspace remove" in str(error.value)
    assert "7" in str(error.value)
    assert "operation failed" in str(error.value)
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "workspace", "remove", "obsolete"], tmp_path),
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
    assert version_cwd in ((str(tmp_path), str(tmp_path / "zone-folder")) if operation == "request" else (str(tmp_path),))
    assert fake.events == [call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], version_cwd)]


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
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "workspace", "add", str(folder), "--name", "name", "-r", "zone", "--sparse-patterns", "empty"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", "ui.editor=false", "sparse", "set", "--add", "src"], folder),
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
