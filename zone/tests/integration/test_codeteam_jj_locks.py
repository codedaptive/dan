"""codeteam_jj's default locks, taken for real.

These tests take a real fcntl.flock on a real lock file, which makes them
integration tests (rule 11), not unit tests.
"""

import fcntl
import importlib.machinery
import importlib.util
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


def call_event(argv, cwd):
    env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
    if argv[0] == "/opt/homebrew/bin/jj":
        env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
    return ("run", argv, {"cwd": str(cwd), "env": env,
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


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
