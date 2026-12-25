# codechi:test rit
"""Tests for the patrol's held-squash check."""
from types import SimpleNamespace
from unittest import mock

import pytest
from dan.patrol.patrol_squash_held import patrol_squash_held
from dan.testing.patrol_records import squash_held_test_no_send_back_line, squash_held_test_record


@pytest.mark.parametrize("land, expected", [
    pytest.param({"enabled": True}, True, id="enabled"),
    pytest.param({"enabled": True, "v55": False}, True, id="enabled-v55-false"),
    pytest.param({"v55": True}, False, id="v55-without-enabled"),
    pytest.param({"enabled": False}, False, id="disabled"),
])
def test_patrol_squash_held(patrol_inputs, tmp_path, land, expected):
    ports = patrol_inputs(tmp_path)
    root, repo = tmp_path / "team", tmp_path / "repo"
    ports.files.ensure_folder(root / "land")
    ports.files.ensure_folder(repo / ".git")
    squash_held_test_record(ports.files, repo / ".git", "cli", "abc123", 1_800_000_000)
    t = SimpleNamespace(root=root, repo=repo, m={"land": land})
    with mock.patch.object(ports.files, "info", wraps=ports.files.info) as info:
        lines = patrol_squash_held(ports.files, t, 1_800_010_800)
    if expected:
        assert lines == [squash_held_test_no_send_back_line("cli", "abc123", 1_800_000_000)]
    else:
        assert lines == []
        info.assert_not_called()


@pytest.mark.parametrize("manifest, file_error, file_calls", [
    pytest.param({"land": {"enabled": True}}, RuntimeError("broken"), 1, id="file-error"),
    pytest.param(None, None, 0, id="manifest-error"),
])
def test_patrol_squash_held_swallows_exception(patrol_inputs, tmp_path, manifest, file_error, file_calls):
    ports = patrol_inputs(tmp_path)
    t = SimpleNamespace(root=tmp_path / "team", repo=tmp_path / "repo", m=manifest)
    with mock.patch.object(ports.files, "info", side_effect=file_error) as info:
        assert patrol_squash_held(ports.files, t, 1_800_010_800) == []
    assert info.call_count == file_calls
