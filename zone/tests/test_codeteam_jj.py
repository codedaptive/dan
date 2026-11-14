import importlib.machinery
import importlib.util
from contextlib import contextmanager
from pathlib import Path
import os
import subprocess
import sys
import tomllib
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


class TestConfigText:
    @pytest.fixture(autouse=True)
    def configured_environment(self):
        pass

    def test_full_text(self, jj):
        assert jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="main") == (
            '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
            '[snapshot]\nauto-update-stale = true\n\n'
            '[ui]\neditor = "sh -c \'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1\'"\n\n'
            '[revset-aliases]\n"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\\"main\\") | remote_bookmarks(exact:\\"main\\")"\n\n'
            '[merge-tools.union]\nprogram = "sh"\n'
            'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
            'merge-tool-edits-conflict-markers = false\n'
        )

    def test_alias_exact_line_for_slash_and_dot(self, jj):
        text = jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="develop/1.1.x")
        assert r'"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\"develop/1.1.x\") | remote_bookmarks(exact:\"develop/1.1.x\")"' in text.splitlines()
        assert tomllib.loads(text)["revset-aliases"]["immutable_heads()"] == (
            r'present(trunk()) | tags() | bookmarks(exact:"develop/1.1.x") | remote_bookmarks(exact:"develop/1.1.x")'
        )

    @pytest.mark.parametrize("base,expected", [
        ('a"b\\c', r'present(trunk()) | tags() | bookmarks(exact:"a\"b\\c") | remote_bookmarks(exact:"a\"b\\c")'),
        ("x\ty", r'present(trunk()) | tags() | bookmarks(exact:"x\x09y") | remote_bookmarks(exact:"x\x09y")'),
        ("x\x00\x1f\x7fy", r'present(trunk()) | tags() | bookmarks(exact:"x\x00\x1f\x7fy") | remote_bookmarks(exact:"x\x00\x1f\x7fy")'),
    ])
    def test_revset_string_escaping(self, jj, base, expected):
        text = jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark=base)
        assert tomllib.loads(text)["revset-aliases"]["immutable_heads()"] == expected

    def test_same_arguments_produce_same_text(self, jj):
        first = jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="main", auto_track=("zone/**",))
        second = jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="main", auto_track=("zone/**",))
        assert first == second

    def test_different_base_changes_only_alias_line(self, jj):
        main = jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="main")
        develop = jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="develop/1.1.x")
        assert main.replace(
            r'"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\"main\") | remote_bookmarks(exact:\"main\")"',
            r'"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\"develop/1.1.x\") | remote_bookmarks(exact:\"develop/1.1.x\")"',
        ) == develop
        assert main != develop

    def test_empty_base_rejected(self, jj):
        with pytest.raises(ValueError, match="base bookmark"):
            jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="")

    def test_base_is_required(self, jj):
        with pytest.raises(TypeError, match="base_bookmark"):
            jj.config_text(user_name="Alice", user_email="alice@example.invalid")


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


def test_constants(jj):
    assert jj.JJ == "/opt/homebrew/bin/jj"
    assert jj.MIN_VERSION == (0, 47, 1)
    assert jj.NO_EDITOR == ("--config", 'ui.editor="false"')
    assert jj.LOCK_NAME == "codeteam-folder-add.lock"
    assert jj.CONFIG_HOME == "jj-config-home"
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


def test_remove_folder_gone_forgets_and_removes_git_worktree(jj, tmp_path):
    folder = tmp_path / "gone"
    fake = FakeRunner(responses={
        ("workspace", "remove", "gone"): (1, "", "Error: Cannot access workspace 'gone' directory\nCaused by: No such file or directory (os error 2)\nHint: Use `jj workspace forget` to stop tracking a workspace without deleting files.\n"),
        ("workspace", "root", "--name", "gone"): (0, f"{folder}\n", f"Warning: Cannot access workspace path: {folder}\n"),
    })
    try:
        result = jj.remove_folder(tmp_path, "gone", config=tmp_path / "settings.toml", run=fake)
    except jj.JjError as error:
        assert False, f"gone folder should be forgotten: {error}"
    assert result is None
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "root", "--name", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "forget", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/git", "worktree", "remove", str(folder)], tmp_path),
    ]


def test_remove_folder_access_error_existing_root_preserves_remove_error(jj, tmp_path):
    (tmp_path / "present").mkdir()
    fake = FakeRunner(responses={
        ("workspace", "remove", "gone"): (1, "", "Error: Cannot access workspace 'gone' directory\nCaused by: No such file or directory (os error 2)\nHint: Use `jj workspace forget` to stop tracking a workspace without deleting files.\n"),
        ("workspace", "root", "--name", "gone"): (0, "present\n", ""),
    })
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, "gone", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "root", "--name", "gone"], tmp_path),
    ]
    assert "workspace remove" in str(error.value)
    assert "Cannot access workspace" in str(error.value)


def test_remove_folder_access_error_root_lookup_failure_preserves_remove_error(jj, tmp_path):
    fake = FakeRunner(responses={
        ("workspace", "remove", "nosuch"): (1, "", "Error: Cannot access workspace 'gone' directory\nCaused by: No such file or directory (os error 2)\nHint: Use `jj workspace forget` to stop tracking a workspace without deleting files.\n"),
        ("workspace", "root", "--name", "nosuch"): (1, "", "Error: No such workspace: nosuch\n"),
    })
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, "nosuch", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "nosuch"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "root", "--name", "nosuch"], tmp_path),
    ]
    assert "workspace remove" in str(error.value)
    assert "Cannot access workspace" in str(error.value)


def test_remove_folder_access_error_empty_root_preserves_remove_error(jj, tmp_path):
    fake = FakeRunner(responses={
        ("workspace", "remove", "gone"): (1, "", "Error: Cannot access workspace 'gone' directory\nCaused by: No such file or directory (os error 2)\nHint: Use `jj workspace forget` to stop tracking a workspace without deleting files.\n"),
        ("workspace", "root", "--name", "gone"): (0, " \n", ""),
    })
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, "gone", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "root", "--name", "gone"], tmp_path),
    ]
    assert "workspace remove" in str(error.value)
    assert "Cannot access workspace" in str(error.value)


def test_remove_folder_gone_forget_failure_stops_before_git(jj, tmp_path):
    folder = tmp_path / "gone"
    fake = FakeRunner(fail_command=["workspace", "forget", "gone"], responses={
        ("workspace", "remove", "gone"): (1, "", "Error: Cannot access workspace 'gone' directory\nCaused by: No such file or directory (os error 2)\nHint: Use `jj workspace forget` to stop tracking a workspace without deleting files.\n"),
        ("workspace", "root", "--name", "gone"): (0, f"{folder}\n", f"Warning: Cannot access workspace path: {folder}\n"),
    })
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, "gone", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "root", "--name", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "forget", "gone"], tmp_path),
    ]
    assert "workspace forget" in str(error.value)


def test_remove_folder_gone_git_failure_reports_forgotten_workspace(jj, tmp_path):
    folder = tmp_path / "gone"
    fake = FakeRunner(fail_command=["worktree", "remove", str(folder)], responses={
        ("workspace", "remove", "gone"): (1, "", "Error: Cannot access workspace 'gone' directory\nCaused by: No such file or directory (os error 2)\nHint: Use `jj workspace forget` to stop tracking a workspace without deleting files.\n"),
        ("workspace", "root", "--name", "gone"): (0, f"{folder}\n", f"Warning: Cannot access workspace path: {folder}\n"),
    })
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, "gone", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--version"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "remove", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "root", "--name", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "workspace", "forget", "gone"], tmp_path),
        call_event(["/opt/homebrew/bin/git", "worktree", "remove", str(folder)], tmp_path),
    ]
    assert "gone" in str(error.value)
    assert "forgot" in str(error.value)
    assert "worktree remove" in str(error.value)
    assert "operation failed" in str(error.value)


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


@pytest.fixture
def public_call_events(jj, monkeypatch):
    events = []
    monkeypatch.setattr(jj, "_exclusive", fake_lock(events))

    def no_flock(*args):
        raise AssertionError("public call attempted a real flock")

    monkeypatch.setattr(jj.fcntl, "flock", no_flock)
    return events


@pytest.mark.parametrize("origin,zone,repo_case,message", [
    ("", "", "missing", "an origin revision is required"),
    ("origin", "", "missing", "a zone name is required"),
])
def test_squash_out_validation_before_calls(jj, tmp_path, public_call_events, origin, zone, repo_case, message):
    with pytest.raises(jj.JjError if message == "no jj repository" else ValueError) as error:
        jj.squash_out(tmp_path, tmp_path / "zone", origin, zone, config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events))
    assert str(error.value) == (f"no jj repository at {tmp_path}" if message == "no jj repository" else message)
    assert public_call_events == []


def test_resolve_revision_requires_revision(jj, tmp_path, public_call_events):
    with pytest.raises(ValueError) as error:
        jj.resolve_revision(tmp_path, "", config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events))
    assert str(error.value) == "a revision is required"
    assert public_call_events == []


def test_put_folder_on_requires_revision(jj, tmp_path, public_call_events):
    with pytest.raises(ValueError) as error:
        jj.put_folder_on(tmp_path, "", config=tmp_path / "settings.toml", run=FakeRunner(events=public_call_events))
    assert str(error.value) == "a revision is required"
    assert public_call_events == []


@pytest.mark.parametrize("operation,message", [
    ("squash_out", "squash_out() missing 1 required keyword-only argument: 'config'"),
    ("resolve_revision", "resolve_revision() missing 1 required keyword-only argument: 'config'"),
    ("put_folder_on", "put_folder_on() missing 1 required keyword-only argument: 'config'"),
])
def test_public_calls_require_keyword_config(jj, tmp_path, public_call_events, operation, message):
    fake = FakeRunner(events=public_call_events)
    with pytest.raises(TypeError) as error:
        if operation == "squash_out":
            jj.squash_out(tmp_path, tmp_path / "zone", "origin", "zone-a", run=fake)
        elif operation == "resolve_revision":
            jj.resolve_revision(tmp_path, "revision", run=fake)
        else:
            jj.put_folder_on(tmp_path, "revision", run=fake)
    assert str(error.value) == message
    assert public_call_events == []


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


def test_folders_open_is_jj_error(jj):
    assert issubclass(jj.FoldersOpen, jj.JjError)


@pytest.mark.parametrize("output,folders,message,stale", [
    ("WO-a-1\n", ("WO-a-1",), "zone team/zone-a has folders open on the commits it would rewrite: WO-a-1; it waits until they have joined and zit has passed", False),
    ("WO-a-1\n\nWO-a-2\nWO-a-1\n", ("WO-a-1", "WO-a-2"), "zone team/zone-a has folders open on the commits it would rewrite: WO-a-1, WO-a-2; it waits until they have joined and zit has passed", False),
    ("  WO-a-1  \n \t\n WO-a-2\t\nWO-a-1\n", ("WO-a-1", "WO-a-2"), "zone team/zone-a has folders open on the commits it would rewrite: WO-a-1, WO-a-2; it waits until they have joined and zit has passed", True),
], ids=["one", "duplicate-and-blank", "stripped-and-stale-record"])
def test_squash_refuses_open_folders(jj, tmp_path, output, folders, message, stale):
    (tmp_path / ".jj").mkdir()
    state = tmp_path / ".jj" / "codeteam-squash-team%2Fzone-a"
    if stale:
        state.write_text("oldchange\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "origin..team/zone-a", "-T", 'commit_id ++ "\\n"'): (0, "c0ffee\n", ""),
        ("log", "--no-graph", "-r", "roots(origin..team/zone-a):: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'): (0, output, ""),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.squash(tmp_path, folder, "origin", "team/zone-a", "squash", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert isinstance(caught.value, jj.FoldersOpen)
    assert caught.value.folders == folders
    assert str(caught.value) == message
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock")]
    if stale:
        expected.append(jj_event(folder, "log", "--no-graph", "-r", "present(oldchange) ~ ::origin", "-T", 'change_id ++ "\\n"'))
    expected.extend([
        jj_event(folder, "log", "--no-graph", "-r", "origin..team/zone-a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "roots(origin..team/zone-a):: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-team%2Fzone-a.lock"),
    ])
    assert events == expected
    if stale:
        assert state.read_text() == "oldchange\n"
    else:
        assert not state.exists()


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
        jj_event(folder, "log", "--no-graph", "-r", "roots(origin..team/zone-a):: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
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
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"), jj_event(folder, "log", "--no-graph", "-r", "origin..zone-a", "-T", 'commit_id ++ "\\n"'), jj_event(folder, "log", "--no-graph", "-r", "roots(origin..zone-a):: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'), jj_event(folder, "new", "origin", "--no-edit", "-m", "squash")]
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


def git_event(cwd, *args):
    return call_event(["/opt/homebrew/bin/git", *args], cwd)


def test_land_publish_union_empty(jj, tmp_path):
    fake = FakeRunner()
    assert jj.GIT == "/opt/homebrew/bin/git"
    assert jj.union_paths(tmp_path, [], config=tmp_path / "settings.toml", run=fake) == ()
    assert fake.events == []


def test_land_publish_union_order(jj, tmp_path):
    fake = FakeRunner(responses={
        ("check-attr", "-z", "merge", "--", "sub dir/x_CHANGELOG.md", "DECISIONS.md", "shared.txt"):
            (0, "sub dir/x_CHANGELOG.md\0merge\0union\0DECISIONS.md\0merge\0union\0shared.txt\0merge\0unspecified\0", ""),
    })
    assert jj.union_paths(tmp_path, ["sub dir/x_CHANGELOG.md", "DECISIONS.md", "shared.txt"], config=tmp_path / "settings.toml", run=fake) == ("sub dir/x_CHANGELOG.md", "DECISIONS.md")
    assert fake.events == [git_event(tmp_path, "check-attr", "-z", "merge", "--", "sub dir/x_CHANGELOG.md", "DECISIONS.md", "shared.txt")]


@pytest.mark.parametrize("output", ["DECISIONS.md\0merge\0", "DECISIONS.md\0other\0union\0", "DECISIONS.md\0merge\0union"])
def test_land_publish_union_unreadable(jj, tmp_path, output):
    fake = FakeRunner(responses={("check-attr", "-z", "merge", "--", "DECISIONS.md"): (0, output, "")})
    with pytest.raises(jj.JjError):
        jj.union_paths(tmp_path, ["DECISIONS.md"], config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [git_event(tmp_path, "check-attr", "-z", "merge", "--", "DECISIONS.md")]


def test_land_publish_union_missing_config(jj, tmp_path):
    fake = FakeRunner()
    missing = tmp_path / "missing.toml"
    with pytest.raises(jj.JjError) as caught:
        jj.union_paths(tmp_path, ["DECISIONS.md"], config=missing, run=fake)
    assert str(caught.value) == f"no jj config at {missing}"
    assert fake.events == []


def test_land_publish_union_missing_git(jj, tmp_path):
    events = []

    def missing(argv, **kwargs):
        events.append(("run", argv, kwargs))
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError) as caught:
        jj.union_paths(tmp_path, ["DECISIONS.md"], config=tmp_path / "settings.toml", run=missing)
    assert str(caught.value) == "/opt/homebrew/bin/git not found"
    assert events == [git_event(tmp_path, "check-attr", "-z", "merge", "--", "DECISIONS.md")]


def test_land_publish_union_git_failure(jj, tmp_path):
    fake = FakeRunner(fail_command=["check-attr", "-z", "merge", "--", "DECISIONS.md"])
    with pytest.raises(jj.JjError) as caught:
        jj.union_paths(tmp_path, ["DECISIONS.md"], config=tmp_path / "settings.toml", run=fake)
    assert str(caught.value) == "git check-attr -z exited 7: operation failed"
    assert fake.events == [git_event(tmp_path, "check-attr", "-z", "merge", "--", "DECISIONS.md")]


def test_rework_refuses_open_folder(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    record = tmp_path / ".jj" / "codeteam-squash-zone%2Fa"
    record.write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'): (0, "01c62237\n", ""),
        ("log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'): (0, "WO-a-1\n", ""),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone/a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    assert isinstance(caught.value, jj.FoldersOpen)
    assert caught.value.folders == ("WO-a-1",)
    assert str(caught.value) == "zone zone/a has folders open on the commits it would rewrite: WO-a-1; it waits until they have joined and zit has passed"
    assert events == [
        jj_event(folder, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
    ]
    assert record.read_text() == "nxrrlxty\n"


@pytest.mark.parametrize("parent", ["nxrrlxty", "other"])
def test_land_publish_rework_folds(jj, tmp_path, parent):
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
    assert jj.rework(tmp_path, folder, "main", "zone/a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events)) == jj.Squash("nxrrlxty", "3c3883ea", False)
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        jj_event(folder, "squash", "--from", "nxrrlxty..zone/a", "--into", "nxrrlxty", "-u"),
        jj_event(folder, "bookmark", "set", "zone/a", "-r", "nxrrlxty"),
        jj_event(folder, "log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"')]
    if parent == "other":
        expected.append(jj_event(folder, "new", "nxrrlxty"))
    expected.extend([jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'), ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock")])
    assert events == expected
    assert record.read_text() == "nxrrlxty\n"


@pytest.mark.parametrize("case", ["missing", "empty", "published", "nothing"])
def test_land_publish_rework_refusals(jj, tmp_path, case):
    (tmp_path / ".jj").mkdir()
    record = tmp_path / ".jj" / "codeteam-squash-zone-a"
    if case != "missing":
        record.write_text("" if case == "empty" else "nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    fake = FakeRunner(events=events, responses={("log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'): (0, "nxrrlxty\n" if case == "nothing" else "", "")})
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", config=tmp_path / "settings.toml", run=fake, lock=fake_lock(events))
    messages = {"missing": "zone zone-a has no squash to rework", "empty": "zone zone-a has no squash to rework", "published": "zone zone-a has no squash out to rework: nxrrlxty", "nothing": "zone zone-a has nothing to fold into nxrrlxty"}
    assert str(caught.value) == messages[case]
    expected = [jj_event(folder, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone-a.lock")]
    if case in ("published", "nothing"):
        expected.append(jj_event(folder, "log", "--no-graph", "-r", "present(nxrrlxty) ~ ::main", "-T", 'change_id ++ "\\n"'))
    if case == "nothing":
        expected.append(jj_event(folder, "log", "--no-graph", "-r", "nxrrlxty..zone-a", "-T", 'commit_id ++ "\\n"'))
    expected.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"))
    assert events == expected


@pytest.mark.parametrize("origin,zone,message", [("", "zone-a", "an origin revision is required"), ("main", "", "a zone name is required")])
def test_land_publish_rework_validation(jj, tmp_path, origin, zone, message):
    fake = FakeRunner()
    with pytest.raises(ValueError) as caught:
        jj.rework(tmp_path, tmp_path / "zone", origin, zone, config=tmp_path / "settings.toml", run=fake)
    assert str(caught.value) == message
    assert fake.events == []


def test_land_publish_rework_requires_repo(jj, tmp_path):
    fake = FakeRunner()
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, tmp_path / "zone", "main", "zone-a", config=tmp_path / "settings.toml", run=fake)
    assert str(caught.value) == f"no jj repository at {tmp_path}"
    assert fake.events == []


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
        jj_event(folder, "bookmark", "set", "zone-a", "-r", "nxrrlxty"),
        jj_event(folder, "log", "--no-graph", "-r", "@-", "-T", 'change_id ++ "\\n"'),
        jj_event(folder, "describe", "nxrrlxty", "--message=land wo-x"),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone-a.lock"),
    ]


def test_land_publish_land_unreadable_conflict_abandons(jj, tmp_path):
    folder = tmp_path / "integration"
    fake = FakeRunner(responses={
        ("new", "integration", "squash", "--no-edit", "-m", "land b"): (0, "", "Created new commit vzmymmuw a08b4c79 (conflict) (empty) land b\n"),
        ("log", "--no-graph", "-r", "vzmymmuw", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "conflicted\n", ""),
        ("resolve", "--list", "-r", "vzmymmuw"): (0, "DECISIONS.md\n", ""),
    })
    with pytest.raises(jj.JjError):
        jj.land(tmp_path, folder, "integration", "squash", "land b", config=tmp_path / "settings.toml", run=fake)
    assert fake.events == [
        jj_event(folder, "--version"),
        jj_event(folder, "new", "integration", "squash", "--no-edit", "-m", "land b"),
        jj_event(folder, "log", "--no-graph", "-r", "vzmymmuw", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'),
        jj_event(folder, "resolve", "--list", "-r", "vzmymmuw"),
        jj_event(folder, "abandon", "vzmymmuw"),
    ]


@pytest.mark.parametrize("case", ["clean", "resolved", "left", "nonunion", "deletion", "error"])
def test_land_publish_land_paths(jj, tmp_path, case):
    folder = tmp_path / "integration"
    status = ("log", "--no-graph", "-r", "vzmymmuw", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"')
    listing = ("resolve", "--list", "-r", "vzmymmuw")
    initial = "DECISIONS.md    2-sided conflict\nshared.txt    2-sided conflict\n" if case == "left" else ("shared.txt    2-sided conflict\n" if case == "nonunion" else "DECISIONS.md    2-sided conflict including 1 deletion\n" if case == "deletion" else "DECISIONS.md    2-sided conflict\n")
    responses = {
        ("new", "integration", "squash", "--no-edit", "-m", "land b"): (0, "", "Created new commit vzmymmuw a08b4c79 (conflict) (empty) land b\n"),
        status: [(0, "conflicted\n", ""), (0, "clean\n" if case == "resolved" else "conflicted\n", "")] if case in ("resolved", "left") else (0, "clean\n" if case == "clean" else "conflicted\n", ""),
        listing: [(0, initial, ""), (0, "shared.txt    2-sided conflict\n", "")] if case == "left" else (0, initial, ""),
        ("check-attr", "-z", "merge", "--", "DECISIONS.md"): (0, "DECISIONS.md\0merge\0union\0", ""),
        ("check-attr", "-z", "merge", "--", "DECISIONS.md", "shared.txt"): (0, "DECISIONS.md\0merge\0union\0shared.txt\0merge\0unspecified\0", ""),
        ("check-attr", "-z", "merge", "--", "shared.txt"): (0, "shared.txt\0merge\0unspecified\0", ""),
        ("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"'): (0, "1b72cc53\n", ""),
    }
    fake = FakeRunner(responses=responses, fail_command=["resolve", "-r", "vzmymmuw", "--tool", "union", "DECISIONS.md"] if case == "error" else None)
    if case == "error":
        with pytest.raises(jj.JjError, match="operation failed"):
            jj.land(tmp_path, folder, "integration", "squash", "land b", config=tmp_path / "settings.toml", run=fake)
    else:
        result = jj.land(tmp_path, folder, "integration", "squash", "land b", config=tmp_path / "settings.toml", run=fake)
        expected_result = {"clean": jj.Landing(True, "1b72cc53", (), ()), "resolved": jj.Landing(True, "1b72cc53", (), ("DECISIONS.md",)), "left": jj.Landing(False, None, ("shared.txt",), ("DECISIONS.md",)), "nonunion": jj.Landing(False, None, ("shared.txt",), ()), "deletion": jj.Landing(False, None, ("DECISIONS.md",), ())}
        assert result == expected_result[case]
    expected = [jj_event(folder, "--version"), jj_event(folder, "new", "integration", "squash", "--no-edit", "-m", "land b"), jj_event(folder, *status)]
    if case != "clean":
        expected.append(jj_event(folder, *listing))
        if case != "deletion":
            paths = ["shared.txt"] if case == "nonunion" else ["DECISIONS.md", "shared.txt"] if case == "left" else ["DECISIONS.md"]
            expected.append(git_event(tmp_path, "check-attr", "-z", "merge", "--", *paths))
        if case in ("resolved", "left", "error"):
            expected.append(jj_event(folder, "resolve", "-r", "vzmymmuw", "--tool", "union", "DECISIONS.md"))
        if case in ("resolved", "left"):
            expected.append(jj_event(folder, *status))
        if case == "left":
            expected.append(jj_event(folder, *listing))
    if case in ("clean", "resolved"):
        expected.extend([jj_event(folder, "bookmark", "move", "integration", "--to", "vzmymmuw"), jj_event(folder, "new", "integration"), jj_event(folder, "log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')])
    else:
        expected.append(jj_event(folder, "abandon", "vzmymmuw"))
    assert fake.events == expected


@pytest.mark.parametrize("integration,squash,message,error", [("", "squash", "land", "an integration revision is required"), ("integration", "", "land", "a squash revision is required"), ("integration", "squash", "", "a merge message is required")])
def test_land_publish_land_validation(jj, tmp_path, integration, squash, message, error):
    fake = FakeRunner()
    with pytest.raises(ValueError) as caught:
        jj.land(tmp_path, tmp_path / "integration", integration, squash, message, config=tmp_path / "settings.toml", run=fake)
    assert str(caught.value) == error
    assert fake.events == []


@pytest.mark.parametrize("stale", ["", "vzmymmuw\n"])
def test_land_publish_reset(jj, tmp_path, stale):
    folder = tmp_path / "integration"
    fake = FakeRunner(responses={
        ("log", "--no-graph", "-r", "integration & merges() ~ ::main", "-T", 'change_id ++ "\\n"'): (0, stale, ""),
        ("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"'): (0, "1c68311e\n", ""),
    })
    assert jj.reset_integration(folder, "integration", "main", config=tmp_path / "settings.toml", run=fake) == "1c68311e"
    expected = [jj_event(folder, "--version"), jj_event(folder, "log", "--no-graph", "-r", "integration & merges() ~ ::main", "-T", 'change_id ++ "\\n"'), jj_event(folder, "bookmark", "set", "integration", "-r", "main", "--allow-backwards"), jj_event(folder, "new", "integration")]
    if stale:
        expected.append(jj_event(folder, "abandon", "vzmymmuw"))
    expected.append(jj_event(folder, "log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"'))
    assert fake.events == expected


@pytest.mark.parametrize("integration,origin", [("", "main"), ("integration", "")])
def test_land_publish_reset_validation(jj, tmp_path, integration, origin):
    fake = FakeRunner()
    with pytest.raises(ValueError):
        jj.reset_integration(tmp_path, integration, origin, config=tmp_path / "settings.toml", run=fake)
    assert fake.events == []


@pytest.mark.parametrize("case", ["moved", "stale", "raced"])
def test_land_publish_publish(jj, tmp_path, case):
    target = ("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')
    base = ("log", "--no-graph", "-r", "main", "-T", 'commit_id ++ "\\n"')
    move = ("bookmark", "move", "main", "--from", "d5a68e22", "--to", "1c68311e")
    reads = [(0, "other\n" if case == "stale" else "d5a68e22\n", ""), (0, "other\n" if case == "raced" else "1c68311e\n", "")]
    fake = FakeRunner(responses={target: (0, "1c68311e\n", ""), base: reads, move: (0, "", "No bookmarks to update.\n" if case == "raced" else "")})
    if case == "moved":
        assert jj.publish(tmp_path, "main", "integration", "d5a68e22", config=tmp_path / "settings.toml", run=fake) == "1c68311e"
    else:
        with pytest.raises(jj.PublishRefused) as caught:
            jj.publish(tmp_path, "main", "integration", "d5a68e22", config=tmp_path / "settings.toml", run=fake)
        assert isinstance(caught.value, jj.JjError)
        assert (caught.value.base, caught.value.expected, caught.value.position) == ("main", "d5a68e22", "other")
        assert str(caught.value) == "base main is at other, not d5a68e22; nothing moved"
    expected = [jj_event(tmp_path, "--version"), jj_event(tmp_path, *target), jj_event(tmp_path, *base)]
    if case != "stale":
        expected.extend([jj_event(tmp_path, *move), jj_event(tmp_path, *base)])
    assert fake.events == expected
    assert all("push" not in event[1] for event in fake.events)


@pytest.mark.parametrize("base,integration,expected", [("", "integration", "old"), ("main", "", "old"), ("main", "integration", "")])
def test_land_publish_publish_validation(jj, tmp_path, base, integration, expected):
    fake = FakeRunner()
    with pytest.raises(ValueError):
        jj.publish(tmp_path, base, integration, expected, config=tmp_path / "settings.toml", run=fake)
    assert fake.events == []


def try_locks(events, blocked=()):
    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield path.name not in blocked
        finally:
            events.append(("exit", path))
    return lock


@pytest.mark.parametrize("case", ["no-record", "published", "pending", "unchanged", "changed", "conflicted"])
def test_land_publish_move_squash_states(jj, tmp_path, case):
    (tmp_path / ".jj").mkdir()
    if case != "no-record":
        (tmp_path / ".jj" / "codeteam-squash-zone%2Fa").write_text("zvkzwmto\n")
    folder = tmp_path / "zone"
    events = []
    read_squash = ("log", "--no-graph", "-r", "present(zvkzwmto) ~ ::main", "-T", 'commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"')
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "-r", "main..zone/a", "-T", 'commit_id ++ "\\n"'): (0, "" if case == "no-record" else "63066422\n", ""),
        read_squash: (0, "" if case == "published" else "63066422 conflicted\n" if case == "conflicted" else "63066422 clean\n", ""),
        ("interdiff", "--from", "f61cd845", "--to", "zvkzwmto"): (0, "Modified regular file zone_b/b.txt:\n" if case == "changed" else "", ""),
    })
    approved = {"zone/a": "f61cd845"} if case in ("unchanged", "changed", "conflicted") else {}
    result = jj.move_zones(tmp_path, "main", {"zone/a": folder}, config=tmp_path / "settings.toml", approved=approved, run=fake, try_lock=try_locks(events))
    states = {"no-record": None, "published": None, "pending": "pending", "unchanged": "unchanged", "changed": "changed", "conflicted": "conflicted"}
    commit = None if case in ("no-record", "published") else "63066422"
    assert result == {"zone/a": jj.ZoneMove("moved", {}, states[case], commit, None)}
    expected = [jj_event(tmp_path, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "roots(main..(zone/a | @)):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "rebase", "-s", "roots(main..(zone/a | @))", "-o", "main"),
        jj_event(folder, "log", "--no-graph", "--reversed", "-r", "main..(zone/a | @)", "-T", 'if(conflict, change_id ++ "\\n")'),
        jj_event(folder, "log", "--no-graph", "-r", "main..zone/a", "-T", 'commit_id ++ "\\n"')]
    if case == "no-record":
        expected.append(jj_event(folder, "bookmark", "move", "zone/a", "--to", "main"))
    else:
        expected.append(jj_event(folder, *read_squash))
    if case in ("unchanged", "changed"):
        expected.append(jj_event(folder, "interdiff", "--from", "f61cd845", "--to", "zvkzwmto"))
    expected.append(("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"))
    assert events == expected


def test_land_publish_move_later_requests_failure_continues(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    events = []
    folders = {"zone/a": tmp_path / "a", "zone/b": tmp_path / "b", "zone/c": tmp_path / "c", "zone/d": tmp_path / "d"}
    fake = FakeRunner(events=events, fail_command=["rebase", "-s", "roots(main..(zone/c | @))", "-o", "main"], responses={
        ("log", "--no-graph", "-r", "roots(main..(zone/b | @)):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'): (0, "5b9ac35cdb51\n", ""),
    })
    result = jj.move_zones(tmp_path, "main", folders, config=tmp_path / "settings.toml", run=fake, try_lock=try_locks(events, {"codeteam-zit-zone%2Fa.lock"}))
    assert list(result) == ["zone/a", "zone/b", "zone/c", "zone/d"]
    assert result == {"zone/a": jj.ZoneMove("later", {}, None, None, None), "zone/b": jj.ZoneMove("requests", {}, None, None, None), "zone/c": jj.ZoneMove("failed", {}, None, None, "jj rebase -s exited 7: operation failed"), "zone/d": jj.ZoneMove("moved", {}, None, None, None)}
    assert events == [jj_event(tmp_path, "--version"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"), ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fa.lock"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock"),
        jj_event(folders["zone/b"], "log", "--no-graph", "-r", "roots(main..(zone/b | @)):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fc.lock"),
        jj_event(folders["zone/c"], "log", "--no-graph", "-r", "roots(main..(zone/c | @)):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/c"], "rebase", "-s", "roots(main..(zone/c | @))", "-o", "main"),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fc.lock"),
        ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fd.lock"),
        jj_event(folders["zone/d"], "log", "--no-graph", "-r", "roots(main..(zone/d | @)):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/d"], "rebase", "-s", "roots(main..(zone/d | @))", "-o", "main"),
        jj_event(folders["zone/d"], "log", "--no-graph", "--reversed", "-r", "main..(zone/d | @)", "-T", 'if(conflict, change_id ++ "\\n")'),
        jj_event(folders["zone/d"], "log", "--no-graph", "-r", "main..zone/d", "-T", 'commit_id ++ "\\n"'),
        jj_event(folders["zone/d"], "bookmark", "move", "zone/d", "--to", "main"),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fd.lock")]


def test_land_publish_move_union_and_left_conflict(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "b"
    events = []
    fake = FakeRunner(events=events, responses={
        ("log", "--no-graph", "--reversed", "-r", "main..(zone/b | @)", "-T", 'if(conflict, change_id ++ "\\n")'): (0, "zvkzwmto\nkzwprvzr\n", ""),
        ("log", "--no-graph", "-r", "zvkzwmto", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "conflicted\n", ""),
        ("log", "--no-graph", "-r", "kzwprvzr", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'): (0, "clean\n", ""),
        ("resolve", "--list", "-r", "zvkzwmto"): (0, "DECISIONS.md    2-sided conflict\nshared.txt    2-sided conflict\n", ""),
        ("check-attr", "-z", "merge", "--", "DECISIONS.md", "shared.txt"): (0, "DECISIONS.md\0merge\0union\0shared.txt\0merge\0unspecified\0", ""),
        ("log", "--no-graph", "--reversed", "-r", "main..(zone/b | @)", "-T", 'if(conflict, commit_id ++ "\\n")'): (0, "c11dcf3b\n", ""),
        ("resolve", "--list", "-r", "c11dcf3b"): (0, "shared.txt    2-sided conflict\n", ""),
        ("log", "--no-graph", "-r", "main..zone/b", "-T", 'commit_id ++ "\\n"'): (0, "c11dcf3b\n", ""),
    })
    assert jj.move_zones(tmp_path, "main", {"zone/b": folder}, config=tmp_path / "settings.toml", run=fake, try_lock=try_locks(events)) == {"zone/b": jj.ZoneMove("moved", {"c11dcf3b": ("shared.txt",)}, None, None, None)}
    assert events == [jj_event(tmp_path, "--version"), ("enter", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock"),
        jj_event(folder, "log", "--no-graph", "-r", "roots(main..(zone/b | @)):: & working_copies() ~ @", "-T", 'commit_id ++ "\\n"'),
        jj_event(folder, "rebase", "-s", "roots(main..(zone/b | @))", "-o", "main"),
        jj_event(folder, "log", "--no-graph", "--reversed", "-r", "main..(zone/b | @)", "-T", 'if(conflict, change_id ++ "\\n")'),
        jj_event(folder, "log", "--no-graph", "-r", "zvkzwmto", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'),
        jj_event(folder, "resolve", "--list", "-r", "zvkzwmto"),
        git_event(tmp_path, "check-attr", "-z", "merge", "--", "DECISIONS.md", "shared.txt"),
        jj_event(folder, "resolve", "-r", "zvkzwmto", "--tool", "union", "DECISIONS.md"),
        jj_event(folder, "log", "--no-graph", "-r", "kzwprvzr", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'),
        jj_event(folder, "log", "--no-graph", "--reversed", "-r", "main..(zone/b | @)", "-T", 'if(conflict, commit_id ++ "\\n")'),
        jj_event(folder, "resolve", "--list", "-r", "c11dcf3b"),
        jj_event(folder, "log", "--no-graph", "-r", "main..zone/b", "-T", 'commit_id ++ "\\n"'),
        ("exit", tmp_path / ".jj" / "codeteam-zit-zone%2Fb.lock")]


@pytest.mark.parametrize("origin,folders,message", [("", {"zone/a": "a"}, "an origin revision is required"), ("main", {"": "a"}, "a zone name is required")])
def test_land_publish_move_validation(jj, tmp_path, origin, folders, message):
    fake = FakeRunner()
    with pytest.raises(ValueError) as caught:
        jj.move_zones(tmp_path, origin, folders, config=tmp_path / "settings.toml", run=fake)
    assert str(caught.value) == message
    assert fake.events == []
