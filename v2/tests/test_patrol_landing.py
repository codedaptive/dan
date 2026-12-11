"""Unit tests for finding work orders in a live land."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.patrol_landing import patrol_landing  # noqa: E402


def test_missing_land_wo_returns_empty_without_running_lands():
    t = SimpleNamespace(root=Path("/team"))
    with mock.patch.object(Path, "is_dir", return_value=False), \
            mock.patch.object(patrol, "running_lands") as running:
        assert patrol_landing(t, "/manifest.toml") == frozenset()
    running.assert_not_called()


def test_existing_land_wo_returns_landing_names():
    t = SimpleNamespace(root=Path("/team"))
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(patrol, "running_lands", return_value={"A", "B"}):
        assert patrol_landing(t, "/manifest.toml") == frozenset({"A", "B"})


def test_running_lands_error_returns_empty():
    t = SimpleNamespace(root=Path("/team"))
    with mock.patch.object(Path, "is_dir", return_value=True), \
            mock.patch.object(patrol, "running_lands", side_effect=OSError("unavailable")):
        assert patrol_landing(t, "/manifest.toml") == frozenset()


def test_directory_check_error_returns_empty():
    t = SimpleNamespace(root=Path("/team"))
    with mock.patch.object(Path, "is_dir", side_effect=OSError("unavailable")):
        assert patrol_landing(t, "/manifest.toml") == frozenset()
