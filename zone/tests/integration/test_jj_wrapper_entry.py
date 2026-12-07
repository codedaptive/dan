from pathlib import Path
import os
import runpy
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]
ENTRY = ROOT / "share" / "jj-wrapper" / "jj"


@pytest.fixture(autouse=True)
def isolated_imports(monkeypatch):
    # The entry puts share/ on sys.path itself; each test gets its own copy of the path and fresh share modules.
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    try:
        yield
    finally:
        for name in ("jj_env", "team_jj_config", "jj_wrapper_main", "codeteam_jj"):
            sys.modules.pop(name, None)


def test_entry_executes_jj_and_exits_zero(tmp_path, monkeypatch):
    config = tmp_path / "land" / "jj-config.toml"
    config.parent.mkdir()
    config.touch()
    monkeypatch.setattr(sys, "argv", ["jj", "status"])
    monkeypatch.setenv("JJ_CONFIG", str(config))
    monkeypatch.setenv("XDG_CONFIG_HOME", "/old")
    environ = dict(os.environ)
    calls = []
    monkeypatch.setattr(os, "execve", lambda *args: calls.append(args))
    with pytest.raises(SystemExit) as caught:
        runpy.run_path(str(ENTRY), run_name="__main__")
    assert caught.value.code == 0
    assert calls == [("/opt/homebrew/bin/jj", ["/opt/homebrew/bin/jj", "status"],
                      {**environ, "JJ_CONFIG": str(config),
                       "XDG_CONFIG_HOME": str(tmp_path / "land" / "jj-config-home")})]
    assert dict(os.environ) == environ


def test_entry_without_config_exits_two_without_execve(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["jj", "status"])
    monkeypatch.delenv("JJ_CONFIG", raising=False)
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    calls = []
    monkeypatch.setattr(os, "execve", lambda *args: calls.append(args))
    with pytest.raises(SystemExit) as caught:
        runpy.run_path(str(ENTRY), run_name="__main__")
    assert caught.value.code == 2
    assert calls == []
    err = capsys.readouterr().err
    assert all(token in err for token in ("JJ_CONFIG", "CODETEAM_MANIFEST"))
    assert err.count("\n") == 1


def test_entry_import_does_not_execute_or_exit(monkeypatch):
    calls = []
    monkeypatch.setattr(os, "execve", lambda *args: calls.append(args))
    namespace = runpy.run_path(str(ENTRY), run_name="wrapper_import_test")
    assert namespace["__name__"] == "wrapper_import_test"
    assert calls == []
