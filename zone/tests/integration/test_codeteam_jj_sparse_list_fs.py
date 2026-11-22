"""ZITs: codeteam_jj._jj/_run check config files and build jj_env for real."""

import os
import subprocess

import pytest

import codeteam_jj as jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    for key in list(os.environ):
        monkeypatch.delenv(key)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")


@pytest.mark.parametrize("code,expected", [pytest.param(0, ("src",), id="listed"), pytest.param(1, None, id="fails")])
def test_sparse_list_runs_one_ignore_working_copy_command(tmp_path, code, expected):
    config = tmp_path / "settings.toml"
    config.write_text("")
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, code, "src\n", "failed")

    if expected is None:
        with pytest.raises(jj.JjError):
            jj.sparse_list(tmp_path, config=config, run=run)
    else:
        assert jj.sparse_list(tmp_path, config=config, run=run) == expected
    [(argv, kwargs)] = calls
    assert argv == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', "--ignore-working-copy", "sparse", "list"]
    assert (kwargs["cwd"], kwargs["env"]["JJ_CONFIG"]) == (str(tmp_path), str(config))
    assert (kwargs["capture_output"], kwargs["text"], kwargs["stdin"]) == (True, True, subprocess.DEVNULL)
