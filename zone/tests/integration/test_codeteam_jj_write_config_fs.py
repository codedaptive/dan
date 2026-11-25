"""codeteam_jj.write_config on real files: it creates, reads and replaces the team's jj config, which makes these
integration tests (rule 11), not unit tests. No process starts."""

import os
import subprocess
import tomllib

import pytest

import codeteam_jj as jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

BASE = {"user_name": "Alice", "user_email": "alice@example.invalid", "base_bookmark": "main"}


@pytest.fixture(autouse=True)
def no_process(monkeypatch):
    def fail(*args, **_):
        raise AssertionError("write_config started a process")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)


@pytest.mark.parametrize("before,kwargs,expected", [
    pytest.param(None, {"auto_track": ["zone/**", "share/*.py"]},
                 {"user": {"name": "Alice", "email": "alice@example.invalid"},
                  "snapshot": {"auto-update-stale": True, "auto-track": '(glob:"zone/**" | glob:"share/*.py") ~ root-glob:".test-record*"'},
                  "ui": {"editor": "sh -c 'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1'"},
                  "revset-aliases": {"immutable_heads()": 'present(trunk()) | tags() | bookmarks(exact:"main") | remote_bookmarks(exact:"main")'},
                  "merge-tools": {"union": {"program": "sh", "merge-args": ["-c", 'git merge-file -p --union "$0" "$1" "$2" > "$3"', "$left", "$base", "$right", "$output"], "merge-tool-edits-conflict-markers": False}}},
                 id="auto-track"),
    pytest.param(None, {"user_name": 'Bo "B" \\x', "auto_track": ['a"b', "it's/**", r"c\d"]},
                 {"user": {"name": 'Bo "B" \\x', "email": "alice@example.invalid"},
                  "snapshot": {"auto-update-stale": True, "auto-track": '(glob:"a\\"b" | glob:"it\'s/**" | glob:"c\\\\d") ~ root-glob:".test-record*"'}},
                 id="escapes-name-and-globs"),
    pytest.param({"user_email": "old@example.invalid"}, {},
                 {"user": {"name": "Alice", "email": "alice@example.invalid"}}, id="rewrites-changed-email"),
])
def test_write_config_writes_toml(tmp_path, before, kwargs, expected):
    path = tmp_path / "written.toml"
    if before is not None:
        assert jj.write_config(path, **{**BASE, **before}) is True
    assert jj.write_config(path, **{**BASE, **kwargs}) is True
    assert path.read_text() == jj.config_text(**{**BASE, **kwargs})
    parsed = tomllib.loads(path.read_text())
    assert {key: parsed[key] for key in expected} == expected


@pytest.mark.parametrize("base,error,match", [
    pytest.param({"base_bookmark": ""}, ValueError, "base bookmark", id="empty"),
    pytest.param({}, TypeError, "base_bookmark", id="missing"),
])
def test_write_config_invalid_base(tmp_path, base, error, match):
    path = tmp_path / "written.toml"
    with pytest.raises(error, match=match):
        jj.write_config(path, user_name="Alice", user_email="alice@example.invalid", **base)
    assert not path.exists()


@pytest.mark.parametrize("old_text", [
    pytest.param(None, id="new"),
    pytest.param(
        '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
        '[snapshot]\nauto-update-stale = true\n\n'
        '[merge-tools.union]\nprogram = "sh"\n'
        'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
        'merge-tool-edits-conflict-markers = false\n', id="old-text",
    ),
])
def test_write_config_idempotent(tmp_path, old_text):
    path = tmp_path / "written.toml"
    expected = (
        '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
        '[snapshot]\nauto-update-stale = true\nauto-track = "all() ~ root-glob:\\".test-record*\\""\n\n'
        '[git]\nabandon-unreachable-commits = false\n\n'
        '[ui]\neditor = "sh -c \'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1\'"\n\n'
        '[revset-aliases]\n"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\\"main\\") | remote_bookmarks(exact:\\"main\\")"\n\n'
        '[merge-tools.union]\nprogram = "sh"\n'
        'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
        'merge-tool-edits-conflict-markers = false\n'
    )
    if old_text is not None:
        path.write_text(old_text)
    assert jj.write_config(path, **BASE) is True
    assert path.read_text() == expected
    assert jj.write_config(path, **BASE) is False
    assert path.read_text() == expected
