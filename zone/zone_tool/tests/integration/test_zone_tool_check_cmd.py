import shlex

import pytest

from zone_tool.run_check import run_check


@pytest.fixture
def env(monkeypatch):
    for name in ("CODETEAM_ZONE", "CODETEAM_TEST_GROUP", "GROUP", "ZONE_CHECK", "CODETEAM_OWNS",
                 "CODETEAM_BUILDQ_TICKET", "CODETEAM_LANDING", "ZONE_CHECK_CMD"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def script(tmp_path, name, status):
    path = tmp_path / name
    log = tmp_path / "runs.log"
    path.write_text(f"#!/bin/sh\nprintf '%s\\n' {name} >> {shlex.quote(str(log))}\n"
                    + ("echo 'warning: this looks wrong'\n" if status else "")
                    + f"exit {status}\n")
    path.chmod(0o755)
    return shlex.quote(str(path))


def test_changed_command_runs_instead_of_reusing_clean_result(env, tmp_path):
    (tmp_path / "pkg").mkdir()
    a = script(tmp_path, "a", 0)
    b = script(tmp_path, "b", 1)
    guards = {"checks": {}}
    env.setenv("ZONE_CHECK_CMD", a)
    assert run_check(tmp_path, "pkg", "h1", guards)[0] is True
    env.setenv("ZONE_CHECK_CMD", b)
    ok, tail, _ = run_check(tmp_path, "pkg", "h1", guards)
    assert ok is False
    assert "warning: this looks wrong" in tail
    assert (tmp_path / "runs.log").read_text().splitlines() == ["a", "b"]


def test_same_command_and_tree_reuse_clean_result(env, tmp_path):
    (tmp_path / "pkg").mkdir()
    env.setenv("ZONE_CHECK_CMD", script(tmp_path, "a", 0))
    guards = {"checks": {}}
    assert run_check(tmp_path, "pkg", "h1", guards)[0] is True
    assert run_check(tmp_path, "pkg", "h1", guards)[0] is True
    assert (tmp_path / "runs.log").read_text().splitlines() == ["a"]


def test_legacy_clean_result_without_command_is_not_reused(env, tmp_path):
    (tmp_path / "pkg").mkdir()
    env.setenv("ZONE_CHECK_CMD", script(tmp_path, "b", 1))
    guards = {"checks": {"pkg": {"hash": "h1", "ok": True, "time": "2026-01-01T00:00:00"}}}
    ok, tail, _ = run_check(tmp_path, "pkg", "h1", guards)
    assert ok is False
    assert "warning: this looks wrong" in tail
    assert (tmp_path / "runs.log").read_text().splitlines() == ["b"]


def test_result_records_shown_command_with_quoted_path(env, tmp_path):
    (tmp_path / "pkg space").mkdir()
    env.setenv("ZONE_CHECK_CMD", "true")
    guards = {"checks": {}}
    assert run_check(tmp_path, "pkg space", "h1", guards)[0] is True
    assert guards["checks"]["pkg space"].get("cmd") == "true 'pkg space'"
