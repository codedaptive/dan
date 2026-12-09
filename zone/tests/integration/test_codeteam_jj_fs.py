"""codeteam_jj's _run, through _jj and _git, on the real filesystem.

These cases use the real filesystem: the autouse fixture writes a real settings.toml that codeteam_jj._run
(share/codeteam_jj_run.py) checks with is_file(), which makes them integration tests (rule 11), not unit tests. No
real jj or git runs: the calls go to FakeRunner, which records each one with its cwd and environment.
"""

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
JJ = "/opt/homebrew/bin/jj"
GIT = "/opt/homebrew/bin/git"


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
    """Records each call in the shape call_event builds and answers an empty success."""

    def __init__(self):
        self.events = []

    def __call__(self, argv, **kwargs):
        self.events.append(("run", list(argv), kwargs))
        assert kwargs["env"] is not os.environ
        return SimpleNamespace(returncode=0, stdout="", stderr="")


def call_event(argv, cwd):
    # The environment the contract gives: the caller's, JJ_CONFIG set to the config, and for jj only
    # XDG_CONFIG_HOME at jj-config-home beside the config.
    env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
    if argv[0] == JJ:
        env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
    return ("run", argv, {"cwd": str(cwd), "env": env,
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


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
        jj._jj(["--version"], tmp_path, config, fake)
        argv = [JJ, "--config", 'ui.editor="false"', "--version"]
    else:
        jj._git(["check-attr", "-z", "merge", "--", "a.txt"], tmp_path, config, fake)
        argv = [GIT, "check-attr", "-z", "merge", "--", "a.txt"]
    assert fake.events == [call_event(argv, tmp_path)]
    assert fake.events[0][2]["env"].get("XDG_CONFIG_HOME") == (expected and expected.format(tmp=tmp_path))


def test_missing_binary_becomes_jj_error(jj, tmp_path):
    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError, match=JJ):
        jj._jj(["--version"], tmp_path, tmp_path / "settings.toml", missing)
