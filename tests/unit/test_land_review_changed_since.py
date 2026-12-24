# codechi:test zut
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import dan.landing.validation.changes as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize("v55", [False, True])
def test_changed_files_are_read_from_git_diff(ports, v55):
    team = SimpleNamespace(repo=Path("/fake/repo"), v55=v55)
    with patch.object(ports, "git", return_value=SimpleNamespace(returncode=0, stdout="a.py\ndocs/b.md\n")) as git:
        assert subject.changed_since(ports, team, "old", "new") == ["a.py", "docs/b.md"]
        # --no-renames: a rename lists its old path too, so a product file renamed to a doc or test path, or a
        # validation test renamed out of its folder, still counts as changed.
        git.assert_called_once_with(team.repo, "diff", "--name-only", "--no-renames", "old", "new", check=False)


@pytest.mark.parametrize(
    "result", [SimpleNamespace(returncode=1, stdout="a.py"), SimpleNamespace(returncode=0, stdout=Mock())]
)
def test_failed_or_malformed_git_is_unknown(ports, result):
    with patch.object(ports, "git", return_value=result):
        assert subject.changed_since(ports, SimpleNamespace(repo=Path("/fake/repo")), "old", "new") is None


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'git', 'reach_with_unplaced', 'validation_zone')
