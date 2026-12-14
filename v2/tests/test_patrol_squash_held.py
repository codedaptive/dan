"""Unit tests for the patrol's held-squash check."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.program import v1  # noqa: E402
from conftest import integration_module, squash_held_test_no_send_back_line, squash_held_test_record  # noqa: E402


def test_patrol_squash_held_skips_non_v55_team():
    from codeteam2.patrol_squash_held import patrol_squash_held

    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(v1, "land_v55", return_value=False) as land_v55, \
            mock.patch("codeteam2.patrol_squash_held.squash_held") as squash_held:
        assert patrol_squash_held(t, 1000.0) == []
    land_v55.assert_called_once_with(t)
    squash_held.assert_not_called()


def test_patrol_squash_held_returns_findings_for_v55_team():
    from codeteam2.patrol_squash_held import patrol_squash_held

    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(v1, "land_v55", return_value=True) as land_v55, \
            mock.patch("codeteam2.patrol_squash_held.squash_held", return_value=[
                "z: SQUASH HELD c1", "y: SQUASH HELD c2"
            ]) as squash_held:
        assert patrol_squash_held(t, 1000.0) == ["z: SQUASH HELD c1", "y: SQUASH HELD c2"]
    land_v55.assert_called_once_with(t)
    squash_held.assert_called_once_with(Path("/r/land"), Path("/repo/.git"), 1000.0)


@integration_module
def test_patrol_squash_held_reads_records_from_git(tmp_path):
    from codeteam2.patrol_squash_held import patrol_squash_held

    root, repo = tmp_path / "team", tmp_path / "repo"
    (root / "land").mkdir(parents=True)
    records = repo / ".git"
    records.mkdir(parents=True)
    stamp, now = 1_800_000_000, 1_800_010_800
    squash_held_test_record(records, "cli", "abc123", stamp)
    t = SimpleNamespace(root=root, repo=repo)
    with mock.patch.object(v1, "land_v55", return_value=True):
        assert patrol_squash_held(t, now) == [squash_held_test_no_send_back_line("cli", "abc123", stamp)]


def test_patrol_squash_held_swallows_squash_held_exception():
    from codeteam2.patrol_squash_held import patrol_squash_held

    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(v1, "land_v55", return_value=True), \
            mock.patch("codeteam2.patrol_squash_held.squash_held", side_effect=RuntimeError("broken")) as squash_held:
        assert patrol_squash_held(t, 1000.0) == []
    squash_held.assert_called_once_with(Path("/r/land"), Path("/repo/.git"), 1000.0)


def test_patrol_squash_held_swallows_land_v55_exception():
    from codeteam2.patrol_squash_held import patrol_squash_held

    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(v1, "land_v55", side_effect=ValueError("broken")) as land_v55, \
            mock.patch("codeteam2.patrol_squash_held.squash_held") as squash_held:
        assert patrol_squash_held(t, 1000.0) == []
    land_v55.assert_called_once_with(t)
    squash_held.assert_not_called()
