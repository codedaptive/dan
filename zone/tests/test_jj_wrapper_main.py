import importlib
from pathlib import Path
import sys

import pytest


@pytest.fixture
def wrapper(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "share"))
    try:
        yield importlib.import_module("jj_wrapper_main")
    finally:
        for name in ("jj_env", "team_jj_config", "jj_wrapper_main", "codeteam_jj"):
            sys.modules.pop(name, None)


def test_recursion_through_symlink_chain_is_refused(wrapper, tmp_path, capsys):
    target = tmp_path / "wrapper"
    target.touch()
    first = tmp_path / "first"
    first.symlink_to(target)
    second = tmp_path / "second"
    second.symlink_to(first)
    # A config that exists, so only the recursion guard can refuse: without it, execve would be called.
    config = tmp_path / "config.toml"
    config.touch()
    calls = []
    result = wrapper.jj_wrapper_main(["status"], {"JJ_CONFIG": str(config)}, me=str(first), jj=str(second),
                                     execve=lambda *args: calls.append(args))
    assert result == 2
    assert calls == []
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"jj (codeteam wrapper): {second} is this wrapper; jj not run\n"


def test_missing_config_is_refused_with_wrapper_diagnostic(wrapper, tmp_path, capsys):
    calls = []
    result = wrapper.jj_wrapper_main(["status"], {}, me=str(tmp_path / "wrapper"),
                                     jj="/real/jj", execve=lambda *args: calls.append(args))
    assert result == 2
    assert calls == []
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ("jj (codeteam wrapper): neither JJ_CONFIG nor CODETEAM_MANIFEST is set, "
                            "so no team jj config was found; jj not run\n")


def test_execve_receives_exact_args_and_environment_without_mutating_input(wrapper, tmp_path, capsys):
    config = tmp_path / "land" / "jj-config.toml"
    config.parent.mkdir()
    config.touch()
    environ = {"PATH": "/bin", "JJ_CONFIG": str(config), "XDG_CONFIG_HOME": "/old", "OTHER": "value"}
    before = dict(environ)
    args = ["status", "-R", "/some/repo with spaces", "--config", "x=y"]
    calls = []
    result = wrapper.jj_wrapper_main(args, environ, me=str(tmp_path / "wrapper"), jj="/real/jj",
                                     execve=lambda *call: calls.append(call))
    assert result == 0
    assert calls == [("/real/jj", ["/real/jj", "status", "-R", "/some/repo with spaces", "--config", "x=y"],
                      {**before, "JJ_CONFIG": str(config),
                       "XDG_CONFIG_HOME": str(tmp_path / "land" / "jj-config-home")})]
    assert environ == before
    assert args == ["status", "-R", "/some/repo with spaces", "--config", "x=y"]
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


def test_execve_oserror_returns_127_with_one_line(wrapper, tmp_path, capsys):
    config = tmp_path / "config.toml"
    config.touch()
    calls = []
    environ = {"JJ_CONFIG": str(config)}

    def fail(*args):
        calls.append(args)
        raise OSError("execution failed")

    assert wrapper.jj_wrapper_main(["status"], environ, me=str(tmp_path / "wrapper"),
                                   jj="/real/jj", execve=fail) == 127
    assert calls == [("/real/jj", ["/real/jj", "status"],
                      {**environ, "JJ_CONFIG": str(config),
                       "XDG_CONFIG_HOME": str(tmp_path / "jj-config-home")})]
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == "jj (codeteam wrapper): cannot run /real/jj: execution failed\n"


def test_default_jj_is_the_absolute_binary(wrapper, tmp_path):
    config = tmp_path / "config.toml"
    config.touch()
    environ = {"JJ_CONFIG": str(config)}
    calls = []
    assert wrapper.jj_wrapper_main(["status"], environ, me=str(tmp_path / "wrapper"),
                                   execve=lambda *args: calls.append(args)) == 0
    assert calls == [("/opt/homebrew/bin/jj", ["/opt/homebrew/bin/jj", "status"],
                      {**environ, "JJ_CONFIG": str(config),
                       "XDG_CONFIG_HOME": str(tmp_path / "jj-config-home")})]


def test_default_jj_is_looked_up_at_call_time(wrapper, tmp_path, monkeypatch):
    config = tmp_path / "config.toml"
    config.touch()
    environ = {"JJ_CONFIG": str(config)}
    monkeypatch.setattr(sys.modules["codeteam_jj"], "JJ", "/changed/jj")
    calls = []
    assert wrapper.jj_wrapper_main([], environ, me=str(tmp_path / "wrapper"),
                                   execve=lambda *args: calls.append(args)) == 0
    assert calls == [("/changed/jj", ["/changed/jj"],
                      {**environ, "JJ_CONFIG": str(config),
                       "XDG_CONFIG_HOME": str(tmp_path / "jj-config-home")})]


def test_default_execve_is_looked_up_at_call_time(wrapper, tmp_path, monkeypatch):
    import os

    config = tmp_path / "config.toml"
    config.touch()
    environ = {"JJ_CONFIG": str(config)}
    calls = []
    monkeypatch.setattr(os, "execve", lambda *args: calls.append(args))
    assert wrapper.jj_wrapper_main(["status"], environ, me=str(tmp_path / "wrapper"), jj="/real/jj") == 0
    assert calls == [("/real/jj", ["/real/jj", "status"],
                      {**environ, "JJ_CONFIG": str(config),
                       "XDG_CONFIG_HOME": str(tmp_path / "jj-config-home")})]
