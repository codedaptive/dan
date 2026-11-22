import importlib
import os
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def wrapper():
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
    assert str(second) in captured.err
    assert captured.err.count("\n") == 1


# jj: the jj argument (None for the default); changed_jj: codeteam_jj.JJ replaced before the call; execve: "arg" passes
# a recorder, "os" replaces os.execve instead, "fail" passes one that raises OSError.
@pytest.mark.parametrize("args,jj,changed_jj,execve,code,program", [
    pytest.param(["status", "-R", "/some/repo with spaces", "--config", "x=y"], "/real/jj", None, "arg", 0, "/real/jj",
                 id="exact-args"),
    pytest.param(["status"], None, None, "arg", 0, "/opt/homebrew/bin/jj", id="default-jj-absolute"),
    pytest.param([], None, "/changed/jj", "arg", 0, "/changed/jj", id="default-jj-read-at-call-time"),
    pytest.param(["status"], "/real/jj", None, "os", 0, "/real/jj", id="default-execve-read-at-call-time"),
    pytest.param(["status"], "/real/jj", None, "fail", 127, "/real/jj", id="execve-oserror"),
])
def test_execve_gets_args_and_team_environment(wrapper, tmp_path, monkeypatch, capsys, args, jj, changed_jj,
                                               execve, code, program):
    config = tmp_path / "land" / "jj-config.toml"
    config.parent.mkdir()
    config.touch()
    environ = {"PATH": "/bin", "JJ_CONFIG": str(config), "XDG_CONFIG_HOME": "/old", "OTHER": "value"}
    before, args_before = dict(environ), list(args)
    calls = []

    def record(*call):
        calls.append(call)
        if execve == "fail":
            raise OSError("execution failed")

    if changed_jj:
        monkeypatch.setattr(sys.modules["codeteam_jj"], "JJ", changed_jj)
    if execve == "os":
        monkeypatch.setattr(os, "execve", record)
    given = {"jj": jj} if jj else {}
    given |= {} if execve == "os" else {"execve": record}
    assert wrapper.jj_wrapper_main(args, environ, me=str(tmp_path / "wrapper"), **given) == code
    assert calls == [(program, [program, *args_before],
                      {**before, "XDG_CONFIG_HOME": str(tmp_path / "land" / "jj-config-home")})]
    assert environ == before
    assert args == args_before
    captured = capsys.readouterr()
    assert captured.out == ""
    if code == 127:
        assert all(token in captured.err for token in ("/real/jj", "execution failed"))
        assert captured.err.count("\n") == 1
    else:
        assert captured.err == ""
