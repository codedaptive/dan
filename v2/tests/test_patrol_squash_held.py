# codechi:test rit
"""Unit tests for the patrol's held-squash check."""
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from dan.patrol import patrol_squash_held as check
from dan.testing.patrol_records import squash_held_test_no_send_back_line, squash_held_test_record


def test_patrol_squash_held_skips_non_v55_team(patrol_inputs):
    from dan.patrol.patrol_squash_held import patrol_squash_held

    ports = patrol_inputs()
    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(check, "land_v55", return_value=False) as land_v55, \
            mock.patch("dan.patrol.patrol_squash_held.squash_held") as squash_held:
        assert patrol_squash_held(ports.files, t, 1000.0) == []
    land_v55.assert_called_once_with(t)
    squash_held.assert_not_called()


def test_patrol_squash_held_returns_findings_for_v55_team(patrol_inputs):
    from dan.patrol.patrol_squash_held import patrol_squash_held

    ports = patrol_inputs()
    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(check, "land_v55", return_value=True) as land_v55, \
            mock.patch("dan.patrol.patrol_squash_held.squash_held", return_value=[
                "z: SQUASH HELD c1", "y: SQUASH HELD c2"
            ]) as squash_held:
        assert patrol_squash_held(ports.files, t, 1000.0) == ["z: SQUASH HELD c1", "y: SQUASH HELD c2"]
    land_v55.assert_called_once_with(t)
    squash_held.assert_called_once_with(ports.files, Path("/r/land"), Path("/repo/.git"), 1000.0)


def test_patrol_squash_held_reads_records_from_git(patrol_inputs, tmp_path):
    ports = patrol_inputs(tmp_path)
    from dan.patrol.patrol_squash_held import patrol_squash_held

    root, repo = tmp_path / "team", tmp_path / "repo"
    ports.files.ensure_folder((root / "land"))
    records = repo / ".git"
    ports.files.ensure_folder(records)
    stamp, now = 1_800_000_000, 1_800_010_800
    squash_held_test_record(ports.files, records, "cli", "abc123", stamp)
    t = SimpleNamespace(root=root, repo=repo)
    with mock.patch.object(check, "land_v55", return_value=True):
        assert patrol_squash_held(ports.files, t, now) == [squash_held_test_no_send_back_line("cli", "abc123", stamp)]


def test_patrol_squash_held_swallows_squash_held_exception(patrol_inputs):
    from dan.patrol.patrol_squash_held import patrol_squash_held

    ports = patrol_inputs()
    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(check, "land_v55", return_value=True), \
            mock.patch("dan.patrol.patrol_squash_held.squash_held", side_effect=RuntimeError("broken")) as squash_held:
        assert patrol_squash_held(ports.files, t, 1000.0) == []
    squash_held.assert_called_once_with(ports.files, Path("/r/land"), Path("/repo/.git"), 1000.0)


def test_patrol_squash_held_swallows_land_v55_exception(patrol_inputs):
    from dan.patrol.patrol_squash_held import patrol_squash_held

    ports = patrol_inputs()
    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(check, "land_v55", side_effect=ValueError("broken")) as land_v55, \
            mock.patch("dan.patrol.patrol_squash_held.squash_held") as squash_held:
        assert patrol_squash_held(ports.files, t, 1000.0) == []
    land_v55.assert_called_once_with(t)
    squash_held.assert_not_called()
