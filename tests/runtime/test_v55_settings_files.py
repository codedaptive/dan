# codechi:test zut
from pathlib import Path

import pytest

from dan.runtime.settings_files import settings_files


@pytest.mark.parametrize(
    "ignore,isolate,mode,expected",
    [
        pytest.param(None, False, "normal", [
            ("/work/.claude/settings.json", {"source": "project"}),
            ("/work/.claude/settings.local.json", {"source": "local"}),
            ("/config/settings.json", {"source": "config"}),
        ], id="reads"),
        pytest.param(None, True, "normal", [
            ("/work/.claude/settings.json", {"source": "project"}),
            ("/work/.claude/settings.local.json", {"source": "local"}),
        ], id="isolate"),
        pytest.param("*\n", False, "normal", [
            ("/work/.claude/settings.json", {"source": "project"}),
            ("/config/settings.json", {"source": "config"}),
        ], id="gitignore-newline"),
        pytest.param(None, False, "invalid", [
            ("/work/.claude/settings.json", ValueError),
            ("/work/.claude/settings.local.json", {"source": "local"}),
            ("/config/settings.json", {"source": "config"}),
        ], id="json-error"),
        pytest.param(None, False, "dedupe", [
            ("/work/.claude/settings.json", {"source": "project"}),
            ("/work/.claude/settings.local.json", {"source": "local"}),
        ], id="dedupe"),
        pytest.param(None, False, "symlink", [
            ("/work/.claude/settings.json", {"source": "project"}),
            ("/work/.claude/settings.local.json", {"source": "local"}),
        ], id="dedupe-symlink"),
        pytest.param(None, False, "missing", [
            ("/work/.claude/settings.local.json", {"source": "local"}),
        ], id="missing"),
    ],
)
def test_settings_files(shared_files, ignore, isolate, mode, expected):
    cwd = Path("/work")
    folder = cwd / ".claude"
    config = folder if mode == "dedupe" else Path("/config")
    shared_files.ensure_folder(folder)
    shared_files.ensure_folder(config)
    if mode != "missing":
        shared_files.write_text(folder / "settings.json", "{" if mode == "invalid" else '{"source": "project"}')
    shared_files.write_text(folder / "settings.local.json", '{"source": "local"}')
    if mode == "symlink":
        shared_files.symlink(config / "settings.json", folder / "settings.json")
    elif mode not in ("dedupe", "missing"):
        shared_files.write_text(config / "settings.json", '{"source": "config"}')
    if ignore is not None:
        shared_files.write_text(folder / ".gitignore", ignore)

    result = settings_files(shared_files, config, cwd, isolate)
    assert len(result) == len(expected)
    for (path, value), (expected_path, expected_value) in zip(result, expected):
        assert str(path) == expected_path
        if expected_value is ValueError:
            assert isinstance(value, ValueError)
        else:
            assert value == expected_value
