"""Unit tests for the patrol's held-squash check."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.team import v1  # noqa: E402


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
    squash_held.assert_called_once_with(Path("/r/land"), Path("/repo/.jj"), 1000.0)


def test_patrol_squash_held_swallows_squash_held_exception():
    from codeteam2.patrol_squash_held import patrol_squash_held

    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(v1, "land_v55", return_value=True), \
            mock.patch("codeteam2.patrol_squash_held.squash_held", side_effect=RuntimeError("broken")) as squash_held:
        assert patrol_squash_held(t, 1000.0) == []
    squash_held.assert_called_once_with(Path("/r/land"), Path("/repo/.jj"), 1000.0)


def test_patrol_squash_held_swallows_land_v55_exception():
    from codeteam2.patrol_squash_held import patrol_squash_held

    t = SimpleNamespace(root=Path("/r"), repo="/repo")
    with mock.patch.object(v1, "land_v55", side_effect=ValueError("broken")) as land_v55, \
            mock.patch("codeteam2.patrol_squash_held.squash_held") as squash_held:
        assert patrol_squash_held(t, 1000.0) == []
    land_v55.assert_called_once_with(t)
    squash_held.assert_not_called()
